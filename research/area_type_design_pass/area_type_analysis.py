"""area_type design pass — read-only empirical investigation for T18.

Answers 5 design questions about how V1's typeahead and radius slider should
handle the `location_details[].area_type` field, given the 12-value enum
surfaced by the data-claims audit (check 13).

Stdlib only. Run from project root:

    python3 research/area_type_design_pass/area_type_analysis.py

Outputs:
  - research/area_type_design_pass/data/q1_coverage.json
  - research/area_type_design_pass/data/q2_collisions.jsonl
  - research/area_type_design_pass/data/q3_distortion.json
  - research/area_type_design_pass/data/q4_no_locality_sample.jsonl
  - research/area_type_design_pass/data/q5_chip_sample.jsonl

Mirrors the structure of `research/data_claims_audit.py` (the project's
preferred audit-script convention).
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
LISTINGS_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
OUTDIR = Path(__file__).parent / "data"
SEED = 42


# --------------------------------------------------------------------------- #
#  Loading
# --------------------------------------------------------------------------- #

def load_listings() -> dict[int, dict]:
    """Concat all listing pages; dedupe by id."""
    listings: dict[int, dict] = {}
    for fp in sorted(LISTINGS_DIR.glob("page-*.json")):
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        for job in (d.get("results") or {}).get("jobs") or []:
            jid = job.get("id")
            if jid is None:
                continue
            listings[int(jid)] = job
    return listings


_POINT_RE = re.compile(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)")


def parse_point(point_str: str | None) -> tuple[float, float] | None:
    """Parse 'POINT (lon lat)' WKT → (lat, lon). Returns None on failure."""
    if not point_str:
        return None
    m = _POINT_RE.search(point_str)
    if not m:
        return None
    try:
        lon, lat = float(m.group(1)), float(m.group(2))
    except ValueError:
        return None
    return (lat, lon)


def haversine_km(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """Great-circle distance between two (lat, lon) points in km."""
    lat1, lon1 = p1
    lat2, lon2 = p2
    R = 6371.0  # km
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


# --------------------------------------------------------------------------- #
#  Q1 — Typeahead population
# --------------------------------------------------------------------------- #

def q1_typeahead_population(listings: dict[int, dict]) -> dict:
    """Per area_type: distinct names + records reachable. Then coverage of
    increasingly inclusive 'include rules'."""
    distinct_names_per_type: dict[str, set[str]] = defaultdict(set)
    records_per_type: dict[str, set[int]] = defaultdict(set)
    name_record_index: dict[tuple[str, str], set[int]] = defaultdict(set)

    for jid, j in listings.items():
        for ld in (j.get("location_details") or []):
            at = ld.get("area_type") or "(null)"
            name = ld.get("name") or "(null)"
            distinct_names_per_type[at].add(name)
            records_per_type[at].add(jid)
            name_record_index[(at, name)].add(jid)

    n_listings = len(listings)
    per_type = []
    for at, names in distinct_names_per_type.items():
        recs = records_per_type[at]
        per_type.append({
            "area_type": at,
            "distinct_names": len(names),
            "records_reachable": len(recs),
            "pct_of_corpus": round(len(recs) / n_listings * 100, 2),
        })
    per_type.sort(key=lambda r: r["records_reachable"], reverse=True)

    # Include-rule scenarios
    rules = [
        ("locality only", {"locality"}),
        ("locality + postal_town", {"locality", "postal_town"}),
        ("locality + postal_town + admin_level_1", {"locality", "postal_town", "administrative_area_level_1"}),
        ("locality + postal_town + admin_1 + admin_2", {"locality", "postal_town", "administrative_area_level_1", "administrative_area_level_2"}),
        ("locality + postal_town + admin_1/2/3", {"locality", "postal_town", "administrative_area_level_1", "administrative_area_level_2", "administrative_area_level_3"}),
        ("locality + postal_town + admin_1/2/3 + sublocality_1", {"locality", "postal_town", "administrative_area_level_1", "administrative_area_level_2", "administrative_area_level_3", "sublocality_level_1"}),
        ("city-shaped + admin levels (no country/continent/global/political)",
         {"locality", "postal_town", "sublocality_level_1", "sublocality_level_2", "neighborhood",
          "administrative_area_level_1", "administrative_area_level_2", "administrative_area_level_3"}),
        ("everything except global/continent/political/country (still excludes those 'meta' tags)",
         {"locality", "postal_town", "sublocality_level_1", "sublocality_level_2", "neighborhood",
          "administrative_area_level_1", "administrative_area_level_2", "administrative_area_level_3"}),
    ]

    rule_table = []
    all_records = set(listings.keys())
    for label, include in rules:
        names_in_rule = set()
        records_reachable = set()
        for at in include:
            if at in distinct_names_per_type:
                names_in_rule.update(distinct_names_per_type[at])
                records_reachable.update(records_per_type[at])
        rule_table.append({
            "rule": label,
            "area_types": sorted(include),
            "distinct_typeahead_entries": len(names_in_rule),
            "records_reachable": len(records_reachable),
            "pct_of_corpus": round(len(records_reachable) / n_listings * 100, 2),
            "records_unreachable": len(all_records - records_reachable),
        })

    # Typeahead-list size at common prefixes
    prefixes = ["Berl", "Mun", "Par", "Mad", "Lis", "Ams", "Ber", "Lon", "Stoc", "Hels"]
    prefix_results = []
    for prefix in prefixes:
        results_per_rule: dict[str, list[tuple[str, str]]] = {}
        for label, include in rules[:5]:  # only first 5 rules — they're the realistic candidates
            matches = []
            for at in include:
                for name in distinct_names_per_type.get(at, set()):
                    if name.lower().startswith(prefix.lower()):
                        matches.append((at, name))
            results_per_rule[label] = sorted(set(matches))
        prefix_results.append({
            "prefix": prefix,
            "by_rule": {k: len(v) for k, v in results_per_rule.items()},
            "examples_locality_only": [n for (at, n) in results_per_rule["locality only"]][:5],
        })

    return {
        "n_listings": n_listings,
        "per_area_type": per_type,
        "rule_coverage": rule_table,
        "prefix_typeahead_size": prefix_results,
    }


# --------------------------------------------------------------------------- #
#  Q2 — Same-name disambiguation
# --------------------------------------------------------------------------- #

def q2_same_name_collisions(listings: dict[int, dict]) -> dict:
    name_to_types: dict[str, set[str]] = defaultdict(set)
    name_type_records: dict[tuple[str, str], int] = defaultdict(int)
    for j in listings.values():
        seen: set[tuple[str, str]] = set()
        for ld in (j.get("location_details") or []):
            at = ld.get("area_type") or "(null)"
            name = ld.get("name") or "(null)"
            name_to_types[name].add(at)
            seen.add((at, name))
        for at, name in seen:
            name_type_records[(at, name)] += 1

    total_distinct_names = len(name_to_types)
    colliding_names = {n: ts for n, ts in name_to_types.items() if len(ts) > 1}
    collision_size_dist: Counter = Counter()
    for ts in colliding_names.values():
        collision_size_dist[len(ts)] += 1

    collisions_sorted = sorted(
        colliding_names.items(),
        key=lambda kv: -sum(name_type_records.get((t, kv[0]), 0) for t in kv[1]),
    )

    sample_collisions = []
    for name, types in collisions_sorted[:15]:
        per_type = sorted(
            [(t, name_type_records.get((t, name), 0)) for t in types],
            key=lambda x: -x[1],
        )
        sample_collisions.append({"name": name, "per_type": per_type})

    return {
        "total_distinct_names": total_distinct_names,
        "colliding_names": len(colliding_names),
        "pct_colliding": round(len(colliding_names) / total_distinct_names * 100, 2),
        "collision_size_distribution": dict(collision_size_dist),
        "top_collisions": sample_collisions,
    }


# --------------------------------------------------------------------------- #
#  Q3 — Radius-slider distortion on non-locality picks
# --------------------------------------------------------------------------- #

# Reference city locations for distance probes (lat, lon)
REF_CITIES = {
    "Berlin": (52.520008, 13.404954),
    "Munich": (48.137154, 11.576124),
    "Hamburg": (53.551086, 9.993682),
    "Frankfurt": (50.110924, 8.682127),
    "Paris": (48.856613, 2.352222),
    "Lyon": (45.764043, 4.835659),
    "Marseille": (43.296482, 5.36978),
    "Madrid": (40.416775, -3.703790),
    "Barcelona": (41.385064, 2.173404),
    "Rome": (41.902782, 12.496366),
    "Milan": (45.464203, 9.189982),
    "London": (51.507351, -0.127758),
    "Stockholm": (59.329323, 18.068581),
    "Helsinki": (60.169857, 24.938379),
}


def q3_radius_distortion(listings: dict[int, dict]) -> dict:
    """For each non-locality area_type, sample 5 records and inspect their
    point. Specifically for country and continent/global, compute distance
    from the area's point to known cities in that area."""
    by_type_samples: dict[str, list[dict]] = defaultdict(list)
    by_type_unique_points: dict[str, dict[str, dict]] = defaultdict(dict)
    rng = random.Random(SEED)

    eligible_types = [
        "country", "continent", "global", "political",
        "administrative_area_level_1", "administrative_area_level_2",
        "administrative_area_level_3", "postal_town",
        "sublocality_level_1", "sublocality_level_2", "neighborhood",
    ]

    # Collect first-seen point per (area_type, name)
    for jid, j in listings.items():
        for ld in (j.get("location_details") or []):
            at = ld.get("area_type")
            if at not in eligible_types:
                continue
            name = ld.get("name") or "(null)"
            if name in by_type_unique_points[at]:
                continue
            pt = parse_point(ld.get("point"))
            by_type_unique_points[at][name] = {
                "name": name,
                "point": pt,
                "first_record_id": jid,
            }

    # Sample 5 unique-name entries per type
    for at, names_dict in by_type_unique_points.items():
        items = list(names_dict.values())
        n = min(5, len(items))
        if n == 0:
            continue
        by_type_samples[at] = rng.sample(items, n)

    # Country-level distortion: for each sampled country, compute distance from
    # the country's point to known cities in that country. We hard-code a small
    # mapping of country → expected cities.
    country_to_cities = {
        "Germany": ["Berlin", "Munich", "Hamburg", "Frankfurt"],
        "France": ["Paris", "Lyon", "Marseille"],
        "Spain": ["Madrid", "Barcelona"],
        "Italy": ["Rome", "Milan"],
        "United Kingdom": ["London"],
        "Sweden": ["Stockholm"],
        "Finland": ["Helsinki"],
    }

    country_distortion = []
    # Iterate over all country entries with known city mappings (not just the
    # random 5-sample, since most sampled countries won't have city mappings).
    for country_name, city_list in country_to_cities.items():
        entry = by_type_unique_points.get("country", {}).get(country_name)
        if entry is None or entry["point"] is None:
            continue
        per_city = []
        for city in city_list:
            city_pt = REF_CITIES.get(city)
            if not city_pt:
                continue
            d = haversine_km(entry["point"], city_pt)
            per_city.append({"city": city, "city_point": city_pt, "distance_km": round(d, 1)})
        country_distortion.append({
            "country_name": country_name,
            "country_point": entry["point"],
            "distance_to_cities": per_city,
        })

    # Continent / global distortion: same idea but across all REF_CITIES
    continent_distortion = []
    for at_meta in ["continent", "global"]:
        for entry in by_type_samples.get(at_meta, []):
            if not entry["point"]:
                continue
            distances = []
            for city, pt in REF_CITIES.items():
                d = haversine_km(entry["point"], pt)
                distances.append({"city": city, "distance_km": round(d, 1)})
            distances.sort(key=lambda r: r["distance_km"])
            continent_distortion.append({
                "area_type": at_meta,
                "name": entry["name"],
                "point": entry["point"],
                "min_distance_km": distances[0]["distance_km"] if distances else None,
                "max_distance_km": distances[-1]["distance_km"] if distances else None,
                "median_distance_km": distances[len(distances) // 2]["distance_km"] if distances else None,
                "examples": distances[:3] + distances[-2:],
            })

    return {
        "samples_by_area_type": {at: samples for at, samples in by_type_samples.items()},
        "country_distortion": country_distortion,
        "continent_distortion": continent_distortion,
    }


# --------------------------------------------------------------------------- #
#  Q4 — The 14.9% no-locality records
# --------------------------------------------------------------------------- #

def q4_no_locality(listings: dict[int, dict]) -> dict:
    no_locality_ids: set[int] = set()
    no_locality_area_types: Counter = Counter()
    records_with_locality = 0

    for jid, j in listings.items():
        types_in_record = {(ld.get("area_type") or "(null)") for ld in (j.get("location_details") or [])}
        if "locality" in types_in_record:
            records_with_locality += 1
        else:
            no_locality_ids.add(jid)
            for at in types_in_record:
                no_locality_area_types[at] += 1

    # Per-record best fallback area_type
    fallback_dist: Counter = Counter()
    fallback_priority = [
        "postal_town", "sublocality_level_1", "neighborhood",
        "administrative_area_level_3", "administrative_area_level_2",
        "administrative_area_level_1", "country", "continent", "global", "political",
    ]
    for jid in no_locality_ids:
        j = listings[jid]
        types = {(ld.get("area_type") or "(null)") for ld in (j.get("location_details") or [])}
        chosen = None
        for fb in fallback_priority:
            if fb in types:
                chosen = fb
                break
        fallback_dist[chosen or "(none)"] += 1

    # Sample 15 no-locality records for hand-inspection: list their full
    # location_details so a reviewer can judge whether roll-up makes sense.
    rng = random.Random(SEED)
    sample_n = min(15, len(no_locality_ids))
    sample_ids = rng.sample(sorted(no_locality_ids), sample_n) if no_locality_ids else []
    samples = []
    for jid in sample_ids:
        j = listings[jid]
        samples.append({
            "id": jid,
            "title": j.get("title"),
            "org": (j.get("organization") or {}).get("name"),
            "location_details": [
                {"name": ld.get("name"), "area_type": ld.get("area_type")}
                for ld in (j.get("location_details") or [])
            ],
        })

    return {
        "n_listings": len(listings),
        "records_with_locality": records_with_locality,
        "records_without_locality": len(no_locality_ids),
        "pct_without_locality": round(len(no_locality_ids) / len(listings) * 100, 2),
        "no_locality_area_type_counts": dict(no_locality_area_types.most_common()),
        "best_fallback_distribution": dict(fallback_dist.most_common()),
        "samples": samples,
    }


# --------------------------------------------------------------------------- #
#  Q5 — Result-card chip
# --------------------------------------------------------------------------- #

CHIP_PRIORITY = [
    "locality", "postal_town", "sublocality_level_1", "sublocality_level_2",
    "neighborhood", "administrative_area_level_3", "administrative_area_level_2",
    "administrative_area_level_1", "country", "continent", "global", "political", "(null)",
]


def chip_for(record_loc_details: list[dict]) -> tuple[str | None, str | None]:
    """Apply the priority rule, returning (name, area_type) of the chip."""
    by_type: dict[str, str] = {}
    for ld in record_loc_details or []:
        at = ld.get("area_type") or "(null)"
        if at not in by_type:
            by_type[at] = ld.get("name") or "(null)"
    for fb in CHIP_PRIORITY:
        if fb in by_type:
            return (by_type[fb], fb)
    return (None, None)


def q5_chip_priority(listings: dict[int, dict]) -> dict:
    multi_entry_records = []
    chip_dist: Counter = Counter()
    multi_type_records = 0

    for jid, j in listings.items():
        lds = j.get("location_details") or []
        if len(lds) <= 1:
            continue
        types = {(ld.get("area_type") or "(null)") for ld in lds}
        if len(types) <= 1:
            continue
        multi_type_records += 1
        chip_name, chip_at = chip_for(lds)
        chip_dist[chip_at] += 1
        multi_entry_records.append((jid, chip_at))

    # Sample 30 multi-entry records for hand-validation
    rng = random.Random(SEED)
    sample_n = min(30, len(multi_entry_records))
    sample_ids = [jid for jid, _ in rng.sample(multi_entry_records, sample_n)] if multi_entry_records else []
    samples = []
    for jid in sample_ids:
        j = listings[jid]
        lds = j.get("location_details") or []
        chip_name, chip_at = chip_for(lds)
        samples.append({
            "id": jid,
            "title": j.get("title"),
            "org": (j.get("organization") or {}).get("name"),
            "rule_chip_name": chip_name,
            "rule_chip_area_type": chip_at,
            "all_entries": [
                {"name": ld.get("name"), "area_type": ld.get("area_type")}
                for ld in lds
            ],
        })

    return {
        "multi_type_records": multi_type_records,
        "rule_chip_distribution": dict(chip_dist.most_common()),
        "samples": samples,
    }


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #

def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    print("Loading Tier-4 listings …")
    listings = load_listings()
    print(f"  {len(listings):,} unique listings")

    print("Q1 — typeahead population …")
    q1 = q1_typeahead_population(listings)
    (OUTDIR / "q1_coverage.json").write_text(json.dumps(q1, indent=2, ensure_ascii=False))

    print("Q2 — same-name collisions …")
    q2 = q2_same_name_collisions(listings)
    (OUTDIR / "q2_collisions.json").write_text(json.dumps(q2, indent=2, ensure_ascii=False))

    print("Q3 — radius distortion …")
    q3 = q3_radius_distortion(listings)
    (OUTDIR / "q3_distortion.json").write_text(json.dumps(q3, indent=2, ensure_ascii=False))

    print("Q4 — no-locality records …")
    q4 = q4_no_locality(listings)
    with (OUTDIR / "q4_no_locality_sample.jsonl").open("w") as f:
        for s in q4["samples"]:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    (OUTDIR / "q4_summary.json").write_text(json.dumps(
        {k: v for k, v in q4.items() if k != "samples"}, indent=2, ensure_ascii=False
    ))

    print("Q5 — chip priority …")
    q5 = q5_chip_priority(listings)
    with (OUTDIR / "q5_chip_sample.jsonl").open("w") as f:
        for s in q5["samples"]:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    (OUTDIR / "q5_summary.json").write_text(json.dumps(
        {k: v for k, v in q5.items() if k != "samples"}, indent=2, ensure_ascii=False
    ))

    # Console summary
    print("\n=== Q1 — per-area_type ===")
    print(f"{'area_type':<30}{'distinct_names':>18}{'records':>12}{'%':>8}")
    for r in q1["per_area_type"]:
        print(f"{r['area_type']:<30}{r['distinct_names']:>18,}{r['records_reachable']:>12,}{r['pct_of_corpus']:>7.1f}%")
    print("\n=== Q1 — rule coverage ===")
    for r in q1["rule_coverage"]:
        print(f"  {r['rule']:<70} → {r['records_reachable']:,} records ({r['pct_of_corpus']}%); {r['distinct_typeahead_entries']:,} typeahead entries")

    print(f"\n=== Q2 — name collisions ===")
    print(f"  {q2['colliding_names']:,} of {q2['total_distinct_names']:,} distinct names collide ({q2['pct_colliding']}%)")
    print(f"  size dist: {q2['collision_size_distribution']}")

    print(f"\n=== Q3 — country distortion ===")
    for c in q3["country_distortion"]:
        if c["distance_to_cities"]:
            distances = [r["distance_km"] for r in c["distance_to_cities"]]
            print(f"  {c['country_name']:<20} pt={c['country_point']} → cities {min(distances):.0f}–{max(distances):.0f} km away")

    print(f"\n=== Q4 — no-locality ===")
    print(f"  {q4['records_without_locality']:,} of {q4['n_listings']:,} ({q4['pct_without_locality']}%)")
    print(f"  best fallback: {q4['best_fallback_distribution']}")

    print(f"\n=== Q5 — chip priority ===")
    print(f"  multi-type records: {q5['multi_type_records']:,}")
    print(f"  chip dist: {q5['rule_chip_distribution']}")

    print(f"\nWrote artifacts to {OUTDIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
