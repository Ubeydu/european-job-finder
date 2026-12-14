# Search architecture

The V1 search engine pick, the query model, and the architecture of the composite ranker — locked in via [issue #29](https://github.com/Ubeydu/imaginejobs/issues/29) after a multi-pass deliberation including an FTS5 spike ([investigation/fts_spike.md](investigation/fts_spike.md)) and a held-out term-distribution analysis ([investigation/search_term_distribution.md](investigation/search_term_distribution.md)).

This doc captures the **architecture** — what queries the substrate; what fields get searched; what components feed into the ranker. **Weights and formulas are deferred** to a post-[#30](https://github.com/Ubeydu/imaginejobs/issues/30) calibration phase — see §6 below.

Sister docs: [design-principles.md](design-principles.md) for the load-bearing principles cited here; [findings.md](findings.md) for the empirical corpus knowledge that shaped the picks; [plan.md](plan.md) §"App build — V1 lock-in" for the broader V1 spec; [v1-design-log.md](v1-design-log.md) for the deliberated UX threads.

---

## TL;DR

V1 ships **Option D — hybrid SQL + FTS5**. Structured filters (country, language, years, role, tech stack, dedup, etc.) are pure SQL on indexed columns of the relational tables. The free-text search box runs through SQLite's FTS5 virtual table (`tokenize='trigram'`), which indexes the listing's title, full description, and organization name. Results are ranked in PHP via a **composite scorer** that combines column-weighted FTS5 BM25 with several non-text components (recency, dedup-canonical bonus, description quality, role-match, language-match). The scorer's per-result breakdown drives an **explainer mode** — click a result, see why it ranked where it did. Components are designed; weights are deferred to a calibration phase that runs post-import (#30 ships the data).

---

## 1. The decision — Option D (hybrid SQL + FTS5)

The four options weighed in #29:

| Option | What | Why rejected (or picked) |
| --- | --- | --- |
| **A. SQLite FTS5 alone** | FTS5 over all listings, including the structured filters | Treats every filter as a free-text match; loses the structured-data leverage of the relational schema. |
| **B. Meilisearch** | OSS faceted-search engine, separate service | Gets multilingual stemming + typo tolerance for free, but the *interesting learning surface* (composite ranking, explainer mode) is delegated to a black box. Adds a service to the stack. Not picked. |
| **C. From scratch** | Build inverted index + BM25 + tokenizer in PHP | 2–3 weeks of plumbing reinventing what FTS5 gives free. The actually-interesting parts (ranking design, scoring) are preserved under D anyway. Not picked. |
| **D. Hybrid SQL + FTS5** | SQL/Eloquent for structured filters; FTS5 only for the free-text box; custom composite scorer on top | **Picked.** Substrate is solid (SQLite + FTS5, both proven); ranking surface is fully under our control; the composite scorer + explainer mode are real custom-search work. |

**Free-text is treated as a first-class search medium**, not a secondary affordance to filters. Per the analysis in [investigation/search_term_distribution.md](investigation/search_term_distribution.md), candidates routinely search for terms that aren't enumerable as filter chips ("postgres", "kubernetes", specific company names, language requirements). The architecture optimizes both axes equally — structured filters narrow the corpus to a relevant slice; FTS5 finds within it.

---

## 2. The two-layer query model

Every search request resolves through two layers. They compose; they aren't alternatives.

### Layer 1 — Structured filters (SQL/Eloquent)

The filters defined in [defaults-rationale.md](defaults-rationale.md) (country, language, years-of-experience, role taxonomy, tech-stack include/exclude, work mode, salary range, etc.) drive WHERE clauses against the relational tables. Each filter maps to one or more columns or join tables in the schema (see [web/database/migrations/2026_05_07_000001_create_listings_schema.php](../web/database/migrations/2026_05_07_000001_create_listings_schema.php)).

```sql
-- Layer 1: structured filters narrow the corpus
SELECT id FROM listings
 WHERE is_canonical = 1
   AND is_polluted = 0
   AND extracted_years_min <= 5
   AND role_top_level = 1
   AND id IN (SELECT listing_id FROM locations WHERE country = 'Germany')
   AND id IN (SELECT listing_id FROM listing_languages WHERE language = 'en');
```

Layer 1 always runs. It eliminates the bulk of the corpus before Layer 2 ever touches FTS5 — typically narrowing the 13,158 deduplicated entries to a low-thousands-or-fewer slice.

### Layer 2 — Free-text search (FTS5)

If the candidate has typed a query, Layer 2 intersects Layer 1's result set with FTS5 matches:

```sql
-- Layer 2: FTS5 narrows further by free-text relevance
SELECT rowid AS id, bm25(listings_fts, 20.0, 1.0, 5.0) AS fts_score
  FROM listings_fts
 WHERE listings_fts MATCH 'postgres backend'
   AND rowid IN (<Layer 1 result set>)
 ORDER BY fts_score;
```

FTS5 returns each matching listing with a BM25 score (negative; lower = better). When the candidate hasn't typed anything, Layer 2 is skipped and the composite scorer runs on Layer 1 alone.

### Worked example

A candidate with these filters set: `country=Germany`, `requires_languages⊆{en}`, `years_max=5`, `role=Software & Data Engineering`, types into the search box: `postgres backend`.

1. **Layer 1** narrows 13,158 → ~600 records (Germany + English-OK + ≤5 years + software role).
2. **Layer 2** runs `MATCH 'postgres backend'` over those 600, returns ~30 with BM25 scores ranked title-heavy.
3. **PHP composite scorer** (§5) folds in recency, dedup canonical bonus, language-match, etc., and produces the final ranked list.
4. **Explainer mode** (§7) keeps the per-record breakdown alongside the score so the candidate can ask "why this rank?"

---

## 3. What gets searched — multi-field, title-boosted

The FTS5 virtual table indexes **three columns**, defined in the migration:

```sql
CREATE VIRTUAL TABLE listings_fts USING fts5(
    title,             -- short, high-signal: the job title
    description_text,  -- long, the rendered HTML-stripped JD body
    indexed_org_name,  -- the employer name (e.g., "Deutsche Post")
    tokenize = 'trigram'
);
```

By default, `MATCH` searches across **all three columns** simultaneously. This was a deliberated decision via the search-term distribution analysis ([investigation/search_term_distribution.md](investigation/search_term_distribution.md)).

### Why multi-field beat title-only (Path A vs Path B)

Two paths were on the table. Path A: index three columns, search all three, boost title at ranking time. Path B: index three columns but default-restrict queries to title only; expose multi-field via an opt-in toggle.

The held-out term analysis decisively favored Path A:

- **Tech terms almost never appear in titles.** Postgres, Kubernetes, React are mentioned in the description body of many jobs whose titles read "Senior Backend Engineer" or "Fullstack Developer." A title-only default loses 77–98% of real matches per term tested.
- **The Postbote case is the cleanest single argument.** Deutsche Post titles its postal-delivery jobs as "Zusteller" / "Fachkraft Postdienstleistungen" — the word "Postbote" appears only in the description. 511 records match "Postbote" via description-only; all 511 are real postal jobs.
- **Description pollution exists but is manageable via column weighting.** Common-noun terms like "Manager" surface ~80% noise on description-only matches; tech terms and occupation-specific terms run 87–100% real. The bimodal split (clean cluster vs polluted cluster) is large enough to flag in the architecture; small enough that aggressive title-boosting at the BM25 column-weight layer (§4 below) suppresses the noise without dropping the real matches.

### Column weighting at ranking time

FTS5's `bm25()` accepts per-column weight multipliers. The current intent is title-heavy weighting:

```sql
ORDER BY bm25(listings_fts, 20.0, 1.0, 5.0)
-- positional args = column order from CREATE VIRTUAL TABLE:
--   title=20.0, description_text=1.0, indexed_org_name=5.0
```

Title matches outweigh description matches by a 20× factor, with org-name weighted moderately above description. This pushes title-only matches firmly to the top of results while description-only matches still surface (just lower-ranked). The Postbote→Zusteller case still works; the React-in-nice-to-have-list case ranks far below React-titled jobs.

**Specific weight values are illustrative, not committed.** They will be calibrated empirically once #30 lands the import script and the full corpus is queryable. See §6.

### Known caveats

- **SAP-3-letter substring matches** under trigram tokenization. The string "SAP" appears as a 3-letter substring inside "ASAP", "WhatsApp", "Hansaplast" and other tokens. The trigram index doesn't distinguish word boundaries from substring matches, so SAP queries occasionally surface a tangentially-mentioned record. Out of scope for V1; document and accept.
- **The 295 polluted scraping-artifact records** ([findings.md §11](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)) are excluded at index-time via the `is_polluted` flag. The migration's index definition does NOT enforce this — the import script (#30) does, by INSERTing only `is_polluted=false` records into `listings_fts`.

---

## 4. Tokenizer choice — `trigram`

Picked in #29 over the FTS5 default (`unicode61`) based on the spike at [investigation/fts_spike.md](investigation/fts_spike.md). Headline findings on a 2,000-record sample:

| Probe | `unicode61` hits | `trigram` hits | Verdict |
| --- | ---: | ---: | --- |
| `kube` (EN partial-word infix) | 0 | 29 | trigram catches kubernetes; unicode61 misses entirely |
| `bote` (DE compound infix) | 0 | 477 | trigram catches Postbote; unicode61 misses entirely |
| `python` (EN single token) | 98 | 98 | identical hit count, near-identical top-5 ordering |
| `senior python engineer` | 21 | 32 | trigram finds 11 additional real matches via word-segmentation differences |
| `developer*` (prefix wildcard) | 51 | 52 | both work; effectively identical |

**The substring-matching property is load-bearing for two reasons:**

1. **German compound nouns.** ~53% of the corpus is in German per [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes). German welds words together (`Postbote` = `Post` + `Bote`); a candidate typing `bote` should find Postbote jobs. `unicode61` cannot do this without per-language morphology infrastructure (which we explicitly chose not to build, given the multilingual scope).
2. **Multilingual coverage with no per-language code.** Trigrams are script-agnostic — Greek, Czech, Polish queries work identically without per-language vocabulary. This is the persona-agnostic substrate that [design-principles §7](design-principles.md#7-persona-agnostic-design) demands.

### Cost

- Index size: 2.35× the `unicode61` baseline. ~280 MiB at full corpus scale (vs ~120 MiB). Negligible at 22.5k records.
- Build time: ~3.6× slower (1.67s vs 0.46s on the 2k spike sample). Linear in corpus size; negligible at full scale.
- Query latency: indistinguishable from `unicode61` on the spike (sub-millisecond on most probes).

### Known limitation: no fuzzy matching by default

FTS5's trigram tokenizer does not provide typo tolerance. A query for `developr` (typo for `developer`) returns zero results. This was confirmed by the spike's EN-9 probe.

This is a tokenizer-independent FTS5 property — `unicode61` has the same gap. Out of scope for V1; revisit if user feedback indicates typos are a real issue. Mitigations available later if needed:

- **Trigram-based fuzzy search via Jaccard similarity** on the candidate's last token (FTS5 doesn't natively expose this; would need a small PHP wrapper).
- **Switch to Meilisearch for the search box only.** Possible without abandoning the rest of the architecture; FTS5 and Meilisearch can coexist.

---

## 5. Composite scorer architecture (components only — weights deferred)

The composite scorer runs in PHP after Layer 1 + Layer 2 have produced a candidate set. For each candidate listing, the scorer computes per-component sub-scores, sums them with calibrated weights, and produces a final score. The per-component breakdown is preserved alongside the score so the explainer mode (§7) can render it.

**This section enumerates the components and where each is computed. It does NOT specify weights or exact formulas** — those are calibrated empirically post-#30 (see "Calibration" subsection below).

### Component inventory

| Component | What it measures | Where computed | Notes |
| --- | --- | --- | --- |
| `freetext` | FTS5 BM25 score (when a query was typed) | FTS5 | Already column-weighted via `bm25(fts, 20.0, 1.0, 5.0)`. Returned as a relevance score; normalized in PHP. Skipped when no free-text query. |
| `recency` | How recently the job was posted | PHP from `listings.created_at` | Decay function over time. Tunable. |
| `description_quality` | Whether the JD is non-degenerate (per [findings.md §11](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)) | PHP from `is_polluted` + `description_text` length | Penalizes the cookie-policy-text Nagel records, the Bertelsmann-stub pattern, AND the 39 records ([investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 7) where `has_description=True` but rendered text is 0 chars. The length-based gate is the safe one — never gate on `has_description` boolean alone. Already in [config/imagine_defaults.php](../web/config/imagine_defaults.php) `sort_weights`. |
| `cluster_canonical_bonus` | Slight boost to canonical cluster members | PHP from `is_canonical` | Reinforcement, not a primary signal — Layer 1 already filters to canonicals by default. Already in `imagine_defaults.php`. |
| `role_match` | Match strength between candidate-preferred role and the listing's `role_category` | PHP from `role_top_level` / `role_leaf` + the candidate's profile | Soft signal per [findings.md §16](findings.md#16-job-role-taxonomy-and-classification) — uses the high/low confidence tier. |
| `language_match` | Whether the candidate's languages cover the listing's `requires_languages` set | PHP from `listing_languages` join + candidate.speaks set | Subset check (`requires_languages ⊆ candidate.speaks`). |
| `tech_stack_match` | Tech-stack include/exclude signal | PHP from `listing_tech_stack` join + candidate's stack preferences | Per [findings.md §17](findings.md#17-tech-stack-vocabulary-and-extraction-calibration). May surface as a positive (have it) or negative (excluded) component. |
| `sponsorship_signal` | Reserved placeholder — not derivable from current corpus | n/a | Already in `imagine_defaults.php` at weight 0; placeholder for future contributions. |

### Where each component is computed (architectural shape, not implementation)

- **FTS5** computes `freetext` natively via `bm25()`. This is the only component owned by the search substrate.
- **SQL/Eloquent** is the source of all per-record fields (Layer 1 returns the candidate listings with their structured columns already loaded).
- **PHP** is where every other component is calculated and where they're combined into the final score. PHP also owns the per-component breakdown that drives the explainer mode.

This split is deliberate. We don't push complex scoring into SQL (would lock us to the substrate); we don't push it into FTS5 (would lock us to BM25). PHP is the seam where new components can be added, weights can be retuned, and the explainer breakdown can be exposed without touching the substrate.

### Calibration

The actual **weight values and formula choices** are not committed in this architecture doc. Per [design-principles §13 (empirical, human-validated calibration)](design-principles.md#13-empirical-human-validated-calibration), pulling weights out of thin air would be exactly the failure mode the project tells us to avoid. Weights need real corpus data to calibrate against, and the import script (#30) hasn't run yet — there's no listings table loaded.

**Calibration is therefore queued as a follow-up issue**, opened after #30 ships data. Inputs to the calibration:

- 30–50 hand-crafted candidate-query scenarios with hand-ranked expected results
- Stratified sampling across the spectrum surfaced in [investigation/search_term_distribution.md](investigation/search_term_distribution.md) (clean terms vs polluted terms; tech vs occupation-specific)
- Mirroring the held-out validation methodology used in Phases 2/4 — calibration set and validation set non-overlapping (§15)

The four `sort_weights` slots already in [config/imagine_defaults.php](../web/config/imagine_defaults.php) (`recency`, `description_quality`, `cluster_canonical_bonus`, `sponsorship_signal`) carry `TODO[#29-calibrate]` markers and provisional weights. The remaining components (`freetext`, `role_match`, `language_match`, `tech_stack_match`) are added to that config at their default initial values during this issue's implementation, with `TODO[calibrate]` markers.

---

## 6. Explainer mode — per-result scoring breakdown

Every result card in the search UI exposes a `?` affordance that, when clicked or hovered, reveals the per-component breakdown that produced the result's rank.

### Data path

The composite scorer (§5) computes a per-result `score` AND a `score_breakdown` array. Both are returned alongside the listing payload to the Inertia/Vue frontend. The breakdown is a small structured object:

```json
{
  "score": 1.83,
  "score_breakdown": {
    "freetext":               { "weighted": 0.50, "raw": 1.0,  "note": "title:postgres + body:backend" },
    "recency":                { "weighted": 0.40, "raw": 1.0,  "note": "posted 12 days ago" },
    "role_match":             { "weighted": 0.30, "raw": 1.0,  "note": "Software & Data Engineering — top-level match" },
    "description_quality":    { "weighted": 0.30, "raw": 1.0,  "note": "3,890 chars, not flagged polluted" },
    "language_match":         { "weighted": 0.20, "raw": 1.0,  "note": "en+de required, you speak en" },
    "cluster_canonical_bonus":{ "weighted": 0.10, "raw": 1.0,  "note": null }
  }
}
```

Each breakdown entry has the **weighted contribution** to the final score, the **raw component value** (pre-weight), and an optional **human-readable note** explaining why that component contributed what it did. The frontend renders this as a small panel — exact UI affordance is part of the V1 build, not this doc.

### Why this matters

Per [design-principles §3 (trust the candidate's judgment)](design-principles.md#3-trust-the-candidates-judgment) and [§13 (empirical, human-validated calibration)](design-principles.md#13-empirical-human-validated-calibration), the candidate is owed honesty about how the system works. Search rankings are opaque by default in most platforms; the explainer mode is the architectural commitment to transparency. It also doubles as a debugging surface — if a result ranks higher than expected, the breakdown shows why immediately.

The explainer mode is a real portfolio-quality affordance — *"I built a multilingual ranked search where every result can explain why it ranked where it did"* is interview-grade work.

---

## 7. Known limitations + V2 candidates

### V1 known limitations (documented and accepted)

1. **No fuzzy / typo matching.** FTS5 returns no results for misspelled queries. See §4. Mitigation: add a `Did you mean ...?` affordance later if user feedback indicates this bites.
2. **SAP-3-letter substring matches** (and similar). Trigram tokenization can't distinguish "SAP" the company from "SAP" inside "ASAP". Acceptable at V1; the heavy title-boost ranking pushes the worst offenders down.
3. **Greek/long-tail-language ranking unmeasured.** The spike's Greek probe returned 0 results because the 2k random sample didn't include Greek records (they're ~0.3% of the corpus per [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes)). Both tokenizers handle the script gracefully (no errors); ranking quality on Greek-language JDs is an open empirical question that V1 doesn't answer.
4. **Description-only matches for high-frequency terms.** Per [investigation/search_term_distribution.md](investigation/search_term_distribution.md), terms like "Manager" surface ~80% noise on description-only matches. Title-boosting suppresses but doesn't eliminate this. **Resolved post-launch for multi-word queries** by the [#94](https://github.com/Ubeydu/imaginejobs/issues/94) two-mode sanitizer (see §8 and [findings.md §22.6](findings.md#226-94--fts-word-bag-fix-two-mode-sanitizer--smart-empty-state)) — multi-word free-text now retrieves via `"phrase" OR NEAR(words, 100)` instead of bare implicit-AND, dropping 22-98% of word-bag noise per query without regressing single-word retrieval. Tangential single-word matches are still possible but bounded by title-boost.

### V2 candidates (out of scope for V1)

- **Off-the-shelf morphology library** for German compound splitting. Hunspell or similar; would lift compound-term recall further. Bigger lift than trigrams alone.
- **Learned per-user weights.** V1 weights are persona-agnostic (per [design-principles §7](design-principles.md#7-persona-agnostic-design)). V2 would let weights drift toward what a specific candidate actually clicks/engages with — defaults become priors.
- **Semantic search via embeddings.** Keyword search has obvious gaps ("postgres" doesn't match "PostgreSQL DBA roles" if neither word matches). Local sentence-embeddings via SBERT-style models could complement FTS5. Substantial work; held in reserve.
- **Switching the free-text path to Meilisearch.** Possible if FTS5's gaps (no fuzzy, SAP-substring, etc.) become actually painful. The two-layer query model abstracts cleanly; the rest of the architecture wouldn't change.
- **Faceted-search counts on filter chips** — *"Country = Germany (1,247 jobs) | France (823 jobs)"*. Cheap to compute via additional SQL aggregations; probably ships in V1's filter UI, but not architecturally specified here.
- **Per-query column restriction** — `title:postgres` to force a title-only match. FTS5 supports this natively; V1 doesn't expose it as a UI affordance. V2 power-user feature.

---

## 8. Free-text query composition (post-#94 evolution)

The original FTS5 retrieval (§2 Layer 2) bound the sanitized `?q=` text into `listings_fts MATCH ?` as an implicit-AND list of quoted tokens. This was sufficient for single-word queries but produced description-only word-bag noise on multi-word queries (limitation #4 in §7). [#94](https://github.com/Ubeydu/imaginejobs/issues/94) replaced the single-mode sanitizer with a two-mode design selected by the candidate via syntax. Full calibration story in [findings.md §22.6](findings.md#226-94--fts-word-bag-fix-two-mode-sanitizer--smart-empty-state); the architectural shape:

### Two modes by syntax

| Input shape | Mode | FTS5 expression emitted |
| --- | --- | --- |
| 2+ words, no comma | **Phrase** | `"w1 w2 …" OR NEAR("w1" "w2" …, 100)` |
| Contains comma (2+ chunks) | **Keyword** | one phrase-literal per comma-delimited chunk, FTS5-implicit-AND'd |
| 1 word | unchanged | `"w"` |
| 0 word tokens | unchanged | NO_MATCH sentinel |

Phrase mode is the default. Keyword mode is the explicit opt-in for scattered-keyword intent, where each comma-separated chunk can itself be a multi-word phrase (`react, machine learning` → `"react" "machine learning"`, not `"react" "machine" "learning"`). NEAR distance N=100 is calibrated against the live corpus; see findings.md §22.6.

### No silent word-bag fallback

When phrase mode returns zero, the substrate does NOT degrade to bare word-bag matching. The empty-state UI surfaces tailored recovery tips instead (see "Smart empty state" below). This is design-principles.md §3 + §11 — honest empty state over LinkedIn-style engagement-driven noise.

### Smart empty state (closes [#104](https://github.com/Ubeydu/imaginejobs/issues/104) at the same time)

A separate UX gap surfaced during #94 verification: token-based FTS and concept-based filters (Phase 3 role classifier, Phase 4 tech extractor) answer different questions. The query `laravel developer` matches zero jobs in FTS but the `Tech: Laravel` filter has matches via the concept-aware extractor. The fix bridges the gap explicitly: when `total === 0`, `EmptyStateTips::compute(FilterState)` produces a list of structured tip objects that the Vue empty state renders as clickable Inertia links. Three tip kinds (priority order):

1. **`tech_filter_suggestion`** — typed words exact-match against `tech_terms.canonical_name`; suggest applying the corresponding Tech filter with the count it would yield.
2. **`try_keyword_mode`** — phrase mode was used; suggest the comma-separated equivalent.
3. **`chunk_not_found`** — keyword mode was used and one multi-word chunk has no phrase match in the corpus; suggest splitting that chunk.

Architecture is extensible: future tip kinds (role-keyword detection, synonym expansion, fuzzy typo correction) plug in as new `kind` discriminator values without breaking existing consumers.

### Files

- `web/app/Imagine/Search/FtsQuerySanitizer.php` — two-mode logic, `NEAR_DISTANCE = 100`, public `tokenize()` shared with `EmptyStateTips`, `wasPhraseModeUsed()` for the empty-state tip gating.
- `web/app/Imagine/Search/EmptyStateTips.php` — tip computation, three `KIND_*` constants, called only when `total === 0`.
- `web/app/Imagine/Search/SearchService.php` — `empty_state_tips` in the response envelope; computed only when `total === 0`.
- `web/resources/js/components/SearchTips.vue` — per-kind rendering; clickable `<Link>` to pre-built `suggested_url`.
- `web/resources/js/pages/Results.vue` — `searchTips` prop, renders `<SearchTips>` between `EmptyState` and the "Reset all filters" button.

---

## 9. Cross-references

- **Schema:** [web/database/migrations/2026_05_07_000001_create_listings_schema.php](../web/database/migrations/2026_05_07_000001_create_listings_schema.php) — defines the `listings_fts` virtual table and tokenizer choice.
- **Defaults:** [web/config/imagine_defaults.php](../web/config/imagine_defaults.php) — `sort_weights` block enumerates the calibration-pending component weights.
- **Spike:** [investigation/fts_spike.md](investigation/fts_spike.md) — `unicode61` vs `trigram` head-to-head on 2,000 records.
- **Distribution analysis:** [investigation/search_term_distribution.md](investigation/search_term_distribution.md) — held-out term-by-term assessment of description-only-match pollution.
- **Principles cited:** [design-principles.md](design-principles.md) §3, §4, §7, §13, §15.
- **Empirical context:** [findings.md](findings.md) §11, §13, §16, §17 (corpus shape, derived signals).
- **V1 product spec:** [plan.md](plan.md) §"App build — V1 lock-in"; [v1-design-log.md](v1-design-log.md).
