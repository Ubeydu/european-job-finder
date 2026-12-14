"""Phase 2 v2 calibration — expanded 100-case borderline sample.

Addresses the v1 calibration's two weaknesses:
  1. **Sample size**: 30 cases gave wide CIs (95% Wilson CI on 28/30 = ~78%-99%).
  2. **Human-in-the-loop**: only 12 of 30 v1 cases were user-labelled; the
     other 18 (non-EN) were AI-labelled. design-principles.md §13 calls for
     **human** judgment, not AI.

This script samples a fresh per-language stratified set of 100 cases. All
v1 labels are dropped — including the 12 EN ones — for consistency: v2
applies one sampling regime (per-language quotas) across the entire sample,
not a v1-stratification + v2-stratification hybrid. Cases that happen to be
re-sampled by chance get fresh labels in v2 anyway.

For each case (EN included), within-language stratification targets ~1/3
across explicit_single / none / multiple where pool size allows. For non-EN
cases, the script also adds an English machine translation (via
deep-translator's GoogleTranslator backend) to support labelling regardless
of the labeller's language fluency. Translations are non-authoritative and
labelled as such; the original text below each translation block is the
source of truth.

Diversification: max 2 cases per organization per language. Random seed = 42
(reproducible).

Issue: #8 (Phase 2 v2 calibration).

Run from pipeline/, with venv active:
    pip install deep-translator   # one-time
    python years_phase2_borderline_v2.py

Outputs:
  - docs/investigation/years_phase2_borderline_v2.md  (skeleton + carried-over
    EN labels; user fills in the 88 new cases' Hand-label fields)
"""
from __future__ import annotations

import html as html_lib
import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
JSONL = Path(__file__).parent / "data" / "years_phase2" / "per_record_years.jsonl"
OUT = ROOT / "docs" / "investigation" / "years_phase2_borderline_v2.md"

SEED = 42
QUOTAS = {
    "en": 12, "de": 12, "fr": 12, "es": 10, "it": 10,
    "nl": 10, "pl": 10, "cs": 8, "hu": 8, "pt": 6, "ro": 2,
}
MAX_PER_ORG = 2
TRANSLATION_MAX_CHARS = 2500
TRANSLATION_PAUSE = 0.3  # seconds between API calls (be polite)

# Stratum-level rough target split per language (recomputed when pool short)
TARGET_SPLIT = {"explicit_single": 1 / 3, "none": 1 / 3, "multiple": 1 / 3}

_BLOCK_BOUNDARY = re.compile(
    r"</p\s*>|<br\s*/?>|</?h[1-6]\s*>|</li\s*>|</?div\s*>",
    re.IGNORECASE,
)
_HTML_TAG = re.compile(r"<[^>]+>")
_WS_INLINE = re.compile(r"[ \t]+")


