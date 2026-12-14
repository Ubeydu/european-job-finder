# Worklog

Chronological log of investigative passes. Terse. Each entry: what was done, what artifact it produced, what was learned. For topical "what we know" see [findings.md](../findings.md).

---

## Phase 1 — Scrapability assessment

- Read `robots.txt`, `sitemap.xml`, the `/jobs` HTML, and a sample per-job HTML page.
- Discovered: Getro-powered, Next.js, network slug `imagine`, ID `6032`, ~47k jobs.
- robots.txt has only a `Sitemap:` line — no `Disallow`.
- Sitemap index points to 9 per-job sitemap files.
- `<script id="__NEXT_DATA__">` contains the full Redux state with the first 20 jobs and `total: 47223`.
- Probed common Getro API path patterns; `/v2/networks/imagine/jobs` returned 401 JSON, suggesting the API exists but we had the wrong path.
- Used the Chrome MCP browser to navigate `/jobs`, click "Load more", capture the network request: `POST https://api.getro.com/api/v2/collections/6032/search/jobs`.
- Monkey-patched `fetch` and `XMLHttpRequest` in the page context to capture the request body. Body shape: `{"hitsPerPage":20,"page":1,"filters":{"page":1},"query":""}`. Headers: only `Accept` and `Content-Type`. No auth.
- Confirmed plain `curl` from the terminal also works (no Origin or other CORS-only enforcement).
- Found the server caps `hitsPerPage` at 20 silently (asking for 100/200/500/1000 returns identical 20-record bodies).

## Phase 2 — Schema validation probe

- Wrote `probe.py` (stdlib only). Fetched pages 1 and 2.
- Saved raw responses to `raw/page-001.json` and `raw/page-002.json`.
- Schema check passed (`missing=OK extra=OK`) against the expected 21-field set.
- Disjoint IDs across the two pages confirmed pagination works.
- **Initially observed:** `has_description=True` rate was only 2/20 and 1/20 on pages 1 and 2. Later corrected — see Phase 4.

## Phase 3 — Search relevance experiment

