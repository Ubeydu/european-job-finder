# `location_details.area_type` design pass

Empirical answers to the 5 design questions in [v1-design-log.md T18](../v1-design-log.md#t18--locationtype-design-pass), driven by [investigation/data_claims_audit.md check 13](data_claims_audit.md) (12 distinct `area_type` values at corpus scale, not the 2 implied earlier) and [check 1](data_claims_audit.md) (only 85.1% of records have ≥1 `locality` entry).

**Script**: `research/area_type_design_pass/area_type_analysis.py` (stdlib only).
**Artifacts**: `research/area_type_design_pass/data/` — `q1_coverage.json`, `q2_collisions.json`, `q3_distortion.json`, `q4_no_locality_sample.jsonl` + `q4_summary.json`, `q5_chip_sample.jsonl` + `q5_summary.json`.
**Generated**: 2026-05-08.

---

## TL;DR

Five questions, five recommendations:

- **Q1 — Typeahead population**: include `locality + postal_town` in the *primary* typeahead surface (covers 85.1%); offer `admin_level_1 / admin_level_2` as a secondary "regions" tab (each adds ~9% / ~10% reachability). Skip `country / continent / global / political` from typeahead — they are filter-meta, not user-pickable. Confidence: **high**.
- **Q2 — Same-name disambiguation**: a non-issue at corpus scale. Only **0.72%** of distinct names collide across area_types (20 of 2,795), and 19 of 20 collisions are the same place being tagged at multiple scales (e.g. "Berlin, Germany" as both `locality` and `administrative_area_level_1` for the city-state). No disambiguation UI needed; if rendered at all, append a parenthetical area_type label only when both surfaces would appear in the same dropdown. Confidence: **high**.
- **Q3 — Radius behavior on non-locality picks**: disable radius for `country / continent / global / political`. The country point sits at the geographic centroid; for Spain the Madrid distance is **6 km** (centroid coincides) but Barcelona is **508 km** away — a `within-50km-of-Spain` filter would inconsistently include Madrid roles while excluding Barcelona ones. For the `Europe` continent meta-tag, distances span **254–2,106 km**. Radius is meaningful only for `locality + postal_town + sublocality_*` picks. Confidence: **high**.
- **Q4 — The 14.9% no-locality records**: 60% of these records have an `administrative_area_level_1` (state/region) entry, 18% only a `country` entry, 10% an `admin_level_2`. Many have city information in the **title** that is lost from `location_details` entirely (e.g., id 74766818 "Alternance — LYON" tagged only `country=France`). Recommend two fallbacks: (a) for radius queries, **don't surface no-locality records** when a city radius is set (don't be stricter than the source — but also don't fake precision the data doesn't have); (b) for non-radius country/region queries, surface them through their highest-precision-available area_type. Title-derived city extraction is *out of scope* for V1 but flagged for V2 candy. Confidence: **medium** (the (a)/(b) split is data-supported; the radius UX call is partly product judgment).
- **Q5 — Result-card chip**: priority `locality > postal_town > sublocality_1 > sublocality_2 > neighborhood > admin_3 > admin_2 > admin_1 > country > continent > global > political` produces a deterministic chip for **91.3% of multi-type records resolving to a city-shaped chip** (2,762 of 3,026 multi-type records). Hand-validation on a 30-record stratified sample: **24/30 ✅ clean / 4/30 ⚠️ borderline (right area_type, sub-optimal locality choice when ≥2 localities present) / 2/30 ❌ fail (non-Tier-4 contamination — US Verona/Republic PA leaking into IT/CZ jobs)**. Pass+borderline = 93.3% — clears the 80% bar in the brief. Confidence: **medium-high** (recommendation is solid; two open sub-questions are tie-breaker between same-priority entries and a non-Tier-4-contamination filter, both flagged in §7).

Overall confidence: **medium-high**. Q1/Q2/Q3 are sharp, data-supported calls; Q4 has a clear data picture but the UX call is partly product judgment; Q5's rule passes the bar but two open sub-questions remain.

---

## §1 — Methodology

