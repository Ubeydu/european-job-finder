"""Phase 3c step 5 — acceptance test on 50 random ambiguous titles.

Picks 50 titles from the ambiguous pile (heuristic kicked them to LLM) that
were NOT in the 200-case calibration set, runs the LLM with the production
condition (`title_only`) using the calibrated prompt, and writes a worksheet
for hand-labelling.

The acceptance test is the official Phase 3c success criterion (per
`docs/analysis-plan.md` §3c): ≥80% precision overall, no leaf <60%. The 30
calibration cases are *borderline by design* — too easy on the easy ones
and too hard on the hard ones — so the 50-case acceptance set is drawn
fresh from the wider ambiguous pile.

Run from pipeline/, with venv active and Ollama serving:
    python role_phase3_acceptance_50.py

Outputs:
  pipeline/data/role_phase3/acceptance_50/sample.jsonl    (50 picked titles)
  pipeline/data/role_phase3/acceptance_50/results.jsonl   (50 LLM classifications)
  pipeline/data/role_phase3/acceptance_50/worksheet.md    (markdown for hand-labelling)
"""
from __future__ import annotations

import json
import random
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

# Reuse calibrated prompt + Ollama wiring — avoids prompt drift.
from role_phase3_signal_compare import (
    OLLAMA_MODEL,
    PROMPT_TEMPLATE,
    TAXONOMY_BLOCK,
    _description_text,
    _ollama_classify,
    _parse_response,
)

ROOT = Path(__file__).parent.parent
HEUR_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
CAL_SAMPLE = Path(__file__).parent / "data" / "role_phase3" / "signal_compare" / "sample.jsonl"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
OUT_DIR = Path(__file__).parent / "data" / "role_phase3" / "acceptance_50"
SAMPLE_OUT = OUT_DIR / "sample.jsonl"
RESULTS_OUT = OUT_DIR / "results.jsonl"
WORKSHEET_OUT = OUT_DIR / "worksheet.md"

SEED = 20260504  # distinct from calibration's 20260503
SAMPLE_SIZE = 50
DESC_PREVIEW_CHARS = 800

