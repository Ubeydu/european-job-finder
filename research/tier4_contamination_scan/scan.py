"""Tier-4 contamination scan — empirical evidence for issue #39.

Scans the listing-page JSONs to find `location_details[]` entries whose
`name` ends in a non-Tier-4 country (e.g., "Republic, PA, USA" inside a
Tier-4-tagged Czech record). Quantifies the contamination at three levels:

  Bucket A — all city-shaped entries are Tier-4 (no action needed)
  Bucket B — SOME city-shaped entries are non-Tier-4 (filter those entries; keep record)
  Bucket C — ALL city-shaped entries are non-Tier-4 (record should be dropped entirely)

City-shaped entries = those whose `area_type` is one of:
  locality, postal_town, sublocality_level_1, sublocality_level_2,
  neighborhood, administrative_area_level_1/2/3.

Filter-meta entries (continent / global / political) are excluded from the
contamination check — they're handled separately by T18's typeahead-population
rules and never reach the typeahead anyway.

Stdlib only. Run from project root:

    python3 research/tier4_contamination_scan/scan.py

Outputs:
  - research/tier4_contamination_scan/data/scan_results.json
  - research/tier4_contamination_scan/data/contaminated_records_sample.jsonl
  - docs/investigation/tier4_contamination.md

Mirrors the structure of `research/data_claims_audit.py`.
"""
from __future__ import annotations

import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
LISTINGS_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
OUTDIR = Path(__file__).parent / "data"
REPORT_PATH = ROOT / "docs" / "investigation" / "tier4_contamination.md"
SEED = 42

# ─── Canonical Tier-4 country list ─────────────────────────────────────────
# 32 countries: EU (27) + EEA (Iceland, Liechtenstein, Norway) + CH + UK.
# Per docs/findings.md §10.
TIER4 = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia",
    "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
    "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia",
    "Slovenia", "Spain", "Sweden",
    "Iceland", "Liechtenstein", "Norway",
    "Switzerland", "United Kingdom",
}

# Build a lowercase-keyed alias map: lowercase variants → canonical name.
# Every Tier-4 country is its own alias (lower→canonical).
_ALIAS_TO_CANONICAL: dict[str, str] = {c.lower(): c for c in TIER4}

# Explicit Tier-4 aliases observed (or plausibly observable) in the corpus.
_TIER4_ALIASES = {
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "great britain": "United Kingdom",
    "czech republic": "Czechia",
    "republic of ireland": "Ireland",
}
_ALIAS_TO_CANONICAL.update(_TIER4_ALIASES)

# Known non-Tier-4 alias map (collapses the "USA" / "usa" / "United States"
# variants into one row in the leaked-countries report; this is presentation
# polish only — the contamination verdict is the same either way).
_NON_TIER4_ALIASES: dict[str, str] = {
    "usa": "USA",
    "u.s.a.": "USA",
    "united states": "USA",
    "united states of america": "USA",
    "us": "USA",
}

# Strip leading digits + whitespace from country segment (e.g. postal-code
# prefix patterns like "2220 Hungary" → "Hungary", "3397 Hungary").
_LEADING_DIGITS_RE = re.compile(r"^\d+\s+")

# Collapse weird whitespace (tabs, non-breaking spaces, multi-space) to one space.
_WHITESPACE_RE = re.compile(r"\s+")

# area_types that should be CHECKED for country contamination.
# (Other area_types — continent/global/political — are filter-meta and
# excluded from the contamination check entirely.)
CITY_SHAPED_TYPES = {
    "locality",
    "postal_town",
    "sublocality_level_1",
    "sublocality_level_2",
    "neighborhood",
    "administrative_area_level_1",
    "administrative_area_level_2",
    "administrative_area_level_3",
}

# area_types that are filter-meta (always passed through; never contamination).
META_TYPES = {"continent", "global", "political"}


# ─── Country normalization ─────────────────────────────────────────────────


