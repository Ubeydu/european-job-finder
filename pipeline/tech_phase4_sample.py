"""Phase 4 increment 1 — sample tech-rich English descriptions for vocabulary discovery.

Builds a stratified sample of up to 500 descriptions from:
  - role_category top_level ∈ {1 Software & Data Engineering, 2 Data & Analytics}
  - primary_lang == "en"
  - polluted == false (per findings.md §11)
  - description rendered_chars > 0 (drops has_description=False records)

Reads:
  - pipeline/data/role_phase3/heuristic_classifications.jsonl
  - pipeline/data/lang_phase1/per_record_lang.jsonl
  - research/filtered_crawl/per_job/<id>.json (per-record description HTML)

Writes:
  - pipeline/data/tech_phase4/sample_500.jsonl  (gitignored)

Caveat surfaced in the report (and to be carried into 4a write-up):
  EN-only sampling biases toward `mid_senior+` MNCs per findings.md §13. Acceptable
  for tech-vocab discovery (richer stack mentions on senior roles); flag in the
  report so reader knows the discovery sample isn't representative of the whole
  software-job population.

Run from pipeline/ with venv active (no third-party deps required for sampling
itself, but lang_detect.render_text is a sibling module):

    python tech_phase4_sample.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from lang_detect import render_text

ROOT = Path(__file__).parent.parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
ROLE_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "tech_phase4"
OUT_JSONL = OUT_DIR / "sample_500.jsonl"

TARGET_TOP_LEVELS = {1, 2}  # Software & Data Eng, Data & Analytics
TARGET_LANG = "en"
SAMPLE_TARGET = 500
# Drop nav-breadcrumb-only records (e.g. Booking.com pattern, findings.md §8):
# the per-job page returns the site's nav menu rather than real description text.
# Real software JDs in the 50-description tactical sample (findings.md §5) all
# clear 2,375 chars; 1,500 is a safe floor that's well above the nav-only band.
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

    # Stage 2 — lang filter: primary_lang == "en" AND polluted == False AND chars > 0
    lang_filtered: list[int] = []
    skipped_polluted = 0
    skipped_lang = 0
    skipped_empty = 0
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            jid = r["id"]
            if jid not in role_pool:
                continue
            if r.get("polluted"):
                skipped_polluted += 1
                continue
            if r.get("primary_lang") != TARGET_LANG:
                skipped_lang += 1
                continue
            if (r.get("chars") or 0) <= 0:
                skipped_empty += 1
                continue
            lang_filtered.append(jid)
    print(f"[lang] after filters (en, !polluted, chars>0): {len(lang_filtered):,}")
    print(f"[lang]   skipped polluted: {skipped_polluted:,}")
    print(f"[lang]   skipped non-en: {skipped_lang:,}")
    print(f"[lang]   skipped empty: {skipped_empty:,}")

    # Stage 3 — load per-job HTML, render text, take up to SAMPLE_TARGET
    # Sort by id ascending for determinism (oldest tech jobs first; could be
    # changed to descending for newest-first if more current vocab is preferred).
    lang_filtered.sort()
    sample_records: list[dict] = []
    missing_perjob = 0
    rendered_empty = 0
    skipped_short = 0
    for jid in lang_filtered:
        if len(sample_records) >= SAMPLE_TARGET:
            break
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
        sample_records.append({
            "id": jid,
            "title": role_rec.get("title") or pj.get("title"),
            "stripped_title": role_rec.get("stripped_title"),
            "organization_name": (pj.get("organization") or {}).get("name"),
            "role_category": role_rec.get("role_category"),
            "category_path": role_rec.get("category_path"),
            "seniority": role_rec.get("seniority") or pj.get("seniority"),
            "primary_lang": TARGET_LANG,
            "description_chars": len(desc_text),
            "description_text": desc_text,
        })

    print(f"[sample] missing/null per-job records: {missing_perjob:,}")
    print(f"[sample] rendered empty: {rendered_empty:,}")
    print(f"[sample] skipped <{MIN_DESCRIPTION_CHARS} chars (nav-breadcrumb pattern): {skipped_short:,}")
    print(f"[sample] final size: {len(sample_records):,}")

    # Distribution within the sample
    from collections import Counter
    by_top = Counter(r["role_category"][0] for r in sample_records)
    by_leaf = Counter(tuple(r["role_category"]) for r in sample_records)
    by_seniority = Counter(r.get("seniority") or "(null)" for r in sample_records)
    print("\n[distribution] top-level:")
    for tl, n in sorted(by_top.items()):
        print(f"  top_level={tl}: {n}")
    print("\n[distribution] leaf (top 10):")
    for leaf, n in by_leaf.most_common(10):
        print(f"  {leaf}: {n}")
    print("\n[distribution] seniority:")
    for s, n in by_seniority.most_common():
        print(f"  {s}: {n}")

    with OUT_JSONL.open("w") as f:
        for r in sample_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT_JSONL.relative_to(ROOT)} ({len(sample_records):,} records)")


if __name__ == "__main__":
    sys.exit(main())
