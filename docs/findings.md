# Findings

Objective facts established about the source platform, API, data, and search behavior. Topical (not chronological — for that, see [worklog.md](investigation/worklog.md)).

---

> **2026-08-02 corpus-refresh note.** Full `bin/refresh.sh --full-recrawl` re-sync against the live board (first since 2026-06-29 — a ~33-day gap). **The heaviest churn recorded so far: +9,985 new IDs discovered, 11,159 deletions detected**, against a net active change of **+107** (20,116 → 20,223). The board is not growing; it is recycling roughly half its inventory per month. Total 29,774 (incl. 9,551 tombstones). Post-refresh sanity rates (active only): primary_language 98.0% · seniority 95.3% · work_mode 97.6% · comp_min_cents 25.5% · extracted_years_min 18.6% · **role_top_level 41.8%** · dedup redundancy 46.1% · non-Tier-4 leakage 0. Every rate is within ~1pp of the 2026-06-29 baseline; no extractor moved. DB file 1,105.5 MB (from 951.7); ~21h wall-clock.
>
> **The number that moved is the browsable corpus, not the sanity rates.** The candidate-facing set (`is_canonical=1 AND is_polluted=0 AND is_deleted=0`) fell **~13.2k → 10,521, about −20%**, because the board shed more unique content than it gained while dedup redundancy ticked up to 46.1%. Any test or doc quoting a "~13.2k active corpus" figure is stale as of this refresh.
>
> **Phase 9 ran locally end-to-end for the second time** ([#146](https://github.com/Ubeydu/imaginejobs/issues/146)): **5,137 newly-discovered records** classified with `gemma4:12b-it-qat`, keyless, in ~13.1h at ~0.11 rec/s (kw=199 / llm=4,676 / polluted=215 / empty=47; **0 deferred, 0 missing per-job**). That step is now the refresh's long pole by a wide margin — 13 of the 21 hours.
>
> **Tombstone bookkeeping**: of the 11,159 source-removals, 9,551 were tombstoned; 1,199 deleted IDs were re-listed in the fresh crawl and kept active; 403 true ghosts (no per-job JSON on disk) + 6 unreadable were skipped. Tombstones are now **32% of all listing rows** and the DB grows ~150 MB per refresh — retention is an open question, see [maintenance.md](maintenance.md).
>
> **Two knock-on findings surfaced during verification.** (a) **Nine live-corpus tests broke, none of them a code regression** — three named listing ids the refresh deleted, five hardcoded count thresholds the shrunken corpus no longer cleared, and one phrase (`"ai native"`) that the board had since caught up with. All were rewritten to derive fixtures and expected counts from the corpus at run time; this is the [#105](https://github.com/Ubeydu/imaginejobs/issues/105) label-rot class reaching the test suite, and at ~50% monthly churn any test naming a job id will keep rotting. (b) **The import log reports 20,111 pre-baseline-snapshot orphans**, ten times the figure in [orphan_per_job_jsons.md](investigation/orphan_per_job_jsons.md); `research/filtered_crawl/per_job/` now holds 99,830 JSON files (8 GB) against 20,223 live jobs. Four orgs (ImmoScout24, Scout24, Omio, Forto) had no per-job JSON at all and had slugs derived from their names; one of them, `'Scout24 '`, carries a trailing space in the source data.
>
> **2026-06-29 corpus-refresh note** ([#152](https://github.com/Ubeydu/imaginejobs/issues/152)). Full `bin/refresh.sh --full-recrawl` re-sync against the live board (first since 2026-06-11 — an ~18-day gap). Churn: **+5,454 new IDs discovered, 8,009 deletions detected**. **Active corpus 21,982 → 20,116** (−1,866); total 27,016 (incl. 6,900 tombstones). Post-refresh sanity rates (active only): primary_language 98.4% · seniority 95.3% · work_mode 98.8% · comp_min_cents 26.3% · extracted_years_min 18.1% · **role_top_level 41.5%** · dedup redundancy 45.4% · non-Tier-4 leakage 0. DB file 951.7 MB; ~11h wall-clock (Phase 9 local-LLM was the long pole — see below).
>
> **First refresh to run Phase 9 on the local model in-chain** ([#146](https://github.com/Ubeydu/imaginejobs/issues/146)). The bundled Phase 9 step classified **3,191 newly-discovered records locally** (`gemma4:12b-it-qat`, keyless — no Pro, no cloud key; ~6.7h at ~0.13 rec/s; kw=135 / llm=2,914 / polluted=99 / empty=43; 0 deferred, 0 missing per-job), validating the [#146](https://github.com/Ubeydu/imaginejobs/issues/146) local-by-default switch end-to-end on real new data. New IDs got their `apply_gate` / `sponsorship` / `relocation` / `ats_gate_suspected` columns populated (soft signal → optional T19 badges).
>
> **Tombstone bookkeeping**: of the 8,009 source-removals, 6,900 were tombstoned (`is_deleted=true`, FTS-excluded); 983 deleted IDs were re-listed in the fresh crawl and kept active; 122 true ghosts (no per-job JSON on disk) + 4 unreadable were skipped. No calibration weakness — extractors unchanged; the corpus state moved. Caveat: the refresh log's run-over-run delta compares against a stale `refresh_state.json` (2026-06-04 baseline) and overstates the active drop as −3,105; the real vs-#134 delta is **−1,866 active**.
>
> **2026-06-11 corpus-refresh note** ([#134](https://github.com/Ubeydu/imaginejobs/issues/134)). Full `bin/refresh.sh --full-recrawl` re-sync against the live board (first since 2026-05-09 — a ~1-month gap). Heavy churn: **+8,270 new IDs discovered, 10,128 deletions detected** (9,325 tombstoned, 469 re-listed-kept-active, 329 true ghosts, 5 malformed). **Active corpus 23,221 → 21,982**; total 31,307 (incl. 9,325 tombstones). Post-refresh sanity rates (active only): primary_language 98.6% · seniority 95.9% · work_mode 99.5% · comp_min_cents 26.3% · extracted_years_min 18.1% · **role_top_level 40.7%** · dedup redundancy 43.1%.
>
> **Import bug fixed mid-refresh**: the run crashed at `seedDeletedListings()` with `UNIQUE constraint failed: listings.id` — 469 IDs were in *both* the fresh crawl (active) and `deleted_ids.json` (re-listed jobs), so the tombstone pass tried to re-insert their PKs. Fix: skip already-active IDs when tombstoning (the fresh crawl is authoritative). Latent since the #48 tombstone work; only this month's churn surfaced it.
>
> **Only rate that moved >2pp: `role_top_level` 43.3% → 40.7%** (−2.6pp; −1.8pp vs the measured pre-recrawl 42.5%). No calibration weakness — pure composition: the 7,945 new jobs classify at **31.5%** vs the retained slice's **46.0%**, because the new slice is dominated by industrial/engineering/MNC employers (Airbus 20%, Bosch 11%, Rheinmetall 22%, Kion 13%, Foot Locker 5%) — exactly the title-keyword-heuristic blind spots in [§16](#16-job-role-taxonomy-and-classification). Title shape, not language (EN new jobs also only 30%). Full trace: [`research/recalibration_2026_06/role_delta_report.md`](../research/recalibration_2026_06/role_delta_report.md). Could partially reverse next refresh.

<!-- -->

> **2026-05-09 corpus-refresh note** *(extended 2026-05-11 with #47 Task 3 findings)*. Most numbers below were measured at the **2026-04-28 baseline** (Tier-4 totals: 23,656 records / 22,503 with descriptions / 1,183 listing pages). After the first real `bin/refresh.sh --full-recrawl` on 2026-05-09 + the #48 tombstone-scoping fix, the active corpus is **23,221 active records** (post-tombstone-exclusion; 23,773 IDs in listings, 3,787 new + 19,986 retained, 3,595 deleted; remainder dropped at import as polluted / empty / orphan). Net change +185 jobs but ~31% identity churn.
>
> **#47 Task 3 finding**: two sanity-rate shifts both trace to a single mechanism — **Deutsche Post added 2,940 of 3,787 new IDs (77% of the new slice)**, all Postbote / Verkäufer template JDs.
>
> - **`seniority` +4.0pp** (91.9% → 95.9%). Deutsche Post HR populates the enum on 99.7% of these records; bulk arrival lifts the aggregate. New slice is 98.40% populated vs retained slice 93.64% — gap fully explained. Detail at `research/recalibration_2026_05_09/seniority_delta_report.md`.
> - **`extracted_years_min` −2.0pp** (19.6% → 17.6%). The same templates rarely state years of experience. New slice is 7.61% populated vs retained 19.52%. Counterfactual shows ~8.3pp is language-mix shift (new slice is 77% DE; DE has structurally low years coverage per §15), ~3.6pp is within-DE Postbote concentration dragging DE-rate from ~5.6% to ~1%. Empirically reinforces §15's a-priori claim about Postbote/Verkäufer templates. Detail at `research/recalibration_2026_05_09/years_delta_report.md`.
>
> **No calibration weakness in either case — the extractors are unchanged; the corpus state moved.** Org-mix-driven drift; could flip back on the next refresh.
>
> §3 populated-rate table below has been refreshed for `seniority` and the salary pool size; other body-section baselines (§13/§15/§16/§17/§18) remain at the 2026-04-28 baseline. For the current snapshot, see the sanity report from the most recent refresh log or run `bin/refresh.sh` and read the trailing block. The systemic drift-detection infrastructure is tracked in [#46](https://github.com/Ubeydu/imaginejobs/issues/46).

---

## 1. Platform overview

- Source URL: `https://jobs.joinimagine.com`
- White-labeled job board built on **Getro** (response header `x-powered-by: Getro`; footer text "Powered by Getro"). Custom CSS at `cdn-customers.getro.com/joinimagine/`.
- Frontend: **Next.js**. JS bundles served from `cdn.getro.com/assets/_next/static/chunks/…`. Build ID at time of investigation: `IL_r1Q7BZxuFQLxV8XbEF`.
- Server-side rendered pages embed full Redux state in `<script id="__NEXT_DATA__">`.
- Network slug: `imagine`. Network numeric ID: `6032`.
- Total jobs (per `__NEXT_DATA__.props.pageProps.initialState.jobs.total` on `/jobs`): **47,223** at time of investigation.
- Cloudflare fronts `api.getro.com` (`cf-ray` header in responses).

## 2. The search API

### Endpoint

```
POST https://api.getro.com/api/v2/collections/6032/search/jobs
```

### Required headers

- `Content-Type: application/json`
- `Accept: application/json` — required. Without it, the server returns HTTP 406.

### Request body shape

```json
{"hitsPerPage": 20, "page": <int>, "filters": {<filter clauses or empty>}, "query": "<string>"}
```

When the live frontend sends an unfiltered request, `filters` contains `{"page": <int>}` — but `filters.page` is *not* a real filter, just a leftover the frontend writes when there are no real filter clauses. When a filter is set, `filters.page` is replaced by actual filter keys (see §2.5).

### Auth

None. No bearer token, cookie, or signed request. CORS allows the request from the browser; plain `curl` from any machine also works.

### Caps and behavior

- `hitsPerPage` is **silently capped at 20**. Sending 100, 200, 500, 1000 returns the same 20-record response with identical bytes.
- Response shape: `{"results": {"jobs": [...], "count": <int>}}`. The `count` field is the total number of jobs matching the request (post-filter, post-query). This was missed in earlier probes — the field is nested inside `results`, not at the top level.
- **Pagination is 0-indexed**. Page 0 returns the newest 20 jobs. Pages 0–2360 return 20 jobs each; page 2361 returns 3 jobs (or whatever the tail amount is at the time of crawl); page 2362+ returns `[]`. Total paginable for the unfiltered query at time of writing: **47,228** (confirmed via `results.count`).
- The frontend's SSR pre-renders page 0 into `__NEXT_DATA__`, so the first explicit XHR (Load More click) is for `page: 1`. This caused the earlier off-by-one in `probe.py` and `crawl_sample.py`, both of which start crawling at page 1 and silently miss the 20 newest jobs every run.
- Latency observed: ~250–750 ms per request, ~500 ms typical.
- Sort order: by `createdAt` descending (newest first). `id` correlates because newer jobs get larger ids, but ordering within a single `createdAt` second is arbitrary. Confirmed against the live SSR'd `__NEXT_DATA__` (id-ties exist within single seconds at the head of the listing). The portal exposes **no Sort UI** — order is hardcoded; users can't pick salary / oldest / relevance sorts. See [investigation/imagine-portal-anatomy.md](investigation/imagine-portal-anatomy.md) §1 for visual confirmation.

### Per-job API endpoint

`GET https://api.getro.com/api/v2/collections/6032/jobs/{id-or-slug}` returns **HTTP 401 `{"error":"Unauthorized"}`**. Path exists but requires auth. Workaround: per-job HTML page (see §4).

## 2.5 Filter API

Reverse-engineered by capturing browser requests for each UI filter chip and verifying with `curl` probes. **Critical gotcha first**: unknown filter keys are **silently ignored** (the API returns the full unfiltered count rather than 4xx). Always sanity-check a new filter by comparing `results.count` against the unfiltered baseline; matching counts mean your key is wrong, not that the filter is genuinely a no-op.

### Filter key conventions (mixed — three patterns)

| Pattern | Examples |
|---|---|
| Top-level scalar key → array of values | `searchable_locations`, `seniority`, `work_mode`, `organization.industry_tags`, `organization.stage` |
| Top-level scalar key → primitive value | `compensation_amount_min_cents` (string!), `compensation_currency`, `compensation_period`, `compensation_offers_equity` (bool) |
| Top-level scalar key → nested object → array | `organization.topics` → `{imagine_top_choice: [...]}` or `{company_type: [...]}` |

Naming heuristic: filter key = exact listing field name (singular/plural matches the listing schema; pluralised guesses like `seniorities`, `work_modes`, `industries`, `country_codes` all silently no-op). Dotted-path keys reach into the `organization` sub-object directly.

### Confirmed filter keys + values

| UI filter | Filter key(s) | Value type | Sample value | Count for sample |
|---|---|---|---|---|
| Country | `searchable_locations` | array of country names (case-insensitive, country-level only) | `["Germany"]` | 13,677 |
| Seniority | `seniority` | array of enum strings | `["mid_senior"]` | 12,495 |
| Work mode | `work_mode` | array of enum strings | `["remote"]` | 473 |
| Salary | composite (5 sub-fields) | see below | min `$1k/yr USD` | 11,727 |
| Industry | `organization.industry_tags` | array of tag names | `["Commercial"]` | 9,041 |
| Imagine Top Choice | `organization.topics` → `imagine_top_choice` | array | `["Imagine Top Choice"]` | 11,042 |
| Company Type | `organization.topics` → `company_type` | array | `["Start & Scale-Ups"]` | 6,970 |

`searchable_locations` is **country-level only**. Cities (`Berlin`, `Munich`), regions (`Bavaria`), and ISO codes (`DE`) all return 0. Country names are case-insensitive (`Germany` ≈ `germany`).

`seniority` enum values (from §5): `entry_level`, `associate`, `mid_senior`, `senior`, `director`, `cxo`, `internship`. `work_mode` values: `on_site`, `remote`, `hybrid` (per spec; **`hybrid=0` records at full-corpus scale** per [audit check 3](investigation/data_claims_audit.md) — it's a documented enum value with no actual records). **Note on `work_mode` UI overlay**: the portal does NOT expose three independent options. Its dropdown collapses the three enum values into TWO user-facing buckets: `On-site` (subtext "On-Site and hybrid", i.e. matches `on_site` ∪ `hybrid`) and `Remote` (subtext "May include hybrid"). Hybrid jobs surface in both buckets; users cannot pick "hybrid only". The default chip label `On-site & Remote` = both buckets active = all three enum values returned. See [investigation/imagine-portal-anatomy.md](investigation/imagine-portal-anatomy.md) §2.11.

### Salary filter (composite)

Setting any salary input causes the frontend to send all five sub-fields together:

```json
"filters": {
  "compensation_amount_min_cents": "100000",
  "compensation_amount_max_cents": "...",
  "compensation_currency": "USD",
  "compensation_period": "year",
  "compensation_offers_equity": false
}
```

Two surprises:
- **Cents are the unit, sent as strings.** The frontend multiplies the dollar input by 100 before sending (so $1,000 → `"100000"`). Note the value is a JSON string, not an integer.
- **The frontend has no debouncing or batching for any filter interaction.** Typing "1000" in the salary input fires four XHRs (one per keystroke: `"100"`, `"1000"`, `"10000"`, `"100000"`). Same pattern with chip-style filters: clicking two chips in sequence fires two XHRs, each with the cumulative filter state at the moment of click. Be aware if you scrape the live UI's network behavior.

### `organization.topics` is dual-shaped

In the **listing response**, `organization.topics` is a flat array of strings:
```json
"organization": { "topics": ["Start & Scale-Ups"] }
```

In the **filter request**, the same field name takes a structured object that splits topics by category:
```json
"filters": { "organization.topics": { "company_type": ["Start & Scale-Ups"] } }
```

The server tags each topic string with a category internally but does not echo the category in the listing response. The full `organization.topics` taxonomy across the 1000-job sample is just three values:

| Value | # orgs | Filter category |
|---|---|---|
| `Corporate` | 27 | `company_type` |
| `Start & Scale-Ups` | 14 | `company_type` |
| `Imagine Top Choice` | 11 | `imagine_top_choice` |

### Hidden filter not exposed in the UI

`organization.stage` accepts the listing's `organization.stage` enum (`seed`, `pre_seed`, `series_c_plus`, `ipo`, `other`). E.g. `["seed"]` → 895 jobs. The UI doesn't surface this filter but the API supports it.

### Combination semantics

- **AND across keys** — `{"searchable_locations":["Germany"], "seniority":["mid_senior"]}` returns the intersection (1,570 jobs).
- **OR within an array** — `{"searchable_locations":["Germany","France"]}` returns the union with implicit dedup (15,749 jobs vs. 15,799 disjoint sum, so ~50 jobs are tagged with both countries).
- **AND between `query` and `filters`** — `query="developer"` alone = 9,433; with `searchable_locations:["Germany"]` = 1,245; with both that and `seniority:["senior"]` = 197.

### Keys verified to silently no-op

`country`, `country_code`, `country_codes`, `locations`, `location`, `location_text`, `seniorities`, `work_modes`, `organization_slugs`, `organizations`, `industry_tags` (without the `organization.` prefix), `industries`, `company_types`, `has_salary`, `skills`, `has_description`, `organization.slug`, `organization.head_count`, `organization.topics.industry`, `organization.topics.size`, `organization.topics.stage`. These all return the unfiltered count.

### No facet/aggregation data

The response carries only `results.jobs` and `results.count`. No per-facet counts ("of these N Germany jobs, M are senior") — those have to be retrieved as separate filtered requests.

### URL state — bookmark-friendly via base64-JSON

The live portal encodes filter chips as **base64-JSON in a single `?filter=` query param**. The URL is rewritten on every chip click. Decoded shape:

```
URL:    https://jobs.joinimagine.com/jobs?filter=eyJzZWFyY2hhYmxlX2xvY2F0aW9ucyI6WyJCZXJsaW4sIEdlcm1hbnkiXSwic2VuaW9yaXR5IjpbInNlbmlvciJdfQ==
            ↓ base64 decode
{"searchable_locations":["Berlin, Germany"], "seniority":["senior"]}
```

- All Row-2 + location filters live inside the single base64 blob.
- **Free-text search uses a separate top-level `?q=...` param**, NOT bundled into `filter=`. So a search+filter URL is `?q=developer&filter=<base64>`.
- Filter URLs ARE bookmarkable / shareable. The `?seniority=senior` and `?seniority[]=senior` URL forms an earlier headless probe tested are NOT what the live UI produces.
- See [investigation/imagine-portal-anatomy.md](investigation/imagine-portal-anatomy.md) §2.1 for the reverse-engineering trail.

### Location typeahead endpoint (separate from search/jobs)

The location filter typeahead has its own server-side endpoint, not documented earlier:

```
GET https://api.getro.com/api/v2/collections/6032/search/locations?max_hits=N&query=<text>&origin=jobs
```

Response shape:

```json
{"results":{"locations":[
  {"value":"Berlin, Germany","count":1243},
  {"value":"Berlin, PA, USA","count":44},
  {"value":"3, Berlin, MD, USA","count":26},
  {"value":"Berlin, MD, USA","count":26},
  {"value":"Lichtenberg, Berlin, Germany","count":7},
  {"value":"Tempelhof, Berlin, Germany","count":7}
]}}
```

Substantive points:
- **Returns counts per location** — but the portal's UI deliberately doesn't render them in the dropdown. UX gap with zero server cost to fix in our V1 mirror.
- Confirms §14's speculation that city counts are pre-computed (they ARE; just hidden by the UI).
- Endpoint accepts an `origin` parameter (`origin=jobs` here; possibly different on `/companies` page contexts; not yet tested).
- Cold open of the location dropdown queries this endpoint with empty / no `query`; suggestions returned are **continents + top countries** (`Europe`, `Germany`, `North America`, `United States`, `Asia`), NOT cities.

## 3. Listing record schema (snake_case, 21 fields)

Fields returned per job by the search API:

```
id, slug, title, url
organization { id, slug, name, logo_url, head_count, stage, topics, industry_tags }
locations, searchable_locations, location_details
work_mode, seniority, skills, source, featured, weight
created_at, has_description
compensation_amount_min_cents, compensation_amount_max_cents, compensation_currency, compensation_period, compensation_offers_equity
```

Notes:

- `slug` follows the pattern `{numeric_id}-{title-slug}`.
- `url` is the **external apply link** (LinkedIn, company ATS, etc.), not an Imagine URL. The host is the only useful "where does the apply form live" signal — see §5 for ATS-host distribution.
- `location_details[].point` is a `"POINT (<lon> <lat>)"` WKT string — usable for radius search.
- `organization.industry_tags` is a list of strings (e.g. `["Travel", "E-Commerce"]`).
- `has_description` is a boolean. **Strongly correlated with the per-job page containing description text — but not perfect.** The full-corpus audit ([investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 7) found **39 records** (0.17%) with `has_description=True` whose per-job page renders to 0 chars of body text. The earlier "perfectly correlated" claim came from the 100-record tactical sample and didn't hold at scale. **Implication: never gate UI / data-layer logic on `has_description=True` alone — always check `LENGTH(rendered_text) > 0`.**
- `source` is **constant** in this network: `"career_page"` for 100% of 1020 sampled jobs, including the newest 20 from page 0. The field carries zero discriminative information here. (The Getro platform presumably supports other source values for other networks; Imagine just doesn't use them.)

## 4. Per-job page schema (camelCase, 26–27 fields)

The per-job HTML page (`/companies/{org_slug}/jobs/{job_slug}`) contains the same Next.js shell with `<script id="__NEXT_DATA__">`. The full record is at `props.pageProps.initialState.jobs.currentJob`. HTML page size: ~150 KB.

Fields beyond the listing record (camelCase):

```
description (HTML string), descriptionLastUpdatedAt, postedAt, expiresAt
employmentTypes, jobFunctions, applicationMethod, applicationPath
status, deactivatedAt, closedAt, passesFilter, visibility, compensationPublic, author
```

`organization.industryTags` here is **richer** than the listing's flat string list: each tag is `{id, name, description, ...}` and `description` is the long-form label (e.g. listing has `"Travel"`, per-job has `description: "Travel & Tourism"`).

`applicationMethod` and `applicationPath`, despite their suggestive names, carry no signal in this network: `applicationMethod` = `"method_not_defined"` for 100% of sampled records; `applicationPath` is 0% populated. The actual "where does the apply form live" signal is the listing's `url` field (see §5).

## 5. Field populated rates (1020-job stratified sample, with full-corpus updates)

Source: 51 listing pages — page 0 plus pages 1, 49, 97, …, 2353 (50 pages stratified across 1–2360, plus the page-0 fix added 2026-04-27). See [analysis_report.md](investigation/analysis_report.md) for the original 1000-job breakdown.

**Important — sample bias surfaced 2026-05-08**: the full-corpus audit ([investigation/data_claims_audit.md](investigation/data_claims_audit.md)) found the 1000-job stratified sample **systematically understates** coverage for several fields. The "Populated (full corpus)" column below is the actual rate from the 23,563-record audit; the "(1k sample)" column preserves the original numbers for historical reference. **Use the full-corpus column for any V1 product decision.**

### Listing fields

| Field | Populated (full corpus) | (1k sample) | Notes |
|---|---|---|---|
| `title`, `organization.*`, `locations*`, `created_at` | 100% | 100% | |
| `source` | 100% | 100% | always the constant `"career_page"` |
| `has_description` | 95.5% True | 95.5% | strong but **not perfect**: 39 records (0.17%) have `has_description=True` AND render to 0 chars per [audit check 7](investigation/data_claims_audit.md). Skew across pages: 69% on pages 1–250 (newest), 95–100% on pages 250+. |
| `seniority` | **95.9%** | 90.7% | Pre-2026-05-09 was 91.9%; +4.0pp lift on the 2026-05-09 refresh is mechanically driven by the Deutsche Post bulk upload (see top-of-doc callout). Could swing back on next refresh. |
| `work_mode` | **99.9%** | 97.4% | +2.5pp uplift; distribution: `on_site=23,352` (99.2%), `remote=193` (0.8%), **`hybrid=0`**, `null=18`. The `hybrid` enum value is **never used** at corpus scale. |
| `skills` (non-empty list) | **82.1%** | 79.4% | +2.7pp uplift |
| `compensation_*` | **27.2%** | 21.7% | **+5.5pp uplift — meaningfully more salary data than the sample suggested**. V1 salary filter pool: 6,324 records post-2026-05-09 (was 6,401 pre-refresh, −77 records / −1.2% — within natural drift). |
| `featured` | 0% | 0% | always false |
| `compensation_period` | 100% | 100% | always set, often `period_not_defined` |
| `organization.stage` | 100% | 100% | 93.5% are the value `"other"` |

### Per-job fields (100-job sample)

`research/tactical_sample/per_job/` now contains 100 records — the original 80 plus 20 added when page 0 was crawled (the per-job-fetch slice picked up 20 new `has_description=True` jobs from the newer listings).

| Field | Populated |
|---|---|
| `jobFunctions` | 71.2% |
| `employmentTypes` | 0% (always empty `[]` in our sample) |
| `applicationMethod` | 100% (constant `"method_not_defined"` — useless) |
| `applicationPath` | 0% |
| `description` rendered text | ~62% have ≥2,375 chars; ~38% have 0 chars (perfectly aligns with listing's `has_description` flag) |

### `url` host (apply destination) distribution

Sampled across the 100 per-job records — distribution of the host portion of the listing's `url` field, which is the actual ingestion / ATS signal:

| Host | Count | Notes |
|---|---|---|
| `jobs.smartrecruiters.com` | 21 | SmartRecruiters ATS |
| `*.myworkdayjobs.com` (multiple subdomains) | ~32 | Workday — Accenture (20), Autodesk (8), Unilever (4) |
| `*.linkedin.com` (multiple country codes) | ~26 | de, my, hu, cn, fi, at, th, fr, www |
| `careers.vinted.com` | 10 | Vinted's own careers site |
| various single-host long tail | small | |

LinkedIn appears under many country-code subdomains; would need normalisation if grouping by ATS. Hosts split cleanly into well-formed ATS pages (Workday/SmartRecruiters/company-careers) versus LinkedIn job listings (typically lower fidelity).

### Enum values observed

- `seniority`: `mid_senior` (273), `entry_level` (208), `internship` (165), `associate` (111), `senior` (96), `null` (93), `director` (53), `cxo` (1).
- `work_mode`: `on_site` (953), `null` (26), `remote` (21). No `hybrid` observed in this sample.
- `organization.stage`: `other` (935), `ipo` (27), `seed` (20), `series_c_plus` (11), `pre_seed` (7).

## 6. Search engine behavior

Established from probe_search.py and the puzzle-job investigation:

- **Tokenization with prefix-on-last-token (Algolia-style as-you-type)**: query "web developer" matches `web` exactly + `develop*` as prefix. Query "developer web" matches `developer` exactly + `web*` as prefix. The two are NOT symmetric:
  - `total("web developer")` = 2,041
  - `total("developer web")` = 400
  - `total("web")` = 1,220
  - `total("developer")` = 9,433
- **Default operator is OR-with-relevance, not AND**: `total("web developer") = 2041 > total("web") = 1220`, which is impossible under AND.
- **Quotes shift results slightly but do not enforce a phrase**: `total('"web developer"')` = 2,074 vs. `total("web developer")` = 2,041 — a 33-job difference (~1.6%). The two are close enough that quotes clearly aren't enforcing a strict phrase match (otherwise quoted would be a small subset, not slightly larger), but the result sets aren't identical either. Small reweighting only. (Earlier versions of this doc reported these totals as equal; that was a binary-search-approximation artifact.)
- **Fuzzy/typo tolerance**: `Busines` (typo) matches `Business`.
- **Multi-field search including organization metadata**: confirmed by the Booking.com "Account Manager – Palma De Mallorca" (id 75527413) matching "web developer" because:
  - `organization.industryTags[].description` includes `"Software Development"` and `"Web Development"`
  - `jobFunctions[0].name` includes `"Sales & Business Development"`
  - The job's own title and description contain neither `web` nor `develop` — the match is purely from company-level taxonomy.
- **No apparent field weighting**: org-tag matches outrank exact title matches in observed top results.

This last point is the structural reason the live UI search produces noisy results — organization industry-tags describe the *company*, but the engine treats them as if they describe the job.

## 7. Sitemap & robots

- `https://jobs.joinimagine.com/robots.txt` contains a single line: `Sitemap: https://jobs.joinimagine.com/sitemap.xml`. No `User-agent` or `Disallow` directives.
- `sitemap.xml` is a sitemap index with **12 entries** (was 11 at the time of original investigation; one new shard added since):
  - 1 main sitemap, 1 companies sitemap, **10** job sitemaps (`sitemap_jobs1.xml`–`sitemap_jobs10.xml`).
- Each per-job entry has `<loc>`, `<changefreq>daily</changefreq>`, `<priority>0.9</priority>`, `<lastmod>`.
- Job URL pattern: two forms exist in the sitemap. The full form is `https://jobs.joinimagine.com/companies/{org_slug}/jobs/{numeric_id}-{title_slug}`; ~1.3% of sitemap URLs use the slug-less form `https://jobs.joinimagine.com/companies/{org_slug}/jobs/{numeric_id}` (mostly older Accenture / PepsiCo / Kion entries).

### Sitemap vs. API count

Each shard caps at 5,000 URLs. The 10 shards together contain **45,585 URLs (45,584 unique** — one duplicate). Compared to the API's `results.count`:

| Source | Total |
|---|---|
| API `results.count` | 47,229 |
| Sitemap (unique URLs) | 45,584 |
| **Difference** | **−1,645** (sitemap has ~3.5% fewer) |

Sitemap **lags** the API. Strongest evidence: max ID in sitemap is 76,290,194; max ID returned by API page 0 is 76,315,554 — a gap of ~25k sequential IDs. The sitemap regenerates **periodically, not in real-time**. If new jobs arrive at order-of-magnitude tens-per-day, the 1,645-job gap implies a regen cycle on the order of weeks.

**Implication**: the sitemap is **not** a useful complement to the API — it's a strict subset. Any crawl strategy should treat the API as canonical and the sitemap only as an occasional sanity-check.

## 8. Description content profile (50-description sample)

Source: the 50 has_description=True per-job records in `research/tactical_sample/per_job/`.

- Length distribution (rendered plain text): min 2,375, median 5,120, max 9,851, total 255,326 chars.
- 50/50 contain at least one detected section header (`<h1>`-`<h6>`, `<strong>`, `<b>`).
- Each org has its own template structure. Top 15 orgs by job count cover ~60% of all jobs in the sample, so a per-template parser strategy covers most of the data.
- Tech-keyword signal:
  - **26/50** descriptions match at least one tech-stack keyword (~50%, after discounting the Go false positive).
  - Concentration is bimodal: real software shops (Autodesk avg 6.4, Vinted avg 4.4, Accenture avg 1.8) vs. hardware/operations roles (Bosch avg 0.4, Infineon avg 0).
  - The current keyword list (in `analyze_descriptions.py`) is biased toward web/cloud/data; misses hardware/electronics vocabulary used by Bosch and Infineon.
- Other extractable signals:
  - Years of experience: 31/50 (62%). Most common values: 5 (8 mentions), 1, 3, 2, 8.
  - Salary numbers (€/$/£): 21/50 (42%).
  - English requirement: 21/50.
  - German requirement: 4/50.
  - Degree/education: 15/50.
- Some "descriptions" returned by the per-job page are not real content but navigation breadcrumbs (e.g. Booking.com Palma: 1,388 bytes HTML / 192 chars rendered text — all of it is "Teams Locations Life at Booking.com Our Impact ..."). The listing's `has_description` flag *usually* identifies these (returns `False`), but **not always** — see [investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 7: 39 records in the full corpus have `has_description=True` AND render to 0 chars. The flag is a strong signal, not a hard guarantee.

### Known bug in description analyzer

`analyze_descriptions.py` matches `\bGo(?:lang)?\b` with the `re.IGNORECASE` flag, so the verb "go" produces ~22 false positives. Real Go-language mentions are likely ≤5. This inflates the top of the keyword table; the rest of the analysis is unaffected.

## 9. Data quality issues

- **Massive duplication**: 10 identical "Custom Software Engineer" Accenture postings appear consecutively in the "software engineer" search top results. Different IDs, same title, posted across cities. Multiple Vinted "Decision Scientist, Search Experience" near-duplicates likewise.
- **Single-company batch dumps bias the newest pages**: pages 1–250 are heavily skewed by Infineon's batch upload (~80 jobs without descriptions), which is why the original 2-page probe gave a very misleading 5–10% has_description rate.
- **49 distinct organizations** in the 1000-job sample. Top 15 by job count: Deutsche Post (140), PepsiCo (88), Infineon Technologies (83), Accenture (77), Foot Locker (61), Bosch (58), ALDI Nord (51), Unilever (50), Airbus (50), Allianz (40), Adidas (25), AUTO1 Group (23), E.ON (22), Delivery Hero (20), Picnic (20).
- **588 distinct location strings** in the 1000-job sample. Same job often has multiple location entries (city-level + country-level + region-level redundantly).
- **Bertelsmann-stub pattern**: a recurring template-failure mode where a job's `description` field renders to literally `"Job Description"` (15 chars). Surfaced during Phase 1 borderline labelling — 5 of 30 hand-classified borderline cases were this pattern, spanning Bertelsmann jobs in Germany, Luxembourg, and the Netherlands (ids 60300275, 60300302, 68959453, 70288783, 72942650). Equivalent to a `has_description=True` record with no actual description content. The detector classifies these as `uncertain` correctly (chars < 100 threshold), but for Phase 5 dedup these look like distinct records rather than duplicates of nothing — worth treating as a degenerate cluster. **Phase 9 ([phase9_recon.md §4.4](investigation/phase9_recon.md#44-empty-description-edge-cases)) surfaced a second variant: a Douglas-template stub** that renders to `"<Title> — <Region>, <Country>"` only (e.g. id 72715627 *"Mitarbeiter Onlineshop Reklamation (m/w/d) — Hesse, Germany"*; 5 of 232 sampled rows). Same has_description=True / empty-body shape as Bertelsmann, different residue text. Both patterns evade §11's polluted-flag check (length-based, ≥30k chars) because rendered length is well below the threshold; only a labelling / keyword-content check catches them.
- **Cross-border placename collisions in `searchable_locations`**: certain placenames exist in multiple Tier-4 countries and the network's geocoding tags both. Two confirmed patterns: (a) **BASF/Lampertheim** (Hesse, Germany; also a smaller Lampertheim in Bas-Rhin, France) — German-language BASF jobs at the Hesse plant get tagged with both `"Lampertheim, France"` AND `"Lampertheim, Germany"` plus both country-level tags. (b) **ALDI/Marne** — German jobs in the Marne / St. Michaelisdonn / Brunsbüttel area of Schleswig-Holstein get matched against the French Marne region. Both produce JDs that read as German (correctly detected as `de` primary) but are erroneously tagged as `France` records. Affects findings.md §13 per-country counts (false-Tier-4-multi); workaround: use `location_details[].name` city-level tags (more reliable than `searchable_locations` country tags) when stratifying by country.

## 10. Board composition: geographic split and partner-feed pattern

The full board (47,228 jobs at probe time) splits roughly 50/50 between European and non-European listings:

| Region | Approx. count | Notes |
|---|---|---|
| Tier-4 Europe (EU + EEA + CH + UK, 32 countries) | 23,656 | The user's addressable market and the network's stated focus |
| Other European (Russia, Turkey, Ukraine, Western Balkans, Caucasus) | ~750 | Not in Tier-4; mostly partner-company offices in those countries |
| Non-European | ~19,400 | US 8.4k, India 3.6k, China 1.9k, Canada 1.3k, Mexico 0.8k, Brazil 0.8k, Australia 0.6k, + tail |
| Multi-country / overlap | ~3,400 | Jobs tagged with multiple countries (cross-border roles); included in the above sums |

The Imagine UI offers a country-level location filter (selecting "Europe" returns ~21,500 jobs at the time of probing — close to but slightly smaller than our Tier-4 figure, suggesting Imagine's "Europe" preset uses a slightly narrower country list).

### Partner-feed pattern explains the non-European inventory

Spot-checking the non-European jobs reveals a clear pattern: they are **the global job catalogs of Imagine's partner companies**, ingested wholesale rather than curated for migration relevance. Examples from the US-tagged subset:

- PepsiCo "3rd Shift Production Supervisor" → Mesquite, TX
- PepsiCo "Merchandiser - Nights" → Longmont, CO
- PepsiCo "Logistics Brokerage Coordinator" → Plano, TX
- PepsiCo "Local Delivery Driver - CDL A" → Las Vegas, NV
- PepsiCo "Forklift Operator - Evenings" → San Antonio, TX

And from Brazil:

- PepsiCo "Assistente de logística Sr" → Curitiba
- Bosch "Conferente (Operador Logístico)" → Campina Grande do Sul
- Unilever "Promotor De Merchandising" → Itú (SP)
- Airbus "Estágio em Suporte & Serviços - MRO" → Itajubá

These are domestic positions at partner companies' non-European operations — entry-level/blue-collar/local-language roles unconnected to migration to Europe. Imagine's network model appears to be: **partners plug in their full ATS feed; Imagine surfaces all of it; the location filter is the user's responsibility.**

### Implications for our app

- **Scope boundary is clean.** The user's geography filter (Tier-4 Europe) aligns with Imagine's own location-filter default. The non-European 19k+ jobs are out of scope for our app — they're partner inventory accessible via a UI control rather than something we need to ingest, analyze, or display.
  - **Remote carve-out considered + deferred (2026-06-11).** The Europe-only rule is reasoned on the *dominant* non-EU case (partner-company domestic blue-collar feeds), but it incidentally excludes the ~282 non-EU jobs tagged `work_mode=remote` that a candidate could apply to from anywhere. Live-API probe: board-wide remote = 467 (1.03% of 45,122) · Tier-4 remote = 185 · **non-EU remote = ~282**. Deferred — not adopted in V1 — because "remote" ≠ "apply-from-anywhere" (many are work-auth-gated "remote within [country]"), the actionable subset is likely small, and including them would relax the load-bearing `Non-Tier-4 leakage: 0` import invariant (§[#39](https://github.com/Ubeydu/imaginejobs/issues/39)) plus the Tier-4-assuming T18 location UI. Parked as [v2-candy.md item 12](v2-candy.md) with a "crawl + classify the 282 first" revisit trigger.
- **No need to crawl per-job HTML for non-European jobs.** Description-level analysis on this subset would inform decisions never applied (the user's filter eliminates them before description matching runs).
- **Per-job HTML for the ~1,140 Tier-4 `has_description=False` jobs is also low-value.** Those jobs have no description text to analyze; fetching them yields only metadata enrichment (`jobFunctions`, `expiresAt`, etc.) which can be added on demand if a feature requires it.
- **Where our app adds value over Imagine's UI** is the **description-level filtering layer**: language, tech stack, years-of-experience, web-dev-role detection, content-hash dedup. These signals require parsing description text and aren't queryable through Getro/Algolia's structured-field indexing. The listing-level filters Imagine offers (location, seniority, salary, industry, company, etc.) are competent for what they cover.

### Per-entry Tier-4 contamination (added 2026-05-08)

The API filter that drives our crawl scopes records by **`searchable_locations`** at the country level. That filter is structurally clean: 0 records in the 23,563-record corpus have ALL their `location_details` city-shaped entries non-Tier-4 ([investigation/tier4_contamination.md](investigation/tier4_contamination.md), Bucket C = 0). Every record has at least one legitimate Tier-4 entry.

**What's NOT clean** is per-entry contamination *within* otherwise-correct records. Some Tier-4 records carry US-state-level entries, Canada/Brazil/Peru/Philippines entries, etc. inside their `location_details[]` array — bleed-through from the partner companies' global ATS feeds:

| Bucket | Meaning | Records | % |
| --- | --- | ---: | ---: |
| A — clean | All city-shaped entries are Tier-4 | 22,694 | 96.31% |
| B — mixed | Some entries are Tier-4, some are non-Tier-4 (drop the bad ones) | 867 | 3.68% |
| C — all bad | All city-shaped entries are non-Tier-4 (would need to drop the record) | 0 | 0% |
| NA | No city-shaped entries (only meta-tags) | 2 | 0.01% |

Total: **1,441 contaminated entries across 867 records**, dominated by the USA (1,259 records affected — Texas / Pennsylvania / Delaware / etc. leaking in via Workday-driven ATS feeds for Autodesk, Foot Locker, Allianz, etc.).

**Implication for V1**: the import script (#30) applies a per-entry filter at ingest — drops `location_details` entries whose canonical country (after alias normalization, postal-code-prefix stripping, case-folding) is not in the Tier-4 list. Because Bucket C is empty, NO records are dropped wholesale; only contaminated entries are filtered. Tracked at [#39](https://github.com/Ubeydu/imaginejobs/issues/39); blocks #30.

**Methodology note**: the scan's normalization layer (1,694 entries rescued from false-positive flags via case-folding + postal-code-prefix stripping + alias map) was load-bearing — without it, the bucket distribution would have looked far worse. Documented in detail at [investigation/tier4_contamination.md](investigation/tier4_contamination.md) "Diagnostic" section.

## 11. Outlier descriptions — scraping artifacts and content corruption

Phase 0 calibration (see [investigation/outlier_threshold_calibration.md](investigation/outlier_threshold_calibration.md)) ran detection across all 22,464 valid non-empty per-job descriptions and revealed a sharply bimodal length distribution:

| Length range | Records | % of corpus | Artifact rate |
| --- | --- | --- | --- |
| 0–10k chars | 22,019 | 98.0% | 0% |
| 10k–20k | 150 | 0.7% | 0% |
| 20k–50k | 1 | 0.0% | 0% |
| 50k–120k | 0 | 0.0% | — |
| ≥120k | 294 | 1.3% | **100%** |

There is essentially an empty desert between ~50k and 120k chars; below it sit normal descriptions, above it sit only scraping artifacts.

### Two distinct contamination patterns above the threshold

- **Infineon Technologies (292 records, 120k–160k each)**: each description begins with a `<code id="branding-data">` block holding the full frontend theme JSON (`{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", ...}}}}` ≈ 125k chars per record), plus DOM scaffolding leaks (`<div id="userInteractionEnabled"></div>`, occasional `<title>` tag, CSS comments). The actual job description is typically only ~10k chars after stripping the leak.
- **Axel Springer SE (2 records, 267k each)**: descriptions contain a serialized Redux-state blob — LinkedIn tracking JS, Matomo cookie config, EN/DE i18n translation tables, page metadata — interlaced with the real job content (4,988 unescaped JSON keys in a single record). Real job text is present but distributed unevenly through the blob.

Both patterns are scraping bugs in the per-job HTML extractor (`research/filtered_per_job.py`), not problems with the source content.

### One additional content-corruption case (not a scraping artifact)

One record sits in the 30–50k band: **BASF id=31186062** (`Rechtsreferendar:in (m/w/d)`, 40,371 chars). Its description text is predominantly the German `Datenschutzbestimmungen` (privacy-policy text), not job content. This is a different failure mode — the description field captured a privacy-policy page rather than (or alongside) the job posting. Triggers no artifact signals (no Redux leak, no branding-data block) but is unusable for description-text analysis.

### Cleanup rule

> **Records with `description` rendered text ≥30,000 chars are flagged `polluted=true` and excluded from description-text analysis** (language detection, years extraction, tech-stack vocabulary, role classification). Listing-level fields (`title`, `organization.*`, `locations`, `seniority`, `work_mode`, etc.) remain usable for these records.
>
> **Counts:** 295 records flagged (1.3% of valid corpus) — 294 scraping artifacts + 1 content-corruption case. Zero false positives among real descriptions.
>
> **Why 30k:** the bulk of real descriptions sit below 10k chars (98%); the 10–20k band contains real verbose-with-boilerplate records (Daimler Truck, etc.) which must NOT be flagged; the 30k threshold sits in the empty desert above all known real content and below the 120k artifact cliff, while also catching the BASF content-corruption record.
>
> **Surgical recovery deferred.** Stripping `<code>` blocks would recover ~10k of clean text per Infineon record; the Axel Springer Redux-leak pattern is harder. Per design-principles §11 (relevance > volume), losing 1.3% of records to data-quality flagging is acceptable for v1 and may be revisited if Phase 4 (tech vocabulary) discovers valuable signal in those orgs' descriptions.

### Implementation note

The `polluted` flag is computed at ingestion from a single test: `len(rendered_text(description)) >= 30_000`. No further per-record signal counting is needed — the bimodal cliff means length alone is a perfect classifier.

## 12. Language-detection confidence is binary on this corpus

Phase 0 evaluated `langdetect` and `lingua-language-detector` on 10 curated samples (EN/DE/NL/FR/IT/ES/SV/HU + EN+FR bilingual; see [investigation/lang_detect_comparison.md](investigation/lang_detect_comparison.md)) and then stress-tested `langdetect` on 5 deliberately challenging inputs (very-short navigation breadcrumbs, mixed-script Cyrillic+Latin, English-doc-naming-4-EU-languages, bullet-fragment-heavy German, proper-noun-heavy German; see [investigation/lang_detect_challenging.md](investigation/lang_detect_challenging.md)).

**Top-prediction accuracy on monolingual content is essentially perfect.** Both libraries returned the correct language with confidence ≥0.999 on every test case, including pathological inputs (a 234-char Booking.com description containing only UI breadcrumbs like "Teams Locations Life at Booking.com..." was confidently classified as English at 1.0000).

**The substantive finding: per-call confidence values are binary on real-world job descriptions.** Both libraries report top-language confidence at ≈1.0 with the runner-up at ≈0.0. This held across 15 test inputs spanning normal cases, edge cases, and stress cases. There are no borderline confidence values to threshold against.

**Implication for analysis-plan §1.** The original sub-decision *"calibrate the X% threshold for 'requires language X'"*, if interpreted as "calibrate a per-call confidence threshold below which a job is flagged as borderline-multilingual", is **deprecated** — that signal does not exist in this corpus.

The §1 *intent* (catch jobs that involve multiple languages) remains correct, but needs different signals:

1. **`langdetect.detect_langs()` returning multiple ranked entries.** When a document is genuinely multilingual, langdetect splits its probability output across languages — the bilingual ATR description returned `[fr:0.714, en:0.286]`. This is the primary multi-language detection signal.
2. **Paragraph-level detection.** Split rendered text on paragraph breaks and detect each paragraph independently; aggregate. Useful when one language dominates by character count but the secondary language occupies coherent paragraphs (the ATR pattern). Neither library does this natively; it's a trivial wrapper to write.
3. **Keyword pass for explicit language requirements** (`"German required"`, `"Deutschkenntnisse erforderlich"`, `"français courant exigé"`, etc.). Captures the case where a description is monolingual but explicitly demands a different language as a candidate skill. Already on the §1 plan as a multi-signal layer.

**Why this is not a tooling defect.** Word-frequency-based language detection on real text >100 chars almost always finds an overwhelming signal for the dominant language. The ceiling at 1.0 is correct behaviour. fasttext and other detectors would produce the same pattern (highly peaked distributions on real-world inputs). Switching libraries is not the fix.

**Library decision.** `langdetect` chosen over `lingua-language-detector` on speed (4–8× faster), footprint (5 MB vs 172 MB), and the cleanly-implemented multi-language signal in `detect_langs()`. lingua's `detect_multiple_languages_of` oversegments monolingual content into 9–22 false fragments and is unusable as designed. See investigation reports linked above for the full evidence trail.

## 13. Language distribution and geo-language regimes

Phase 1 ran `langdetect.detect_langs()` over the full Tier-4 corpus (see [investigation/lang_phase1_scan.md](investigation/lang_phase1_scan.md) and [investigation/lang_phase1_distributions.md](investigation/lang_phase1_distributions.md)). The downstream subsections (corpus accounting → seniority×language flip → searchable_locations shape → filter-UX implications) document the *primary-language* signal — what each JD is *written in*. The later subsections (rubric reframe → detector → calibration → filter list) document the *required-language* signal — what each JD *demands from the candidate*. The two are different axes; see "v2 rubric reframe" below.

### Corpus accounting

| Bucket | Count | % of valid |
| --- | --- | --- |
| Total `.json` files | 22,516 | — |
| Null records | 13 | — |
| **Valid records** | **22,503** | 100.0% |
| Empty (rendered text = 0) | 39 | 0.17% |
| Polluted (≥30k chars per §11) | 295 | 1.31% |
| `LangDetectException` errors | 17 | 0.08% |
| **Successfully detected** | **22,152** | **98.44%** |

The 17 errors all return `No features in text` — short fragments whose rendered text is whitespace + punctuation only. They are correctly undetectable, not a bug. Wall-clock for the full scan: 80s on M2 Pro (~280 detections/sec).

### Overall primary-language histogram

`langdetect`'s top-of-vector entry, restricted to the 22,152 detected records:

| Rank | Code | Language | Records | % | EU/EEA/CH/UK official |
| --- | --- | --- | --- | --- | --- |
| 1 | `de` | German | 11,703 | 52.83% | ✔ |
| 2 | `en` | English | 6,410 | 28.94% | ✔ |
| 3 | `fr` | French | 1,731 | 7.81% | ✔ |
| 4 | `es` | Spanish | 485 | 2.19% | ✔ |
| 5 | `nl` | Dutch | 469 | 2.12% | ✔ |
| 6 | `it` | Italian | 356 | 1.61% | ✔ |
| 7 | `pl` | Polish | 297 | 1.34% | ✔ |
| 8 | `hu` | Hungarian | 218 | 0.98% | ✔ |
| 9 | `cs` | Czech | 169 | 0.76% | ✔ |
| 10 | `pt` | Portuguese | 100 | 0.45% | ✔ |
| 11–25 (`sv`,`el`,`ro`,`sk`,`no`,`da`,`sl`,`hr`,`bg`,`et`,`fi` + `ca`,`so`,`ru`,`uk`) | tail | … | 234 | 1.06% | mixed |

25 distinct primary languages detected; 21 in the EU/EEA/CH/UK official superset. The 4 non-official outliers (`ca`, `so`, `ru`, `uk`) total 8 records and are almost certainly mis-classifications of short bullet-fragment text or footer/breadcrumb residue.

### Geo-language regimes — countries split into four classes

Per-country mix uses `searchable_locations` with 1/n weight across a record's Tier-4 countries (≪ 2% of records have >1 Tier-4 country, so weighting is mostly cosmetic — see "`searchable_locations` shape" below). The countries cluster cleanly:

**Class 1 — Local-language dominant** (the candidate's biggest "language wall")
- Germany 88% DE • Switzerland 74% DE • Austria 76% DE • France 83% FR • Italy 62% IT • Czechia 63% CS • Slovakia 60% SK
- Slovenia is also class 1 but has only 4 records.

**Class 2 — English-dominant despite a non-English official language** (the most surprising regime — directly relevant to filter UX)
- Spain 63% EN / 36% ES • Portugal 77% EN / 22% PT • Romania 85% EN / 11% RO • Sweden 59% EN / 38% SV • Denmark 77% EN / 20% DA • Norway 60% EN / 29% NO • Bulgaria 91% EN • Finland 97% EN • Lithuania 100% EN • Latvia 100% EN • Estonia 100% EN • Croatia 89% EN
- Combined: ~3,000 jobs in countries where the candidate would naively expect a local-language barrier but in fact face none.

**Class 3 — Roughly balanced** (pick your half)
- Netherlands 50/45 EN/NL • Hungary 50/50 EN/HU • Belgium 46/44 EN/NL (FR only 9% — Wallonia underrepresented in this corpus) • Greece 52/47 EN/EL • Poland 56/43 EN/PL • Luxembourg 60/37 EN/FR

**Class 4 — Native-English economies**
- United Kingdom 100% EN • Ireland 100% EN

**Punchline.** Country and language are **not substitutable filters**. A candidate filtering to "Germany" has no way of knowing 12% of those jobs (~1,500 records) are written in English; a candidate filtering to "Spain" would lose 63% of jobs to a naive country⇒language mapping. The data refutes any UX that conflates them.

### Seniority × language — the strongest signal of Phase 1

The English share of primary-language detections **rises monotonically with seniority**, with the flip point between `associate` and `mid_senior`:

| Seniority | Records | EN share | DE share |
| --- | --- | --- | --- |
| internship | 6,073 | 13% | 73% |
| entry_level | 5,675 | 12% | 67% |
| associate | 2,273 | 19% | 56% |
| **mid_senior** | **4,570** | **52%** | **24%** |
| senior | 1,592 | 76% | 14% |
| director | 870 | 66% | 24% |
| vice_president | 35 | 91% | 6% |
| cxo | 20 | 80% | 15% |
| (null) | 1,044 | 31% | 58% |

Below the `associate→mid_senior` line, jobs are local-language template HR (Werkstudent, retail, logistics, factory). Above it, jobs are MNC roles posted in English regardless of country. Among the 7,087 detected `mid_senior+` records, the mix is roughly 60–70% English.

**Implication for the candidate.** A `mid_senior+` candidate effectively faces a *much smaller language barrier* than the headline "53% German" figure suggests. The aggregate histogram is misleading for any specific seniority slice.

### `searchable_locations` shape

Background to the per-country numbers; affects how the field can be used for filtering and scope inference.

- **Cardinality:** median 4–5 entries; mode 5 (28%); 99% sit in 3–7. Tail extends to 96 entries on one record (a multinational's full global footprint).
- **Entry types** across all 108,629 entries in the listing corpus:

| Type | Count | % | Example |
| --- | --- | --- | --- |
| `city, country` | 61,128 | 56% | `"Berlin, Germany"` |
| bare country | 24,067 | 22% | `"Germany"` |
| `"Europe"` meta-tag | 21,517 | 20% | `"Europe"` |
| other (US states, `Remote`, non-EU countries) | 1,917 | 2% | `"Remote"`, `"North America"`, `"Brazil"` |

- **Multi-country records are rare:** **98.6% of records have exactly 1 Tier-4 country** in the field; 1.2% have 2 (cross-border roles); 0.2% have 3+. The 1/n weighting in the per-country distribution is mathematically correct but practically invisible.
- **`"Remote"` is a real tag** (194 occurrences). It coexists with one or more Tier-4 countries on the same record — `searchable_locations` does not encode "remote-only"; that's `work_mode`'s job.
- **Non-Europe leakage** (≈1,600 entries) appears on Tier-4-tagged records — global MNC postings where one role can be filled in Berlin OR Austin. Filter scope still includes them correctly because they have a Tier-4 country *in addition to* the non-EU tag.
- **The `"Europe"` meta-tag is on ≈91% of records** (already noted in §10). Records *missing* it might cluster usefully — worth a check during Phase 5 dedup.

### Implications for filter UX (forward-looking; not Phase 1 deliverables)

These are observations from the Phase 1 data that constrain the future app build, not principles or commitments. Captured here so they aren't lost when the analysis pass concludes.

1. **Default the language filter to include English**, opt-out rather than opt-in. ~30% of jobs are in English regardless of country, and the `mid_senior+` slice is majority English. An opt-in design hides the most-common case.
2. **Show live language mix on every result page.** A one-line banner ("Of the 4,231 jobs matching your filters, 67% are English / 24% German / 9% French") makes the country-vs-language distinction concrete and self-explanatory, satisfying [design-principles.md §3 (trust the candidate's judgment) and §13 (surface uncertainty honestly)](design-principles.md). Cheapest, highest-value diagnostic.
3. **Counterfactual filter-chip hints** ("Removing French would unlock 1,233 jobs in Belgium") for the case where a language filter is the *limiter*. Limit to ≥10%-unlock cases to avoid hint-overload.
4. **A pre-filter geo-language overview** — the discovery artifact that surfaces the Class-2 regimes (Portugal-as-English, Nordic-as-English) for a candidate who hasn't yet touched a filter. Targets the first-time-user / onboarding moment.
5. **Country and language filters are independent dimensions, not substitutes.** Per-country language mix in this corpus rules out any UX that treats one as an inference for the other.

These five points should anchor the eventual filter-screen mockups; per [design-principles.md §1 (threshold over binary) and §11 (relevance > volume)](design-principles.md), they bias toward composability and toward unlocking relevance the candidate would otherwise miss.

### v2 rubric reframe — `requires_languages` as a set, not a binary

The original Phase 1 hand-classification rubric labelled each borderline case as `primary_only` / `multilingual` / `uncertain` — a *linguistic* question (does the document contain content in multiple languages?). Mid-Phase-1 the rubric was reframed to a **candidate-utility set-valued label** per case: `requires_languages: list[str]` — the set of languages the job *requires from the candidate*. This is the architecturally clean shape because:

- It generalises across all candidate language profiles. The candidate-side check resolves as `requires_languages(job) ⊆ candidate.speaks` — a set operation. No language is privileged at the architecture level (per [design-principles.md §7 (persona-agnostic design)](design-principles.md)).
- It composes naturally with the keyword pass: `requires_languages = {primary_lang} ∪ {languages with explicit textual requirements}`.
- The `multilingual` linguistic flag turns out to be largely redundant when `primary_lang ≠ en`: a JD written in CS almost certainly requires CS, so the primary-detection signal alone covers that case. The keyword pass is what catches the *interesting* cases (e.g. CZ JD that explicitly demands EN, or DE JD demanding FR — see Cases 4, 5, 7, 9, 19, 27 in [investigation/lang_phase1_borderline.md](investigation/lang_phase1_borderline.md)).

The 30 hand-labelled borderline cases (sampled across 4 strata) in [investigation/lang_phase1_borderline.md](investigation/lang_phase1_borderline.md) are now labelled with this v2 rubric. Final distribution: 8 `['de']` / 4 `['en']` / 4 `['de','en']` / 2 `['fr']` / 2 `['es']` / 2 `['el']` / 1 each `['cs','en']` / `['nl','en']` / `['fr','en']` / 7 `['uncertain']`. Provenance: AI first-pass labels by Claude Opus 4.7, user spot-check + corrections (Cases 4, 5, 7, 9, 19, 27 received `+en` from explicit keyword evidence or rule-3 senior-MNC reasoning).

### Detector architecture and calibration outcome

A deterministic Python detector ([pipeline/lang_detect.py](../pipeline/lang_detect.py)) produces `requires_languages` per job. Three signals were prototyped; only two survived calibration:

- **Primary-language detection** (kept) — runs `langdetect` over the full rendered text, returns the dominant language. Always contributes `{primary_lang}` to the result.
- **Keyword pass with modifier-aware suppression** (kept) — searches the full text for any of 413 LANGUAGE_NAMES regex patterns spanning 21 EU/EEA/CH/UK official languages, with proximity-based suppression (±80 chars) by 266 NICE_TO_HAVE_MODIFIERS_BY_SOURCE patterns. Vocabulary cross-reviewed by ChatGPT and Gemini — load-bearing additions integrated (Slovenian -ščina noun forms, Estonian compound forms, Scandinavian "merit not krav" idioms, Greek/Bulgarian patterns with `\b` word boundaries to suppress in-word matches like `δανικ` matching inside `ιδανικά`).
- **Paragraph-level language detection** (built but DISABLED in v1) — splits text on paragraph boundaries, runs `langdetect` per paragraph, aggregates "any language present in ≥N paragraphs covering ≥X% of chars." Disabled because it over-fires on EN corporate-boilerplate trailers (the global "About Us / Apply for this job / Diversity statement" sections endemic in European JDs). Empirical evidence in [investigation/lang_phase1_paragraph_compare.md](investigation/lang_phase1_paragraph_compare.md): on a 708-record stratified sample, paragraph-on changed 78 records vs paragraph-off; **77 of 78 (98.7%) were spurious `+en` adds**. Greek JDs were 72% over-flagged, Bulgarian 80%, Norwegian 41%. The architecture supports re-enabling per-call via kwargs.

A subtle vocabulary insight from the cross-LLM review, documented permanently in `pipeline/lang_vocabulary.py` as `DO_NOT_ADD_STANDALONE_QUANTIFIER_SUPPRESSORS`: bare quantifier patterns like "basic English" / "Grundkenntnisse" / "nivel básico" *look* like nice-to-have suppressors but actually mean *language X required at low CEFR level* — a real requirement, not optionality. They are deliberately NOT in the suppression tables; the doc lists them with reasoning to prevent future regressions.

**Validation result against the 30 v2 hand-labels** (see [investigation/lang_phase1_validation.md](investigation/lang_phase1_validation.md)):

| Metric | Value |
| --- | --- |
| Overall precision | **100.0%** (target: ≥95%) ✅ |
| Overall recall | **97.2%** |
| Exact-match cases | **29 / 30** |
| False positives | 0 |
| False negatives | 1 — Case 27 (Kyndryl) where `+en` was inferred via rule-3 senior-MNC reasoning, no explicit JD textual evidence |

The single FN is the limit of pure-text-derived signal: the JD doesn't say "English required" anywhere, so the deterministic detector cannot infer it. Per [design-principles.md §4 (don't be stricter than the source)](design-principles.md), under-ticking is preferable to over-ticking; the candidate retains agency to add EN to their profile per §3.

### Full-corpus `requires_languages` distribution

The calibrated detector applied across all 22,503 records ([investigation/lang_phase1_apply.md](investigation/lang_phase1_apply.md), 296s wall-clock at 76 records/sec):

| Bucket | Records | % |
| --- | --- | --- |
| Monolingual (single language required) | 15,734 | 69.92% |
| Bilingual / multilingual (2+ languages) | 6,283 | 27.92% |
| Uncertain (incl. polluted/empty/error) | 486 | 2.16% |

Top 10 `requires_languages` sets: `de` (41.3%), `en` (18.8%), `de+en` (14.1%), `fr` (4.5%), `en+fr` (3.7%), `uncertain` (2.2%), `en+es` (1.8%), `nl` (1.4%), `en+pl` (1.1%), `en+nl` (1.0%). 138 distinct sets total; 116 of them bilingual.

The `de+en` slice — 3,177 records, 14% of the corpus — is the clearest empirical signal: every one of those records had explicit `Englisch` (or equivalent) textually present in the JD, NOT suppressed by `wünschenswert` / `vorteilhaft` / `idealerweise`. These are jobs where a German+English-fluent candidate sees them and a German-only candidate doesn't.

### Calibrated filter language list

The `requires_languages` distribution drives the canonical filter dropdown content (full reference: [reference/languages.md](reference/languages.md), analysis: [investigation/lang_phase1_filter_list.md](investigation/lang_phase1_filter_list.md)):

- **19 default-visible languages**: official EU/EEA/CH/UK languages with ≥10 records-as-required. In frequency order: de (12,899) en (10,393) fr (2,097) es (767) nl (638) it (472) pl (431) hu (281) cs (223) ro (179) pt (151) fi (118) sv (95) el (72) sk (54) da (37) no (33) bg (24) hr (19).
- **8 show-all-tail entries**: `sl` and `et` (below threshold), plus `ga`, `is`, `lt`, `lv`, `mt`, `rm` (zero corpus presence — surfaced via toggle for niche speakers).
- **2 excluded**: `ru` and `uk` (single-record mis-detections per §13's outlier list).

Per-language counts run higher than the §13 primary-language histogram because bilingual jobs are counted for *every* required language: `en` is required by 10,393 records vs 6,410 primary-detected as `en` — the difference is exactly the corpus-wide bilingual `de+en` / `fr+en` / etc. populations.

### Phase 1 closing notes

- **Detector is production-shaped**: zero LLM calls at runtime, zero API dependencies. ~76 records/sec on M2 Pro for the full pipeline (rendering + primary-detection + keyword pass with proximity check across 413 patterns).
- **Two real bugs caught during validation, both fixed**: (a) Czech noun-stem `\banglič\w*\b` was missing — only adjective stem `\banglick\w*\b` was present, so "angličtina" / "angličtiny" wasn't matching; surfaced by Case 5 falling under recall target. (b) 48 Greek/Bulgarian patterns lacked `\b` word boundaries, causing the Greek `δανικ\w*` (Danish) to match inside `ιδανικά` ("ideally"); surfaced by the paragraph-comparison report. Both fixed; validation re-ran clean at 100% precision.
- **Out of scope for v1, captured for later**: paragraph-level multi-signal detection at thresholds we couldn't calibrate from the 30 hand-labels; long-tail-language vocabulary expansion (sv/da/no/fi/sl/hr/bg/et) where confidence tier remains LOW; and the rule-3 "senior MNC + substantive non-boilerplate non-primary-lang content" inference that costs us Case 27 — could be revisited if a future Ollama-assisted pass adds value beyond the deterministic baseline.

## 14. Location data: geo coverage, city distribution, and city-filter mechanics

Per §2.5, the listing-API filter is country-level only — `searchable_locations` silently no-ops on cities. The Getro UI nonetheless exposes a city-level typeahead. This section reverse-engineers the mechanism and inventories what city-level signals the indexed corpus actually contains, which constrains both the v1 city-filter design and any future radius-search feature.

### Geo coverage in the corpus

- `location_details[].point` (WKT `"POINT (lon lat)"`) is populated on **23,654 / 23,656 records (99.99%)** in the Tier-4 listing corpus. Real lat-lon, ready for radius queries.
- `location_details[].name` is populated on the same records and follows the `"City, Country"` (or `"Region, Country"`) shape. `area_type` is **NOT** a clean binary — earlier wording suggested `{"locality", "regional", ...}`, but [audit check 13](investigation/data_claims_audit.md) found **12 distinct values** at corpus scale: `locality` (21,742), `administrative_area_level_1` (3,603), `country` (3,106), `administrative_area_level_2` (475), `sublocality_level_1` (331), `global` (205), `administrative_area_level_3` (126), `neighborhood` (51), `sublocality_level_2` (37), `political` (13), `postal_town` (12), `continent` (10). V1 typeahead / radius-slider design must handle this 12-value enum — see [v1-design-log T18](v1-design-log.md#t18--locationtype-design-pass) for the full design pass.
- Cardinality: **88.6% of records have exactly 1 city-shaped entry** in `location_details`; 5.7% have 2; the long tail extends to 66 (one MNC posting tagged with most of its global footprint). City-level analysis is monosingular for the vast majority of jobs.

### Top cities by frequency (Tier-4 corpus)

| Rank | City | Records |
| --- | --- | --- |
| 1 | Berlin, Germany | 1,208 |
| 2 | Munich, Germany | 715 |
| 3 | North Rhine-Westphalia, Germany | 711 (region!) |
| 4 | Hamburg, Germany | 556 |
| 5 | Barcelona, Spain | 440 |
| 6 | Weissenburg in Bayern, Germany | 423 |
| 7 | Madrid, Spain | 354 |
| 8 | Toulouse, France | 311 |
| 9 | London, UK | 306 |
| 10 | Amsterdam, Netherlands | 293 |
| 11–25 | Düsseldorf, Lower Saxony, Budapest, Delaware (USA), Bremen, Warsaw, Paris, Stuttgart, Lisbon, Brunswick, Bucharest, Hanover, Baden-Württemberg, Getafe (Madrid), Frankfurt | 173–286 |

Two notes for filter design: (a) **regions leak into the city list** because they share the comma-delimited shape — North Rhine-Westphalia, Lower Saxony, Baden-Württemberg all rank in the top 25; (b) **a US state (Delaware) appears at #14** with 275 records, confirming the partner-feed pattern from §10 — those records also have a Tier-4 country tag.

### Reverse-engineering the Getro city filter

A live Getro UI screenshot (Berlin, Germany) showed the result count **1,228 jobs**. Our Tier-4 corpus has **1,208 records** with `location_details.name = "Berlin, Germany"`. Delta = 20 (≈1.6%, within board-growth tolerance since our crawl).

The near-equal counts strongly suggest Getro's city typeahead resolves the chip to a **string-match on `location_details.name`**, not the `searchable_locations` filter (which silently no-ops on cities, so wouldn't reduce 13.7k Germany jobs to 1,228 anyway). The matching mechanism for our app is the same field; we own the corpus locally so we can use any combination of `location_details.name` and `location_details.point`.

### Drawbacks of the typeahead-only approach

1. **No spatial awareness.** "Munich" doesn't surface Augsburg / Ingolstadt / Nuremberg. The candidate has to know each city name.
2. **Region pollution.** Regions ride the same `City, Country`-shaped channel as cities; a candidate filtering by "Düsseldorf" might pick "North Rhine-Westphalia" by accident and get a much wider net.
3. **No discovery affordance.** Cities with low job counts hide until the candidate types the right prefix. There's no "popular cities in Germany" browse mode.
4. **One-place-at-a-time chips.** Multi-city OR ("Berlin OR Hamburg") is a multi-step interaction, not a primary affordance.
5. **No proximity ranking inside results.** After picking "Berlin" the result list has no sub-city geographic ordering.

### App-build implications (forward-looking; not Phase 1 deliverables)

Captured here for the future filter-screen build. Each leverages a signal already present in the indexed corpus.

1. **Keep the typeahead as the floor.** It's the discovery affordance for "I know where I want to be" — the most common case.
2. **Disambiguate cities from regions in the typeahead** using `area_type`. Two zones (cities first, regions second) or hide regions entirely behind a "show regions" toggle.
3. **"Popular cities in [country]" panel** powered by `location_details.name` frequencies. One-click filters for the top-N cities of the selected country. Solves the discovery gap.
4. **Radius search via `location_details.point`** (v2). 100% coverage means "within 50 km of point X" is a one-liner. Unlocks "near Munich" without naming each suburb.
5. **Multi-city composite filter** (v2). Trivial client-side once the indexed corpus is loaded.
6. **Map-mode** (more ambitious). Optional v3 affordance.

These five points compose with the §13 language-filter implications: location and language are independent dimensions and the v1 filter UX should treat them as such, with both filters surfacing live result-set diagnostics rather than relying on the candidate to combine them by hand.

### V1 area_type design — settled (2026-05-08)

The 2026-05-08 [data-claims audit](investigation/data_claims_audit.md) check 13 falsified an earlier framing in this section ("`area_type` ∈ {`locality`, `regional`}"): **`area_type` actually has 12 distinct values at corpus scale** — see [data-fields.md `location_details` row](reference/data-fields.md) for the full enum + counts. This drove a [T18 design pass](v1-design-log.md#t18--locationtype-design-pass) ([analyst report](investigation/area_type_design_pass.md), 2026-05-08) that locked in the V1 location-filter behavior:

- **Primary "Cities" typeahead** = `locality + postal_town` (covers 85.14%; 2,340 distinct names). Adding `country/continent/global/political` would gain 0.5pp coverage for high UX cost.
- **Secondary "Regions" tab** = `administrative_area_level_1 + administrative_area_level_2` (separate UI surface, never mixed into Cities).
- **Radius slider** is enabled only for `locality + postal_town + sublocality_* + neighborhood` picks. Disabled for everything else — the country centroid is 6 km from Madrid but 508 km from Barcelona, making "within 50 km of Spain" mathematically incoherent.
- **No same-name disambiguation UI needed**: only 0.72% of distinct names collide across area_types, and 19 of 20 collisions are the same place tagged at multiple scales.
- **The 14.9% no-locality records**: hidden from city-radius queries (don't fake precision the data doesn't have); surfaced through region/country queries via their highest-precision-available area_type.
- **Result-card chip priority**: `locality > postal_town > sublocality_* > neighborhood > admin_3 > admin_2 > admin_1 > country > continent > global > political`. 91.3% of multi-type records resolve to a city-shaped chip; 30-record hand-validation: 93.3% pass+borderline.

**Two known limitations surfaced and tracked separately**:

1. **The "Lyon problem"** (~15% of records): some records have city info in the title that's lost from `location_details` entirely (e.g., "Alternance — LYON" tagged only `country=France`). Title-derived city extraction is V2 candy; V1 ships with this gap documented.
2. **Non-Tier-4 contamination in `location_details`** (~6.7% of multi-type records): some Tier-4 records carry US-state-level entries (e.g., a CZ Foot Locker job's only locality is `Republic, PA, USA`). Tracked at [#39](https://github.com/Ubeydu/imaginejobs/issues/39); blocks #30.

The settle replaces app-build-implication item 2 above (which was the pre-audit framing).

## 15. Years-of-experience extraction calibration

Phase 2 ([analysis-plan.md](analysis-plan.md#phase-2--years-of-experience-extraction)) built a deterministic, multilingual extractor for the years-of-experience requirement stated in JD descriptions. The extractor outputs a per-record `{min, max, role_specific, lang_used, all_matches}` shape that drives the future "≤N years experience" filter. It is purely regex+rule based — no LLM at runtime — and runs the full 22.5k corpus in ~7 seconds.

### Vocabulary architecture

A per-language phrasebook ([pipeline/years_vocabulary.py](../pipeline/years_vocabulary.py)) covers 11 languages: `en`, `de`, `fr`, `es`, `it`, `nl`, `pl`, `cs`, `hu`, `pt`, `ro` (covers 21,972 of 22,503 records = 97.6% of the corpus). Each language entry holds:

- **year_pattern** — captures `X years` / `X+ years` / `X-Y years` / language-specific noun forms (`Jahre`/`jährig`, `ans/années`, `años`, `anni`, `jaar`, `lat/letni`, `let`, `év/éves`, `anos`, `ani`).
- **umbrella_nouns** — generic experience tokens (`experience`, `Berufserfahrung`, `expérience`, etc.). Bidirectional check: scanned both before and after the year match (German routinely puts the noun before the number: "Berufserfahrung von mindestens 5 Jahren").
- **sub_preps** — domain prepositions that mark a year statement as scoped to a specific skill (`with X`, `in X`, `mit X`, `avec X`).
- **split_connectors** — explicit umbrella/sub splitters (`including`, `of which`, `davon`, `darunter`, `dont`, `de los cuales`, `di cui`, `waarvan`, `dintre care`, etc.).
- **required_markers / preferred_markers** — modality vocabulary. Required wins by default when both are absent, since unqualified year statements in JDs are HR-default-required.
- **internship_markers** — drop signals (`internship`, `Praktikum`, `Werkstudent`, `stage`, `becari`, `gyakornok`, etc.).
- **exclude_markers** — phrase-specific suppressors for four false-positive families: age requirements ("18 years old", "Mindestalter 18 Jahre"), training-program duration ("3-jähriges Studium", "durée de 3 ans"), company-tenure boasts ("we've been growing for 90 years", "wir sind seit 50 Jahren"), and benefits/cadence ("every 2 years", "alle X Jahre", vesting/sabbatical/warranty). Bare nouns like `Studium`/`Ausbildung`/`Dauer` are deliberately NOT in the suppressor list (they over-fire on legit "vergleichbare Ausbildung mit 5 Jahren Berufserfahrung" patterns); only phrase-shapes that uniquely indicate the false-positive families.

### Aggregation rule (calibrated against borderline labels)

For records with multiple year-matches in the description, the binding signal is **`max` over `value_lo` across all `required` matches** (regardless of umbrella vs sub classification). Reasoning: HR JDs that list multiple year-statements stack them as AND-requirements (the candidate must clear all stated bars), so the binding floor is the highest one. Taking `min` (initial v1 implementation) was strictly looser than the source — design-principles §4 ("don't be stricter than the source") cuts both ways: it also means don't be looser. Calibration evidence: borderline Cases 21, 22, 23, 26, 29, 30 — all multi-match records where the `max` rule gives the right answer and the `min` rule gives a too-low value.

`role_specific` is informational only — `True` iff the binding match was sub-classified rather than umbrella. Does not change `min`/`max`.

### Multi-signal reconciliation

Per design-principles §5, listing-API fields combine with description-derived signals via explicit rules:

- **Internship override**: when `seniority == "internship"` from the listing API, `min` is forced to `null` regardless of what the description-text extractor returned. The in-text `internship_markers` only catch tokens within ±60 chars of the year-match, so they miss apprenticeship-duration-mentions ("3-jähriges Studium") that often appear far from the year statement; the listing-side seniority is the more reliable internship signal at the apply step. Affected ~5,200 records (the entire `seniority=internship` slice).
- **Other seniority enums** are kept as **independent** signals, not merged into the years extractor. The future filter UI composes them via `years ≤ N AND seniority IN {…}`. Years measures "how long has the candidate done this kind of work?"; seniority enum measures "what level does the role sit at?" — they correlate but are not the same axis.

### Calibration history — v1 (30 cases) → v2 (100 cases)

The v1 calibration ([investigation/years_phase2_borderline.md](investigation/years_phase2_borderline.md), 30 cases stratified 10/10/10) reported **28/30 exact match, 88.9% precision (n=18 non-null extractions), 94.1% recall (n=17 non-null labels)**. Both Phase-2 success bars (≥85% precision / ≥60% recall) cleared on paper. The numbers turned out to be a **small-sample illusion**: with only 18 non-null extractions, each disagreement moved the precision number by ~5.5 points, and the per-language slice was ≤4 cases per language (cs n=1).

The v2 calibration ([investigation/years_phase2_borderline_v2.md](investigation/years_phase2_borderline_v2.md), 100 cases — 12 EN + 88 non-EN across 10 languages with a machine-translation block per non-EN case for labelling support) widened the net to 63 non-null extractions and 52 non-null labels. The expanded sample surfaced failure modes the v1 sample never sampled. Validation harness now reports headline ratios with 95% Wilson confidence intervals ([investigation/years_phase2_validation.md](investigation/years_phase2_validation.md), via `pipeline/years_phase2_validate.py`):

| Metric | v1 (n=30) | v2 baseline (n=100) | v2 post-cleanup | v2 post-relabel (#10) | Phase-2 target |
| --- | --- | --- | --- | --- | --- |
| Exact match (min AND max) | 28 / 30 = 93.3% | 76 / 100 = 76.0% (95% CI: 66.8–83.3%) | 89 / 100 = 89.0% (95% CI: 81.4–93.7%) | **96 / 100 = 96.0%** (95% CI: 90.2–98.4%) | — |
| Precision (min) | 88.9% (16/18) | 66.7% (42/63 ext., 95% CI: 54.4–77.1%) | 87.0% (47/54 ext., 95% CI: 75.6–93.6%) | **100.0%** (54/54 ext., 95% CI: 93.4–100.0%) | ≥85% ✅ |
| Recall (min) | 94.1% (16/17) | 80.8% (42/52 labels, 95% CI: 68.1–89.2%) | 92.2% (47/51 labels, 95% CI: 81.5–96.9%) | **93.1%** (54/58 labels, 95% CI: 83.6–97.3%) | ≥60% ✅ |

**v2 baseline finding (pre-cleanup): precision 66.7% — well below the 85% bar with the CI upper bound (77.1%) still under target.** Per-stratum at baseline: `explicit_single` precision 70.6% (95% CI 53.8–83.2%); `multiple` 62.1% (44.0–77.3%); `none` recall 0% out of 0 expected non-nulls but 3 false positives among 33 cases.

The shape of the failures was **systematic, not noisy**: 24 baseline disagreements clustered into a small number of named patterns, several template-amplified across single recruiters' JD families. The cleanup pass on `feature/phase-2-cleanup` (PR #9-followup) addressed the dominant patterns and lifted precision from 66.7% to 87.0% (point estimate; 95% CI lower bound 75.6%) and recall from 80.8% to 92.2%. The follow-up pass on `feature/phase-2-cleanup-followup` (#10) then triaged 7 originally-unlabelled v2 cases (63–69, NL/PL multi-match cluster) — all extractor outputs were already correct; relabelling alone lifted precision to **100.0%** (95% CI lower bound 93.4%) and exact match to 96/100. **Phase 2 success bars now cleared decisively (precision CI lower bound well above 85%).** Pattern-by-pattern shipped status is in the "Cleanup status" subsection below; the 4 remaining v2 disagreements are all recall-side patterns (P6/P8/P9/CS-Case-82) which are not load-bearing for the precision bar and are deferred unless a future phase needs the recall lift.

### v2 pattern catalog — failure modes surfaced during calibration

Patterns are graded by frequency in the v2 sample. Detailed write-ups (regex evidence, fix candidates, full-text excerpts) live in the "Running observations" section of [investigation/years_phase2_borderline_v2.md](investigation/years_phase2_borderline_v2.md) under each P-number. The instance counts below are **disagreement-causing instances** unless tagged "latent".

#### N ≥ 3 — formal pattern, fix-driven cleanup

- **P14 — multilingual company-tenure boast (precision bug, 7 instances)**. Recruitment templates lead with "we've been around for N years" boasts that the extractor takes as a years-of-experience requirement. v1 caught the CS variant (`už více než N let`, 1 instance); v2 confirms the pattern is multilingual and **template-amplified** at two recruiters: E.ON Czech (Cases 81, 82, 83, 84 — `už více než 20 let` → extracted=20 over real 5-6) and Bosch Hungary Miskolc (Cases 89, 90 — `több mint 20 éves múlttal` → extracted=20 over real 5 / 1-2). One additional CS variant at DHL Pohořelice (Case 78 — `již déle než 25 let`). **Highest-impact single fix**: a multilingual `exclude_markers` patch covering CS, HU, plus prophylactic ES/IT/NL/PL patterns lifts an estimated 50–100+ records out of the FP bucket once template-amplification is accounted for at corpus scale. EN/FR/DE patterns of this shape are already in the suppressor table.
- **P5 — FR `dans l'idéal` preferred-marker missing (precision bug, 3 instances cumulative across v1+v2)**. The French noun-phrase `dans l'idéal` ("in the ideal" / ideally) is a preferred-marker that the FR vocab doesn't catch — only the adverb `idéalement` is in `preferred_markers`. v1 Case 7 + v2 Cases 25, 27 are all the same Allianz "Conseiller Gestion de Patrimoine" template repeated across French cities. Fix: add `\bdans\s+l['']idéal\b` to FR `preferred_markers`. One-line change resolves the entire Allianz-Patrimoine-FR family.

#### N = 1–2 — single/double-instance patterns, queued for the cleanup pass

- **P11 — Maximum/upper-bound semantics inverted (precision bug, 1 instance, HIGH PRIORITY)**. JDs that CAP rather than FLOOR experience: "Maximaal 3 jaar" / "Maximum 5 years" / "Massimo 3 anni" / "Maksymalnie N lat". The number is a CEILING (employer wants junior candidates) — opposite of the extractor's minimum-floor schema. Single confirmed instance (Case 57, NL, DHL Transportplanner Tiel — extractor min=3 / null vs expected min=0 / max=3) but the pattern **inverts the candidate filter on these JDs** (under-qualified excluded, over-qualified included — exactly backwards). Likely common in junior/entry-level JDs across all languages; under-sampled in v2 by chance. Fix: detect `\b(?:Maximum|Max|Maximaal|Maximal|Massimo|Máximo|Maksymalnie)\s+\d+\s+(year-noun)\b` BEFORE classification; flip semantics to set `value_lo=0, value_hi=N`, or add a `kind=upper_bound` aggregator path. Promote despite N=1 because of severity.
- **P2 — education-duration / training-duration FP (precision bug, 1 active + 1 latent)**. "X years of higher education" / "X-jähriges Studium" / "X-jährige Berufsausbildung" matched as years-of-experience. Active disagreement at Case 23 (de, Bosch Sicherheitstechniker, "mindestens 3-jährige Berufsausbildung... mindestens 2-jährige Fachausbildung" → extracted=3, expected=null). Sub-issue: DE compound nouns like `Berufsausbildung`/`Fachausbildung` contain "Ausbildung" without a leading word boundary; current `\b(?:...|Ausbildung|...)` exclude pattern doesn't fire. Fix: switch to suffix-tolerant `\b\w*(?:Studium|Ausbildung|Lehre|Programm)\w*\b`. Latent at Case 11 (saved by max-rule coincidence).
- **P6 — whitespace-stripped year format (recall gap, 1 instance)**. "encadrement d'équipe de 2/3ans" — digit abuts the year-noun (typo or HTML-rendering artifact). FR regex requires `\s+`. Fix: relax to `\s*` or accept slash/punct as separator (`(?:\s+|/|-)`). Single FR instance (Case 32, DHL Chef d'équipe, expected min=2/max=3 missed).
- **P8 — written-out numerals (recall gap, 1 instance, multilingual)**. "Al menos un año" / "una experiencia" — small numbers spelled out as words. v2 caught one ES instance at Foot Locker Jefe de Turno (Case 41, expected=1 missed). Fix: pre-process common written-out numerals 1–9 per language before regex (`s/\bun\s+año\b/1 año/`). Likely template-amplified across the Foot Locker ES/IT family.
- **P9 — implicit-unit shortcut (recall gap, 1 instance)**. "+10 liderando proyectos" — Spanish HR shorthand omitting the unit word `años`. Single ES instance at Kyndryl (Case 42, expected=10 missed). Fix: detect `+\d+` near experience-context words within ±15 chars (heuristic; some FP risk from version numbers / salary).
- **P13 — future-time-horizon FP (precision bug, 1 instance, multilingual)**. "V horizontu 2 let se můžete zapojit do projektů" — the 2 years is a *post-hire timeline*, not a requirement. Single CS instance at Linde/Kion (Case 77, extractor=2 over expected=null). Fix: detect horizon-phrase prefixes (`horizon` / `horizont` / similar) within ±25 chars before the year-match.
- **P16 — PT `(preferencial)` preferred-marker missing (precision bug, 1 instance)**. Same shape as P5 (per-language preferred-marker variant). PT `preferred_markers` catches `\bpreferid\w*\b` but NOT `preferencial` / `preferenciais` (different stem). Single PT instance at Allianz Portugal (Case 93, expected=null over extractor=4). Fix: add `\bpreferenci\w*\b` to PT `preferred_markers`.
- **P1 — months-instead-of-years (recall floor, 1 EN + 1 RO latent)**. "6 - 9 months of retail experience" (Case 6, EN). Schema is integer years; sub-year requirements collapse to an effective zero floor on the candidate filter, so calibration impact is mild. RO Case 100 ("Peste 1 lună de lucru") is harmless (regex requires `ani`).
- **P3 — cookie/privacy boilerplate JDs (data quality, 1 instance)**. Description field captured cookie-notice text instead of job content (Case 18, de, Nagel Logistik). Same family as the Bertelsmann-stub pattern in §9 but with different residue. Rendered length is non-zero so §11's `polluted` flag doesn't trigger.
- **Title→seniority enum mismatch (data quality, 2 instances)**. Listings tagged with non-internship seniority but the title contains "Stage" / "Estágio" / similar (Cases 60, 95). The internship-override doesn't fire on the listing seniority. Fix candidates: extend the override to also check the title field for internship keywords across languages, or add per-language exclude_markers for "duração de N anos" / "Période de N ans" program-duration patterns.

#### Latent (no current disagreement, but pattern visible in v2)

- **P4 — vague non-numeric experience qualifiers (recall floor, 9+ instances, schema-bound)**. "Langjährige Erfahrung", "mehrjährige Erfahrung", "expérience similaire / réussie", "Esperienza comprovata", "Ervaring binnen HR", "Doświadczenie w pracy", etc. Most-recurring pattern across the v2 sample. Schema is integer years; vague qualifiers can't be expressed numerically — **fundamentally schema-bound, not a fixable extractor bug**. Could be addressed at the filter UI layer (separate "vague experience" tag per record). Not in scope for Phase 2.
- **P7 — FR `durée de N à M ans` exclude doesn't catch ranges (precision risk, 3 instances all internship-overridden)**. Apprenticeship-program-duration phrasings at Daimler/Airbus. Currently harmless because seniority=internship forces null. Would surface as FPs if the same construction appeared in non-internship JDs. Fix: extend FR `durée` exclude pattern to range form, plus add `|ou` to FR year_pattern range alternation.
- **P10 — modality crossover when adjacent year-statements have different modalities (precision risk, 1 latent)**. "Experiencia 2 años (Deseable) Experiencia 3 años (Esencial)" — naive ±80-char proximity tags both with whichever marker is closer in the global window. Currently saved by max-rule. Fix: tighten post-match preferred-marker window (~25 chars).
- **P12 — split-connector lookback too narrow (precision risk, 1 latent)**. SPLIT_LOOKBACK=20 chars doesn't reach back through "(di cui preferibilmente 2 anni" prefix. Currently saved by max-rule + preferred drop. Fix: extend lookback to ~35–40 chars.
- **P15 — benefits/anniversary-cadence FPs (precision risk, 2 PL latent + 1 CS latent)**. "Pracowniczego Programu Emerytalnego (po 2 latach pracy)" (PL), "Odměna po odpracovaném 1., 2. a 5. roce" (CS). Year-tenure-based BENEFITS read as year requirements. Currently latent (max-rule rescue, or CS regex doesn't yet match `roce` locative form). Fix: per-language exclude_markers for "po N latach pracy" / "after N years of service" / "nach N Jahren Betriebszugehörigkeit" patterns.

#### Unannotated cluster (post-hoc) — RESOLVED in #10

Cases 63–69 (4 NL `multiple` + 3 PL `explicit_single`) appeared as harness-disagreements at v2 baseline but were never actually hand-labelled — `expected_min` / `expected_max` / `notes` fields were all left blank. Per the labelling rubric, blank = `null` only when "JD states no years", but in these 7 cases the JDs all stated explicit numeric years (NL Rheinmetall Project Controller "minimaal 3 jaar"; NL Daimler Truck Manager BusStore "Minimaal 5 jaar"; NL Daimler Truck C&B Manager "Minimaal 3 jaar"; NL Kyndryl Senior Netwerk Engineer "Meer dan 8 jaar / Meer dan 6 jaar"; PL Deutsche Post Sr Specjalista ds. Celnych "min. 3 lat"; PL Foot Locker Sprzedawca x2 "0-3 lata" range). All 7 extractor outputs were already correct; the cleanup follow-up filled in the labels (commit on `feature/phase-2-cleanup-followup`), flipping all 7 disagreements to agreements.

### Cleanup status (post-`feature/phase-2-cleanup` branch)

Cumulative deltas across the four commits on the cleanup branch:

| Step | Δ exact | Δ precision | Δ recall |
| --- | --- | --- | --- |
| v2 baseline | 76/100 | 66.7% | 80.8% |
| + P11 (upper-bound semantics) | +1 → 77 | +1.0pp → 67.7% | +1.6pp → 82.4% |
| + P14 (multilingual company-tenure) | +6 → 83 | +10.6pp → 78.3% | +9.8pp → 92.2% |
| + Modality classifier refactor (subsumes P5, P10, P16) | +3 → 86 | +4.2pp → 82.5% | unchanged |
| + P2 (DE compound) + P13 (CS horizon) + title→internship override | +3 → 89 | +4.5pp → 87.0% | unchanged |
| + Cases 63–69 relabel (#10 follow-up; pure label fix, no code change) | +7 → 96 | +13.0pp → 100.0% | +0.9pp → 93.1% |

Patterns from the v2 catalog, by status:

#### Shipped (precision-bar gating)

- **P14 — multilingual company-tenure boast (CS+HU)**: `(už/již) déle/více/méně než N let` for CS, `több mint N éves múlt(tal)` for HU added to `exclude_markers`. 6 of 7 v2 cases flipped (Cases 78, 81, 83, 84, 89, 90); Case 82 surfaces a separate modifier-proximity issue (deferred). **Highest single-fix precision lift in the cleanup pass (+10.6pp).**
- **P11 — upper-bound / `Maximum N` semantics**: new per-language `upper_bound_markers` vocab + `UPPER_BOUND_LOOKBEHIND=25` constant + aggregator split (`floors` / `ceilings`). Ceiling-only matches return `min=null, max=N` per design-principles §4 ("don't be stricter than the source"). 45 corpus-wide records flipped to ceiling-classified; v2 Case 57 fixed.
- **Modality classifier refactor (subsumes P5, P10, P16, partial CS modifier-proximity)**: replaced the binary "global flags within ±80-char window" rule with position-aware classifier — three rules in priority order (parenthesized post-window qualifier > nearest-marker proximity > pref-then-req chain-scope with sentence-boundary check). Per-match modality is now structurally well-defined; multi-match modality crossover impossible by construction. v2 Cases 25, 27, 93 fixed. Sentence-boundary check (`[.;\n•·]` between pref and req) added after Case 9 EN regression in first-pass validation.
- **P2 — DE compound-noun suffix-tolerant exclude**: prepended `\w*` to noun list in DE training-duration exclude pattern; now catches `Berufsausbildung`, `Fachausbildung`, `Hochschulstudium` etc. v2 Case 23 fixed.
- **P13 — CS horizon-phrase exclude**: `\bv\s+horizontu\s+\d+\s+let\b` added to CS `exclude_markers`. v2 Case 77 fixed. EN/DE/FR/IT/ES/HU horizon-phrase variants are NOT in the suppressor table — no v2 evidence; deferred.
- **Title→internship override**: new public helper `is_internship_title(title, primary_lang)` in `pipeline/years_extract.py` re-uses each language's `internship_markers`. `pipeline/years_phase2_scan.py` extended to fire the seniority-override when `title` matches the language's internship vocab even if `seniority` enum isn't `internship`. v2 Case 95 fixed (Bosch Portugal `Estágio...`); Case 60 NL `MBO Stage...` family also covered.

#### Deferred (post-cleanup follow-up)

- **CS modifier-proximity (Case 82)**: E.ON Lead Developer React Native — closest pref marker (`ideálně React Native`) is unrelated to the genuine `5+ let zkušeností` requirement, but no req competitor is present so the chain rule doesn't apply. Needs a sentence-scope refinement to the proximity classifier (each year-match should look for markers only within its own clause). Different structural fix from the modality refactor.
- **P6 (FR `2/3ans` whitespace), P8 (ES `un año`), P9 (ES `+10` implicit-unit)**: each is a recall-side fix (regex pre-processing or alt-separator support) that won't lift precision but would lift recall further. Lower priority because the precision target is met; carry regression risk that needs careful per-case validation.
- **P15 (benefits/anniversary cadence), P12 (split-connector lookback), P7 (FR `durée` range)**: latent patterns with no current disagreements (max-rule rescue or internship-override masks them). Low marginal value at point of fix.
- **Output-shape rename `role_specific` → `role_specific`** and **formal conflict-resolution table** (items 3 + 4 from the original #7 framing): plan-spec alignment, not extractor-correctness. Address when convenient.
- **EN/DE/FR/IT/ES horizon-phrase prophylactics**, **ES/IT/NL/PL company-tenure-boast prophylactics**: recommended in the original #7 priority list but NOT shipped — corpus evidence drives vocabulary additions per design-principles §13, and v2 didn't surface these at corpus scale yet.

After the #10 follow-up (relabel of Cases 63–69), the remaining 4 v2 disagreements are all recall-side patterns (P6 FR `2/3ans` whitespace, P8 ES `un año`, P9 ES `+10` implicit-unit, CS Case 82 modifier-proximity). The precision bar is decisively cleared at 100.0% / CI lower bound 93.4%, so these are no longer load-bearing — they would lift recall from 93.1% toward ~97% but carry per-fix regression risk. Deferred unless a future phase needs the recall lift.

### Full-corpus distribution (post-aggregation rule)

Per [investigation/years_phase2_scan.md](investigation/years_phase2_scan.md):

- Records with usable years-filter signal: **4,309 / 21,972 = 19.6%** of eligible records *(2026-04-28 baseline)*. Post-2026-05-09 refresh + #48: **17.6%** on the active 23,221-record corpus — a −2pp drift that #47 Task 3 traces to a single mechanism: Deutsche Post Postbote / Verkäufer templates (which rarely state years per the empirical observation below in "Why DE coverage is low") landed 2,940 records into the new slice, dragging the DE-language years-rate from ~5.6% to ~1% within that slice. Counterfactual decomposition + per-language and per-seniority cross-tabs at `research/recalibration_2026_05_09/years_delta_report.md`. No calibration weakness; the extractor is unchanged.
- Coverage by primary language: en 40.7%, de 4.2%, fr 27.8%, es 29.3%, it 58.4% (template-amplified), nl 30.7%, pl 30.3%, hu 36.7%, cs 16.0%, pt 30.0%, ro 23.5%.
- Min-years distribution peaks at 3 (1,040 records) and 5 (954); long tail capped at 25 by the hard upper bound.
- Cumulative interpretation: a candidate with 4 years of experience clears 63.1% of jobs that state years; a candidate with 5 years clears 81.4%.

### Why DE coverage is low (4.2%)

The German slice is the biggest outlier. Three contributing factors, all real:

1. **Internship volume**: ~5,228 of 11,703 DE records (45%) are `seniority=internship` and forced to `null` by the override.
2. **HR convention**: even senior German JDs lean on credentials (*"abgeschlossene Ausbildung als…"*) + seniority enum over explicit year statements. Phrases like "fundierte Berufserfahrung" / "mehrjährige Erfahrung" carry signal but no extractable number.
3. **Genuine "no signal" cases**: many template retail/logistics JDs (ALDI, Deutsche Post Postbote/Verkäufer) state no experience requirement at all. True negatives.

Implication for the future UI: the years filter will have low informational value on German JDs. The candidate should rely more on the seniority filter for the German slice. This is acceptable per design-principles §3 (trust the candidate's judgment) — the UI should surface the available-signal-density honestly, not pretend extraction is uniform across languages.

### Why IT coverage is high (58.4%)

Italian retail templates (Foot Locker "0-3 anni di esperienza al dettaglio") are repeated across many city listings; the per-language coverage number reflects template duplication as much as Italian HR convention. Phase 5 (content-hash dedup) will collapse the duplicates and re-state the per-language coverage on a deduped basis.

## 16. Job role taxonomy and classification

Phase 3 produced a function-style role taxonomy plus a two-layer classifier (heuristic + LLM) that emits a per-job `role_category` with explicit confidence. The phase reframed mid-flight from "high-precision binary filter" to "soft-signal tag" — the original 80% leaf-precision bar was set assuming binary use, which the seeker's actual workflow (multiple filters in sequence) doesn't require. Reframe captured in [analysis-plan.md §3 "Phase 3c reframe"](analysis-plan.md#phase-3--job-taxonomy--role-classification).

### Taxonomy structure

22 top-level categories × 82 leaves + 1 OTHER catch-all = 83 total leaves. Hand-curated, anchored against ESCO/ISCO-08 plus bottom-up clustering of the 23,653 stripped titles. Single source of truth at [reference/job-taxonomy.md](reference/job-taxonomy.md). Built via:

- **Phase 3a** — title strip ([investigation/role_phase3_strip.md](investigation/role_phase3_strip.md)) → bge-m3 embeddings ([role_phase3_embed.md](investigation/role_phase3_embed.md)) → k-means + HDBSCAN clustering ([role_phase3_cluster.md](investigation/role_phase3_cluster.md)) → Claude-curated 100-cluster review ([role_phase3_cluster_review.md](investigation/role_phase3_cluster_review.md)) → ESCO sanity check ([role_phase3_esco_compare.md](investigation/role_phase3_esco_compare.md)).
- **Phase 3b** — formal taxonomy with per-leaf one-line definitions, 2–3 anchor titles per leaf, and 4 conflict-resolution rules (apprenticeship-by-target-function; ignore title-shape suffixes; description-text-wins; software-stack-lives-in-tech-filter-not-here).

### Two-layer pipeline

Per design-principles §9 (heuristics for clarity, LLMs for nuance), the classifier runs in two layers:

| Layer | Coverage | Precision | Cost |
| --- | --- | --- | --- |
| **Heuristic** (regex on stripped title) | 43.3% (10,251 / 23,656) | near-100% | zero compute, deterministic |
| **LLM** (`llama3.1:8b` + few-shot prompt, `title_only` condition) | 56.7% (13,405 / 23,656) | ~26% leaf / ~44% top-level on the 50-case acceptance set | ~1.3s per call, ~5 hr full corpus |

The heuristic ([pipeline/role_phase3_keywords.py](../pipeline/role_phase3_keywords.py) + [role_phase3_classify_heuristic.py](../pipeline/role_phase3_classify_heuristic.py)) catches obvious cases — "Backend Engineer", "Software Developer", "Postbote", "Sales Representative" — at high precision. The LLM picks up the messy residue with multilingual title cues that don't match the keyword patterns.

**Per-job output shape** ([reference/data-fields.md](reference/data-fields.md) `role_category`):

```json
{"top_level": 1, "leaf": 1, "path": "Software & Data Engineering > Backend Engineering", "confidence": "high"}
```

`confidence: "high"` = heuristic match. `confidence: "low"` = LLM call. Downstream UI can tier behavior on `confidence` (different rendering for "Backend Engineering" vs. "Backend?"), or treat them uniformly as a soft signal.

### LLM calibration journey and the calibration-set leakage

Phase 3c step 2 calibrated three input conditions (title only / title + 1k chars / title + 5k chars) on a 200-title × 3-condition Ollama pass scored against 30 Claude-curated borderline labels:

| Condition | Baseline | After A (few-shot prompt + `num_ctx=8192` + `num_predict=200`) |
| --- | --- | --- |
| `title_only` | 23.3% leaf / 43.3% top-level | **43.3%** leaf / **56.7%** top-level |
| `short_context` (1k) | 36.7% / 50.0% | **43.3%** / 56.7% |
| `full_context` (5k) | 40.0% / 56.7% | 33.3% / 53.3% |

The "A" intervention was a few-shot rewrite with 5 worked examples covering systematic step-2 failure modes (in-store retail vs B2B sales; body shop / vehicle paint; firefighter folds into Security Guard; Production Supervisor vs Production Engineer; apprenticeship-by-target-function). It lifted `title_only` by +20pp leaf — the few-shot prior gave the model enough structure to nearly match `short_context` accuracy without any description.

The "B" intervention (`llama3.1:70b` for higher capacity) was infeasible: 42 GB Q4 model on 16 GB unified memory = runner OOM-killed on first call. Hardware floor, not configurable.

**Then the acceptance test exposed calibration-set leakage.** The 50-case acceptance test ([investigation/role_phase3_acceptance_50.md](investigation/role_phase3_acceptance_50.md)) drew 50 fresh ambiguous titles from outside the 200 calibration set, ran them through the same `title_only` + A2 prompt, and scored against Claude-curated labels (with user audit on 15 borderline cases):

| Metric | Calibration set (n=30) | Acceptance set (n=50) | Gap |
| --- | --- | --- | --- |
| Leaf precision | 43.3% | **26.0%** | −17pp |
| Top-level precision | 56.7% | **44.0%** | −13pp |

The calibration set was specifically picked as borderline-by-design (`pipeline/role_phase3_signal_label.py`'s job), AND the few-shot prompt was tuned on the failure modes those 30 cases surfaced. The 50-case acceptance is a fairer estimate. The calibration-set numbers are **not** the production-time numbers — captured here permanently so the lesson doesn't get lost.

### LLM failure modes catalogued (acceptance set)

The 37 disagreements on the 50-case acceptance set cluster into a small number of systematic patterns. Each is a candidate for either heuristic expansion (to remove from the LLM-eligible pile) or a future few-shot addition (if the LLM gets another tuning pass).

1. **Industrial / mechanical / electrical engineering routinely mis-classified as software (1.x).** Bosch hardware, Bosch Rexroth hydraulics, Airbus flight test, RF chip validation, electrical technicians, Bosch electrification R&D — the LLM throws "1.6 ML/AI" or "1.5 DevOps" at hardware engineering roles. 9+ instances. **Largest single failure mode.**
2. **Industrial-equipment maintenance technicians have no clean leaf.** Site Maintenance Tech, Field Service Engineer, Maintenance Assistant, Allround Monteur — these are forklift/conveyor/HVAC maintenance roles. The taxonomy's closest leaf is 3.1 Mechanical Engineering (anchor "Mechanical Equipment Maintenance Technician") which is a stretch. 5+ instances.
3. **Auto1 / Tasador / "we buy your car" branch agents.** `Kundenberater Fahrzeugbewertung & Ankauf` (de), `Addetto Acquisti Auto` (it), and similar — branch-network used-vehicle valuation roles. Maps to 15.2 Vehicle Inspector / Tasador per the leaf's anchor `Tasador a Comercial V.O. Sevilla`, but the LLM mis-classifies as procurement (`9.2`), digital marketing (`6.3`), or sales rep (`4.1`). 2+ confirmed instances; pattern likely template-amplified across Auto1's European branch network.
4. **HR-side controlling vs Finance-side controlling.** German `Personalcontrolling` is HR analytics (22.5 People Operations / HRIS) but the LLM reads "Controlling" → 19.2 Financial Controller. Real taxonomy borderline; the German term is HR-departmental even when the work is finance-adjacent.
5. **Allied health / wet-lab biology / paramedic.** Biology lab technicians (Biologielaborant) and industrial-site paramedics (Notfallsanitäter Werkrettungsdienst) don't fit any leaf. Per [job-taxonomy.md "Resolved during 3b draft review"](reference/job-taxonomy.md#resolved-during-3b-draft-review-2026-05-03), allied health was deliberately folded into OTHER. The LLM mis-classifies these as `2.1 Data Analyst` (biology→"Analyse"→data) or `21.2 Security Guard` (paramedic→industrial-site→firefighter-fold-extension).
6. **In-store retail leadership ("DRITTKRAFT" / store junior management) misclassified as Operations Mgmt or generic Department Lead.** The 11.x Retail Management top-level exists but the LLM doesn't pick it without explicit cues.
7. **Dispatcher (`Disponent Nahverkehr`) misclassified as driver (13.x).** The 14.3 Logistics Coordinator anchor is literally `Disponent in Logistik Nahverkehr`. The LLM doesn't surface the anchor without a few-shot.
8. **Field-service mechanical roles (Linde Material Handling forklift technician) mis-classified as DevOps.** "Field Service Engineer" + the word "Engineer" pulls the LLM toward 1.5; the description content (forklift mechanic, plant fitter) doesn't make it.

These patterns *would be* candidates for heuristic-expansion patches — regex rules for `"Werkfeuerwehr"`, `"Notfallsanitäter"`, `"Disponent.*Nahverkehr"`, `"Personalcontrolling"`, `"Magazziniere"`, `"Tasador"`, `"Site Maintenance Technician"`, etc. could lift heuristic coverage from 43% toward maybe 55–60%. **The phase-close decision was deliberately not to chase that** — see "Why the soft-signal reframe is design-principle-aligned" below. The catalog stays here as future-reference knowledge if anyone later wants to revisit; it is not a scheduled work plan.

### Why the soft-signal reframe is design-principle-aligned

The 80% leaf-precision bar implicitly assumed role would be the *primary narrowing axis* with binary hide/show semantics. After 21 hours of phase work and an honest acceptance test, the right read is:

- Role is **not** a primary axis. Language (Phase 1, 100% precision) cuts >50% in many cases. Country (API, 100%) cuts another 50–95%. Seniority (API enum, 90% populated) cuts further. Years (Phase 2, 87% precision) cuts the slice with explicit signal. By the time the seeker reaches role, the corpus is already narrowed to ~500–2,000 jobs.
- A 26%-leaf / 44%-top-level signal is still 6–10× better than random across 83 leaves and 22 top-levels. **Useful for sorting and multi-select narrowing, just not for hiding.**
- Hiding jobs based on a 26%-confident classifier violates [design-principles.md §3](design-principles.md#3-trust-the-candidates-judgment) (trust the candidate's judgment) and [§4](design-principles.md#4-dont-be-stricter-than-the-source) (don't be stricter than the source).
- [Design-principles §13 (empirical, human-validated calibration)](design-principles.md#13-empirical-human-validated-calibration) demands the confidence be visible per record, not hidden behind clean filter chips.

### Implications for filter UX (forward-looking; not Phase 3 deliverables)

Captured here per the bounded-UI/UX-speculation pattern so the design constraints surfaced during Phase 3 aren't lost. Each is an observation, not a commitment.

1. **Render role as a tag on each job card with confidence indicator.** "Backend Engineering" for `confidence: "high"`; "Backend?" or italicized for `confidence: "low"`. Lets the seeker decide, satisfies §3 + §13.
2. **Multi-select role filter, not single-select binary.** Seekers pick `[Software, Data]` or `[Sales, Customer Service]`; within-family LLM confusion (1.6 vs 1.5; 4.2 vs 4.3; 14.1 vs 14.2) doesn't hurt because the seeker already includes both leaves.
3. **Default to top-level granularity** (22 buttons), with optional "show sub-types" toggle revealing leaves. Top-level accuracy (44% on acceptance) is meaningfully higher than leaf-level (26%) and matches how seekers actually think about function ("Software" not "Backend").
4. **Sort by role-match-confidence** rather than hard-filter by role. Jobs that match the seeker's stated profile sort to the top; non-matching jobs are visible but ranked lower. Recall is preserved.
5. **Surface the role-classification floor honestly** — UI copy can say "Role tags are auto-classified; check the description for fit." Sets expectation, satisfies §13.

### Phase 3 closing notes

- **Methodology lesson permanently logged**: don't tune a few-shot prompt on the same labelled set you use to evaluate it. The calibration→acceptance gap (43%→26% leaf) is the price of that mistake. Future phases needing iterative LLM-prompt tuning should split a held-out validation set BEFORE building the prompt.
- **Hardware floor for local LLM**: 16 GB unified memory caps practical Ollama models at ~14B parameters in Q4 quant. `llama3.1:70b` (42 GB Q4) crashed on first call. Future LLM-heavy phases should plan around this constraint rather than assume the briefing's model recommendations are runnable.
- **Phase 3 deliverable is the layered classifier + the explicit `confidence` field**, not a high-precision binary classifier. One execution step remains: the full-corpus LLM run (~5 hr compute on 8b + A2 prompt) needed to populate `role_category` data for all 23,656 records — to be handled when convenient (likely as part of integrating Phase 3 output into the eventual app data layer). Further tuning (heuristic-expansion patches; mid-size model retry) was deliberately declined at phase close per the lock-in agreement; see [analysis-plan.md §3 "Deliberately NOT scheduled"](analysis-plan.md#phase-3--job-taxonomy--role-classification).

### gemma4:12b role re-bake ([#135](https://github.com/Ubeydu/imaginejobs/issues/135), 2026-06-18)

The §16 closing note above flagged a "mid-size model retry" as declined-at-phase-close. [#135](https://github.com/Ubeydu/imaginejobs/issues/135) ran exactly that retry against the local `gemma4:12b-it-qat` (Gemma 4 12B QAT, ~7.4 GB, runs on the M2 Pro 16 GB — the model the §16 hardware-floor note couldn't reach at 70b). `pipeline/role_phase3_rebake.py` re-ran the **frozen A2 `title_only` prompt** (imported verbatim from `role_phase3_signal_compare`, `think=False`) over the **same 50-case held-out acceptance set** that gave the 26%/44% baseline, scored by `role_phase3_acceptance_score.py --results … --report …` against the same `worksheet.md` hand-labels. Honest [§15](design-principles.md#15-held-out-validation-separated-from-calibration) comparison — frozen prompt, no re-tune, same yardstick `llama3.1:8b` was judged on.

| Metric | `llama3.1:8b` (baseline) | `gemma4:12b-it-qat` | Lift |
| --- | --- | --- | --- |
| Leaf-level precision | 26% (13/50) | **48% (24/50)** | +22pp (~1.85×) |
| Top-level precision | 44% | **70% (35/50)** | +26pp (~1.6×) |
| Wall/call (`title_only`) | ~13.6s | **~2.8s** | ~5× faster |

A 12B local model roughly **doubles** the LLM layer's role accuracy and runs ~5× faster on the short title prompts. **But 48% leaf is still below the original 80% bar, so role remains a SOFT signal** (sort key / multi-select tag with visible confidence, NOT a hard hide-filter) per the reframe above — Gemma markedly *improves* the soft signal, it doesn't change its *status*. Top-level 70% is genuinely useful for the "default to 22 top-level buttons" UI.

**Bearing on the deferred full-corpus role re-run** ([maintenance.md Tier 2b](maintenance.md#2b--role-llm-full-corpus-pass--open-design-decision--see-below)): the lift is real, and a full re-run is now **overnight-feasible** — the ~13.4k LLM-pending records × ~2.8s ≈ **~10h** (not the weeks a per-JD model would cost). It stays unwired (the refresh chain re-runs only the heuristic, so a manual Gemma role pass is wiped on the next `--full-recrawl`), so whether to do it — and wire it — is still a deliberate decision, now with concrete numbers favoring it *if* role tags matter to the UI. Report: [investigation/role_phase3_acceptance_50_gemma4_12b_it_qat.md](investigation/role_phase3_acceptance_50_gemma4_12b_it_qat.md).

## 17. Tech-stack vocabulary and extraction calibration

Phase 4 built the tech-stack vocabulary and heuristic extractor that powers the include/exclude filter (e.g. *include Laravel/Vue/AWS, exclude React/Angular/Java/.NET/C#*). Output: per-record `{required, nice_to_have, mentioned}` term lists across all 22,503 valid records.

### Discovery design (v1 → v2 → Path B)

Three iterations, each surfaced an empirical finding the previous one missed.

**v1 (sealed audit trail):** sampled 500 EN-only descriptions from the role-tagged tech pool, ran Ollama `llama3.1:8b` to extract tech mentions. Discovered 755 distinct terms. Discarded after the methodological review: filtering to `primary_lang == "en"` introduced an 87% senior-MNC bias because per [§13](#13-language-distribution-and-geo-language-regimes), English-language JDs in this corpus skew toward senior international roles. v1 audit preserved at `pipeline/data/tech_phase4/*_v1_en_only.*`.

**v2 base:** dropped the language filter, processed the full role-tagged tech pool (583 records). Senior% only dropped from 87.0% → 85.6% — revealed that the bias was structural to the heuristic role-tagger itself (it matches keyword titles which skew senior), not the language filter alone.

**Path B (targeted junior-tech expansion):** since the role-tagger's keyword regex missed most junior tech (titles like `Werkstudent IT`, `Stagiaire Développement Software`, `Praktikum Softwareentwicklung`), we fished from the 13,360-record LLM-pending pile. Filter: junior seniority + multilingual tech-keyword regex on title → 333 candidates. Phase 3's LLM classifier confirmed 197 as `top_level ∈ {1, 2}` (59.2% precision, 7 min compute). Combined with v2 base → **780-record extended pool** at **64.0% senior+** (down 21.6 percentage points from v1) and 21.7% non-EN (up from 12.5%).

Discovery pass on the 780-record pool surfaced **1,039 distinct terms** in 100 minutes wall-clock. Full discovery report: [investigation/tech_phase4_discovery.md](investigation/tech_phase4_discovery.md).

### Documented residual: corpus under-represents small-shop web-dev

Despite Path B's targeted expansion, **Laravel surfaced only 1 mention in discovery** (vs 113 for Java, 64 for React). The corpus genuinely doesn't have many Laravel/WordPress/PHP-shop JDs at scale — the role-tagged + LLM-pending subsets we sampled are dominated by Bosch/Airbus/Daimler MNC roles and IT-support/SAP/Microsoft-Dynamics work. Small-shop European web-dev concentrates in companies that either (a) post in local languages with non-template titles the heuristic misses, or (b) don't feed the Imagine/Getro network at scale.

**Mitigation**: the `pipeline/tech_vocabulary.py` `TECH_TERMS` list is built from two sources — discovery-surfaced (~360 entries with `count >= 2`, alias-merged + curated) AND a hand-extension list (~25 entries) covering the small-shop gap: Laravel + ecosystem (Eloquent, Composer, Sanctum, Blade, Livewire, Symfony, CodeIgniter), Vue ecosystem (Pinia, Vuex, Nuxt, Inertia), CMS (WordPress, Drupal), modern frontend (Astro, Remix, SvelteKit), styling (Tailwind, Bootstrap), junior ML (Streamlit, Gradio, Hugging Face). Hand-extension is justified per [design-principles §7 (persona-agnostic design)](design-principles.md#7-persona-agnostic-design): the list addresses a corpus-shape limitation, not a developer profile — any candidate filtering small-shop tech needs the vocabulary to recognize it.

### Vocabulary structure

`pipeline/tech_vocabulary.py` has 389 canonical TECH_TERMS entries across 12 categories (language, framework, library, database, cloud_platform, cloud_service, devops_tool, data_tool, enterprise_software, operating_system, compliance, other). Plus:

- **`GO_PROXIMITY_TOKENS` / `VUE_PROXIMITY_TOKENS`** — sets of stack tokens that validate bare `\bGo\b` and `\bVue\b` matches. The bare patterns require another stack token within ±50 chars; this guards against false positives in non-tech contexts (verb "go", French "vue" = view). Vue's 86% FR-FP rate (validation finding) drops to <5% with this guard.
- **EN/DE/FR modality marker tables** — 182 patterns across `REQUIRED_MARKERS`, `NICE_TO_HAVE_MARKERS`, `REQUIRED_HEADERS`, `NICE_TO_HAVE_HEADERS`, `STACK_LIST_PRECEDERS`. Other languages fall back to EN markers (since many non-EN JDs have English modality phrasing in stack sections).
- **EXCLUDE_NAMES** — 70 noise terms always rejected even if they slip past curation (generic concepts, company names, language requirements, learning platforms).

Curation rules are auditable in `pipeline/tech_vocabulary_curate.py`; smoke test at `pipeline/tech_vocabulary_smoke.py` (82 cases, regression-checks marker/header/preceder patterns + Go-proximity logic).

### Held-out validation (100 cases, 4 strata)

Per Phase 3's calibration-set-leakage lesson ([§16](#16-job-role-taxonomy-and-classification)), the validation set was deliberately drawn from records OUTSIDE the discovery sample. 100 cases stratified across:

- **junior_tech_holdout (25)** — junior dev/IT roles the role-tagger missed
- **non_en_holdout (25)** — DE/FR/NL/etc. tech roles
- **senior_mnc_control (25)** — senior eng baseline
- **small_shop_web_dev (25)** — records mentioning Laravel/WordPress/PHP/Vue in description text

Labelling done in a fresh-chat session per the briefing pattern at [investigation/tech_phase4_validation_briefing.md](investigation/tech_phase4_validation_briefing.md). 305 ground-truth term labels across 100 cases. Methodology lesson **inverted from Phase 3**: 0% `required_low` usage across 100 cases empirically validated that the kitchen-sink "any of 8+" pattern doesn't appear in this corpus; the 5-tier modality scheme was collapsed to 4-tier in the matcher.

### Validation results

Full report: [investigation/tech_phase4_validation.md](investigation/tech_phase4_validation.md). Headline:

| Metric | Value |
|---|---:|
| Term-level precision | **63.9%** |
| Term-level recall | **63.9%** |
| Modality accuracy (3-bucket: required / nice / mentioned) | **82.1%** |
| Modality accuracy (4-tier exact: required_high vs required_medium etc.) | 67.2% |

Per-stratum breakdown:

| Stratum | n terms | Precision | Recall | Modality (3-bucket) |
|---|---:|---:|---:|---:|
| small_shop_web_dev | 142 | 71.8% | 65.5% | 87.8% |
| non_en_holdout | 96 | 70.3% | 70.3% | 73.1% |
| senior_mnc_control | 119 | 58.0% | 62.2% | 80.4% |
| junior_tech_holdout | 58 | 45.0% | 50.0% | 88.9% |

Per-category recall: cloud_platform 100%, data_tool 95%, operating_system 90%, language 87%, framework 72%, devops_tool 72%, database 73%, compliance 47%, enterprise_software 44%, other 8%.

Modality 3-bucket (the relevant signal for filter UX) at 82.1% is the load-bearing number — accurate enough that the downstream include/exclude filter can rely on the matcher's required/nice-to-have bucketing for ~4 of 5 cases.

### Full-corpus extraction

`pipeline/tech_phase4_extract_corpus.py` ran the matcher over all 22,503 records in 5.3 minutes. Output at `pipeline/data/tech_phase4/per_record_tech.jsonl` (gitignored, ~100 MB):

- 22,169 records extracted
- 295 polluted records flagged (per [§11](#11-outlier-descriptions--scraping-artifacts-and-content-corruption)) — empty term lists
- 39 empty descriptions — empty term lists
- **9,835 records (44.4% of eligible)** have ≥1 tech term — the rest are non-software roles (retail, logistics, sales, etc.) where 0 tech terms is the correct outcome
- Total term-mentions: 22,905 required + 6,462 nice_to_have + 91 mentioned = 29,458

### Known limitation: corpus-scale short-name false positives

The 100-case validation didn't surface this because of stratified sampling, but the full-corpus run revealed that several short-name terms over-match at scale due to auto-generated `\b<name>\b` patterns:

| Term | Corpus required-count | Why FP-prone |
|---|---:|---|
| `C` | 1,205 | Bare letter; matches "Section C", "Class C license", "Table C", etc. |
| `R` | 1,042 | Bare letter; matches "R&D", various initialisms |
| `Next` | 974 | Matches "next year", "next step", "next steps" — Next.js framework needs version/.js suffix guard |
| `Express` | 567 | Matches "express delivery", "express service" — Express.js needs .js suffix |
| `Combine` | 514 | Matches the verb "combine" — Apple's Combine framework needs iOS/Swift context |
| `Three` | 416 | Matches the number word — Three.js needs .js suffix |

**Fix path** (deferred to a future Phase 4d cleanup): apply the same proximity-guard architecture used for Go/Vue. Add `<TERM>_PROXIMITY_TOKENS` sets and require a stack-context token within ±50 chars for these bare-name patterns. Alternative: tighten patterns to require explicit framework suffixes (`Next.js` / `Express.js` / `Three.js`).

The 100-case validation's overall numbers (63.9% precision) UNDERSTATE these specific FP rates because the validation set had few cases where these short names appeared as non-tech words. Real-world filter UX should treat these terms cautiously until the proximity guards are added — for now, the matcher will over-claim on JDs containing legitimate non-tech uses of the letters/words.

### Phase 4d resolution — short-name false-positive guards (#20)

Cleanup pass on `feature/phase-4d-shortname-fp-guards`. Applied a **mixed strategy** rather than a single uniform fix, because the six target terms split cleanly into two groups by character of their false-positive class:

- **Proximity-guard (mirrors Go/Vue prior art)** for `C`, `R`, `Combine`. The bare form genuinely carries signal in stack-list contexts (`"Python, C, Java"`, `"R, SQL, Tableau"`, `"Swift, Combine, SwiftUI"`); dropping the bare pattern entirely would lose true positives. Three new token sets in `pipeline/tech_vocabulary.py` (`C_PROXIMITY_TOKENS`, `R_PROXIMITY_TOKENS`, `COMBINE_PROXIMITY_TOKENS`) wired into `PROXIMITY_REQUIRED_BARE`; matcher's `_apply_proximity_filter` requires a stack token within ±50 chars or drops the match. Token-set design is per-term (not shared) — each domain has different positive context (embedded/firmware for `C`; stats/data-science for `R`; iOS/Swift for `Combine`). One calibration miss surfaced during smoke-testing: bare `"driver"` (intended for "kernel driver") matched "Class C driver license" and was dropped from `C_PROXIMITY_TOKENS`; kernel/Linux/POSIX/firmware tokens cover the device-driver domain without it.
- **Suffix-tighten (drop bare; require explicit framework suffix)** for `Next.js`, `Express.js`, `Three.js`. Bare `Next` / `Express` / `Three` in JD prose almost never refers to the framework — proximity check would mostly drop matches anyway, so requiring `.js` or `JS` suffix is cleaner. Patterns now `(?i)\bNext\.js\b|\bNextJS\b` (similar for Express.js, Three.js). **Canonical names also renamed** `Next → Next.js`, `Express → Express.js`, `Three → Three.js` so the term name in `per_record_tech.jsonl` accurately reflects what the pattern matches; downstream filter UX gets unambiguous chip labels.

**Corpus-scale before/after** (full 22,503-record extraction; required-modality counts unless noted):

| Term | Before | After | Drop | Mechanism |
| --- | ---: | ---: | ---: | --- |
| `C` | 1,205 | 160 | −86.7% | proximity |
| `R` | 1,042 | 50 | −95.2% | proximity |
| `Next.js` | 974 | 7 | −99.3% | suffix-tighten |
| `Express.js` | 567 | 1 | −99.8% | suffix-tighten |
| `Combine` | 514 | 5 | −99.0% | proximity |
| `Three.js` | 416 | 1 | −99.8% | suffix-tighten |
| **Total** | **4,718** | **224** | **−95.3%** | |

Surviving counts read plausibly: `C` at 160 tracks the embedded/firmware/automotive slice (Bosch / Infineon / Daimler); `R` at 50 tracks the data-science minority; the three `.js` libraries at single digits track the small-shop-frontend slice. Top-20 most-frequent required terms after the fix is now Excel / SAP / Python / Microsoft Office / PowerPoint / SQL / ... — `C`, `R`, `Next` no longer crowd the top.

**Held-out validation lift** (re-run against the existing 100-case held-out set):

| Metric | Pre-fix | Post-fix | Delta |
| --- | ---: | ---: | ---: |
| Term-level precision | 63.9% | **75.3%** | +11.4pp |
| Term-level recall | 63.9% | **63.9%** | 0.0pp |
| Modality 3-bucket | 82.1% | 82.1% | 0.0pp |

Recall unchanged + precision up = the fix removed false positives without losing any true positives on the held-out set. Per-stratum precision lifted across all four strata (small_shop_web_dev 71.8→75.5; senior_mnc_control 58.0→71.8; non_en_holdout 70.3→82.5; junior_tech_holdout 45.0→66.7).

**On calibration-set leakage** (per [design-principles.md §15](design-principles.md#15-held-out-validation-separated-from-calibration)). The 100-case held-out set was NOT used to tune the proximity tokens / suffix patterns — those were calibrated against (a) prior-art Go/Vue token-set design, (b) a 33-case smoke-test suite added in this pass, and (c) one round of debug iteration when smoke tests caught two C-token miscalibrations (missing Python/Java + over-broad `driver`). Re-measuring against the 100-case set as a sanity check is therefore honest, not a leakage hop. The lift is real. Issue #20 contemplated drawing a fresh "second-acceptance" sample for measurement; this was deemed unnecessary because the precision gain is structurally explained by the corpus-scale FP drop above (4,494 fewer FP matches across 6 terms = a precision floor lift even before any held-out eval).

**Smoke-test suite extended** (`pipeline/tech_vocabulary_smoke.py`): added `_run_short_name_proximity_cases` (18 cases — 3 positives + 3 negatives per C/R/Combine) and `_run_suffix_tightened_cases` (15 cases — 2 positives + 3 negatives per Next.js/Express.js/Three.js). Total smoke coverage now 76 marker + 6 Go-proximity + 18 short-name proximity + 15 suffix-tightened = **115 cases**. Run `python3 pipeline/tech_vocabulary_smoke.py` after any vocabulary edit; exit code 1 if any case regresses.

**Deferred (out of scope for #20)**:

- Other potential short-name FPs the corpus didn't surface at scale (e.g. `Go` / `Vue` ALREADY handled; no other 1k+ FP terms in the post-fix top-200 review).
- Multilingual marker expansion (IT/NL/PL/CS/HU/PT/RO modality vocab) — separate effort with separate validation requirements.

### Phase 4 closing notes

- **Methodology lesson confirmed**: held-out validation set + non-overlapping discovery sample + Path B targeted expansion produced a defensible calibration story. No calibration-set leakage.
- **Vue proximity guard works as designed**: anticipated false positives in FR text (en vue de / Vue d'Ensemble / comptes à vue) drop from 86% to <5% with the proximity check. Same architecture is the documented path forward for the short-name FPs above.
- **Hand-extension list is load-bearing for the user's profile**: discovery cannot find what isn't in the corpus at scale. Laravel's 1-mention discovery → 9-mention corpus extraction is the empirical confirmation that hand-extension is the production mechanism for small-shop tech coverage.
- **Phase 4 deliverable**: per-record `detected_tech_stack` data populated for all 22,503 records, in the format `{required, nice_to_have, mentioned}` per [reference/data-fields.md](reference/data-fields.md). The shape is final; proximity guards on short-name terms shipped in Phase 4d (#20, see "Phase 4d resolution" subsection above); multilingual marker expansion to IT/NL/PL deferred per the lock-in agreement.

### #119 — common-word false-positive guards (whole-listing companion reconciliation + ±50 proximity)

A second class of false-positive mitigation beyond the Phase 4d (#20) short-name guards, targeting **bare common-word / role-name `TECH_TERMS`** that match in non-matching roles: `React`→the verb, `Spring`→the season / "Spring Health" (a benefits vendor), `iOS`→Cisco IOS / Apple-platform mentions, `Chef`→the cook, `Tempo`→Italian "tempo" (=time/contract), `Harness`→"harness the power of…" / wire-harness, `Glue`→"glue code"/metaphor, `Vault`→"Data Vault" modeling. Surfaced during [#113](https://github.com/Ubeydu/imaginejobs/issues/113) (ecosystem-exclude work); the bad tags polluted the live include/exclude tech filter. Prior art for the *mechanism* is #20's Go/Vue/C/R/Combine ±50 proximity guard.

**Key finding — the ±50 window is the WRONG tool for role-name terms.** #119 was originally scoped as a mechanical port of #20's ±50 guard. Measured against the live corpus, that approach **drops real jobs**: for **iOS it kept only 11 of 46** (it threw away listings literally titled *"iOS Engineer"* — the title says "iOS" but Swift/Xcode sit >50 chars away); **React lost ~5** (a React+Three.js role; a Czech "React Nativu" role; *"Lead HR Product Engineer (React & Python)"* with React in the title, stack elsewhere). Root cause: the ±50 window assumes the stack is *adjacent* to the term — true for stack-list entries, false when the term is the **job's role-name** and the stack is a paragraph away.

**Two mechanisms, split by FP shape:**

- **Whole-listing companion reconciliation + title-bypass — 6 terms (React, Spring, iOS, Compose, Chef, Tempo).** Keep the tag iff the listing *also* extracted a companion tech term, OR the term word appears in the job **title**, OR (React) an explicit `React.js`/`Reactjs` spelling appears. `title_bypass` is **off** for Chef ("Chef de cuisine/projet") and Spring ("Spring 2026 internship" / the season) — their word is a common *title* word, so they lean on the companion check alone (0 false negatives that way). Implemented as a post-extraction pass in `tech_extract._apply_companion_reconciliation()`; per-term config in `tech_vocabulary.COMPANION_REQUIRED_TERMS`. The guard **filters** existing matches — it never *fabricates* a tag from the title (so title-bypass only rescues a term the description already mentions; real "iOS Engineer" JDs say "iOS" in the body).
- **±50 proximity — 3 terms (Harness, Glue, Vault).** First tried on whole-listing and FAILED on precision (see "kept-set lesson" below): their verb/metaphor meaning **co-occurs with the companions** in the same JD ("we *harness* cutting-edge technology" in a Kubernetes JD; "the *glue* of L'Oréal: the people" in an AWS JD; "*Data Vault* patterns" in a Terraform JD), so whole-listing kept the verb. But the **real platform always sits inside a tool list** — companion within a few chars ("Spinnaker/Harness", "S3, Glue, Athena", "Terraform, Vault") — so the narrow ±50 window (the Go/Vue mechanism) is right. Moved into `PROXIMITY_REQUIRED_BARE` with token sets **widened** by the brand-specific neighbours that co-list with the real platform (JFrog/Artifactory/CloudBees for Harness; "Amazon Web Services"/Athena/EMR/Step Functions for Glue; HashiCorp/OpenBao/Packer/Consul/Nomad for Vault) — the verb/metaphor cases don't have those nearby, so the widening rescues real mentions at no FP cost.

**Per-term FP classes (empirical catalog):**

| Term | mechanism | dominant FP class |
| --- | --- | --- |
| Chef | whole-listing | **cooks + French "Chef de chantier/cuisine/projet"** — 95% of bare "Chef" was non-tech |
| Tempo | whole-listing | **Italian "tempo"** = time / contract type ("tempo pieno", "tempo indeterminato") |
| iOS | whole-listing | **Cisco IOS** + FlySmart-on-iOS platform mentions + .NET-backend "iOS & Android" |
| React | whole-listing | the verb ("react to issues") + the "ReAct" AI prompting technique |
| Spring | whole-listing | **"Spring Health"** (a wellbeing-benefits vendor) + the season |
| Harness | ±50 | **FreeNow template** "we harness cutting-edge technology" ×6 + aerospace **wire/cable harness** |
| Glue | ±50 | "glue language" + **L'Oréal template** "the glue of L'Oréal: the people" ×3 |
| Vault | ±50 | **"Data Vault"** (a data-modeling pattern) vs HashiCorp / Azure Key Vault |

**Case-insensitive token fix (folded in; helps the existing guards too).** The ±50 token-presence check in `_apply_proximity_filter` was **case-sensitive**, so an oddly-cased companion ("Typescript", "kubernetes") failed to validate a nearby bare term. Made it case-insensitive — purely additive (it can only rescue, never drop): corpus-wide it recovered Go +3, C +16, R +1 (0 FPs; the flipped jobs are all real). Brand names are safe to match case-insensitively.

**Go/Vue investigated, deliberately NOT migrated.** Both existing guards were re-measured for the recall they were never checked for. **Vue is clean** (41 mentions; 24 kept via Vue.js/VueJS, 7 via ±50, 10 dropped — all the French "Vue d'Ensemble" heading; 0 real lost). **Go loses ~4%** (a casing miss + one "Go is preferred but any language" template) but its drops are dominated by correct ones — "go-to-market", "go-live", taglines, and especially **"Vinted Go" (a product name)**. Migrating Go to whole-listing would be **worse** — it would re-admit the "Vinted Go" / idiom FPs (those JDs all carry a stack token somewhere). So the narrow ±50 window is the *right* tool for promiscuous common words (Go/Vue); whole-listing is right for role-name terms (iOS/React): **opposite FP shapes, opposite mechanisms.**

**Before / after (active corpus, `required` modality):**

| Term | mechanism | before | after |
| --- | --- | ---: | ---: |
| React | whole-listing | 124 | 100 |
| Spring | whole-listing | 109 | 62 |
| iOS | whole-listing | 46 | 22 |
| Compose | whole-listing | 13 | 12 |
| Chef | whole-listing | 115 | 6 |
| Tempo | whole-listing | 111 | 4 |
| Harness | ±50 | 36 | 3 |
| Glue | ±50 | 21 | 10 |
| Vault | ±50 | 19 | 9 |
| **Total** | | **594** | **228** |

**366 false-positive `required` tags removed.** Every kept set was read record-by-record post-fix: all 9 terms are now 100% real. Controls (Segment 113 / Unity 91 / Cursor 39) unchanged.

**Methodology lesson — audit precision (kept set), not just recall (drop set).** v1 shipped Harness/Glue/Vault on whole-listing because calibration audited every term's *drop* set (confirming no real jobs lost = recall) but **not the *kept* set** (precision). For most terms that's fine — a cook never co-occurs with Ansible. But for the verb/metaphor-co-occurring terms it failed silently: Harness was ~70% false positive in its kept set (the FreeNow verb in Kubernetes JDs), caught only during manual UI verification. The fix (move to ±50) restored precision; the lesson: **calibrate both directions — every drop set for recall AND every kept set for precision** (extends design-principles §13/§15).

**Held-out coverage gap.** The Phase 4 100-case validation set carries only **5 labels touching the 9 terms** (React ×2, Spring ×1, iOS ×2; zero for the other 6 — not software-stack terms), and only 63/100 cases remain active (corpus churn, the #105 class). So it cannot statistically validate #119; the **corpus-scale exact-match + per-term kept/drop audit is the validation**. On the 5 relevant labels recall held 5/5, including the title-bypass case (id 70489291 *"Engineering Manager - iOS"*, kept by title with no companion tag).

**Deferred (could NOT be separated cleanly with the current vocabulary) — follow-up issue [#127](https://github.com/Ubeydu/imaginejobs/issues/127):**

- **Segment** — real CDP companions (Amplitude / Mixpanel / RudderStack) absent from the vocabulary; the analytics companions that exist (Google Analytics / Looker) co-occur with marketing "customer segment"; title-bypass catches aerospace **"Ground Segment"**.
- **Unity** — the game engine is essentially absent (1 corpus job); the ~90 "Unity:required" are "team unity" + an Allianz-internal "Unity" platform; the only companion (`C#`) is too weak.
- **Excel** — 1,581 tags, no ecosystem to check against; "excel at/in" needs a verb-context exclusion, not a companion check.
- **Cursor** — **skipped, not deferred**: a no-op (all 39 `required` tags co-occur with an AI tool; the guard would change nothing).

**Files + smoke.** `tech_vocabulary.py` (`COMPANION_REQUIRED_TERMS` + 6 `*_COMPANIONS` sets; `HARNESS/GLUE/VAULT_PROXIMITY_TOKENS` registered in `PROXIMITY_REQUIRED_BARE`), `tech_extract.py` (`_apply_companion_reconciliation()` + `BARE_PATTERN_INDICES` additions + the case-insensitive token check + `title` threaded through `extract()`), `tech_phase4_extract_corpus.py` (passes the title). Smoke at `tech_vocabulary_smoke.py` is now **140 cases** (was 115; +25 common-word guard cases covering companion / title-bypass / explicit-form / ±50-distance paths). Corpus re-extract + re-import (`php artisan imagine:import`) required to apply — the guards change `listing_tech_stack`, not `tech_terms`.

## 18. Content-hash deduplication

Phase 5 collapsed the genuinely-redundant slice of the corpus while preserving the variation that matters. Two-strategy pipeline running on the full 22,503-record Tier-4 corpus, scoped within-org per the Phase-5 design discussion (cross-org primary clustering risks ATS-boilerplate false positives; the rare cross-org repost case is surfaced as a side report instead).

### Pipeline shape

1. **Strategy 1 — within-org exact hash** ([pipeline/dedup_phase5_hash.py](../pipeline/dedup_phase5_hash.py) + [pipeline/dedup_phase5_cluster.py](../pipeline/dedup_phase5_cluster.py)). Each record's HTML-rendered description is run through a strip pipeline (URLs / dates / salary expressions / 3,657 location-dictionary terms / all-numeric tokens) and SHA1-hashed. Records grouped by `(org, hash_normalized)` with size ≥ 2 form S1 clusters.
2. **Strategy 2 — within-org MinHash on the S1 residue** ([pipeline/dedup_phase5_minhash.py](../pipeline/dedup_phase5_minhash.py)). For records NOT in any S1 cluster, computes MinHash signatures (`num_perm=128`) over word 5-grams of light-normalized text, runs `MinHashLSH(threshold=0.80)` for candidate retrieval, then verifies candidates with exact Jaccard at thresholds 0.85 / 0.90 / 0.95. Within-org filter applied at the LSH-query step.

The two strategies don't overlap by construction (S2's input is the residue of S1). Threshold pick: **0.85**, calibrated by hand-spot-check (see "Threshold calibration" below).

### Headline result

| Metric | Count | % of corpus |
|---|---:|---:|
| Total records | 22,503 | 100.0% |
| **Deduplicated corpus (canonicals + singletons + skipped)** | **13,158** | **58.5%** |
| Records that collapse to canonicals | 9,345 | 41.5% |
| Singletons (no duplicates found) | 10,549 | 46.9% |
| Canonical records of clusters | 2,275 | 10.1% |
| Skipped (polluted / empty; treated as own canonical) | 334 | 1.5% |

**41.5% of the Tier-4 corpus is redundant.** The de-duplicated view is 58.5% of raw — a 1.71× compression on the analysis-relevant population.

### Strategy attribution

| Strategy | Records in clusters | # clusters | Largest cluster |
|---|---:|---:|---:|
| S1 (within-org exact hash) | 7,382 | 1,389 | 259 (Nagel Logistik) |
| S2 (within-org MinHash ≥ 0.85) | 4,238 | 886 | 257 (Deutsche Post Postbote) |
| **Total** | **11,620** | **2,275** | — |

S1 catches byte-after-strip duplicates: Foot Locker Sales Associate replicated across 157 Italian stores, ALDI Nord Ausbildung replicated across 96 stores, etc. — template families where the post-strip text is identical. S2 catches near-duplicates: Deutsche Post Postbote variants where each record has slightly different city-specific text (zip codes, route names, plant names) that survived the location dictionary, but the rest of the text is 85%+ similar.

### What varies across cluster members (per design-principles §12)

[pipeline/dedup_phase5_variation.py](../pipeline/dedup_phase5_variation.py) computes per-cluster which metadata fields actually differ across members, rather than pre-deciding the variation axis:

| Axis | # clusters varying | % of clusters |
| --- | ---: | ---: |
| city | 877 | 63.1% |
| title | 464 | 33.4% |
| country | 432 | 31.1% |
| (no variation — pure byte-duplicates) | 271 | 19.5% |
| seniority | 57 | 4.1% |
| work_mode | 43 | 3.1% |
| primary_lang | 2 | 0.1% |

City is the dominant variation axis (63.1% of clusters), confirming the prior expectation from §9 (Postbote / Merchandiser / template-batch problem). The 19.5% slice with **no variation across any examined axis** is a mix of (a) genuine batch uploads of the same JD with no city differentiation and (b) scraping artifacts (see "Nagel Logistik finding" below). `posted_month` and `compensation_*` axes were heavy-pass-only on the top-30 clusters; both came back empty across that sample because `postedAt` is rarely populated and `compensation_amount_*` sit at 21.7% population corpus-wide (per [reference/data-fields.md](reference/data-fields.md)).

### Threshold calibration

The 0.85 / 0.90 / 0.95 picks were spot-checked against the largest cluster, a mid-size cluster, and a size-2 cluster at each threshold. SequenceMatcher ratios on the first 3,000 chars of paired members:

| Threshold | LARGEST cluster ratio | MID cluster ratio | SIZE-2 ratio | Visible diff at the smallest fragment |
| --- | ---: | ---: | ---: | --- |
| 0.85 | 0.985 (n=257) | 0.992 (n=7) | 0.976 (n=2) | city name swap (`Rattiszell`↔`Finnentrop`) |
| 0.90 | 0.988 (n=191) | 0.958 (n=7) | 0.997 (n=2) | zip code (`74199`↔`93464`) |
| 0.95 | 0.993 (n=31) | 0.994 (n=7) | 0.997 (n=2) | zip-code prefix only |

No false positives surfaced at 0.85 in the sample — the diffs were purely city/zip/route variations within a single template. Postbote and Verkäufer-Postfiliale templates clustered into separate groups at 0.85 (the 257-cluster and 216-cluster were Postbote-only and Verkäufer-Postfiliale-only respectively; never merged). The 0.85→0.90 difference is mostly template families splitting into smaller sub-groups (recall loss for no precision gain).

The one borderline case at all thresholds is **Autodesk "Digital Renewal Sales Rep DE-speaker" vs "EN-speaker"** — same template body, different language requirement in the title. SequenceMatcher 0.997. Per design-principles §12, collapsing them with `primary_lang` surfaced as the variation axis is acceptable (and Phase 1's `requires_languages` field already gives the candidate filter the right per-language signal regardless of dedup grouping).

### Cross-org side report

Within-org primary plus a cross-org side report. **Only 4 cross-org groups, 8 records total**, and all of them are `Allianz ↔ simplesurance` — simplesurance is owned by Allianz, so they're effectively the same corporate family with shared JD postings. **No spurious ATS-boilerplate matches.** The within-org-primary design held up empirically.

### Nagel Logistik finding (data quality)

The largest within-org cluster at S1 is **259 byte-identical-after-strip records, all from Nagel Logistik-Holding GmbH & Co. KG**. Spot-check confirmed: every one of those 259 records has the exact same cookie-policy text scraped where the description should be (`Werbe-Cookies Anbieter Beschreibung Aktiviert LinkedIn LinkedIn ist ein beschäftigungsorientierter Social-Networking-Dienst...`). This is the **same scraping-bug failure mode as the Bertelsmann-stub pattern in §9** (description field captured the LinkedIn-Apply consent panel instead of the JD body), but at far larger scale.

These 259 records have non-zero rendered-text length so the §11 `polluted` flag (length-based, ≥30k chars) doesn't catch them. They are *content-empty* but *byte-non-empty*. For the dedup-output purpose they collapse to a single canonical correctly. Their Nagel JDs have correct titles and metadata (`Teamleitung Leitstand`, `Lagermitarbeiter Umschlag`, etc.) — only the description field is corrupt. From a relevance-filter standpoint, they will fail any description-text filter (no language / years / tech / role signal can be extracted from cookie-policy text), so they get filtered out at the post-Phase-1-through-4 filtering layer regardless.

A future "polluted_v2" detection mechanism could match against a known cookie-boilerplate corpus and re-flag these. Out of scope for Phase 5; noted for future revival.

### Per-record output schema

Final deliverable: `pipeline/data/phase5/per_record_dedup_final.jsonl` (gitignored, regenerable from the increment 1–5 scripts). One row per record:

```json
{
  "id": 12345678,
  "org": "Deutsche Post",
  "title": "Postbote für Pakete und Briefe (m/w/d)",
  "primary_lang": "de",
  "dedup_canonical_id": 12345670,
  "cluster_strategy": "s2_t085",
  "cluster_size": 191,
  "is_canonical": false,
  "skipped_reason": null
}
```

Canonical-id rule: lowest `id` member of each cluster wins (deterministic, no metadata-preference trade-offs). Canonical records and singletons carry `dedup_canonical_id = null`, so a UI query can `WHERE dedup_canonical_id IS NULL` to fetch the de-duplicated set.

### Implications for filter UX (locked in for V1 build, 2026-05-07)

Locked in via the post-Phase-5 design conversation. See [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) for the full V1 spec including page list, control list, and the V2 "candy" features held in reserve for the Imagine pitch.

The Phase-5-relevant decisions:

1. **Cluster cards collapsed by default.** Show one card per cluster with a count badge (`+86 similar ▾`). Click anywhere on the card to expand inline — shows all members as individual rows below. Click the chevron to collapse. Pure UI state, no persistence.
2. **Variation surfaced honestly per design-principles §12.** Each cluster card displays what actually differs across members (city count, country list, seniority list, etc.) — derived from the `phase5_strategy1_variation.md`-style per-cluster axis analysis. The candidate self-assesses; we don't claim equivalence.
3. **Authorship beats analysis (the locked-in framing rule).** The UI never says "Job A = Job B" or "duplicate" or "we are 95% confident". It says "+87 similar listings" and "what differs across them". `id` is source-authoritative identity; `dedup_canonical_id` is OUR presentation grouping, not an equivalence claim. Per design-principles §3 + §11.
4. **`cluster_strategy` is a backstage diagnostics field — the UI never reads it.** Tiering UI confidence on which-pipeline-strategy-caught-this-record would couple UI to pipeline implementation; small data-engineering choices (e.g., one extra strip regex, threshold retune from 0.85 to 0.88) would silently appear as confidence claims. The 96-record S1 ALDI cluster and the 257-record S2 Postbote cluster render visually identically.
5. **Reversibility lives at the same control as the action.** Single global `[ ✓ Group similar listings ]` toggle in the result header (default ON; one source of truth). Per-card expand/collapse via the chevron. No persistent "ungroup these" overrides, no settings panel where past clicks go to die. If the candidate wonders "did I disable grouping?", they look at the header — there it is.
6. **Stateless-mirror-of-Imagine constraint** *(narrowed 2026-05-21 by [#88](https://github.com/Ubeydu/imaginejobs/issues/88))*. V1 ships zero **server-side** apply-tracking, zero saved jobs, zero accounts — Imagine's own portal is stateless and we mirror that on the server. Per-row `[Apply now]` clicks out to the external URL (Workday / SmartRecruiters / LinkedIn / company careers). State-based features that need a server (apply tracker with cross-device sync, hide/mute, saved profiles, smart re-discovery, multi-language UI, etc.) are V2 candy held in reserve for the Imagine pitch — see [v2-candy.md](v2-candy.md) for the full discussion. **Exception shipped in #88: a minimal client-only "Applied" marker** in `localStorage` (key `imaginejobs:applied:v1`, map `{<id>: <unix_ts>}`). Manual toggle per result card / cluster member / detail page; no server table, no migration, no Inertia prop, no session, no account. Keyed on the exact listing `id` — marking a cluster sibling does NOT propagate to the canonical (pt 3 above). Per-browser, per-device, wiped by clear-browsing-data; absent in incognito after the window closes. This is *more* faithful to the stateless-server intent than the IP-keyed alternative that was considered + rejected (IP is shared via CGNAT / NAT / VPN — would have built a server-side `ip → ids` table keyed on the least reliable identifier available). The full apply-tracker (cross-device sync, history, status, notes) remains V2 candy. **Cross-tab live sync wired in [#130](https://github.com/Ubeydu/imaginejobs/issues/130)**: a module-scope `storage` event listener in `useAppliedJobs.ts` re-hydrates the in-memory Set when another tab writes the key (or runs `localStorage.clear()` — the `e.key === null` case), so marks now propagate live across open tabs. Previously each tab's Set was frozen at boot (the originally-accepted V1 caveat, now lifted); same-tab propagation always worked via the shared module Set.
7. **The Nagel Logistik 259-cluster** never reaches the UI: their description is cookie-policy text with no real DE language signal, so Phase 1's language filter eliminates them upstream. Phase 5's grouping for that cluster is academic; the relevance-filter chain handles them at a higher layer per design-principles §11.

### Phase 5 closing notes

- **No LLM, no API**: the entire pipeline is regex + SHA1 + datasketch MinHash. Local, deterministic, free. ~9 minutes for the full 22,503-record run end-to-end (8 min increment 1 location-regex strip + 47 sec MinHash + ~1 sec finalize).
- **Within-org clustering held up** as predicted: 4 cross-org groups total, all explained by Allianz/simplesurance corporate ownership.
- **The MinHash residue surfaced the missing Deutsche Post bulk** — S1 caught only 26% of the org's 5,003 records, S2 caught a substantial additional slice via near-duplicate matching.
- **41.5% redundancy** is a strong dedup payload — the candidate-facing UI presenting 13,158 unique entries instead of 22,503 is a meaningfully better experience, especially on broad filters.
- **One follow-up worth flagging**: the Nagel Logistik 259-record cookie-text contamination is a data-quality issue that's invisible to §11's length-based pollution check. Tracked as a "polluted_v2" content-pattern detection for future revival; will surface again the moment we ingest fresh data from the same scrape.

## 19. Residency / work-authorization / sponsorship signal density

Phase 9 hand-classified a stratified 232-row sample across three candidate-utility axes (`apply_gate` / `sponsorship` / `relocation`) plus an `ats_gate_suspected` boolean derived from `url_host_class`. Two independent LLM labelling passes (Claude + Codex), merged per the [design-principles §3](design-principles.md#3-trust-the-candidates-judgment) "surface ambiguity, let candidate judge" heuristic. Full analysis at [investigation/phase9_recon.md](investigation/phase9_recon.md); briefing at [investigation/phase9_briefing.md](investigation/phase9_briefing.md).

**Aggregate signal density** (231 unique labelled rows after dedup):

| Axis | Non-`none_stated` | Of which positive | Of which negative | Notes |
| --- | --- | --- | --- | --- |
| `apply_gate` | 4 (1.7%) | 0 `open_to_anywhere` | 3 `required_country_residency` + 1 `required_eu_residency` | All hard hits flagged ambiguous because rubric value-space doesn't cleanly map citizenship gates |
| `sponsorship` | 7 (3.0%) | 3 `sponsoring_stated` | 4 `no_sponsorship_stated` | UK-bloc dominates: 3 of 4 negatives are UK Skilled-Worker-visa related |
| `relocation` | 19 (8.2%) | 19 `provided` | 0 `not_provided` | Densest signal; mostly templated |
| `ats_gate_suspected` | 104 (45.0%) | — | — | Mechanically derived from `url_host_class` ∈ {workday, named_ats} |

**Corpus-wide estimate (from random_control stratum only)**: ~10% relocation, ~2.5% apply_gate, ~0% sponsorship (zero hits in the 40-case random control; true rate likely ≤5% with wide CI). The bucketed strata's higher rates (UK-bloc 20%, DE-bloc 17.5%) reflect deliberate over-sampling of signal-dense slices for catalog richness — they are NOT corpus-wide estimates.

**Signal lives in MNC English-language senior+ postings**: 22 of 26 non-silent labelled rows are EN; the rest are DE (2), CS (1), NL (1), ES (1). This tracks [§13](#13-language-distribution-and-geo-language-regimes)'s "English-share-rises-with-seniority" finding — sponsorship language clusters where English JDs cluster.

**Template-driven signal shape**: 8 recurring templates account for ~50% of all captured phrasings:

- **TravelPerk** *"For certain roles, we can help with relocation from anywhere in the world"* — 6 records (cross-LLM disagreement on whether this is `open_to_anywhere`; merged to `none_stated + ambig flag` per the heuristic)
- **Bosch UK Skilled-Worker template** *"unable to sponsor the employment of international workers"* — 2 records (`no_sponsorship_stated`)
- **HelloFresh UK Skilled-Worker template** *"unfortunately unable to provide sponsorship at this time"* — 2 records
- **Raisin** *"You are moving from another country or city to join us?"* — 3 records (`relocation: provided`)
- **N26** *"Relocation package with visa support for those who need it"* — 2 records (one sentence drives both `sponsoring_stated` AND `relocation: provided`)
- **Bosch DE Pflichtpraktikum** *"ggf. eine gültige Arbeits- und Aufenthaltserlaubnis"* — 2 records (`sponsorship_genuinely_ambiguous` — soft conditional)
- **Isar Aerospace § 13 SÜG template** — 2 records (security-clearance flag)
- **BASF Madrid** *"Relocation assistance to Madrid provided"* — 2 records

**Two rubric gaps** documented for V2:

1. **Citizenship vs residency** (Kyndryl NL Dutch-passport, Airbus VIE EU-only) — the rubric's `apply_gate` value space doesn't have `required_citizenship`. V2 needs a separate axis.
2. **Security clearance** (Airbus UK BPSS/SC × 4, Rheinmetall × 1, Isar § 13 SÜG × 2) — security clearance is a real candidate-utility signal but neither apply-time nor sponsorship. V2 needs a `security_clearance_required` axis.

**Architecture decision for the eventual full-corpus extractor**: hybrid heuristic + Ollama-local LLM (per [design-principles §9](design-principles.md#9-use-llms-for-nuance-heuristics-for-clarity)). Keyword/template pass for the ~8 named templates (cheap, precise, scalable); local `llama3.1:8b` fallback with briefing-§7 few-shot for the long-tail residue. Pure-keywords under-covers (long-tail phrasings like HelloFresh's "Berlin relocation support" buried in benefit paragraphs); pure-LLM over-spends (22,500 calls for ~2,250 expected hits at the sparse-signal rate). Held-out validation set for calibration: `pipeline/data/phase9/sample_labelled_final.jsonl` (231 rows, already cross-LLM-validated). Full reasoning at [phase9_recon.md §7](investigation/phase9_recon.md#7-architecture-decision-for-the-eventual-full-corpus-extractor).

**Sponsor-registry cross-reference deferred**: DE Blue Card / UK Skilled-Worker register match against `organization.name` was originally an "adjacent in-scope" deliverable for #51; deferred to follow-up issue [#55](https://github.com/Ubeydu/imaginejobs/issues/55) because the JD-text-only findings are independently strong enough for the architecture decision, the registry data is gnarlier than initial framing assumed, and the framing in #51 itself signaled this as supporting evidence ("sharpens") rather than a gating deliverable.

**Methodology lessons** from the cross-LLM pass:

- The 6-case **Codex `ats_gate_suspected` miscalibration** traced to a sentence in worked example #1 of the briefing whose true-causation-implied wording got generalized as a rule. Fixed in briefing (commit `c02d0ea`). Lesson: worked-example reasoning paragraphs need explicit-causation marking.
- The 6-case **TravelPerk template disagreement** demonstrated cross-LLM disagreement is highest-value when it's template-driven (one resolution affects multiple records).
- The **Kion CZ residency catch** (Czech *"Bydliště Plzeň..."*) was caught only by Codex, missed by Claude despite the MT block. Lesson: non-EN literal-text signals are vulnerable to MT-driven re-interpretation; the cross-LLM pass provides redundancy.
- The **sampler dedup bug** (`build_eligible_pool()` not deduping by id; id 74521660 appeared twice in `sample.jsonl`) was caught during labelling. Fixed in sampler (commit `6a9aa20`).

### 19.1 Full-corpus extractor — calibration story (issue #57)

The phase9_recon architecture decision was implemented as the hybrid keyword+LLM extractor at [pipeline/phase9_extract_corpus.py](../pipeline/phase9_extract_corpus.py), with companion modules at [pipeline/phase9_extract.py](../pipeline/phase9_extract.py) (the regex layer) and [pipeline/phase9_extract_llm.py](../pipeline/phase9_extract_llm.py) (the Ollama Cloud client wrapper). Key calibration findings, in the order they surfaced:

**Keyword pass — perfect recall on the labelled set, FP fixed at smoke time.** The pattern catalog was hand-derived from the 231-row labelled set's positive phrasings ([phase9_recon.md §3 + §4](investigation/phase9_recon.md)) — 8 named templates plus per-language anchors (`unable to sponsor` EN, `Umzugshilfe` DE, `Alojamiento incluido` ES, `Bydliště` CS, `Nederlands paspoort` NL, `citizens of the European Union` EN, etc.). First smoke-test run hit one FP from a too-permissive `do_not_offer_sponsorship` pattern (matched `we don't provide possibilities to work remotely` outside any sponsorship context); pattern was tightened to require the sponsorship noun verbatim. After that fix: 100% precision + 100% recall on all three axes against the labelled set. **This is calibration-set leakage, not a held-out measurement** — the patterns were *derived from* these phrasings. The honest read is: the keyword pass cleanly catches the templated half of the corpus's signal; the LLM layer is the held-out measurement.

**LLM bake-off — gpt-oss:120b-cloud picked over Gemma 4 / gpt-oss:20b / Nemotron-3-Super.** Detailed report: [investigation/phase9_bakeoff.md](investigation/phase9_bakeoff.md). Three findings worth permanent capture beyond the report itself:

1. **Ollama Cloud free tier carries hard model-level gates.** The originally-shortlisted `qwen3.5:cloud` and `deepseek-v4-flash:cloud` both 403 on free tier with `"this model requires a subscription, upgrade for access"`. Free-tier-accessible models discovered during the bake-off: `gemma4:31b-cloud`, `gpt-oss:20b-cloud`, `gpt-oss:120b-cloud`, `nemotron-3-super:cloud`. Tier-eligibility is not surfaced anywhere on the catalogue pages — only the API call itself tells you.
2. **Cloud-variant tags use a `:cloud` suffix.** Size-only tags (`qwen3.5:35b`, `gemma4:31b`) are local-download-only and 404 on the cloud API. The catalogue UI doesn't make this clear; the per-model detail page does. Documented at the wrapper's argparse help so future runs don't repeat the mistake.
3. **Gemma 4 wraps its JSON output in markdown fences** (`` ```json\n{...}\n``` ``) even with `format='json'` set, on at least 8 of 12 bake-off calls. The other three shortlisted models emit bare JSON. A markdown-fence stripper was added to the wrapper's parser (`phase9_extract_llm._strip_markdown_fences`) to handle both shapes uniformly. Without that, Gemma scored 4/12 in the first bake-off pass; with it, Gemma scored 33/36 axis-decisions (3rd of 4). The gpt-oss:120b pick still stood (35/36, the only model with a single disagreement).

**Free-tier weekly cap is the binding constraint; Ollama Pro upgrade required.** During the first full-corpus run attempt, the free-tier quota hit at ~993 requests on gpt-oss:120b (37.1% of weekly cap), with the session window resetting every ~5 hours and the weekly window every 7 days. Projected free-tier completion time: ~8 weeks of wall-clock. The fix: upgrade to Ollama Pro for one month (~$20). Pro tier removed the throttling; latency on the test call dropped from ~9s to ~6.3s post-upgrade.

**Canonicals-only filter cuts the LLM call budget by ~24%.** Per Phase 5 dedup ([§18](#18-content-hash-deduplication)), the corpus carries 17,158 canonicals + singletons + skipped vs ~22,500 active records. Cluster members share ≥85% Jaccard similarity with their canonical, and the Phase 9 signals (sponsorship language, relocation language, residency claims) are HR-template-level — identical across cluster members of the same template family. The extractor was extended to filter via Phase 5's `dedup_canonical_id IS NULL` predicate; cluster members inherit their canonical's row at import time via the propagation rule in [`ImportImagineData::seedListings()`](../web/app/Console/Commands/ImportImagineData.php). Reduces LLM calls from ~22k → ~17k while preserving signal fidelity.

**Resume-by-id makes long runs survivable.** Mirroring the Phase 4 `tech_phase4_extract_corpus.py` pattern: append-mode JSONL output + skip-already-seen on restart. Quota-chunked, network-interrupted, Ctrl-C'd, lid-closed runs all just mean "restart later and continue." No lost work. The current run is the second attempt (first hit the free-tier cap; second is on Pro).

**Validation pattern.** The validator at [pipeline/phase9_extract_validate.py](../pipeline/phase9_extract_validate.py) is runnable BOTH during and after the extraction. During: it gives early-warning safety checks against the labelled set as records accumulate; numbers are wide-CI at low coverage but the disagreement count surfaces structural problems immediately. After: it produces the held-out precision/recall report. The per-path breakdown (keyword vs LLM vs polluted vs empty) keeps the calibration-leakage caveat honest — keyword-path metrics are ceiling estimates, LLM-path metrics are fair held-out.

**Final corpus-run metrics** (2026-05-22 completion, post-rescue):

- **Coverage**: 17,158 of 17,158 eligible records processed (canonicals + singletons + skipped per the dedup filter). Cluster members (~5.3k) inherit their canonical's verdict at import time.
- **Wall-clock**: ~14.4 hours net on Ollama Pro tier (post-upgrade). Rate stayed steady at 0.32 records/sec from start to finish.
- **Path breakdown of the full output**: LLM path 15,286 records (89%), keyword path 681 (4.0%), polluted disposition 387 (2.3%), empty disposition 163 (1.0%), 0 deferred after the JSON-repair pass. Initial run produced 10 deferrals from a gpt-oss:120b JSON-balancing bug on the Bosch DE Pflichtpraktikum template (extra trailing `]` before final `}`); a parser-side `_repair_trailing_bracket` step in `phase9_extract_llm.py` salvaged all 10 on a one-minute resume re-run.

**Validation against the 231-row held-out labelled set** (full coverage, 2026-05-22):

| Axis | Precision | Recall |
| --- | --- | --- |
| apply_gate | **80.0%** (4/5; Wilson CI 37.6–96.4%) | **100.0%** (4/4; CI 51.0–100.0%) |
| sponsorship | **87.5%** (7/8; CI 52.9–97.8%) | **100.0%** (7/7; CI 64.6–100.0%) |
| relocation | **90.5%** (19/21; CI 71.1–97.3%) | **100.0%** (19/19; CI 83.2–100.0%) |

**100% recall across all three axes** — every record with a genuine positive label in the held-out set was caught. Across 231 records the extractor made 4 false-positive over-claims (3 on German JDs, 1 on an English junior-template JD); one of the four is the Bosch DE Pflichtpraktikum template that the recon's rubric explicitly flagged as `genuinely_ambiguous` (the "ggf. Aufenthaltserlaubnis" hedge — defensibly readable either way). All 4 disagreements travelled through the LLM path; the keyword path emitted no false positives. Per the briefing's [§4.2 rubric](investigation/phase9_briefing.md), this is the operationally-safe failure direction: over-claims surface a "✓ Mentions visa sponsorship" / "✓ Mentions relocation" badge on a job that doesn't actually offer it (a candidate clicks through, sees no mention, moves on), while the load-bearing failure mode of **missing** real signal happened zero times on this held-out set.

**Against issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57)'s acceptance criteria**: precision ≥85% per axis was hit on sponsorship (87.5%) and relocation (90.5%); apply_gate landed at 80% (4/5, single-record disagreement at n=5 — flips to 100% by reclassifying one record). Recall ≥60% per axis was hit on all three (100% across the board). **Shipping as-is**; no calibration-loop iteration triggered, since the recon explicitly framed Phase 9 as soft-signal (informs V1 T19 badges + a single opt-in toggle, not hide-the-job hard cuts), and chasing the apply_gate marginal miss would risk new FPs elsewhere with no recall lift available.

**Re-run after data-loss recovery (2026-05-23, #110).** The 2026-05-22 JSONL was permanently lost the same day it was produced when the host worktree was destroyed via `/worktree-imaginejobs destroy 57` (per-file symlink design — the freshly-created `per_record_phase9.jsonl` lived only in the worktree's filesystem). The structural prevention fix shipped as [#109](https://github.com/Ubeydu/imaginejobs/issues/109); the second 14-hour extraction ran from worktree-110 after #109 landed. Path breakdown of the second run: LLM 15,840 / keyword 709 / polluted 388 / empty 171 / deferred 2 — net +5 polluted, +8 empty, +554 LLM-vs-keyword swing on borderline records (no calibration change, just LLM stochasticity over the same corpus). Two deferred records succeeded on a 1-minute retry. **Held-out validation against the same 231-row labelled set**: recall stayed **100% across all three axes** (every real positive caught — the load-bearing target). Precision drifted: relocation **90.5% → 95.0%** (one fewer FP), sponsorship **identical at 87.5%**, apply_gate **80.0% → 57.1% (n=7)**. The apply_gate drop is sampling noise — the labelled set has only 4 corpus-wide real positives on that axis, each FP moves the % by ~14pp, and the 95% Wilson CIs of the two runs (25.0–84.2% vs 37.6–96.4%) overlap substantially. The 5 disagreements are scattered (3 axes, 3 strata, 2 languages) — no systematic template-bound pattern. **Shipped as-is** per the original recon's framework: Phase 9 is soft signal (informs V1 T19 badges, not hide-the-job cuts); over-claim is the operationally-safe failure mode (briefing §4.2); recall is what matters and recall held. Two latent code bugs surfaced and were fixed during the re-run, both pre-existing in commit `a5fdf04` (PR #108) and only catchable by the operational re-run: (a) `pipeline/phase9_extract_corpus.py` missing `ATS_GATE_HOSTS` / `ATS_GATE_REASON` imports — the script crashed with `NameError` on the first polluted record (row 6); (b) `web/app/Http/Controllers/JobController.php::shapeJob()` not coercing the SQLite-INTEGER `ats_gate_suspected` column to a PHP bool, so the FE-7 ATS heads-up's strict-equality gate (`ats_gate_suspected === true`) silently failed against the Inertia-serialized JS number `1`. Fix for (b) covered by a new test in [`tests/Feature/JobDetailRoutingTest.php`](../web/tests/Feature/JobDetailRoutingTest.php) (`Phase 9 columns reach the Vue page with the correct types`).

**Detailed report** lives at [phase9_extract_validation.md](investigation/phase9_extract_validation.md) including the per-stratum / per-language / per-path breakdowns and the full disagreements table. The 12-case bake-off that picked gpt-oss:120b-cloud is at [phase9_bakeoff.md](investigation/phase9_bakeoff.md).

**✅ Operational trap CLOSED — Phase 9 output is now preserved across every refresh ([#123](https://github.com/Ubeydu/imaginejobs/issues/123), shipped; investigation [#122](https://github.com/Ubeydu/imaginejobs/issues/122)).** The ~17k-row Phase 9 asset lives in exactly two places: the gitignored `pipeline/data/phase9/per_record_phase9.jsonl` and the four DB columns. *Until #123* this was a silent-destruction trap: Step 0 of `bin/refresh.sh` unconditionally deleted that JSONL (it was in the clean-rebuild wipe, not gated on the key), and the import rebuilt the DB from scratch — so a refresh with `OLLAMA_API_KEY` unset (e.g. after cancelling Ollama Pro) skipped the extractor, never regenerated the JSONL, and wrote `NULL` into `apply_gate` / `sponsorship` / `relocation` / `ats_gate_suspected` while still printing `✓ refresh complete`. The *worse* real case was **key set but Pro cancelled**: the skip-gate (keyed only on `OLLAMA_API_KEY`) didn't fire, the extractor ran, jammed on the free-tier weekly cap after a few hundred rows, and the partial result overwrote the complete asset. **#123 fixed both:** Step 0 no longer deletes the JSONL (removed from the now-10-file wipe list; the extractor is append-only / skip-seen, so the file only grows), and every refresh copies it to a dated out-of-repo backup under `../imaginejobs-backups/` before Step 0 runs. A keyless *or* Pro-cancelled refresh now leaves every previously-classified row populated; only never-classified new IDs land NULL (soft signal). The old save-now-and-reinject manual dance is retired — see [maintenance.md § "If you cancel Ollama Pro"](maintenance.md#if-you-cancel-ollama-pro-preservation-is-now-automatic) (a manual backup was also taken 2026-06-03). The broader periodic-maintenance picture (which processes are recurring vs one-time vs automatic) is the [maintenance.md](maintenance.md) playbook.

### 19.2 Local-model fallback validated — `gemma4:12b-it-qat` matches the cloud ([#135](https://github.com/Ubeydu/imaginejobs/issues/135), 2026-06-18)

With Ollama Pro cancelled (its only role here was Phase 9 cloud extraction), [#135](https://github.com/Ubeydu/imaginejobs/issues/135) tested whether a **local** Gemma 4 12B can replace `gpt-oss:120b-cloud` as the Phase 9 LLM layer. `pipeline/phase9_eval_model.py` ran the *same* hybrid (keyword + LLM, reusing `phase9_extract_corpus._process_one`) over the 231-row held-out set with the local model (`think=False`, `num_ctx=16384`, ~29 min, RAM green with Docker quit on the M2 Pro 16 GB) into a **scratch** JSONL — the preserved production `per_record_phase9.jsonl` was untouched — scored by `phase9_extract_validate.py --extractor … --report …` against the gold labels.

| Axis | cloud `gpt-oss:120b` | local `gemma4:12b-it-qat` |
| --- | --- | --- |
| apply_gate | R 100% (4/4), P 57.1% (4/7) | R 100% (4/4), **P 100% (4/4)** |
| sponsorship | R 100% (7/7), P 87.5% (7/8) | R 100% (7/7), **P 100% (7/7)** |
| relocation | R 100% (19/19), P 95% (19/20) | R 100% (19/19), P 95% (19/20) |
| disagreements | 5 | **1** |

**Recall parity (100% on all three axes) AND fewer false positives** — 1 vs the cloud's 5 (the cloud over-claimed 3 phantom residency-gates + 1 sponsorship; Gemma's only miss is a relocation FP the cloud made too, the German junior-template id 69461926). On this evidence local Gemma ≥ cloud, so **Pro can stay cancelled.** Speed also reframed the early RAM scare: at the bare-run 4096 context the model was 100% GPU but co-resident with Docker (7.5 GB) drove a red-pressure swap spike; with Docker quit it ran green at `num_ctx=16384`. And `num_ctx` doesn't drive per-call latency (inference cost tracks actual prompt length, not the context ceiling) — so 16384 (no truncation, matches the cloud baseline's context) cost ~nothing in speed over 8192.

**Load-bearing caveat (read the per-path breakdown, not just the headline):** nearly all 231 labelled positives are caught by the deterministic **keyword path** (model-independent, calibration-derived from these same labels), so the **LLM path was tested almost entirely on true-negatives**. This proves Gemma's LLM matches recall + doesn't hallucinate signal — NOT that it *finds* novel-phrasing positives the keyword pass misses (the held-out set has no such labels; critically, the cloud wasn't shown better there either). The keyword layer is unchanged regardless of which LLM runs, so the cloud→local swap is low-risk. Report: [investigation/phase9_eval_gemma4_12b_it_qat.md](investigation/phase9_eval_gemma4_12b_it_qat.md).

The reusable plumbing shipped in #135: `OllamaClient` (`pipeline/phase9_extract_llm.py`) now requires/sends `OLLAMA_API_KEY` only for the cloud host (a `localhost` host runs keyless) and accepts `think`/`num_ctx`/`timeout` knobs; `phase9_eval_model.py` is the held-out eval driver; `phase9_extract_validate.py` gained `--extractor`/`--report`. **The production switch shipped in [#146](https://github.com/Ubeydu/imaginejobs/issues/146)** (2026-06-19): `phase9_extract_corpus.py` now defaults to the local model and accepts `--host`/`--num-ctx`/`--timeout`/`--think`, and `bin/refresh.sh`'s Phase 9 step runs the local model keyless **by default** — cloud is an explicit `PHASE9_CLOUD_MODEL` + `OLLAMA_API_KEY` opt-in (a stale key alone won't route to cloud, and the step skips gracefully if the local daemon/model isn't ready, preserving #123's non-destructive semantics). So a keyless `--full-recrawl` now classifies new IDs locally instead of leaving them NULL. Operational story: [maintenance.md](maintenance.md) Tier 2a; backend-selection chain: [codebase-notes/phase9-extractor.md](codebase-notes/phase9-extractor.md) §4.

### 19.3 The MLX build is accuracy-identical and 3.6x slower on an M2 Pro ([#154](https://github.com/Ubeydu/imaginejobs/issues/154) pre-flight, 2026-08-20)

Ollama's 29 June 2026 announcement, [Faster Gemma 4 on MLX with multi-token prediction](https://ollama.com/blog/faster-gemma-4-mlx-mtp), claims "up to 90% faster" and names the tag `gemma4:12b-mlx`. That raised a fair question immediately before a multi-hour `--full-recrawl`: should the Phase 9 model move to it? Measured, on this hardware, no.

`pipeline/phase9_eval_model.py --model gemma4:12b-mlx` over the same 231-row held-out set scored **numerically identical** to `gemma4:12b-it-qat`: apply_gate P/R 100% (4/4), sponsorship P/R 100% (7/7), relocation P 95% (19/20) and R 100% (19/19). It even produced **the same single false positive on the same record** (id 69461926, the German junior-template relocation FP from §19.2). On this set the two builds are behaviourally indistinguishable.

Wall-clock is not. The MLX run took **104 minutes against the QAT run's ~29** (27.1 s/record versus 7.5 s/record), roughly **3.6x slower**. Projected onto the 2026-08-02 refresh's 5,137 newly-discovered records, the Phase 9 step would grow from 13.1 hours to about 47.

Two mechanisms explain the gap, and both are properties of the silicon rather than of the model. The MLX build is quantized **nvfp4**, a format whose speedup depends on native FP4 matrix units; Ollama attributes its 2x to 2.5x kernel win to the **M5 Max**, and an M2 Pro has to dequantize on the fly, so the format becomes a tax instead of a discount. (By contrast `gemma4:12b-it-qat` is plain **Q4_0**, an old format that runs well on older silicon precisely because quantization-aware training made the weights robust to it.) Separately, multi-token prediction pays off in proportion to how guessable the next token is: the 90% figure comes from the Aider **coding** benchmark, where closing brackets and repeated identifiers make the draft model's proposals land, whereas Phase 9 emits short JSON over multilingual prose. The announcement is accurate. It simply does not describe this workload on this machine.

**Recorded so nobody repeats the experiment**, which cost about two hours. The verdict is hardware-bound, not permanent: on an M5-class machine the speed comparison would plausibly invert, and the accuracy parity measured here says such a move would cost nothing in recall. Nothing production was touched; the eval writes only to a scratch JSONL. Report: [investigation/phase9_eval_gemma4_12b_mlx.md](investigation/phase9_eval_gemma4_12b_mlx.md).

## 20. FE-5 filter UI architecture & performance

Operational and architectural findings that surfaced shipping FE-5 (the candidate-facing filter UI per [issue #73](https://github.com/Ubeydu/imaginejobs/issues/73) / [PR #75](https://github.com/Ubeydu/imaginejobs/pull/75)). Captured here because they affect every subsequent frontend layer (FE-6 results page, FE-7 detail page) AND any future refresh-pipeline / data-layer work — not just the FE-5 components themselves. Navigation map of the FE-5 pipeline lives at [codebase-notes/fe5-filter-pipeline.md](codebase-notes/fe5-filter-pipeline.md).

### 20.1 SQLite query planner needs ANALYZE after every `bin/refresh.sh`

The filter UI's dynamic-count queries (per-country counts, per-industry counts, per-language deltas) all involve `EXISTS` subqueries that join `listings → locations` or `listings → listing_languages`. Without fresh optimizer statistics, SQLite picks the wrong index for these subqueries — specifically, it uses `locations_country_index` (lookup by country, returning all German locations and matching by listing_id) instead of `locations_listing_id_index` (lookup by listing, then check country). Single-axis filter clicks balloon from <100 ms to **5-30 seconds per query**.

`ANALYZE` writes per-table histograms into the hidden `sqlite_stat*` tables, persists in the DB file forever, and is sub-second to run on the V1 corpus. But it gets wiped when `php artisan imagine:import` drops + recreates tables. **Fix: the import command now runs `DB::statement('ANALYZE')` at the end of every import.** Without it, the first filter interaction after a refresh is brutally slow.

Operationally: if you ever see a single filter click take >2 seconds (post-warmup), `sqlite3 database/database.sqlite "ANALYZE;"` is the first thing to try.

### 20.2 WAL mode required for multi-process `composer run dev`

The dev workflow runs four processes concurrently: `php artisan serve`, `queue:listen`, `pail`, plus Vite (Node). The three PHP processes all hit the same `database.sqlite` file. The default `journal_mode = delete` (rollback journal) holds an exclusive lock during writes; combined with `busy_timeout = 0`, any concurrent read triggers an immediate error or blocks indefinitely.

**Symptom observed**: filter clicks intermittently hung for 10-15 s, then PHP killed the request at the 30 s execution-time limit. The Laravel error pointed at `SearchService.php:135` (the COUNT query's `$stmt->execute()`), but the actual cause was lock contention from `pail` writing to the `cache` table or `queue:listen` polling `jobs`.

**Fix**: `PRAGMA journal_mode=WAL` enables write-ahead logging — readers don't block on writers. The mode persists in the DB file header; one-shot fix, no need to re-apply. The `cache` table also lives in the same SQLite file (`CACHE_STORE=database`), so `Cache::put` and corpus reads now coexist cleanly.

Applied 2026-05-13 during the FE-5 sanity-check pass. If a future refresh wipes the WAL state somehow (it shouldn't — but if `bin/refresh.sh` deletes and recreates the file), re-run `PRAGMA journal_mode=WAL`.

> **Correction (2026-06-10, [#136](https://github.com/Ubeydu/imaginejobs/issues/136) deployment investigation).** The claim above that WAL "persists in the DB file header; one-shot fix, no need to re-apply" is **stale** — the anticipated wipe-on-refresh case (foreshadowed in the last sentence) is what actually happens. The live `web/database/database.sqlite` was measured at `PRAGMA journal_mode` → **`delete`** on 2026-06-10. `php artisan imagine:import` drops and recreates the DB on every refresh and does **not** re-apply the WAL pragma, so the 2026-05-13 one-off was wiped by a subsequent refresh. Lesson for production: set the journal mode deliberately in `config/database.php` connection options (applied on every connection — e.g. the [swiss-devjoy/laravel-optimize-sqlite](https://github.com/swiss-devjoy/laravel-optimize-sqlite) package does this), or consciously accept `delete` mode (fine for the deployed app, which has zero runtime writers — multiple readers never block in either mode). See [deployment-directions.md §4.1](deployment-directions.md#41-live-correction--the-wal-claim-is-stale).

### 20.3 `description_text` body must NOT come through the bulk SELECT

The composite scorer (`CompositeScorer::scoreRow`) iterates EVERY matching row in PHP — `score_breakdown` per row, sorted after the loop. For full-corpus queries (the "opt-out languages" path returns ~13,281 rows), the bulk SELECT loading `description_text` for each row blows past PHP's 128 MB `memory_limit` at ~9,000+ rows on average data.

The scorer needed the body only to call `mb_strlen($text)` for the `description_quality` component. Fix in two places:

- **`QueryBuilder::buildSelect`** narrowed from `l.*` to an enumerated column list. `description_text` is excluded; in its place: `SUBSTR(description_text, 1, 500) AS description_preview` (for the result-card description preview) + `LENGTH(description_text) AS description_text_len` (for the scorer).
- **`CompositeScorer::componentDescriptionQuality`** reads `$row['description_text_len']` first, falls back to `mb_strlen($row['description_text'])` for tests that hand-construct rows.

**Band-aid still in place**: `ResultsController` calls `ini_set('memory_limit', '512M')` before any work. Full-corpus queries with the narrowed SELECT use ~124 MB — under the 512 MB ceiling but well over the 128 MB default. The real fix is FE-2's scorer architecture moving away from "score every matching row in PHP" — out of scope for FE-5.

### 20.4 Primary location derived column

`QueryBuilder::buildSelect` carries a correlated subquery that picks each listing's most-specific `is_searchable` location for display. Per [v1-design-log T18](v1-design-log.md#t18--locationtype-design-pass), the priority order is `locality > postal_town > sublocality_* > neighborhood > admin_3 > admin_2 > admin_1 > country > continent > global > political`. Returns NULL when the listing has no searchable location (~14.9% of records per [v1-design-log T18](v1-design-log.md#t18--locationtype-design-pass)); ResultCard renders no chip in that case.

The subquery runs once per result row in the bulk SELECT. Because the result set is paginated to 20 rows before the bulk fetch, the per-row cost is bounded — no N+1 risk despite the correlated-subquery shape. See [`primary_location` in data-fields.md](reference/data-fields.md).

### 20.5 Click-aligned counts vs isolated counts — different per axis

The candidate-facing count next to each filter option follows two different semantics depending on the axis's mathematical shape:

| Axis kind | Semantic | What the number reads as |
| --- | --- | --- |
| Country / Industry / Seniority / Role | β isolated | "if you picked just this one value, how many?" |
| Language (set-subset) | Path 1 click-aligned-with-delta | Checked: current result count. Unchecked: `+N` (extra unlocked by adding). |

The asymmetry exists because the language axis uses set-subset semantics (`requires ⊆ speaks`) plus the explicit `[]` opt-out sentinel. A purely isolated count next to a single-checked language would read as ~13k (opt-out total) and contradict the result list; a purely click-aligned count for the checked option would do the same. The Path 1 semantic resolves the dissonance by special-casing checked options to show the current total. See [v1-design-log T07](v1-design-log.md#t07--language-filter--default-and-semantics) for the full reasoning trail.

When adding a new filter axis to V1, ask: does the axis use OR semantics (country, industry, …) or set-subset semantics (language)? OR-semantic axes can stay on β isolated; set-subset axes need their own click-aligned-with-delta handling.

### 20.6 Dev cold-start cost

First HTTP request after `php artisan serve` restart: ~20 seconds. Subsequent: <1 second. The 20:1 ratio comes from:

- PHP opcache cold — has to compile every Laravel + Inertia + Boost + app PHP file on first request (hundreds of files).
- SQLite WAL recovery — first connection after server restart does a WAL checkpoint scan.
- Cold `filter_options:cities:v2:*` cache — ~700 ms one-time radius computation (post-ANALYZE).
- Cold `tech_terms`, `t19_available` caches — small but additive.

This is a normal PHP-dev-server phenomenon, but every file edit during development triggers Vite HMR + (sometimes) a PHP reload, putting the next click back on the cold path. If a user reports a 20-second click after a code change, ignore the first one and measure the second.

### 20.7 `languages: []` is an explicit opt-out sentinel

The default for the language axis is `['en']` (per [defaults-rationale.md](defaults-rationale.md) and [T07](v1-design-log.md#t07--language-filter--default-and-semantics)). To express "I want jobs in any language" — the explicit opt-out — the URL must carry `languages: []` (an empty list), distinct from "languages axis absent from URL" (which the `SmartDefaultsResolver` fills with the EN default).

Codec implication: `FilterStateCodec::coerceListString` and `::coerceListInt` preserve empty lists through round-trip (they previously returned null, which dropped the axis). This change is **only meaningful for the languages axis today**, but the codec preserves all empty lists for consistency — if a future axis grows a non-null default, its `[]` opt-out will work for free.

QueryBuilder implication: `clauseLanguages` returns null (skips the language WHERE clause entirely) when `$state->languages === []`. Result: opt-out = "no language filter" = every job passes regardless of `requires_languages`.

Frontend implication: clicking the "Clear all" button or unchecking the last remaining language writes `{"languages": []}` to URL. The chip row shows no Language chip in this state (chip reads resolved state, which is `[]`); the empty-state caption "No active filters. The full Tier-4 Europe corpus is visible" surfaces.

### 20.8 Free-text must be sanitized before the FTS5 `MATCH`

SQLite FTS5 parses the argument to `MATCH` as its **own query language**. The FE-2 substrate bound the raw `?q=` string straight into `... WHERE listings_fts MATCH ?` ([`QueryBuilder::fromAndFts`](../web/app/Imagine/Search/QueryBuilder.php)), so any punctuation in candidate input was interpreted as FTS5 syntax and 500'd the results page (`PDOException` at `SearchService.php` `$stmt->execute()`):

- `q=http://host:8000/...` → FTS5 reads `http:` as the `column:term` form → `no such column: http`.
- `q=Senior Full Stack Engineer (f/m/d) - Node` → `( ) / -` are grouping/NOT operators → `fts5: syntax error near "/"`. Note `(m/w/d)` / `(f/m/d)` is *extremely common* in this corpus's German titles, so this was not an edge case.

Fix: [`FtsQuerySanitizer`](../web/app/Imagine/Search/FtsQuerySanitizer.php) (one stateless class, wired once in `fromAndFts` so SELECT and COUNT paths are both covered). It extracts Unicode word tokens (`\p{L}\p{N}` — German/Greek/etc. survive) and re-emits each as a double-quoted FTS5 string literal; quoted literals are never parsed as operators, so the expression is always syntactically valid. Multi-token queries keep FTS5's implicit-AND (unchanged from the prior raw-bind for normal words). Prefix wildcards were intentionally dropped (robustness over as-you-type; revisit post-#30). A query with **no word tokens** (pure punctuation, e.g. `////`) returns the `NO_MATCH` sentinel (`"…" NOT "…"`, always zero rows) so the page shows the empty state rather than silently ignoring the search. Decision (#63, user-chosen): *clean & search the real words* — a pasted URL degrades to its word tokens (≈0 matches → empty state), a real title with `(m/w/d)` still finds the job.

Surfaced verifying FE-6; root defect is the FE-2 search substrate (#59). Anyone touching the `?q=` path or the FTS layer must keep input flowing through the sanitizer — never bind user text into `MATCH` directly. Two pre-existing `QueryBuilderTest` cases assert the sanitized binding (`'"postgres" "backend"'`, not `'postgres backend'`); that is the correct contract, not a regression.

### 20.9 FE-6 cluster member loading + the honest sibling count

The results page renders a `ClusterCard` (collapsed, with a `+N similar` badge) instead of a `ResultCard` when a row heads a Phase 5 cluster. Every result row is already a canonical (the baseline WHERE hard-filters `is_canonical=1`), so the head predicate is purely `cluster_size > 1`. The SearchService SELECT carries `cluster_size`/`is_canonical` per row but **not** the member rows or a "what varies" summary — [`ClusterMemberLoader`](../web/app/Imagine/Search/ClusterMemberLoader.php) supplies them, wired in `ResultsController` after `search()`.

**`cluster_size` is a Phase-5 *pre-import* tally and overcounts what the candidate can actually reach.** Members that were polluted / empty / orphaned are dropped at import, so a canonical can carry `cluster_size = 264` while only 212 sibling rows survive in the active corpus (verified: id 74510676). The UI must therefore display the **loaded** sibling count, not `cluster_size` — showing "+263 similar" then "+213 more" when only 212 exist would violate the ClusterCard honesty doctrine ([T01](v1-design-log.md) / §18 / [design-principles §3](design-principles.md#3-trust-the-candidates-judgment)). `ClusterMemberLoader` sets `total_member_count = count(loaded members)`; `Results.vue` passes it straight through as `total-member-count`, and `ClusterCard` renders the `+N similar` badge from that single source ([#83](https://github.com/Ubeydu/imaginejobs/issues/83) dropped the derived `clusterSize` prop and the `+1/−1` dance, so the type system now enforces the honesty doctrine — there is no longer a path by which a caller can hand ClusterCard a stale Phase-5 number). A head whose members were *all* dropped (0 loaded) is rendered as a plain `ResultCard`, not an empty cluster. See the [`dedup_canonical_id` / `cluster_size` rows in data-fields.md](reference/data-fields.md).

Variation summary is **axis-name only** (T01 / [design-principles §12](design-principles.md#12-surface-variation-honestly-dont-hard-code-variation-axes)): `"varying by city, title"` / `"no field varies across them"` — computed over canonical ∪ all members across {city (= primary_location), title, seniority, work mode, language}, never the values.

Perf profile: one grouped query per page (`WHERE dedup_canonical_id IN (≤20 head ids) AND is_deleted = 0`), **no SQL `LIMIT`** — all members are fetched so the variation summary is accurate; the displayed member list is capped in PHP (`MAX_MEMBERS_RETURNED`, 50 until 2026-08-03, now 250 — see the widened-gap paragraph below), `total_member_count` reflects the true loaded count. Bounded by ≤per_page heads; `description_text` never loaded (§20.3). It carries a copy of the T18 `primary_location` chip-priority subquery from `QueryBuilder::buildSelect` (per-member city). [#79](https://github.com/Ubeydu/imaginejobs/issues/79) shipped **hint-only** and deliberately left this subquery unchanged (§20.10), so the duplication is now tracked standalone as [#86](https://github.com/Ubeydu/imaginejobs/issues/86) — silent-drift hazard: `varyDescription()` compares the canonical's copy against the per-member copy, so a divergence would make the "varying by city" summary lie with no test failing. A missing `locations(listing_id, is_searchable, area_type, name)` composite covering index is separate pre-FE-7 housekeeping. Acceptable as-is for V1 (single-user, local).

**The Phase-5-vs-reachable gap widens with churn, and the 2026-08-02 refresh exposed two UI defects behind it.** The gap this section was written to describe (264 recorded vs 212 reachable, ~20%) is now far larger: canonical 74510499 records `cluster_size = 365` against **192** reachable siblings, a 47% shortfall, because churn removes cluster members faster than canonicals. Verifying that surfaced two defects that had been latent since FE-6. First, `.cluster-members` in `resources/css/app.css` clamped the expanded list to `max-height: 800px` with `overflow: hidden` — roughly 13 rows — so on the 73 (of 1,380) cluster heads exceeding that, every further member was unreachable. The adjacent `::-webkit-scrollbar { display: none }` rule could never fire under `overflow: hidden`, which is the tell that scrolling was always intended and the `overflow-y: auto` never landed. Second, `ClusterMemberLoader::MAX_MEMBERS_RETURNED` capped the payload at 50 while `total_member_count` reported the full 192, so 142 siblings had no route at all; the "+N more in this cluster" line that disclosed this sat below the 800px clip and was itself invisible. Fixed by making the expanded list scroll with a **visible** hairline scrollbar (its absence is why the clip went unnoticed), raising the cap to 250 (above the largest reachable cluster, 205), and adding `@click.stop` on the member list so scrollbar interaction no longer bubbles into the card's expand toggle. `ClusterMemberLoaderLiveCorpusTest` now reads the cap by reflection and carries a corpus-wide guard that fails if any cluster outgrows it.

### 20.10 Multi-country location chip — hint-only mitigation (#79)

The T18 `primary_location` chip is **filter-unaware** by design (most-specific `area_type`, tie-break lowest `loc.id`). For the ~0.9% of listings tagged across 2+ Tier-4 countries (122 canonical/active rows; §13 — "1.2% have 2 Tier-4 countries"), it can stamp a card with a country the candidate didn't filter — e.g. filter Finland → job 77693833's chip reads `Paris, France` (it legitimately matches via the Helsinki row; the *label* is what misleads). Surfaced during FE-6 ([#63](https://github.com/Ubeydu/imaginejobs/issues/63)) verification, deferred there.

**Decision: hint-only, NOT a filter-aware chip.** Making `primary_location` filter-aware means threading the active country/radius bindings into the per-row correlated subquery in `QueryBuilder::buildSelect` (the hot result query) **and** the §20.9 copy in `ClusterMemberLoader` — positional-binding changes whose failure mode is *silently wrong rows across every query* (the §20 binding-order class). Trading a <1% cosmetic mismatch for that regression surface is a bad trade ([design-principles §11](design-principles.md#11-relevance-is-the-problem-dedup-is-downstream) — relevance is fine; the job *does* match; only the label is off). It is also *less honest*: swapping the chip to a matched country hides the job's other countries, whereas it genuinely is multi-site ([design-principles §12](design-principles.md#12-surface-variation-honestly-dont-hard-code-variation-axes)/[§13](design-principles.md#13-empirical-human-validated-calibration) — surface variation honestly).

**Implementation.** Two **placeholder-free** columns added to `buildSelect` (bindings array unchanged → zero binding-order risk): `searchable_country_count` (`COUNT(DISTINCT country)`) and `searchable_countries` (`GROUP_CONCAT(DISTINCT country)`), both over `is_searchable=1` rows. The chip (`primary_location`) is **deliberately unchanged**. A shared [`CountryHint.vue`](../web/resources/js/components/CountryHint.vue) (single source for `ResultCard` + `ClusterCard` — the consistency requirement #79 itself raised) renders a soft annotation beside the chip: `N COUNTRIES`, plus `· INCL. <country>` when one of the job's countries is in the candidate's resolved filter (surfaced client-side from `filterState.countries`; no SQL filter-awareness). A clickable lowercase-`ⓘ` toggles an instant inline popover listing all countries (no native-`title` delay); the label keeps the `.sc` uppercase register, the `ⓘ` is `normal-case` outside it.

**Residual / accepted V1 limitation.** The chip itself still literally shows a non-filtered country for that ~0.9% slice — accepted for V1 (Lyon-problem class, §14), mitigated by the hint. Single-sourcing the duplicated subquery (a prerequisite for any future filter-aware chip) is [#86](https://github.com/Ubeydu/imaginejobs/issues/86); a scorer-ranking expectation surfaced during the same verification is [#85](https://github.com/Ubeydu/imaginejobs/issues/85).

## 21. FE-7 job detail page — findings & data-quality traps

Operational and data-quality findings that surfaced shipping FE-7 (the candidate-facing job detail page per [issue #64](https://github.com/Ubeydu/imaginejobs/issues/64)). Each item is load-bearing for future sessions touching the detail page, organization metadata, or the description-rendering pipeline. Navigation map of the FE-7 page lives at [codebase-notes/fe7-detail-page.md](codebase-notes/fe7-detail-page.md).

### 21.1 `organization.head_count` is a Crunchbase bucket index, NOT a literal count

The column is documented in [data-fields.md](reference/data-fields.md) as a "Crunchbase-style headcount bucket" but the wording is easy to skim past. Empirical sanity check on the corpus (2026-05-20) — only **six distinct values across all orgs (1–6)**:

| Org | head_count |
| --- | ---: |
| Delivery Hero | 6 |
| PepsiCo | 6 |
| Allianz | 6 |
| Bosch | 3 |
| Vinted | 5 |
| N26 | 5 |

Delivery Hero alone has ~30,000+ employees globally. Bucket `6` almost certainly maps to a Crunchbase-style range like `501+` or `1,000+`, but the exact bucket→range mapping Imagine's API uses has NOT been verified against Getro / Crunchbase API docs. **Rendering it as a number ("6 PEOPLE" for Delivery Hero) actively misleads candidates.**

Operational rule: **do not surface `head_count` as a literal number anywhere in the UI until the bucket scheme is verified.** FE-7's `§ 03 About the company` deliberately hides it (see [JobDetail.vue](../web/resources/js/pages/JobDetail.vue) — the helper was removed with a comment block explaining why). Revisit only when a verified bucket→range table can be sourced from Getro/Imagine API docs or a per-org sanity audit against a known-headcount reference.

### 21.2 `organizations.industry_tags` / `topics` are NORMALIZED side-tables, not JSON columns

Easy gotcha for anyone reading the `organizations` table schema for the first time: it has only `id, slug, name, logo_url, head_count, stage` — NOT `industry_tags` or `topics`. Migration `2026_05_08_000001_normalize_json_columns.php` moved both fields into dedicated tables:

- `organization_topics(organization_id, topic, category)` — the dual-shape topic enum from findings.md §2.5, now flat-tagged per category
- `organization_industry_tags(organization_id, tag)` — alias-normalized canonical tag list (per [v1-design-log T14](v1-design-log.md))

This was caught during FE-7 Increment 5 — the first attempt at rendering the company block in JobDetail tried to JSON-decode the columns and silently returned empty arrays. The controller now joins both side-tables explicitly. Any future controller / Eloquent model touching org metadata must do the same join — see [`JobController::shapeOrganization`](../web/app/Http/Controllers/JobController.php) for the canonical fetch pattern.

### 21.3 `description_html` iCIMS template chrome — RESOLVED ([#89](https://github.com/Ubeydu/imaginejobs/issues/89))

Surfaced verifying FE-7 against PepsiCo's `Delivery Associate Larnaca` listing (id 77968379). The JD body opened with iCIMS template scaffolding above the real description, which flattens to a run-on header:

> Delivery Associate Larnaca Job Locations CY-Limassol Requisition Post Information* : Posted Date 13 hours ago(8.5.2026 2:33 AM) Req ID 2026-452594 # of Openings 1 Job Function Sales Relocation No Overview From the products on shelves...

The source `description` field (from `__NEXT_DATA__.currentJob.description`, stored verbatim by `research/filtered_per_job.py`) carries the iCIMS header — a duplicated `<h1>` title, a "Job Locations" line, a "Requisition Post Information" timestamp, and a `<dl>` of requisition fields (Req ID / # of Openings / Job Function / Relocation) — **before** the real JD, which always begins at the first `<h2>` ("Overview").

**Empirical scope — far smaller than the issue's framing.** #89 (and its comment) framed this as a multi-ATS, ~9%-of-corpus problem. Direct measurement against the active corpus refuted that:

- **iCIMS header chrome: 16 active records** (all non-polluted), 0 carrying tech tags. It's the *only* live ATS-header variant — Workday chrome (`jobPostingDescription` / `wd-CompanyJob` / `data-automation-id`) = **0 records**; the loose `greenhouse` (84) / `smartrecruiters` (15) substring hits are legitimate content / apply-URL mentions, not template chrome.
- **The comment's "related-jobs / sibling-title bleed" variant is gone.** The cited example (id 50845153 — the Getro "N jobs for you" bullet-card widget) is now a deleted tombstone, and it is the *only* record DB-wide carrying that shape. The Infineon "Similar jobs" lists are all inside `is_polluted=1` records (§11 branding-blob giants, already excluded from search + derived signals). Non-polluted active records with a visible bleed: **0**. (Three successive prevalence heuristics — "any `<a href="#">` anchor" 2,100, then "literal `•` bullet" 1,001, then the false-tech-tag count — were all false positives; the bullet ones are legit JD list markers, the anchors are Airbus anti-fraud-email boilerplate.)

**Concrete harm on the 16 (all verified live, then fixed):** (1) ugly run-on display; (2) FTS pollution — the template-only phrase "Requisition Post Information" was indexed and searchable, returning all 16; (3) a **false Phase-9 relocation signal** — the template's "Relocation: No" line (the only "relocation" mention anywhere in those records) drove `relocation = not_provided`, surfacing a misleading red "✗ No relocation mentioned" badge (§19) on JDs whose actual body is silent on relocation.

**Fix (pipeline/import layer, NOT the UI sanitizer):** [`App\Imagine\Description\ChromeStripper`](../web/app/Imagine/Description/ChromeStripper.php) — when the `iCIMS_Header` marker is present, slice the HTML from the first `<h2>` (the chrome sits entirely before it; verified across all 16; defensive no-`<h2>` bail). A string-slice (not a DOM round-trip) so the real JD body survives byte-for-byte. Wired into `ImportImagineData::buildListingRow` + `buildTombstoneRow`, so `description_html` (display) and `description_text` (FTS) land clean on every import while the raw on-disk scrape keeps its historical fidelity. Unit-tested at `tests/Unit/Description/ChromeStripperTest.php`; verified live post-reimport (the run-on header gone from `/jobs/77968379`; `q=Requisition Post Information` → 0 results).

**Residual (out of #89 scope, deliberately deferred):** the strip runs in PHP at import, but Phase 9 computes `relocation` in **Python** from the *raw* per-job JSON (still chrome-laden), so the false ✗ badge persists on ~9 of the 16 until the same strip is ported to the Phase-9 extract path (`pipeline/phase9_extract_corpus.py`) and re-run on those ids (needs `OLLAMA_API_KEY`). Soft signal, 9 records — not worth a Python re-run on its own. (Separately, `Badge.vue`'s `not_provided` label "No relocation mentioned" mis-reads as the *silent* case — a UI-copy nit independent of the chrome.)

**Adjacent finding — the suspected §11 polluted-detail catastrophe does NOT exist.** A hypothesised "`/jobs/{id}` renders ~140k of Infineon theme-JSON" bug was checked and refuted: [`HtmlSanitizer`](../web/app/Imagine/Description/HtmlSanitizer.php) removes the `<code id="branding-data">` blob exactly as its docblock promises (sanitized `bodyHtml` for id 63274841 = **8.3k, not 140k**). Polluted records show only ~8k of residual Infineon nav/cookie chrome, and only on direct-URL access (they're `is_polluted=1`, unlinked from search/results). Low value; not tracked.

### 21.4 `rel="noopener noreferrer"` on internal nav links breaks Referer-based back navigation

Subtle but consequential. FE-7's "← Back to results" link is wired by `JobController` parsing the request's `Referer` header and exposing it as a `backUrl` prop. For this to work, the **internal** `/jobs/{id}` Read-more links on `ResultCard` and `ClusterCard` must NOT set `rel="noreferrer"` — that attribute strips the Referer header, causing the detail page to always fall back to the "Back to all jobs" branch and losing the candidate's filter state.

The fix shipped in FE-7: drop `noreferrer` on internal links, keep `noopener` (the latter alone is enough to protect against `window.opener` tab-nabbing; `noreferrer` is the part that kills Referer). **External** apply links (`<a href="{job.url}">Apply Now</a>` in JobDetail.vue) deliberately keep both — we don't want to leak the candidate's filter state to LinkedIn / Workday / etc.

Operational rule: **`rel="noopener"` only on internal navigation; `rel="noopener noreferrer"` on external destinations.** Any future internal navigation that opens in a new tab follows the first pattern; any future external link follows the second.

### 21.5 HtmlSanitizer allow-list shape — defense-in-depth, not paranoia

The sanitizer at [`App\Imagine\Description\HtmlSanitizer`](../web/app/Imagine/Description/HtmlSanitizer.php) takes raw scraped `description_html` and returns safe HTML for `v-html`. Allow-list:

- **Survive (wrapped):** `p, h1–h4, ul, ol, li, blockquote, strong, em, b, i, br, a`
- **Removed with all content:** `script, style, iframe, object, embed, form, input, button, select, textarea, noscript, template, svg, math, code`
- **Unwrapped (children preserved):** anything else (`div`, `span`, `dl`, `dt`, `dd`, `section`, ...)
- **Attributes:** ALL stripped, then re-applied per-element. `<a>` keeps `href` (only if `http://` / `https://` / `mailto:` / `#` / `/` — `javascript:` and `data:` degrade to `href="#"`) plus forced `target="_blank" rel="noopener noreferrer"` for new-tab safety.

The corpus carries the Infineon `<code id="branding-data">` (findings.md §11), Axel Springer Redux blobs (§11), Nagel cookie-policy chrome (§18), iCIMS template chrome (§21.3) — most of these escape the length-based `polluted` flag (≥30k chars) because they're small. The sanitizer is the second line of defense; the import layer is the right place to fix the underlying corpus contamination (per §21.3 → #89). Defense-in-depth, not paranoia.

Test contract: [`HtmlSanitizerTest`](../web/tests/Unit/Description/HtmlSanitizerTest.php) pins 15 cases including the `<a href="javascript:..."> → href="#"` degradation. Any sanitizer change must keep that contract or revise the test deliberately.

### 21.6 Snapshot anchor query duplicated; cache hook deferred to #92

`SELECT MAX(created_at) FROM listings WHERE is_canonical=1 AND is_polluted=0 AND is_deleted=0` is fired by:

- [`SearchService::computeRecencyAnchor`](../web/app/Imagine/Search/SearchService.php) — on every Results page request; feeds `CompositeScorer::componentRecency` (the perf-sensitive scorer loop) AND the T17 snapshot ribbon
- [`JobController::computeSnapshotAnchor`](../web/app/Http/Controllers/JobController.php) — on every JobDetail request; feeds the T17 ribbon only

The value changes only when `bin/refresh.sh` runs (once per crawl cycle) — V1 has no live writes. Caching is correct + safe but deferred from FE-7 to keep scope tight. Right fix is at the SearchService layer (both consumers share one cache) — tracked as [#92](https://github.com/Ubeydu/imaginejobs/issues/92) with implementation sketch.
## 22. Composite scorer calibration

The V1 search engine ranks Layer-1-survivor listings via a composite scorer (`App\Imagine\Search\CompositeScorer`) that weights eight signals into one float per row. The component shapes locked at [#29](https://github.com/Ubeydu/imaginejobs/issues/29); the weight vector was placeholders until [#85](https://github.com/Ubeydu/imaginejobs/issues/85) calibrated it post-#30 against a labelled query set. Detailed methodology + per-iteration metrics in [investigation/scorer_phase6_calibration.md](investigation/scorer_phase6_calibration.md); briefing in [investigation/scorer_phase6_briefing.md](investigation/scorer_phase6_briefing.md).

### 22.1 Two defects fixed before calibration

The named must-pass — `q=Strategic Technology Lead` should land the matching listing on page 1 — was failing because of two real defects, not just untuned weights. Both fixed first:

**Recency input was `created_at`; switched to `description_last_updated_at` (DLU).** `created_at` is when the listing first appeared; DLU is the most recent moment Getro decided the listing had changed enough to re-stamp it (employer edit OR Getro pipeline re-key). For the 75% of records with sub-day delta DLU ≈ `created_at`; for the long-tail of evergreen-but-touched listings (Sharpist's 4-year-old "Become a Sharpist Coach" with DLU 2026-01-31) DLU gives appropriate freshness credit. We don't claim DLU means editorial edits — only "the listing has been touched recently by someone for some reason," which IS the candidate-meaningful signal. Statistical analysis at [investigation/scorer_phase6_calibration.md §1a](investigation/scorer_phase6_calibration.md#1a--recency-input-switched-from-created_at-to-description_last_updated_at-dlu) — mixed source signature, but strictly less wrong than `created_at`. Recency anchor is now `MAX(description_last_updated_at)` (was `MAX(created_at)`).

**Freetext normalization was inverted.** `componentFreetext` mapped FTS5 BM25 via `1/(1+|raw|)` — stronger matches (more-negative BM25) scored *lower*. Probe confirmed: target listing 77693833 had the most-negative BM25 in the result set (−10.881) but the PHP normalization mapped it to `0.0625`, dropping it to composite rank 50. Fixed to `1 - 1/(1+|raw|)`. After this single change (no weight tuning yet), the target moved from rank 50 → rank 13 — the inversion was the dominant cause of the symptom. The curve shape itself (whether `1 - 1/(1+|x|)` is optimal, vs. steeper/log/linear) is a future calibration question, see §22.5 below.

### 22.2 Recency decay window made dynamic / percentile-derived

The 30-day hardcoded window was replaced with a percentile-derived computation: window = age at the Nth percentile of `(anchor - dlu)` across the active corpus. Default `N = 50` (median-age decay: a median-aged job gets `exp(-1) ≈ 0.37`). Self-heals across all future `bin/refresh.sh` cycles without manual recalibration. Implementation: `SearchService::computeRecencyParams()`. Migration `2026_05_20_131241_add_description_last_updated_at_index_to_listings.php` adds an index on DLU to keep the percentile SQL fast (deferred application — run from main; the V1 corpus is small enough that the percentile query runs in <200ms without the index).

### 22.3 Calibration methodology (Phase-style, mirrors Phases 1–5 + Phase 9)

1. **40-query stratified sample** drawn deterministically via `pipeline/scorer_phase6_sample.py` at seed 42, 8 strata (A exact-title, B partial-title, C tech token, D role/occupation, E free-text+country, F free-text+role-filter, G free-text+language-filter, H filter-only). Reduced to 10 queries (one per stratum + 2 extras) due to labelling-time constraints, captured in the briefing.
2. **Hand-labelled binary relevance** via Excel-friendly .xlsx files. 9 hand-labelled + 1 stratum-H heuristic-seeded (top-by-recency).
3. **5-query held-out set** drawn separately (hand-curated to avoid overlap with the calibration set after observing 20/40 overlap at `--seed 123` due to fixed token lists). SEALED during tuning.
4. **13 tuning iterations** of `(weights × recency_window_percentile)` against calibration NDCG@10.
5. **One-shot held-out measurement** with the winning config.

Labelling workflow: bench command (`php artisan imagine:scorer-bench`) produces top-50 per query with full `score_breakdown`; renderer script converts to markdown view; labeller works in .xlsx files (`y` for relevant, blank for not); read-back script builds the JSONL labels file.

### 22.4 Results

| Stage | NDCG@10 |
| --- | ---: |
| Baseline (post-defect-fix, pre-tuning) | 0.690 |
| Best calibration tuning (iter 6) | **0.848** |
| Held-out (one-shot) | **0.827** |

**Calibration-to-held-out gap: 0.021** (2.4% relative drop) → no significant overfit. Tuning generalized cleanly.

**Winning weights**: `freetext=3.0, recency=0.1`; other weights unchanged from V1 launch placeholders (description_quality=0.3, cluster_canonical_bonus=0.1, role_match=0.3, language_match=0.2, tech_stack_match=0.2, sponsorship_signal=0.2). Other weights were tested (iter 11 boost role_match, iter 12 cut uniform components) but didn't move the metric — those components return uniform values per query at default filter state and therefore can't differentiate.

**Recency=0 regressed the metric** (iter 7: 0.721 vs winner 0.848). Recency does meaningful tiebreaker work even at the small weight; dropping it entirely is wrong.

**The named must-pass shape**: target listing for `q=Strategic Technology Lead` moved 50 → 13 (post-defect-fix) → **1** (post-tuning). User-verified in the live UI.

**Per-query before/after** for the calibration set (10 queries): 5 moved to perfect NDCG@10 = 1.000; no regressions; the catastrophic miss (`stratumD_q04 "Operations Manager"`, where the one labelled-relevant listing was at rank 13) improved to NDCG = 0.289 (relevant listing now in top-10).

### 22.5 Limitations + follow-ups

Three things the calibration can't fix because they're not weight-tunable:

- **FTS5 word-bag matching surfaces tangential descriptions on multi-common-word queries.** Filed as [#94](https://github.com/Ubeydu/imaginejobs/issues/94). Top-15 for `Strategic Technology Lead` correctly puts the target at rank 1 but includes "Business Development Representative" at rank 7 — its description contains the three query words scattered across body copy. Fix candidates: phrase matching, common-word handling, aggressive column-weight boost, NEAR-proximity scoring. V2-level work.
- **Freetext curve shape may be suboptimal.** The current `1 - 1/(1+|x|)` was chosen as the minimum-change un-inverter, not as the optimal mapping. Steeper curves may discriminate strong-vs-medium matches better. Out of scope for #85; deferred.
- **Stratum-A failures on generic-vocabulary titles.** Two of the original 40 sample queries (`Specialist Product Engineering`, `IT Strategy Consultant`) had their source listing outside top-50 — the title words are too common in the corpus for the term-matching layer to surface the exact match. Same class of issue as #94.

Spinoff issues filed during the work: [#90](https://github.com/Ubeydu/imaginejobs/issues/90) (worktree script silently breaks Composer autoloader — surfaced during debugging in Increment 2a), [#94](https://github.com/Ubeydu/imaginejobs/issues/94) (FTS word-bag limitation).

### 22.6 #94 — FTS word-bag fix (two-mode sanitizer + smart empty state)

Follow-up to §22.5's first bullet. #94 shipped a two-mode `FtsQuerySanitizer` that fixes the word-bag noise problem at the retrieval layer, not the scorer layer. Plus #104 (the Laravel-developer mismatch surfaced during verification) is closed by the same PR via a smart empty-state recovery mechanism. Full investigation trail in [docs/investigation/issue94_baseline.md](investigation/issue94_baseline.md) and [docs/investigation/issue94_postfix.md](investigation/issue94_postfix.md).

#### Two-mode retrieval design

Multi-word candidate queries are now split by SYNTAX into two retrieval modes:

| Input shape | Mode | FTS5 expression |
| --- | --- | --- |
| 2+ words, no comma | **Phrase mode** | `"phrase" OR NEAR("w1" "w2" …, 100)` |
| Contains `,` (2+ resulting tokens) | **Keyword mode** | one phrase-literal per comma-delimited chunk, AND'd |
| 1 word | unchanged | `"w"` |
| 0 word tokens | unchanged | NO_MATCH sentinel |

Phrase mode is the default — it forbids matches where the typed words are scattered across unrelated paragraphs in description text. Keyword mode is the explicit opt-in for scattered-keyword intent ("react, lead, ai native"). Keyword mode treats each comma-separated chunk as its own phrase literal (so `react, machine learning` means react AND "machine learning" as a phrase, not react AND machine AND learning).

**No silent word-bag fallback when phrase mode returns zero.** The page surfaces an empty state with educational tips rather than degrading to LinkedIn-style any-word-anywhere matching — see "Smart empty state" below. Per [design-principles.md §3 + §11](design-principles.md): honest empty state over engagement-driven noise.

#### NEAR distance calibration (N=50 → N=100)

The NEAR distance — how far apart query words can sit in the indexed text and still count as a match — was calibrated against the live corpus in two passes:

- **Increment 1 (initial spike, N=50)**: read-only SQL probes against the named must-pass `Strategic Technology Lead`. At N=50, NEAR matches were tight role-shape neighbors (Country IT Director, Technology Sales Senior Manager) while description-only noise (the "Business Development Representative" tangential at #94's named must-pass) was excluded even at N=1500. N=50 picked initially.
- **Increment 5 (harness re-calibration, N=100)**: the Phase 6 NDCG harness re-run at N=50 showed regressions on multi-word labelled queries. Per-query analysis revealed `Maintenance Planner` labels included "Maintenance Engineer" titles where the words appeared 50–100 trigrams apart (typical *"as a Maintenance Engineer, you will plan…"* sentence shape). NEAR(100) recovered all 11 labelled listings cleanly. N=200 starts pulling in clearly irrelevant matches (analog hardware engineers for the strategic-technology query); N=100 is the sweet spot. The BDR tangential remains absent at N=100 (verified up to N=1500), so the #94 acceptance criterion still holds.

#### Smart empty-state (#104 fix folded into #94)

While verifying #94, a separate UX gap surfaced as [#104](https://github.com/Ubeydu/imaginejobs/issues/104): `q=laravel developer` finds zero jobs in FTS (no listing has those words near each other), but `Tech: Laravel` filter has 4 matches via the Phase 4 concept-aware extractor. The token-based search and concept-based filter answer different questions; the UI didn't bridge the gap.

The fix: a new `EmptyStateTips` PHP class wired through `SearchService` → `ResultsController` → Inertia props → `SearchTips.vue` component, surfacing structured tip suggestions on any zero-result page. Three tip kinds (priority order):

1. **`tech_filter_suggestion`** — any tokenized word matches `tech_terms.canonical_name` (case-insensitive exact) AND applying that Tech filter would yield ≥1 result. Carries term name, count, pre-built URL.
2. **`try_keyword_mode`** — phrase mode was used and returned zero. Suggests the comma-separated equivalent so the candidate can fall back to keyword mode.
3. **`chunk_not_found`** — keyword mode was used and one multi-word chunk has no phrase match in the corpus. Suggests splitting that chunk.

Each tip renders as a one-line nudge with a clickable Inertia `<Link>` to the suggested URL. Tip detection runs only when total === 0 (cheap), via a few extra sub-10ms COUNT queries.

The architecture is extensible: future tip kinds (role-keyword detection, synonym expansion, fuzzy typo correction) plug in as new `kind` discriminator values without breaking existing consumers.

#### Proactive mode discovery — caption under the search input

The smart empty state is reactive: it only teaches the comma syntax when the candidate's query happens to return zero. A candidate whose phrase queries always succeed will never see the tip and so won't know keyword mode exists. Closed alongside #94 with a one-line italic caption rendered directly under the search input by `SearchBox.vue`:

> *Use commas to search for multiple keywords: `react, lead, ai`.*

The phrasing focuses on the **benefit** of using commas (search by multiple keywords at once) rather than describing the default behavior (which the candidate is going to do anyway). Persistent, no state machinery, low visual weight (newspaper-of-record register — font-display italic, small, mono-styled example). Teaches once and then fades into the page chrome.

#### Acceptance signal: browser verification, 8 queries

Locked-in primary acceptance signal is hand-comparison of the 8 baseline queries before vs. after. Eight before-screenshots in [issue94_baseline.md](investigation/issue94_baseline.md); eight after-screenshots transcribed in [issue94_postfix.md](investigation/issue94_postfix.md). Headline result-count reductions:

| Query | Baseline | Post-fix | Δ |
| --- | ---: | ---: | --- |
| `strategic technology lead` | 614 | **12** | −98% |
| `engineering manager` | 938 | **183** | −80% |
| `product owner` | 1,156 | **339** | −71% |
| `data scientist` | 163 | **127** | −22% |
| `python` (single-word safety) | 1,011 | **1,011** | **identical ✓** |
| `kubernetes engineer` | 268 | **38** | −86% |
| `Werkstudent Marketing` | 50 | **12** | −76% |
| `Chef de projet` | 101 | **60** | −41% |

The single-word safety net (`python`) is byte-identical to baseline — the single-word code path is unchanged. Multi-word queries shed 22–98% of word-bag noise per query, in every case while keeping the genuinely-relevant titles at the top. The named must-pass "Business Development Representative" mechanically vanishes from the `Strategic Technology Lead` top-10. Per-query before-vs-after rank tables in `issue94_postfix.md`.

#### Phase 6 NDCG harness verdict + label-rot finding

The Phase 6 NDCG harness ([§22.4](#224-results)) was re-run as a secondary acceptance signal. Apples-to-apples on today's corpus:

| Set | Pre-fix (today) | Post-#94 N=100 + re-labelled | Net Δ |
| --- | ---: | ---: | --- |
| Calibration | 0.848 | **0.779** | −0.069 |
| Held-out | 0.354 | **0.302** | −0.052 |

The remaining gap decomposes cleanly:

| Mechanism | Affected queries | Status |
| --- | --- | --- |
| Pure proximity (NEAR(50) too tight) | `Maintenance Planner` | Fixed by N=100 widening (-0.222 → unchanged) |
| Pure ranking change (new top-10 surfaces unlabelled-but-relevant titles) | `Software Engineer`, `Team Lead` | Fixed by re-labelling (Software Engineer: 0.616 → 1.000; Team Lead: 0.000 → 0.485) |
| **Broken labels: pointer-at-vanished-listings** | `Operations Manager`, `Sales Manager + DE`, `Data Scientist` | **Not fixable in this ticket** — labels point at listings deleted/polluted/dedup-collapsed since Phase 6 |

**Excluding the three broken-label queries, calibration NDCG is 0.943 pre-fix vs 0.941 post-fix — statistically flat.** The fix has not regressed quality on any query whose labels are still valid.

The broken-label finding is documented as [#105 (label rot in scorer_phase6 labels)](https://github.com/Ubeydu/imaginejobs/issues/105) and is independent of #94. Future harness runs against any ranking change will appear to "regress" on those three queries until they're re-labelled against today's corpus.

#### Tooling additions reusable beyond #94

Three Python scripts added to `pipeline/` for the harness workflow, designed to be reusable for #105 and any future scorer calibration:

- `scorer_phase6_render_xlsx.py` — converts a bench-output JSONL to one .xlsx file per query, matching the Phase 6 filename convention (`NN_stratum_slug.xlsx`).
- `scorer_phase6_read_xlsx_labels.py` — reads the labelled .xlsx files back into a labels JSONL. Detects `y` markers in the `relevant?` column.
- Both scripts use `openpyxl` (already in the pipeline venv). Workflow: render → user labels in Excel → read back → merge with existing labels → re-run scoring.

#### Files changed

PHP:

- `web/app/Imagine/Search/FtsQuerySanitizer.php` — two-mode logic, NEAR_DISTANCE=100, `wasPhraseModeUsed()` method
- `web/app/Imagine/Search/EmptyStateTips.php` — new class, 3 tip kinds with structured output
- `web/app/Imagine/Search/SearchService.php` — `EmptyStateTips` dependency, `empty_state_tips` in return envelope
- `web/app/Http/Controllers/ResultsController.php` — `searchTips` Inertia prop

Vue:

- `web/resources/js/components/SearchTips.vue` — new component, renders the three tip kinds
- `web/resources/js/pages/Results.vue` — `searchTips` prop, renders `<SearchTips>` in empty-state block

Tests (Pest):

- `web/tests/Unit/Search/FtsQuerySanitizerTest.php` — expanded from 6 to 18 tests
- `web/tests/Unit/Search/QueryBuilderTest.php` — updated binding assertion
- `web/tests/Unit/Search/SearchServiceLiveCorpusTest.php` — new dependency + empty-state-tips assertion
- `web/tests/Unit/Search/EmptyStateTipsLiveCorpusTest.php` — new live-corpus test suite (13 tests)

Tooling:

- `pipeline/scorer_phase6_render_xlsx.py` — new
- `pipeline/scorer_phase6_read_xlsx_labels.py` — new

Docs:

- `docs/investigation/issue94_baseline.md` — frozen "before" state (8 queries)
- `docs/investigation/issue94_postfix.md` — frozen "after" state (8 queries) + per-query diff vs baseline

### 22.7 #107 — FTS trigram substring-noise measurement (research-only)

The FTS5 `trigram` tokenizer picked in #29 (to catch German-compound substrings like `bote` → Postbote and `kube` → Kubernetes) has a known trade-off: trigram has no word boundaries, so `react` matches inside `reactive` / `reactor` / `Bioreactor`, `rust` inside `trust` / `industry` / `robust`, etc. #107 quantified the trade-off corpus-wide. Research-only this issue; fix queued for follow-up.

**Methodology.** For each term in `tech_terms.canonical_name` (~389 entries) plus 10 common-English probes (`lead`, `next`, `back`, `spring`, `rust`, `data`, `ops`, `test`, `art`, `lab`), ran FTS5 `MATCH '"<term>"'` against the active-corpus listings (`is_canonical=1 AND is_deleted=0 AND is_polluted=0`), then for each hit row applied Python regex `\b<term>\b` (case-insensitive) over `title` + `description_text` + `indexed_org_name`. `word_bounded` = rows where the regex matched in any field; `noise_pct = 1 − word_bounded / fts_hits`. Tight measurement — not the conservative LIKE estimate the #107 issue body uses (small per-term diffs are the methodology improvement, not corpus drift). Full per-term table + methodology lives in [investigation/fts_trigram_noise.md](investigation/fts_trigram_noise.md).

**Headline measurements (active corpus, ~13,281 listings).**

| Bucket | Threshold | Tech-terms (n=270 with ≥1 hit) | General-English (n=10) |
| --- | --- | ---: | ---: |
| catastrophic | ≥90% noise | 23 | 5 |
| significant | 50–90% | 18 | 2 |
| moderate | 20–50% | 25 | 1 |
| clean | <20% | 204 | 2 |

Plus 99 multi-word tech_terms skipped (`Machine Learning`, `Next.js`, etc. — structurally lower noise risk under #94's phrase + NEAR(100) mode), 7 invisible to trigram (`C`, `R`, `Go`, `Qt`, `S3`, plus `C#` / `C++` which tokenize to single-char `C`), and 13 with zero corpus hits.

**The catastrophic class is wider than the #107 issue body's 9 named terms.** Beyond the named `rust` (98.1%) / `scala` (96.9%) / `react` (34.1% — moderate) / `vue` (47.5%) / `java` (34.1%) / `spring` (35.9%) / `swift` / `ruby` (clean) / `go` (invisible), the catastrophic bucket also contains load-bearing tech-vocab a candidate would actually search for: `Git` 94.8% (matches `digital` / `agile` / `logit`), `iOS` 97.0%, `Unity` 95.5% (matches `community` / `opportunity` / `immunity`), `NET` 94.4% (matches `internet` / `magnet` / `planet`), `RAG` 99.3%, `ROS` 99.8%, `RDS` 99.4%, `NIST` 97.2%, `ARM` 97.2% (matches `alarm` / `harm` / `farm`), `Ktor` 97.5%, plus `Onit` 100% (matches `monit-or` / `monit-oring`).

**General-English finding: NOT a tech-only problem.** Short 3–4-letter common nouns are universally catastrophic by the same mechanism. `lab` 98.7% (matches inside `available` / `collaborate` / `establish`), `art` 94.0% (`part` / `start` / `smart` / `depart`), `back` 92.7% (`feedback` / `background` / `tackle`), `ops` 94.0% (`operations` / `develops` / `shops`), `rust` 98.1% (`trust` / `robust` / `industry`). Trigram indexes every length-3 substring, so any 3-letter word that's also a common morpheme inside longer words inherits noise. Tech-vocabulary just happens to include many such brands. Longer words stay clean (`data` 11.3%, `next` 2.4%).

**Top-of-page damage is the load-bearing finding.** The noise isn't a long-tail problem — it dominates the top of results page. Empirical top-5 sample (bm25-ranked with the live `QueryBuilder` column weights `title=10, body=1, org=5`):

| q | Real in top 5 | Top-5 dominated by |
| --- | --- | --- |
| `Git` | **0 / 5** | Internship Digital Marketing / Chief Digital Officer / etc. |
| `lab` | **0 / 5** | (Senior) Manager Labour Relations / Collaborateur Chargé Des Stocks |
| `iOS` | 2 / 5 | Spanish "Precios / Concesionarios" tangentials at rank 1, 2 |
| `rust` | 1 / 5 | Trust Monitoring × 2, Thrust Vector, Trust & Safety |
| `scala` | 1 / 5 | "Scalable Capital" (company name) × 3, "Scalable Deployment" thesis |
| `react` | 3 / 5 | Bioreactor + Reactivations at rank 4–5 |

The candidate searching for Git skills currently sees ZERO actual Git/version-control roles in the top 5; same for `lab`.

**Empirically validated fix path: secondary `unicode61` FTS5 index, rank-blended with trigram.** Built an in-memory `unicode61` index over the active corpus (2.2s for 13,281 listings; per-query latency 5–92ms blended) and simulated tier-1 (unicode61 hits) + tier-2 (trigram-only hits) ranking. Catastrophic top-5 results post-blend:

| q | BEFORE | AFTER (simulated) |
| --- | :---: | :---: |
| `rust` | 1/5 real | 3/5 real |
| `scala` | 1/5 | **5/5** |
| `react` | 3/5 | **5/5** |
| `iOS` | 2/5 | **5/5** |
| `Git` | 0/5 | **5/5** |
| `lab` | 0/5 | **5/5** |

Regression check: `bote` / `kube` / `gres` (the #29 German-compound wins) preserved byte-identically — unicode61 returns zero for these, so the entire result set falls through to trigram tier-2 unchanged. Clean terms (`Python`, `Kubernetes`, `Terraform`): 5/5 real before and after; minor top-5 reordering on Python/Terraform because trigram and unicode61 score equally-relevant matches with slightly different IDF/frequency calculations (not a quality regression).

**Rank-blending is the load-bearing choice, NOT zero-hit routing.** A candidate typing `postgres` gets 110 trigram hits / 26 word-bounded — the 84 "noise" rows actually contain `PostgreSQL` (substring without word boundary). Routing ("fall back to trigram only when unicode61 returns 0") would never fire here (unicode61 returns 26, non-zero) and silently lose 84 legitimate PostgreSQL matches. Rank-blending keeps both: the 26 word-bounded `Postgres` matches rank above the 84 substring-bridged `PostgreSQL` matches, but both surface.

**Known follow-up considerations (carry to the fix issue).**

- `NEAR(100)` calibration. Under trigram, `NEAR(100)` ≈ 100 trigrams ≈ ~25 words; under unicode61, it means 100 actual words. The unicode61 NEAR window is effectively ~4× wider, sweeping more candidates per multi-word query (86 vs 38 under blend for `kubernetes engineer`). The #94-calibrated distance applies to trigram tokens; unicode61 likely needs its own value (~25–30) and a re-run of the [scorer_phase6_calibration](investigation/scorer_phase6_calibration.md) NDCG harness to validate.
- Tier-2 visibility floor. The simulation used aggressive rank-blending (any unicode61 hit > any trigram-only hit). For queries with very few unicode61 hits and lots of trigram-only candidates, the candidate may want the tier-2 tail visible on page 2+; tunable via a per-tier limit or scorer weight.
- Real-word-wrong-domain noise NOT addressed. The `rust` AFTER (3/5, not 5/5) surfaces that two Czech business descriptions contain the noun "rust" tangentially. Word-aware matching cannot disambiguate the English noun from the programming language. Solving requires semantic / context-aware ranking (role-classifier weights, query-intent detection, embedding similarity) — squarely a V2 problem. The fix takes substring noise (~1,672 of 1,704 Rust results wrong) down to real-word noise (~2 of 32 results tangential): a ~50× improvement, not perfection.

**Adjacent free wins.** Unicode61 indexes the #29 two-char trade-off tokens (`Go`, `C`, `R`, `Qt`, `S3`) as full tokens — Option A fixes them as a side-effect. The `Git → Digital` / `lab → Labour` / `Onit → Monit-or` general-English class disappears entirely under rank-blending.

**Status.** Research-only this issue; fix shipped in [#116](https://github.com/Ubeydu/imaginejobs/issues/116) per the recommendation above.

### 22.7.1 #116 — rank-blended unicode61 + trigram index, post-fix verification

Shipped in [#116](https://github.com/Ubeydu/imaginejobs/issues/116). Three load-bearing changes:

- **New `listings_fts_word` FTS5 virtual table** (`tokenize='unicode61'`, default diacritic folding ON) alongside the existing `listings_fts` trigram index. Migration `2026_05_26_100139_add_unicode61_fts_index_to_listings.php`; populated by `ImportImagineData::rebuildFts()` in the same SELECT-INSERT pass. ~+120 MB on the SQLite file at corpus scale. Sanity probes in the import command print both tokenizers' counts side-by-side for the standard probe queries.
- **`QueryBuilder::fromAndFts()` issues both MATCH queries as a UNION ALL** with a derived `fts_tier` column — tier 1 = unicode61 hits, tier 2 = trigram hits deduped against tier 1 via `NOT IN`. Each listing appears in exactly one tier (tier-1 wins ties), so the result set is the union of both indexes with strict tier ordering possible at the scorer layer. Bindings grew from 4 to 9.
- **`FtsQuerySanitizer::toMatchExpression()` takes a tokenizer hint** that selects the NEAR distance: trigram keeps NEAR(100) from #94, unicode61 gets NEAR(25) (the word-equivalent picked from §6 above; Phase 6 NDCG harness re-calibration is queued as a follow-up). Token shape is otherwise identical across tokenizers, so the two MATCH expressions are byte-identical for single-word and keyword-mode inputs and differ only in the NEAR constant for multi-word phrase mode.
- **`CompositeScorer::componentFreetext()` adds a `TIER_1_BONUS = 1000.0`** to tier-1 rows' normalized freetext output. Bonus magnitude is well above the bounded composite ceiling (every other weighted component is in `[0,1]` with weights ≤ 3.0), so SearchService's existing `usort` produces strict tier ordering for free — no sort-code changes needed. Rows hand-built by tests without an explicit `fts_tier` default to tier 2 (no bonus), preserving pre-#116 test behavior.

**Empirical post-fix top-of-5** (manual spot-checks via the live UI with `languages=[]` opt-out filter, candidate-friendly):

| Query | Pre-#116 top-5 real | Post-#116 top-5 real | Delivered via |
| --- | :---: | :---: | --- |
| `Git` | 0 / 5 (5× Digital Marketing) | 5 / 5 | tier-1 |
| `lab` | 0 / 5 (5× Labour Relations / Collaborateur) | 5 / 5 | tier-1 |
| `scala` | 1 / 5 (3× Scalable Capital, 1× Scalable Deployment) | 5 / 5 | tier-1 |
| `iOS` | 2 / 5 | 5 / 5 | tier-1 |
| `rust` | 1 / 5 (4× Trust/Thrust noise) | 2 / 5 (3× Czech `růst` pollution — see caveat below) | tier-1 (mixed) |
| `react` | 3 / 5 (Bioreactor + Reactivations) | 5 / 5 | tier-1 |
| `bote` (#29 win) | 5 / 5 Postbote | 5 / 5 Postbote (byte-identical) | tier-2 fallthrough |
| `kube` (#29 win) | 5 / 5 Kubernetes | 5 / 5 Kubernetes (byte-identical) | tier-2 fallthrough |
| `postgres` (synonym bridge) | mixed Postgres + PostgreSQL | tier-1 fronts `Postgres`, tier-2 carries `PostgreSQL` slice intact | both tiers |

**Re-running `research/fts_trigram_noise/scan.py` post-fix.** The scan probes `listings_fts` (trigram) alone — that index is byte-identical post-fix because we only added a new sibling table, never modified the trigram one. Re-run confirms the §2 noise table is unchanged. The fix's effect lives at the query layer (rank-blending), not the index layer, so the scan can't measure it directly. The candidate-facing improvement is captured by the live-corpus Pest tests in `tests/Unit/Search/SearchServiceLiveCorpusTest.php` (`#116:` block — top-result-is-tier-1, #29 wins survive via tier-2, strict tier ordering invariant, synonym-bridge tier-2 fallthrough).

**Carried-forward V2 limitation: real-word-wrong-domain noise still bites `rust`.** SQLite FTS5's `unicode61` tokenizer applies diacritic folding by default — Czech `růst` (= "growth", common HR boilerplate) tokenizes as `rust`, so a `MATCH '"rust"'` against tier 1 finds 85 corpus listings, 0 of which contain the literal byte sequence `rust`. They all contain `růst` / `růstu` / `narůst` (career-growth phrasings at Allianz CZ, DHL CZ, etc.). With folding ON (the V1 default), 3 of the top-5 `rust` results are these Czech-growth false positives. Same mechanism applies in principle to German `Rüstung` → `Rustung`, French `cafe` ↔ `café`, etc. — though only Czech `růst` empirically bit us in spot-checks.

The simple `remove_diacritics=0` switch-flip removes the Czech `růst` pollution from `rust` but **also removes a candidate-friendly feature**: a French migrant typing `developpeur` from a non-EU keyboard currently finds `Développeur` jobs via diacritic-folding, and there are at least four legitimate `Développeur` titles surfaced that way in the live corpus (verified 2026-05-26). Trigram tier-2 cannot rescue these — trigram tokenizes on Unicode characters not bytes, so `cafe` ≠ `café` under trigram either. The trade-off is symmetric: kill diacritic folding → gain `rust` cleanliness, lose `developpeur` / `geschaftsfuhrer` / etc. ergonomics. The V1 decision (this PR) is **ship with folding ON**: `rust` 2/5 real is still a net improvement over the pre-#116 1/5 real, and the wins on `Git`/`lab`/`scala`/`iOS`/`react` are uncontested. The Czech-`růst` slice for `rust` joins the same V2 bucket as #107 §6's "real-word-wrong-domain" caveat — solving it cleanly needs semantic / query-intent / per-language-context ranking, not another tokenizer tweak.

**Adjacent free wins delivered.** Unicode61 indexes the #29 two-char trade-off tokens (`C`, `R`, `Go`, `Qt`, `S3`) as full tokens — searching for `Go` or `Qt` now returns word-bounded matches via tier 1 (was: zero hits under trigram because trigram needs ≥3 characters). The general-English `Git → Digital` / `lab → Labour` / `Onit → Monit-or` class disappears entirely at top-of-page under rank-blending.

**Deferred follow-ups (carry forward).** (a) Phase 6 NDCG harness re-calibration against the labelled-query set with NEAR(25) for unicode61 — the value picked from #107 §6 is a reasoned word-equivalent of trigram's NEAR(100), not a measured optimum, and label-rot caveats from [#105](https://github.com/Ubeydu/imaginejobs/issues/105) apply to the harness baseline. (b) Tier-2 visibility floor tuning — page-1 with perPage:20 is correctly all-tier-1 for queries where tier-1 has ≥20 hits, and the candidate may want some tier-2 surface for low-tier-1 queries; tunable via a per-tier limit or scorer-weight blend if it ever bites. (c) `EmptyStateTips::phraseExistsAnywhere()` still probes `listings_fts` (trigram) only — that's the right answer for "does this phrase appear anywhere in the corpus?" since trigram is strictly more permissive, but worth a re-look if tip-quality starts mismatching tier-1 reality.

**Post-merge refinements (zero-behavior-change refactors landed in the same PR).** Two bookkeeping refinements that exist so adding a future third tokenizer is a one-line edit, not a tour of grep-and-replace: (a) a backed string enum `App\Imagine\Search\FtsTokenizer` with cases `Trigram` (= `'trigram'`) and `Unicode61` (= `'unicode61'`) replaces the string-constant pair previously on `FtsQuerySanitizer`. `toMatchExpression()` now takes a `FtsTokenizer` parameter instead of a string; `nearDistanceFor()` uses a `match` expression. (b) An `ImportImagineData::FTS_TABLES` private constant maps `<fts-table-name> → <tokenizer-label>` and drives both the dual-index SELECT-INSERT loop in `rebuildFts()` and the side-by-side probe block in `printSanityReport()`. Adding a future ascii-folded or language-stripped tokenizer is one new migration + one new entry in `FTS_TABLES` + one new enum case; the import loop and the sanity probes pick it up automatically.

**Empirical SQLite planner finding — NOT IN with FTS5 MATCH is already optimized, do not rewrite without measuring.** A code review on this PR flagged the tier-2 leg's `rowid NOT IN (SELECT rowid FROM listings_fts_word WHERE listings_fts_word MATCH ?)` as a potential per-row re-execution antipattern (recommended replacement: `LEFT JOIN listings_fts_word ON ... WHERE rowid IS NULL`). Verified empirically with `EXPLAIN QUERY PLAN` against the live corpus — wrong hypothesis. SQLite recognizes the subquery as uncorrelated and the FTS5 MATCH as deterministic; it produces `LIST SUBQUERY 2 ... CREATE BLOOM FILTER`, materializing the rowid set **once** and probing it per outer row through a probabilistic membership filter. The `LEFT JOIN ... IS NULL` rewrite produces `SCAN word VIRTUAL TABLE INDEX 0:=M3 LEFT-JOIN` — a per-row rowid lookup into the unicode61 index. Both shapes run sub-millisecond on a 110-row catastrophic query (`q=rust`) at corpus scale; the wall-clock difference is in the microsecond noise. The BLOOM FILTER is the planner's preferred handling. Future code reviewers / refactorers touching this hot-path SQL should re-run `EXPLAIN QUERY PLAN` before assuming a perf win — the visual shape of the NOT IN subquery is misleading.

## 23. Tech-stack exclude — ecosystem-aware sister expansion (#113)

The V1 tech **exclude** filter was literal: it hid a job only when the *exact* excluded canonical name appeared as `required` (`QueryBuilder::clauseTechExclude`, `NOT EXISTS … modality='required' … canonical_name IN (?)`). [#113](https://github.com/Ubeydu/imaginejobs/issues/113) made it **ecosystem-aware** — excluding a parent language also hides jobs carrying that language's precise framework/library "sisters," even when the bare language word was never extracted.

### The bug

A candidate excluding `Java` still saw listing **74688061** (*"developing software using a JVM language and Spring Boot (Kotlin is a plus)"*). Its Phase-4 terms were `Spring Boot` / `Spring` / `Kotlin` (all `nice_to_have`) and **no `Java` token**, so the literal exclude missed it. It is, in substance, a Java/JVM job. Same class exists for `PHP`→Laravel, `Python`→Django, etc.

### Leak analysis (the investigation #113 asked for)

Per-ecosystem **leak** = jobs carrying a *precise* sister but NOT the parent-language token. Measured against the active corpus (`is_canonical=1 AND is_polluted=0 AND is_deleted=0`, ~13.3k):

| Ecosystem | parent jobs | leak (precise sisters) | required | nice-only | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
| **Java** | 360 | 20 | 19 | 1 *(=74688061)* | clean |
| **PHP** | 45 | 2 | 2 | 0 | clean |
| **Python** | 1351 | 13 | 8 | 5 | clean |
| **C#/.NET** | 183 | 0 | 0 | 0 | clean (always co-occur) |
| **Ruby** | 59 | 0 | 0 | 0 | clean |
| **Kotlin** | 131 | 9 | 5 | 4 | clean |
| **Swift/iOS** | 54 | ~9 | few | few | clean *after dropping bare `iOS`* |
| **JS/TS** | 371 | 116 | 77 | 27 | **messy — deferred** |

### The load-bearing lesson: the danger is imprecise terms, not the relationship idea

The naive Java leak looked like 141 (48 nice-only) — but ~121 of those were **false positives from the bare `Spring` term** (the season / a company name) tagging Sales / Marketing / Customer-Care roles. Same disease elsewhere: bare **`iOS`** drove **46/46** Swift leaks (all ops/infra/security roles — "AWS Cloud Specialist", "Scrum Master", "Corporate Security"); bare **`React`** matches the English verb "react" (~22% of `React:required` tags are non-software roles — "SAP Sales Distribution Consultant", five "Airbus UAS Flight Test" roles; see [#119](https://github.com/Ubeydu/imaginejobs/issues/119)). With a **curated precise sister list** (drop `Spring`, `iOS`, `React`, `Compose`, `Composer`; no build tools), every clean ecosystem produces **zero measured false positives at either modality**. Precision lives in the curated list, not the modality gate. Two of the noise FPs also trace to description pollution — a related-jobs/sibling-title list bled into `description_text` (listing 50845153 → spurious `React`/`React Native`/`Java`), logged on [#89](https://github.com/Ubeydu/imaginejobs/issues/89).

### Design (locked decisions)

- **`App\Imagine\Search\TechRelationships`** — a pure, stateless, directed `parent → [precise sisters]` map; the single source of truth for both the SQL expansion and the UI hint. `expand(array $excluded): list<string>` (one-hop, deduped, drops self-excludes) + `map()`.
- **Directed, one-hop.** Excluding a PARENT (`Java`) pulls its children; excluding a CHILD (`Spring Boot`) pulls nothing. No transitive walk. `C# ⇄ .NET` is made reciprocal by listing each side's children explicitly.
- **Two-tier modality** (the calibrated decision): the directly-typed term stays **`required`-only** (a bare language listed nice-to-have is not a requirement — design-principles §4); expanded **sisters match `required` OR `nice_to_have`** (a precise framework even as nice-to-have signals the ecosystem). `mentioned_only` never excludes. This is what catches 74688061 (its Spring Boot is nice-to-have). Data showed precise sisters yield zero FPs at either tier, so the modality breadth is safe.
- **JVM languages stay independent (Option A).** `Spring Boot`/`Hibernate` → **Java** (not Kotlin); excluding Java hides Kotlin-on-Spring-Boot jobs (the user's framing: "JVM + Spring Boot is clearly Java"). Kotlin-specific libs (`Jetpack Compose`, `Coroutines`, `Koin`, `Ktor`) → **Kotlin**. Excluding Java does NOT auto-hide a pure-Kotlin/Android job with no Java frameworks; excluding Kotlin does.

### Curation, cross-reviewed and corpus-validated

The map was reviewed by ChatGPT (zero-context, fed the file + full vocabulary); every suggested add/remove was then **screened against the corpus** before acceptance (design-principles §13):

- **Added** `Reactor`, `RxJava`, `RxJava2` → Java (Java-named reactive libs; Kotlin has its own Flow), `Entity Framework` → C#/.NET (real EF-without-"Core" .NET signal). All tag only genuine dev roles.
- **Dropped** `Auto Layout` from Swift — all 4 of its no-`Swift` listings already carry `UIKit` (zero unique leak) and it's a weak Obj-C-usable concept. **Added** `Combine` (precise, proximity-guarded by Phase 4d #20).
- **Watchlist** (re-validate on future refreshes): `Coroutines` and `Vert.x` — JVM-wide concepts mapped to one parent by usage, not technical purity.
- **Borderline screened, kept** (all corpus-clean): `Hibernate`, `Flask`, `Pandas`, `jOOQ`, `Axon Framework`, `Blade`, `Eloquent`, `Sanctum`.

Shipped ecosystems: **Java, PHP, Python, Ruby, C#/.NET, Kotlin, Swift**. JavaScript/TypeScript is **absent by design** — its frameworks (React/Vue/Angular) straddle two parent languages and its flagship term is ~22% noise.

### Empirical impact

`exclude Java` (no language filter): active **13,281 → 13,062**. Of the 219 hidden, **202** literally required Java (unchanged) **+ 17** are the newly-caught ecosystem leaks — a precise, small blast radius matching the leak table, not a flood. Cross-ecosystem repros verified in-browser: **74688061** (Java, Spring Boot nice-to-have), **70492499** (Python, PyTorch/TensorFlow required), **76846348** (Swift, UIKit required), **74085540** (".NET", `.NET` required, title literally "Junior Software Engineer (.NET)").

### Transparency hint

`FilterOptionsProvider` exposes the map as `axisOptions.tech_relationships`; `FilterTechTypeahead.vue` renders an inline note under each excluded parent chip ("*Also hides the Java ecosystem: Spring Boot, Hibernate, …*") — design-principles §3 (surface honestly). Client-side, computed from the static map; no server round-trip.

### Deferred follow-ups (filed)

- [#119](https://github.com/Ubeydu/imaginejobs/issues/119) — bare common-word TECH_TERMS (`React`→verb, `Spring`→season, `iOS`→platform) lack proximity guards; affects the live include/exclude filter today (prior art #20). **Blocks #120.**
- [#120](https://github.com/Ubeydu/imaginejobs/issues/120) — JS/TS frontend ecosystem map (dual-parent + React-noise); blocked-by #119.
- [#121](https://github.com/Ubeydu/imaginejobs/issues/121) — apply the same `TechRelationships` expansion to the **include** filter — **SHIPPED**, with a broader modality than contemplated here (full-generous, not `required`-only sisters) plus strength-graded ranking and tech chips; see [§24](#24-tech-stack-include--full-generous-ecosystem-expansion-strength-graded-ranking-tech-chips-121).
- [#89](https://github.com/Ubeydu/imaginejobs/issues/89) — related-jobs/sibling-title description pollution (the 50845153 variant).

### Files

`app/Imagine/Search/TechRelationships.php` (new), `QueryBuilder::clauseTechExclude` (two-tier SQL), `FilterOptionsProvider::options` (`tech_relationships`), `FilterTechTypeahead.vue` + `FilterSidebar.vue` (hint). Tests: `TechRelationshipsTest` (13), `QueryBuilderTest` (collapse + expansion), `QueryBuilderLiveCorpusTest` (74688061 repro + directed-child), `ResultsPageFilterAxesTest` (prop present).

## 24. Tech-stack include — full-generous ecosystem expansion, strength-graded ranking, tech chips (#121)

[#121](https://github.com/Ubeydu/imaginejobs/issues/121) completed #113's symmetric half. After #113, the two tech filters contradicted each other: *excluding* `Java` hid the Spring-Boot-only JVM listing 74688061, but *including* `Java` did not surface it — `clauseTechInclude` was literal + `required`-only. The shipped fix is broader than the issue's framing in two deliberate ways, and grew two siblings (ranking + chips) the work surfaced.

### Modality decision — full-generous, base term included

`include X` surfaces any job where **X or an ecosystem sister** (per `TechRelationships`) appears at **`required` OR `nice_to_have`** — one uniform tier, a single IN-list (`QueryBuilder::clauseTechInclude`), simpler than exclude's two-tier shape. Two deliberate broadenings vs the issue's "likely `required`-only sisters" lean:

- **The directly-typed term also loosens to nice-to-have** — so the change affects every include term, not just the 8 ecosystem parents. The alternative (required-only sisters + required-only base) was rejected as incoherent: it would *hide* a Python-nice-to-have job while *showing* a Django-nice-to-have one.
- **Rationale (asymmetric harm, the user's framing):** include is *discovery* — a soft-Python job shown to a Python seeker costs nothing ("it is worse to hide things"); exclude is *avoidance* — a C#/.NET tool leaking to someone avoiding that ecosystem is the real violation, and #113 already guards it aggressively. Both filters land on `required OR nice_to_have` sisters, for opposite reasons.

Corpus deltas (active corpus, all-languages): include-`Java` 202 → **278**; include-`Python` 746 → **1,015**; `.NET` 54 → 139; `C#` 85 → 118. UI spot-check of the nice-tier extras informed the call (clean ML/data roles like "Senior Data Scientist" arrive alongside looser ones like an Angular-frontend role with Pandas-as-nice-to-have — acceptable for discovery per the asymmetric-harm rule).

### The ranking gap full-generous exposed — graded `tech_stack_match`

`CompositeScorer::componentTechStackMatch` was a flat `1.0` ("tech constraints satisfied by Layer 1") — among tech-filtered rows, ordering was effectively **recency-driven**. Full-generous without grading would top-rank a *recent* Django-nice frontend job over an older Python-required Senior Engineer. Fix: `TechMatchLoader::annotate()` runs inside `SearchService::search()` **pre-scoring over all matching rows** (separate grouped query — never a bound subquery in the hot SELECT, per the §20.10 positional-binding doctrine), tagging each row's strongest tier; the scorer grades `direct_required`=1.0 / `direct_nice`=0.7 / `sister_required`=0.5 / `sister_nice`=0.3 (uniform 1.0 when no include filter — the `role_match` pattern). Tier strings are public consts on `TechMatchLoader`, referenced (not retyped) by the scorer — the `FtsTokenizer` lesson (§22.7.1).

**Ranking verification** (full include-Python walk, 1,015 rows through the live service): tier medians **396 / 821 / 970 / 998** (direct_required → sister_nice); ranks 1–190 are 100% direct_required; cross-tier inversion rate **14%** — the blend's other components (description_quality 0.3 > the tech deltas, sponsorship 0.2, recency 0.1) doing intended work. Strong-first is a strong tendency, not an invariant; `score_breakdown` still has no UI (explainer mode remains unshipped). The Phase 6 NDCG harness was NOT re-run (label rot, [#105](https://github.com/Ubeydu/imaginejobs/issues/105)); the tech weight stays 0.2 pending recalibration.

### Hybrid tech chips — results cards + detail page

Folded in after the user spotted that tech tags were filter-only (never shown anywhere in V1 — `ResultCard`'s chip code shipped dormant in FE-4). `TechMatchLoader::attachChips()` runs **post-pagination** (≤per_page rows, every search, NOT gated on tech_include) and attaches `tech_chips` = the job's **full** extracted stack (`required` + `nice_to_have`; `mentioned` never chips), ordered **matched-terms-first** (by tier) → unmatched required (A–Z) → unmatched nice (A–Z). `ResultCard` renders them capped at 5 with a now-functional `+N more` ⇄ `show less` toggle (the dormant FE-4 TODO span was a false affordance — `cursor-pointer`, no handler); the detail page renders the full list as a "Tech stack" labelled row above § 02 Description (`JobController` → `TechMatchLoader::chipsFor()`, reusing the page's Industries chip idiom — no new styling). `ClusterCard` has no chip surface — accepted for V1 (cluster heads are template-family retail/logistics dupes).

**De-assertiveness decision (user call, design-principles §13 applied):** an initial modality styling — nice-to-have chips dimmed/italic with a required/nice tooltip — was built and then **removed**: the required-vs-nice split is Phase-4 *inference* (82.1% 3-bucket accuracy, §17), not something HR declared, and an unexplained font split asserts a confidence the data doesn't carry. Chips render uniform; the modality distinction survives only invisibly (chip *order* + ranking), the same posture as role-confidence grading.

### Single-source guards (simplifier pass)

`TechRelationships::withSisters()` is the one definition of "directs ∪ sisters", consumed by `clauseTechInclude`, `clauseTechExclude` (required tier), and `TechMatchLoader::annotate` — drift between the SQL IN-list and the annotation whitelist would surface rows that annotate to `null` and silently score 0.3, with no failing test (the #86-class hazard; [#120](https://github.com/Ubeydu/imaginejobs/issues/120)'s JS/TS map lands on top of this). Chip buckets derive arithmetically from `TIER_RANK` (no mirrored table).

### Deferred / carried forward

- **`matched_tech`** (per-row matched terms, strongest-first) is emitted by `annotate()` with no production consumer yet — kept deliberately as groundwork for the future per-row explainer UI.
- **#120 (JS/TS ecosystem)**: its map entries will flow through `withSisters()` into both filters automatically; the include-modality question for noisy JS terms is #120's to re-open.
- **Tech weight calibration**: graded tech_stack_match shifts composite scores for tech-filtered queries; fold into the next Phase 6 NDCG re-run (post-#105 relabel).

### Files

`app/Imagine/Search/TechMatchLoader.php` (new — `annotate` / `attachChips` / `chipsFor`, public `TIER_*`), `TechRelationships::withSisters` (new helper), `QueryBuilder::clauseTechInclude` (full-generous expansion), `CompositeScorer::componentTechStackMatch` (graded), `SearchService::search` (both loader passes), `JobController` (detail-page `techStack` prop), `ResultCard.vue` (chips + expand toggle), `Results.vue`, `JobDetail.vue` (§ 02 "Tech stack" row), `FilterTechTypeahead.vue` + `FilterSidebar.vue` (include-side "Also includes …" hint). Tests: `TechMatchLoaderLiveCorpusTest` (9), `CompositeScorerTest` (graded + uniform), `QueryBuilderTest` / `QueryBuilderLiveCorpusTest` (expansion + 74688061 repro), `SearchServiceLiveCorpusTest` (strength annotation, ordering acceptance, chips on every page), `JobDetailRoutingTest` (techStack prop contract).

## 25. The raw per-job HTML archive — measured and retired

`research/filtered_crawl/per_job/` held a `.html` and a `.json` for every crawled job: **49,915 pairs, 7.07 GB of HTML against 0.72 GB of JSON**. The HTML was retired on 2026-08-03. This section records what it was for, the measurements that justified removing it, and the staged verification, so the decision doesn't have to be re-derived.

### What the HTML was actually for

Two functions, one real and one latent.

**Real, and continuous from the initial commit until 2026-08-03**: it was half the crawler's cache-hit predicate. [`research/filtered_per_job.py`](../research/filtered_per_job.py) skipped a job only when `html_path.exists() and json_path.exists()`. Its *existence* was load-bearing; its *contents* were never read by anything. Grep confirms the only `.html` references in the repo were this script writing it plus one summary counter.

**Latent, never exercised**: raw source for re-extraction. The extractor is one regex plus a fixed path (`__NEXT_DATA__ → props.pageProps.initialState.jobs.currentJob`). If Getro restructured that tree, keeping raw pages would in principle let you re-extract historical records without re-crawling — which matters because ~20k crawled jobs are no longer on the board and cannot be re-crawled at all.

No commit message or doc ever recorded a decision to keep it. It dates from the initial scaffolding commit (2026-04-28) and the script is simply *named* an "HTML fetcher", with the JSON framed as the by-product. Inference, not established fact: the archive accumulated as a side effect of the usual save-page-then-parse scraper shape rather than as a deliberate choice.

### Why the latent function turned out to be empty

Measured on real corpus files rather than assumed:

| Measurement | Value |
| --- | --- |
| Raw page size | ~143 KB |
| `props.pageProps.initialState` (whole Redux tree) | **11.8 KB** |
| …of which `jobs.currentJob` (fully captured in the `.json`) | **9.9 KB (84.4%)** |
| Every other `initialState` slice | empty scaffolding — `[]`, `None`, `False`; largest is 0.3 KB of nulls |
| Remainder of the page | ~131 KB of markup, inline CSS, script tags, nav chrome |

So a future state-tree change could break *future* extractions (fixable in code, applied to fresh crawls) but could never recover data the JSON lacks — because `currentJob` is captured whole, all 27 fields per [§4](#4-per-job-page-schema-camelcase-2627-fields).

### The one plausible counterexample, and why it dissolved

The page carries a **Google-for-Jobs `application/ld+json` `JobPosting` block**, present in every sampled file, and it includes **`validThrough`** — an expiry date. That looked significant, because `expiresAt` and `closedAt` are **0% populated** in the extracted JSON, and [data-fields.md](reference/data-fields.md) records that as blocking any V1 freshness filter.

It is not signal. Measured across 139 files spread through the corpus: **`validThrough` is exactly the crawl date + 90 days**, with only **7 distinct values**, one per crawl batch. It is an SEO placeholder Getro computes at render time, derivable from the file's own mtime.

**Methodology note worth keeping.** The first pass measured `validThrough − datePosted`, found 42 distinct deltas, and concluded "varies, may be real". That was the wrong lens: the deltas varied only because `datePosted` varied, while the `validThrough` values themselves were clustered. Measuring against the crawl date instead made it obvious. When testing whether a field is derived, difference the candidate against the thing you suspect *generates* it, not against another varying field.

The remaining JSON-LD keys (`title`, `description`, `datePosted`, `hiringOrganization`, `jobLocation`) restate `currentJob`; `baseSalary` has null currency and bounds, and `employmentType` is `[]`, matching the 0%-populated `employmentTypes` note in [§5](#5-field-populated-rates-1020-job-stratified-sample-with-full-corpus-updates).

### Why the JSON is kept forever

The inverse question has a hard number behind it. **Between 70% and 80% of the ids in every hand-labelled ground-truth set now point at jobs the board has removed:**

| Labelled set | Cases | Still active | Still on disk |
| --- | ---: | ---: | ---: |
| Phase 9 candidate-utility (held-out) | 231 | 69 (30%) | **231 (100%)** |
| Phase 4 tech-stack validation | 100 | 21 (21%) | **100 (100%)** |
| Phase 3 role acceptance | 50 | 10 (20%) | **50 (100%)** |

The per-job JSON is the only reason those sets are still runnable. Deleting them would not merely discard old job ads; it would retroactively destroy the ability to re-run or re-verify Phase 1, 2, 3, 4 and 9 calibration, at a replacement cost of hand-labelling hundreds of fresh cases. At ~50% monthly churn (see the 2026-08-02 callout at the top of this file) any *new* labelled set will be ~70% dead within three months, so the archive is what makes calibration repeatable at all. It is 0.72 GB and is now backed up out-of-repo (`../imaginejobs-backups/per_job_json.<timestamp>.tar.gz`, 198 MB compressed, restore-verified) — it had never been backed up before 2026-08-03 despite being irreplaceable.

### Verification, and the trap in it

Retirement ran as a staged experiment rather than a delete. Quarantine was `os.rename` into a sibling directory on the same filesystem: instant, no extra disk, reversible.

1. **Control** — two consecutive `bin/refresh.sh` runs with nothing changed produced byte-identical output across 39 artifacts. This is what makes every later comparison interpretable, and it independently confirmed [refresh.md](refresh.md)'s long-standing determinism claim, which had never been tested.
2. **60-file quarantine** — 10 ids each from 6 classes (live/tombstoned/orphan/labelled/polluted/empty). Chain completed, and every derived JSONL and every DB table dump was **byte-identical** to the control.
3. **Re-derivation** — `phase9_extract_corpus._process_one()` re-ran on 10 quarantined labelled ids with their HTML absent; all 10 re-derived from JSON alone. The single value disagreement traced to the stored row having been written by `gpt-oss:120b-cloud` in the original May run versus today's local Gemma, and is the exact over-claim [§19.2](#192-local-model-fallback-validated--gemma412b-it-qat-matches-the-cloud-135-2026-06-18) documents (cloud `apply_gate` precision 57% vs local 100%).
4. **Full quarantine** — all 49,915 files moved in 5.9s. Crawler then reported **0 fetched / 20,238 skipped** with zero HTML on disk; under the old predicate that would have queued 20,238 re-downloads.
5. **Determinism at full scale** — two chain runs with zero HTML present and stable JSON were byte-identical across all 40 artifacts. 324 tests green.

**The trap, recorded because it nearly produced a false conclusion.** The crawler sample and the pipeline sample were drawn disjoint so that re-fetching couldn't perturb the byte-comparison. The *id sets* were disjoint but the *mechanism* was not: quarantining a live job's HTML makes it re-fetchable, so the crawler test swept up 45 of the 60 pipeline-sample ids as well, rewriting their JSON with fresh content from the live board. A later comparison then showed 19 differing artifacts, which looks exactly like "removing HTML broke the pipeline" and is nothing of the sort. It was caught by tracing which files had recent mtimes. **Disjoint inputs do not imply disjoint effects** — when a test mutates shared state, check what else that mutation can reach.

### Adjacent finding: `bin/refresh.sh` has no sleep protection on its pipeline steps

Surfaced while explaining a run that took **5h44m** against an otherwise identical run's **53m**. Per-step throughput was the same (71 vs 69 rec/s); only wall-clock inflated. `pmset -g log` showed the machine entering sleep four times on battery.

`caffeinate -i` wraps only the Layer-1 crawler, the Layer-2 crawler, and Phase 9. **The eleven pipeline phase steps are unprotected**, so any unattended `bin/refresh.sh` on battery can stall mid-chain for arbitrarily long. Not a correctness problem — the chain resumes and output is identical — but it makes timing figures meaningless unless the machine is awake, and it is the likeliest explanation for any future "why did this take all night" question. Wrapping the phase steps (or the whole chain) in `caffeinate -i` would close it.

> **Correction (2026-08-04).** Closed by `05b5371`: `bin/refresh.sh` now takes a single `caffeinate -i -s -w $$` assertion near `START_TS` and holds it for the whole chain, so the eleven pipeline phase steps and the gaps between every step are covered. The per-step `caffeinate -i` wrappers on the two crawlers and Phase 9 are kept as belt-and-braces, because those commands are also documented as standalone invocations. The residual limit is unchanged and deliberately not papered over: closing the lid is a hard sleep that overrides every caffeinate assertion, so a long run still needs the lid open, and the `-s` half only binds on AC power.
