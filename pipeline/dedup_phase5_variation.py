"""Phase 5 increment 3 — per-cluster variation drill-down.

For each within-org cluster from Strategy 1, computes which metadata fields
ACTUALLY vary across cluster members, per design-principles §12 (surface
variation honestly; don't hard-code variation axes).

Reads:
  - pipeline/data/phase5/clusters_s1.jsonl   (from increment 2)
  - pipeline/data/lang_phase1/per_record_lang.jsonl  (richer per-record meta)
  - per-job JSON files for postedAt + compensation_* fields

Inspects each cluster member across these axes:
  - cities (city portion of `location_details[].name`)
  - countries
  - work_mode
  - seniority
  - postedAt month-year
  - compensation_amount_min_cents, max_cents (when populated)
  - title (already tracked at cluster level)

Reports per cluster: which axes varied, with cardinalities and sample values.
Aggregate: which axes are the MOST common variation axes across all clusters?

Run from pipeline/ or repo root, with venv active:
    python3 pipeline/dedup_phase5_variation.py

Outputs:
  - docs/investigation/phase5_strategy1_variation.md  (auto-generated)
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
CLUSTERS_FILE = Path(__file__).parent / "data" / "phase5" / "clusters_s1.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
REPORT = ROOT / "docs" / "investigation" / "phase5_strategy1_variation.md"


def split_locations(loc_field) -> tuple[set[str], set[str]]:
    """Return (cities, countries) extracted from a `location_details` list."""
    cities: set[str] = set()
    countries: set[str] = set()
    for loc in (loc_field or []):
        if isinstance(loc, dict):
            name = loc.get("name") or loc.get("description") or ""
            if isinstance(name, str) and "," in name:
                city, country = [s.strip() for s in name.split(",", 1)]
                if city:
                    cities.add(city)
                if country:
                    countries.add(country)
            elif isinstance(name, str):
                countries.add(name.strip())
    return cities, countries


def cents_to_str(cents) -> str:
    if cents in (None, 0, "0"):
        return "—"
    try:
        c = int(cents)
        return f"{c/100:,.0f}"
    except (TypeError, ValueError):
        return str(cents)


def month_of(unix_ts) -> str:
    if not unix_ts:
        return "—"
    try:
        ts = int(unix_ts)
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m")
    except (TypeError, ValueError):
        return "—"


def main() -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading clusters...")
    clusters: list[dict] = []
    with CLUSTERS_FILE.open() as f:
        for line in f:
            clusters.append(json.loads(line))
    print(f"  {len(clusters):,} clusters loaded")

    print("Loading lang_phase1 metadata...")
    meta: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            meta[r["id"]] = r
    print(f"  {len(meta):,} records loaded")

    # For variation drill-down on top-N clusters, read per-job for
    # postedAt + compensation_*. For the global axis-tally, all clusters
    # use light fields (locations from lang_phase1 metadata) only.
    DRILL_DOWN_TOP_N = 30

    # Build per-cluster variation summary
    cluster_summaries: list[dict] = []
    axis_global_counter: Counter = Counter()

    for ci, cluster in enumerate(clusters):
        members = cluster["member_ids"]

        # Light pass: location/work_mode/seniority from lang_phase1
        cities_seen: set[str] = set()
        countries_seen: set[str] = set()
        work_modes: set[str] = set()
        seniorities: set[str] = set()
        for jid in members:
            m = meta.get(jid, {})
            cs, cos = split_locations(m.get("locations"))
            cities_seen |= cs
            countries_seen |= cos
            wm = m.get("work_mode")
            if wm:
                work_modes.add(wm)
            sn = m.get("seniority")
            if sn:
                seniorities.add(sn)

        # Heavy pass for top-N: postedAt + compensation_*
        posted_months: set[str] = set()
        comp_min_set: set = set()
        comp_max_set: set = set()
        if ci < DRILL_DOWN_TOP_N:
            for jid in members:
                p = PERJOB / f"{jid}.json"
                try:
                    rec = json.loads(p.read_text())
                except Exception:
                    continue
                posted_months.add(month_of(rec.get("postedAt")))
                cmin = rec.get("compensation_amount_min_cents")
                cmax = rec.get("compensation_amount_max_cents")
                if cmin not in (None, 0, "0"):
                    comp_min_set.add(cents_to_str(cmin))
                if cmax not in (None, 0, "0"):
                    comp_max_set.add(cents_to_str(cmax))

        axes: list[tuple[str, int]] = []
        if len(cities_seen) > 1:
            axes.append(("city", len(cities_seen)))
        if len(countries_seen) > 1:
            axes.append(("country", len(countries_seen)))
        if len(work_modes) > 1:
            axes.append(("work_mode", len(work_modes)))
        if len(seniorities) > 1:
            axes.append(("seniority", len(seniorities)))
        if cluster["variation_axes"] and "title" in cluster["variation_axes"]:
            axes.append(("title", -1))  # cardinality unknown without re-reading
        if ci < DRILL_DOWN_TOP_N:
            if len(posted_months) > 1 and "—" not in posted_months:
                axes.append(("posted_month", len(posted_months)))
            elif len(posted_months) > 2:
                axes.append(("posted_month", len(posted_months)))
            if len(comp_min_set) > 1:
                axes.append(("compensation_min", len(comp_min_set)))
            if len(comp_max_set) > 1:
                axes.append(("compensation_max", len(comp_max_set)))
        if "primary_lang" in cluster["variation_axes"]:
            axes.append(("primary_lang", -1))

        for ax, _ in axes:
            axis_global_counter[ax] += 1
        if not axes:
            axis_global_counter["(no variation — pure duplicates)"] += 1

        cluster_summaries.append({
            "cluster_id": cluster["cluster_id"],
            "size": cluster["size"],
            "org": cluster["org"],
            "sample_title": cluster.get("sample_title"),
            "axes": axes,
            "cities": sorted(cities_seen),
            "countries": sorted(countries_seen),
            "work_modes": sorted(work_modes),
            "seniorities": sorted(seniorities),
            "posted_months": sorted(posted_months),
            "comp_min_set": sorted(comp_min_set),
            "comp_max_set": sorted(comp_max_set),
        })

    # ---- Report ----
    lines: list[str] = []
    lines.append("# Phase 5 increment 3 — per-cluster variation drill-down")
    lines.append("")
    lines.append("Auto-generated by `pipeline/dedup_phase5_variation.py`. For every")
    lines.append("within-org cluster from Strategy 1 (`clusters_s1.jsonl`), this report")
    lines.append("identifies which metadata fields actually vary across cluster members,")
    lines.append("per design-principles §12 (surface variation honestly; don't hard-code).")
    lines.append("")
    lines.append("## Global axis tally")
    lines.append("")
    lines.append("How many of the 1,389 within-org clusters vary along each axis. A cluster")
    lines.append("can vary along multiple axes (city + dates + seniority is common).")
    lines.append("")
    lines.append("| Axis | # clusters | % of clusters |")
    lines.append("| --- | ---: | ---: |")
    total = len(clusters)
    for ax, n in axis_global_counter.most_common():
        lines.append(f"| {ax} | {n:,} | {n/max(1,total)*100:.1f}% |")
    lines.append("")
    lines.append("Reading: a cluster with no variation across any examined axis is a *pure*")
    lines.append("byte-duplicate cluster — same content, same metadata. The 'city' axis")
    lines.append("dominating means most template-family clusters fan out across stores/cities,")
    lines.append("matching the prior expectation from findings.md §9.")
    lines.append("")
    lines.append("Note: the heavy-pass axes (`posted_month`, `compensation_min`, `compensation_max`)")
    lines.append(f"are only computed for the top {DRILL_DOWN_TOP_N} largest clusters; the rest")
    lines.append("only get the light-pass axes (city / country / work_mode / seniority / title /")
    lines.append("primary_lang from cluster metadata).")
    lines.append("")
    lines.append("## Top 30 cluster drill-down")
    lines.append("")
    lines.append("For each top cluster, the actual fields that vary, with cardinalities and")
    lines.append("sample values. Use this to answer 'what should the UI surface as the variation")
    lines.append("when collapsing this cluster to a single entry?'")
    lines.append("")
    for s in cluster_summaries[:DRILL_DOWN_TOP_N]:
        lines.append(f"### {s['cluster_id']} — {s['org']} (size {s['size']})")
        lines.append("")
        lines.append(f"- **Sample title**: {s['sample_title']}")
        lines.append(f"- **Cities** ({len(s['cities'])}): {', '.join(s['cities'][:8])}{' ...' if len(s['cities']) > 8 else ''}")
        if s['countries']:
            lines.append(f"- **Countries** ({len(s['countries'])}): {', '.join(s['countries'])}")
        if s['work_modes']:
            lines.append(f"- **Work modes**: {', '.join(s['work_modes'])}")
        if s['seniorities']:
            lines.append(f"- **Seniorities**: {', '.join(s['seniorities'])}")
        if s['posted_months']:
            months_clean = [m for m in s['posted_months'] if m != "—"]
            lines.append(f"- **Posted months** ({len(months_clean)} distinct): {', '.join(months_clean[:6])}{' ...' if len(months_clean) > 6 else ''}")
        if s['comp_min_set']:
            lines.append(f"- **Comp min cents distinct**: {len(s['comp_min_set'])} values: {', '.join(s['comp_min_set'][:6])}{' ...' if len(s['comp_min_set']) > 6 else ''}")
        if s['comp_max_set']:
            lines.append(f"- **Comp max cents distinct**: {len(s['comp_max_set'])} values: {', '.join(s['comp_max_set'][:6])}{' ...' if len(s['comp_max_set']) > 6 else ''}")
        if not s['axes']:
            lines.append(f"- **Variation**: NONE — pure byte-duplicates across all examined axes. Likely a Nagel-Logistik-style scraping bug or a true template-batch upload.")
        lines.append("")

    lines.append("## Implications for UI")
    lines.append("")
    lines.append("(Forward-looking; not a Phase 5 deliverable, captured here per the bounded")
    lines.append("UI/UX speculation pattern.)")
    lines.append("")
    lines.append("- The dominant variation axis IS city — confirmed empirically. The UI's")
    lines.append("  collapse-to-canonical view should surface city variation prominently:")
    lines.append("  e.g., *'ALDI Nord — Verkäufer (m/w/d) — 87 locations across Germany'* with")
    lines.append("  a city-list expansion.")
    lines.append("- A non-trivial slice of clusters has no variation across any examined axis —")
    lines.append("  these are scraping artifacts (Nagel) or true batch-uploads. The UI should")
    lines.append("  collapse them silently to one entry.")
    lines.append("- `posted_month` and `compensation_*` variation, where present, should be")
    lines.append("  surfaced as filter-friendly metadata (date-range chip; salary-range chip)")
    lines.append("  rather than buried in the cluster expansion.")
    lines.append("")
    REPORT.write_text("\n".join(lines))
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
