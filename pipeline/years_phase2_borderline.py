"""Phase 2 increment 3 — borderline sample skeleton for hand-labelling.

Reads pipeline/data/years_phase2/per_record_years.jsonl and produces a
stratified 30-case sample at docs/investigation/years_phase2_borderline.md.
The user fills in `expected_min` / `expected_max` / `notes` per case; the
labels are then consumed by the validation harness in increment 4.

Stratification (per analysis-plan §2):
  - 10 explicit_single   — extractor returned `min` AND n_matches == 1.
                            Goal: verify the extracted value is correct.
  - 10 none              — extractor returned null AND n_matches == 0.
                            Goal: verify the JD really states no years
                            (true negative) vs. patterns missed it.
  - 10 multiple          — n_matches >= 2 (regardless of min).
                            Goal: verify umbrella-vs-sub split and the
                            min-over-umbrella+required selection.

Diversification within each stratum (greedy filter on the seeded shuffle):
  - max 4 cases per primary_lang
  - max 2 cases per organization
  - random seed = 42 (reproducible)

Each case shows full rendered description text with paragraph breaks
preserved (no truncation). Polluted/empty/skipped records are excluded
from the sampling pool — the borderline cases are all from the eligible-
extracted set.

Run from pipeline/, with venv active:
    python years_phase2_borderline.py

Outputs:
  - docs/investigation/years_phase2_borderline.md
"""
from __future__ import annotations

import html as html_lib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
JSONL = Path(__file__).parent / "data" / "years_phase2" / "per_record_years.jsonl"
OUT = ROOT / "docs" / "investigation" / "years_phase2_borderline.md"

SEED = 42
PER_STRATUM = 10
MAX_PER_LANG = 4
MAX_PER_ORG = 2

_BLOCK_BOUNDARY = re.compile(
    r"</p\s*>|<br\s*/?>|</?h[1-6]\s*>|</li\s*>|</?div\s*>",
    re.IGNORECASE,
)
_HTML_TAG = re.compile(r"<[^>]+>")
_WS_INLINE = re.compile(r"[ \t]+")


