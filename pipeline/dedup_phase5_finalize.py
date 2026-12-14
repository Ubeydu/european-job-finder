"""Phase 5 increment 5 — merge S1 + S2 clusters and compute final
dedup_canonical_id per record.

Reads:
  - pipeline/data/phase5/clusters_s1.jsonl       (Strategy 1 within-org exact)
  - pipeline/data/phase5/clusters_s2_t085.jsonl  (Strategy 2 MinHash >=0.85)
  - pipeline/data/phase5/per_record_dedup.jsonl  (full record list incl. skipped)

Output:
  - pipeline/data/phase5/per_record_dedup_final.jsonl  (gitignored)

Per-record final shape:
  {
    "id": int,
    "org": str,
    "title": str,
    "primary_lang": str | null,
    "dedup_canonical_id": int | null,    # null for singletons OR canonical-of-cluster
    "cluster_strategy": "s1" | "s2_t085" | null,
    "cluster_size": int,                  # 1 for singletons
    "is_canonical": bool,                 # True for canonical record of a cluster (or singleton)
    "skipped_reason": str | null,
  }

Canonicalization rule: lowest member id wins (deterministic, no metadata
preference needed; per design-principles §11 the canonical choice is a
UI implementation detail, not a quality-of-data decision).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent
PHASE5 = Path(__file__).parent / "data" / "phase5"
DEDUP_JSONL = PHASE5 / "per_record_dedup.jsonl"
S1_JSONL = PHASE5 / "clusters_s1.jsonl"
S2_JSONL = PHASE5 / "clusters_s2_t085.jsonl"
OUT_JSONL = PHASE5 / "per_record_dedup_final.jsonl"
REPORT = ROOT / "docs" / "investigation" / "phase5_final.md"


def main() -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading per-record dedup data...")
    records: dict[int, dict] = {}
    with DEDUP_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            records[r["id"]] = r
    print(f"  {len(records):,} records")

    # id -> (canonical_id, strategy, cluster_size)
    assignment: dict[int, tuple[int, str, int]] = {}

    print("Reading S1 clusters...")
    n_s1 = 0
    with S1_JSONL.open() as f:
        for line in f:
            c = json.loads(line)
            members = sorted(c["member_ids"])
            canonical = members[0]
            for m in members:
                if m not in assignment:
                    assignment[m] = (canonical, "s1", len(members))
            n_s1 += 1
    print(f"  {n_s1:,} S1 clusters")

    print("Reading S2 clusters (threshold=0.85)...")
    n_s2 = 0
    n_s2_overlap_warn = 0
    with S2_JSONL.open() as f:
        for line in f:
            c = json.loads(line)
            members = sorted(c["member_ids"])
            # S2 was run on the residue (non-S1 records), so no overlap is expected.
            # Still defensively check.
            if any(m in assignment for m in members):
                n_s2_overlap_warn += 1
                # Skip — keep S1 assignment authoritative.
                continue
            canonical = members[0]
            for m in members:
                assignment[m] = (canonical, "s2_t085", len(members))
            n_s2 += 1
    print(f"  {n_s2:,} S2 clusters (overlap warnings: {n_s2_overlap_warn})")

    # Write final jsonl
    n_canonical_of_cluster = 0
    n_redundant = 0
    n_singleton = 0
    n_skipped = 0

    strategy_counter: Counter = Counter()

    with OUT_JSONL.open("w") as fout:
        for jid, r in records.items():
            skip = r.get("skipped_reason")
            if skip:
                row = {
                    "id": jid,
                    "org": r.get("org") or "",
                    "title": r.get("title") or "",
                    "primary_lang": r.get("primary_lang"),
                    "dedup_canonical_id": None,
                    "cluster_strategy": None,
                    "cluster_size": 1,
                    "is_canonical": True,  # treat as its own canonical
                    "skipped_reason": skip,
                }
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_skipped += 1
                continue

            assigned = assignment.get(jid)
            if assigned is None:
                # Singleton (not in any cluster)
                row = {
                    "id": jid,
                    "org": r.get("org") or "",
                    "title": r.get("title") or "",
                    "primary_lang": r.get("primary_lang"),
                    "dedup_canonical_id": None,
                    "cluster_strategy": None,
                    "cluster_size": 1,
                    "is_canonical": True,
                    "skipped_reason": None,
                }
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                n_singleton += 1
                continue

            canonical, strategy, size = assigned
            is_canonical = (jid == canonical)
            row = {
                "id": jid,
                "org": r.get("org") or "",
                "title": r.get("title") or "",
                "primary_lang": r.get("primary_lang"),
                "dedup_canonical_id": None if is_canonical else canonical,
                "cluster_strategy": strategy,
                "cluster_size": size,
                "is_canonical": is_canonical,
                "skipped_reason": None,
            }
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
            strategy_counter[strategy] += 1
            if is_canonical:
                n_canonical_of_cluster += 1
            else:
                n_redundant += 1

    print(f"Wrote {OUT_JSONL}")
    print(f"  canonical-of-cluster: {n_canonical_of_cluster:,}")
    print(f"  redundant (point to canonical): {n_redundant:,}")
    print(f"  singleton: {n_singleton:,}")
    print(f"  skipped (polluted/empty/no_hash): {n_skipped:,}")

    # ---- Report ----
    total = len(records)
    in_cluster = n_canonical_of_cluster + n_redundant
    surviving = n_canonical_of_cluster + n_singleton + n_skipped
    s1_records = strategy_counter["s1"]
    s2_records = strategy_counter["s2_t085"]

    lines: list[str] = []
    lines.append("# Phase 5 — final dedup result")
    lines.append("")
    lines.append("Auto-generated by `pipeline/dedup_phase5_finalize.py`. The deliverable")
    lines.append("of Phase 5 — per-record `dedup_canonical_id` populated for the entire")
    lines.append("Tier-4 corpus, with strategy attribution.")
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    lines.append(f"- Total records: **{total:,}**")
    lines.append(f"- Records in some cluster (size >= 2): **{in_cluster:,}** ({in_cluster/max(1,total)*100:.1f}%)")
    lines.append(f"  - via Strategy 1 (within-org exact hash): **{s1_records:,}**")
    lines.append(f"  - via Strategy 2 (within-org MinHash >= 0.85): **{s2_records:,}**")
    lines.append(f"- Canonical-of-cluster records: **{n_canonical_of_cluster:,}**")
    lines.append(f"- Redundant records (would collapse to canonicals): **{n_redundant:,}**")
    lines.append(f"- Singleton records (no duplicates found): **{n_singleton:,}**")
    lines.append(f"- Skipped (polluted/empty/no_hash; treated as own canonical): **{n_skipped:,}**")
    lines.append("")
    lines.append(f"**Surviving canonicals + singletons + skipped: {surviving:,}** ({surviving/max(1,total)*100:.1f}% of corpus).")
    lines.append("That is the size of the de-duplicated corpus the UI presents to candidates,")
    lines.append("post-filter. The redundant set ({:,} records, {:.1f}% of corpus) collapses to".format(n_redundant, n_redundant/max(1,total)*100))
    lines.append("its canonical when displayed; the cluster expansion remains accessible per")
    lines.append("design-principles §11 (server-side hiding is forbidden — dedup is a UI/UX")
    lines.append("concern, not a data concern).")
    lines.append("")
    lines.append("## Strategy attribution")
    lines.append("")
    lines.append("| Strategy | Records in clusters |")
    lines.append("| --- | ---: |")
    lines.append(f"| s1 (within-org exact hash) | {s1_records:,} |")
    lines.append(f"| s2_t085 (within-org MinHash >= 0.85) | {s2_records:,} |")
    lines.append(f"| **Total clustered** | **{s1_records + s2_records:,}** |")
    lines.append("")
    lines.append("## Canonical-id rule")
    lines.append("")
    lines.append("Within each cluster, the lowest `id` member is the canonical. Other")
    lines.append("members carry `dedup_canonical_id = <canonical_id>`. The canonical and")
    lines.append("singletons carry `dedup_canonical_id = null` (so the UI can `WHERE")
    lines.append("dedup_canonical_id IS NULL` to fetch the de-duplicated set).")
    lines.append("")
    lines.append("## Per-record output schema")
    lines.append("")
    lines.append("Written to `pipeline/data/phase5/per_record_dedup_final.jsonl` (gitignored).")
    lines.append("")
    lines.append("```json")
    lines.append("{")
    lines.append('  "id": 12345678,')
    lines.append('  "org": "Deutsche Post",')
    lines.append('  "title": "Postbote für Pakete und Briefe (m/w/d)",')
    lines.append('  "primary_lang": "de",')
    lines.append('  "dedup_canonical_id": 12345670,')
    lines.append('  "cluster_strategy": "s2_t085",')
    lines.append('  "cluster_size": 191,')
    lines.append('  "is_canonical": false,')
    lines.append('  "skipped_reason": null')
    lines.append("}")
    lines.append("```")
    lines.append("")
    REPORT.write_text("\n".join(lines))
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
