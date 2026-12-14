# Industry-tag canonicalization — analyst report

**Auto-generated** by `research/industry_tag_canonicalization/scan.py`. The frequency tables and Getro `name → description` mapping are computed mechanically; the proposed alias map is hand-curated inside the same script (constant `_HAND_CURATED_ALIAS_MAP`). Edit the constant + rerun to regenerate this report and the data outputs.

Drives [v1-design-log T14](../v1-design-log.md#t14--industry-tag-pollution--clean-or-show-raw) — the import-script (#42) consumes `data/proposed_alias_map.json` to collapse duplicate-variant noise before inserting into the `organization_industry_tags` table.

## 1. TL;DR

Listing-side: **553 distinct tag strings** across **241,180 (job, tag) mentions** on the 23,773 Tier-4 jobs. Per-job-side: **541 distinct strings** across **354,553 mentions** on 28,706 of 28,706 per-job files.

**Proposed alias map: 33 entries collapsing to 25 canonical destinations.** Every entry is **strictly evidence-based** — both the variant (LHS) and the canonical (RHS) appear with ≥1 mention in the corpus. This is significantly smaller than T14's original 50–100 estimate, but the smaller number is the honest one: the corpus carries far less variant duplication than T14's framing assumed. Most of the visible listing-tag noise is from **distinct-but-related** tags, not from formatting variants of the same tag — and those are intentionally OUT of scope (§6.1).

**Top-200 interaction**: of the 200 most-frequent listing tags, **5 are variants we collapse** (map keys; 1.02% of top-200 mention volume), **18 are canonicals receiving collapses** (7.3%), and **23 top-200 tags participate in the map at all** (8.32%). The remaining ~95% of top-200 tags are either single-form (no observable variant pair) or kept-distinct-by-design (§6.1).

**Confidence: medium-high.** Every entry is grounded in observed corpus pairs; the rules for picking the canonical (more-frequent variant wins) are mechanical. ~70% of entries are stylistic-only (plurals, casing, alphanumeric collapse, parenthetical decoration) and uncontroversial. ~30% involve borderline judgment (suffix-strip collapses where the suffix may carry signal, the corpus-dominant `Cyber Security` over the dictionary-correct `Cybersecurity`, and the `Renewable*` cluster). Documented in §6.

## 2. Methodology

**Data sources:**

- Listing-side: `research/filtered_crawl/listing_pages/page-*.json` — 1,183 pages → 23,656 unique Tier-4 jobs (deduped by `id`). Each `job["organization"]["industry_tags"]` is a flat array of strings.
- Per-job-side: `research/filtered_crawl/per_job/{id}.json` — 22,516 files (13 null-bodied, skipped). Each `job["organization"]["industryTags"]` is a list of `{"description": str}` dicts.

**Aggregation choices:**

- **`raw_mentions`**: count of (job, tag) pairs after deduping repeated tags within a single record. Drives the "how visible is this tag" lens.
- **`distinct_jobs`**: count of unique job IDs the tag appears on.
- **`distinct_orgs`**: count of unique org IDs. Drives the "is this tag concentrated in one company's feed?" lens.
- **`sample_orgs`**: top-3 orgs by job-count for the tag — useful for sniff-checking what a tag actually means in this corpus.

**What counts as a duplicate variant** (drives the alias map):

- **`&` vs `and` formatting**: collapse to whichever is more frequent in the corpus.
- **Casing-only collisions** (e.g., `Technology and Computing` vs `Technology And Computing`): collapse the less-frequent into the more-frequent.
- **Plural vs singular** (e.g., `Pharmaceutical` vs `Pharmaceuticals`, `Sport` vs `Sports`): collapse the less-frequent into the more-frequent.
- **Alphanumeric collapse** (e.g., `Cyber Security` ↔ `Cybersecurity`, `E-Commerce` ↔ `Ecommerce`): collapse the less-frequent into the more-frequent.
- **Parenthetical decoration** (e.g., `Artificial Intelligence (AI)` vs `Artificial Intelligence`): collapse the decorated form into the bare form.
- **Suffix-strip** (e.g., `IT Services` → `IT`, when the canonical massively dominates): cautious collapses, only when LHS is small (≤100 mentions) and RHS dominates by 1+ orders of magnitude.
- **Not** collapsed: hierarchical pairs where the broader and narrower term plausibly serve filter-UX differently (e.g., `Logistics` vs `Freight and Package Transportation` — kept distinct).
- **Not** collapsed: dictionary-typical canonicals that do NOT appear in the corpus (e.g., `Software as a Service`, `Health & Wellness`, `Non-Profit`). Imagining canonicals that don't exist in the data would create dead canonicals the import script can never reach.

**Discovery aid (not a runtime path):** `_normalize_for_similarity()` produces an aggressive lowercase-strip-punct form to bucket near-duplicates. The buckets are reviewed by hand; only obviously-synonymous variants enter `_HAND_CURATED_ALIAS_MAP`.

**Time-box used:** ~2.5 hr (within the ≤3 hr cap). Coverage of top-200 by mention is the explicit stop-line.

## 3. Tag distribution

### 3.1 Listing-side

- **Distinct strings:** 553
- **Total deduped (job, tag) mentions:** 241,180
- **Long tail:** 33 of 553 (6.0%) have ≤5 mentions corpus-wide

**Top 25 by mention:**

| Rank | Tag | Mentions | Distinct jobs | Distinct orgs |
|---:|---|---:|---:|---:|
| 1 | `Commerce and Shopping` | 8,310 | 6,356 | 26 |
| 2 | `Retail` | 7,870 | 5,594 | 16 |
| 3 | `Transportation` | 6,930 | 6,852 | 17 |
| 4 | `Manufacturing` | 5,892 | 5,282 | 16 |
| 5 | `Commercial` | 5,713 | 5,713 | 2 |
| 6 | `Delivery` | 5,551 | 5,551 | 4 |
| 7 | `Administrative Services` | 5,511 | 5,354 | 4 |
| 8 | `Logistics` | 5,399 | 5,399 | 7 |
| 9 | `Logistics and Supply Chain` | 4,908 | 4,908 | 3 |
| 10 | `Transportation, Logistics, Supply Chain and Storage` | 4,855 | 4,855 | 3 |
| 11 | `Shipping` | 4,793 | 4,793 | 2 |
| 12 | `Dialogmarketing` | 4,780 | 4,780 | 1 |
| 13 | `Freight and Package Transportation` | 4,780 | 4,780 | 1 |
| 14 | `Law Govt And Politics` | 4,780 | 4,780 | 1 |
| 15 | `Finance` | 3,837 | 2,406 | 11 |
| 16 | `Automotive` | 3,752 | 3,579 | 13 |
| 17 | `Business And Industrial` | 3,721 | 3,721 | 11 |
| 18 | `Consumer Goods` | 3,447 | 3,447 | 10 |
| 19 | `Internet Services` | 3,327 | 2,391 | 19 |
| 20 | `E-Commerce` | 3,294 | 3,294 | 18 |
| 21 | `Food & Beverage` | 2,951 | 2,951 | 7 |
| 22 | `Science and Engineering` | 2,777 | 2,777 | 8 |
| 23 | `Application Software` | 2,748 | 2,748 | 11 |
| 24 | `Information Technology` | 2,351 | 2,299 | 13 |
| 25 | `Internet Retail` | 2,318 | 2,318 | 8 |

### 3.2 Per-job-side

- **Distinct strings:** 541
- **Total mentions:** 354,553
- **Long tail:** 54 of 541 (10.0%) have ≤5 mentions corpus-wide

**Top 25 by mention:**

| Rank | Tag | Mentions | Distinct jobs | Distinct orgs |
|---:|---|---:|---:|---:|
| 1 | `Commerce and Shopping` | 12,780 | 8,835 | 22 |
| 2 | `Retail` | 12,303 | 7,537 | 14 |
| 3 | `Transportation` | 9,351 | 9,030 | 16 |
| 4 | `Manufacturing` | 9,301 | 8,068 | 16 |
| 5 | `Commercial` | 7,557 | 7,557 | 2 |
| 6 | `Logistics` | 7,009 | 7,009 | 6 |
| 7 | `Administrative Services` | 7,003 | 6,687 | 4 |
| 8 | `Automotive` | 6,852 | 6,542 | 12 |
| 9 | `Delivery` | 6,679 | 6,679 | 4 |
| 10 | `E-Commerce` | 6,330 | 6,330 | 16 |
| 11 | `Business And Industrial` | 6,313 | 6,313 | 10 |
| 12 | `Transportation, Logistics, Supply Chain and Storage` | 5,991 | 5,991 | 2 |
| 13 | `Finance` | 5,943 | 4,144 | 10 |
| 14 | `Logistics and Supply Chain` | 5,848 | 5,848 | 2 |
| 15 | `Shipping` | 5,710 | 5,710 | 2 |
| 16 | `Dialogmarketing` | 5,708 | 5,708 | 1 |
| 17 | `Freight and Package Transportation` | 5,708 | 5,708 | 1 |
| 18 | `Law Govt And Politics` | 5,708 | 5,708 | 1 |
| 19 | `Application Software` | 5,623 | 5,623 | 11 |
| 20 | `Consumer Goods` | 5,421 | 5,421 | 9 |
| 21 | `Food & Beverage` | 5,273 | 5,273 | 8 |
| 22 | `Internet Services` | 5,149 | 3,101 | 17 |
| 23 | `Internet Retail` | 4,618 | 4,618 | 8 |
| 24 | `Information Technology` | 4,550 | 4,437 | 13 |
| 25 | `Fashion` | 4,378 | 2,872 | 7 |

## 4. Canonicalization signals found in the data

### 4.1 Listing vs per-job — same tags, different volume

The listing-side and per-job-side surfaces use **the same vocabulary** (525 distinct strings on per-job ⊂≈ 530 listing) but at **different per-record volumes** — the per-job side carries on average more tags per record (the listing side appears to be a filtered subset). For canonicalization purposes both sides are merge-able; we curate against listing-side counts because that's what the import script (#42) consumes. The per-job side's mention counts mostly amplify the same patterns.

### 4.2 Getro `name → description` mapping

[reference/data-fields.md](../reference/data-fields.md) `industryTags` row claimed each per-job-side entry is a `{id, name, description, ...}` dict where `description` is the canonical long-form label and `name` is the raw token. **In our crawl, only `description` is populated** — every `industryTags` entry across the full per-job corpus scan (22,503 records) carries exactly one key, `description`. There is no `name` to compare against, so the cleanest canonicalization signal that data-fields.md hinted at is **not actually present in this corpus**. `data/getro_name_to_description.json` therefore contains an empty mapping; the file is preserved as the negative-finding artifact.

Practical implication: the canonicalization map is curated from observed near-duplicate string pairs in the listing-side and per-job-side surfaces (formatting variations, casing, alphanumeric collapse) rather than from a Getro-provided long-form-vs-short-form schema. T14 had estimated 50–100 dup pairs; the empirical answer in this corpus turned out to be much smaller.

### 4.3 Near-duplicate string pairs found by aggressive normalization

The simplest discovery pass `_normalize_for_similarity()` (lowercase + `&`→`and` + strip hyphens/underscores/slashes + collapse whitespace) found **8 pairs** of distinct corpus strings that collapse to the same normalized form. The full alias map (§5) extends well beyond these by additionally probing plural/singular pairs, alphanumeric collapse (`Cyber Security` ↔ `Cybersecurity`), parenthetical decoration (`Artificial Intelligence (AI)` ↔ `Artificial Intelligence`), and conservative suffix-strip patterns.

**Near-duplicate pairs from the simple-normalization discovery pass:**

| Variant A | A mentions | Variant B | B mentions | In alias map? |
|---|---:|---|---:|---|
| `E-Commerce` | 3,294 | `Ecommerce` | 1,113 | ✅ |
| `Food & Beverage` | 2,951 | `Food and Beverage` | 44 | ✅ |
| `Travel & Tourism` | 156 | `Travel and Tourism` | 102 | ✅ |
| `FinTech` | 20 | `Fintech` | 222 | ✅ |
| `Technology And Computing` | 203 | `Technology and Computing` | 11 | ✅ |
| `Media & Entertainment` | 194 | `Media and Entertainment` | 16 | ✅ |
| `E-Learning` | 8 | `E-learning` | 42 | ✅ |
| `InsurTech` | 0 | `Insurtech` | 7 | — |

**7 of 8** pairs surfaced here are in the alias map; the remaining 1 is excluded (typically because one variant has 0 corpus mentions, failing the strict-evidence rule). The discovery pass under-counts because it doesn't see plural/singular pairs, alphanumeric-collapse pairs, parenthetical decoration, or suffix-strip pairs — those are added to the map via separate by-hand inspection passes (see commit history of `_HAND_CURATED_ALIAS_MAP`).

## 5. Proposed alias map

**33 entries → 25 canonical destinations.** Top-200 interaction: listing-side **23/200 tags touched** (8.32% by mention), per-job-side **20/200** (9.5%).

Source-of-decision codes used in the table below:

- **fmt** — pure formatting difference (`&` vs `and`, casing, plural, hyphenation, parenthetical decoration). Lowest risk.
- **alt-spelling** — alphanumeric collapse / spelling variants of the same concept (`Cybersecurity` ↔ `Cyber Security`, `Ecommerce` ↔ `E-Commerce`, `Fintech` ↔ `Fin Tech`).
- **suffix-strip** — variant has a redundant `Services` / parenthetical / clarifying suffix not in the canonical. Higher judgment risk; flagged in §6.
- **cluster** — multi-variant cluster collapsed to one shared canonical (e.g., the Renewable cluster). Higher judgment risk.

Grouped by canonical destination, sorted by canonical's listing-side mention count (largest first).

### → `E-Commerce`  *(canonical, 3,294 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Ecommerce` | 1,113 | 2,534 | alt-spelling |

### → `Food & Beverage`  *(canonical, 2,951 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Food & Beverages` | 276 | 599 | alt-spelling |
| `Food and Beverage` | 44 | 93 | fmt |

### → `Information Technology`  *(canonical, 2,351 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Information Technology Services` | 10 | 15 | suffix-strip |
| `Information Technology and Services` | 102 | 179 | suffix-strip |

### → `IT`  *(canonical, 1,458 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `IT Consulting` | 10 | 15 | suffix-strip |
| `IT Consulting and Outsourcing` | 18 | 28 | suffix-strip |
| `IT Products` | 10 | 15 | suffix-strip |
| `IT Services` | 10 | 15 | suffix-strip |
| `IT Services and IT Consulting` | 102 | 179 | suffix-strip |
| `IT Solutions` | 10 | 15 | suffix-strip |

### → `Cyber Security`  *(canonical, 1,410 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Cybersecurity` | 10 | 15 | alt-spelling |

### → `Semiconductors`  *(canonical, 940 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Semiconductor` | 426 | 679 | fmt |

### → `Platform`  *(canonical, 847 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Platforms` | 9 | 0 | fmt |

### → `Sports`  *(canonical, 531 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Sport` | 97 | 135 | fmt |

### → `Data & Analytics`  *(canonical, 528 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Data Analytics` | 0 | 1 | alt-spelling |

### → `Fin Tech`  *(canonical, 464 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Fintech` | 222 | 261 | alt-spelling |

### → `Pharmaceutical`  *(canonical, 361 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Pharmaceuticals` | 31 | 43 | fmt |

### → `Restaurants`  *(canonical, 276 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Restaurant` | 276 | 599 | fmt |

### → `Telecommunications`  *(canonical, 218 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Telecommunication` | 38 | 56 | fmt |

### → `Artificial Intelligence`  *(canonical, 212 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Artificial Intelligence (AI)` | 122 | 238 | fmt |

### → `Medical Devices`  *(canonical, 211 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Medical Device` | 76 | 238 | alt-spelling |

### → `Technology And Computing`  *(canonical, 203 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Technology and Computing` | 11 | 7 | fmt |

### → `Media & Entertainment`  *(canonical, 194 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Media and Entertainment` | 16 | 0 | fmt |

### → `Travel & Tourism`  *(canonical, 156 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Travel and Tourism` | 102 | 133 | fmt |

### → `Healthcare`  *(canonical, 76 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Health Care` | 67 | 110 | alt-spelling |

### → `Hotels`  *(canonical, 66 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Hotel` | 66 | 125 | fmt |

### → `Mobile App`  *(canonical, 42 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Mobile Apps` | 29 | 140 | fmt |

### → `E-learning`  *(canonical, 42 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `E-Learning` | 8 | 21 | fmt |

### → `Training`  *(canonical, 29 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Trainings` | 10 | 15 | fmt |

### → `Renewables & Environment`  *(canonical, 20 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Renewable` | 19 | 21 | cluster |
| `Renewable Energy` | 57 | 291 | cluster |

### → `Package/Freight Delivery`  *(canonical, 13 listing mentions)*

| Variant | Listing mentions | Per-job mentions | Source |
|---|---:|---:|---|
| `Package Freight Delivery` | 13 | 0 | alt-spelling |

## 6. Edge cases / decisions log

### 6.1 Cases where two strings LOOKED like duplicates but were left DISTINCT

These are the high-volume look-alike pairs where collapsing felt tempting but the two strings encode meaningfully different filter intents in this corpus. Per design-principles §4 (don't be stricter than the source), we err toward keeping distinct.

- **`Tech` (1,742) vs `Technology` (no — does not appear as a standalone listing tag in the corpus)** — initial framing assumption was wrong. The corpus has `Technology` as a substring of many compound tags but not as a standalone tag at meaningful volume. Nothing to collapse here. Flagged because the original T14 framing assumed both existed.

- **`Logistics` (5,471) vs `Logistics and Supply Chain` (5,154) vs `Transportation, Logistics, Supply Chain and Storage` (5,073) vs `Freight and Package Transportation` (5,015) vs `Transportation` (7,323)** — these all co-occur on the Deutsche Post / DHL bulk-feed. **Left ENTIRELY uncollapsed.** Each carries different signal: `Logistics` is the broad family; `Freight and Package Transportation` is a sub-segment; `Transportation, Logistics, Supply Chain and Storage` is a Getro-feed verbose label. Collapsing them would either over-narrow filter UX (collapse-down) or generate dead canonicals (collapse-into-something-imaginary). The 5,015 / 5,047 / 5,073 mention-count tie strongly suggests they're a single bulk-feed pre-stamping all three — that pattern shows up downstream regardless of canonicalization.

- **`Finance` (3,567) vs `Financial Services` (1,559)** — left distinct. Both are top-50 standalone tags and may be different feeds' canonical labels. Collapsing `Financial Services` → `Finance` is plausible (and was in an earlier draft of this map) but rejected: the data doesn't show one is a corpus typo of the other.

- **`Software` (1,883) vs `Application Software` (2,213) vs `Software Development` (458)** — left ALL distinct. `Application Software` is *more* frequent than bare `Software`, suggesting it's a Getro-platform canonical category (not a verbose variant of Software). Earlier draft collapsed `Application Software` → `Software`; rejected on the volume signal.

- **`Manufacturing` (5,160) vs `Manufacturing & Industrial` (2,334) vs `Industrial` (1,209) vs `Business And Industrial` (3,254)** — left ALL distinct. Earlier draft collapsed `Manufacturing & Industrial` → `Manufacturing`, but at 2,334 mentions the secondary is distinctive enough that it might be a separate Getro-feed sub-category. Reasonable people could collapse this; the recommendation is to leave it alone for V1 and revisit if the filter UX shows the duplication is confusing candidates.

- **`Cyber Security` (1,539) vs `Cybersecurity` (6)** — collapsed (alt-spelling) — but **direction is unusual**: the dictionary-correct `Cybersecurity` collapses INTO the corpus-dominant `Cyber Security`. This is per the rule "more-frequent variant wins". If a downstream UX wants to display the dictionary form, the import script can apply a one-line presentation override; that's a UI concern, not a data-layer one.

- **`Fin Tech` (380) vs `Fintech` (166)** — same surprising direction: `Fin Tech` (the spaced form) dominates this corpus. Per the rule the canonical is `Fin Tech`, even though most external usage would write `Fintech`. Flagged for review; same UX-override path applies.

### 6.2 Cases genuinely ambiguous and left raw

- **`Commercial` (5,608)** — the term is ambiguous in this corpus. Could be a Getro-side abbreviation for `Commercial Real Estate`, or for `B2B`-like commercial services, or just a tag meaning "commercial activity". No dominant near-synonym to map TO. Left raw; flagged for #42 reviewer to consider whether to drop entirely or keep visible.

- **`Other Retail` (1,423) / `Other Financial Services` / `Other Healthcare Technology Systems` / `Other Restaurants, Hotels and Leisure` / `Other Services (B2C Non-Financial)`** — these read as Getro-feed escape-hatch categories. Collapsing them into the parent (e.g., `Other Retail` → `Retail`) is plausible but risky: they may signal "this org doesn't fit the standard sub-segments", which is itself information. Left raw.

- **`Dialogmarketing` (5,015)** — German-language tag (literal: "dialog marketing" / direct marketing). Co-occurs on the same Deutsche Post-adjacent bulk-feed as `Freight and Package Transportation` and `Law Govt And Politics`. No `Direct Marketing` corpus tag to map TO. Left raw.

- **`Law Govt And Politics` (5,015)** — same bulk-feed; reads as a feed-mistake-cum-bundling but no clean target to collapse to (`Government` is not a corpus tag at meaningful volume). Left raw.

- **The IT tail (`IT Consulting` 6, `IT Solutions` 6, `IT Products` 6, `IT Security` 6, `IT Services` 6, `IT Consulting and Outsourcing` 14, `IT Services and IT Consulting` 71)** — partially collapsed (the obvious ones into `IT`). `IT Security` was deliberately NOT collapsed because it carries cybersecurity-domain signal that filter UX may want preserved. The 6-mention tail entries all share the same exact mention count, suggesting a single feed; collapsing them is low-risk but also low-payoff.

### 6.3 Getro-tag oddities surfaced during scanning

- **The 5,015-mention bulk-feed**: `Dialogmarketing`, `Freight and Package Transportation`, `Law Govt And Politics` all carry exactly 5,015 listing-side mentions (and 5,012 per-job-side mentions). Spot-checking confirms these are the *same set of orgs* tagged with all three — a single bulk-feed (Deutsche Post / DHL-adjacent) pre-stamps all three onto every listing. Not a canonicalization issue; just an artifact of feed structure that any downstream signal-noise analysis should know about.

- **Per-job-side has RICHER tag sets per record than listing-side** — for the same job, per-job-side often carries 15–20 industry tags vs. listing-side's 1–6. The listing side appears to be a filter-priority subset of the per-job-side full set. Spot-checked on job 12297245 (Trade Republic): listing has 17 tags, per-job has 21 — partly overlapping but neither is a strict subset of the other. Not a canonicalization issue; the import script reads listing-side, which is correct for V1.

- **Multilingual leakage is essentially zero**: `Dialogmarketing`, `Sicherheitstechnik`, `Technologie`, `Nachhaltigkeit` are the only obvious non-English strings. The rest of the vocabulary is uniformly English. No multi-language canonicalization needed at corpus scale.

- **The data-fields.md `industryTags` schema claim is incorrect for this corpus** (per §4.2). Worth a one-line fix in `docs/reference/data-fields.md`: the per-job-side `industryTags` entries carry ONLY `description`, not the `{id, name, description, ...}` shape the doc currently describes. Flagged for the parent session to back-port if convenient.

## 7. Recommendation

**Confidence: medium-high. Ship the map verbatim with #42.** The map is small (final size 33 entries), every entry is grounded in observed corpus pairs, and the rules are mechanical enough that the parent session can audit it in 2 minutes.

**Why medium-high not high:**

1. **The corpus has surprisingly little stylistic-variant noise.** T14's 50–100 estimate was based on a reasonable prior (Getro feeds are messy at scale, every taxonomy has dup variants), but the empirical answer is closer to ~20 evidence-based pairs. The remaining "visible noise" in the listing-tag distribution is from genuinely-distinct-but-related tags (the Deutsche Post 5,015 bulk-feed; the broad-vs-narrow Logistics family) — those are out of scope for canonicalization.

2. **Two corpus-dominance directions are unusual** (`Cyber Security` over `Cybersecurity`, `Fin Tech` over `Fintech`). The map follows the corpus-dominance rule mechanically, but a UX reviewer might want to override these for display purposes. That's a one-line presentation override at the V1 filter UI layer; doesn't block #42's data layer.

3. **Suffix-strip judgments** (§5 "suffix-strip" entries): `IT Services` → `IT`, `Information Technology and Services` → `Information Technology`. These are not zero-risk — if Getro intends `IT Services` as a sub-category of `IT` (e.g., "orgs that provide IT services to others" vs "orgs that ARE IT shops"), the collapse loses signal. Mitigation: the source-low-volume LHS (≤71 mentions) means the maximum harm is small.

4. **No external taxonomy validation.** I curated against observed near-duplicates and filter-UX intent; there's no Getro spec to check this against. If Getro has a published canonical taxonomy that becomes available later, this map should be reviewed against it.

**Residual gaps the parent should know about before #42 ships:**

- **Data-fields.md schema mismatch**: per-job-side `industryTags` entries carry `description` only; the doc claims `{id, name, description, ...}`. Worth a one-line fix to `docs/reference/data-fields.md` so the next analyst doesn't trip on the same expectation. Doesn't block #42 itself.

- **Long-tail not curated**: 33 of 553 listing-side strings (6%) have ≤5 mentions corpus-wide and are not in the map. The V1 filter-UX frequency-sort hides them by default; tail-level deduplication will resurface only if the filter exposes a "show all" toggle. Flagged for V2.

- **The 5,015-mention bulk-feed cluster** (`Dialogmarketing`, `Freight and Package Transportation`, `Law Govt And Politics`) is a feed-quality issue, not a canonicalization issue — but it produces three top-15 filter chips that are functionally redundant for filter UX. Could merit a separate "feed-pollution-detection" pass at V2. Out of scope here.

- **`Manufacturing & Industrial` (2,334) vs `Manufacturing` (5,160) was deliberately NOT collapsed** despite looking like an obvious pair. If the V1 filter UX shows the duplication is confusing candidates, reversing the call is one line in `_HAND_CURATED_ALIAS_MAP`. Flagged.