def render_with_paragraphs(html: str | None) -> str:
    """Render HTML to plain text preserving paragraph breaks."""
    if not html:
        return ""
    s = _BLOCK_BOUNDARY.sub("\n", html)
    s = _HTML_TAG.sub(" ", s)
    s = html_lib.unescape(s)
    lines = [_WS_INLINE.sub(" ", ln).strip() for ln in s.split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n\n".join(lines)


def stratum_of(row: dict) -> str | None:
    """Bucket a row into one of the three strata, or None if not eligible."""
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
    return None


# ---------------------------------------------------------------------------
# Sampling
# ---------------------------------------------------------------------------

def build_pool_by_lang() -> dict[str, list[dict]]:
    """Walk JSONL once; return per-language list of eligible candidate rows
    annotated with stratum."""
    pool: dict[str, list[dict]] = defaultdict(list)
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            stratum = stratum_of(r)
            if not stratum:
                continue
            r["_stratum"] = stratum
            pool[r.get("primary_lang") or "(none)"].append(r)
    return pool


def stratified_pick(rows: list[dict], n: int, rnd: random.Random) -> list[dict]:
    """Pick n rows from the pool, targeting a 1/3 split across strata.

    Falls back to whatever's available when a stratum is short. Diversifies
    by org (max MAX_PER_ORG per org). Stable wrt seed.
    """
    by_stratum: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_stratum[r["_stratum"]].append(r)

    # Initial targets
    targets = {
        "explicit_single": max(1, n // 3),
        "none": max(1, n // 3),
    }
    targets["multiple"] = max(0, n - targets["explicit_single"] - targets["none"])

    # Cap each target at the actual pool size
    for k in list(targets.keys()):
        targets[k] = min(targets[k], len(by_stratum.get(k, [])))

    # Redistribute slack
    remaining = n - sum(targets.values())
    while remaining > 0:
        progress = False
        # Greedy: give a slot to whichever stratum has remaining pool
        for k in ("multiple", "explicit_single", "none"):
            avail = len(by_stratum.get(k, [])) - targets.get(k, 0)
            if avail > 0:
                targets[k] = targets.get(k, 0) + 1
                remaining -= 1
                progress = True
                if remaining == 0:
                    break
        if not progress:
            break  # pool is exhausted

    picks: list[dict] = []
    by_org: dict[str, int] = defaultdict(int)
    for stratum, t in targets.items():
        candidates = by_stratum.get(stratum, [])[:]
        rnd.shuffle(candidates)
        taken = 0
        for r in candidates:
            if taken >= t:
                break
            org = r.get("_org_lower") or "(unknown)"
            if by_org[org] >= MAX_PER_ORG:
                continue
            picks.append(r)
            by_org[org] += 1
            taken += 1
        # If diversification cap forced us below target, top up ignoring it
        for r in candidates:
            if taken >= t:
                break
            if r in picks:
                continue
            picks.append(r)
            taken += 1
    return picks


def annotate_pool_with_org_title(pool: dict[str, list[dict]]) -> None:
    """Pull org name and title from per-job JSON so diversification + display work."""
    for lang, rows in pool.items():
        for r in rows:
            pj = PERJOB / f"{r['id']}.json"
            try:
                blob = json.loads(pj.read_text())
                org_obj = blob.get("organization") or {}
                r["_org"] = org_obj.get("name") if isinstance(org_obj, dict) else None
                r["_title"] = blob.get("title")
            except (FileNotFoundError, json.JSONDecodeError):
                r["_org"] = None
                r["_title"] = None
            r["_org_lower"] = (r.get("_org") or "(unknown)").lower()


# ---------------------------------------------------------------------------
# Translation (best-effort)
# ---------------------------------------------------------------------------

def translate_or_placeholder(text: str, source_lang: str) -> str:
    """Best-effort EN translation. Returns a placeholder on failure."""
    if not text:
        return "(empty)"
    snippet = text[:TRANSLATION_MAX_CHARS]
    truncated = len(text) > TRANSLATION_MAX_CHARS

    try:
        from deep_translator import GoogleTranslator
        translator = GoogleTranslator(source=source_lang, target="en")
        result = translator.translate(snippet) or ""
    except ImportError:
        return ("(translation unavailable: deep-translator not installed; "
                "run `pip install deep-translator`)")
    except Exception as e:  # noqa: BLE001
        return f"(translation unavailable: {type(e).__name__}: {e})"

    if truncated:
        result += (
            f"\n\n[Translation truncated at {TRANSLATION_MAX_CHARS} chars; "
            f"refer to the original below for the full text.]"
        )
    return result


# ---------------------------------------------------------------------------
# Markdown output
# ---------------------------------------------------------------------------

def fmt_case(idx: int, r: dict, desc_text: str, translation: str | None) -> str:
    matches = r.get("matches", []) or []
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
        f"min=`{r.get('min')}`, "
        f"max=`{r.get('max')}`, "
        f"role_specific=`{r.get('role_specific')}`, "
        f"lang_used=`{r.get('lang_used')}`"
    )

    parts = [
        f"### Case {idx} — id={r['id']} ({r.get('primary_lang')}, "
        f"{r.get('seniority')}, {r['_stratum']})",
        "",
        f"- **org**: {r.get('_org')}",
        f"- **title**: {r.get('_title')}",
        f"- **stratum**: {r['_stratum']}",
        f"- **extracted**: {extracted}",
        f"- **matches** ({len(matches)}):",
        matches_block,
        "",
    ]
    if translation is not None:
        parts += [
            "**English translation** (machine-translated, non-authoritative — "
            "for labelling support only; the original text below is the source "
            "of truth):",
            "",
            "```text",
            translation,
            "```",
            "",
            "**Original rendered description**:",
            "",
        ]
    else:
        parts += ["**Full rendered description**:", ""]
    parts += [
        "```text",
        desc_text,
        "```",
        "",
        "**Hand-label**:",
        "",
        "- `expected_min`: ",
        "- `expected_max`: ",
        "- `notes`: ",
        "",
        "---",
    ]
    return "\n".join(parts) + "\n"


def main() -> None:
    rnd = random.Random(SEED)

    print("Building per-language pool...")
    pool = build_pool_by_lang()
    print("  pool sizes:", {lang: len(rows) for lang, rows in sorted(pool.items())})

    print("Annotating pool with org/title (reading per-job JSONs)...")
    annotate_pool_with_org_title(pool)

    sampled_by_lang: dict[str, list[dict]] = {}
    for lang, n in QUOTAS.items():
        rows = pool.get(lang, [])
        if not rows:
            print(f"  {lang}: pool empty, skipping (quota {n} unfulfilled)")
            sampled_by_lang[lang] = []
            continue
        picks = stratified_pick(rows, n, rnd)
        for r in picks:
            r["_lang"] = lang
        sampled_by_lang[lang] = picks
        s = defaultdict(int)
        for r in picks:
            s[r["_stratum"]] += 1
        print(f"  {lang}: picked {len(picks)}/{n} "
              f"(explicit_single={s['explicit_single']}, "
              f"none={s['none']}, multiple={s['multiple']})")

    all_cases: list[dict] = []
    for lang in QUOTAS.keys():
        all_cases.extend(sampled_by_lang.get(lang, []))
    total = len(all_cases)
    print(f"\nTotal cases sampled: {total}")

    # Render descriptions and translate non-EN
    print("\nRendering descriptions and translating non-EN to English...")
    fail_count = 0
    translate_count = 0
    for i, r in enumerate(all_cases, 1):
        pj = PERJOB / f"{r['id']}.json"
        try:
            blob = json.loads(pj.read_text())
            r["_desc_html"] = blob.get("description", "") or ""
        except (FileNotFoundError, json.JSONDecodeError):
            r["_desc_html"] = ""
        r["_desc_text"] = render_with_paragraphs(r["_desc_html"])

        if r["_lang"] == "en":
            r["_translation"] = None
        else:
            translate_count += 1
            translation = translate_or_placeholder(r["_desc_text"], r["_lang"])
            r["_translation"] = translation
            if translation.startswith("("):
                fail_count += 1
            if translate_count % 10 == 0:
                print(f"  ... {translate_count} translations done "
                      f"(failures so far: {fail_count})")
            time.sleep(TRANSLATION_PAUSE)

    success = translate_count - fail_count
    pct = (success / max(1, translate_count) * 100) if translate_count else 100.0
    print(f"\nTranslation success: {success}/{translate_count} ({pct:.1f}%)")

    # Build markdown
    print("\nWriting markdown...")
    header = [
        "# Phase 2 v2 calibration — borderline cases for hand-labelling",
        "",
        "Auto-generated by `pipeline/years_phase2_borderline_v2.py` "
        "(issue #8).",
        "",
        f"- Sample size: **{total}** (fresh per-language stratified sample; "
        "all v1 labels dropped for sampling consistency)",
        f"- Random seed: {SEED} (reproducible)",
        f"- Diversification: max {MAX_PER_ORG} cases per organization per language",
        "",
        "## Per-language quotas",
        "",
        "| lang | quota |",
        "| --- | --- |",
        *[f"| {lang} | {n} |" for lang, n in QUOTAS.items()],
        f"| **total** | **{sum(QUOTAS.values())}** |",
        "",
        "## Hand-label conventions",
        "",
        "- `expected_min`: integer (e.g. `5`), `0` (entry-level explicit), or "
        "blank (= `null`, JD states no years).",
        "- `expected_max`: integer if the JD gives a range upper bound, else blank.",
        "- `notes`: free-form. Flag anything surprising — pattern misses, "
        "ambiguous cases, false positives the extractor needs to learn.",
        "",
        "## Translation note",
        "",
        "Non-EN cases include a machine-translated English version of the "
        "rendered description (via `deep-translator` GoogleTranslator) to support "
        "labelling for languages the user doesn't read fluently. Translations "
        "are **non-authoritative** — the original text below each translation "
        "block is the source of truth. If translation failed for a case, the "
        "block contains a `(translation unavailable: …)` placeholder; the "
        "original text is still present for labelling.",
        "",
        "Per design-principles.md §13 (empirical, human-validated calibration), "
        "the user's judgment is the ground truth here. Do not anchor on the "
        "extractor's output in the case header.",
        "",
        "---",
        "",
    ]

    sections: list[str] = []
    idx = 0
    for r in all_cases:
        idx += 1
        sections.append(fmt_case(idx, r, r["_desc_text"], r["_translation"]))

    OUT.write_text("\n".join(header) + "\n".join(sections))
    print(f"\nWrote {OUT.relative_to(ROOT)} ({total} cases)")


if __name__ == "__main__":
    main()