def render_with_paragraphs(html: str | None) -> str:
    """Render to plain text preserving paragraph breaks for readability."""
    if not html:
        return ""
    s = _BLOCK_BOUNDARY.sub("\n", html)
    s = _HTML_TAG.sub(" ", s)
    s = html_lib.unescape(s)
    lines = [_WS_INLINE.sub(" ", ln).strip() for ln in s.split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n\n".join(lines)


def stratum_of(row: dict) -> str | None:
    """Bucket a row into one of the three strata (or None if not eligible)."""
    if row.get("skipped_reason"):
        return None
    n = row.get("n_matches", 0)
    has_min = row.get("min") is not None
    if has_min and n == 1:
        return "explicit_single"
    if not has_min and n == 0:
        return "none"
    if n >= 2:
        return "multiple"
    # Pattern D-style: n==1 but no min (e.g. preferred-only single match)
    # Don't sample these — they're a small edge bucket; keep strata clean.
    return None


def diversify_pick(pool: list[dict], n: int) -> list[dict]:
    """Greedy: walk shuffled pool, accept until we have n while honouring
    per-language and per-org caps."""
    rnd = random.Random(SEED)
    pool_shuffled = pool[:]
    rnd.shuffle(pool_shuffled)

    picks: list[dict] = []
    by_lang: dict[str, int] = defaultdict(int)
    by_org: dict[str, int] = defaultdict(int)

    for r in pool_shuffled:
        if len(picks) >= n:
            break
        lang = r.get("primary_lang") or "(none)"
        org = (r.get("_org") or "(unknown)").lower()
        if by_lang[lang] >= MAX_PER_LANG:
            continue
        if by_org[org] >= MAX_PER_ORG:
            continue
        picks.append(r)
        by_lang[lang] += 1
        by_org[org] += 1

    # Fallback: if caps over-filtered, top up with whatever remains.
    if len(picks) < n:
        remaining = [r for r in pool_shuffled if r not in picks]
        picks.extend(remaining[: n - len(picks)])

    return picks


def fmt_case(idx: int, row: dict, desc_text: str) -> str:
    matches = row.get("matches", []) or []
    match_lines = []
    for m in matches:
        ctx = m.get("context", "").strip()
        match_lines.append(
            f"  - `{m['value_lo']}"
            + (f"-{m['value_hi']}" if m.get("value_hi") is not None else "")
            + f" / {m['kind']} / {m['modality']}`: {ctx}"
        )
    matches_block = "\n".join(match_lines) if match_lines else "  - (none)"

    extracted = (
        f"min=`{row.get('min')}`, "
        f"max=`{row.get('max')}`, "
        f"role_specific=`{row.get('role_specific')}`, "
        f"lang_used=`{row.get('lang_used')}`"
    )

    return (
        f"### Case {idx} — id={row['id']} ({row.get('primary_lang')}, "
        f"{row.get('seniority')}, {row['_stratum']})\n"
        f"\n"
        f"- **org**: {row.get('_org')}\n"
        f"- **title**: {row.get('_title')}\n"
        f"- **stratum**: {row['_stratum']}\n"
        f"- **extracted**: {extracted}\n"
        f"- **matches** ({len(matches)}):\n"
        f"{matches_block}\n"
        f"\n"
        f"**Full rendered description**:\n"
        f"\n"
        f"```\n{desc_text}\n```\n"
        f"\n"
        f"**Hand-label**:\n"
        f"\n"
        f"- `expected_min`: \n"
        f"- `expected_max`: \n"
        f"- `notes`: \n"
        f"\n"
        f"---\n"
    )


def main() -> None:
    rows: list[dict] = []
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            r["_stratum"] = stratum_of(r)
            rows.append(r)

    # Pull org + title from per-job JSON for each candidate row.
    candidates = [r for r in rows if r["_stratum"]]
    print(f"Total eligible rows: {len(candidates):,}")

    for r in candidates:
        pj = PERJOB / f"{r['id']}.json"
        try:
            blob = json.loads(pj.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            r["_org"] = None
            r["_title"] = None
            continue
        org_obj = blob.get("organization") or {}
        r["_org"] = org_obj.get("name") if isinstance(org_obj, dict) else None
        r["_title"] = blob.get("title")

    by_stratum = defaultdict(list)
    for r in candidates:
        by_stratum[r["_stratum"]].append(r)

    for stratum in ("explicit_single", "none", "multiple"):
        print(f"  pool {stratum}: {len(by_stratum[stratum]):,}")

    sampled: list[dict] = []
    for stratum in ("explicit_single", "none", "multiple"):
        picks = diversify_pick(by_stratum[stratum], PER_STRATUM)
        sampled.extend(picks)

    # Render full text only for sampled rows (avoids work on the rest).
    out_sections: list[str] = []
    for idx, r in enumerate(sampled, 1):
        pj = PERJOB / f"{r['id']}.json"
        try:
            blob = json.loads(pj.read_text())
            desc_html = blob.get("description", "") or ""
        except (FileNotFoundError, json.JSONDecodeError):
            desc_html = ""
        desc_text = render_with_paragraphs(desc_html)
        out_sections.append(fmt_case(idx, r, desc_text))

    header = [
        "# Phase 2 increment 3 — borderline cases for hand-labelling",
        "",
        "Auto-generated by `pipeline/years_phase2_borderline.py`. The skeleton",
        "below has 30 stratified cases sampled from",
        "`pipeline/data/years_phase2/per_record_years.jsonl`. Fill in the",
        "`expected_min` / `expected_max` / `notes` fields per case. The",
        "validation harness (increment 4) will read the labels back and",
        "compute precision/recall against the extractor's output.",
        "",
        f"- Sample size: 30 ({PER_STRATUM} per stratum)",
        f"- Random seed: {SEED} (reproducible)",
        f"- Diversification: max {MAX_PER_LANG} cases per primary_lang, "
        f"max {MAX_PER_ORG} per organization",
        "",
        "## Strata",
        "",
        "- **explicit_single** — extractor returned `min` AND `n_matches == 1`. "
        "Verify the extracted value is correct.",
        "- **none** — extractor returned null AND `n_matches == 0`. Verify the "
        "JD really has no years statement vs. our patterns missed one.",
        "- **multiple** — `n_matches >= 2` (regardless of `min`). Verify the "
        "umbrella-vs-sub classification and the `min` selection.",
        "",
        "## Hand-label conventions",
        "",
        "- `expected_min`: integer (e.g. `5`), `0` (entry-level explicit), or "
        "`null` (JD states no years).",
        "- `expected_max`: integer if the JD gives a range upper bound, else "
        "`null`.",
        "- `notes`: free-form. Flag anything surprising — pattern misses, "
        "ambiguous cases, false positives the extractor needs to learn.",
        "",
        "Per design-principles §13 (empirical, human-validated calibration), "
        "your judgment is the ground truth here.",
        "",
        "---",
        "",
    ]

    OUT.write_text("\n".join(header) + "\n".join(out_sections))
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(sampled)} cases)")


if __name__ == "__main__":
    main()
