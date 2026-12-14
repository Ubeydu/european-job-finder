# V2 candy — state-based features for the Imagine pitch

State-based features deliberately **NOT** built in V1, held in reserve as talking points for the Imagine Foundation conversation. Each one is a real value-add that V1's stateless mirror doesn't ship; surfaced as *"here's what V1 deliberately stops short of, and here's what we could build together if you're interested."*

This doc has two audiences:

1. **Future me / future agent** — so the demo talking points and their reasoning don't get lost between sessions.
2. **The pitch conversation itself** — these notes are sharp enough to read directly when prepping a meeting.

For V1 context (what's actually being built): [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07).

For the design principles that surfaced during the conversation that produced this list: [plan.md "Design principles that locked in during the conversation"](plan.md#design-principles-that-locked-in-during-the-conversation) and [design-principles.md](design-principles.md).

---

## Why we hold these features in reserve, not ship them in V1

Three reasons, in priority order:

1. **Scope honesty.** Per CLAUDE.md, "v1 serves one user; multi-member is a future-Imagine-pitch consideration." The V1 demo target is *"I personally use this to find jobs"*, not *"this is a multi-tenant SaaS."* Adding state in V1 would either be a fake demo (state for one user, no real persistence story) or scope creep into a platform we haven't agreed to build.
2. **Architecture clarity.** Imagine's portal today is stateless on purpose — they're a curated catalog, not a recruiting platform. State is a different operational profile (DB tables, GDPR considerations, email deliverability ops, account-recovery flows, abuse mitigation). It's a real product decision, not a sprint task.
3. **Demo narrative.** A V1 that mirrors their existing flow exactly (with our smarter filter layer underneath) is a clearer story than a V1 that adds half a recruiting platform on the side. The candy is more compelling *as candy* than as half-shipped code.

The V1/V2 boundary is sharp on purpose: V1 is a no-state mirror, V2+ is the optional state layer, and the candidate's experience improves at every step.

---

## Infrastructure caveat: most candy needs LIVE data, not the V1 snapshot

Surfaced by [investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 6 (2026-05-08): the V1 corpus has **no per-record freshness signal**. `expiresAt` and `closedAt` are 0% populated across all 22,503 records. We have no way to tell, from the snapshot alone, which jobs are still open vs already filled.

This is consistent with V1 being a snapshot product — but it has a real implication for V2 candy framing. **Several candy items implicitly assume freshness data**:

- **#1 (email alerts)** — *"new jobs since you last subscribed"* requires knowing what's new and what's still active.
- **#3 (apply tracker)** — *"is the job I applied to 30 days ago still open?"* requires per-record close-state.
- **#5 (smart re-discovery)** — *"5 new jobs match your saved profile since you visited 3 days ago"* requires both new-job detection and active-job filtering.

These features cannot be built on the V1 snapshot data alone. They require a **live re-crawl pipeline** running on a schedule (daily / weekly), with diffs computed against prior crawls. That's not "turning on a hidden field" — it's a real infrastructure investment (storage, scheduling, change detection, re-deduplication).

The pitch should be honest about this: candy items #1, #3, #5 are *"with a periodic re-crawl pipeline, here's what becomes possible"*, not *"here's what we'd unlock by just enabling a switch."* Items #2 (saved profiles), #4 (hide / mute persistence), and #6 (multi-language UI chrome) work on the snapshot data alone and can ship without freshness infrastructure.

---

## How we picked these specific candy items

The shortlist passed three filters:

- **Candidate-centric, not platform-centric.** Each candy makes the migrant job-seeker's life materially easier, not just easier to *administer* the catalog from Imagine's side.
- **Cheap-to-build OR cheap-to-explain.** No big-bang features that need a full build to demo. Each one can be shipped on its own as an additional iteration.
- **Anti-flaky.** No "apply to all" coarse-grain controls (semantically muddy, bug-prone) and no settings that hide their own reversal (the *"where do I undo this?"* trap). Every persistent feature has a single visible reversal control.

Candy items are listed in **rough build-cost order** — start of the list = cheapest to ship; end = bigger ambition.

---

## The candy items

### 1. Email job alerts, powered by our filter set

**What.** The candidate enters their email and gets a daily (or weekly) digest of new jobs matching their current filter context. Same flow as Imagine's existing alerts — no login, just an email subscription. No alert UI, no preferences panel, no account.

**Why Imagine cares.** They already run email alerts via Getro. *Ours fire on language requirements + years-of-experience + role function + tech-stack + dedup-aware results.* The gap between "Germany + senior" and "Backend dev who speaks DE+EN, ≤4 years experience, knows Vue/Laravel/AWS, not in the Postbote 257-cluster" is the entire Phase 1–5 pipeline — and an email alert is the cheapest way to put that pipeline in front of a candidate over time, not just on first visit.

**V1 limitation it addresses.** V1 is one-shot: the candidate has to come back to see new postings. Alerts close the loop.

**Build cost.** Smallest item on this list. One outbound email service (Postmark / Mailgun / SES), one cron job, one email template, one `(email, filter_state, last_seen_max_id)` table. ~1–2 days of focused work.

**UX risks.** Standard email-deliverability stuff — bounce handling, unsubscribe links, transactional vs marketing classification. None of it new territory. The alert frequency (daily vs weekly vs *"only when there's something new"*) is a UX call worth A/B'ing if traffic warrants.

**Why this is the V1/V2 boundary item.** Email alerts are stateless from the candidate's perspective (no login, no profile UI). Imagine already runs them. They're the cheapest first stateful add and the most aligned with Imagine's existing pattern.

### 2. Saved candidate profiles (multiple, named)

**What.** A candidate can save filter sets as named profiles — *"Berlin tech roles"*, *"Munich finance roles"*, *"Anywhere remote with Vue"*. Each profile gets its own email digest. Switching between profiles loads the saved filter context into the search page.

**Why Imagine cares.** Migrant job-search journeys are non-linear. A candidate maps to several plausible identities over months — *"if I land a backend job, great; if not, I'll pivot to data."* Saved profiles is how they keep both threads warm without rebuilding filters every visit. Maps cleanly to Imagine's mission of supporting non-linear hunts.

**V1 limitation it addresses.** V1's filter state is in-URL-only — closing the tab loses everything. Profiles are filter-state-with-a-name + persistence.

**Build cost.** Small. `profiles` table (`id`, `email`, `name`, `filter_json`, `created_at`). Light UI: profile dropdown in the result header, "Save current filters as new profile..." action, rename, delete. Email-bound (no account); a magic link on the email confirms ownership for cross-device load.

**UX risks.** Profile-name collisions across users (mitigated by email-binding). Profile name overflow in narrow viewports (truncation rules). The bigger-than-engineering risk: feature creep — once you have profiles, you start wanting per-profile sort order, per-profile dedup-collapse-or-not, per-profile language preference. Resist that during build; ship vanilla profiles first.

### 3. Apply tracker (personal CRM)

> **2026-05-21 update.** A minimal client-only slice of this candy shipped in V1 via [#88](https://github.com/Ubeydu/imaginejobs/issues/88): a per-id "Applied" marker backed by `localStorage` (key `imaginejobs:applied:v1`, map `{<id>: <unix_ts>}`). Manual toggle on ResultCard, per-member on ClusterCard, and on the detail page. Zero server state — no table, no migration, no Inertia prop, no account. Per-browser, per-device, wiped by clear-browsing-data; absent in incognito after the window closes. The rest of this section (multi-state workflow, "My applications" view, cross-device sync, notes) remains V2 candy — what shipped is the *marker*, not the *tracker*. The carve-out is justified because the marker needs zero infrastructure (no live data, no auth, no email), the tracker proper still does. See findings.md §18 pt 6 for the design-principle reconciliation. Follow-up: [#101](https://github.com/Ubeydu/imaginejobs/issues/101) adds a "sort marked first" toggle that piggybacks on this localStorage set — also a lightweight slice of this candy, not a replacement for it.

**What.** A candidate can mark applications as `applied / followed-up / rejected / offered`. Per-job ID, never per-cluster (per the dedup principles — authorship beats analysis; we never claim cluster members are "the same job"). The candidate sees a "My applications" view with all their marks, sortable / filterable.

**Why Imagine cares.** This is the highest candidate-value feature on the list. Migrants run multi-month, multi-country hunts; juggling 23 applies across 4 countries and 6 weeks is real. *"Don't lose them."* No existing free tool serves this niche well — Trello / Notion / spreadsheets all require manual entry; we have the source data already, the candidate just clicks a marker.

**V1 limitation it addresses.** V1 has no notion of the candidate's apply history. Each visit is fresh.

**Build cost.** Medium. `applies` table (`email`, `job_id`, `state_enum`, `notes`, `applied_at`, `last_state_change_at`). UI is the bigger lift: per-job state-change buttons, "My applications" page with filtering by state, pagination, optional notes field. Re-rendering the search page with applied-state on rows (subquery: `LEFT JOIN applies USING (email, job_id)`).

**UX risks.** This is where the **reversibility-at-the-same-control principle gets stressed**. If a candidate marks "applied" by mistake, the un-mark must be visually colocated. If they want to bulk-clear, there must be a single visible affordance for it ("My applications" page → multi-select → bulk reset state). The state-machine has to feel obvious, not buried.

The other risk: apply-tracker-as-light-CRM is a *real product*, not a feature. Once shipped, candidates expect calendar reminders, follow-up scheduling, integration with email, etc. Boundary policing is essential — start vanilla, push back on scope creep.

### 4. Hide / mute persistence

**What.** A candidate clicks `[Hide this employer]` or `[Hide this template family]`; the choice sticks across sessions. Hidden items disappear from search results until restored.

**Why Imagine cares.** The Postbote / Verkäufer / Ausbildung-Verkäufer template flood is real. Some candidates simply *don't want to see those employers*. Hide-persistence is them saying so once and being respected.

**V1 limitation it addresses.** V1's grouping helps (87 ALDI listings collapse to 1 card), but if the candidate wants to dismiss ALDI entirely, they have to scroll past the card every visit. Hide solves that.

**Build cost.** Medium. `hides` table (`email`, `target_type` ∈ `{employer, cluster}`, `target_id`, `created_at`). Backend filter joins against it. UI affordances on each card.

**UX risks.** This is the canonical case for the *"where do I undo this?"* trap. The reversal MUST be visible: a single `Hidden (47) [Show all]` panel in the result header that lists everything muted, with one-click restore. **Never a settings page where past clicks go to die.** If we can't ship the reversal panel, we don't ship hide.

### 5. Smart re-discovery

**What.** When the candidate returns after some time away, the search results page surfaces a banner: *"5 new jobs match your saved profile since you visited 3 days ago."* New-since-then = job IDs higher than the candidate's `last_visit_max_id` per profile.

**Why Imagine cares.** Email alerts catch the candidate when they're checking email. Smart re-discovery catches them when they're back on the site. Doubles the touchpoints with no additional friction.

**V1 limitation it addresses.** V1 has no memory of when the candidate was last here, so it can't tell them what's new. They have to scan the whole result list to know.

**Build cost.** Small once profiles + alerts already exist. Add `last_visit_max_id` column to profiles; re-render search index with a "new since last visit" badge / sort treatment for newer-than-that records.

**UX risks.** Don't over-promise *"5 new jobs!"* if those 5 are all in a Postbote cluster the candidate has already dismissed (interaction with hide-persistence). The new-since-then count should respect filters and hides.

### 6. Multi-language UI chrome

**What.** Filter labels, button text, page titles, navigation in DE / FR / ES / IT / PL / NL / PT / RO. Job listings stay in their original posting language — only the chrome translates.

**Why Imagine cares.** Migrant-first design. A candidate may read English at B1 and English JDs are fine, but navigating an EN-only UI for hours adds friction. Their native language for chrome is a low-cost gesture of respect.

**V1 limitation it addresses.** V1 is EN-only chrome. Adequate for an English-fluent demo audience, suboptimal for the actual user.

**Build cost.** Medium. Standard Laravel i18n (`resources/lang/*.json`). One file per language, ~150 strings each. Native-speaker review per language is the slowest part.

**UX risks.** Translation drift between releases (label changes in EN don't propagate to other languages until someone updates them). Mitigation: CI check for missing translation keys.

**Why it's on this list despite not strictly needing state.** Pairs naturally with the rest as a polish layer — once the candidate has a saved profile and an email alert, they're a *returning user with a relationship to the app*, and the language-of-respect detail starts mattering more.

### 7. Live filter-mix banner

**What.** A one-line banner above the result list summarizing the language mix of the currently-filtered jobs: *"Of the 4,231 jobs matching your filters, 67% are written in English, 24% in German, 9% in French."* Could extend to other dimensions (role mix, country mix) but language is the most informative.

**Why Imagine cares.** Surfaces a real diagnostic Imagine doesn't have. Demystifies the country×language mismatch findings.md §13 documents (e.g., 63% of Spain jobs are written in English despite Spanish being the local official language). The banner gives candidates the data Imagine's portal hides.

**V1 limitation it addresses.** V1 ships clean: filter bar + result count + cluster cards. The banner is honest extra information; deferring keeps V1 focused.

**Build cost.** Trivial — one GROUP BY per query. The data is already there (`primary_language` per record).

**UX risks.** Visual clutter — adds a row above an already-busy result list header. Could become noise if shown on every state. Mitigation: only render when filter set is non-trivial (≥1 active filter).

**Critical care needed in copy.** Per [v1-design-log T07](v1-design-log.md#t07--language-filter--default-and-semantics), `primary_language` (what the JD is *written in*) and `requires_languages` (what the candidate must *speak*) are different fields and conflating them in copy is dishonest. The banner uses `primary_language` stats; copy must say "written in" or "language of the JD" — not "require." The filter operates on `requires_languages` separately.

**Source.** [v1-design-log T12](v1-design-log.md#t12--live-filtermix-banner--v1-or-v2). Originally surfaced as forward-looking in [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes) "Implications for filter UX."

### 8. Polluted_v2 detection + Nagel cluster fix

**What.** Extend the `is_polluted` flag (per [findings.md §11](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption), currently length-based at ≥30k chars) to detect content-pattern pollution — specifically the cookie-policy / consent-banner text scraped where the description should be. The known case is **the Nagel Logistik 259-cluster**: 259 records whose description field is cookie-policy text; the records pass length-based pollution (length is normal) but their content is unusable.

**Why Imagine cares.** This is a visible-quality issue. In V1, the Nagel cluster surfaces with cookie-policy text as the canonical card content — known V1 ugliness per [v1-design-log T03](v1-design-log.md#t03--clusters-with-no-variation--show-or-hide). The candidate sees a card that's literally a privacy notice, scrolls past, and judges the catalog. V2 fixes this.

**V1 limitation it addresses.** V1 surfaces the Nagel cluster as content-empty cards. Cosmetically rough; not a blocker but worth fixing soon.

**Build cost.** Small. Pattern-match common cookie/consent text fragments at import time; flag matched records as `is_polluted_v2 = 1`. Hide from cluster card surfacing (per T03's resolution depending on T13). ~5 hours of work including spot-check.

**UX risks.** Could over-flag if patterns are too aggressive. Mitigation: hand-curated pattern list, spot-checked against the 22.5k-record corpus before deploying.

**Why this is V2 not V1.** Per [v1-design-log T13](v1-design-log.md#t13--pollution-v2--extend-to-cookietext-patterns), the user opted to defer this — V1 ships with the known ugliness, V2 closes the data-quality gap. Keeps V1 scope tight.

**Source.** [v1-design-log T13](v1-design-log.md#t13--pollution-v2--extend-to-cookietext-patterns) + [findings.md §18 closing notes](findings.md#18-content-hash-deduplication) (originally flagged as future work).

### 9. Filter-feedback panel

**What.** A small panel attached to each result-page interaction that tells the candidate *more* than just "the count changed." Four sub-affordances:

- **Per-axis kill-breakdown.** When a filter is added, show *where* the dropped jobs went: *"Adding 'Germany' dropped jobs most heavily in US (–2,800), Brazil (–1,200), India (–900)."* Group-by aggregation on the dropped-record set.
- **Top affected orgs / roles on click.** *"Adding 'Senior' removed 95% of Deutsche Post but kept all of Auto1."* Surfaces which employers/categories the filter is biting into.
- **Relax-by-one numeric suggestions.** For numeric-axis filters (years, salary, radius), show small chips: *"Years ≤6 instead of ≤5 unlocks +234 jobs."*
- **Ranked relax ladder** for empty / near-empty states. *"Top 3 ways to widen: drop tech-required filter (+800), expand to FR+EN (+450), increase years cap (+200)."*

**Why Imagine cares.** Conventional filter UX treats each click as a black-box event. This makes the data behind each filter legible and actionable — exactly the kind of *"we treat the candidate as a partner, not a passive consumer"* affordance that pairs with [design-principles.md §3](design-principles.md#3-trust-the-candidates-judgment).

**V1 limitation it addresses.** V1 ships the kill-count chip ([v1-design-log T20](v1-design-log.md#t20--kill-count-chip-on-just-clicked-filter)) — answers *"how many jobs did my click kill?"* with a single number. This V2 panel answers *which* jobs, *where they went*, and *how to undo it incrementally*. The V1 chip is the seed; the V2 panel is the full crop.

**Build cost.** Moderate. Each sub-affordance is one or two GROUP BY queries on top of the data layer FE-2 ships (the counterfactual hints engine produces axis-level deltas natively; the breakdowns extend that to *what's inside* each axis). Frontend work to render small panels with hover-expand affordances.

**UX risks.** Information density — every click producing a panel can become a wall of stats. Mitigation: panel appears as a small hover-expand affordance, not always-on; collapsible per the candidate's preference.

**Source.** Brainstorm 2026-05-12 (Lens A "per-axis collapse story" + Lens C "relax-by-one / ranked relax ladder"); seed lives in [v1-design-log T20](v1-design-log.md#t20--kill-count-chip-on-just-clicked-filter); pairs naturally with V2 candy #7 (live filter-mix banner).

### 10. Honest data-confidence layer

**What.** A set of small *"what we know, what we don't"* affordances that surface the corpus's quality and freshness boundaries inline rather than burying them in docs:

- **Years-coverage caveat copy.** Near the years filter: *"The years filter applies to ~20% of jobs that state experience explicitly; the other 80% are included as 'unspecified.'"* Backed by [findings.md §15](findings.md#15-years-of-experience-extraction-calibration).
- **Tombstone-awareness affordance.** A small footer on the result list: *"3,595 jobs from this snapshot have since been removed by employers. Hidden from results — see [recently removed]"* with a click-through to a "recently removed" archive. Backed by `is_deleted` tombstones already in the V1 schema.
- **Delta-since-last-snapshot.** When two snapshots have been imported, surface a ribbon: *"47 new jobs match these filters since the previous snapshot · 12 of your matching jobs were removed since."* **Requires the periodic-recrawl infrastructure** that the *Infrastructure caveat* section above notes is shared with candy items #1, #3, #5.

**Why Imagine cares.** Imagine's own portal is opaque about its data shape — candidates encounter *"5,485 skipped"* warnings in build logs but see a clean number in the UI. We make the gap legible. Particularly important for years / salary which have ≤30% population.

**V1 limitation it addresses.** V1 ships [T21](v1-design-log.md#t21--result-header-transparency-line-dedup-collapse--polluted-exclusion)'s transparency strip (dedup collapse + polluted exclusion). That covers the *count* gap (why our number differs from Imagine's) but not the *signal* gap (why some filters apply to most jobs vs. only 20% of jobs). T21 is the count-honesty floor; this candy is the signal-honesty layer above it.

**Build cost.** Years-coverage copy = inline string per filter, near-zero cost. Tombstone affordance = one COUNT query + a `/removed` archive page (small Vue route). Delta-since-last-snapshot = requires the re-crawl pipeline (see *Infrastructure caveat* section above).

**UX risks.** Caveat-overload — too many *"this is uncertain because…"* lines can erode trust rather than build it. Mitigation: each caveat appears only when contextually relevant (years caveat only when years filter is active; tombstone footer only when ≥1% of the snapshot has been removed).

**Critical care needed in copy.** Per [design-principles.md §13](design-principles.md#13-empirical-human-validated-calibration), caveat language must be honest about uncertainty without sounding apologetic. *"~20% of jobs state experience explicitly"* is fine; *"we're not sure how to interpret this"* erodes trust.

**Source.** Brainstorm 2026-05-12 (Lens D "honesty about what's hidden"); related to T21 (count transparency, V1) and [v1-design-log T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) (snapshot ribbon, V1).

### 11. Search-explainer extension

**What.** Extensions to the per-result score-breakdown affordance ([search-architecture.md §6](search-architecture.md)). V1 ships the basic explainer mode (per-result `score_breakdown` panel with weighted contributions); these are richer affordances on top:

- **Free-text match-source breakdown.** For a query like `"python backend"`, show which FTS5 column produced the match: *"matched in title (rank 1.0), description (rank 0.3), org-name (no match)"* — surfaces why a result ranked where it did, complementing the explainer mode.
- **Query reformulation hints.** When the candidate's query is close to a known corpus alias, suggest the canonical form: *"You searched 'reactjs' — also tried 'react' (+89 hits)"* or *"'k8s' → 'kubernetes' has 132 more hits in this slice."* Backed by a small alias table seeded from the search-term-distribution work ([investigation/search_term_distribution.md](investigation/search_term_distribution.md)).
- **Cluster-variation-on-hover.** When the candidate hovers a cluster card showing *"+86 similar"*, expand inline to show the variation breakdown: *"+86 similar jobs across 23 cities (Berlin 12, Munich 10, Hamburg 8, …); same template, varying by city only."* Backed by the per-cluster variation data already produced in [investigation/phase5_strategy1_variation.md](investigation/phase5_strategy1_variation.md).

**Why Imagine cares.** Search rankings are opaque by default in most platforms. The explainer extension turns search into an interactive tool where the candidate can ask *"why this rank?"* and *"what did I just search?"* and get real answers. Portfolio-grade differentiator over Imagine's black-box BM25.

**V1 limitation it addresses.** V1's explainer mode ([search-architecture.md §6](search-architecture.md)) ships with the basic per-component breakdown (`freetext`, `recency`, `role_match`, …). It does NOT break down *where inside the FTS5 columns* a free-text match landed, nor suggest reformulations, nor expand cluster variation on hover.

**Build cost.** Match-source breakdown = small extension to the FTS5 wrapper (use `highlight()` or column-specific `MATCH` introspection). Query reformulation = alias table + simple lookup; needs a small curated alias dictionary (separate from the tech-vocabulary table). Cluster-variation-on-hover = renders existing data; no new computation.

**UX risks.** Match-source can be noisy on terms that appear in all three columns. Mitigation: only render when a column-skew is meaningful (≥2× ranking difference).

**Source.** Brainstorm 2026-05-12 (Lens F "search transparency" + Lens G "cluster substrate"); pairs with the V1 explainer mode in [search-architecture.md §6](search-architecture.md).

### 12. Remote-job scope expansion beyond Tier-4 Europe

> **Note.** Unlike items 1–11 this is a *corpus-scope* expansion, not a state-based feature — but it's deferred for the same V1/V2 reasons, so it lives here (cf. item 8 polluted_v2, also non-state). Surfaced 2026-06-11.

**What.** Include the ~282 non-EU jobs tagged `work_mode=remote` that the V1 crawl excludes. Today the crawler hard-filters `searchable_locations: TIER4` ([research/filtered_crawl.py](../research/filtered_crawl.py)), so **zero** non-EU jobs — even fully-remote ones — are ingested. The candy: a remote carve-out so a candidate can see (and apply to) globally-remote roles regardless of the company's HQ country.

**Why Imagine cares.** A migrant can earn from a fully-remote global role *from anywhere* — including while still in their home country pre-relocation, or while in Europe on another basis. The original Europe-only rule was reasoned on the **dominant** non-EU case (partner-company *domestic* blue-collar feeds — PepsiCo merchandisers in Texas, Bosch logistics in Brazil; see [findings.md §10](findings.md#10-board-composition-geographic-split-and-partner-feed-pattern)) and never carved out remote. This reclaims the slice that genuinely *is* applicable to the candidate.

**V1 limitation it addresses.** V1 shows European jobs only; a candidate explicitly seeking remote-global income sees none of the ~282.

**Build cost.** The crawl itself is cheap (~282 listings + per-job HTML = minutes; the search API supports `work_mode=["remote"]` with no location filter). The real cost is **architectural**: the import enforces a load-bearing invariant — its sanity check asserts `Non-Tier-4 country leakage: 0 (must be 0)` (from [#39](https://github.com/Ubeydu/imaginejobs/issues/39)). Relaxing it to "non-Tier-4 allowed *iff* `work_mode=remote`" is a deliberate change to a guardrail, not a config tweak. Plus the **UI**: the entire [T18](v1-design-log.md#t18--locationtype-design-pass) location/typeahead/radius system assumes Tier-4 geography — a remote non-EU job's "location" is meaningless for radius search, so it needs a distinct "Remote · non-EU" treatment that de-emphasizes geography. Phase 9 should be run on these to surface work-authorization gates before display.

**UX risks.** Two. (a) **"Remote" ≠ "apply-from-anywhere"** — many of the 282 are "remote within [country]" gated on local work authorization (a remote US role still needs US work auth), as unreachable for an EU-based migrant as an on-site role; the genuinely-actionable subset is smaller and needs Phase 9 work-auth signals to isolate. (b) Showing a geographically-meaningless job inside a location-centric UI risks confusing the candidate unless clearly badged.

**Revisit trigger.** Don't build on vibes — run the cheap probe first: crawl + classify the 282 to get **N** = genuinely "remote, global, no local-work-auth gate." **N ≈ 20–40 → stays parked here; N ≈ 150 → promote to a V1 carve-out.** Empirical anchor (live API, 2026-06-11): board-wide remote = 467 (1.03% of 45,122) · Tier-4 remote = 185 · **non-EU remote = ~282** (tagged-remote floor; true remote likely higher but undetectable without description-mining the ~19k non-EU jobs).

**Source.** User insight 2026-06-11 (post-#134 refresh) — the Europe-only scope decision revisited; probe + angles in [findings.md §10](findings.md#10-board-composition-geographic-split-and-partner-feed-pattern).

---

## Bigger-vision candy (probably too far for an early conversation)

These are real ideas but they're more about *what the platform could become* than about *what we'd ship next*. Worth knowing exists; don't lead with them.

### Cohort filtering

**What.** Imagine staff (or a partner NGO) curates "Recommended for X cohort" filter presets — e.g., *"Ukrainian refugees, English OK, open to relocation, entry-mid level"*. The candidate picks a cohort instead of building filters from scratch.

**Why interesting to Imagine.** Maps directly to their mission of serving specific migrant populations. Lets a partner NGO publish a vetted preset and point their constituents at it.

**Why it's far.** Requires a curation workflow (Imagine staff-side UI for creating / editing / publishing cohort presets) plus careful attention to the implicit-vs-explicit-bias dynamics of preset design. Real product surface, not a sprint task.

### Two-sided matching

**What.** Employer publishes a *"we want X profile"* spec; candidates with saved profiles matching it get notified. Goes beyond catalog into platform — Imagine becomes the matchmaker, not just the listing aggregator.

**Why interesting to Imagine.** Highest-leverage feature in the candy list — turns the catalog into a network effect. Employers come for candidates, candidates come for opportunities.

**Why it's far.** Big architectural change (employer accounts, employer-side workflows, recruiter abuse mitigation, GDPR for two-sided data flows). V3+ if at all. Not for the first conversation; mention only if Imagine signals platform ambition.

---

## Demo flow — how to use this list in a conversation

Suggested ordering for a 30-minute meeting:

1. **Open with V1 demo.** Show the search index, the dedup grouping, the filter set, the result count narrowing. No state features, just the catalog quality. *"Here's what V1 already does — same flow as your portal, different result quality."*
2. **Lead candy with #1 (email alerts).** It's the bridge from V1 to V2 because it requires no UI changes — just an email service. *"Your existing alerts run on Getro's filter shape; ours fire on language + years + role + tech-stack."* Lowest commitment ask.
3. **Follow with #3 (apply tracker).** This is the highest candidate-value feature. *"23 applies across 4 countries — don't lose them."* Migrants benefit most.
4. **Mention #2 and #4 as natural extensions** of #3 (saved profiles, hide/mute) — they share the same data layer.
5. **Save #5, #6 for if interest is high.** Smart re-discovery and i18n are polish; lead with them only if the meeting has the time.
6. **Hold the bigger-vision items** (cohort filtering, two-sided matching) for a follow-up conversation. Not first-meeting material.

The demo's center of gravity is the V1, not the candy. The candy is the *"and we could go further if you're interested"* hook at the end, not the main course.

---

## Design principles that govern any state addition

These surfaced during the post-Phase-5 design conversation and apply to V2 features whenever they're built. Captured in [plan.md](plan.md#design-principles-that-locked-in-during-the-conversation) and elaborated here:

1. **Reversibility lives at the same control as the action.** Every state change has a visible un-do at the same control that produced it. No settings panel where past clicks go to die. Implication: **every persistent feature needs a visible "where is the state?" affordance** — `Hidden (47) [Show all]`, `My applications`, `My profiles`, etc.
2. **Authorship beats analysis.** ID is source-authoritative identity; no analysis output (dedup grouping, near-duplicate detection, role classification, etc.) is allowed to claim equivalence. UIs say *"+87 similar listings"* and *"what differs across them"*, never *"these are the same job"*. Per [design-principles.md §3 + §11](design-principles.md).
3. **Pipeline shape ≠ UI claims.** Backstage diagnostics fields (`cluster_strategy`, raw similarity scores, classifier confidence values) NEVER appear in the UI. They live in the data plumbing for debugging and regression checks. Tiering UI confidence on which-pipeline-strategy-caught-something would couple UI to pipeline implementation choices.
4. **State features are pitch candy until decided otherwise.** Adding state changes the operational profile (DB ops, email deliverability, GDPR, abuse mitigation, account recovery). It's a real product decision, not a sprint task. Don't sneak state into V1 by accident; if a feature needs persistence, it goes on this list, not into V1.

---

## What we considered and dropped

For completeness — features that came up during the V1 design conversation and got dropped, so the reasoning isn't lost.

- **`[Apply to all]` coarse-grain marker (cluster-level apply).** Dropped because it's semantically muddy: *which* of the 87 listings did the candidate apply to? If they apply to one, do all 87 get marked? If they apply to several over weeks, how does the cluster card render? The right granularity is per-ID. The V2 candy #3 apply tracker is per-ID-only.
- **Per-cluster `[✗ Don't group these]` override.** Dropped because it creates persistent state with a hard-to-find reversal. The candidate could un-group ALDI Nord today, forget about it, and wonder why ALDI listings look weird tomorrow. The global *"Group similar listings"* toggle in the result header is the cheap escape hatch instead — one control, one source of truth, always visible.
- **Cluster auto-rebuild when filter narrows membership.** Dropped because it's expensive frontend complexity for marginal value. Backend just shows the post-filter count on the card (*"+22 similar"* if 23 of 87 cluster members survive the filter). The frontend doesn't recompute clusters live.
- **`[+ Re-group all]` master button.** Dropped because the global toggle already does this. Redundant control = noise.
- **UI confidence tiering by `cluster_strategy`.** Dropped because the s1/s2 boundary is a pipeline-implementation artifact, not a property of the data. Small data-engineering choices (one extra strip regex, threshold retune from 0.85 to 0.88) would silently appear as confidence claims. The 96-record S1 ALDI cluster and the 257-record S2 Postbote cluster render visually identically in V1.

---

## See also

- [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) — V1 spec (what's actually being built).
- [findings.md §18 "Content-hash deduplication"](findings.md#18-content-hash-deduplication) — Phase 5 deliverable, including the per-record `dedup_canonical_id` data the V1 grouping reads from. The variation-axis analysis there is what cluster cards display.
- [design-principles.md](design-principles.md) — load-bearing principles. §3 (trust the candidate's judgment), §11 (relevance > volume; server-side hiding forbidden), §12 (surface variation honestly) all govern this candy list.
- [contents.md](contents.md) — master doc index.
