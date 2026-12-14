"""Phase 4a v2 step 3 — build the v2 sample (no language filter, full pool).

Supersedes pipeline/tech_phase4_sample.py (v1, EN-only). The v2 redesign drops
the `primary_lang == 'en'` filter that biased the v1 sample 87% senior (per
findings.md §13: English-language JDs in this corpus skew heavily senior because
local-language is used for entry-level work in non-English-speaking countries).

Filters retained from v1:
  - role_category not null AND top_level in {1, 2}  (Software & Data Eng, Data & Analytics)
  - polluted == false (per findings.md §11)
  - description rendered_chars >= 1500 (drops nav-breadcrumb pattern, findings.md §8)

Filters removed:
  - primary_lang == 'en' (the bias source — see redesign rationale)

No SAMPLE_TARGET cap. The full processable pool is small enough (≈590) that
processing every available record is the cleanest design — no sampling decisions
to defend.

Reads:
  - pipeline/data/role_phase3/heuristic_classifications.jsonl
  - pipeline/data/lang_phase1/per_record_lang.jsonl
  - research/filtered_crawl/per_job/<id>.json

Writes:
  - pipeline/data/tech_phase4/sample_v2.jsonl  (gitignored)

Run from pipeline/, with venv active:

    python tech_phase4_sample_v2.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lang_detect import render_text

ROOT = Path(__file__).parent.parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
ROLE_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "tech_phase4"
OUT_JSONL = OUT_DIR / "sample_v2.jsonl"

TARGET_TOP_LEVELS = {1, 2}  # Software & Data Eng, Data & Analytics
MIN_DESCRIPTION_CHARS = 1500


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Stage 1 — role pool: role_category non-null AND top_level ∈ {1, 2}
    role_pool: dict[int, dict] = {}
    role_total = 0
    role_assigned = 0
    with ROLE_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            role_total += 1
            cat = r.get("role_category")
            if not cat:
                continue
            role_assigned += 1
            if cat[0] in TARGET_TOP_LEVELS:
                role_pool[r["id"]] = r
    print(f"[role] total rows: {role_total:,}")
    print(f"[role] confidently assigned: {role_assigned:,}")
    print(f"[role] in top_levels {sorted(TARGET_TOP_LEVELS)}: {len(role_pool):,}")

    # Stage 2 — lang filter: !polluted AND chars > 0
    # NB: the EN-only filter that biased v1 is GONE.
    lang_filtered: list[int] = []
    skipped_polluted = 0
    skipped_empty = 0
    no_perjob_meta = 0
    seen_in_lang: set[int] = set()
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            jid = r["id"]
            if jid not in role_pool:
                continue
            seen_in_lang.add(jid)
            if r.get("polluted"):
                skipped_polluted += 1
                continue
            if (r.get("chars") or 0) <= 0:
                skipped_empty += 1
                continue
            lang_filtered.append(jid)
    no_perjob_meta = len(role_pool) - len(seen_in_lang)
    print(f"[lang] role_pool records w/o lang_phase1 entry (no per-job description): {no_perjob_meta:,}")
    print(f"[lang] skipped polluted: {skipped_polluted:,}")
    print(f"[lang] skipped empty (chars == 0): {skipped_empty:,}")
    print(f"[lang] eligible (non-polluted, chars > 0): {len(lang_filtered):,}")

    # Stage 3 — load per-job HTML, render text, apply MIN_DESCRIPTION_CHARS floor
    lang_filtered.sort()  # deterministic order (id ascending)
    sample_records: list[dict] = []
    missing_perjob = 0
    rendered_empty = 0
    skipped_short = 0
    for jid in lang_filtered:
        path = PERJOB_DIR / f"{jid}.json"
        if not path.exists():
            missing_perjob += 1
            continue
        try:
            with path.open() as f:
                pj = json.load(f)
        except (json.JSONDecodeError, OSError):
            missing_perjob += 1
            continue
        if pj is None:
            missing_perjob += 1
            continue
        desc_html = pj.get("description") or ""
        desc_text = render_text(desc_html)
        if not desc_text:
            rendered_empty += 1
            continue
        if len(desc_text) < MIN_DESCRIPTION_CHARS:
            skipped_short += 1
            continue
        role_rec = role_pool[jid]
        # Pull primary_lang from lang_meta during the second pass to keep this loop
        # simple; it's already in the lang JSONL we read above. We re-query here.
        sample_records.append({
            "id": jid,
            "title": role_rec.get("title") or pj.get("title"),
            "stripped_title": role_rec.get("stripped_title"),
            "organization_name": (pj.get("organization") or {}).get("name"),
            "role_category": role_rec.get("role_category"),
            "category_path": role_rec.get("category_path"),
            "seniority": role_rec.get("seniority") or pj.get("seniority"),
            "primary_lang": None,  # filled in below
            "description_chars": len(desc_text),
            "description_text": desc_text,
        })

    # Backfill primary_lang from lang JSONL
    lang_lookup: dict[int, str | None] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            lang_lookup[r["id"]] = r.get("primary_lang")
    for rec in sample_records:
        rec["primary_lang"] = lang_lookup.get(rec["id"])

    print(f"[sample] missing/null per-job records: {missing_perjob:,}")
    print(f"[sample] rendered empty: {rendered_empty:,}")
    print(f"[sample] skipped <{MIN_DESCRIPTION_CHARS} chars (nav-breadcrumb pattern): {skipped_short:,}")
    print(f"[sample] final size: {len(sample_records):,}")

    # Distribution within the sample
    by_top = Counter(r["role_category"][0] for r in sample_records)
    by_leaf = Counter(tuple(r["role_category"]) for r in sample_records)
    by_seniority = Counter(r.get("seniority") or "(null)" for r in sample_records)
    by_lang = Counter(r.get("primary_lang") or "(null)" for r in sample_records)

    print("\n[distribution] top-level:")
    for tl, n in sorted(by_top.items()):
        print(f"  top_level={tl}: {n}")
    print("\n[distribution] leaf (top 10):")
    for leaf, n in by_leaf.most_common(10):
        print(f"  {leaf}: {n}")
    print("\n[distribution] seniority:")
    seniority_order = ["internship", "entry_level", "associate", "mid_senior", "senior", "director", "vice_president", "cxo", "(null)"]
    for s in seniority_order:
        if s in by_seniority:
            print(f"  {s}: {by_seniority[s]}")
    print("\n[distribution] primary_lang (top 10):")
    for lang, n in by_lang.most_common(10):
        print(f"  {lang}: {n}")

    # Cross-tab seniority × en/non-en (the headline bias-check)
    print("\n[bias check] seniority × en/non-en:")
    crosstab: dict[tuple[str, str], int] = defaultdict(int)
    for r in sample_records:
        s = r.get("seniority") or "(null)"
        is_en = "en" if r.get("primary_lang") == "en" else "non-en"
        crosstab[(s, is_en)] += 1
    print(f"  {'tier':<16} {'en':>6} {'non-en':>8} {'total':>7}")
    for s in seniority_order:
        en = crosstab.get((s, "en"), 0)
        nonen = crosstab.get((s, "non-en"), 0)
        if en + nonen == 0:
            continue
        print(f"  {s:<16} {en:>6} {nonen:>8} {en+nonen:>7}")

    senior_tiers = {"mid_senior", "senior", "director", "vice_president", "cxo"}
    senior_count = sum(by_seniority.get(s, 0) for s in senior_tiers)
    pct = 100 * senior_count / max(len(sample_records), 1)
    print(f"\n[summary] senior+ share of v2 sample: {senior_count}/{len(sample_records)} = {pct:.1f}%  (v1 was 87.0%)")

    with OUT_JSONL.open("w") as f:
        for r in sample_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT_JSONL.relative_to(ROOT)} ({len(sample_records):,} records)")


if __name__ == "__main__":
    sys.exit(main())
