# Plan going forward

Open-ended. Captures the direction agreed so far, the user's profile, and the questions that remain. Don't read this as a fixed task list — it's a stake in the ground that should evolve as we learn more.

---

## Goals

**Primary:** find jobs suitable for the user, locally, with a personalised filtering and ranking experience the live `jobs.joinimagine.com` site doesn't offer. Solve the user's actual job-search problem.

**Secondary:** the same artifact is a portfolio piece used to pitch Imagine Foundation on a volunteer redesign. Demo would be a live screenshare of the user applying their profile and watching 47k jobs collapse to ~30 relevant ones. Pitch framing: "I built a personalized job finder for myself as a member — what if every member had one?" — not "your search is bad".

The two goals share one codebase. Personal use is shipped first; showcase polish layered after.

## User's filtering criteria (the demo profile)

Treat these as a concrete spec for v1; the underlying data model should be generic enough to support other members' profiles later.

- **Tech role focus:** backend or full-stack web development only. Exclude non-web-development jobs.
- **Tech-stack match:** user has Vue, Nuxt, AWS, relational databases, and (most importantly) Laravel. Roles requiring a major web tech the user doesn't have — React, Angular, Java, .NET, C#, etc. — should be excluded.
- **Geography:** Europe only.
- **Language:** the user does not know German. Exclude roles that require German.
- **Experience:** the user has ~3 years of web-dev experience plus longer non-web-dev experience. Exclude roles that demand more than ~4 years of web-dev experience.

Notes on extracting these from data:
- Geography → `locations` / `searchable_locations` / `location_details` (geo points). Straightforward.
- German requirement → grep description for "German", "Deutsch", "Deutschkenntnisse", "fluent in German". 4/50 sampled descriptions hit this.
- Tech-stack inclusion/exclusion → grep description for keyword set. 50/50 sampled descriptions have section structure to exploit.
- Years of experience → regex on description (`(\d+)\s*\+?\s*years?` etc.). 31/50 sampled descriptions hit this.
- Web-dev role test → likely keyword-based on title + description (the listing's `seniority`/`work_mode` enums don't carry domain).

## Architecture direction (open)

These are the working assumptions, not commitments:

- **Stack: user's own.** Laravel API + Vue or Nuxt frontend + Meilisearch (via Laravel Scout) for search + Postgres or MySQL for storage. Choosing the user's stack does double duty as portfolio evidence for the Imagine pitch. *(Pre-Phase-5 sketch. The actual V1 stack — locked in 2026-05-07/08 — is Laravel 13 + Vue + Inertia + SQLite + FTS5; see "App build — V1 lock-in" below for the canonical stack and [search-architecture.md](search-architecture.md) for the search-engine pick.)*
- **Local-only initially.** No deploy, no auth. Reduces effort and avoids any "scraping a third party publicly" concerns until we know Imagine is interested.
- **Snapshot-based data.** One overnight crawl of the 47k listing records. Selectively fetch per-job pages only for jobs that pass hard filters. No live-sync pipeline until the UX is proven.
- **Static profile config to start.** A YAML or JSON file with the user's filter criteria. Generalise to a UI/database-backed profile later.

## Data pipeline outline (also open)

1. Full crawl of the 47k listing records (`crawl_sample.py` is the template — extend `SAMPLED_PAGES` to all pages, raise throttle if Cloudflare complains).
2. Persist listings to DB. JSONL on disk first as a staging buffer is cheap and lets us re-import.
3. Apply hard filters (geography, German, tech-stack exclusions) to produce a shortlist. Should be hundreds, not tens of thousands.
4. Per-job-page fetch only for shortlisted jobs (and only those with `has_description=True`).
5. Index everything in Meilisearch. Start with title + description + organization name + jobFunctions. Field weighting: title heaviest, description medium, org-tags low/zero (to avoid the Booking.com pollution we documented).
6. UI: filter chips for the static profile + free-text search + result list. Iterate from there.

## Open questions, in rough priority