- **Tier-4 scope**: iterates `research/filtered_crawl/listing_pages/page-*.json`, dedupes by `id`. Result: **23,563 unique listings** — exact match to the data-claims audit. The crawler already scoped to Tier-4 per [findings.md §10](../findings.md#10-board-composition-geographic-split-and-partner-feed-pattern); no further filter applied here. *Caveat*: a small number of records have non-Tier-4 leakage in their `location_details` (e.g., `Texas, USA`, `Verona, VA, USA`); these are surfaced as Q5 borderline failures and Q3 noise but don't change the headline picture.
- **Data sources**: listing-level `location_details[]` with `name` / `area_type` / `point` (WKT). Per-job JSON not consulted — the listing-level field is the source-of-truth per [data-fields.md](../reference/data-fields.md).
- **Sampling**: `random.Random(42)` for all stratified samples (Q3 5-per-type; Q4 15 records; Q5 30 records). Hand-classification done in this session by Claude.
- **Distance computation**: Haversine formula, stdlib `math` only. Reference city coordinates hard-coded for known European capitals/major cities.

---

## §2 — Q1: Typeahead population

### Per-area_type coverage

| area_type | distinct names | records reachable | % of corpus |
|---|---:|---:|---:|
| `locality` | 2,335 | 20,050 | 85.1% |
| `administrative_area_level_1` | 162 | 3,191 | 13.5% |
| `country` | 44 | 3,003 | 12.7% |
| `administrative_area_level_2` | 120 | 459 | 1.9% |
| `sublocality_level_1` | 81 | 328 | 1.4% |
| `global` | 2 | 205 | 0.9% |
| `administrative_area_level_3` | 32 | 125 | 0.5% |
| `neighborhood` | 14 | 51 | 0.2% |
| `sublocality_level_2` | 13 | 33 | 0.1% |
| `political` | 5 | 13 | 0.1% |
| `postal_town` | 5 | 12 | 0.1% |
| `continent` | 3 | 7 | 0.0% |

(`pct` columns sum to >100% because most records have multiple `location_details` entries spanning multiple area_types.)

### Coverage of progressively-inclusive include rules

| Rule | distinct typeahead entries | records reachable | % | unreachable |
|---|---:|---:|---:|---:|
| `locality` only | 2,335 | 20,050 | 85.09% | 3,513 |
| `+ postal_town` | 2,340 | 20,061 | 85.14% | 3,502 |
| `+ admin_level_1` | 2,493 | 22,194 | 94.19% | 1,369 |
| `+ admin_1 + admin_2` | 2,609 | 22,528 | 95.61% | 1,035 |
| `+ admin_1/2/3` | 2,634 | 22,619 | 95.99% | 944 |
| `+ admin_1/2/3 + sublocality_1` | 2,714 | 22,887 | 97.13% | 676 |
| city-shaped + admin levels (no `country/continent/global/political`) | 2,741 | 22,943 | 97.37% | 620 |

Adding `country / continent / global / political` to the typeahead would add only 0.5pp coverage but would surface entries like `Germany`, `Europe`, `Remote` — none of which are user-pickable city/region names.

### Typeahead size at common prefixes (locality-only rule)

| Prefix | matches |
|---|---:|
| `Berl` | 6 (Berlin, Germany; Berlingen; Berlevåg; …) |
| `Mun` | 5 |
| `Par` | 13 |
| `Mad` | 4 |
| `Lis` | 5 |
| `Ams` | 4 |
| `Lon` | 11 |
| `Stoc` | 3 |

Typeahead lists at common prefixes are short (3–13 entries). Expanding to `+ admin_level_1` adds at most 1–2 entries per prefix in this corpus.

### Recommendation

**Primary typeahead**: include `locality` + `postal_town` (covers 85.14%; 2,340 entries; clean city-shaped picks).

**Secondary "Regions" tab** (optional V1 affordance, V2 candy if not built): include `administrative_area_level_1` and `administrative_area_level_2` as separate categories. Adding admin_1/2 to the *primary* surface alongside cities would mix scales (`Berlin` city vs `Bavaria` state) and complicate the radius-slider gating decision (Q3).

**Skip from typeahead**: `country`, `continent`, `global`, `political` — these are filter meta-tags (already covered by the country filter at a higher level of the UI) and `political` (13 records, mostly tiny). Their addition would add 0.5pp reachability for high UX cost.

This is consistent with T11's settled "slider visibility gated by `area_type='locality'`" and *refines* it: postal_town (12 records, mostly UK) should travel with locality.

---

## §3 — Q2: Same-name disambiguation

**This is a non-issue at corpus scale.**

- **Distinct names total**: 2,795
- **Names that collide across area_types**: 20 (0.72%)
- **Collision-size distribution**: 19 names appear under 2 area_types; 1 name (`Lisbon, Portugal`) appears under 3.

### The 15 most-frequent collisions

| Name | Per-type counts |
|---|---|
| `Berlin, Germany` | locality=1,195; admin_level_1=6 |
| `Lisbon, Portugal` | locality=190; admin_level_1=13; admin_level_2=3 |
| `Kassel, Germany` | admin_level_2=65; locality=59 |
| `Brandenburg, Germany` | admin_level_1=61; locality=32 |
| `Braga, Portugal` | locality=59; admin_level_1=15 |
| `Stockholm, Sweden` | locality=63; admin_level_1=6 |
| `Würzburg, Germany` | locality=59; admin_level_3=3 |
| `Freiburg, Germany` | locality=28; admin_level_2=14 |
| `Peine, Germany` | admin_level_3=22; locality=1 |
| `Bratislava, Slovakia` | locality=18; sublocality_level_1=1 |
| `Leer, Germany` | admin_level_3=14; locality=1 |
| `Pinneberg, Germany` | admin_level_3=7; locality=7 |
| `Lörrach, Germany` | admin_level_3=7; locality=4 |
| `Saarlouis, Germany` | admin_level_3=5; locality=4 |
| `Washington, DC, USA` | locality=5; admin_level_1=3 |

Looking at the actual collisions:

- **`Berlin, Germany`** is `locality` 99.5% of the time, `admin_level_1` 0.5%. The 6 admin_level_1 records reflect Berlin-the-city-state being tagged at the regional scale (Germany has 16 admin_level_1 states, including the city-states Berlin / Hamburg / Bremen). Not user-confusing — both refer to the same place geographically.
- **`Kassel, Germany`** legitimately has two referents: Kassel (city) and Kassel (county that contains the city). Same name, semantically very close. A candidate filtering by "Kassel" probably wants both.
- **`Lisbon, Portugal`** appears at 3 levels (city / municipality / district) — same place at three scales.
- The 1 record where collision crosses obvious boundaries is `Washington, DC, USA` (USA, non-Tier-4 leakage).

### Recommendation

**Don't build a disambiguation UI.** The corpus does not have the "two different Berlins" problem. If the typeahead is restricted per Q1 to `locality + postal_town` (primary surface) and `admin_1/2` (separate "Regions" tab), collisions structurally cannot occur in the primary surface — and the Regions tab is its own scoping context.

If `admin_level_1/2` were ever merged into the primary typeahead, append `(region)` parenthetically only for the 20 colliding names. Don't apply the parenthetical universally — that's noise for the 99.3% of names that are unambiguous.

---

## §4 — Q3: Radius behavior on non-locality picks

For each non-locality area_type with sampled records, the script inspects the `point` value (typically Google Maps geocoder output) to test whether radius computation is meaningful.

### Country-level distortion

For each country with ≥1 known reference city, distance from `country` point to the city:

| Country | Country point | City distances (km) |
|---|---|---|
| Germany | (51.17, 10.45) | Berlin 346; Munich 351; Hamburg 285; Frankfurt 171 |
| France | (46.23, 2.21) | Paris 410; Lyon 209; Marseille 392 |
| Spain | (40.46, -3.75) | Madrid **6**; Barcelona 508 |
| Italy | (41.87, 12.57) | Rome 7; Milan 483 |
| United Kingdom | (55.38, -3.44) | London 483 |
| Sweden | (60.13, 18.64) | Stockholm 94 |
| Finland | (61.92, 25.75) | Helsinki 200 |

Spain is the canonical example of broken radius semantics: the country centroid is **6 km from Madrid** (effectively coincident) but **508 km from Barcelona**. A `within-50km-of-Spain` filter would inconsistently include Madrid-area roles while excluding Barcelona-area ones — entirely uncorrelated with where in Spain the role actually is.

### Continent / global distortion

For the `continent=Europe` meta-tag:

| Metric | Value |
|---|---|
| Continent point | (54.53, 15.26) — central Poland |
| Min distance to ref city | Berlin 254 km |
| Median distance to ref city | 1,088 km |
| Max distance to ref city | Madrid 2,106 km |

A `within-X-km-of-Europe` filter is meaningless at any X. The Africa point at (-8.78, 34.51) sits 6,000–7,700 km from European cities; if a record is tagged `continent=Africa` plus a real European location, the `Africa` entry should never gate the radius computation.

### Per-area_type radius semantics

| area_type | Radius semantics |
|---|---|
| `locality` | ✅ standard Haversine (point = city center) |
| `postal_town` | ✅ same as locality (5 entries, all UK) |
| `sublocality_level_1/2`, `neighborhood` | ✅ same as locality (sub-city precision) |
| `administrative_area_level_3` | ⚠️ point = region centroid; meaningful for compact regions only |
| `administrative_area_level_2` | ⚠️ same; some level-2 regions span 100+ km |
| `administrative_area_level_1` | ❌ Bavaria spans ~300 km; centroid is 100+ km from major cities (Munich, Nuremberg, Augsburg) |
| `country` | ❌ as shown above; centroid varies wildly vs major cities |
| `continent` / `global` / `political` | ❌ meaningless |

### Recommendation

**Disable the radius slider entirely when the picked entry is one of `country / continent / global / political`.** For `admin_level_1/2/3`, disable for V1 (centroid distortion is unpredictable per-region; calibrating per-region thresholds is out of scope). Enable radius only for `locality + postal_town + sublocality_*  + neighborhood` (the city-shaped types).

This is a conservative refinement of T11's "slider visibility gated by `area_type = 'locality'` with conservative hide-when-uncertain default" — the `area_type` field's full enum confirms the conservative default was correct; the small expansion to `postal_town` and city-sub-levels is data-supported.

The brief asked: *"Q3's recommendation depends on what 'reasonable distortion' means in user terms; the data shows the distortion; the call is partly empirical, partly product-judgment."* This recommendation is conservative-side-of-product-judgment: the data's worst case (Madrid coinciding with Spain centroid while Barcelona is 508 km away) is too inconsistent to ship.

---

## §5 — Q4: The 14.9% no-locality records

### Confirmation

- **3,513** records (14.91% of 23,563) have **no `area_type='locality'` entry** in `location_details`. This matches the audit's check 1 figure exactly.

### What area_types they have instead

| Best-available fallback area_type | Records | % of no-locality |
|---|---:|---:|
| `administrative_area_level_1` | 2,103 | 59.9% |
| `country` | 618 | 17.6% |
| `administrative_area_level_2` | 350 | 10.0% |
| `sublocality_level_1` | 277 | 7.9% |
| `administrative_area_level_3` | 96 | 2.7% |
| `neighborhood` | 36 | 1.0% |
| `(none — empty location_details)` | 22 | 0.6% |
| `postal_town` | 11 | 0.3% |

So 60% of no-locality records DO have an admin_level_1 (state/region) entry — these can be filtered to country/region.

### Sample of 15 records — title-vs-`location_details` mismatch

A common pattern: **the title states the actual city, but `location_details` does not contain a `locality` entry for it**. Examples from the 15-record sample:

| id | Title | Best fallback in location_details |
|---|---|---|
| 74522792 | "Verkäufer Postfiliale … Ascheberg-Herbern in Teilzeit" | `admin_level_1: North Rhine-Westphalia` |
| 55793408 | "Fluggerätelektriker … in Nordholz" | `sublocality_level_1: Nordholz Wurster Nordseeküste, Germany` |
| 74766818 | "Alternance — **LYON**" | `country: France` (only) |
| 72349911 | "Alállomás … (**Székesfehérvár**)" | `country: Hungary` (only) |
| 74766775 | "Engineer Surveyor — Cheltenham or Gloucester" | `country: United Kingdom + global: Remote` |
| 74521282 | "Courier — Spata Attikis, Greece" | `admin_level_2: Attica, Greece` |

The candidate searching `Lyon` (locality) would miss the Lyon Allianz job because that record has only `country=France` in `location_details` despite "LYON" being in the title.

### Recommendation

**Two fallbacks**:

1. **For radius queries** (e.g., "within 50 km of Munich"): **don't surface no-locality records**. Per [design-principles.md §4](../design-principles.md#4-dont-be-stricter-than-the-source), don't impose a constraint the source didn't — but also don't claim radius precision the data doesn't support. A record tagged only `admin_level_1=Bavaria` could be in Munich, Augsburg, or Bayreuth (300 km apart) — a 50 km radius can't honestly include or exclude it. Hide.
2. **For named-region queries** (e.g., "anywhere in Germany", "anywhere in Bavaria"): surface no-locality records through their highest-precision-available area_type. A record tagged `admin_level_1=Bavaria` should match `Bavaria` and `Germany` queries.

The loss to fallback (1): roughly 15% of all records would be hidden when a city-radius is set. Per design-principles.md §3 (trust the candidate's judgment), surface this honestly in the result-list footer ("3,513 records hidden because they don't have a city-precise location — try filtering by region or country instead").

**Out of scope for V1**: title-derived city extraction. The Lyon/Székesfehérvár/Cheltenham examples above could be partially recovered by NER on the title, but the false-positive rate would need empirical validation that this analysis didn't run. Flagged in §7 as a possible V2 candy item.

Confidence: **medium**. The data picture is clear; the fallback-(1) call is partly UX/product judgment (hide-vs-best-effort).

---

## §6 — Q5: Result-card location chip

### Multi-type-record statistics

| Metric | Count |
|---|---:|
| Total listings | 23,563 |
| Records with multiple `location_details` entries spanning multiple area_types | 3,026 |
| Records resolving via the priority rule to `locality` chip | 2,762 (91.3%) |
| `country` chip (no locality available) | 99 |
| `admin_level_2` | 82 |
| `admin_level_1` | 34 |
| `sublocality_level_1` | 26 |
| `neighborhood` / `admin_level_3` / `postal_town` | 23 (combined) |

### Proposed priority rule

```
locality > postal_town > sublocality_level_1 > sublocality_level_2 >
neighborhood > administrative_area_level_3 > administrative_area_level_2 >
administrative_area_level_1 > country > continent > global > political
```

When the picked area_type contains multiple entries, the rule's implementation takes the **first-seen** entry of that type in the `location_details` array. This first-seen tie-breaker is the source of two of the four borderline cases below.

### Hand-validation on a 30-record sample

Each record's "rule chip" was compared against what the chip *should* read for that role, judged against the title plus all `location_details` entries.

| Verdict | Count | Pattern |
|---|---:|---|
| ✅ clean pass | 24 | rule picks the same city the title and source data point to |
| ⚠️ borderline | 4 | rule picks a city of the right area_type but title points to a different (often nearby/smaller) city in the same record |
| ❌ fail | 2 | non-Tier-4 contamination — rule picks a US locality leaked into the record's `location_details` |

**Pass + borderline = 28/30 = 93.3%** — clears the 80% bar in the brief.

### Borderline cases (4)

| id | Title | Rule chip | Other localities in record |
|---|---|---|---|
| 41058591 | "TRAINEE STOREMANAGER — KOBLENZ/MARBURG/WETZLAR" | `Koblenz, Germany` | + Wetzlar, Marburg (rule picks Koblenz; role spans 3 cities) |
| 74518093 | "Verkäufer Postfiliale in 67714 Waldfischbach-Burgalben" | `Mainz, Germany` | + Pirmasens (Waldfischbach not in entries; rule picks first locality alphabetically) |
| 55380979 | "Daimler Truck — Mercedes-Benz **Nauen**" | `Berlin, Germany` | + Nauen (rule picks Berlin first) |
| 74518034 | "Postbote in **Kirn**" | `Koblenz, Germany` | + Kirn (rule picks Koblenz first) |

In all 4, the rule's chip is a real city that the role is associated with — just not the most title-relevant one. The fix would be a tie-breaker that prefers entries whose `name` substring-matches the title.

### Failures (2)

| id | Title | Rule chip | Why it failed |
|---|---|---|---|
| 74517224 | "Hledáme skladníky a řidiče VZV — Pohořelice (CZ)" | `Republic, PA, USA` | non-Tier-4 leakage; the actual CZ city `664 42 Modřice, Czechia` is in the record but the US "Republic, PA" comes first |
| 61024359 | "Addetto / a Vendita" (Foot Locker IT) | `Verona, VA, USA` | the only locality in the record is the US Verona (Virginia); the actual Italian Verona is missing entirely from `location_details` |

Both failures are downstream of an earlier ingestion / source-data issue — non-Tier-4 entries leaking into Tier-4 records' `location_details`. This affects Q3 (radius distortion), Q5 (chip selection), and the corpus-shape concern noted in [findings.md §10](../findings.md#10-board-composition-geographic-split-and-partner-feed-pattern).

### Recommendation

**Adopt the priority rule** as stated. The 91.3%-locality-chip rate on multi-type records is strong, and the 93.3% pass+borderline rate clears the brief's bar.

**Two open sub-questions**, both flagged for follow-up:

1. **Tie-breaker for multiple localities in one record**: 4 of 30 sampled records have ≥2 localities; rule currently picks first-seen. A title-substring-match tie-breaker would resolve 2 of the 4 (Nauen → "Nauen, Germany"; Kirn → "Kirn, Germany"). Cost: minor (one regex check); benefit: ~10–15% of sampled multi-locality cases improve. Worth implementing if cheap; not blocking for V1 ship.
2. **Non-Tier-4 contamination filter**: 2 of 30 (6.7% of multi-type records) have US-state-level entries that should be filtered at ingest. Cost: filter `area_type=locality && country in non-Tier-4` at the import-time location-overrides stage (per T11's `location_overrides.php`). Out of scope for this analysis; flagged.

---

## §7 — Caveats

What this analysis couldn't measure or where the call requires UX judgment beyond data:

- **Sample sizes**: the 30-record Q5 sample carries non-trivial CI on per-pattern rates (the 95% Wilson CI for "24/30 clean pass" is roughly 63–91%). Direction is solid; exact rates are not.
- **Title-derived city extraction (Q4)** was not measured. The data shows ~15% of records lack locality info despite often having city info in the title; a title NER/regex pass could partially recover them. Building such a thing is V2 candy; even V1's V2-candy doc could capture this.
- **Per-region radius calibration (Q3)**: the recommendation disables radius for non-locality picks. A more permissive design would calibrate a per-`admin_level_1` "reasonable radius" (say, 100 km for compact regions, 300 km for sprawling ones) — out of scope here.
- **Same-name disambiguation across countries (Q2)**: at corpus scale only 0.72% of names collide; if the corpus grew to include more countries with shared place names (e.g. Naples FL vs Naples IT), the disambiguation count could rise. The recommendation generalizes — append `(region)` only on collision — and would scale.
- **`area_type` enum stability**: this analysis snapshots 12 distinct values. Source data is Google-Maps-geocoder-derived; future imports could surface new area_types not seen in this corpus (e.g. `airport`, `establishment`). The chip-priority rule and typeahead-population rule both ignore unknown area_types by default — the failure mode is "record doesn't show in typeahead" not "wrong behavior." Acceptable.
- **Q4 fallback-(1) ("hide no-locality records when radius is set")** is a product-judgment call. The data clearly shows radius can't honestly include/exclude `admin_level_1`-only records, but a counter-argument would be "show them with a 'region match' badge." Both are defensible; the recommendation is the conservative one.
- **Q3's continent/global distortion** uses my hard-coded reference cities, which are mostly large European capitals. A more thorough check would sample 20+ smaller cities to confirm the median-distance figure is representative; given how decisive the result already is (median 1,088 km from Europe centroid), a larger probe wouldn't change the call.

---

## §8 — Cross-references

- [v1-design-log.md T18](../v1-design-log.md#t18--locationtype-design-pass) — the active thread this analysis informs.
- [v1-design-log.md T11](../v1-design-log.md#t11--city-counts-in-typeahead--radius--outside-berlin-handling) — the original radius-slider thread; the recommendations here refine T11's settled "gated by `area_type='locality'`" rule (to add postal_town + sublocality_*) and confirm T11's conservative-default direction.
- [investigation/data_claims_audit.md](data_claims_audit.md) — check 13 surfaced the 12-value enum; check 1 surfaced the 14.9% no-locality figure.
- [reference/data-fields.md `location_details` row](../reference/data-fields.md) — the canonical data dictionary entry, recently updated with the full enum.
- [findings.md §14](../findings.md#14-location-data-geo-coverage-city-distribution-and-city-filter-mechanics) — the pre-audit "city vs region" framing this analysis refines.
- [design-principles.md §3 / §4 / §13](../design-principles.md) — load-bearing principles cited in Q4 and Q5 recommendations.
