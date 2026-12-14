"""Phase 4a Path B step T3 — build the extended v2 sample.

Combines the v2 base sample (sample_v2.jsonl, 583 records) with the tech-confirmed
junior additions from T2 (targeted_classifications.jsonl, top_level ∈ {1, 2}).

Filters applied to T2 additions are identical to v2 base (chars >= 1500, etc.) —
no separate junk handling needed since T1 already enforced these at inventory time.

Reads:
  - pipeline/data/tech_phase4/sample_v2.jsonl                     (T0 v2 base)
  - pipeline/data/tech_phase4/targeted_classifications.jsonl     (T2 LLM output)
  - research/filtered_crawl/per_job/<id>.json                    (descriptions)

Writes:
  - pipeline/data/tech_phase4/sample_v2_extended.jsonl  (gitignored)

Run from pipeline/, with venv active (no third-party deps required):

    python tech_phase4_sample_v2_extended.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lang_detect import render_text

ROOT = Path(__file__).parent.parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
BASE_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "sample_v2.jsonl"
T2_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "targeted_classifications.jsonl"
OUT_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "sample_v2_extended.jsonl"

MIN_DESCRIPTION_CHARS = 1500


def _parse_category_id(cat_id: str | None) -> tuple[int | None, int | None]:
    """Parse '1.5' → (1, 5). Returns (None, None) for OTHER / null / unparseable."""
    if not cat_id or "." not in cat_id:
        return None, None
    try:
        tl, leaf = cat_id.split(".", 1)
        return int(tl), int(leaf)
    except ValueError:
        return None, None


def main() -> None:
    if not BASE_JSONL.exists():
        print(f"ERROR: v2 base sample not found: {BASE_JSONL}", file=sys.stderr)
        sys.exit(1)
    if not T2_JSONL.exists():
        print(f"ERROR: T2 classifications not found: {T2_JSONL}", file=sys.stderr)
        sys.exit(1)

    # 1. Load v2 base sample (already curated, descriptions present)
    base_records: list[dict] = []
    with BASE_JSONL.open() as f:
        for line in f:
            base_records.append(json.loads(line))
    print(f"[base] v2 sample: {len(base_records):,} records")

    # 2. Load T2 classifications, filter to tech (top_level ∈ {1, 2})
    t2_tech: list[dict] = []
    t2_total = 0
    with T2_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            t2_total += 1
            tl, leaf = _parse_category_id(r.get("category_id"))
            if tl in (1, 2):
                t2_tech.append({
                    **r,
                    "_top_level": tl,
                    "_leaf": leaf,
                })
    print(f"[T2] total classifications: {t2_total:,}")
    print(f"[T2] tech-confirmed (top_level ∈ {{1,2}}): {len(t2_tech):,}")

    # 3. For each tech-confirmed candidate: load per-job, render description,
    #    apply chars >= MIN_DESCRIPTION_CHARS (T1 already filtered, but verify)
    additions: list[dict] = []
    missing_perjob = 0
    rendered_short = 0
    rendered_empty = 0
    for r in t2_tech:
        jid = r["id"]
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
            rendered_short += 1
            continue
        # Build a record matching v2 base shape, with role_category derived from T2 LLM
        category_path = f"(LLM-assigned) {r.get('leaf_name') or ''}".strip()
        additions.append({
            "id": jid,
            "title": r["title"],
            "stripped_title": None,  # not computed for T2 additions; not needed downstream
            "organization_name": (pj.get("organization") or {}).get("name"),
            "role_category": [r["_top_level"], r["_leaf"]] if r["_leaf"] is not None else [r["_top_level"]],
            "category_path": category_path,
            "seniority": r.get("seniority"),
            "primary_lang": r.get("primary_lang"),
            "description_chars": len(desc_text),
            "description_text": desc_text,
            "_source": "path_b_targeted",  # provenance tag for audit
        })

    print(f"[T2->additions] missing/null per-job: {missing_perjob:,}")
    print(f"[T2->additions] rendered empty: {rendered_empty:,}")
    print(f"[T2->additions] rendered <{MIN_DESCRIPTION_CHARS} chars: {rendered_short:,}")
    print(f"[T2->additions] usable additions: {len(additions):,}")

    # Tag base records with provenance for the audit trail
    for r in base_records:
        r.setdefault("_source", "v2_base")

    # 4. Combine
    extended = base_records + additions
    print(f"\n[extended] total records: {len(extended):,} ({len(base_records)} base + {len(additions)} additions)")

    # Distributions over the extended pool
    by_top = Counter(r["role_category"][0] for r in extended)
    by_seniority = Counter(r.get("seniority") or "(null)" for r in extended)
    by_lang = Counter(r.get("primary_lang") or "(null)" for r in extended)
    by_source = Counter(r.get("_source") for r in extended)

    print("\n[extended] by top_level:")
    for tl, n in sorted(by_top.items()):
        print(f"  top_level={tl}: {n}")
    print("\n[extended] by seniority:")
    seniority_order = ["internship", "entry_level", "associate", "mid_senior", "senior", "director", "vice_president", "cxo", "(null)"]
    for s in seniority_order:
        if s in by_seniority:
            print(f"  {s}: {by_seniority[s]}")
    print("\n[extended] by primary_lang (top 12):")
    for lang, n in by_lang.most_common(12):
        print(f"  {lang}: {n}")
    print("\n[extended] by source (provenance):")
    for s, n in by_source.items():
        print(f"  {s}: {n}")

    # Bias check: senior% before vs after
    senior_tiers = {"mid_senior", "senior", "director", "vice_president", "cxo"}
    senior_count = sum(by_seniority.get(s, 0) for s in senior_tiers)
    pct = 100 * senior_count / max(len(extended), 1)
    print(f"\n[bias check] senior+ in extended pool: {senior_count}/{len(extended)} = {pct:.1f}%")
    print(f"[bias check]   v1 EN-only baseline: 87.0%")
    print(f"[bias check]   v2 base only:        85.6%")
    print(f"[bias check]   v2 extended (now):   {pct:.1f}%  <- with Path B targeted additions")

    # Cross-tab seniority × source
    print("\n[bias check] seniority × source:")
    crosstab: dict[tuple[str, str], int] = defaultdict(int)
    for r in extended:
        s = r.get("seniority") or "(null)"
        src = r.get("_source") or "?"
        crosstab[(s, src)] += 1
    print(f"  {'tier':<14} {'v2_base':>9} {'path_b':>9} {'total':>7}")
    for s in seniority_order:
        b = crosstab.get((s, "v2_base"), 0)
        p = crosstab.get((s, "path_b_targeted"), 0)
        if b + p > 0:
            print(f"  {s:<14} {b:>9} {p:>9} {b+p:>7}")

    # Per-language non-EN breakdown of additions (for T4 smoke-test allocation)
    print("\n[T4 prep] non-EN additions by language (helps allocate the 20-record smoke test):")
    nonen_by_lang = Counter(
        r.get("primary_lang") for r in additions
        if r.get("primary_lang") and r.get("primary_lang") != "en"
    )
    nonen_base_by_lang = Counter(
        r.get("primary_lang") for r in base_records
        if r.get("primary_lang") and r.get("primary_lang") != "en"
    )
    all_nonen = sorted(set(nonen_by_lang) | set(nonen_base_by_lang))
    print(f"  {'lang':<6} {'base':>5} {'path_b':>7} {'total':>6}")
    for lang in all_nonen:
        b = nonen_base_by_lang.get(lang, 0)
        p = nonen_by_lang.get(lang, 0)
        print(f"  {lang:<6} {b:>5} {p:>7} {b+p:>6}")

    # Write extended sample
    with OUT_JSONL.open("w") as f:
        for r in extended:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT_JSONL.relative_to(ROOT)} ({len(extended):,} records)")


if __name__ == "__main__":
    sys.exit(main())
