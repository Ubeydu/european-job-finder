"""Phase 4a v2 step 1 — pool inventory (no LLM).

Inventories the actual processable pool for the v2 stratified sample by reading
role_phase3 + lang_phase1 outputs WITHOUT the EN-only filter. Confirms the
projected pool size and seniority distribution before we commit to the v2 design.

Read-only; no files written, just console output.

Filters mirror the planned v2 sample:
  - role_category not null AND top_level in {1, 2}
  - record exists in lang_phase1 (per-job description available)
  - polluted == false
  - chars > 0  (chars >= 1500 floor applied at sample-build time, not here, since
    we want to see how many records we lose at each stage)

Run from pipeline/, with venv active:

    python tech_phase4_inventory.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
ROLE_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"

TARGET_TOP_LEVELS = {1, 2}


def main() -> None:
    # Stage 1 — role pool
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

    # Stage 2 — intersect with lang_phase1 (per-job description availability)
    lang_meta: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r["id"] in role_pool:
                lang_meta[r["id"]] = r
    no_perjob = len(role_pool) - len(lang_meta)
    print(f"[intersect] role_pool ∩ lang_phase1: {len(lang_meta):,}")
    print(f"[intersect] role_pool records WITHOUT lang_phase1 entry: {no_perjob:,} (no per-job description available)")

    # Stage 3 — apply polluted + chars > 0 filters
    polluted = sum(1 for r in lang_meta.values() if r.get("polluted"))
    empty = sum(1 for r in lang_meta.values() if (r.get("chars") or 0) == 0)
    eligible = [r for r in lang_meta.values() if not r.get("polluted") and (r.get("chars") or 0) > 0]
    print(f"[filter] polluted (≥30k chars per findings.md §11): {polluted:,}")
    print(f"[filter] empty (rendered chars == 0): {empty:,}")
    print(f"[filter] eligible (non-polluted, non-empty): {len(eligible):,}")

    # Stage 4 — chars >= 1500 (nav-breadcrumb floor, findings.md §8)
    short = sum(1 for r in eligible if (r.get("chars") or 0) < 1500)
    final_pool = [r for r in eligible if (r.get("chars") or 0) >= 1500]
    print(f"[filter] chars < 1500 (nav-breadcrumb pattern): {short:,}")
    print(f"[final pool] processable records: {len(final_pool):,}\n")

    # Cross-tabs over the final pool
    by_lang = Counter(r.get("primary_lang") or "(null)" for r in final_pool)
    by_seniority = Counter(r.get("seniority") or "(null)" for r in final_pool)
    by_top = Counter(role_pool[r["id"]]["role_category"][0] for r in final_pool)

    print("[final pool] by primary_lang (top 12):")
    for lang, n in by_lang.most_common(12):
        pct = 100 * n / max(len(final_pool), 1)
        print(f"  {lang}: {n} ({pct:.1f}%)")

    print("\n[final pool] by seniority:")
    seniority_order = [
        "internship", "entry_level", "associate",
        "mid_senior", "senior", "director",
        "vice_president", "cxo", "(null)",
    ]
    for s in seniority_order:
        if s in by_seniority:
            n = by_seniority[s]
            pct = 100 * n / max(len(final_pool), 1)
            print(f"  {s}: {n} ({pct:.1f}%)")

    print("\n[final pool] by top_level:")
    for tl, n in sorted(by_top.items()):
        print(f"  top_level={tl}: {n}")

    # Cross-tab seniority × language
    print("\n[final pool] seniority × language (en vs non-en):")
    crosstab: dict[tuple[str, str], int] = defaultdict(int)
    for r in final_pool:
        s = r.get("seniority") or "(null)"
        is_en = "en" if r.get("primary_lang") == "en" else "non-en"
        crosstab[(s, is_en)] += 1
    print(f"  {'tier':<16} {'en':>6} {'non-en':>8} {'total':>7} {'senior%':>8}")
    print(f"  {'-'*16} {'-'*6} {'-'*8} {'-'*7} {'-'*8}")
    en_total = 0
    nonen_total = 0
    for s in seniority_order:
        en = crosstab.get((s, "en"), 0)
        nonen = crosstab.get((s, "non-en"), 0)
        if en + nonen == 0:
            continue
        en_total += en
        nonen_total += nonen
        total = en + nonen
        senior_pct_in_tier = 100 * en / max(total, 1)
        print(f"  {s:<16} {en:>6} {nonen:>8} {total:>7} {senior_pct_in_tier:>7.1f}%")
    print(f"  {'-'*16} {'-'*6} {'-'*8} {'-'*7}")
    print(f"  {'TOTAL':<16} {en_total:>6} {nonen_total:>8} {en_total+nonen_total:>7}")

    # Summary: senior% projection
    senior_tiers = {"mid_senior", "senior", "director", "vice_president", "cxo"}
    senior_count = sum(by_seniority.get(s, 0) for s in senior_tiers)
    print(f"\n[summary] senior+ share of final pool: {senior_count}/{len(final_pool)} = {100*senior_count/max(len(final_pool),1):.1f}%")
    print(f"[summary] (v1 EN-only sample was 87% senior+; the drop reflects non-EN records skewing junior per findings.md §13)")


if __name__ == "__main__":
    main()