def normalize_country(raw: str | None) -> tuple[str | None, bool, bool]:
    """Normalize a raw country string and classify Tier-4 membership.

    Returns a 3-tuple: (canonical_name, is_tier4, was_rescued).

    - canonical_name: capitalized canonical form (e.g. "United Kingdom",
      "Hungary", "USA"); for unknown values, returns the cleaned-up raw
      form WITHOUT case-normalization (preserves visibility into how
      messy the corpus is).
    - is_tier4: True iff the normalized form maps to one of the 32 Tier-4
      countries.
    - was_rescued: True iff normalization changed the input — useful for
      diagnostics ("how many entries did we recover by normalizing?").

    Returns (None, False, False) on empty / unparseable input.
    """
    if not raw:
        return None, False, False

    # 1. Unicode NFC normalize (handle accented characters consistently)
    s = unicodedata.normalize("NFC", raw)

    # 2. Replace weird whitespace with a single space, then trim
    s = _WHITESPACE_RE.sub(" ", s).strip()

    # 3. Strip leading postal-code prefix (e.g. "2220 Hungary" → "Hungary")
    s_after_prefix = _LEADING_DIGITS_RE.sub("", s)

    if not s_after_prefix:
        return None, False, False

    # 4. Lowercase for alias lookup
    s_lower = s_after_prefix.lower()

    # 5. Tier-4 lookup
    if s_lower in _ALIAS_TO_CANONICAL:
        canonical = _ALIAS_TO_CANONICAL[s_lower]
        # was_rescued = anything we did beyond the trivial "this string already matches its canonical form"
        was_rescued = canonical != raw
        return canonical, True, was_rescued

    # 6. Non-Tier-4 alias (USA variants etc.)
    if s_lower in _NON_TIER4_ALIASES:
        canonical = _NON_TIER4_ALIASES[s_lower]
        return canonical, False, canonical != raw

    # 7. Unknown — return cleaned-up raw form, preserve case
    return s_after_prefix, False, s_after_prefix != raw


def is_tier4(country_name: str | None) -> bool:
    """Convenience wrapper — accepts a raw country string and returns Tier-4 verdict."""
    _, tier4, _ = normalize_country(country_name)
    return tier4


# ─── Inline self-tests (run at top of main(), fail fast) ──────────────────


def _run_self_tests() -> None:
    """Exercise normalize_country() against representative cases. Fails fast."""
    cases: list[tuple[str | None, str | None, bool]] = [
        # (input, expected_canonical, expected_is_tier4)
        ("Germany", "Germany", True),
        ("germany", "Germany", True),
        ("GERMANY", "Germany", True),
        ("Germany ", "Germany", True),
        (" Germany", "Germany", True),
        ("United Kingdom", "United Kingdom", True),
        ("uk", "United Kingdom", True),
        ("UK", "United Kingdom", True),
        ("U.K.", "United Kingdom", True),
        ("Great Britain", "United Kingdom", True),
        ("Czech Republic", "Czechia", True),
        ("Czechia", "Czechia", True),
        ("2220 Hungary", "Hungary", True),
        ("3000 Hungary", "Hungary", True),
        ("3397 Hungary", "Hungary", True),
        ("Hungary", "Hungary", True),
        ("hungary", "Hungary", True),
        ("USA", "USA", False),
        ("usa", "USA", False),
        ("United States", "USA", False),
        ("United States of America", "USA", False),
        ("Brazil", "Brazil", False),
        ("Canada", "Canada", False),
        ("", None, False),
        ("  ", None, False),
        (None, None, False),
        # Unknown stays as-found (case preserved); used for surfacing corpus diversity
        ("brazil", "brazil", False),
    ]
    for raw, expected_canonical, expected_tier4 in cases:
        got_canonical, got_tier4, _ = normalize_country(raw)
        assert got_canonical == expected_canonical, (
            f"normalize_country({raw!r}) -> canonical {got_canonical!r}, expected {expected_canonical!r}"
        )
        assert got_tier4 == expected_tier4, (
            f"normalize_country({raw!r}) -> is_tier4 {got_tier4}, expected {expected_tier4}"
        )


# ─── Loading ────────────────────────────────────────────────────────────────


def load_listings() -> dict[int, dict]:
    """Concat all listing pages; dedupe by id."""
    listings: dict[int, dict] = {}
    for fp in sorted(LISTINGS_DIR.glob("page-*.json")):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for job in (d.get("results") or {}).get("jobs") or []:
            jid = job.get("id")
            if jid is None:
                continue
            listings[int(jid)] = job
    return listings


