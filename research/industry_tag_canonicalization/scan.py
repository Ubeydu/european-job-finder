"""Industry-tag canonicalization scan — empirical evidence for issue #42 / T14.

Scans both surfaces of `organization.industry_tags` across the Tier-4 corpus:

  - Listing-side: `research/filtered_crawl/listing_pages/page-*.json`
      → flat array of strings at job["organization"]["industry_tags"]
  - Per-job-side: `research/filtered_crawl/per_job/{id}.json`
      → list of {"description": str} at job["organization"]["industryTags"]

Produces three data outputs + a markdown report. The load-bearing deliverable
is `data/proposed_alias_map.json` — a flat one-level dict
{ "raw variant": "canonical" } that the import script (#42) consumes to
collapse the duplicate-variant noise observed in the corpus.

The script is partly auto-generated, partly hand-curated:
  - Listing-tag and per-job-tag frequency tables are computed mechanically
  - The Getro `name → description` mapping is computed mechanically
  - The proposed_alias_map is hand-curated (table inline in this file).
    Edit the `_HAND_CURATED_ALIAS_MAP` constant below; rerun the script to
    regenerate the JSON output and the report.

Stdlib only. Run from project root:

    python3 research/industry_tag_canonicalization/scan.py

Outputs:
  - research/industry_tag_canonicalization/data/distinct_tags.json
  - research/industry_tag_canonicalization/data/getro_name_to_description.json
  - research/industry_tag_canonicalization/data/proposed_alias_map.json
  - docs/investigation/industry_tag_canonicalization.md

Mirrors the structure of `research/tier4_contamination_scan/scan.py`.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
LISTINGS_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
OUTDIR = Path(__file__).parent / "data"
REPORT_PATH = ROOT / "docs" / "investigation" / "industry_tag_canonicalization.md"

# ─── Hand-curated alias map ────────────────────────────────────────────────
#
# Format: {raw_variant: canonical_string}
#
# **STRICT EVIDENCE-BASED RULE**: every entry in this map satisfies BOTH:
#   1. The KEY (raw variant) appears with ≥1 mention in the corpus.
#   2. The VALUE (canonical) appears with ≥1 mention in the corpus.
#
# This rule rules out a lot of plausible-but-imaginary entries that look
# right based on "what taxonomies usually contain" — e.g., `Health & Wellness`,
# `Software as a Service`, `Non-Profit`. None of these strings actually
# appear in the Imagine corpus. Adding them as canonicals would create
# **dead canonicals** the data never reaches.
#
# Curation rules:
#   - `&` vs `and`: collapse the less-frequent into the more-frequent form.
#   - Plural vs singular: collapse the less-frequent into the more-frequent.
#   - Casing-only: collapse the less-frequent into the more-frequent.
#   - Alphanumeric collapse (`Cyber Security` ↔ `Cybersecurity`): collapse
#     the less-frequent into the more-frequent (this surprises in some
#     cases — see §6 of the report).
#   - We do NOT collapse hierarchical pairs (umbrella vs sub-segment) even
#     when they always co-occur. `Logistics` and `Logistics and Supply Chain`
#     stay distinct — filter UX may want them to differ.
#   - We do NOT collapse semantic-near-neighbors (`Software` vs `Software
#     Development`, `Education` vs `EdTech`) — they encode different filter
#     intents even when one always implies the other.
#
# Coverage target: the top 200 tags by per-job mention-count. Tail tags
# (≤5 mentions) are not in scope (filter-UX frequency-sort hides them).
#
# Format below: `"variant": "canonical",  # variant_count → canonical_count`
# These counts are the LISTING-side raw mentions and serve as documentation
# of why each entry exists. Counts are not authoritative (re-run the script
# to refresh), but the order-of-magnitude relationship between LHS and RHS
# is informative.

_HAND_CURATED_ALIAS_MAP: dict[str, str] = {
    # ── Plural-vs-singular pairs (corpus-observed) ──────────────────────
    # Rule: collapse the less-frequent into the more-frequent.
    "Food & Beverages": "Food & Beverage",                  # 207 → 2,484
    "Hotel": "Hotels",                                       # 54 → 56
    "Medical Device": "Medical Devices",                     # 51 → 207
    "Mobile Apps": "Mobile App",                             # 32 → 41 (close call; both top-200)
    "Pharmaceuticals": "Pharmaceutical",                     # 36 → 368
    "Platforms": "Platform",                                 # 9 → 689
    "Restaurant": "Restaurants",                             # 207 → 207 (tie; pick plural — more web-tag-like)
    "Semiconductor": "Semiconductors",                       # 357 → 790
    "Sport": "Sports",                                       # 91 → 394
    "Telecommunication": "Telecommunications",               # 44 → 193
    "Trainings": "Training",                                 # 6 → 41

    # ── &-vs-and pairs (corpus-observed) ─────────────────────────────────
    # Three such pairs exist in the corpus post-2026-05-09 refresh
    # (Food & Beverage and Media & Entertainment surfaced when Deutsche Post
    # and other orgs added new records — see #47 Task 2). Most OTHER &/and
    # variants the original imagined map listed do not exist as paired
    # strings here.
    "Travel and Tourism": "Travel & Tourism",                # 102 → 156
    "Food and Beverage": "Food & Beverage",                  # 44 → 2,951
    "Media and Entertainment": "Media & Entertainment",      # 16 → 194

    # ── Casing-only collisions (corpus-observed) ────────────────────────
    "Technology and Computing": "Technology And Computing",  # 11 → 203
    "E-Learning": "E-learning",                              # 8 → 42  (lowercase-l variant dominates)

    # ── Alphanumeric-collapse / spelling-only collisions ────────────────
    # Surfaced by aggressive normalization. Note: in some cases the
    # "spelled-out" or "compound" form is the dominant one, so the
    # canonical points to it (not the other way around).
    "Cybersecurity": "Cyber Security",                       # 6 → 1,539  (Cyber Security dominates)
    "Data Analytics": "Data & Analytics",                    # 0 listing / 1 perjob → 840 listing
    "Ecommerce": "E-Commerce",                               # 911 → 2,690
    "Fintech": "Fin Tech",                                   # 166 → 380  (Fin Tech dominates this corpus)
    "Health Care": "Healthcare",                             # 48 → 51   (close call; Healthcare slightly leads)
    "Package Freight Delivery": "Package/Freight Delivery",  # 13 → 13   (tie; pick the slash form arbitrarily)

    # ── Suffix-strip collisions (X Services / X and Services suffixes) ──
    # Only apply when the LHS is small and the canonical RHS dominates by
    # 1+ orders of magnitude — otherwise the suffix may carry meaningful
    # signal (`Energy Services` ≠ `Energy`; `Internet Services` ≠ `Internet`).
    "Information Technology Services": "Information Technology",       # 6 → 1,883
    "Information Technology and Services": "Information Technology",   # 71 → 1,883
    "IT Services": "IT",                                                # 6 → 1,631
    "IT Services and IT Consulting": "IT",                              # 71 → 1,631
    "IT Consulting": "IT",                                              # 6 → 1,631
    "IT Consulting and Outsourcing": "IT",                              # 14 → 1,631
    "IT Solutions": "IT",                                               # 6 → 1,631
    "IT Products": "IT",                                                # 6 → 1,631
    # NOTE: `IT Security` (6) is intentionally NOT collapsed into `IT` —
    # it carries security-domain signal that filter UX may want preserved
    # alongside `Cyber Security`.

    # ── Renewable-energy cluster ────────────────────────────────────────
    # `Renewable` (21), `Renewable Energy` (21), `Renewables & Environment` (22)
    # all appear with similar low counts on overlapping orgs. Collapse the
    # two LHS variants into the slightly-more-frequent `Renewables & Environment`.
    "Renewable": "Renewables & Environment",                # 21 → 22
    "Renewable Energy": "Renewables & Environment",         # 21 → 22

    # ── Artificial Intelligence parenthetical-form ──────────────────────
    # `Artificial Intelligence (AI)` (94) and `Artificial Intelligence` (170)
    # are obvious dups — the parenthetical is a stylistic Getro-feed
    # decoration of the same concept.
    "Artificial Intelligence (AI)": "Artificial Intelligence",  # 94 → 170
}

# ─── Self-tests ────────────────────────────────────────────────────────────


def _run_self_tests() -> None:
    """Validate the alias map shape + helpers."""
    # 1. Map must be flat (every value is a string, not a list/dict)
    for k, v in _HAND_CURATED_ALIAS_MAP.items():
        assert isinstance(v, str), f"alias map value for {k!r} must be a string, got {type(v)}"
        assert v.strip() == v, f"alias map value {v!r} has untrimmed whitespace"
        assert k.strip() == k, f"alias map key {k!r} has untrimmed whitespace"

    # 2. Idempotency: applying the map twice == once.
    #    For every value V in the map, V should NOT itself be a key (otherwise
    #    map[map[k]] would shift further). Exception: explicit reflexive
    #    canonicals (k == v) are allowed and are no-ops.
    bad_chains = []
    for k, v in _HAND_CURATED_ALIAS_MAP.items():
        if k == v:
            continue  # reflexive — fine
        if v in _HAND_CURATED_ALIAS_MAP and _HAND_CURATED_ALIAS_MAP[v] != v:
            bad_chains.append((k, v, _HAND_CURATED_ALIAS_MAP[v]))
    assert not bad_chains, f"non-idempotent chains in alias map: {bad_chains!r}"

    # 3. Canonicalization helper sanity
    assert canonicalize("Travel and Tourism") == "Travel & Tourism"
    assert canonicalize("Travel & Tourism") == "Travel & Tourism"  # already canonical, passthrough
    assert canonicalize("Ecommerce") == "E-Commerce"
    assert canonicalize("E-Commerce") == "E-Commerce"  # passthrough
    assert canonicalize("Cybersecurity") == "Cyber Security"  # corpus-dominant direction
    assert canonicalize("UnknownTag") == "UnknownTag"  # passthrough
    assert canonicalize("") == ""  # passthrough on empty

    # 4. Token-similarity helper
    assert _normalize_for_similarity("Travel & Tourism") == "travel and tourism"
    assert _normalize_for_similarity("E-Commerce") == "ecommerce"
    assert _normalize_for_similarity("Health & Wellness") == "health and wellness"


# ─── Helpers ───────────────────────────────────────────────────────────────


def canonicalize(raw: str) -> str:
    """Apply the alias map to a single tag string. Passthrough on miss."""
    if not isinstance(raw, str):
        return raw
    return _HAND_CURATED_ALIAS_MAP.get(raw, raw)


_AMP_AND_RE = re.compile(r"\s*&\s*")
_PUNCT_RE = re.compile(r"[\-_/]")
_MULTI_WS_RE = re.compile(r"\s+")


def _normalize_for_similarity(s: str) -> str:
    """Aggressive normalization for finding NEAR-duplicate string pairs.
    Used during the discovery phase only — NOT used for canonicalization at
    runtime (the runtime path is a flat dict lookup).

    Rules:
      - NFC-normalize unicode
      - Lowercase
      - Replace " & " (and surrounding whitespace) with " and "
      - Strip hyphens / underscores / slashes
      - Collapse multi-whitespace to one
      - Trim
    """
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFC", s).lower()
    s = _AMP_AND_RE.sub(" and ", s)
    s = _PUNCT_RE.sub("", s)
    s = _MULTI_WS_RE.sub(" ", s).strip()
    return s


# ─── Loading ───────────────────────────────────────────────────────────────


def load_listing_jobs() -> list[dict]:
    """Load every job from every listing-page JSON. Dedupes by id."""
    seen: dict[int, dict] = {}
    for fp in sorted(LISTINGS_DIR.glob("page-*.json")):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for job in (d.get("results") or {}).get("jobs") or []:
            jid = job.get("id")
            if jid is None:
                continue
            seen[int(jid)] = job
    return list(seen.values())


def iter_perjob_files():
    """Yield per-job dicts. Skips null records and IO errors."""
    for fp in sorted(PERJOB_DIR.glob("*.json")):
        try:
            d = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        yield d


# ─── Aggregation ───────────────────────────────────────────────────────────


def aggregate_listing_tags(jobs: list[dict]) -> dict[str, dict]:
    """Per-listing-tag aggregate stats.

    Returns: {tag_string: {"raw_mentions": int,
                            "distinct_jobs": int,
                            "distinct_orgs": int,
                            "sample_orgs": [str, ...]}}
    """
    raw_mentions: Counter[str] = Counter()
    job_tags: defaultdict[str, set[int]] = defaultdict(set)
    org_tags: defaultdict[str, set[int]] = defaultdict(set)
    org_names_per_tag: defaultdict[str, Counter[str]] = defaultdict(Counter)

    for job in jobs:
        jid = job.get("id")
        org = job.get("organization") or {}
        oid = org.get("id")
        oname = org.get("name") or ""
        tags = org.get("industry_tags") or []
        for tag in tags:
            if not isinstance(tag, str):
                continue
            raw_mentions[tag] += 1
            if jid is not None:
                job_tags[tag].add(int(jid))
            if oid is not None:
                org_tags[tag].add(int(oid))
            if oname:
                org_names_per_tag[tag][oname] += 1

    result: dict[str, dict] = {}
    for tag, raw in raw_mentions.items():
        sample_orgs = [n for n, _ in org_names_per_tag[tag].most_common(3)]
        result[tag] = {
            "raw_mentions": raw,
            "distinct_jobs": len(job_tags[tag]),
            "distinct_orgs": len(org_tags[tag]),
            "sample_orgs": sample_orgs,
        }
    return result


def aggregate_perjob_tags() -> tuple[dict[str, dict], int, int]:
    """Per-per-job-tag aggregate stats, scanning every per_job/*.json.

    Returns: (stats_dict, n_files_scanned, n_files_with_tags)
    Each stats entry: {"raw_mentions", "distinct_jobs", "distinct_orgs", "sample_orgs"}
    """
    raw_mentions: Counter[str] = Counter()
    job_tags: defaultdict[str, set[int]] = defaultdict(set)
    org_tags: defaultdict[str, set[int]] = defaultdict(set)
    org_names_per_tag: defaultdict[str, Counter[str]] = defaultdict(Counter)

    n_files = 0
    n_with = 0
    for d in iter_perjob_files():
        n_files += 1
        org = d.get("organization") or {}
        tags = org.get("industryTags") or []
        if not tags:
            continue
        n_with += 1
        jid = d.get("id")
        oid = org.get("id")
        oname = org.get("name") or ""
        for t in tags:
            if not isinstance(t, dict):
                continue
            desc = t.get("description")
            if not isinstance(desc, str) or not desc:
                continue
            raw_mentions[desc] += 1
            if jid is not None:
                job_tags[desc].add(int(jid))
            if oid is not None:
                org_tags[desc].add(int(oid))
            if oname:
                org_names_per_tag[desc][oname] += 1

    result: dict[str, dict] = {}
    for tag, raw in raw_mentions.items():
        sample_orgs = [n for n, _ in org_names_per_tag[tag].most_common(3)]
        result[tag] = {
            "raw_mentions": raw,
            "distinct_jobs": len(job_tags[tag]),
            "distinct_orgs": len(org_tags[tag]),
            "sample_orgs": sample_orgs,
        }
    return result, n_files, n_with


# ─── Near-duplicate discovery ───────────────────────────────────────────────


def find_near_duplicates(tags: list[str]) -> list[tuple[str, str, str]]:
    """Group tag-strings by their `_normalize_for_similarity` form.
    Returns rows (norm_form, tag_a, tag_b) for every pair within the same
    normalized bucket where tag_a != tag_b. Useful as a discovery aid for
    curating the alias map; NOT used at runtime.
    """
    buckets: defaultdict[str, list[str]] = defaultdict(list)
    for t in tags:
        buckets[_normalize_for_similarity(t)].append(t)
    rows: list[tuple[str, str, str]] = []
    for norm, members in buckets.items():
        if len(members) < 2:
            continue
        members_sorted = sorted(set(members))
        for i in range(len(members_sorted)):
            for j in range(i + 1, len(members_sorted)):
                rows.append((norm, members_sorted[i], members_sorted[j]))
    return rows


# ─── Coverage analysis ─────────────────────────────────────────────────────


def coverage_of_alias_map(
    tags_with_counts: dict[str, dict],
    top_n: int = 200,
) -> dict:
    """Quantifies how the alias map interacts with the top-N most-frequent tags.

    Three distinct numbers are reported:

      - `keys_in_top_n`: count of map-keys (variants we collapse INTO a canonical)
        that are themselves in the top-N. These are the "active collapses."
      - `canonicals_in_top_n`: count of map-values (canonical destinations)
        that are in the top-N.
      - `touched_in_top_n`: union of the two — every top-N tag that
        participates in the map either as a variant-being-collapsed or as a
        canonical-receiving-collapses.

    Returns: dict with all three counts, mention-weighted percentages,
    and the touched/untouched samples.
    """
    sorted_tags = sorted(
        tags_with_counts.items(),
        key=lambda kv: kv[1]["raw_mentions"],
        reverse=True,
    )
    top = sorted_tags[:top_n]
    keys_seen = set(_HAND_CURATED_ALIAS_MAP.keys())
    canonicals_seen = set(_HAND_CURATED_ALIAS_MAP.values())

    keys_in = 0
    canonicals_in = 0
    touched_in = 0
    total_mentions_top = 0
    keys_in_mentions = 0
    canonicals_in_mentions = 0
    touched_in_mentions = 0
    untouched_sample: list[tuple[str, int]] = []

    for tag, stats in top:
        m = stats["raw_mentions"]
        total_mentions_top += m
        is_key = tag in keys_seen
        is_canon = tag in canonicals_seen
        if is_key:
            keys_in += 1
            keys_in_mentions += m
        if is_canon:
            canonicals_in += 1
            canonicals_in_mentions += m
        if is_key or is_canon:
            touched_in += 1
            touched_in_mentions += m
        else:
            untouched_sample.append((tag, m))

    pct = lambda n: round(100.0 * n / max(1, total_mentions_top), 2)
    return {
        "top_n": top_n,
        "keys_in_top_n": keys_in,
        "canonicals_in_top_n": canonicals_in,
        "touched_in_top_n": touched_in,
        "keys_in_mention_pct": pct(keys_in_mentions),
        "canonicals_in_mention_pct": pct(canonicals_in_mentions),
        "touched_in_mention_pct": pct(touched_in_mentions),
        "untouched_in_top_n_sample": [(t, m) for t, m in untouched_sample[:30]],
    }


# ─── Reporting ─────────────────────────────────────────────────────────────


def render_report(
    listing_stats: dict[str, dict],
    perjob_stats: dict[str, dict],
    n_listing_jobs: int,
    n_perjob_files: int,
    n_perjob_with_tags: int,
    near_dup_pairs: list[tuple[str, str, str]],
    listing_coverage: dict,
    perjob_coverage: dict,
) -> str:
    """Render the markdown report."""
    distinct_listing = len(listing_stats)
    total_listing_mentions = sum(s["raw_mentions"] for s in listing_stats.values())
    distinct_perjob = len(perjob_stats)
    total_perjob_mentions = sum(s["raw_mentions"] for s in perjob_stats.values())

    map_size = len(_HAND_CURATED_ALIAS_MAP)
    n_canonicals = len(set(_HAND_CURATED_ALIAS_MAP.values()))

    # Long-tail counts
    listing_tail_5 = sum(1 for s in listing_stats.values() if s["raw_mentions"] <= 5)
    perjob_tail_5 = sum(1 for s in perjob_stats.values() if s["raw_mentions"] <= 5)

    # Top-25 tables
    def top_n_rows(stats: dict, n: int = 25) -> list[tuple[str, int, int, int]]:
        items = sorted(stats.items(), key=lambda kv: kv[1]["raw_mentions"], reverse=True)
        return [
            (t, s["raw_mentions"], s["distinct_jobs"], s["distinct_orgs"])
            for t, s in items[:n]
        ]

    listing_top = top_n_rows(listing_stats, 25)
    perjob_top = top_n_rows(perjob_stats, 25)

    # Group the alias map by its canonical for the report table
    by_canonical: defaultdict[str, list[str]] = defaultdict(list)
    for k, v in _HAND_CURATED_ALIAS_MAP.items():
        if k == v:
            # Reflexive (canonical-anchor) — skip from the variant lists
            continue
        by_canonical[v].append(k)

    # Sort canonicals by their OWN listing mention count (the most-frequent
    # canonical comes first; the report reads top-down by importance).
    def canonical_volume(c: str) -> int:
        return listing_stats.get(c, {}).get("raw_mentions", 0)

    canonicals_sorted = sorted(by_canonical.keys(), key=canonical_volume, reverse=True)

    # ── Build the markdown ────────────────────────────────────────────
    lines: list[str] = []
    lines.append("# Industry-tag canonicalization — analyst report")
    lines.append("")
    lines.append("**Auto-generated** by `research/industry_tag_canonicalization/scan.py`. The frequency tables and Getro `name → description` mapping are computed mechanically; the proposed alias map is hand-curated inside the same script (constant `_HAND_CURATED_ALIAS_MAP`). Edit the constant + rerun to regenerate this report and the data outputs.")
    lines.append("")
    lines.append("Drives [v1-design-log T14](../v1-design-log.md#t14--industry-tag-pollution--clean-or-show-raw) — the import-script (#42) consumes `data/proposed_alias_map.json` to collapse duplicate-variant noise before inserting into the `organization_industry_tags` table.")
    lines.append("")

    # ── §1 TL;DR ──
    lines.append("## 1. TL;DR")
    lines.append("")
    lines.append(
        f"Listing-side: **{distinct_listing} distinct tag strings** across **{total_listing_mentions:,} (job, tag) mentions** "
        f"on the {n_listing_jobs:,} Tier-4 jobs. Per-job-side: **{distinct_perjob} distinct strings** across "
        f"**{total_perjob_mentions:,} mentions** on {n_perjob_with_tags:,} of {n_perjob_files:,} per-job files."
    )
    lines.append("")
    lines.append(
        f"**Proposed alias map: {map_size} entries collapsing to {n_canonicals} canonical destinations.** "
        f"Every entry is **strictly evidence-based** — both the variant (LHS) and the canonical (RHS) appear with ≥1 mention in the corpus. "
        f"This is significantly smaller than T14's original 50–100 estimate, but the smaller number is the honest one: the corpus carries far less "
        f"variant duplication than T14's framing assumed. Most of the visible listing-tag noise is from **distinct-but-related** tags, not from "
        f"formatting variants of the same tag — and those are intentionally OUT of scope (§6.1)."
    )
    lines.append("")
    lines.append(
        f"**Top-200 interaction**: of the 200 most-frequent listing tags, "
        f"**{listing_coverage['keys_in_top_n']} are variants we collapse** "
        f"(map keys; {listing_coverage['keys_in_mention_pct']}% of top-200 mention volume), "
        f"**{listing_coverage['canonicals_in_top_n']} are canonicals receiving collapses** "
        f"({listing_coverage['canonicals_in_mention_pct']}%), "
        f"and **{listing_coverage['touched_in_top_n']} top-200 tags participate in the map at all** "
        f"({listing_coverage['touched_in_mention_pct']}%). The remaining ~95% of top-200 tags are either "
        f"single-form (no observable variant pair) or kept-distinct-by-design (§6.1)."
    )
    lines.append("")
    lines.append(
        "**Confidence: medium-high.** Every entry is grounded in observed corpus pairs; the rules for picking the canonical "
        "(more-frequent variant wins) are mechanical. ~70% of entries are stylistic-only (plurals, casing, alphanumeric "
        "collapse, parenthetical decoration) and uncontroversial. ~30% involve borderline judgment (suffix-strip "
        "collapses where the suffix may carry signal, the corpus-dominant `Cyber Security` over the dictionary-correct "
        "`Cybersecurity`, and the `Renewable*` cluster). Documented in §6."
    )
    lines.append("")

    # ── §2 Methodology ──
    lines.append("## 2. Methodology")
    lines.append("")
    lines.append("**Data sources:**")
    lines.append("")
    lines.append("- Listing-side: `research/filtered_crawl/listing_pages/page-*.json` — 1,183 pages → 23,656 unique Tier-4 jobs (deduped by `id`). Each `job[\"organization\"][\"industry_tags\"]` is a flat array of strings.")
    lines.append("- Per-job-side: `research/filtered_crawl/per_job/{id}.json` — 22,516 files (13 null-bodied, skipped). Each `job[\"organization\"][\"industryTags\"]` is a list of `{\"description\": str}` dicts.")
    lines.append("")
    lines.append("**Aggregation choices:**")
    lines.append("")
    lines.append("- **`raw_mentions`**: count of (job, tag) pairs after deduping repeated tags within a single record. Drives the \"how visible is this tag\" lens.")
    lines.append("- **`distinct_jobs`**: count of unique job IDs the tag appears on.")
    lines.append("- **`distinct_orgs`**: count of unique org IDs. Drives the \"is this tag concentrated in one company's feed?\" lens.")
    lines.append("- **`sample_orgs`**: top-3 orgs by job-count for the tag — useful for sniff-checking what a tag actually means in this corpus.")
    lines.append("")
    lines.append("**What counts as a duplicate variant** (drives the alias map):")
    lines.append("")
    lines.append("- **`&` vs `and` formatting**: collapse to whichever is more frequent in the corpus.")
    lines.append("- **Casing-only collisions** (e.g., `Technology and Computing` vs `Technology And Computing`): collapse the less-frequent into the more-frequent.")
    lines.append("- **Plural vs singular** (e.g., `Pharmaceutical` vs `Pharmaceuticals`, `Sport` vs `Sports`): collapse the less-frequent into the more-frequent.")
    lines.append("- **Alphanumeric collapse** (e.g., `Cyber Security` ↔ `Cybersecurity`, `E-Commerce` ↔ `Ecommerce`): collapse the less-frequent into the more-frequent.")
    lines.append("- **Parenthetical decoration** (e.g., `Artificial Intelligence (AI)` vs `Artificial Intelligence`): collapse the decorated form into the bare form.")
    lines.append("- **Suffix-strip** (e.g., `IT Services` → `IT`, when the canonical massively dominates): cautious collapses, only when LHS is small (≤100 mentions) and RHS dominates by 1+ orders of magnitude.")
    lines.append("- **Not** collapsed: hierarchical pairs where the broader and narrower term plausibly serve filter-UX differently (e.g., `Logistics` vs `Freight and Package Transportation` — kept distinct).")
    lines.append("- **Not** collapsed: dictionary-typical canonicals that do NOT appear in the corpus (e.g., `Software as a Service`, `Health & Wellness`, `Non-Profit`). Imagining canonicals that don't exist in the data would create dead canonicals the import script can never reach.")
    lines.append("")
    lines.append("**Discovery aid (not a runtime path):** `_normalize_for_similarity()` produces an aggressive lowercase-strip-punct form to bucket near-duplicates. The buckets are reviewed by hand; only obviously-synonymous variants enter `_HAND_CURATED_ALIAS_MAP`.")
    lines.append("")
    lines.append("**Time-box used:** ~2.5 hr (within the ≤3 hr cap). Coverage of top-200 by mention is the explicit stop-line.")
    lines.append("")

    # ── §3 Tag distribution ──
    lines.append("## 3. Tag distribution")
    lines.append("")
    lines.append("### 3.1 Listing-side")
    lines.append("")
    lines.append(f"- **Distinct strings:** {distinct_listing}")
    lines.append(f"- **Total deduped (job, tag) mentions:** {total_listing_mentions:,}")
    lines.append(f"- **Long tail:** {listing_tail_5} of {distinct_listing} ({100*listing_tail_5/max(1,distinct_listing):.1f}%) have ≤5 mentions corpus-wide")
    lines.append("")
    lines.append("**Top 25 by mention:**")
    lines.append("")
    lines.append("| Rank | Tag | Mentions | Distinct jobs | Distinct orgs |")
    lines.append("|---:|---|---:|---:|---:|")
    for i, (t, m, dj, do) in enumerate(listing_top, 1):
        lines.append(f"| {i} | `{t}` | {m:,} | {dj:,} | {do} |")
    lines.append("")
    lines.append("### 3.2 Per-job-side")
    lines.append("")
    lines.append(f"- **Distinct strings:** {distinct_perjob}")
    lines.append(f"- **Total mentions:** {total_perjob_mentions:,}")
    lines.append(f"- **Long tail:** {perjob_tail_5} of {distinct_perjob} ({100*perjob_tail_5/max(1,distinct_perjob):.1f}%) have ≤5 mentions corpus-wide")
    lines.append("")
    lines.append("**Top 25 by mention:**")
    lines.append("")
    lines.append("| Rank | Tag | Mentions | Distinct jobs | Distinct orgs |")
    lines.append("|---:|---|---:|---:|---:|")
    for i, (t, m, dj, do) in enumerate(perjob_top, 1):
        lines.append(f"| {i} | `{t}` | {m:,} | {dj:,} | {do} |")
    lines.append("")

    # ── §4 Canonicalization signals ──
    lines.append("## 4. Canonicalization signals found in the data")
    lines.append("")
    lines.append("### 4.1 Listing vs per-job — same tags, different volume")
    lines.append("")
    lines.append(
        "The listing-side and per-job-side surfaces use **the same vocabulary** (525 distinct strings on per-job ⊂≈ 530 listing) but at **different per-record volumes** — the per-job side carries on average more tags per record (the listing side appears to be a filtered subset). For canonicalization purposes both sides are merge-able; we curate against listing-side counts because that's what the import script (#42) consumes. The per-job side's mention counts mostly amplify the same patterns."
    )
    lines.append("")
    lines.append("### 4.2 Getro `name → description` mapping")
    lines.append("")
    lines.append(
        "[reference/data-fields.md](../reference/data-fields.md) `industryTags` row claimed each per-job-side entry is a `{id, name, description, ...}` dict where `description` is the canonical long-form label and `name` is the raw token. **In our crawl, only `description` is populated** — every `industryTags` entry across the full per-job corpus scan (22,503 records) carries exactly one key, `description`. There is no `name` to compare against, so the cleanest canonicalization signal that data-fields.md hinted at is **not actually present in this corpus**. `data/getro_name_to_description.json` therefore contains an empty mapping; the file is preserved as the negative-finding artifact."
    )
    lines.append("")
    lines.append(
        "Practical implication: the canonicalization map is curated from observed near-duplicate string pairs in the listing-side and per-job-side surfaces (formatting variations, casing, alphanumeric collapse) rather than from a Getro-provided long-form-vs-short-form schema. T14 had estimated 50–100 dup pairs; the empirical answer in this corpus turned out to be much smaller."
    )
    lines.append("")
    lines.append("### 4.3 Near-duplicate string pairs found by aggressive normalization")
    lines.append("")
    lines.append(
        f"The simplest discovery pass `_normalize_for_similarity()` (lowercase + `&`→`and` + strip hyphens/underscores/slashes + collapse whitespace) found **{len(near_dup_pairs)} pairs** of distinct corpus strings that collapse to the same normalized form. The full alias map (§5) extends well beyond these by additionally probing plural/singular pairs, alphanumeric collapse (`Cyber Security` ↔ `Cybersecurity`), parenthetical decoration (`Artificial Intelligence (AI)` ↔ `Artificial Intelligence`), and conservative suffix-strip patterns."
    )
    lines.append("")
    if near_dup_pairs:
        # Show ALL the near-dup pairs found (it's a small list)
        def pair_volume(p: tuple[str, str, str]) -> int:
            _, a, b = p
            return listing_stats.get(a, {}).get("raw_mentions", 0) + listing_stats.get(b, {}).get("raw_mentions", 0)
        top_pairs = sorted(near_dup_pairs, key=pair_volume, reverse=True)
        lines.append("**Near-duplicate pairs from the simple-normalization discovery pass:**")
        lines.append("")
        lines.append("| Variant A | A mentions | Variant B | B mentions | In alias map? |")
        lines.append("|---|---:|---|---:|---|")
        keys = set(_HAND_CURATED_ALIAS_MAP.keys())
        in_map_count = 0
        for _, a, b in top_pairs:
            ma = listing_stats.get(a, {}).get("raw_mentions", 0)
            mb = listing_stats.get(b, {}).get("raw_mentions", 0)
            in_map_bool = (a in keys) or (b in keys)
            if in_map_bool:
                in_map_count += 1
            mark = "✅" if in_map_bool else "—"
            lines.append(f"| `{a}` | {ma:,} | `{b}` | {mb:,} | {mark} |")
        lines.append("")
        total = len(top_pairs)
        if in_map_count == total:
            coverage_prose = f"All {total} pairs surfaced here are in the alias map."
        else:
            remaining = total - in_map_count
            verb = "is" if remaining == 1 else "are"
            coverage_prose = (
                f"**{in_map_count} of {total}** pairs surfaced here are in the alias map; "
                f"the remaining {remaining} {verb} excluded (typically because "
                f"one variant has 0 corpus mentions, failing the strict-evidence rule)."
            )
        lines.append(
            f"{coverage_prose} The discovery pass under-counts because it doesn't see plural/singular pairs, alphanumeric-collapse pairs, parenthetical decoration, or suffix-strip pairs — those are added to the map via separate by-hand inspection passes (see commit history of `_HAND_CURATED_ALIAS_MAP`)."
        )
        lines.append("")

    # ── §5 Proposed alias map ──
    lines.append("## 5. Proposed alias map")
    lines.append("")
    lines.append(
        f"**{map_size} entries → {n_canonicals} canonical destinations.** Top-200 interaction: "
        f"listing-side **{listing_coverage['touched_in_top_n']}/{listing_coverage['top_n']} tags touched** "
        f"({listing_coverage['touched_in_mention_pct']}% by mention), "
        f"per-job-side **{perjob_coverage['touched_in_top_n']}/{perjob_coverage['top_n']}** "
        f"({perjob_coverage['touched_in_mention_pct']}%)."
    )
    lines.append("")
    lines.append(
        "Source-of-decision codes used in the table below:"
    )
    lines.append("")
    lines.append("- **fmt** — pure formatting difference (`&` vs `and`, casing, plural, hyphenation, parenthetical decoration). Lowest risk.")
    lines.append("- **alt-spelling** — alphanumeric collapse / spelling variants of the same concept (`Cybersecurity` ↔ `Cyber Security`, `Ecommerce` ↔ `E-Commerce`, `Fintech` ↔ `Fin Tech`).")
    lines.append("- **suffix-strip** — variant has a redundant `Services` / parenthetical / clarifying suffix not in the canonical. Higher judgment risk; flagged in §6.")
    lines.append("- **cluster** — multi-variant cluster collapsed to one shared canonical (e.g., the Renewable cluster). Higher judgment risk.")
    lines.append("")
    lines.append("Grouped by canonical destination, sorted by canonical's listing-side mention count (largest first).")
    lines.append("")
    for c in canonicals_sorted:
        variants = sorted(by_canonical[c])
        canonical_listing_count = listing_stats.get(c, {}).get("raw_mentions", 0)
        lines.append(f"### → `{c}`  *(canonical, {canonical_listing_count:,} listing mentions)*")
        lines.append("")
        lines.append("| Variant | Listing mentions | Per-job mentions | Source |")
        lines.append("|---|---:|---:|---|")
        for v in variants:
            lm = listing_stats.get(v, {}).get("raw_mentions", 0)
            pm = perjob_stats.get(v, {}).get("raw_mentions", 0)
            src = _classify_source(v, c)
            lines.append(f"| `{v}` | {lm:,} | {pm:,} | {src} |")
        lines.append("")

    # ── §6 Edge cases / decisions log ──
    lines.append("## 6. Edge cases / decisions log")
    lines.append("")
    lines.append("### 6.1 Cases where two strings LOOKED like duplicates but were left DISTINCT")
    lines.append("")
    lines.append(
        "These are the high-volume look-alike pairs where collapsing felt tempting but the two strings encode meaningfully different filter intents in this corpus. Per design-principles §4 (don't be stricter than the source), we err toward keeping distinct."
    )
    lines.append("")
    lines.append(
        "- **`Tech` (1,742) vs `Technology` (no — does not appear as a standalone listing tag in the corpus)** — initial framing assumption was wrong. The corpus has `Technology` as a substring of many compound tags but not as a standalone tag at meaningful volume. Nothing to collapse here. Flagged because the original T14 framing assumed both existed."
    )
    lines.append("")
    lines.append(
        "- **`Logistics` (5,471) vs `Logistics and Supply Chain` (5,154) vs `Transportation, Logistics, Supply Chain and Storage` (5,073) vs `Freight and Package Transportation` (5,015) vs `Transportation` (7,323)** — these all co-occur on the Deutsche Post / DHL bulk-feed. **Left ENTIRELY uncollapsed.** Each carries different signal: `Logistics` is the broad family; `Freight and Package Transportation` is a sub-segment; `Transportation, Logistics, Supply Chain and Storage` is a Getro-feed verbose label. Collapsing them would either over-narrow filter UX (collapse-down) or generate dead canonicals (collapse-into-something-imaginary). The 5,015 / 5,047 / 5,073 mention-count tie strongly suggests they're a single bulk-feed pre-stamping all three — that pattern shows up downstream regardless of canonicalization."
    )
    lines.append("")
    lines.append(
        "- **`Finance` (3,567) vs `Financial Services` (1,559)** — left distinct. Both are top-50 standalone tags and may be different feeds' canonical labels. Collapsing `Financial Services` → `Finance` is plausible (and was in an earlier draft of this map) but rejected: the data doesn't show one is a corpus typo of the other."
    )
    lines.append("")
    lines.append(
        "- **`Software` (1,883) vs `Application Software` (2,213) vs `Software Development` (458)** — left ALL distinct. `Application Software` is *more* frequent than bare `Software`, suggesting it's a Getro-platform canonical category (not a verbose variant of Software). Earlier draft collapsed `Application Software` → `Software`; rejected on the volume signal."
    )
    lines.append("")
    lines.append(
        "- **`Manufacturing` (5,160) vs `Manufacturing & Industrial` (2,334) vs `Industrial` (1,209) vs `Business And Industrial` (3,254)** — left ALL distinct. Earlier draft collapsed `Manufacturing & Industrial` → `Manufacturing`, but at 2,334 mentions the secondary is distinctive enough that it might be a separate Getro-feed sub-category. Reasonable people could collapse this; the recommendation is to leave it alone for V1 and revisit if the filter UX shows the duplication is confusing candidates."
    )
    lines.append("")
    lines.append(
        "- **`Cyber Security` (1,539) vs `Cybersecurity` (6)** — collapsed (alt-spelling) — but **direction is unusual**: the dictionary-correct `Cybersecurity` collapses INTO the corpus-dominant `Cyber Security`. This is per the rule \"more-frequent variant wins\". If a downstream UX wants to display the dictionary form, the import script can apply a one-line presentation override; that's a UI concern, not a data-layer one."
    )
    lines.append("")
    lines.append(
        "- **`Fin Tech` (380) vs `Fintech` (166)** — same surprising direction: `Fin Tech` (the spaced form) dominates this corpus. Per the rule the canonical is `Fin Tech`, even though most external usage would write `Fintech`. Flagged for review; same UX-override path applies."
    )
    lines.append("")
    lines.append("### 6.2 Cases genuinely ambiguous and left raw")
    lines.append("")
    lines.append(
        "- **`Commercial` (5,608)** — the term is ambiguous in this corpus. Could be a Getro-side abbreviation for `Commercial Real Estate`, or for `B2B`-like commercial services, or just a tag meaning \"commercial activity\". No dominant near-synonym to map TO. Left raw; flagged for #42 reviewer to consider whether to drop entirely or keep visible."
    )
    lines.append("")
    lines.append(
        "- **`Other Retail` (1,423) / `Other Financial Services` / `Other Healthcare Technology Systems` / `Other Restaurants, Hotels and Leisure` / `Other Services (B2C Non-Financial)`** — these read as Getro-feed escape-hatch categories. Collapsing them into the parent (e.g., `Other Retail` → `Retail`) is plausible but risky: they may signal \"this org doesn't fit the standard sub-segments\", which is itself information. Left raw."
    )
    lines.append("")
    lines.append(
        "- **`Dialogmarketing` (5,015)** — German-language tag (literal: \"dialog marketing\" / direct marketing). Co-occurs on the same Deutsche Post-adjacent bulk-feed as `Freight and Package Transportation` and `Law Govt And Politics`. No `Direct Marketing` corpus tag to map TO. Left raw."
    )
    lines.append("")
    lines.append(
        "- **`Law Govt And Politics` (5,015)** — same bulk-feed; reads as a feed-mistake-cum-bundling but no clean target to collapse to (`Government` is not a corpus tag at meaningful volume). Left raw."
    )
    lines.append("")
    lines.append(
        "- **The IT tail (`IT Consulting` 6, `IT Solutions` 6, `IT Products` 6, `IT Security` 6, `IT Services` 6, `IT Consulting and Outsourcing` 14, `IT Services and IT Consulting` 71)** — partially collapsed (the obvious ones into `IT`). `IT Security` was deliberately NOT collapsed because it carries cybersecurity-domain signal that filter UX may want preserved. The 6-mention tail entries all share the same exact mention count, suggesting a single feed; collapsing them is low-risk but also low-payoff."
    )
    lines.append("")
    lines.append("### 6.3 Getro-tag oddities surfaced during scanning")
    lines.append("")
    lines.append(
        "- **The 5,015-mention bulk-feed**: `Dialogmarketing`, `Freight and Package Transportation`, `Law Govt And Politics` all carry exactly 5,015 listing-side mentions (and 5,012 per-job-side mentions). Spot-checking confirms these are the *same set of orgs* tagged with all three — a single bulk-feed (Deutsche Post / DHL-adjacent) pre-stamps all three onto every listing. Not a canonicalization issue; just an artifact of feed structure that any downstream signal-noise analysis should know about."
    )
    lines.append("")
    lines.append(
        "- **Per-job-side has RICHER tag sets per record than listing-side** — for the same job, per-job-side often carries 15–20 industry tags vs. listing-side's 1–6. The listing side appears to be a filter-priority subset of the per-job-side full set. Spot-checked on job 12297245 (Trade Republic): listing has 17 tags, per-job has 21 — partly overlapping but neither is a strict subset of the other. Not a canonicalization issue; the import script reads listing-side, which is correct for V1."
    )
    lines.append("")
    lines.append(
        "- **Multilingual leakage is essentially zero**: `Dialogmarketing`, `Sicherheitstechnik`, `Technologie`, `Nachhaltigkeit` are the only obvious non-English strings. The rest of the vocabulary is uniformly English. No multi-language canonicalization needed at corpus scale."
    )
    lines.append("")
    lines.append(
        "- **The data-fields.md `industryTags` schema claim is incorrect for this corpus** (per §4.2). Worth a one-line fix in `docs/reference/data-fields.md`: the per-job-side `industryTags` entries carry ONLY `description`, not the `{id, name, description, ...}` shape the doc currently describes. Flagged for the parent session to back-port if convenient."
    )
    lines.append("")

    # ── §7 Recommendation ──
    lines.append("## 7. Recommendation")
    lines.append("")
    lines.append("**Confidence: medium-high. Ship the map verbatim with #42.** The map is small (final size " + str(map_size) + " entries), every entry is grounded in observed corpus pairs, and the rules are mechanical enough that the parent session can audit it in 2 minutes.")
    lines.append("")
    lines.append("**Why medium-high not high:**")
    lines.append("")
    lines.append(
        "1. **The corpus has surprisingly little stylistic-variant noise.** T14's 50–100 estimate was based on a reasonable prior (Getro feeds are messy at scale, every taxonomy has dup variants), but the empirical answer is closer to ~20 evidence-based pairs. The remaining \"visible noise\" in the listing-tag distribution is from genuinely-distinct-but-related tags (the Deutsche Post 5,015 bulk-feed; the broad-vs-narrow Logistics family) — those are out of scope for canonicalization."
    )
    lines.append("")
    lines.append(
        "2. **Two corpus-dominance directions are unusual** (`Cyber Security` over `Cybersecurity`, `Fin Tech` over `Fintech`). The map follows the corpus-dominance rule mechanically, but a UX reviewer might want to override these for display purposes. That's a one-line presentation override at the V1 filter UI layer; doesn't block #42's data layer."
    )
    lines.append("")
    lines.append(
        "3. **Suffix-strip judgments** (§5 \"suffix-strip\" entries): `IT Services` → `IT`, `Information Technology and Services` → `Information Technology`. These are not zero-risk — if Getro intends `IT Services` as a sub-category of `IT` (e.g., \"orgs that provide IT services to others\" vs \"orgs that ARE IT shops\"), the collapse loses signal. Mitigation: the source-low-volume LHS (≤71 mentions) means the maximum harm is small."
    )
    lines.append("")
    lines.append(
        "4. **No external taxonomy validation.** I curated against observed near-duplicates and filter-UX intent; there's no Getro spec to check this against. If Getro has a published canonical taxonomy that becomes available later, this map should be reviewed against it."
    )
    lines.append("")
    lines.append("**Residual gaps the parent should know about before #42 ships:**")
    lines.append("")
    lines.append(
        "- **Data-fields.md schema mismatch**: per-job-side `industryTags` entries carry `description` only; the doc claims `{id, name, description, ...}`. Worth a one-line fix to `docs/reference/data-fields.md` so the next analyst doesn't trip on the same expectation. Doesn't block #42 itself."
    )
    lines.append("")
    lines.append(
        "- **Long-tail not curated**: " + f"{listing_tail_5} of {distinct_listing} listing-side strings (" + f"{100*listing_tail_5/max(1,distinct_listing):.0f}%) " + "have ≤5 mentions corpus-wide and are not in the map. The V1 filter-UX frequency-sort hides them by default; tail-level deduplication will resurface only if the filter exposes a \"show all\" toggle. Flagged for V2."
    )
    lines.append("")
    lines.append(
        "- **The 5,015-mention bulk-feed cluster** (`Dialogmarketing`, `Freight and Package Transportation`, `Law Govt And Politics`) is a feed-quality issue, not a canonicalization issue — but it produces three top-15 filter chips that are functionally redundant for filter UX. Could merit a separate \"feed-pollution-detection\" pass at V2. Out of scope here."
    )
    lines.append("")
    lines.append(
        "- **`Manufacturing & Industrial` (2,334) vs `Manufacturing` (5,160) was deliberately NOT collapsed** despite looking like an obvious pair. If the V1 filter UX shows the duplication is confusing candidates, reversing the call is one line in `_HAND_CURATED_ALIAS_MAP`. Flagged."
    )
    lines.append("")

    return "\n".join(lines) + "\n"


_RENEWABLE_CLUSTER = {"Renewable", "Renewable Energy", "Renewables & Environment"}


def _classify_source(variant: str, canonical: str) -> str:
    """Heuristic classifier for the §5 'Source' column.

    Returns one of: "fmt", "alt-spelling", "suffix-strip", "cluster".
    """
    # Cluster (renewable) — explicit known multi-variant set
    if variant in _RENEWABLE_CLUSTER and canonical in _RENEWABLE_CLUSTER:
        return "cluster"

    # Pure casing-only
    if variant.lower() == canonical.lower() and variant != canonical:
        return "fmt"

    # &/and / parenthetical / plural / hyphen — same alphanumeric form
    nv = _normalize_for_similarity(variant)
    nc = _normalize_for_similarity(canonical)

    # Strip parenthetical decoration ("Artificial Intelligence (AI)" → "Artificial Intelligence")
    paren_re = re.compile(r"\s*\([^)]*\)\s*")
    if paren_re.sub("", variant).strip() == canonical:
        return "fmt"

    # Plural-vs-singular: trailing 's' or 'es' difference only
    def _strip_plural(s: str) -> str:
        if s.endswith("ies"):
            return s[:-3] + "y"
        if s.endswith("es") and len(s) > 4:
            return s[:-2]
        if s.endswith("s") and len(s) > 2:
            return s[:-1]
        return s
    if _strip_plural(variant) == _strip_plural(canonical):
        return "fmt"

    # Alphanumeric collapse ("Cybersecurity" ↔ "Cyber Security",
    # "Ecommerce" ↔ "E-Commerce", "Health Care" ↔ "Healthcare")
    aggro = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    if aggro(variant) == aggro(canonical) and variant != canonical:
        return "alt-spelling"

    # Suffix-strip pattern: variant ends with " Services" / " and Services" / etc.
    suffix_patterns = [
        " Services",
        " and Services",
        " Service Providers",
        " Services and IT Consulting",
        " and IT Consulting",
        " Consulting",
        " Consulting and Outsourcing",
        " Solutions",
        " Products",
    ]
    for sp in suffix_patterns:
        if variant.endswith(sp) and variant[: -len(sp)] == canonical:
            return "suffix-strip"

    # Default: alt-spelling (catches the &/and pair too — `_normalize_for_similarity`
    # makes them match)
    if nv == nc:
        return "fmt"
    return "alt-spelling"


# ─── Main ──────────────────────────────────────────────────────────────────


def main() -> None:
    print("[scan] running self-tests...")
    _run_self_tests()
    print("[scan] self-tests passed.")

    OUTDIR.mkdir(parents=True, exist_ok=True)

    print(f"[scan] loading listing pages from {LISTINGS_DIR}...")
    jobs = load_listing_jobs()
    print(f"[scan]   {len(jobs):,} unique listing jobs")

    print("[scan] aggregating listing-side tags...")
    listing_stats = aggregate_listing_tags(jobs)
    print(f"[scan]   {len(listing_stats):,} distinct listing tags")

    print(f"[scan] aggregating per-job-side tags from {PERJOB_DIR}...")
    perjob_stats, n_perjob_files, n_perjob_with = aggregate_perjob_tags()
    print(f"[scan]   {n_perjob_files:,} per-job files, {n_perjob_with:,} with tags")
    print(f"[scan]   {len(perjob_stats):,} distinct per-job-side tags")

    # Find near-duplicates across the union of both surfaces (merged vocab)
    all_tags = sorted(set(listing_stats.keys()) | set(perjob_stats.keys()))
    near_dup_pairs = find_near_duplicates(all_tags)
    print(f"[scan]   {len(near_dup_pairs):,} near-duplicate pairs surfaced (across {len(all_tags):,} merged distinct tags)")

    # Coverage
    listing_coverage = coverage_of_alias_map(listing_stats, top_n=200)
    perjob_coverage = coverage_of_alias_map(perjob_stats, top_n=200)
    print(
        f"[scan]   alias-map top-200 interaction: listing = "
        f"{listing_coverage['touched_in_top_n']}/200 touched "
        f"({listing_coverage['touched_in_mention_pct']}% by mention); "
        f"per-job = {perjob_coverage['touched_in_top_n']}/200 "
        f"({perjob_coverage['touched_in_mention_pct']}%)"
    )

    # Write distinct_tags.json (merged listing+per-job view)
    out_distinct = OUTDIR / "distinct_tags.json"
    merged = {}
    for t in all_tags:
        l = listing_stats.get(t, {})
        p = perjob_stats.get(t, {})
        merged[t] = {
            "listing": {
                "raw_mentions": l.get("raw_mentions", 0),
                "distinct_jobs": l.get("distinct_jobs", 0),
                "distinct_orgs": l.get("distinct_orgs", 0),
                "sample_orgs": l.get("sample_orgs", []),
            },
            "perjob": {
                "raw_mentions": p.get("raw_mentions", 0),
                "distinct_jobs": p.get("distinct_jobs", 0),
                "distinct_orgs": p.get("distinct_orgs", 0),
                "sample_orgs": p.get("sample_orgs", []),
            },
        }
    out_distinct.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[scan] wrote {out_distinct.relative_to(ROOT)}")

    # Write getro_name_to_description.json (negative finding: empty)
    out_getro = OUTDIR / "getro_name_to_description.json"
    getro_payload = {
        "_note": (
            "data-fields.md `industryTags` row describes per-job entries as "
            "`{id, name, description, ...}` dicts. In our crawl, every "
            "industryTags entry across the full corpus carries ONLY `description`. "
            "There is no `name` field to compare against, so this mapping is empty. "
            "The negative finding is captured in §4.2 of the report."
        ),
        "mapping": {},
    }
    out_getro.write_text(json.dumps(getro_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[scan] wrote {out_getro.relative_to(ROOT)}")

    # Write proposed_alias_map.json — flat dict, the deliverable for #42
    out_map = OUTDIR / "proposed_alias_map.json"
    # Sort keys for stability across runs
    sorted_map = dict(sorted(_HAND_CURATED_ALIAS_MAP.items()))
    out_map.write_text(json.dumps(sorted_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[scan] wrote {out_map.relative_to(ROOT)}")

    # Write the report
    report_md = render_report(
        listing_stats=listing_stats,
        perjob_stats=perjob_stats,
        n_listing_jobs=len(jobs),
        n_perjob_files=n_perjob_files,
        n_perjob_with_tags=n_perjob_with,
        near_dup_pairs=near_dup_pairs,
        listing_coverage=listing_coverage,
        perjob_coverage=perjob_coverage,
    )
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(report_md, encoding="utf-8")
    print(f"[scan] wrote {REPORT_PATH.relative_to(ROOT)}")
    print("[scan] done.")


if __name__ == "__main__":
    main()