# Stratification scaled down 4x from the calibration (90/60/20/10/10/10 = 200 → 22/15/5/3/3/2 = 50)
LANG_QUOTAS = {
    "de": 22,
    "en": 15,
    "fr": 5,
    "es": 3,
    "nl": 3,
    "it": 2,
}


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
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading inputs …")
    heur = [json.loads(l) for l in HEUR_JSONL.read_text().splitlines() if l.strip()]
    ambiguous = [r for r in heur if r.get("role_category") is None]
    print(f"  {len(heur):,} total titles, {len(ambiguous):,} ambiguous (heuristic kicked to LLM)")

    cal_ids = {json.loads(l)["id"] for l in CAL_SAMPLE.read_text().splitlines() if l.strip()}
    print(f"  excluding {len(cal_ids)} ids from the calibration sample")

    pool = [r for r in ambiguous if r["id"] not in cal_ids]
    print(f"  acceptance pool: {len(pool):,} candidate titles")

    langs: dict[int, str] = {}
    if LANG_JSONL.exists():
        for line in LANG_JSONL.read_text().splitlines():
            r = json.loads(line)
            if r.get("primary_lang"):
                langs[r["id"]] = r["primary_lang"]

    print("Building stratified sample …")
    rng = random.Random(SEED)
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in pool:
        lang = langs.get(r["id"], "?")
        by_lang[lang].append(r)
    chosen: list[dict] = []
    for lang, q in LANG_QUOTAS.items():
        items = by_lang.get(lang, [])
        chosen.extend(rng.sample(items, min(q, len(items))))
    if len(chosen) < SAMPLE_SIZE:
        leftover: list[dict] = []
        for lang, items in by_lang.items():
            if lang in LANG_QUOTAS:
                continue
            leftover.extend(items)
        rng.shuffle(leftover)
        chosen.extend(leftover[: SAMPLE_SIZE - len(chosen)])
    chosen = chosen[:SAMPLE_SIZE]
    rng.shuffle(chosen)
    lang_dist = Counter(langs.get(r["id"], "?") for r in chosen)
    print(f"  picked {len(chosen)}; lang mix: {dict(lang_dist.most_common())}")

    enriched = []
    for r in chosen:
        desc_chars = len(_description_text(r["id"]))
        enriched.append({
            **r,
            "primary_lang": langs.get(r["id"], "?"),
            "description_chars": desc_chars,
        })

    with SAMPLE_OUT.open("w") as f:
        for e in enriched:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    print(f"  wrote {SAMPLE_OUT.relative_to(ROOT)}")

    # Run LLM (title_only condition)
    print(f"\nRunning {SAMPLE_SIZE} LLM calls (title_only, model={OLLAMA_MODEL}) …")
    results = []
    for i, e in enumerate(enriched, 1):
        prompt = PROMPT_TEMPLATE.format(
            taxonomy=TAXONOMY_BLOCK,
            title=e["stripped_title"],
            context_block="",
        )
        t0 = time.perf_counter()
        raw = _ollama_classify(prompt)
        dt = time.perf_counter() - t0
        cat, name, _ = _parse_response(raw)
        results.append({
            "id": e["id"],
            "title": e["title"],
            "stripped_title": e["stripped_title"],
            "primary_lang": e["primary_lang"],
            "seniority": e.get("seniority"),
            "category": cat,
            "leaf_name": name,
            "raw_response": raw,
            "wall_seconds": dt,
        })
        if i % 10 == 0:
            print(f"  [{i}/{SAMPLE_SIZE}] last: {cat!r} ({name!r}) wall={dt:.2f}s")

    with RESULTS_OUT.open("w") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {RESULTS_OUT.relative_to(ROOT)}")

    # Build worksheet
    print("Writing worksheet …")
    lines: list[str] = []
    lines.append("# Phase 3c step 5 — acceptance-50 hand-labelling worksheet\n")
    lines.append(
        f"Pick the correct taxonomy leaf for each of {len(results)} cases. "
        "Refer to `docs/reference/job-taxonomy.md` for the full leaf list.\n"
    )
    lines.append(
        "Format per case: write `**Label:** <id> <name>` on the indicated line. "
        "Use `OTHER` if no leaf truly fits.\n"
    )
    lines.append(
        "**Reminders:** Apprenticeships classify by target function (Decision #1). "
        "Ignore Specialist/Assistant/Associate/Expert suffix words (Decision #2). "
        "Description text wins over title cues (Decision #3).\n"
    )
    lines.append(
        f"**Production condition for this run:** `title_only` (model={OLLAMA_MODEL}, "
        "calibrated prompt with 5 worked examples).\n"
    )
    by_id = {r["id"]: r for r in results}
    for i, e in enumerate(enriched, 1):
        r = by_id[e["id"]]
        lines.append(f"## Case {i}/{len(results)} — id {e['id']}\n")
        lines.append(f"- **Original title:** `{e['title']}`")
        lines.append(f"- **Stripped title:** `{e['stripped_title']}`")
        lines.append(f"- **Primary language:** `{e['primary_lang']}`")
        lines.append(f"- **Seniority enum:** `{e.get('seniority','?')}`")
        lines.append(f"- **Description chars:** {e['description_chars']:,}")
        lines.append(f"- **LLM said:** `{r['category']}` {r.get('leaf_name') or ''}")
        lines.append("")
        preview = _description_preview(e["id"])
        lines.append("**Description preview:**")
        lines.append("")
        lines.append("> " + preview.replace("\n", "\n> "))
        lines.append("")
        lines.append("**Label:** ")
        lines.append("")
        lines.append("---")
        lines.append("")

    WORKSHEET_OUT.write_text("\n".join(lines))
    print(f"Wrote {WORKSHEET_OUT.relative_to(ROOT)}")
    print(f"\nNext: open the worksheet, fill in the **Label:** lines with `<id> <name>`, "
          "then run role_phase3_acceptance_score.py.")


if __name__ == "__main__":
    main()