# ─── Country parsing ────────────────────────────────────────────────────────


def extract_country_segment(name: str | None) -> str | None:
    """Last comma-separated segment of a location_details entry's `name`.
    Returns None for empty/unparseable input. Does NOT normalize — that's
    `normalize_country()`'s job."""
    if not name:
        return None
    parts = [p.strip() for p in name.split(",") if p.strip()]
    if not parts:
        return None
    return parts[-1]


# ─── Per-record classification ─────────────────────────────────────────────


def classify_record(job: dict) -> dict:
    """Classify one record by its location_details contamination state.

    Returns a dict with:
      - bucket: 'A' (all clean) | 'B' (mixed) | 'C' (all contaminated) | 'NA' (no city-shaped entries)
      - total_entries: int
      - meta_entries: int (continent/global/political — passed through)
      - city_shaped_entries: int (the ones we evaluate)
      - tier4_entries: int (city-shaped + Tier-4)
      - non_tier4_entries: int (city-shaped + non-Tier-4)
      - leaked_countries: list of country names (the contamination set per record)
      - non_tier4_examples: list of dicts (entry name + area_type + parsed country)
    """
    location_details = job.get("location_details") or []
    total = len(location_details)
    meta = 0
    tier4_count = 0
    non_tier4_count = 0
    leaked: list[str] = []
    non_tier4_examples: list[dict] = []
    # rescued_countries[raw] = canonical — for diagnostics. Tracks normalization wins.
    rescued: list[tuple[str, str]] = []

    for entry in location_details:
        atype = entry.get("area_type")
        name = entry.get("name")

        if atype in META_TYPES:
            meta += 1
            continue

        if atype not in CITY_SHAPED_TYPES and atype != "country":
            # Unknown area_type — log but don't classify
            continue

        # 'country' area_type: name IS the country.
        # city-shaped area_type: country is the LAST comma-segment of name.
        raw_country = (name or "").strip() if atype == "country" else extract_country_segment(name)
        canonical, tier4, was_rescued = normalize_country(raw_country)

        if canonical is None:
            continue

        if was_rescued and tier4:
            rescued.append((raw_country or "", canonical))

        if tier4:
            tier4_count += 1
        else:
            non_tier4_count += 1
            leaked.append(canonical)
            non_tier4_examples.append({
                "name": name,
                "area_type": atype,
                "raw_country": raw_country,
                "canonical_country": canonical,
            })

    city_shaped = tier4_count + non_tier4_count

    if city_shaped == 0:
        bucket = "NA"
    elif non_tier4_count == 0:
        bucket = "A"
    elif tier4_count == 0:
        bucket = "C"
    else:
        bucket = "B"

    return {
        "bucket": bucket,
        "total_entries": total,
        "meta_entries": meta,
        "city_shaped_entries": city_shaped,
        "tier4_entries": tier4_count,
        "non_tier4_entries": non_tier4_count,
        "leaked_countries": leaked,
        "non_tier4_examples": non_tier4_examples,
        "rescued": rescued,
    }


# ─── Main scan ─────────────────────────────────────────────────────────────