- **~~Filter API shape on the live UI.~~** **Resolved 2026-04-27.** All seven UI filters captured + verified, plus one hidden filter (`organization.stage`). See [findings.md](findings.md) §2.5 for the full shape. **Pipeline implication:** server-side filtering by `searchable_locations` (country-level) and `seniority` (enum) is viable, which means we can crawl a filtered subset of a few thousand candidates instead of all 47k — then per-job HTML fetch only for those. The remaining hard filters (German requirement, tech stack, web-dev-only, ≤4 years) still need description-text matching.
- **Vue vs. Nuxt.** Pick one. Nuxt buys SSR/SEO that we don't need for a local app, but it's closer to the user's "show I can build a polished app" pitch. Vue alone is faster to start.
- **Postgres vs. MySQL.** No strong reason for either; user has worked with relational generally. Pick whichever installs faster.
- **Description parsing strategy.** Per-company templates (top 15 orgs cover ~60%) vs. generic regex. Probably do the generic pass first and only build templates if the noise is bad.
- **Tech-stack vocabulary.** Current keyword list in `analyze_descriptions.py` is biased toward modern web/cloud/data. For the user's filter we need *exclusion* keywords too (React, Angular, Java, .NET, C#). Adding the user's own stack as required-or-bonus signal is also a design decision.
- **Deduplication.** The data has obvious duplicates (10 identical Accenture postings, multiple near-identical Vinted ones). Need a heuristic — title + org + first 200 chars of description hash, probably.
- **Talking to Marisa.** The user mentioned wanting to message Marisa about the project. A friendly heads-up converts "scraped without asking" into "engaged member built a thing". Not blocking but worth doing before any visible deployment or public demo.

## Things deliberately not committed

