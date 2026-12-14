# Research artifacts index

Indexes the contents of the sibling `research/` directory at the project root: exploration scripts, raw data dirs, and saved samples. This file lives in `docs/investigation/` because it is itself a doc; the artifacts it indexes live one level up under `research/`. Update whenever files are added, moved, or removed.

For load-bearing project knowledge, see [findings.md](../findings.md) and [plan.md](../plan.md).

## Companion docs (siblings of this file)

- [worklog.md](worklog.md) — chronological log of investigative passes. Useful for an agent or returning human to avoid re-doing work.
- [analysis_report.md](analysis_report.md) — output of `research/analyze_sample.py`. Stats over the 1000-job stratified sample: field populated rates, has_description distribution by chronological bucket, top organizations and locations, per-job sub-analysis, real-query top-10s.
- [description_analysis.md](description_analysis.md) — output of `research/analyze_descriptions.py`. Stats over the 50 real descriptions: section-header frequencies, tech-stack keyword distribution, years/salary/language signals, tech-richness by org, sample excerpts.

## Scripts (in `research/`)

All scripts use the Python stdlib only. No virtualenv required.

- [probe.py](../../research/probe.py) — minimal 2-page probe of the search API. Validates that schema matches expected 21-field shape. Output: `research/raw/page-001.json`, `research/raw/page-002.json`.
- [probe_search.py](../../research/probe_search.py) — search-relevance experiment. Hits 5 query variants (`web developer`, `web`, `developer`, `developer web`, `"web developer"`), reads exact `results.count` per query, saves first-page results. Output: `research/relevance_probe/*.json`. (Pre-2026-04-27 versions used a binary-search approximation for totals; the saved files now use the field name `total` instead of `approx_total`.)
- [crawl_sample.py](../../research/crawl_sample.py) — tactical sample crawler. Three phases: (A) 50 stratified listing pages spaced across the 1–2360 range, (B) 80 per-job HTML fetches (50 has_description=True + 30 False), (C) 5 real-query snapshots. Idempotent (skips files that already exist on disk). Output: `research/tactical_sample/`.
- [analyze_sample.py](../../research/analyze_sample.py) — reads everything under `research/tactical_sample/`, computes statistics, writes `docs/investigation/analysis_report.md`.
- [analyze_descriptions.py](../../research/analyze_descriptions.py) — reads `research/tactical_sample/per_job/*.json`, computes description-level statistics, writes `docs/investigation/description_analysis.md`. Has a known false-positive bug on the `Go(?:lang)?` pattern (matches the verb "go" under case-insensitive flag) — see findings.md.
- [filtered_crawl.py](../../research/filtered_crawl.py) — listing crawler for the Tier-4 Europe (EU + EEA + CH + UK = 32 countries) candidate pool. Uses the reverse-engineered filter API. Idempotent. Output: `research/filtered_crawl/listing_pages/`. Completed 2026-04-27 — 23,656 listings across 1,183 pages.
- [filtered_per_job.py](../../research/filtered_per_job.py) — per-job fetcher for the Tier-4 listings with `has_description=True`. Resumable, retry-tolerant, skips persistent failures. Run as `caffeinate -i python3 -u research/filtered_per_job.py 2>&1 | tee -a research/filtered_crawl/run.log` from the project root. Output: `research/filtered_crawl/per_job/{id}.json` — the extracted `currentJob` record. **Since 2026-08-03 the raw page is parsed in memory and NOT written to disk**, and the resume/cache check keys on the JSON alone; see [findings.md §25](../findings.md#25-the-raw-per-job-html-archive-measured-and-retired). Originally completed 2026-04-28 — 22,516 records.

## Data: initial probes (in `research/raw/`)

- `research/raw/page-001.json`, `research/raw/page-002.json` — first two pages of the unfiltered global feed. Used to validate the API contract before scaling up. Each file is the raw API JSON response: `{"results":{"jobs":[…20 records…]}}`.

## Data: hand-picked sample full records (in `research/samples/`)

Two per-job pages fetched early to compare listing vs. per-job richness:

- `research/samples/sample_a_listing.json` — Delivery Hero "(Legal) Data Engineer", as returned by the listing search API.
- `research/samples/sample_a_full.json` — same job, parsed from per-job HTML (`__NEXT_DATA__.props.pageProps.initialState.jobs.currentJob`). Has full description.
- `research/samples/sample_b_listing.json` — Deutsche Post "Senior Manager/Director, Air Freight Customer Operations".
- `research/samples/sample_b_full.json` — same, full per-job record.

## Data: relevance probe (in `research/relevance_probe/`)

Outputs from the search-relevance investigation that traced why the live site returns irrelevant jobs for a query like "web developer".

- `research/relevance_probe/web_developer.json`, `web_only.json`, `developer_only.json`, `developer_web.json`, `phrase_quoted.json` — each contains `{query, total, first_page}` for the matching query variant.
- `research/relevance_probe/web_developer.html` — server-rendered `/jobs?query=web+developer` HTML. Used for an early (failed) attempt to read the filtered total from `__NEXT_DATA__`.
- `research/relevance_probe/sodastream_listing.json` — closest BDR-ish match found via the API; the user's exact "SodaStream BDR" record was not findable via search.
- `research/relevance_probe/puzzle_listing.json` — the puzzle job's listing record (Booking.com "Account Manager - Palma De Mallorca", id 75527413).
- `research/relevance_probe/puzzle_page.html` — the per-job HTML for the puzzle job.
- `research/relevance_probe/puzzle_full.json` — the puzzle job's full per-job record. Contains the "smoking gun": `organization.industryTags[].description` includes `"Web Development"` and `"Software Development"`, and `jobFunctions[0].name = "Sales & Business Development"` — these are why this completely non-tech role matches "web developer".

## Data: tactical sample (in `research/tactical_sample/`)

The original stratified dataset. ~22 MB on disk. See [findings.md](../findings.md) for what it taught us.

- `research/tactical_sample/manifest.json` — records the parameters of the crawl: which pages were sampled, which queries, sample sizes, throttle settings, elapsed time.
- `research/tactical_sample/listing_pages/page-XXXX.json` — 51 files (after the page-0 fix), one per stratified page (page-0000, page-0001, page-0049, page-0097, …, page-2353). Each contains the raw `{"results":{"jobs":[…20 records…]}}` API response. 1020 jobs total.
- `research/tactical_sample/per_job/{id}.html` — 100 raw per-job HTML pages, ~150 KB each.
- `research/tactical_sample/per_job/{id}.json` — 100 corresponding extracted `currentJob` records (`__NEXT_DATA__.props.pageProps.initialState.jobs.currentJob`). ~62% have real descriptions; ~38% have empty descriptions (`has_description=false` group).
- `research/tactical_sample/queries/berlin.json`, `data_scientist.json`, `junior.json`, `remote.json`, `software_engineer.json` — first-page search results for 5 representative real-world queries. Each contains `{query, results: {jobs: [...]}}`.

## Data: filtered crawl

The Tier-4-Europe candidate corpus (EU + EEA + CH + UK). Produced by `filtered_crawl.py` (listings) and `filtered_per_job.py` (per-job records). This is the dataset the app's data layer ingests. Disk footprint dropped from ~11 GB to ~3.9 GB on 2026-08-03 when the raw-HTML archive was retired (see the `per_job` entries below).

- `research/filtered_crawl/manifest.json` — parameters of the listing crawl (filter shape, throttle, count, page range).
- `research/filtered_crawl/listing_pages/page-XXXX.json` — 1,183 listing pages (`page-0000.json` through `page-1182.json`), 23,656 jobs total. Same listing schema as `research/tactical_sample/listing_pages/`.
- `research/filtered_crawl/per_job/{id}.json` — extracted `currentJob` records, one per job with `has_description=True` (49,915 as of 2026-08-03, ~834 MB). A handful parse to `null` (jobs deactivated between the listing crawl and the per-job fetch — known stale-data artifacts, not script bugs). **This is the durable archive**: ~70–80% of the ids in every hand-labelled validation set are jobs the board has since removed, so these files are the only thing keeping Phase 1–4 and Phase 9 calibration re-runnable. Backed up out-of-repo to `../imaginejobs-backups/per_job_json.<timestamp>.tar.gz`.
- `research/filtered_crawl/per_job/{id}.html` — **retired 2026-08-03.** Was 49,915 raw pages, ~7.07 GB. Nothing ever read its contents; its only live function was being half the crawler's cache-hit predicate. Measured before removal: of a 143 KB page the whole Redux `initialState` is 11.8 KB, of which `currentJob` (fully captured in the `.json`) is 9.9 KB — the rest is empty scaffolding. Full reasoning and the staged-retirement evidence in [findings.md §25](../findings.md#25-the-raw-per-job-html-archive-measured-and-retired).
- `research/filtered_crawl/run.log` — append-only log across all crawl sessions (multiple sessions, ~14 hours total elapsed wall-clock).
- `research/filtered_crawl/failures.json` — does not exist on disk: zero persistent failures recorded across the entire crawl.
