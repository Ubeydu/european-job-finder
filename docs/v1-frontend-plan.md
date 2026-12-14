# V1 frontend build plan

Master implementation plan for the V1 frontend track (the Vue/Inertia app that consumes the SQLite + FTS5 substrate shipped via #28-#30 + #42). Individual GitHub issues link back to this doc for context; this doc is the single source of truth for strategic decisions, architectural notes, and the layer-by-layer breakdown.

**Where we are**: analysis complete (Phases 1-5, 9 — see [findings.md](findings.md) §13-§19); analysis-to-app bridge shipped (#28 schema, #29 search-engine pick, #30 import script, #42 refresh chain); refresh pipeline operational (`bin/refresh.sh`); 19 V1 design threads settled in [v1-design-log.md](v1-design-log.md) (T01-T19). What's left to ship V1 is the user-facing frontend — covered by issues #FE-1 through #FE-7 (plus #57, the Phase 9 extractor, running in parallel).

---

## Strategic decisions

All four locked in conversation 2026-05-12. Each was a genuine fork in the build approach.

### A — Horizontal layers (locked)

Work is split by **architectural layer**, not feature slice. Each issue is a clean architectural concern: schema additions, backend query layer, routing + URL state, atomic Vue components, filter components, pages.

- **Pros**: clean architecture; defensible artifact at each layer; the build is a layer cake that doesn't grow brittle as features pile on.
- **Cons**: no end-to-end working app until many layers land. The first 3-4 issues produce code without a visible app.
- **Counterpoint that lost**: vertical slices (one feature end-to-end per issue) get you a working subset sooner but interleave architectural concerns and tend to grow brittle.

### B — Full V1 feature parity (locked)

The full [v1-design-log T01-T19](v1-design-log.md) feature set ships in V1. No MVP cut. The 19 settled design threads represent ~6 weeks of locked product decisions; we honor them in V1.

- **What this means concretely**: all 10 filter axes (country / role / language / years / seniority / work_mode / salary / industry / tech-stack / T19 residency-supplementary), the cluster grouping (T01-T03), the snapshot-staleness ribbon (T17), the counterfactual hints (T07) — all shipped in V1.
- **Counterpoint that lost**: a thinner MVP (3-4 filters + basic results + detail page = ~5 issues) would ship faster but require coming back through every shortcut later.

### C — Phase 9 extractor: empty-state-graceful (Path 2, locked)

T19 UI ships with **conditional rendering** — badges, the opt-in toggle, and the sort-weight option only become visible/functional when the four Phase 9 columns (`apply_gate`, `sponsorship`, `relocation`, `ats_gate_suspected`) are non-null in the DB. Today those columns are null on all ~22,500 records (Phase 9 only labelled 231); issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57) builds the full-corpus extractor that populates them. Until #57 ships, T19 UI is dormant; the day #57 lands, T19 features come alive without a frontend redeploy.

- **Why this won**: decouples the frontend track from the extractor track. The extractor is 1-2 weeks of standalone work that shouldn't block any of FE-1 through FE-7.
- **Counterpoint that lost**: building the extractor first ("Path 1") gives a cleaner mental model on day one of frontend work but holds T19 hostage to a separate work stream.

### D — Composite scorer: calibrate post-MVP (D-3, locked → DONE 2026-05-21)

V1 ships with **reasonable-guess weights** for the composite scorer (per [search-architecture.md](search-architecture.md)). After the app is usable end-to-end, the developer runs their own job search through it for ~1 week and tunes weights empirically based on lived experience. Weights live in `web/config/imagine_defaults.php`; re-tuning requires no code change, only config.

- **Why this won**: composite scorer weights affect ORDER, not WHICH jobs appear. Suboptimal weights are an ergonomic issue, not a correctness issue. Real-usage feedback is far richer than terminal-output eyeballing.
- **Counterpoint that lost**: calibrating before frontend (D-1) is more rigorous but adds 1-2 days before any UI lands and produces calibration that may not survive contact with the actual rendered UI.

**DONE 2026-05-21 via [#85](https://github.com/Ubeydu/imaginejobs/issues/85).** A Phase-style labelled-set calibration (10-query calibration, 5-query held-out) shipped instead of the lighter "1-week real-usage" framing — the V1 build needed a concrete metric for closing the issue rather than waiting for accumulated UX feedback. Two pre-calibration scoring defects were also fixed (recency keyed on wrong field; freetext normalization inverted). Final config: `freetext=3.0, recency=0.1` (others unchanged). **NDCG@10: 0.690 baseline → 0.848 calibration → 0.827 held-out** (no significant overfit). Full report at [investigation/scorer_phase6_calibration.md](investigation/scorer_phase6_calibration.md); summary in [findings.md §22](findings.md#22-composite-scorer-calibration).

---

## Architectural notes (apply across all issues)

These three notes are constraints, not suggestions. Each issue body re-states the relevant note explicitly so the constraint travels with the work.

### Note 1 — Laravel auth scaffolding must be absent

V1 is no-sign-in by design (per CLAUDE.md *"V1 serves one user; multi-member is a future-Imagine-pitch consideration only"* and the entire [v2-candy.md](v2-candy.md)). Before adding any feature code in #FE-1, verify and remove if present:

- No `users` table migration (or, if present, drop it from the V1 schema)
- No `Auth\` controllers in `app/Http/Controllers/`
- No `auth` middleware applied to any route in `routes/web.php`
- No login/register/password routes
- `config/auth.php` can stay (Laravel defaults); but no `Auth::routes()` invocation

### Note 2 — URL state is the source of truth for filters

Filter state MUST live exclusively in URL query params (base64-JSON in `?filter=` + `?q=` per [T07](v1-design-log.md#t07--language-filter--default-and-semantics) and [imagine-portal-anatomy.md §2.1](investigation/imagine-portal-anatomy.md)). Explicitly **NOT** permitted for filter state: session storage, localStorage, cookies, or server-side per-user state for filter persistence. The candidate is whoever's URL is being rendered; there is no other "candidate" concept in V1. Bookmarks are the only persistence mechanism for filters, by design (Imagine-portal-mirroring; rationale in [v2-candy.md](v2-candy.md)). When V2 adds accounts, the URL state can coexist with stored profiles without rewriting this layer.

*Narrowed by [#88](https://github.com/Ubeydu/imaginejobs/issues/88) (2026-05-21):* this ban applies to **filter state specifically**. A separate, deliberately-minimal `localStorage` use shipped for the per-id "Applied" marker (`imaginejobs:applied:v1`) — see Note 4 "Permitted state mechanisms" below and [findings.md §18 pt 6](findings.md#18-content-hash-deduplication) for the full rationale.

### Note 3 — Composite scorer signals: corpus-derived only

The composite scorer per [search-architecture.md](search-architecture.md) combines several signals into one ranking score.

- **Permitted V1 signals**: BM25 text relevance, recency (per [T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) recency-decay anchor), Phase 9 axes (sponsorship/relocation density per [T19](v1-design-log.md#t19--residency--workauth--sponsorship-ui-affordances)), Phase 5 dedup canonicality, filter-match strength on active filters.
- **Forbidden V1 signals**: anything derived from candidate history — rejected jobs, applied jobs, viewed jobs, saved jobs, click-through rates per user. Those are V2-candy signals and require account state we deliberately don't have. Even as a "secret ingredient" — don't reach for them. If a signal feels needed but requires user state, surface the requirement explicitly and defer to V2 rather than smuggling in a stateful workaround.

### Note 4 — SPA experience via Inertia.js, no client state store

The app must feel like a modern SPA: no full-page reloads after first paint, smooth filter-chip clicks and search-input updates. The Inertia.js + Vue stack already chosen for V1 delivers this natively — controllers double as the API, and Inertia handles XHR + `history.pushState` + client-side prop swapping. What FE-2 (the data layer) returns is plain PHP arrays; FE-3 (controllers) wraps them in `Inertia::render(...)`; FE-5 (Vue filter components) calls `router.get/post` on interactions. Inertia carries the SPA mechanics in between with zero re-architecture.

- **Permitted state mechanisms**:
  - **URL state** (per Note 2) — `?filter=<base64>` + `?q=` — is the source of truth across requests. Bookmarkable; back/forward buttons work.
  - **Vue component-local `ref()` / `reactive()`** — for transient UI state (cluster expand/collapse per [T01](v1-design-log.md#t01--cluster-card-rendering), hover-triggered previews, in-flight form input) that doesn't need to persist across page navigations.
  - **Inertia partial reloads** (`only: [...]`) — for hover-triggered counterfactual previews ([T07](v1-design-log.md#t07--language-filter--default-and-semantics)), kill-count refreshes ([T20](v1-design-log.md#t20--kill-count-chip-on-just-clicked-filter)), and similar "fetch only some props" affordances. Avoids re-running the full results query when only a count needs to update.
  - **`localStorage` for the per-id "Applied" marker only** (added by [#88](https://github.com/Ubeydu/imaginejobs/issues/88), 2026-05-21). Single key `imaginejobs:applied:v1`, map `{<id>: <unix_ts>}`. Read + written by `web/resources/js/composables/useAppliedJobs.ts`; no other code may write to `localStorage` in V1. Keyed on the exact listing `id` — never `dedup_canonical_id` ([findings.md §18 pt 3](findings.md#18-content-hash-deduplication)). Carved out of the otherwise-blanket `localStorage` ban because (a) the alternative — an IP-keyed server table — would have built the very server-side state V1 promised not to build, and (b) the marker has zero server / DB / Inertia-prop / migration surface. See [findings.md §18 pt 6](findings.md#18-content-hash-deduplication) for the full rationale and [v2-candy.md §3](v2-candy.md) for what's still V2 (the apply-tracker proper, with cross-device sync / history / status / notes).

- **Forbidden V1**:
  - **Pinia / Vuex / Redux / any global state store** — V1 has no cross-page shared state (no auth per Note 1, no saved profile, no view history; those are V2 candy per [v2-candy.md](v2-candy.md)). URL + Inertia + component-local state covers every case. Adding a store now is preemptive complexity.
  - **A separate REST/GraphQL API layer** — Inertia is "no-API SPA" by design; Laravel controllers ARE the API.
  - **Manual XHR plumbing** (`fetch`, `axios`) for search/filter interactions — Inertia's `router.get/post` handles XHR, header, history, prop-swap in one call.

- **Mandatory affordances for "smooth"**:
  - **Debounce the free-text search input** at ~250ms before issuing `router.get()`. Per [investigation/imagine-portal-anatomy.md §2.6](investigation/imagine-portal-anatomy.md), Imagine's portal does NOT debounce — they fire an XHR per keystroke. We do better.
  - **`preserveScroll: true`** on filter-chip XHRs so the result list doesn't jump to the top on every change.
  - **`replace: true`** on rapid-fire interactions (search typing) so the browser history doesn't fill with intermediate states.

- **Local vs deployed**: Inertia mechanics are identical in both environments. The only operationally-distinct concerns are (a) asset serving — Vite HMR locally vs. pre-built minified bundle deployed; (b) the meaningfulness of the search-input debounce — negligible locally where everything is in-process, load-bearing once there's network RTT. No SPA-specific architecture differences.

---

## The build, layer by layer

Eight layers; seven frontend issues plus one parallel data-pipeline issue.

### Layer 1 — Pre-frontend foundation — **issue #FE-1**

- Schema migration: add four nullable columns to the `listings` table for Phase 9 axes (`apply_gate`, `sponsorship`, `relocation`, `ats_gate_suspected`). Empty-state-graceful per decision C.
- Verify auth scaffolding cleanup per Note 1.
- Verify the existing `bin/refresh.sh` chain produces a DB with the new columns present (and null until #57 lands).
- One-shot verification: schema looks right, `php artisan migrate:status` clean, refresh runs to completion.

### Layer 2 — Backend query layer — **issue #FE-2**

- **Filter-state → SQL + FTS5 query builder** service. Translates the decoded filter state into a parameterized query against the substrate.
- **Composite scorer**. Implements the multi-component score per [search-architecture.md](search-architecture.md) with placeholder weights per decision D-3. Weights live in config; calibration is post-MVP.
- **Smart-defaults resolver**. Takes "filter state from URL" + `imagine_defaults.php` config → "effective filter state with defaults filled in for missing axes." Pure function per Note 2.
- **Pagination helpers**.
- **Counterfactual hints engine** per [T07](v1-design-log.md#t07--language-filter--default-and-semantics) ("Removing French would unlock 1,233 jobs in Belgium" pattern).
- **Note 3 applies** — corpus-derived signals only.
- **Snapshot anchor** is folded into the `SearchService::search()` result payload as `snapshot_anchor_unix_ts` (added in #60). FE-6/FE-7 read the [T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) ribbon's reference timestamp from the result rather than running their own `MAX(created_at)` query — single source of truth for the "active corpus" WHERE (`is_canonical=1 AND is_polluted=0 AND is_deleted=0`).

### Layer 3 — Routing + URL state — **issue #FE-3**

- Inertia controllers for `/` (results page) and `/jobs/{id}` (detail page).
- URL state encoding/decoding (base64-JSON in `?filter=` + `?q=`) per [T07](v1-design-log.md#t07--language-filter--default-and-semantics) and [imagine-portal-anatomy.md §2.1](investigation/imagine-portal-anatomy.md).
- Inertia response shape — props that downstream Vue components consume.
- **Note 2 applies** — URL is the source of truth.

**Closing notes (post-#60):**

- **Codec is permissive** (`App\Imagine\Search\FilterStateCodec`). Malformed `?filter=` blobs, unknown axis keys, and wrong-shape values are silently dropped so defaults take over and the page still renders — bookmarks survive schema changes between releases. Per [design-principles §4](design-principles.md#4-dont-be-stricter-than-the-source) applied to URL input.
- **`FilterStateCodec::AXIS_NAMES` mirrors `SmartDefaultsResolver::AXIS_NAMES`** rather than importing it — each class is independently auditable at its boundary. A reflection-based test in `FilterStateCodecTest` catches drift between the two lists + against `FilterState`'s constructor properties. If you add a filter axis, all three places must be updated.
- **Inertia route testing before Vue pages exist** (FE-4 onward will keep hitting this): `tests/Pest.php`'s Feature `beforeEach` hoists `$this->withoutVite()` so the root-view render doesn't fail on a missing Vite manifest entry. Asserting `->component('Results')` or `->component('JobDetail')` requires a `false` second arg (e.g. `->component('Results', false)`) to skip Inertia's page-file integrity check until the Vue page lands in FE-4/FE-7. Both knobs are tooling-only; they don't affect production runtime.

### Layer 4 — Atomic Vue components — **issue #FE-4**

- **Result card** (single job): title, organization, location, description preview, badges row.
- **Cluster card** (collapsed group) per [T01-T03](v1-design-log.md#t01--cluster-card-rendering): count badge, expand/collapse chevron, member rendering on expand.
- **Filter chip** (active filter pill in the chip row).
- **Badge** component for T19 Tier 2 (empty-state-graceful — renders only when underlying data is non-null per decision C).
- **Loading state, generic empty state, error state** primitives.

**Closing notes (post-#61):**

- **Shipped components** under `web/resources/js/components/`: `ResultCard.vue`, `ClusterCard.vue`, `FilterChip.vue`, `Badge.vue`, `LoadingState.vue`, `EmptyState.vue`, `ErrorState.vue` (seven SFCs, ~620 lines total). All single-root, prop-driven, no auth/session state per Notes 1 + 2. `FilterChip` is built for **heavy reuse in FE-5** (active-filters row on top of the results page).
- **Visual design system locked in**: see [v1-frontend-aesthetic.md](v1-frontend-aesthetic.md) — newspaper-of-record register, three-font system (Newsreader / Geist / Geist Mono), warm paper background with single oxblood accent, no drop shadows. Two canonical references kept in sync: the static draft at `web/public/atelier.html` (Tailwind via CDN) and the live Inertia showcase at `/atelier-preview` (`web/resources/js/pages/Atelier.vue`). **FE-5/FE-6/FE-7 must read v1-frontend-aesthetic.md BEFORE proposing visual direction**; new component variants land in `Atelier.vue` first as they're built.
- **UX shift to flag for FE-6/FE-7**: the card-bottom button now reads `Read more ↗` and navigates to `/jobs/{id}` in a new tab (was `Apply →` external). External Apply moves to the FE-7 detail page. Lets candidates compare several JDs without losing search context.
- **Dark mode disabled in V1** via two safeties: `updateTheme('light')` is force-called on every page load in `web/resources/js/app.ts` (replaces `initializeTheme()` which read `prefers-color-scheme`), AND our card surfaces use literal `bg-white` rather than the shadcn `bg-card` token (which flips to near-black under `.dark`). Shadcn `@theme` block left intact so shadcn-vue primitives keep adapting if dark mode is ever revived post-V1.
- **CSS infra** in `web/resources/css/app.css`: Google Fonts `@import` (must be the FIRST rule per CSS spec), `@theme` block with 15 color tokens + 3 font tokens, custom utility classes (`.sc`, `.tnum`, `.card-hover`, `.cluster-stack`, `.stamp`, `.chip/.chip-x`, `.shimmer`, `.rise`, `a.title-link`, `.tag-chip`), global `button:not(:disabled){cursor:pointer}`, paper-grain `body::before` SVG overlay. Body bg overridden from shadcn `bg-background` to atelier `bg-paper`; text from `text-foreground` to `text-ink`.
- **Preview route registered**: `GET /atelier-preview` → `Inertia::render('Atelier')` (`web/routes/web.php`). Pest smoke test at `web/tests/Feature/AtelierPreviewRoutingTest.php` guards against route or page disappearing during future refactors.

### Layer 5 — Filter components — **issue #FE-5**

All ~10 filter axes plus the free-text search box. One issue, internally checklisted.

- **Country filter** per [T11](v1-design-log.md#t11--city-counts-in-typeahead--radius--outside-berlin-handling): typeahead with city counts + continuous radius slider (0-150 km) + `area_type`-gated visibility per [T18](v1-design-log.md#t18--locationtype-design-pass).
- **Role filter** per [T08](v1-design-log.md#t08--role-taxonomy--ship-or-kill): top-level multi-select (22 categories), UNION-include via title-keyword match.
- **Language filter** per [T07](v1-design-log.md#t07--language-filter--default-and-semantics): default `['en']`, set-semantics on `requires_languages`, counterfactual hint integration.
- **Years filter** per [T09](v1-design-log.md#t09--years-filter--heuristic-driven-hard-filter): heuristic-driven hard filter, career-changer helper text, explicit comparison indicator.
- **Tech stack** per [T10](v1-design-log.md#t10--tech-stack--candidate-input-shape): per-session typeahead over 389 canonical terms, two-way modality toggle.
- **Seniority** filter (multi-select).
- **Work mode** per [T15](v1-design-log.md#t15--workmode-32--follow-imagine-or-expose-three): 2-bucket UI matching Imagine.
- **Salary** per [T16](v1-design-log.md#t16--salary-coverage--handle-22-populated-like-years): filter + "include without salary data" toggle defaulted ON.
- **Industry** per [T14](v1-design-log.md#t14--industry-tag-pollution--clean-or-show-raw): multi-select; dup-tag cleanup at import.
- **T19 supplementary tier** per [T19](v1-design-log.md#t19--residency--workauth--sponsorship-ui-affordances): Tier-1 opt-in toggles + Tier-2 sort option. Empty-state-graceful per decision C.
- **Free-text search box** wired to `?q=` and the FTS5 hybrid query.

**Closing notes (post-#73):**

- **Shipped layout**: tiered left sidebar (Country / Role / Language / Years / Seniority always-expanded; Tech / Work mode / Salary / Industry / T19 in a `▸` collapsible accordion); free-text search box + active-filter chip row above the result column. Locked in conversation 2026-05-13; per-section reasoning was: avoid hiding any filter behind a drilldown the migrant might not discover, but keep the rarely-touched axes visually quiet. The aesthetic doc's "filter UI layout" open question is now answered.
- **Hosting page**: `web/resources/js/pages/Results.vue` exists as a real Inertia page rendering FE-4's `ResultCard` in a basic loop. Clustering UX (`ClusterCard`), the [T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) staleness ribbon, empty-state-with-counterfactual-hints, sort UI, and pagination polish are intentionally left for FE-6. Option B from the FE-5 build-shape decision.
- **URL-state bridge**: `web/resources/js/composables/useFilterUrlState.ts` is the single hook every filter component uses. Reads `filterState` (resolved) and `filterStateRaw` (URL-explicit) from page props; writes via `router.get(home.url(), {filter, q}, {preserveScroll, preserveState, replace})`. Free-text typing is debounced 250 ms per Note 4; structured axes write immediately. Mirrors `FilterStateCodec::base64UrlEncode` exactly so URLs round-trip cleanly.
- **Dynamic per-option counts** for every checkbox in the sidebar. Country / industry / seniority / role use isolated counts ("if you picked just this one value, how many?"). Language uses a different semantic: **Path 1 click-aligned-with-delta** — checked options show the current result count (matches §03 Results); unchecked options show `+N` (the extra results unlocked by adding that language). The asymmetry exists because the language axis uses set-subset semantics plus the explicit `[]` opt-out sentinel; full reasoning is in [v1-design-log T07](v1-design-log.md#t07--language-filter--default-and-semantics) and [findings.md §20.5](findings.md#205-click-aligned-counts-vs-isolated-counts--different-per-axis).
- **Explicit opt-out sentinel**: `languages: []` in the URL means "no language filter, show all languages" — distinct from "axis absent, fill with EN default." Required two upstream changes: the codec preserves empty list axes round-trip, and `QueryBuilder::clauseLanguages` returns null (skips the WHERE clause) on `$state->languages === []`. The "Clear all" button + "uncheck last remaining language" both write this sentinel.
- **Location chip on every result card**: `QueryBuilder::buildSelect` carries a correlated subquery that picks each row's most-specific `is_searchable` location per [T18](v1-design-log.md#t18--locationtype-design-pass) priority. Render: top-right of every card, first chip in the row. Fail-safe — NULL returns no chip rather than throwing. Replaces `country` prop on `ResultCard` / `ClusterCard`.
- **Backend perf decisions** documented in detail at [findings.md §20](findings.md#20-fe-5-filter-ui-architecture--performance):
  - `php artisan imagine:import` now runs `ANALYZE` at the end (29s → 1.5s on hot dynamic-count queries).
  - `database.sqlite` is in WAL mode (multi-process `composer run dev` no longer blocks on write locks).
  - `QueryBuilder::buildSelect` narrowed: `description_text` body NEVER loaded in bulk; `SUBSTR(…) AS description_preview` + `LENGTH(…) AS description_text_len` instead. `CompositeScorer` reads the length.
  - `ResultsController` bumps `memory_limit` to 512M; band-aid until FE-2 scorer is batched.
  - Cache keys for cities / t19 / tech_terms / language counts are rooted on the snapshot anchor (`MAX(created_at)` across the canonical corpus). Refresh invalidates everything automatically.
- **High-risk follow-up tracked separately**: `FilterOptionsProvider::withCountryRadiusCleared` enumerates every `FilterState` field by hand to null just one — fragile under future axis additions. Refactor proposed as [#76](https://github.com/Ubeydu/imaginejobs/issues/76).
- **Component inventory** (under `web/resources/js/components/`): `SearchBox.vue`, `ActiveFilterChips.vue`, `FilterSidebar.vue`, `FilterGroup.vue`, `FilterMultiSelect.vue`, `FilterCountry.vue`, `FilterYearsMax.vue`, `FilterSalary.vue`, `FilterTechTypeahead.vue`, `FilterT19Toggles.vue`. Plus the composable at `web/resources/js/composables/useFilterUrlState.ts` and the page at `web/resources/js/pages/Results.vue`. **Visual variants are NOT yet mounted in `Atelier.vue`** — the atelier preview only shows the FE-4 atomic components. Future FE-5/6/7 work that introduces new variants should add them to `Atelier.vue` per the aesthetic doc's convention.
- **Pest coverage**: 13 new Feature tests in `web/tests/Feature/ResultsPageFilterAxesTest.php` + `ResultsPageRoutingTest.php` cover every URL-state axis shape (single-value, multi-value, numeric, range, typeahead/nested-object, boolean, free-text, multi-axis composition, malformed-URL permissive recovery, `axisOptions` envelope).
- **Navigation map for the FE-5 pipeline**: [codebase-notes/fe5-filter-pipeline.md](codebase-notes/fe5-filter-pipeline.md) — orient here before extending FE-6 / FE-7 or adding a new filter axis.

### Layer 6 — Pages: results listing — **issue #FE-6**

- Composition of filter panel + result list + sort UI (per [T04](v1-design-log.md#t04--sort-ui--visible-or-invisible) settled "no visible sort dropdown" — note: T19 may add a sort option in its supplementary section; reconcile) + pagination.
- Result-card vs cluster-card rendering logic (clusters collapsed by default per [T01](v1-design-log.md#t01--cluster-card-rendering)).
- Empty-state recovery per [T05](v1-design-log.md#t05--emptystate-recovery) with counterfactual hints integrated from the Layer 2 hints engine.
- Snapshot-staleness ribbon per [T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor).
- Active filter chips row showing current filters with "remove this filter" affordance.

### Layer 7 — Pages: job detail — **issue [#64](https://github.com/Ubeydu/imaginejobs/issues/64) — ✅ SHIPPED (2026-05-20)**

- Detail page layout: full JD rendering, organization context, location details, salary/seniority/work_mode chips.
- T19 Tier 3 ATS heads-up badge on detail page (empty-state-graceful per decision C; lands when #57 populates `ats_gate_suspected`).
- Apply button → external `url` (the JD's ATS link); per the JD's actual `url` field, not a synthesized link.
- Back-to-results affordance preserving filter state (URL round-trip via server-captured `Referer`).
- **Shipped components**: [`web/resources/js/pages/JobDetail.vue`](../web/resources/js/pages/JobDetail.vue), [`App\Imagine\Description\HtmlSanitizer`](../web/app/Imagine/Description/HtmlSanitizer.php) (allow-list HTML sanitizer for JD body), [`App\Imagine\Search\LocationPicker`](../web/app/Imagine/Search/LocationPicker.php) (T18 chip priority in pure PHP — avoids #86 third-copy trap). Navigation map: [codebase-notes/fe7-detail-page.md](codebase-notes/fe7-detail-page.md). New findings captured in [findings.md §21](findings.md#21-fe-7-job-detail-page--findings--data-quality-traps). Three follow-up issues opened during the work: [#89](https://github.com/Ubeydu/imaginejobs/issues/89) (iCIMS template chrome in `description_html`), [#91](https://github.com/Ubeydu/imaginejobs/issues/91) (company filter — include + exclude), [#92](https://github.com/Ubeydu/imaginejobs/issues/92) (snapshot anchor caching at SearchService layer).

### Parallel — Phase 9 full-corpus extractor — **issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57)**

Independent of #FE-1 through #FE-7. Can start anytime; can land at any point. When it lands, T19 UI features (Tier 1 toggles, Tier 2 sort + badges, Tier 3 detail-page heads-up) come alive without code change.

---

## Dependency graph

```
#FE-1 (foundation)
  ↓
#FE-2 (backend query layer)
  ↓
#FE-3 (routing + URL state)
  ↓
#FE-4 (atomic Vue components)
  ↓
#FE-5 (filter components)  ──┐
                              ↓
                         #FE-6 (results page)
                              ↓
                         #FE-7 (detail page)

(parallel) #57 (Phase 9 extractor) — independent of all of the above
```

Strictly serial for FE-1 through FE-4 (each is a layer the next consumes). FE-5 sits between layers 4 and 6 — could run partially in parallel with FE-6 once a few filters land. #57 is fully parallel; can start at any point.

---

## What's NOT in V1

Captured explicitly so no one (LLM or human) backslides into building it:

- **Multi-tenant SaaS / per-member personalization.** V1 serves one user. The whole [v2-candy.md](v2-candy.md) document is held for the future Imagine pitch.
- **Apply tracking, saved jobs, hide-mute.** All V2 candy.
- **Live data sync / scheduled crawls.** V1 is snapshot-based. Refresh is manual via `bin/refresh.sh`.
- **Hosting / deployment beyond local.** Per CLAUDE.md *"Local-only initially."*
- **Composite scorer empirical calibration.** Originally deferred to post-MVP per decision D-3; **landed via [#85](https://github.com/Ubeydu/imaginejobs/issues/85) on 2026-05-21**. NDCG@10 calibration 0.848 / held-out 0.827. See [findings.md §22](findings.md#22-composite-scorer-calibration).
- **Sponsor-registry cross-reference** (Phase 9 follow-up — issue [#55](https://github.com/Ubeydu/imaginejobs/issues/55)).
- **Rubric V2 axes** (`required_citizenship`, `security_clearance_required` per [phase9_recon.md §5](investigation/phase9_recon.md)).

---

## How to use this doc

When picking up an issue:

1. Re-read the **strategic decision** the issue depends on (A-D above) and the **layer's section** in "The build, layer by layer."
2. Apply the relevant **architectural note** (1-3) — the issue body restates it but the canonical text lives here.
3. If you hit a conflict between this doc and an issue, **the v1-design-log thread takes precedence** for product decisions; **this doc takes precedence** for architectural decisions; **the issue body takes precedence** for scope (the issue is the unit of work).

When closing an issue:

- Update this doc's layer section if the implementation surfaced a learning that future layers need.
- Update the relevant v1-design-log thread if the implementation refined a product decision.
- Don't update this doc's strategic-decisions section without re-opening the locked decision in conversation.