- Whether to deploy publicly at any point. Decided after Imagine signals interest.
- Public demo URL, auth, observability. Out of scope until showcase is greenlit.
- Real-time sync / incremental crawl / scheduled jobs. Snapshot is enough until proven otherwise.
- ~~Specific relevance scoring algorithm beyond "title-weighted match with no org-tag pollution". BM25 / embeddings / learned-to-rank are interesting but not needed for v1.~~ **Superseded by [issue #29](https://github.com/Ubeydu/imaginejobs/issues/29):** V1 search engine + scorer architecture is now committed in [search-architecture.md](search-architecture.md). The substrate is SQLite FTS5 with `tokenize='trigram'` and column-weighted `bm25()` for the free-text path; the composite scorer combines that with recency, dedup-canonical bonus, description quality, role-match, language-match, and tech-stack-match. Specific weight values + scoring formulas are still deferred — they get calibrated once [#30](https://github.com/Ubeydu/imaginejobs/issues/30) lands the imported corpus.

## Things to be careful about

- Cloudflare fronts the API. Throttle conservatively (we used 0.3 s between API calls and 0.5 s between HTML fetches with no issues; tighten if scaling up much beyond that).
- Send a meaningful `User-Agent` (the script sets `ImagineBerlin-Internal/0.1 (contact: contact@example.com)` — change as appropriate).
- The `has_description` flag perfectly predicts whether the per-job page actually has content. Use it. There's no point fetching the per-job HTML for `has_description=False` jobs.
- The per-job API endpoint requires auth; the per-job HTML page is the only way to get descriptions.
- Org industry-tags describe the *company*, not the job. For ranking purposes, treat them as much weaker signal than title or description text.

## Where to pick up

A reasonable next session looks like one of:
- Capture the filter API shape via the browser (~5 min in devtools).
- Run the full 47k crawl now and start the Laravel scaffold next session.
- Sketch the data model and Meilisearch index design before any code.
- Refine the keyword vocabulary (web tech, German requirement, exclusion list) using the existing 50 descriptions as test data.

None of these blocks the others.

---

## App build — V1 lock-in (post-Phase-5 design conversation, 2026-05-07)

After the analysis pillar (Phases 0–5) wrapped, we held a design conversation that locked in the shape of the app build. Two things to carry forward: the V1 spec, and the V2 "candy" features held in reserve for the Imagine pitch.

**Note on canonical authority**: this section captures the high-level V1 shape. **For the deliberated product/UX decisions** behind every filter and surface — language semantics, role taxonomy treatment, years filter heuristic, radius slider, cluster card design, and 11 more threads — see [v1-design-log.md](v1-design-log.md). That doc is the workspace where each decision was pressure-tested against the data; it is the source of truth for the rationale behind everything described below. [defaults-rationale.md](defaults-rationale.md) carries the per-config-entry lookups; this section is the narrative.

### V1 — what we're building

**Mirror Imagine's stateless flow; differentiate on filter quality.** The current Imagine portal is no-account, no-login, no-apply-tracking — a curated catalog with click-out-to-apply. We keep that flow exactly, with one architectural addition: a smart filter + dedup layer powered by the Phase 1–5 derived signals.

**Three pages, one config file, zero accounts:**

1. **Search index** — filter bar (Tier-4 country, language, years-of-experience, role taxonomy, tech-stack include/exclude, city radius, seniority, work mode, salary, industry, company) + result list with cluster cards (collapsed by default, click to expand inline).
2. **Job detail** — mirrors Imagine's layout. `[Apply now]` → external URL (no mediation).
3. **Per-company page** — mirrors Imagine's "see more positions at X". Cluster cards work here too.

**UI controls — exactly three:**

- Per-card **expand / collapse** (click the chevron; no persistence).
- Global **"Group similar listings"** toggle in the result header (default ON; one source of truth; reversal lives at the same control).
- Per-job **"Read more"** → detail page (mirrors Imagine).

**Defaults** live in the smart-defaults engine ([`web/config/imagine_defaults.php`](../web/config/imagine_defaults.php)) — a structured config of default filter state, filter prominence tiers, and composite sort weights. Every default has a transparent rationale block in [defaults-rationale.md](defaults-rationale.md) (why / source / revisit-when / what-it-changes / falsification-test). The defaults are persona-agnostic by design (per [design-principles.md §7](design-principles.md#7-persona-agnostic-design)) — they serve any candidate, NOT a specific user. One-line edits to the config swap the demo cohort without touching application code; in V2, learned per-user weights override these defaults (defaults become the prior).

**Stack**: Laravel 13 + Vue + Inertia + Pest + SQLite (loaded from the Phase 0–5 JSONLs). Local-only deploy.

**Snapshot honesty** (locked 2026-05-08, driven by [audit check 6](investigation/data_claims_audit.md)): V1 is a frozen snapshot of Imagine's board. The corpus has no per-record freshness signal (`expiresAt`/`closedAt` are 0% populated) — we cannot tell which jobs are still open. Two UX commitments:

1. **A snapshot-date ribbon** appears at the top of every result page: *"Snapshot of Imagine's board from {DATE}. Some listings may already be filled — apply via the company link to confirm availability."* Tiny copy commitment, big honesty payoff. Aligns with [design-principles §3 (trust the candidate's judgment)](design-principles.md#3-trust-the-candidates-judgment).
2. **The recency-sort signal anchors on the corpus's max `created_at`**, not on "now" — see [defaults-rationale.md `recency`](defaults-rationale.md). A "now"-anchored decay would flatten the entire ranking once the snapshot is even a few weeks old.

**Location filter** (locked 2026-05-08, driven by [T18 design pass](v1-design-log.md#t18--locationtype-design-pass) + [analyst report](investigation/area_type_design_pass.md), [#38](https://github.com/Ubeydu/imaginejobs/issues/38)): the V1 location filter has a primary "Cities" typeahead (`locality + postal_town`, covers 85.14% of records), a secondary "Regions" tab (`admin_level_1/2`), and a radius slider that's enabled only for city-shaped picks. The country centroid is 6 km from Madrid but 508 km from Barcelona — `within-50km-of-Spain` is mathematically incoherent, so radius is hard-disabled for country/continent/global/political picks. **Two known limitations**:

1. **The "Lyon problem"** (~15% of records): some records have city info in the title that's lost from `location_details` entirely (e.g., "Alternance — LYON" tagged only `country=France`). A candidate filtering for "Lyon" via the typeahead will not see this job. Title-derived city extraction is V2 candy. V1 ships with this gap **documented**, not fixed.
2. **Tier-4 contamination in `location_details`** (~6.7% of multi-type records): some Tier-4 records carry US-state-level entries (e.g., a CZ Foot Locker job's only locality is `Republic, PA, USA`). Tracked at [#39](https://github.com/Ubeydu/imaginejobs/issues/39); blocks #30. The import script will filter these at ingest before the V1 build starts.

**Search engine** (locked in via [issue #29](https://github.com/Ubeydu/imaginejobs/issues/29), 2026-05-08): hybrid SQL + FTS5. Structured filters run as plain SQL/Eloquent queries against the relational schema. The free-text search box runs through SQLite's FTS5 virtual table (`tokenize='trigram'`) which indexes `title + description_text + indexed_org_name`. Results are ranked in PHP via a **composite scorer** that combines column-weighted FTS5 BM25 with non-text components (recency, dedup-canonical bonus, description quality, role-match, language-match, tech-stack-match). Each result carries a per-component score breakdown that powers an explainer-mode UI affordance. **Full architecture: [search-architecture.md](search-architecture.md).** Specific weight values + scoring formulas are deferred to a calibration phase that runs once [#30](https://github.com/Ubeydu/imaginejobs/issues/30) lands the imported corpus.

**Headline scope reduction the candidate experiences:** 46,955 raw → 23,656 Tier-4 → 13,158 deduplicated → *aspirational* ~200–500 personalized after filters. *"From 47k to 247 in a few clicks."* *(Post-2026-05-09 refresh: 23,841 Tier-4 → 13,575 deduplicated; numbers are stable to within 2-4% so the headline still holds.)*

> **Empirical validation pending** (per [v1-design-log T06](v1-design-log.md#t06--demo-narrative--empirically-validated)): the `~200-500` figure has not been validated against the actual default-filter chain. Once the import script (#30) lands, run a SQL query simulating a typical candidate journey (e.g. `English speaker, Germany, mid-senior, software role`) end-to-end and adjust the headline if the actual range is materially different.

### V2 candy — held in reserve for the Imagine pitch

State-based features deliberately NOT in V1, held as talking points for the Imagine pitch conversation. **Full discussion lives in [v2-candy.md](v2-candy.md)** — that doc covers each item's rationale, V1 limitation it addresses, build cost, UX risks, plus the "what we considered and dropped" trail and a suggested demo flow.

Quick index, for the version-1-handoff to a future session that hasn't loaded the standalone doc:

1. **Email job alerts** powered by our filter set (cheapest; sits at V1/V2 boundary; no login required since Imagine already does email-only alerts).
2. **Saved candidate profiles** (multiple, named) — migrant juggling Berlin tech AND Munich finance saves both, gets one digest each.
3. **Apply tracker (personal CRM)** — highest candidate-value feature; per-ID marks (never per-cluster — authorship beats analysis); the migrant's *"23 applies across 4 countries — don't lose them."*
4. **Hide / mute persistence** — `[Hide this employer]` sticks across sessions, reversal lives in a single visible `Hidden (47) [Show all]` panel.
5. **Smart re-discovery** — *"5 new jobs match your saved profile since you visited 3 days ago"* — at the top on return.
6. **Multi-language UI chrome** — filter labels in DE/FR/ES/IT/PL/etc.; job listings stay in original language; migrant-first design.

Bigger-vision items (cohort filtering, two-sided matching) — see [v2-candy.md](v2-candy.md#bigger-vision-candy-probably-too-far-for-an-early-conversation).

### Design principles that locked in during the conversation

These belong with [design-principles.md](design-principles.md) eventually, but capturing here first so they're not lost:

- **Reversibility lives at the same control as the action.** No hidden settings panel where past clicks go to die. If the candidate can do X, they can un-do X using the exact same visible control. Implication for V2: every persistent feature needs a visible "where is the state?" affordance.
- **Authorship beats analysis.** ID = identity (source-authoritative, never overridable). `dedup_canonical_id` = a *presentation grouping*, not an equivalence claim. The UI never says "Job A = Job B" — it says "+87 similar listings" and "what differs across them". Per design-principles §3 (trust the candidate's judgment) and §11 (server-side hiding is forbidden).
- **Pipeline shape ≠ UI claims.** `cluster_strategy` (s1 / s2_t085) is a backstage diagnostics field; the UI never reads it. Tiering confidence in the UI based on which-strategy-caught-this-record would couple UI to pipeline implementation, and small data-engineering choices would silently appear as confidence claims. Substitute: surface variation honestly (per design-principles §12), let the candidate self-assess.
- **State features are pitch candy, not V1 scope.** V1 is stateless because Imagine's portal is stateless. Adding state is an architectural choice that changes the operational profile (DB tables, GDPR considerations, email-deliverability ops). Park it for the conversation.
