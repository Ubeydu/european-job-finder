"""Phase 5 increment 2 — Strategy 1 within-org clustering.

Reads pipeline/data/phase5/per_record_dedup.jsonl produced by increment 1.
Groups records by (org, hash_normalized), drops singletons, and emits:

  - pipeline/data/phase5/clusters_s1.jsonl  (one row per cluster, gitignored)
  - docs/investigation/phase5_strategy1_clusters.md  (auto-generated report)

Per design-principles §11 (relevance > volume) and §12 (surface variation
honestly), this script does NOT pre-decide which fields constitute the
"variation axis" — it computes per-cluster which metadata fields differ
across members and reports whichever fields actually vary.

Also computes a small **cross-org side report**: records with identical
`hash_normalized` but different `org`. Per the Phase 5 design discussion,
the within-org clusters are the high-signal primary pass; cross-org dupes
are surfaced separately for spot-checking.

Run from pipeline/ or repo root, with venv active:
    python3 pipeline/dedup_phase5_cluster.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
IN_JSONL = Path(__file__).parent / "data" / "phase5" / "per_record_dedup.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "phase5"
OUT_CLUSTERS = OUT_DIR / "clusters_s1.jsonl"
REPORT = ROOT / "docs" / "investigation" / "phase5_strategy1_clusters.md"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    # Load per-record rows
    rows: list[dict] = []
    skipped: Counter = Counter()
    with IN_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("skipped_reason"):
                skipped[r["skipped_reason"]] += 1
                continue
            if not r.get("hash_normalized"):
                skipped["no_hash"] += 1
                continue
            rows.append(r)

    print(f"Loaded {len(rows):,} hashable records (skipped: {dict(skipped)})")

    # Group within-org by hash_normalized
    by_org_hash: dict[tuple[str, str], list[dict]] = defaultdict(list)
    by_hash_only: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        org = r.get("org") or "(unknown_org)"
        h = r["hash_normalized"]
        by_org_hash[(org, h)].append(r)
        by_hash_only[h].append(r)

    within_org_clusters = [
        members for (key, members) in by_org_hash.items() if len(members) >= 2
    ]
    within_org_clusters.sort(key=lambda c: -len(c))

    # Cross-org side report: same hash_normalized across different orgs
    cross_org_clusters = []
    for h, members in by_hash_only.items():
        orgs = {(m.get("org") or "(unknown_org)") for m in members}
        if len(orgs) >= 2 and len(members) >= 2:
            cross_org_clusters.append((h, members, orgs))
    cross_org_clusters.sort(key=lambda x: -len(x[1]))

    # Per-org totals: how much of each org's corpus is in clusters?
    org_total: Counter = Counter()
    org_in_cluster: Counter = Counter()
    for r in rows:
        org = r.get("org") or "(unknown_org)"
        org_total[org] += 1
    for cluster in within_org_clusters:
        org = cluster[0].get("org") or "(unknown_org)"
        org_in_cluster[org] += len(cluster)

    # Variation analysis per cluster: which metadata fields differ?
    # Available per-record fields from increment 1 output:
    #   id, org, title, primary_lang, chars_rendered, chars_normalized,
    #   hash_full, hash_normalized
    # We learn variation across: title, primary_lang, hash_full
    # (a hash_full split inside one hash_normalized cluster means stripping
    # WAS what merged the variants — that's the dedup signal at work).
    def variation_axes(members: list[dict]) -> list[str]:
        axes: list[str] = []
        if len({m.get("title") for m in members}) > 1:
            axes.append("title")
        if len({m.get("primary_lang") for m in members}) > 1:
            axes.append("primary_lang")
        if len({m.get("hash_full") for m in members}) > 1:
            axes.append("hash_full")
        return axes

    # Emit clusters jsonl
    with OUT_CLUSTERS.open("w") as fout:
        for cluster_idx, members in enumerate(within_org_clusters):
            row = {
                "cluster_id": f"s1_{cluster_idx:06d}",
                "size": len(members),
                "org": members[0].get("org") or "(unknown_org)",
                "hash_normalized": members[0]["hash_normalized"],
                "variation_axes": variation_axes(members),
                "member_ids": [m["id"] for m in members],
                "sample_title": members[0].get("title"),
                "primary_langs": sorted({m.get("primary_lang") for m in members}),
            }
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Wrote {len(within_org_clusters):,} within-org clusters -> {OUT_CLUSTERS}")

    # ---- Report ----
    n_records_clustered = sum(len(c) for c in within_org_clusters)
    n_canonicals = len(within_org_clusters)
    n_redundant = n_records_clustered - n_canonicals  # records that would collapse

    cluster_size_dist: Counter = Counter(len(c) for c in within_org_clusters)

    lines: list[str] = []
    lines.append("# Phase 5 increment 2 — Strategy 1 within-org clusters")
    lines.append("")
    lines.append("Auto-generated by `pipeline/dedup_phase5_cluster.py`. Re-run after")
    lines.append("any change to the increment-1 stripping pipeline.")
    lines.append("")
    lines.append("## Headline")
    lines.append("")
    lines.append(f"- Hashable records: **{len(rows):,}**")
    lines.append(f"- Within-org clusters (size >=2): **{n_canonicals:,}**")
    lines.append(f"- Records in clusters: **{n_records_clustered:,}**")
    lines.append(f"- Redundant records (would collapse to canonicals): **{n_redundant:,}** ({n_redundant/max(1,len(rows))*100:.1f}% of corpus)")
    if within_org_clusters:
        lines.append(f"- Largest cluster: **{len(within_org_clusters[0]):,} records** (org: `{within_org_clusters[0][0].get('org')}`)")
    lines.append("")
    lines.append("## Cluster-size histogram (within-org)")
    lines.append("")
    lines.append("| Cluster size | # clusters | # records |")
    lines.append("| ---: | ---: | ---: |")
    for size in sorted(cluster_size_dist):
        n_c = cluster_size_dist[size]
        lines.append(f"| {size} | {n_c:,} | {size * n_c:,} |")
    lines.append("")

    lines.append("## Top 30 largest within-org clusters")
    lines.append("")
    lines.append("| Rank | Size | Org | Sample title | Variation axes | Langs |")
    lines.append("| ---: | ---: | --- | --- | --- | --- |")
    for rank, members in enumerate(within_org_clusters[:30], 1):
        org = members[0].get("org") or "(unknown_org)"
        title = (members[0].get("title") or "")[:80].replace("|", "\\|")
        axes = ", ".join(variation_axes(members)) or "(none — bytewise duplicates)"
        langs = ", ".join(sorted({m.get("primary_lang") or "?" for m in members}))
        lines.append(f"| {rank} | {len(members):,} | {org[:40]} | {title} | {axes} | {langs} |")
    lines.append("")

    lines.append("## Top 20 orgs by clustered-record share")
    lines.append("")
    lines.append("Orgs whose corpus has the most redundancy. `share` = clustered / org_total.")
    lines.append("")
    lines.append("| Rank | Org | Total records | In clusters | Share |")
    lines.append("| ---: | --- | ---: | ---: | ---: |")
    org_share = sorted(
        ((org, org_total[org], org_in_cluster[org]) for org in org_total if org_in_cluster[org] > 0),
        key=lambda x: -x[2],
    )
    for rank, (org, total, in_cl) in enumerate(org_share[:20], 1):
        share = in_cl / max(1, total)
        lines.append(f"| {rank} | {org[:50]} | {total:,} | {in_cl:,} | {share*100:.1f}% |")
    lines.append("")

    lines.append("## Variation axes summary")
    lines.append("")
    lines.append("How many clusters vary along each axis (clusters can list multiple).")
    lines.append("")
    axis_counter: Counter = Counter()
    for cluster in within_org_clusters:
        axes = variation_axes(cluster)
        if not axes:
            axis_counter["(none — bytewise duplicates)"] += 1
        for ax in axes:
            axis_counter[ax] += 1
    lines.append("| Axis | # clusters |")
    lines.append("| --- | ---: |")
    for ax, n in axis_counter.most_common():
        lines.append(f"| {ax} | {n:,} |")
    lines.append("")
    lines.append("Reading: a cluster with `(none — bytewise duplicates)` means all members produced the same `hash_full` (rendered text identical before stripping). A cluster with `hash_full` listed means stripping (city/date/pay/numbers) is what merged variants — exactly the Strategy 1 mechanic at work.")
    lines.append("")

    lines.append("## Cross-org side report")
    lines.append("")
    lines.append(f"Records sharing `hash_normalized` across multiple orgs: **{sum(len(m) for _,m,_ in cross_org_clusters):,}** records in **{len(cross_org_clusters):,}** cross-org hash groups. Surfaced as a side report — these are NOT in the within-org clusters above.")
    lines.append("")
    if cross_org_clusters:
        lines.append("Top 10 cross-org groups:")
        lines.append("")
        lines.append("| Rank | Records | # orgs | Orgs | Sample title |")
        lines.append("| ---: | ---: | ---: | --- | --- |")
        for rank, (h, members, orgs) in enumerate(cross_org_clusters[:10], 1):
            sample_title = (members[0].get("title") or "")[:60].replace("|", "\\|")
            org_list = ", ".join(sorted(orgs))[:60]
            lines.append(f"| {rank} | {len(members):,} | {len(orgs):,} | {org_list} | {sample_title} |")
        lines.append("")
        lines.append("Spot-check these groups by hand to decide whether they are (a) genuine cross-org reposts (e.g., an agency reposting a client's JD), (b) ATS boilerplate matches (Workday/SmartRecruiters scaffolding that survived stripping), or (c) something else.")
    else:
        lines.append("No cross-org duplicates — every clustered hash is contained within a single org.")
    lines.append("")

    lines.append("## Next step")
    lines.append("")
    lines.append("Increment 3: per-cluster variation drill-down. For the top-30 clusters, emit the actual fields that vary across members (cities, post dates, salary numbers if any, the difference between hash_full variants). Increment 4: MinHash on the residue (records NOT in any S1 cluster) to find near-duplicates that exact-hash misses.")
    lines.append("")
    REPORT.write_text("\n".join(lines))
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
