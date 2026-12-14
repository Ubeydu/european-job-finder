# FE-7 job detail page — navigation map

## What this covers

End-to-end data flow for the candidate-facing `/jobs/{id}` page ([#64](https://github.com/Ubeydu/imaginejobs/issues/64)): controller queries, body sanitization, location chip, snapshot anchor, back-link Referer trick, dynamic section numbering, decision-C empty-state-graceful affordances.

Use this to orient before extending the detail page or touching the Phase-9 affordances (sponsorship/relocation badges, ATS heads-up, phrasings). Adjacent reference: [findings.md §21](../findings.md#21-fe-7-job-detail-page--findings--data-quality-traps) for the load-bearing findings + gotchas; [v1-design-log T19](../v1-design-log.md#t19--residency--workauth--sponsorship-ui-affordances) for the soft-evidence doctrine.

## Key findings

### 1. Request lifecycle

```
GET /jobs/{id}
  → JobController::show($id, Request $request)
    → DB: SELECT * FROM listings WHERE id = ? AND is_deleted = 0       // 404 on tombstones
    → DB: SELECT * FROM organizations WHERE id = ?                     // optional, 404-safe
    → LocationPicker::pick(loadSearchableLocations($id))               // T18 priority in pure PHP — no SQL subquery copy
    → shapeOrganization(): joins organization_topics + organization_industry_tags side-tables  // alphabetical pluck
    → buildBodyHtml(description_html, description_text):
       ├ HtmlSanitizer::sanitize($description_html)  if non-empty   // allow-list DOMDocument walker
       └ paragraph-split($description_text) wrapped in <p>, htmlspecialchars-escaped  // fallback
    → resolveBackUrl($request)            // Referer parse → relative URL or null
    → computeSnapshotAnchor()             // MAX(created_at), corpus-global (deferred caching: #92)
  → Inertia::render('JobDetail', [
       job, organization,                            // shaped + topic/tag arrays
       primaryLocation, searchableCountryCount, searchableCountries,  // for the chip + CountryHint
       bodyHtml,                                     // safe HTML for v-html
       backUrl,                                      // ?q+?filter-preserving URL or null
       snapshotMeta: {anchor_unix_ts}                // T17 ribbon, ISO-sliced on the Vue side
    ])
```

Tests: render-contract assertions in [`JobDetailRoutingTest.php`](../../web/tests/Feature/JobDetailRoutingTest.php) (18 cases — controller shape, backUrl branches, body sanitization, Apply CTA url passthrough). Unit tests for the helpers: [`LocationPickerTest.php`](../../web/tests/Unit/Search/LocationPickerTest.php) (9 cases), [`HtmlSanitizerTest.php`](../../web/tests/Unit/Description/HtmlSanitizerTest.php) (15 cases).

### 2. Body sanitization — `HtmlSanitizer` allow-list

[`App\Imagine\Description\HtmlSanitizer`](../../web/app/Imagine/Description/HtmlSanitizer.php) is a DOMDocument-based, dependency-free, in-house allow-list sanitizer. One V1 consumer (`JobController::buildBodyHtml`).

- **Survive (kept):** `p, h1–h4, ul, ol, li, blockquote, strong, em, b, i, br, a`
- **Removed with all children:** `script, style, iframe, object, embed, form, input, button, select, textarea, noscript, template, svg, math, code`
- **Unwrapped (children promoted to parent):** anything else (`div`, `span`, `dl`, `dt`, `dd`, …)
- **Attributes:** ALL stripped, then re-applied. `<a>` keeps a safe `href` (only `http://` / `https://` / `mailto:` / `#` / `/`); unsafe schemes (`javascript:`, `data:`) degrade to `href="#"`; forced `target="_blank" rel="noopener noreferrer"` on all `<a>` for new-tab safety
- HTML comments + processing instructions removed
- UTF-8 preserved via the `<?xml encoding="UTF-8"?>` wrapper trick

**Defense-in-depth, not paranoia.** The corpus carries scraped HTML of unknown provenance — Infineon `<code id="branding-data">` blobs (findings.md §11), Axel Springer Redux state leaks (§11), Nagel Logistik cookie-policy chrome (§18), iCIMS template chrome (§21.3, [#89](https://github.com/Ubeydu/imaginejobs/issues/89)). Most of these escape the length-based pollution flag (≥30k chars) because they're small enough to slip past. The sanitizer is the second line of defense; the right fix for the underlying contamination is at the pipeline / import layer.

When the source is plain text (`description_html` null but `description_text` present), `buildBodyHtml` splits on blank lines, `htmlspecialchars`-escapes each paragraph, wraps in `<p>` — no sanitizer needed, no HTML injection risk.

### 3. Location chip — `LocationPicker` in pure PHP (avoids #86 third-copy trap)

[`App\Imagine\Search\LocationPicker::pick`](../../web/app/Imagine/Search/LocationPicker.php) implements the T18 chip priority (`locality > postal_town > sublocality_* > neighborhood > admin_3 > admin_2 > admin_1 > country > continent > global > political`, tie-break lowest `loc.id`) entirely in PHP, taking pre-fetched `is_searchable=1` location rows.

This intentionally **avoids adding a third copy of the T18 chip-priority subquery** that already exists in [`QueryBuilder::buildSelect`](../../web/app/Imagine/Search/QueryBuilder.php) and (duplicated) in [`ClusterMemberLoader`](../../web/app/Imagine/Search/ClusterMemberLoader.php) — [#86](https://github.com/Ubeydu/imaginejobs/issues/86) tracks single-sourcing those two. Adding a third inline copy would have made the eventual #86 cleanup harder; pure-PHP keeps the picker testable and replaces nothing else.

Same shape as the Results page's `primary_location` / `searchable_country_count` / `searchable_countries` props — the Vue side uses [`CountryHint.vue`](../../web/resources/js/components/CountryHint.vue) with `:filtered-countries="[]"` since the detail page has no filter context (issue heads-up note from [#79](https://github.com/Ubeydu/imaginejobs/issues/79)).

### 4. Back-link Referer trick — `rel="noopener"` vs `rel="noopener noreferrer"`

The "← Back to results" link in `JobDetail.vue` reads a `backUrl` prop that the controller fills from `request()->header('Referer')`. For this to work, the **internal** `/jobs/{id}` Read-more links on `ResultCard.vue` and `ClusterCard.vue` set `rel="noopener"` (NOT `rel="noopener noreferrer"`) — `noreferrer` strips the Referer header that the controller depends on.

**External** apply links in JobDetail keep `rel="noopener noreferrer"` — we don't want to leak the candidate's filter state to LinkedIn / Workday / etc.

Operational rule: internal navigation = `rel="noopener"`; external destinations = `rel="noopener noreferrer"`. See findings.md §21.4.

When `resolveBackUrl` can't reconstruct a same-origin `/?…` URL (off-host Referer, non-root path, missing header), the controller passes `backUrl = null` and the Vue side renders "← Back to all jobs" pointing at `/`.

### 5. Dynamic `§ NN` section numbering — `sectionNumbers` computed

Section markers are NOT hard-coded. `JobDetail.vue` builds a `sectionNumbers` computed that only numbers visible sections:

```ts
const order = [
  { key: 'job',         visible: true },
  { key: 'description', visible: true },
  { key: 'phrasings',   visible: hasPhrasings.value },              // #57-gated, false today
  { key: 'about',       visible: props.organization !== null },
  { key: 'apply',       visible: true },
];
// → { job: '§ 01', description: '§ 02', about: '§ 03', apply: '§ 04' }  today
// → { job: '§ 01', description: '§ 02', phrasings: '§ 03', about: '§ 04', apply: '§ 05' }  once #57 lands
```

The day a future PR adds the `phrasings[]` column (the JSONL field already carries the data — see [phase9-extractor.md §7](phase9-extractor.md#7-known-operational-quirks-dont-re-discover-these)), "What this job description says" auto-slots in as `§ 03` and About auto-bumps to `§ 04` with zero template changes. Read the computed before changing section order — adding a new always-visible section above About will shift About's number for every record.

### 6. Decision-C empty-state-graceful — slot status (post-#110)

[#57](https://github.com/Ubeydu/imaginejobs/issues/57) shipped four of the five Phase-9 fields; [#110](https://github.com/Ubeydu/imaginejobs/issues/110) re-extracted them after the worktree-destroy data-loss incident and populated the columns end-to-end. Current state per slot:

| Affordance | Lives in | Renders when | Status today |
| --- | --- | --- | --- |
| Sponsorship + relocation badges | `§ 01` (right after the chip row) | `job.sponsorship` or `job.relocation` is non-silent (`!== null && !== 'none_stated'`) — reuses [`Badge.vue`](../../web/resources/js/components/Badge.vue) | **Live** — appears on ~4-5% of cards (UK-bloc densest) |
| ATS heads-up `<aside>` | `§ 01` (right after the badge row) | `job.ats_gate_suspected === true` (strict) | **Live** — appears on ~26% of detail pages |
| Per-axis phrasings section | between `§ 02` and About | `job.phrasings` is a non-empty array; whole section omitted otherwise (`v-if="hasPhrasings"`) | **Dormant** — JSONL has the data, no DB column yet (see [phase9-extractor.md §7](phase9-extractor.md#7-known-operational-quirks-dont-re-discover-these)) |

The strict `=== true` gate on the ATS heads-up is load-bearing — see §8 below for why it nearly didn't work.

### 7. Snapshot anchor query duplicated (deferred to #92)

[`JobController::computeSnapshotAnchor`](../../web/app/Http/Controllers/JobController.php) fires `SELECT MAX(created_at) FROM listings WHERE is_canonical=1 AND is_polluted=0 AND is_deleted=0` on every detail-page request — identical to [`SearchService::computeRecencyAnchor`](../../web/app/Imagine/Search/SearchService.php) which fires on every Results page request. Inlined intentionally (one-line query, no shared helper) to keep search-stack API surface narrow.

Right fix is at the SearchService layer (both consumers share one cache; corpus is immutable between `bin/refresh.sh` runs). Tracked as [#92](https://github.com/Ubeydu/imaginejobs/issues/92) with implementation sketch + acceptance criteria.

### 8. Bool columns: coerce in `shapeJob()` or the Vue gate silently fails

SQLite stores `tinyint(1)` columns as `0`/`1` INTEGER. PHP's PDO driver reads them as `int`. Inertia serializes ints as JSON numbers. Vue receives `1`, not `true`. A template gate like `ats_gate_suspected === true` (strict equality) evaluates to `false` against the number — the affordance silently never renders, with no exception, no warning, no failed assertion. The visual symptom is identical to "no data populated yet": empty DOM where there should be a heads-up.

This bit [#110](https://github.com/Ubeydu/imaginejobs/issues/110) — the FE-7 ATS heads-up never appeared after the Phase-9 columns were populated; the column existed and was set to `1`, but the gate was strict. Fix: coerce the column to PHP `bool` inside `JobController::shapeJob()` alongside the existing JSON-decode loop.

**Rule for any future bool column on `listings`** (or any other table reaching the detail page): add it to the coercion block in [`JobController::shapeJob()`](../../web/app/Http/Controllers/JobController.php). Loosening the Vue check (e.g., `=== true || === 1`) papers over the same defect — keep the strict gate; fix it server-side. Pinned end-to-end by [`tests/Feature/JobDetailRoutingTest.php`](../../web/tests/Feature/JobDetailRoutingTest.php) (`Phase 9 columns reach the Vue page with the correct types`).

The same trap applies to any other controller using SELECT * + Inertia → strict-equality Vue gate. JSON columns are already handled by `shapeJob()`'s decode loop; bool columns now have their own block.

## Files involved

- [`web/app/Http/Controllers/JobController.php`](../../web/app/Http/Controllers/JobController.php) — the controller; private helpers for shaping, sanitization, location-fetch, Referer-parse, snapshot-anchor
- [`web/app/Imagine/Description/HtmlSanitizer.php`](../../web/app/Imagine/Description/HtmlSanitizer.php) — allow-list DOMDocument walker
- [`web/app/Imagine/Search/LocationPicker.php`](../../web/app/Imagine/Search/LocationPicker.php) — T18 priority in pure PHP
- [`web/resources/js/pages/JobDetail.vue`](../../web/resources/js/pages/JobDetail.vue) — the page itself; section composition, `sectionNumbers` computed, decision-C gates
- [`web/resources/js/components/Badge.vue`](../../web/resources/js/components/Badge.vue) — sponsorship/relocation badge primitive (FE-4); reused on the detail page in `§ 01`
- [`web/resources/js/components/CountryHint.vue`](../../web/resources/js/components/CountryHint.vue) — multi-country soft hint; reused with `:filtered-countries="[]"`
- [`web/resources/css/app.css`](../../web/resources/css/app.css) — `.jd-prose` typography for the sanitized JD body
- [`web/resources/js/components/ResultCard.vue`](../../web/resources/js/components/ResultCard.vue), [`ClusterCard.vue`](../../web/resources/js/components/ClusterCard.vue) — patched to `rel="noopener"` on internal Read-more links so the Referer reaches the detail page
- [`web/tests/Feature/JobDetailRoutingTest.php`](../../web/tests/Feature/JobDetailRoutingTest.php) — 19 Pest cases pinning the controller shape + sanitization + back-link branches + Phase-9 column type contract (#110)
- [`web/tests/Unit/Search/LocationPickerTest.php`](../../web/tests/Unit/Search/LocationPickerTest.php), [`web/tests/Unit/Description/HtmlSanitizerTest.php`](../../web/tests/Unit/Description/HtmlSanitizerTest.php) — helper unit tests
