"""Phase 3c step 2 (continued) — pick 30 cases for ground-truth labelling.

Selects a stratified 30-case subset from the 200-title signal_compare sample,
dumps each case (title + truncated description + taxonomy reference) to a
markdown worksheet that Claude fills in by hand. After Claude labels the 30
cases, the user spot-checks ~10 of those.

A second script (`parse_labels.py`-ish flow inline below) converts the labelled
worksheet into ground_truth.jsonl for `role_phase3_signal_score.py`.

Run from pipeline/, with venv active:
    python role_phase3_signal_label.py
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
DATA = Path(__file__).parent / "data" / "role_phase3" / "signal_compare"
SAMPLE = DATA / "sample.jsonl"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
WORKSHEET = DATA / "ground_truth_worksheet.md"
OUT_JSONL = DATA / "ground_truth.jsonl"

SEED = 20260503
LABEL_COUNT = 30
DESC_PREVIEW_CHARS = 800


def _strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&[a-z]+;", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"&#\d+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _description_preview(jid: int, n: int = DESC_PREVIEW_CHARS) -> str:
    p = PERJOB_DIR / f"{jid}.json"
    if not p.exists():
        return "(no per-job file)"
    try:
        rec = json.loads(p.read_text())
    except Exception:
        return "(parse error)"
    if not rec:
        return "(null record)"
    desc = rec.get("description") or ""
    text = _strip_html(desc)
    if not text:
        return "(empty description)"
    if len(text) > n:
        return text[:n] + "…"
    return text


def main() -> None:
    rng = random.Random(SEED)
    sample = [json.loads(l) for l in SAMPLE.read_text().splitlines() if l.strip()]
    print(f"Loaded {len(sample)} sample titles.")

    # Stratify by primary_lang for representative labelling
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in sample:
        by_lang[r.get("primary_lang", "?")].append(r)

    # Quotas: top languages first, fill rest from long tail
    lang_quotas = {"de": 12, "en": 9, "fr": 4, "es": 2, "nl": 2, "it": 1}
    chosen: list[dict] = []
    for lang, q in lang_quotas.items():
        pool = by_lang.get(lang, [])
        chosen.extend(rng.sample(pool, min(q, len(pool))))
    if len(chosen) < LABEL_COUNT:
        leftover = [r for lang, items in by_lang.items() if lang not in lang_quotas
                    for r in items]
        rng.shuffle(leftover)
        chosen.extend(leftover[:LABEL_COUNT - len(chosen)])
    chosen = chosen[:LABEL_COUNT]
    rng.shuffle(chosen)

    print(f"Picked {len(chosen)} cases. Lang dist:",
          dict(Counter(r.get("primary_lang", "?") for r in chosen).most_common()))

    # Write worksheet
    lines: list[str] = []
    lines.append("# Phase 3c step 2 — ground-truth labelling worksheet\n")
    lines.append(
        f"Pick the correct taxonomy leaf for each of {len(chosen)} cases. "
        "Refer to `docs/reference/job-taxonomy.md` for the full leaf list.\n"
    )
    lines.append("Format per case: write `**Label:** <id> <name>` on the indicated line.\n")
    lines.append(
        "**Reminders:** Apprenticeships classify by target function (Decision #1). "
        "Ignore Specialist/Assistant/Associate/Expert suffix words (Decision #2). "
        "Use OTHER if no leaf truly fits.\n"
    )
    for i, r in enumerate(chosen, 1):
        lines.append(f"## Case {i}/{len(chosen)} — id {r['id']}\n")
        lines.append(f"- **Original title:** `{r['title']}`")
        lines.append(f"- **Stripped title:** `{r['stripped_title']}`")
        lines.append(f"- **Primary language:** `{r.get('primary_lang','?')}`")
        lines.append(f"- **Seniority enum:** `{r.get('seniority','?')}`")
        lines.append(f"- **Description chars:** {r.get('description_chars',0):,}")
        lines.append("")
        preview = _description_preview(r["id"])
        lines.append("**Description preview:**")
        lines.append("")
        lines.append("> " + preview.replace("\n", "\n> "))
        lines.append("")
        lines.append("**Label:** ")
        lines.append("")
        lines.append("---")
        lines.append("")

    WORKSHEET.write_text("\n".join(lines))
    print(f"Wrote {WORKSHEET.relative_to(ROOT)}")
    print(f"Open it, fill in the **Label:** lines with `<id> <name>`, then run the parser.")


if __name__ == "__main__":
    main()
