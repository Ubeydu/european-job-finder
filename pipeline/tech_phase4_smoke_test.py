"""Phase 4a Path B step T4 — non-EN smoke test (20 records, stratified).

Verifies that the Phase 4 discovery prompt extracts tech terms cleanly from
non-English JDs before we commit to the ~130 min full T5 run on the 780-record
extended pool. Tech brand names are language-agnostic (Laravel is Laravel
everywhere), but modality classification (required vs. nice-to-have) on
non-English prose is unverified until now.

Allocation across non-EN languages, weighted by their representation in the
extended pool:
  de=8, fr=5, nl=2, cs=2, es=1, hu=1, pl=1  (total = 20)

Doesn't write any permanent files — pure-stdout diagnostic. Re-runnable.

Reads:
  - pipeline/data/tech_phase4/sample_v2_extended.jsonl

Run from pipeline/ with venv active and Ollama serving:

    python tech_phase4_smoke_test.py
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

# Reuse the discovery prompt + Ollama call verbatim
from tech_phase4_discover import (
    DESCRIPTION_TRUNCATE_CHARS,
    OLLAMA_MODEL,
    PROMPT_TEMPLATE,
    _ollama_call,
    _parse_terms,
)

ROOT = Path(__file__).parent.parent
SAMPLE_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "sample_v2_extended.jsonl"

# Per-language smoke-test allocation (sums to 20)
LANG_ALLOCATION = {
    "de": 8,
    "fr": 5,
    "nl": 2,
    "cs": 2,
    "es": 1,
    "hu": 1,
    "pl": 1,
}

SEED = 42  # reproducibility


def main() -> None:
    if not SAMPLE_JSONL.exists():
        print(f"ERROR: extended sample not found: {SAMPLE_JSONL}", file=sys.stderr)
        sys.exit(1)

    # Load extended sample
    records: list[dict] = []
    with SAMPLE_JSONL.open() as f:
        for line in f:
            records.append(json.loads(line))
    print(f"Loaded {len(records):,} records from extended pool")

    # Group by language; pick stratified random sample
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        lang = r.get("primary_lang")
        if lang and lang != "en":
            by_lang[lang].append(r)

    rng = random.Random(SEED)
    selected: list[dict] = []
    for lang, target_n in LANG_ALLOCATION.items():
        pool = by_lang.get(lang, [])
        if not pool:
            print(f"  [warn] no {lang} records available; skipping {target_n} slots")
            continue
        n = min(target_n, len(pool))
        if n < target_n:
            print(f"  [warn] {lang}: only {len(pool)} available, taking all (target was {target_n})")
        picks = rng.sample(pool, n)
        for p in picks:
            p["_smoke_lang_slot"] = lang
        selected.extend(picks)

    print(f"Selected {len(selected)} non-EN records for smoke test\n")
    print(f"Using model: {OLLAMA_MODEL}\n")
    print("=" * 80)

    t_start = time.time()
    parse_ok = 0
    parse_fail = 0
    total_terms = 0

    for i, rec in enumerate(selected, start=1):
        desc = rec["description_text"][:DESCRIPTION_TRUNCATE_CHARS]
        prompt = PROMPT_TEMPLATE.replace("{description}", desc)
        t0 = time.time()
        raw = _ollama_call(prompt)
        elapsed = time.time() - t0
        terms, ok = _parse_terms(raw)
        if ok:
            parse_ok += 1
            total_terms += len(terms)
        else:
            parse_fail += 1

        lang = rec["_smoke_lang_slot"]
        seniority = rec.get("seniority") or "(null)"
        title = rec["title"][:70]
        org = rec.get("organization_name") or "?"
        src = rec.get("_source") or "?"
        print(f"\n[{i:>2}/{len(selected)}] [{lang}/{seniority}/{src}] {elapsed:.1f}s  parse_ok={ok}")
        print(f"  Title: {title}")
        print(f"  Org:   {org}")
        if ok:
            print(f"  Terms ({len(terms)}):")
            for t in terms:
                modality_marker = {"required": "[REQ]", "nice_to_have": "[NTH]", "mentioned": "[MEN]"}.get(t.get("modality"), "[???]")
                print(f"    {modality_marker} {t.get('name')} ({t.get('category')})")
        else:
            print(f"  RAW (parse failed): {raw[:300]!r}")

    wall = time.time() - t_start
    print("\n" + "=" * 80)
    print(f"\nSmoke test complete in {wall/60:.1f} min")
    print(f"  Parse OK:    {parse_ok}/{len(selected)}")
    print(f"  Total terms extracted: {total_terms} ({total_terms/max(parse_ok,1):.1f} per record on average)")
    print(f"  Avg per call: {wall/len(selected):.1f}s")


if __name__ == "__main__":
    sys.exit(main())
