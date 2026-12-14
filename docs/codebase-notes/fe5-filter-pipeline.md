# FE-5 / FE-6 filter + results pipeline — navigation map

## What this covers

End-to-end data flow for the candidate-facing `/` page: from URL state through the controller and search/options layers into Inertia props, and how the Vue components read and write that state back. Covers both the FE-5 filter UI (#73) and the FE-6 results composition layer (#63 — cluster-card interleave, counterfactual-hint rendering, empty-state recovery, T17 ribbon, pagination).

Use this to orient before extending the results page (FE-7 detail page, future axis additions). Skips axis-specific UX decisions — those live in [v1-design-log T07-T19](../v1-design-log.md) and the FE-5 closing notes in [v1-frontend-plan.md](../v1-frontend-plan.md).

## Key findings

### 1. Request lifecycle

```
GET /?filter=<base64>&q=<text>
  → ResultsController::__invoke
    → FilterStateCodec::decode($filter, $q)              // returns URL-partial array
    → SearchService::fromPdo($pdo)->search($urlPartial, $page, $perPage)  // SmartDefaultsResolver + QueryBuilder(+FtsQuerySanitizer) + scorer + HintsEngine
       ├ TechMatchLoader::annotate($rows, $state)   // #121, pre-score, ALL matching rows, only when tech_include set → `tech_match_strength` (feeds graded tech_stack_match)
       ├ TechMatchLoader::attachChips($pageRows, $state)  // #121, post-paginate, ≤per_page rows, EVERY search → `tech_chips` (full stack, matched-first) for ResultCard
       └ returns ['rows', 'total', 'page', 'total_pages', 'filter_state' (resolved), 'hints', 'snapshot_anchor_unix_ts', …]
    → ClusterMemberLoader($pdo)->attach($result['rows'])          // FE-6: cluster heads (cluster_size>1) get a `cluster` sub-object
    → SmartDefaultsResolver::fromConfig()->resolve($urlPartial)   // a SECOND resolve (cheap; FilterOptionsProvider needs the resolved state)
    → FilterOptionsProvider::options($resolvedState, $total)      // axis option bundle + dynamic counts
  → Inertia::render('Results', [
       filterState:       resolved (defaults filled in) — what controls SHOW
       filterStateRaw:    URL-explicit only — what the chip row reads for most axes
       q, results (rows may carry `cluster`), total, pagination, counterfactualHints, snapshotMeta,
       axisOptions:       per-axis option lists + dynamic counts
    ])
```

`?page=N` is read from the query string by `ResultsController` (1-indexed, default 1). It is NOT inside the `?filter=` blob — `useFilterUrlState.pushUrl` never emits `page`, so any filter/query write naturally drops it (resets to page 1); only `setPage()` re-adds it.

**Gotcha — only `?filter=` (base64-JSON) + `?q=` + `page`/`per_page` are read.** Bare axis params (`?tech_include[]=Java`, `?countries[]=Germany`, …) are **silently ignored** — the controller hands the codec only `filter` and `q`, so a hand-built bracket-param URL renders the unfiltered page with no error. Any test/demo URL must use the base64 envelope: `rtrim(strtr(base64_encode(json_encode($axes)), '+/', '-_'), '=')` (URL-safe RFC 4648 §5, matching `FilterStateCodec::base64UrlEncode`). This bit two debugging sessions before being written down.

### 2. Source-of-truth split inside Vue components

- Components read **resolved `filterState`** when they need to show the current narrowing (`FilterMultiSelect.currentValues`, `ActiveFilterChips` for the **language axis** only).
- Components read **URL-explicit `filterStateRaw`** when they need to show "what the candidate has touched" (`ActiveFilterChips` for every axis other than language).
- This split exists because the language axis has a non-null default (`['en']`). Showing the EN chip only when it's explicit would hide a load-bearing constraint; showing every default as a chip would clutter the row for axes that default to null.

### 3. Writing back to URL — `useFilterUrlState` composable

Every interaction goes through one composable: `web/resources/js/composables/useFilterUrlState.ts`.

- Reads page props (`filterState`, `filterStateRaw`, `q`) reactively.
- Writes via `router.get(home.url(), {filter, q}, {preserveScroll: true, preserveState: true, replace: true})` — never `fetch`, never `axios`.
- Mirrors `FilterStateCodec::base64UrlEncode` exactly (RFC 4648 §5 URL-safe alphabet, no padding, UTF-8 safe).
- Free-text input is debounced 250 ms (`setQueryDebounced`); structured-axis writes are not.
- `clearAll()` writes `{languages: []}` (explicit opt-out) instead of an empty URL, so the EN default doesn't refill.

### 4. Per-axis count semantics

| Axis kind | Backend method | Count semantic |
|---|---|---|
| Country | `topCountries(state)` | β isolated — count if you picked just this country (other filters held) |
| Industry | `topIndustries(state)` | β isolated |
| Seniority / Role | `withListingColumnCounts(...)` | β isolated — single GROUP BY on listings |
| Language | `withLanguageCounts(state, totalForState)` | **Path 1 click-aligned-with-delta** — checked options show `$totalForState`; unchecked show `+delta` (extra jobs unlocked by adding) or absolute (when current is opt-out) |
| City typeahead | `topCities()` | Counts removed (set-subset radius made dynamic counts too expensive) |
| Tech terms | `techTerms()` | No counts; 389 canonical strings |

Country / industry / seniority / role exclude their own axis from the WHERE before grouping (so each option's count reads as "if I picked just this single value").

**Tech exclude is ecosystem-aware (#113).** `QueryBuilder::clauseTechExclude` expands the candidate's excluded terms through `App\Imagine\Search\TechRelationships` (a static `parent → [precise sisters]` map): excluding `Java` also hides `Spring Boot`/`Hibernate`/… jobs that never extracted the `Java` token. SQL is two-tier — directly-typed term `required`-only, sisters `required` OR `nice_to_have`. The same map ships to the frontend as `axisOptions.tech_relationships` and drives the "Also hides the Java ecosystem: …" hint in `FilterTechTypeahead.vue`. Full rationale + leak analysis: [findings.md §23](../findings.md#23-tech-stack-exclude--ecosystem-aware-sister-expansion-113). Include-side expansion deferred to [#121](https://github.com/Ubeydu/imaginejobs/issues/121).

### 5. The opt-out sentinel — `languages: []`

`FilterStateCodec` preserves empty list axes through encode/decode round-trip — this is the **only** axis where `[]` is meaningful (every other axis's `[]` decodes to "axis absent"). `QueryBuilder::clauseLanguages` returns null (skips the clause) when `state->languages === []`, producing "no language filter" instead of "candidate speaks zero languages."

The opt-out sentinel is what the `clearAll()` and "uncheck the only checked language" gestures write. If you add a new axis with a non-null default, you'll need similar codec preservation + QueryBuilder skip-clause logic.

### 6. Performance cliffs to remember

- **Per-request `ANALYZE` is NOT run** — but `ANALYZE` must be in the SQLite stat tables from the last `bin/refresh.sh` for the EXISTS-heavy filter queries to use the right indexes. Without it, single-axis filter clicks take 5-30 s. See [findings.md §20](../findings.md#20-fe-5-filter-ui-architecture--performance).
- **The bulk SELECT must not load `description_text`** — `QueryBuilder::buildSelect` uses `SUBSTR(description_text, 1, 500) AS description_preview` + `LENGTH(description_text) AS description_text_len`. Full-corpus queries (~22k rows) blow past 128 MB if the body comes through.
- **`memory_limit` is bumped to 512 MB in `ResultsController`** as a band-aid for the full-corpus opt-out path. Real fix is FE-2 scorer batching.
- **First request after server restart takes ~20 s** (PHP opcache + WAL recovery + cold cities cache). Subsequent: <1 s. Don't trust the first request when measuring.

### 7. Caching

`FilterOptionsProvider` uses the Laravel cache (`database` driver — same SQLite file, OK with WAL) with these keys, all rooted on the snapshot anchor (`MAX(created_at)` over the active canonical corpus):

- `filter_options:cities:v2:{anchor}` — top-200 cities + lat/lng (~700 ms cold compute)
- `filter_options:t19_available:v1:{anchor}` — boolean
- `filter_options:tech_terms:v1:{anchor}` — 389-row vocabulary
- `filter_options:lang_uncheckedaddcounts:v2:{anchor}:{state-hash}:{current-langs}:{opts-hash}` — language deltas

The snapshot anchor invalidates everything automatically when `bin/refresh.sh` runs (max(created_at) changes ⇒ different cache key). TTL is a 24h ceiling.

### 8. Adding a new filter axis — the four-mirror invariant

The set of filter axes is **enumerated by hand in four independent places**, deliberately *not* a shared constant. `FilterStateCodec`'s docblock states the rationale: mirror, don't import, so each class stays independently auditable. Adding an axis (or renaming one) means touching **all four**:

1. `FilterState::__construct` — the promoted property (the canonical shape).
2. `FilterState::toArray()` — must list the same axes (minus `explicit`). Load-bearing for *correctness*, not just debug: `FilterState::with()` rebuilds from `toArray()`, so an axis missing here is silently dropped by every `with()` copy.
3. `FilterStateCodec::AXIS_NAMES` — the URL ↔ array allow-list (unknown keys are silently dropped at the URL boundary).
4. `SmartDefaultsResolver::AXIS_NAMES` — the config-defaults ↔ URL-override allow-list.

Two **reflection drift-check tests** fail loudly if these fall out of sync — fix the test failure by adding the axis to the missing list, don't weaken the test:

- `FilterStateCodecTest` "AXIS_NAMES stays in sync…" — asserts codec ↔ resolver ↔ constructor.
- `FilterStateTest` "toArray() stays in sync…" — asserts `toArray()` keys == constructor props minus `explicit`.

**Use `FilterState::with(['axis' => $value, …])` for an immutable copy** — never hand-roll a field-by-field `new FilterState(...)`. `with()` is drift-safe (sources axes from `toArray()`), carries the `explicit` provenance map verbatim, and throws `InvalidArgumentException` on any non-axis key (including `explicit`). The one consumer that needs this today is `FilterOptionsProvider::withCountryRadiusCleared` (clears the geographic-sibling axis so per-country counts aren't narrowed by a city-radius pick). Added in [#76](https://github.com/Ubeydu/imaginejobs/issues/76).

### 9. FE-6 results composition (#63)

What FE-6 added on top of the FE-5 pipeline (none of it rebuilt the page shell — PR #75 had already scope-crept the shell into place):

- **Cluster interleave.** `ClusterMemberLoader::attach()` runs in `ResultsController` after `search()`. For each row with `cluster_size > 1` it fetches the cluster's members (one grouped query, `dedup_canonical_id IN (≤20 head ids)`, no `description_text`) and attaches `cluster = {members (≤50), vary_description, total_member_count}`. `Results.vue` renders `<ClusterCard>` when `row.cluster` is present, else `<ResultCard>`. **`total_member_count` is the honest loaded sibling count and the sole source for ClusterCard's `+N similar` badge** — the derived `clusterSize` prop and its `+1/−1` dance were dropped in [#83](https://github.com/Ubeydu/imaginejobs/issues/83), so a caller can no longer hand ClusterCard a stale Phase-5 `cluster_size`. See [findings.md §20.9](../findings.md#209-fe-6-cluster-member-loading--the-honest-sibling-count). A head with 0 loaded members falls back to `ResultCard`.
- **Counterfactual hints.** `HintsEngine` already produced `{axis, with_count, without_count, unlocked, unlock_fraction}` (no `label`); the dead `{axis,label,unlocked}` prop type was removed. `CounterfactualHints.vue` (reusable, actionable — each line loosens that axis via `useFilterUrlState`, with the `languages → []` opt-out special-case) renders under §02 on non-empty pages and inside `EmptyState`'s `#hint` slot (`show-label=false` there) on zero results.
- **Empty state.** `results.length === 0` → `<EmptyState>` (FE-4, unmodified) + the counterfactual-hint slot + (#94/#104) a `<SearchTips>` block + a centered "Reset all filters" → `useFilterUrlState.clearAll()` (writes the `languages:[]` opt-out = widest recovery). No subscribe form (Note 1 — V1 has no users). The `searchTips` prop carries structured tip records from `SearchService` when `total === 0` — `tech_filter_suggestion` (typed word matches a known `tech_terms.canonical_name` and the filter would yield ≥1 row), `try_keyword_mode` (phrase-mode 0 → suggest comma syntax), `chunk_not_found` (keyword-mode 0 → suggest splitting a failing multi-word chunk). Each tip carries a pre-built `suggested_url` (Inertia `<Link>` target). See [findings.md §22.6](../findings.md#226-94--fts-word-bag-fix-two-mode-sanitizer--smart-empty-state) and [search-architecture.md §8](../search-architecture.md#8-free-text-query-composition-post-94-evolution).
- **T17 ribbon.** Header carries the settled T17 copy (no false refresh promise — V1 is a static snapshot). `config/imagine_defaults.php` got an unused `snapshot.refresh_window_days` (`TODO[calibrate]`, for the V2 re-crawl) + a paired `defaults-rationale.md` block.
- **Pagination.** `useFilterUrlState.setPage(n)` preserves `?filter=`+`?q=`, omits `page` for page 1, and uses `{ ...VISIT_OPTIONS, preserveScroll: false }` (page change jumps to top; filter writes still preserve scroll). Prev/Next nav only when `total_pages > 1 && results.length > 0`.
- **FTS5 input safety + two-mode composition.** `FtsQuerySanitizer` wired into `QueryBuilder::fromAndFts` — see [findings.md §20.8](../findings.md#208-free-text-must-be-sanitized-before-the-fts5-match) for the original safety story (#63) and [findings.md §22.6](../findings.md#226-94--fts-word-bag-fix-two-mode-sanitizer--smart-empty-state) for the post-#94 two-mode evolution. Multi-word queries without a comma emit `"phrase" OR NEAR("w1" "w2" …, 100)`; comma-separated queries route through chunked keyword mode (each chunk = one phrase literal); single-word queries unchanged. `wasPhraseModeUsed()` is the public hook the empty-state code uses to gate the comma-syntax tip. Never bind raw `?q=` into `MATCH`.
- **Multi-country hint (#79).** `QueryBuilder::buildSelect` carries two **placeholder-free** columns (`searchable_country_count` / `searchable_countries`; bindings array unchanged) feeding a shared [`CountryHint.vue`](../../web/resources/js/components/CountryHint.vue) used by both `ResultCard` + `ClusterCard`. The `primary_location` chip is **deliberately filter-unaware** (T18); the hint surfaces the candidate's filtered country client-side from resolved `filterState.countries` — a hint-only mitigation, not a chip/SQL rewrite. Rationale + the rejected filter-aware approach: [findings.md §20.10](../findings.md#2010-multi-country-location-chip--hint-only-mitigation-79).

Known follow-ups (filed, not blockers): label-map duplication ([#81](https://github.com/Ubeydu/imaginejobs/issues/81)), `setPage`/`pushUrl` unification ([#82](https://github.com/Ubeydu/imaginejobs/issues/82)), the §20.9 `primary_location` subquery duplication ([#86](https://github.com/Ubeydu/imaginejobs/issues/86) — #79 shipped hint-only, leaving the subquery unchanged).

## Files involved

- `web/app/Http/Controllers/ResultsController.php` — request entry, glues resolver + service + ClusterMemberLoader + options provider into Inertia props.
- `web/app/Imagine/Search/FilterStateCodec.php` — base64-URL ↔ array; preserves empty lists for opt-out sentinel.
- `web/app/Imagine/Search/SmartDefaultsResolver.php` — fills missing axes from `config/imagine_defaults.php`.
- `web/app/Imagine/Search/FilterState.php` — immutable resolved state.
- `web/app/Imagine/Search/QueryBuilder.php` — SQL composition; `buildFromAndWhere` is the public entry point for dynamic-count consumers.
- `web/app/Imagine/Search/SearchService.php` — orchestrates fetch + count + score (+ both `TechMatchLoader` passes, #121).
- `web/app/Imagine/Search/CompositeScorer.php` — PHP-side score per row; reads `description_text_len`, never the body. `tech_stack_match` grades by `tech_match_strength` when an include filter is set (#121); uniform 1.0 otherwise.
- `web/app/Imagine/Search/TechMatchLoader.php` — #121: `annotate()` (pre-score strength tiers over the `TechRelationships::withSisters` universe) + `attachChips()` (post-paginate full-stack `tech_chips`, matched-first ordering) + `chipsFor()` (single-listing convenience, used by the detail page). See [findings.md §24](../findings.md#24-tech-stack-include--full-generous-ecosystem-expansion-strength-graded-ranking-tech-chips-121).
- `web/app/Imagine/Search/FtsQuerySanitizer.php` — makes raw `?q=` safe for FTS5 `MATCH` (§20.8); two-mode query composition since #94 (§22.6). Wired in `QueryBuilder::fromAndFts`. Public `tokenize()` shared with `EmptyStateTips`.
- `web/app/Imagine/Search/EmptyStateTips.php` — #94/#104: when `total === 0`, produces a structured tip list (`tech_filter_suggestion` / `try_keyword_mode` / `chunk_not_found`) with pre-built Inertia URLs. Constructor injects `PDO`, `FilterStateCodec`, `FtsQuerySanitizer`, `QueryBuilder`. Called from `SearchService::search` behind the `total === 0` gate.
- `web/app/Imagine/Search/ClusterMemberLoader.php` — FE-6: attaches cluster members + axis-name variation summary + honest sibling count to cluster-head rows.
- `web/app/Imagine/Search/FilterOptionsProvider.php` — per-request options + dynamic counts + caching.
- `web/resources/js/pages/Results.vue` — page composition (ResultCard/ClusterCard interleave, hints mount, EmptyState branch, pagination nav, T17 ribbon).
- `web/resources/js/composables/useFilterUrlState.ts` — URL state bridge; `setPage()` is the pagination writer.
- `web/resources/js/components/CounterfactualHints.vue` — FE-6 reusable, actionable "loosen to widen" hints (§02 + EmptyState slot).
- `web/resources/js/components/SearchTips.vue` — #94/#104: per-kind rendering of `EmptyStateTips` output. Clickable Inertia `<Link>` to each `suggested_url`. Visibility owned by parent (`Results.vue`'s `v-if="searchTips.length > 0"`).
- `web/resources/js/components/ClusterCard.vue` / `ResultCard.vue` / `EmptyState.vue` — FE-4 atoms composed by Results.vue.
- `web/resources/js/components/Filter*.vue`, `ActiveFilterChips.vue`, `SearchBox.vue` — filter controls.

## Related docs

- [v1-frontend-plan.md Layer 5 closing notes](../v1-frontend-plan.md) — strategic context.
- [v1-design-log.md T07 / T08 / T09 / T10 / T11 / T15 / T16 / T18 / T19](../v1-design-log.md) — per-axis UX decisions.
- [findings.md §20](../findings.md#20-fe-5-filter-ui-architecture--performance) — perf engineering details.
- [reference/data-fields.md](../reference/data-fields.md) — `primary_location` derived field.