def main() -> None:
    print("Running self-tests on normalize_country()...")
    _run_self_tests()
    print("  → all self-tests pass")

    OUTDIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    print(f"Loading listings from {LISTINGS_DIR}...")
    listings = load_listings()
    print(f"  → {len(listings):,} unique records")

    bucket_counts: Counter[str] = Counter()
    leaked_country_counter: Counter[str] = Counter()
    contaminated_records: list[dict] = []
    bucket_C_records: list[dict] = []
    leaked_entries_total = 0
    leaked_by_area_type: Counter[str] = Counter()
    # raw → canonical pairs that got rescued; counted for the diagnostics section
    rescued_counter: Counter[tuple[str, str]] = Counter()

    print(f"Scanning {len(listings):,} records...")
    for jid, job in listings.items():
        c = classify_record(job)
        bucket_counts[c["bucket"]] += 1
        leaked_entries_total += c["non_tier4_entries"]
        for country in c["leaked_countries"]:
            leaked_country_counter[country] += 1
        for ex in c["non_tier4_examples"]:
            leaked_by_area_type[ex["area_type"]] += 1
        for raw, canonical in c["rescued"]:
            rescued_counter[(raw, canonical)] += 1

        if c["bucket"] in ("B", "C"):
            contaminated_records.append({
                "id": jid,
                "title": job.get("title"),
                "bucket": c["bucket"],
                "tier4_entries": c["tier4_entries"],
                "non_tier4_entries": c["non_tier4_entries"],
                "leaked_countries": c["leaked_countries"],
                "non_tier4_examples": c["non_tier4_examples"],
            })
        if c["bucket"] == "C":
            bucket_C_records.append({
                "id": jid,
                "title": job.get("title"),
                "leaked_countries": c["leaked_countries"],
                "all_entries": [
                    {"name": e.get("name"), "area_type": e.get("area_type")}
                    for e in (job.get("location_details") or [])
                ],
            })

    # Stratified sample for hand spot-check: 30 from bucket B + all of bucket C (or up to 30)
    rng = random.Random(SEED)
    sample_b = rng.sample(
        [r for r in contaminated_records if r["bucket"] == "B"],
        min(30, len([r for r in contaminated_records if r["bucket"] == "B"])),
    )
    sample_c = bucket_C_records[:30]  # all (or first 30 if more)

    # ─── Write structured output ─────────────────────────────────────
    results = {
        "n_records": len(listings),
        "bucket_counts": dict(bucket_counts),
        "bucket_pcts": {k: round(100 * v / len(listings), 2) for k, v in bucket_counts.items()},
        "leaked_entries_total": leaked_entries_total,
        "leaked_by_area_type": dict(leaked_by_area_type.most_common()),
        "top_leaked_countries": leaked_country_counter.most_common(20),
        "all_leaked_countries": dict(leaked_country_counter.most_common()),
        "n_contaminated_records": len(contaminated_records),
        "n_bucket_C_records": len(bucket_C_records),
        "rescued_normalizations": [
            {"raw": raw, "canonical": canonical, "count": count}
            for (raw, canonical), count in rescued_counter.most_common()
        ],
        "n_rescued_entries": sum(rescued_counter.values()),
    }
    (OUTDIR / "scan_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    with (OUTDIR / "contaminated_records_sample.jsonl").open("w", encoding="utf-8") as f:
        for r in sample_b + sample_c:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ─── Write markdown report ────────────────────────────────────────
    write_report(results, sample_b, sample_c)

    print(f"\nReport: {REPORT_PATH}")
    print(f"Structured: {OUTDIR / 'scan_results.json'}")
    print(f"Sample: {OUTDIR / 'contaminated_records_sample.jsonl'} ({len(sample_b) + len(sample_c)} records)")


def write_report(
    results: dict,
    sample_b: list[dict],
    sample_c: list[dict],
) -> None:
    n = results["n_records"]
    bucket = results["bucket_counts"]
    pct = results["bucket_pcts"]

    lines: list[str] = []
    lines.append("# Tier-4 contamination scan — `location_details` per-entry country audit")
    lines.append("")
    lines.append(
        "Auto-generated by `research/tier4_contamination_scan/scan.py`. "
        "Run `python3 research/tier4_contamination_scan/scan.py` to regenerate. Read-only."
    )
    lines.append("")
    lines.append(
        "Empirical evidence for [issue #39](https://github.com/Ubeydu/imaginejobs/issues/39): "
        "how widespread is non-Tier-4 contamination in `location_details[]` entries inside "
        "Tier-4-tagged records?"
    )
    lines.append("")
    lines.append(f"**Total records scanned**: {n:,}")
    lines.append("")

    lines.append("## TL;DR")
    lines.append("")
    lines.append("Per-record classification:")
    lines.append("")
    lines.append("| Bucket | Meaning | Records | % of corpus |")
    lines.append("| --- | --- | ---: | ---: |")
    lines.append(
        f"| **A** | All city-shaped `location_details` entries are Tier-4 (no filter action) | "
        f"{bucket.get('A', 0):,} | {pct.get('A', 0)}% |"
    )
    lines.append(
        f"| **B** | SOME entries are non-Tier-4, some are Tier-4 (drop contaminated entries; keep record) | "
        f"{bucket.get('B', 0):,} | {pct.get('B', 0)}% |"
    )
    lines.append(
        f"| **C** | ALL city-shaped entries are non-Tier-4 (record should be DROPPED — likely API-filter leak) | "
        f"{bucket.get('C', 0):,} | {pct.get('C', 0)}% |"
    )
    lines.append(
        f"| **NA** | Record has no city-shaped entries (only meta-tags like `country`/`continent`/`global`) | "
        f"{bucket.get('NA', 0):,} | {pct.get('NA', 0)}% |"
    )
    lines.append("")
    lines.append(
        f"**Total contaminated entries**: {results['leaked_entries_total']:,} non-Tier-4 entries across "
        f"{results['n_contaminated_records']:,} records (buckets B + C combined)."
    )
    lines.append("")

    lines.append("## Top 20 leaked countries")
    lines.append("")
    lines.append(
        "Counts are after canonical-name normalization — `usa` / `United States` / `U.S.A.` "
        "all collapse to `USA`; postal-code-prefixed names like `2220 Hungary` are recognized "
        "as `Hungary` (Tier-4) and so are NOT in this table."
    )
    lines.append("")
    lines.append("| Country | Records affected |")
    lines.append("| --- | ---: |")
    for country, count in results["top_leaked_countries"]:
        lines.append(f"| {country} | {count:,} |")
    lines.append("")

    lines.append("## Contamination by `area_type`")
    lines.append("")
    lines.append("| `area_type` | Non-Tier-4 entries |")
    lines.append("| --- | ---: |")
    for atype, count in results["leaked_by_area_type"].items():
        lines.append(f"| `{atype}` | {count:,} |")
    lines.append("")

    lines.append("## Diagnostic — names rescued by normalization")
    lines.append("")
    lines.append(
        f"**{results['n_rescued_entries']:,} entries** were correctly identified as Tier-4 only "
        f"because of the normalization rules (case-folding, postal-code-prefix stripping, alias map). "
        f"Without normalization, all of these would have been false-positive contamination flags."
    )
    lines.append("")
    rescued = results["rescued_normalizations"]
    if rescued:
        # Show top 30 distinct raw → canonical pairs
        lines.append("Top 30 distinct rescue patterns:")
        lines.append("")
        lines.append("| Raw form (in corpus) | Normalized to | Occurrences |")
        lines.append("| --- | --- | ---: |")
        for r in rescued[:30]:
            raw_display = (r["raw"] or "").replace("|", "/")[:60]
            lines.append(f"| `{raw_display}` | {r['canonical']} | {r['count']:,} |")
        if len(rescued) > 30:
            lines.append("")
            lines.append(f"… plus {len(rescued) - 30} additional rescue patterns "
                         f"(see `data/scan_results.json` for the full list).")
        lines.append("")
    else:
        lines.append("(no rescues — corpus is clean; nothing required normalization)")
        lines.append("")

    lines.append("## Bucket B — sample of 30 records (random, seed=42)")
    lines.append("")
    lines.append(
        "These records have a mix of Tier-4 and non-Tier-4 entries. The filter at "
        "import time should drop the contaminated entries and keep the rest."
    )
    lines.append("")
    if sample_b:
        lines.append("| id | Title | Tier-4 entries | Non-Tier-4 entries | Leaked countries |")
        lines.append("| ---: | --- | ---: | ---: | --- |")
        for r in sample_b:
            title = (r["title"] or "")[:60].replace("\n", " ").replace("|", "/")
            leaked = ", ".join(set(r["leaked_countries"]))
            lines.append(
                f"| {r['id']} | {title} | {r['tier4_entries']} | "
                f"{r['non_tier4_entries']} | {leaked} |"
            )
    else:
        lines.append("(no Bucket B records)")
    lines.append("")

    lines.append(f"## Bucket C — all {len(sample_c)} records shown")
    lines.append("")
    lines.append(
        "These records have **zero** Tier-4 city-shaped entries. They likely shouldn't be "
        "in the Tier-4 corpus at all — the API's country-level filter let them through "
        "(probably because their `searchable_locations` includes a Tier-4 country at the "
        "top level even though all the actual city/region entries are non-Tier-4)."
    )
    lines.append("")
    if sample_c:
        for r in sample_c:
            title = (r["title"] or "")[:120].replace("\n", " ")
            lines.append(f"### id={r['id']} — {title}")
            lines.append("")
            lines.append("Leaked countries: " + ", ".join(set(r["leaked_countries"])))
            lines.append("")
            lines.append("All `location_details` entries:")
            lines.append("")
            for e in r["all_entries"]:
                ename = (e["name"] or "")[:80]
                lines.append(f"- `{e['area_type']}`: {ename}")
            lines.append("")
    else:
        lines.append("(no Bucket C records — clean signal that the API filter is doing its job at corpus scale)")
    lines.append("")

    lines.append("## The proposed filter rule (for issue #30's import script)")
    lines.append("")
    lines.append("Pseudocode:")
    lines.append("")
    lines.append("```text")
    lines.append("for each location_details entry in a record:")
    lines.append("    if entry.area_type IN {continent, global, political}:")
    lines.append("        keep entry  # filter-meta; not contamination")
    lines.append("    else if entry.area_type == 'country':")
    lines.append("        country = entry.name (after alias normalization)")
    lines.append("        if country IN TIER4: keep")
    lines.append("        else: drop entry")
    lines.append("    else if entry.area_type IN city-shaped types:")
    lines.append("        country = LAST comma-separated segment of entry.name (alias-normalized)")
    lines.append("        if country IN TIER4: keep")
    lines.append("        else: drop entry")
    lines.append("    else:")
    lines.append("        log unknown area_type; keep")
    lines.append("")
    lines.append("# After filtering: if a record has zero entries left in city-shaped + country types,")
    lines.append("# flag it (for V1, drop entirely — it's a Bucket C record by definition).")
    lines.append("```")
    lines.append("")

    lines.append("## Canonical Tier-4 country list (for reference)")
    lines.append("")
    lines.append(
        "32 countries, per [docs/findings.md §10](../findings.md#10-board-composition-geographic-split-and-partner-feed-pattern). "
        "Aliases (`UK` → `United Kingdom`, `Czech Republic` → `Czechia`, `Republic of Ireland` → "
        "`Ireland`) are normalized at filter time."
    )
    lines.append("")
    lines.append("```text")
    lines.append(", ".join(sorted(TIER4)))
    lines.append("```")
    lines.append("")

    lines.append("## What this scan does NOT cover")
    lines.append("")
    lines.append(
        "- **Per-job `locations` field** — the listing-level `location_details[]` is the source of truth "
        "(per [data-fields.md](../reference/data-fields.md) `location_details` row). Per-job JSON's `locations` "
        "is just a flat string list and isn't the canonical structured data."
    )
    lines.append(
        "- **Records where `location_details` is empty** — those have no contamination by definition (Bucket NA above)."
    )
    lines.append(
        "- **Title-vs-`location_details` mismatch** ([the \"Lyon problem\"](../v1-design-log.md#t18--locationtype-design-pass)) "
        "is unrelated; that's records with city info ONLY in the title, not contamination."
    )
    lines.append("")

    lines.append("## Cross-references")
    lines.append("")
    lines.append("- [issue #39](https://github.com/Ubeydu/imaginejobs/issues/39) — the parent issue this scan answers")
    lines.append("- [issue #30](https://github.com/Ubeydu/imaginejobs/issues/30) — the import script that consumes this filter rule")
    lines.append("- [investigation/data_claims_audit.md](data_claims_audit.md) — the audit that surfaced the contamination via T18")
    lines.append("- [investigation/area_type_design_pass.md](area_type_design_pass.md) — the T18 hand-validation that found the first 2 contaminated records")
    lines.append("- [findings.md §10](../findings.md#10-board-composition-geographic-split-and-partner-feed-pattern) — the canonical Tier-4 scope definition")
    lines.append("- [v1-design-log.md T18](../v1-design-log.md#t18--locationtype-design-pass) — the design pass that this filter unblocks")
    lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