- Wrote `probe_search.py`. Ran 5 queries: `web developer`, `web`, `developer`, `developer web`, `"web developer"`.
- Used binary search to find approximate totals (since the API returns no total/meta).
- Saved first-page results to `relevance_probe/*.json`.
- Established (see findings.md §6 for details): not-AND, not-OR, prefix-on-last-token, quotes ignored, fuzzy/typo tolerance.
- Investigated the puzzle "why does Booking.com Palma de Mallorca match 'web developer'":
  - Failed first attempt: tried searching SodaStream BDR (the user's example); job was unfindable via API for unknown reasons.
  - Pivoted to a different puzzle job in our data: Booking.com Account Manager Palma de Mallorca (id 75527413).
  - Fetched its per-job HTML, parsed `currentJob`, grepped every text field for `\bweb` and `\bdevelop`.
  - Smoking gun found: the match was 100% from `organization.industryTags[].description` (`"Web Development"`, `"Software Development"`) and `jobFunctions[0].name` (`"Sales & Business Development"`). The job's own title and description contained neither token.
  - Stored evidence: `relevance_probe/puzzle_listing.json`, `puzzle_full.json`, `puzzle_page.html`.

## Phase 4 — Tactical sample crawl & analysis

- Wrote `crawl_sample.py`. Idempotent, ~250 s end-to-end.
- Phase A: 50 stratified pages spaced across 1–2360 → 1000 listing jobs → `tactical_sample/listing_pages/`.
- Phase B: 80 per-job HTML fetches: 50 with `has_description=True` + 30 with `False` → `tactical_sample/per_job/{id}.html` and `{id}.json`.
- Phase C: 5 real-world query snapshots (`software engineer`, `berlin`, `remote`, `junior`, `data scientist`) → `tactical_sample/queries/`.
- Wrote `analyze_sample.py` → `analysis_report.md`.
- **Major correction to mental model:** `has_description=True` rate is **95.4% across the stratified sample**, not the 5–10% suggested by pages 1–2. The first two pages had been dominated by Infineon's batch upload (no descriptions). Lesson: don't generalize from contiguous newest-first pages.
- Other corrections from the larger sample:
  - `seniority` is 90.7% populated with **7 distinct values** (not the 3 we initially saw).
  - `skills` is 79.4% non-empty (we had seen 0% on page 1).
  - `work_mode` is 97.4% populated.
  - The `Berlin` text-search returns 20 Deutsche Post mail-carrier jobs in a row — same dynamic as the "web developer"/Booking issue (Deutsche Post tags Berlin aggressively).
  - `software engineer` search returns 10 identical Accenture "Custom Software Engineer" jobs in a row — duplication problem.

## Phase 5 — Description content analysis

- Wrote `analyze_descriptions.py` → `description_analysis.md`.
- 50 real descriptions analyzed, ~255 KB of plain text.
- Established what's extractable from descriptions: section headers (50/50), tech keywords (26/50, biased toward software), years of experience (31/50), salary (21/50), language requirements.
- Per-org template patterns identified: Accenture, Vinted, Autodesk each have distinctive recurring section headers usable for per-template extraction.
- Tech-richness varies by org as expected (Autodesk 6.4 avg, Vinted 4.4, Accenture 1.8, Bosch 0.4, Infineon 0). Note: Infineon descriptions DO contain rich domain vocabulary (analog design, Power Management ICs, etc.) — the keyword list just doesn't cover it.
- **Known bug**: `\bGo(?:lang)?\b` with `re.IGNORECASE` matches the verb "go" → ~22 false positives. Documented in findings.md, not yet fixed.

## Phase 6 — Strategy alignment

- User profile defined (Laravel, EU, no German, web dev backend/full-stack, max 4 years experience, exclude React/Java/.NET/C#/Angular).
- User's two goals identified: (1) personal job-finding tool, (2) showcase artifact for Imagine Foundation pitch.
- Direction agreed: build a local app in the user's stack (Laravel API + Vue/Nuxt + Meilisearch + Postgres/MySQL), framed as a *personalized* job finder rather than a "better search". Snapshot-based data; live sync deferred.
- Posture decided: **hybrid speed/polish**. Solve personal problem first (speed-prioritized MVP), lay foundations with the showcase pitch in mind, polish later.
- Project shelved at this point pending further work. See [plan.md](../plan.md) for direction going forward.

## Phase 7 — Filter API reverse-engineering (2026-04-27)

- Goal of pass: deepen understanding before committing to architecture. Single highest-leverage gap from `plan.md` was the filter request body shape.
- Browser-driven capture (user clicked filter chips on the live UI; agent watched payloads via screenshots) plus `curl` probes to verify and fill gaps.

### What we captured directly from the UI

- Country = `searchable_locations: ["Germany"]` → 13,677.
- Seniority = `seniority: ["mid_senior"]` → 12,495.
- Salary = composite `compensation_amount_min_cents` (string in cents!) + currency/period/equity, all five sub-fields sent together. Frontend has no debounce — typing "1000" fired four XHRs.
- Industry = `organization.industry_tags: ["Commercial"]` (dotted-path key) → 9,041.
- Imagine Top Choice = `organization.topics: {imagine_top_choice: ["Imagine Top Choice"]}` (nested object) → 11,042.
- Company Type = `organization.topics: {company_type: ["Start & Scale-Ups"]}` → 6,970.

### Surprises

- **`results.count` exists** in the response (nested at `results.count`). Earlier probes claimed there was no total/meta — wrong, just looked at the wrong nesting level. This obsoletes the binary-search-for-totals technique in `probe_search.py`.
- **Pagination is 0-indexed**. SSR populates page 0 into `__NEXT_DATA__`; the first XHR (Load More) sends `page: 1`. `probe.py` and `crawl_sample.py` both started at page 1 and have been silently missing the 20 newest jobs every run. Confirmed via curl: page 0 returns IDs 76,315,554 → 76,312,549, page 1 picks up at 76,312,548 with no overlap.
- **Unknown filter keys silently no-op** — they return the full unfiltered count instead of erroring. This is the trap that caused our earlier filter probes to fail: every key we'd tried (`country`, `locations`, `seniorities`, `work_modes`, `industry_tags`-without-prefix, `organizations`, `skills`, `has_description`, etc.) was wrong, and the silent fallback made it look like the filter mechanism didn't work.
- **Three filter conventions coexist** (top-level array, top-level scalar, nested-object). Naming heuristic: filter key = exact listing field name; pluralised guesses don't work.
- **Hidden filter `organization.stage`** works via API (e.g. `["seed"]` → 895) even though the UI doesn't expose it.
- **`organization.topics` is dual-shaped** — flat array in listing responses, nested object with categorized sub-keys in filter requests. Full taxonomy in this network is just 3 values: `Corporate`, `Start & Scale-Ups`, `Imagine Top Choice`.

### Verified by curl probes

- 20+ filter-key/value variations probed (correct values, lowercased values, country codes, cities, regions, plural forms, alternate paths).
- Combination semantics: AND across filter keys, OR within an array, AND between `query` and `filters`.
- Query "developer" + Germany + senior = 197 jobs. Realistic preview of how aggressively server-side filtering can shrink the candidate set.
- Response carries no facet/aggregation data; only `results.jobs` + `results.count`.

### Implication for the planned pipeline

Server-side pre-filtering is now viable for two of the user's hard criteria — geography (Europe-only via `searchable_locations` array of country names) and seniority (rough proxy via `seniority` enum). The remaining criteria (no German required, tech-stack include/exclude, web-dev-only, ≤4 years) still need per-job description text. Net effect: full crawl can probably be replaced by a filtered crawl of a few thousand candidates, then per-job HTML fetch of those.

### Code follow-ups deferred to a separate increment

- `probe.py` / `crawl_sample.py` off-by-one (start from `page: 0`).
- Both could now use `results.count` to know when to stop paginating, instead of detecting empty pages.
- `probe_search.py`'s binary-search-for-totals can be replaced by a single request that reads `results.count`.

## Phase 8 — Code fixes & adjacent investigations (2026-04-27, same day)

### Code fixes (the deferred items above)

- `probe.py`: loop over `(0, 1)` instead of `(1, 2)`; body uses `filters: {}`; added `count` to the per-page summary. Verified: page-0 IDs (76,315,554 → 76,312,549) hand off cleanly to page-1 IDs (76,312,548 → 76,303,938). Old `raw/page-002.json` deleted as stale.
- `crawl_sample.py`: `SAMPLED_PAGES = [0] + list(range(1, 2361, 48))` (additive — preserves the existing 50-page cache, just adds page 0); body uses `filters: {}`; query snapshots now use `page: 0`. Re-ran: only page 0 was newly fetched, `tactical_sample/listing_pages/` grew from 1000 to 1020 jobs, per-job side-effect added 20 records (now 100 total in `per_job/`).
- `probe_search.py`: `approx_total` (binary search, ~25 lines) replaced with `exact_total` that reads `results.count` in one call. Saved JSON field renamed from `approx_total` to `total`. ~5× fewer API calls per query. New exact totals shifted +1–5% vs. the old approximations — consistent with job churn since the original investigation, not a methodology issue.
- `contents.md` updated for the JSON field rename. `findings.md` §6 numbers refreshed and the "quotes have no effect" claim corrected: quotes shift results by 33 jobs (~1.6%), which the binary-search era couldn't detect.

### `source` field investigation

- Hypothesis: `source` distinguishes ingestion methods (LinkedIn vs. career_page vs. feed) and might explain the `has_description` distribution.
- Result: `source` is **constant** at `"career_page"` across all 1020 listings — and across all per-job records. Hypothesis dead. Field carries zero information in this network.
- Pursued the per-job follow-up: `applicationMethod` is also constant (`"method_not_defined"`); `applicationPath` is 0% populated. Both useless.
- The actual ATS / apply-destination signal is the listing's `url` field. Distribution across 100 per-job records: SmartRecruiters 21%, Workday subdomains ~32%, LinkedIn (multiple country codes) ~26%, Vinted careers 10%, long tail. LinkedIn would need normalisation if grouped by ATS.

### Sitemap vs. API comparison

- Fetched the sitemap index + all 10 job-sitemap shards.
- **Sitemap structure has changed**: now 12 index entries / 10 job shards, was 11 / 9 in original investigation.
- **Sitemap has 1,645 fewer jobs than the API** (45,584 unique URLs vs. 47,229 `results.count`). Strict subset, not complement.
- Sitemap max job ID lags API max ID by ~25k — sitemap regenerates periodically, not in real-time. Cycle is on the order of weeks, not days.
- **Conclusion**: sitemap is not a useful supplement; the API is canonical.
- One small URL-pattern discovery: the sitemap also contains slug-less URLs (`/companies/{org}/jobs/{id}` without the `-{title-slug}`) — about 1.3% of entries.

## Phase 9 — Filtered Tier-4 crawl (2026-04-27 → 2026-04-28)

The first crawl that uses the reverse-engineered filter API at scale. Replaces the stratified random sample with a focused European candidate corpus.

### Phase 9a — Pre-crawl probes

- Defined "Europe" as **Tier-4** (EU + EEA + CH + UK = 32 countries) after surveying alternatives (EU-27, EU+EEA, Council of Europe, UN geoscheme).
- Probed each of the 32 country names through `searchable_locations`. Confirmed all 32 names resolve except Liechtenstein (0 jobs); Czech Republic required the alternate string `Czechia`.
- Tier-4 multi-country probe: **23,656 jobs** (~50% of the 47k board).
- Probed seniority filter to size the candidate pool: Tier-4 ∩ entry/associate/mid_senior = 12,799 jobs; including null seniority by listing-then-local-filter ≈ 14,762.
- Decided on the wider net (no server-side seniority filter) for listing crawl, with seniority refinement at description-level later.

### Phase 9b — Listing crawl

- Wrote `filtered_crawl.py`: paginate `searchable_locations: [...32 countries...]` through all matching pages. Idempotent (skips files on disk).
- Run completed in ~14 minutes: 1,183 listing pages, **23,656 jobs total**. Saved to `research/filtered_crawl/listing_pages/`.
- Listing-level analysis on the corpus:
  - Per-country distribution matched the probe within ±1 (job churn).
  - **New finding: 91% of Tier-4 jobs are tagged with the literal string `"Europe"`** in `searchable_locations`. Could simplify a future re-crawl as `searchable_locations: ["Europe"]`.
  - **New seniority enum value observed**: `vice_president` (35 jobs). Now 9 distinct values total in the corpus (was 8 in the original 1000-job sample).
  - **Mega-batch concentration**: top 5 orgs = 49.8% of corpus (Deutsche Post 5,047 / ALDI Nord 2,423 / Bosch 1,737 / Airbus 1,339 / Allianz 1,252). Top 15 orgs = 75.8%. Total distinct: 84 orgs.
  - **`has_description` × seniority cross-tab**: ≥98% True for every seniority enum *except* null, which has only 54.9% True. Null-seniority jobs are systematically less-completely-ingested.
  - 99.1% of jobs are `on_site`, 0.8% remote — comparable to the full board's ratio.
  - **Top URL hosts**: `careers.dhl.com` (Deutsche Post = DHL) 21.3%, `aldi-nord.de` 10.2%, `jobs.smartrecruiters.com` 9.9% — overwhelmingly direct ATS pages.

### Phase 9c — Per-job HTML phase (the long one)

- Spot-check before the big crawl: title+org dedup heuristic was **rejected** when 3 sample dupe groups (Deutsche Post 625-strong, Allianz 3-strong, Autodesk 2-strong) all had genuinely different descriptions per location (city-specific pay rates baked into the German Postbote text, different requisition IDs in Autodesk, etc.). Conclusion: per-listing description fetch is necessary; can't dedup at fetch time.
- Wrote `filtered_per_job.py`: per-job HTML fetcher with 3-attempt retry, exponential backoff, persistent-failure logging, idempotent (skips files on disk). Resumable across sessions via `caffeinate -i ... 2>&1 | tee -a run.log`.
- Initial bug: retry handler caught `URLError` and `HTTPError` but missed `TimeoutError` (a separate `OSError` subclass). Fixed by broadening the catch to `Exception`.
- Crawl across multiple sessions (~14 hours wall-clock): **22,516 records fetched, 0 persistent failures**.
- Sanity checks during and after:
  - 99.94% of records parse to valid dicts.
  - **13 phantom records** (0.06%) parsed to `null` — jobs deactivated between the listing and per-job fetches; HTML pages contain `404` markers. Not bugs, real-world stale-data artifacts.
  - **0 records** with empty descriptions.
  - Median description length: 2,818 chars; p90 = 5,835.
  - **p99 = 140,000 chars; max = 268,186 chars**. ~225 long-tail outliers worth investigation in the analysis pass — could be embedded media after tag-stripping, or genuinely very long descriptions.
  - Total corpus: ~114 million characters across the 22,503 valid records.
- Quick language preview using a stopword heuristic (no library): English 39.4%, German 37.5%, French 11.8%, Spanish 4.3%, Portuguese 2.6%, Polish 1.3%, Italian 1.2%. Per-org cross-tab matched expected real-world patterns (ALDI Nord 100% German; Airbus mostly English; Allianz multilingual).

### Implications

- **The `has_description=False` Tier-4 jobs (~1,140 records) were deliberately not fetched.** They have no description text by construction; per-job HTML would yield only metadata enrichment.
- **Non-European jobs (the other ~23,500 of the 47k board) were deliberately not crawled** — see findings.md §10 for the partner-feed discovery and scope rationale.

## Phase 10 — Strategic planning + project setup (2026-04-28)

A long single-day session that set up the project's mental and organizational foundation before the descriptive analytics phase begins.

### Board composition + Imagine mission

- Probed non-European job presence: ~19,400 non-EU jobs (US 8.4k, India 3.6k, China 1.9k, Canada 1.3k, Mexico 0.8k, Brazil 0.8k, Australia 0.6k, + tail). Sample inspection revealed they're partner-company global ATS feeds (PepsiCo merchandisers, Bosch logistics in Brazil, Airbus internships, etc.) — not curated for migration relevance.
- Re-read Imagine Foundation's mission page; confirmed Europe focus. Initial framing ("Imagine ignores their own mission") was overstated and reframed: Imagine offers a country-level location filter that defaults to Europe; what they don't offer is description-level intelligence (language, tech stack, role classification, etc.).
- Documented as `findings.md` §10 ("Board composition: geographic split and partner-feed pattern"). Architectural implication: scope of our app is Tier-4 Europe; non-European per-job HTML is out of scope.

### Design-principles document

- Aligned philosophically across six analytics dimensions (language, years-of-experience, tech stack, job taxonomy, dedup, outliers). Articulated as 14 cross-cutting principles plus per-dimension decisions.
- Created `docs/design-principles.md` capturing all 14 principles. Notable additions originating from the user's lived job-search experience:
  - **Principle 8** — *Solution-oriented, not exploration-oriented.* Imagine's users are migrants seeking visa-sponsored European employment; they need outcomes, not features. Drives the function-style taxonomy choice (50+ leaf categories like Backend Engineering, Sales, Customer Support) over coarse industry-style or fine role-specific.
  - **Principle 14** — *Interpret text within job context.* "5 years total experience" in a web-dev posting almost always means 5 years of *web-dev* work, not general career years. Protects the years-extraction pipeline from systematic miscalibration.
  - **Principle 12** — *Surface variation honestly.* Let data tell us what varies (city, pay, shift, etc.) rather than hard-coding axes. Feeds back into the dedup approach.
- Per-dimension decisions banked: language threshold to be calibrated empirically, hybrid LLM (Ollama) + heuristics for tech stack, ESCO seed + bottom-up taxonomy refinement, 4-year-web-dev = 4 years writing web code (not career), description-text-as-source-of-truth, etc.

### Documentation reorganization

- Moved all `.md` files under `docs/` per user's existing methodology (matching the layout the user already uses in another project):
  - Top-level: `findings.md`, `plan.md`, `design-principles.md`, `analysis-plan.md`, `contents.md`
  - `investigation/`: `worklog.md`, `research-artifacts.md` (was `research/contents.md`), `analysis_report.md`, `description_analysis.md` (auto-generated)
  - `reference/`: `data-fields.md` (NEW)
- `research/` is now scripts + data only.
- Updated `analyze_sample.py` and `analyze_descriptions.py` to write outputs to `docs/investigation/` rather than `research/`.
- Updated cross-tree links in moved files.

### Data fields reference

- Created `docs/reference/data-fields.md`: hand-curated alphabetical data dictionary covering ~50 fields across listing API, per-job HTML, and derived columns. Type, source, populated rate, notes per field. Plus field groups (Identity / Organization / Geography / Lifecycle / Compensation / Description / Categorical / etc.), pitfalls section, and an explicit "useless in this network" deprecation list (`source`, `featured`, `applicationMethod`, `applicationPath`, `employmentTypes`).
- Derived-column placeholders: `primary_language`, `detected_tech_stack`, `extracted_years_required`, `role_category`, `dedup_canonical_id` — shapes TBD until the analytics pass calibrates them.

### Project-level CLAUDE.md

- Created `CLAUDE.md` at project root. Tight (~120 lines), project-specific, uses `@-imports` to pull in `docs/contents.md`, `docs/design-principles.md`, `docs/findings.md`, `docs/reference/data-fields.md` on demand for any future Claude session.
- Captures: Shape C structure, the 3 critical context items (50% non-EU, useless fields, silent-no-op filters), run commands per subdirectory, workflow conventions (`docs:` prefix, never amend, never commit without asking), tooling decisions (local Ollama, hybrid LLM/heuristics), what's not in scope, common gotchas.

### GitHub repository

- Created private repo `Ubeydu/imaginejobs`. All commits pushed.
- Convention adopted: track all docs in git, use `docs:` commit prefix to separate doc commits from code commits when filtering history.
- One transient network blip during initial push (recovered on retry).

### Descriptive analytics plan

- Created `docs/analysis-plan.md`: 8-phase plan for the descriptive analytics work.
- Phases: 0 Pre-flight → 1 Language detection → 2 Years extraction → 3 Job taxonomy (the big one) → 4 Tech stack vocabulary → 5 Dedup by content hash → 6 Outlier investigation → 7 Top-up to 47k listings → 8 Documentation roll-up.
- Each phase has: subtasks (checkboxes), deliverable, success criteria, open questions, effort estimate.
- 5 explicit decision checkpoints to prevent rolling past natural pause points.
- Status table at top tracks progress across sessions.
- Estimated total: 18–35 hours across multiple sessions.

### Repo-agnostic gh-issue slash command

- Built `~/.claude/commands/gh-issue.md` (replaces the akluma-specific original) with filesystem-signal detection across 7 axes: web layout (flat vs. monorepo), Sail vs. native, Pest vs. PHPUnit, doc index (`docs/contents.md` vs. `dev-notes/contents.md`), base branch (dev/main/master), repo (gh CLI parse), worktree state.
- Tested on imaginejobs: detected `web=web, sail=false, runner=pest, docs=docs/contents.md, base=main, repo=Ubeydu/imaginejobs, worktree=false` correctly.
- Old akluma-specific version preserved at `~/.claude/commands-archive/gh-issue-akluma.md` (outside the slash-command scan path).

## Phase 11 — Analysis-plan Phase 1: Language detection (2026-04-29)

The first substantive descriptive-analytics phase. Six commits on `feature/phase-1-language-detection`, merged via PR #4. Deliverable: a deterministic `requires_languages` detector validated at 100% precision / 97.2% recall against 30 hand-labels, applied across all 22,503 records.

### What was built

- **`pipeline/lang_phase1_scan.py` + `pipeline/lang_phase1_distributions.py`** (Increments 1+2): primary-language detection across 22,503 valid per-job records (22,152 detected, 295 polluted, 39 empty, 17 LangDetectException). Wall-clock 80s. Distribution analysis surfaced the **seniority×language flip** (English share rises monotonically from 13% at internship to 91% at vice_president, with the flip between `associate` and `mid_senior`) and the **four-class geo-language regimes** (Class 1 local-dominant DE/CH/AT/FR/IT/CZ/SK; Class 2 EN-dominant despite non-EN official ES/PT/RO/Nordic/Baltic; Class 3 balanced NL/HU/BE/GR/PL/LU; Class 4 native-EN UK/IE).
- **`pipeline/lang_phase1_borderline.py`** (Increment 3): stratified-sampler producing 30 borderline cases (4 strata: multi-language vector, very-short text, country/language mismatch, mid-zone × multi-language). Output is `docs/investigation/lang_phase1_borderline.md` with full-rendered descriptions in `<details>` blocks for in-place review.
- **`pipeline/lang_vocabulary.py`** (Increment 4): 413 LANGUAGE_NAMES regex patterns + 266 NICE_TO_HAVE modifier patterns across 21 EU/EEA/CH/UK official languages. Cross-LLM-reviewed (ChatGPT + Gemini); load-bearing additions integrated (Slovenian -ščina noun forms, Estonian compound forms `eestikeelne`/`soomekeelne`, Scandinavian "merit not krav" idioms, Greek/Bulgarian patterns with explicit `\b` boundaries).
- **`pipeline/lang_detect.py`** (Increment 4): combined detector with three signals — primary-language detection, paragraph-level detection (DISABLED in v1, see below), and a keyword pass with modifier-aware suppression. Returns `requires_languages: set[str]` per JD.
- **`pipeline/lang_phase1_validate.py`** (Increment 4): validation harness parsing the v2-rubric checkboxes from the borderline report. **Result: 100.0% precision, 97.2% recall, 29/30 exact match** (analysis-plan §1 success criterion ≥95% precision met). Single FN: Case 27 (Kyndryl) where rule-3 senior-MNC inference is unsupported by JD text alone.
- **`pipeline/lang_phase1_apply.py`** (Increment 4d): full-corpus apply, 296s wall-clock at 76 records/sec. Output `pipeline/data/lang_phase1/per_record_requires_languages.jsonl` (gitignored). Distribution: 69.9% monolingual, 27.9% bilingual/multilingual, 2.2% uncertain across 138 distinct sets.
- **`pipeline/lang_phase1_filter_list.py`** (Increment 5): canonical filter dropdown content, calibrated from corpus distribution. 19 default-visible (≥10 records-as-required), 8 show-all-tail (sl/et below threshold + ga/is/lt/lv/mt/rm zero-presence), 2 excluded (ru/uk single-record mis-detections). Reference: `docs/reference/languages.md`.

### Architectural decisions

- **v2 rubric reframe** mid-phase: the original `primary_only` / `multilingual` / `uncertain` rubric was a *linguistic* question, but the candidate-utility frame is the *required* question. Pivoted to `requires_languages: list[str]` per case (set-valued label). The candidate-side check resolves as `requires_languages(job) ⊆ candidate.speaks` — no language privileged at the architecture level (per [design-principles.md §7](../design-principles.md)). Required by the user during borderline labelling — the original rubric implicitly privileged English.
- **Paragraph-level signal disabled in v1**: built but over-fired on EN corporate-boilerplate trailers (the global "About Us / Apply for this job / Diversity statement" sections endemic in European JDs). Empirical evidence in [`investigation/lang_phase1_paragraph_compare.md`](lang_phase1_paragraph_compare.md): on a 708-record stratified sample, paragraph-on changed 78 records vs paragraph-off; **77 of 78 (98.7%) were spurious `+en` adds**. Greek JDs were 72% over-flagged, Bulgarian 80%, Norwegian 41%. Architecture supports re-enabling per-call via kwargs.
- **`DO_NOT_ADD_STANDALONE_QUANTIFIER_SUPPRESSORS`** insight from ChatGPT review, documented permanently in `lang_vocabulary.py`: bare quantifier patterns ("basic English", "Grundkenntnisse", "nivel básico") *look* like nice-to-have suppressors but actually mean *required at low CEFR level*. 30 patterns across 21 languages deliberately excluded from suppression tables.

### Two real bugs caught + fixed during validation

- **Czech noun-stem missing**: original `\banglick\w*\b` covered only the adjective form (`anglický`); the noun stem `\banglič\w*\b` (for `angličtina`/`angličtiny`/`angličtinu`) was missing. Surfaced when Case 5 (Wolt CZ grocery) became a FN at the 95% target. Fixed; recall re-validated.
- **48 Greek/Bulgarian patterns missing `\b` word boundaries**: caused the Greek `δανικ\w*` (Danish) to match inside `ιδανικά` ("ideally" in Greek), tagging Greek JDs as also-requiring-Danish. Surfaced during paragraph-comparison reporting where keyword-pass FPs became visible. Fixed all 48 patterns via `\bSTEM\b` rewrite. Validation re-ran clean.

### Out of scope, captured for later

- Long-tail vocabulary expansion for sv/da/no/fi/sl/hr/bg/et (LOW confidence tier — seed patterns only; no hand-labels in those languages so precision unmeasured). Deferred until either (a) Phase 5 dedup surfaces issues per language, or (b) app deployment makes the gap user-visible.
- Re-enabling paragraph-level detection at higher thresholds. Not justified by current 30-case calibration; could revisit if a future phase adds evidence.
- Rule-3 inference (senior MNC + substantive non-boilerplate non-primary content → `+en`). Costs us 1 FN (Case 27); could be revisited with an Ollama-assisted pass once we have Phase 4's Ollama infrastructure in place.

## Where this leaves us

The descriptive analytics phase (per `docs/analysis-plan.md`) continues with Phase 2 — Years of experience extraction. Phase 0 + Phase 1 done. Phase 2 ready (depends only on Phase 0). Phases 3–6 await; Phase 7 (top-up to 47k) and Phase 8 (docs roll-up) are parallelizable / final.
