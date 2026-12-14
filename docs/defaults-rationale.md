# Defaults rationale

The transparent assumption map for [`web/config/imagine_defaults.php`](../web/config/imagine_defaults.php). For every default value in that config, this doc records:

- **Why** this value
- **Source** — where the value came from (data finding / anecdote / convention)
- **Revisit when** — the trigger that should make us reopen the decision
- **What it changes** — the candidate-facing effect of the default
- **Falsification test** — how to know the default is wrong

If you change a value in `imagine_defaults.php`, update the corresponding block here. Every default carries a rationale block; no default is unexplained.

Sister docs:

- [findings.md](findings.md) — empirical corpus knowledge that backs most "data finding" sources below
- [design-principles.md §7](design-principles.md#7-persona-agnostic-design) — the persona-agnostic principle this engine implements
- [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) — where this engine fits in the V1 build
- [v2-candy.md](v2-candy.md) — what *isn't* in this engine (saved profiles, learned weights, etc. — those are V2)

---

## Who these defaults serve

The defaults are **persona-agnostic by design** — per [design-principles.md §7](design-principles.md#7-persona-agnostic-design), the app must serve any candidate Imagine's data could be useful to (software, sales, legal, HR, retail, logistics, healthcare, etc.). We do NOT bake in "Ubey is a Laravel/Vue web-dev targeting Germany" as the defaults.

That said, the V1 demo is targeting Imagine's actual audience. To keep the defaults *plausible* for that audience, this section captures what the author has observed in Imagine workshops. **This is anecdotal — not surveyed, not statistically derived.** Defaults that lean on this anecdote cite it explicitly.

### Anecdotal observations from Imagine workshop participation (author, 2025–2026)

- **Origin regions**: Middle East, Africa, South Asia (Global South / non-EU). Workshop participants are mostly migrants pursuing relocation, not EU-internal candidates.
- **Age**: young to middle-aged adults (estimate; not a structured survey).
- **Education**: bachelor's-level mostly, by impression.
- **Workshop language**: English. All calls observed are conducted in English. Native languages of participants vary widely; not directly observed.
- **German fluency**: some participants mention studying German, but fluent German is uncommon in workshops. Aspirational rather than working-level.
- **Target relocation country**: Germany dominantly. Other Tier-4 countries come up but Germany is the modal answer.
- **Job functions**: software-leaning by impression (likely a self-selection effect — software workers are over-represented at "find-a-job-in-Europe" workshops in general, not unique to Imagine).
- **Pain points raised**: (1) finding a job at all, (2) German language knowledge.

This anecdote is cited where load-bearing as **"anecdotal — author's Imagine workshop participation"**. Real data should refine or replace it. See "Falsification test" on each block.

### What this means for the defaults

Two things shape the defaults:

1. **The workshop cohort is English-speaking, Germany-targeting, and language-barrier-aware.** The `['en', 'de']` language default and the language-as-primary filter prominence both lean on this.
2. **The cohort is self-selected and narrow.** Imagine's *catalog* is broader (32 Tier-4 countries, 22 role categories, 47k jobs) than the cohort. Defaults should serve the cohort but not exclude the rest. So `countries = null`, `role_category = null`, etc. — only language gets a default, because language is the universal barrier; everything else stays open.

---

## `default_filters.languages = ['en']`

**Why**: Single-language default. Anchored in the workshop anecdote: workshop participants reliably speak English; German fluency is aspirational (some study it, fluency is uncommon). Defaulting to `['en','de']` would silently include jobs requiring fluent German that the candidate may not be able to actually do — stricter than the candidate's real capability.

The corpus *does* support `['en','de']` empirically (per [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes), the combination covers ~96% of records by required-language presence). But coverage is not capability. The candidate adds `de` in one click if they actually speak it.

Earlier framing (`['en','de']`) was reversed in [v1-design-log T07](v1-design-log.md#t07--language-filter--default-and-semantics) after pressure-testing the workshop anecdote against the data — concluded that empirical coverage and candidate capability are different questions.

Filter semantics: **strict subset** (`requires_languages ⊆ candidate.languages`) per [v1-design-log T07](v1-design-log.md#t07--language-filter--default-and-semantics). The filter operates on `requires_languages` (what the candidate must speak), NOT `primary_language` (what the JD is written in) — the two are different fields and conflating them in user-facing copy was specifically rejected.

**Source**: workshop anecdote (author's Imagine workshop observations) + design-principles.md §3 (trust the candidate's judgment) + design-principles.md §4 (don't be stricter than the source). Empirical corpus shape (findings.md §13) supports either default; the candidate-capability framing decided the call.

**Revisit when**:

- Imagine shares actual audience demographics (e.g. they survey, or share aggregate registration data).
- A non-Imagine cohort partnership opens up that targets a different country (refugees from Ukraine → PL/CZ/DE; LATAM partnership → ES/PT). The cohort would override the default.
- We add a candidate-side language picker as part of onboarding (V2). Defaults become the prior; user picks override.
- A Phase 1 re-run (after a fresh corpus crawl) reveals the language distribution has shifted by >5 percentage points.
- Adoption data shows candidates frequently *adding* `de` immediately on landing — at high enough rates, just default it back.

**What it changes**: First page load filters to jobs whose `requires_languages ⊆ ['en']`. That includes EN-only-required jobs and excludes records requiring any language other than English (DE, FR, IT, etc., plus bilingual sets like `{de, en}` since `{de, en} ⊄ {en}`). Candidate adds languages they speak to expand. Per-card display shows "Requires: EN" / "Requires: EN+DE" so the candidate sees AT A GLANCE why a job qualified.

**Falsification test**:

- If Imagine surveys their users and ≥ 70% report they CAN comfortably work in German, defaulting to `['en','de']` would be the right call.
- If post-launch data shows candidates routinely add `de` immediately on landing (≥ 50% of sessions), the single-language default is too conservative and adds friction.
- If candidates from a non-Germany-target cohort (e.g. Ukrainian refugees → Poland) report the default still hides their relevant inventory, deeper rework needed.

---

## `default_filters.countries = null`

**Why**: Country is the **strongest single narrowing axis** (`Germany` alone is 13.7k of 23.6k Tier-4 jobs — a ~58% cut). Defaulting to a country biases the *entire experience* toward our anecdotal sample (the Germany-targeting workshop cohort). Per [design-principles.md §7](design-principles.md#7-persona-agnostic-design), we don't bake in audience assumptions when there's a low-cost way to keep the door open.

The cost of leaving country open: the candidate sees ~46k jobs on first paint, including ~50% non-European (per [findings.md §10](findings.md#10-board-composition-geographic-split-and-partner-feed-pattern)) and must apply the country filter to narrow. The cost of defaulting to Germany: candidates targeting any other country see a misleadingly narrow result list before they realize they need to override.

We pick the open default because **mistakes are cheaper to recover from when the default is broad**.

**Source**: design-principles.md §7 (persona-agnostic) + findings.md §10 (board composition).

**Revisit when**:

- A cohort partnership clearly targets one country (not multiple) and the partner asks for a country-defaulted view.
- We add a "where do you want to relocate?" onboarding step (V2).

**What it changes**: First page load shows the full board (~46k jobs across 32 Tier-4 countries plus the 50% non-European inventory). Result count is high. Candidate must apply the country filter to get to a manageable number. (Note: the language default still narrows the result set materially — `['en', 'de']` cuts ~4% of Tier-4 by language alone, and combined with the implicit "Tier-4 only" scope baked into the catalog the candidate-facing total is closer to 22k than 46k.)

**Falsification test**:

- If post-launch session data shows >80% of sessions immediately apply a country filter, candidates would have been better served by SOME country default. The fix would be a cohort-specific default (e.g. `Germany` for the Imagine-workshop demo, `null` for everyone else), not a universal default.

**Radius slider** (per [v1-design-log T11](v1-design-log.md#t11--city-counts-in-typeahead--v1-or-v2)): when the candidate selects a city-shaped chip (`area_type = 'locality'`), a continuous radius slider (range 0–150 km, step 1 km, configurable max via `default_radius_max_km`) exposes nearby jobs with live count + named-cities feedback ("Includes: Potsdam (78), Falkensee (35), …"). Slider hidden for region/country/unrecognized chips per the conservative-by-default rule (better under-show than confuse). Robustness: import-time `area_type` audit + manual override config in `web/config/location_overrides.php`.

---

## `default_filters.seniority = null`

**Why**: Seniority distribution is wide (per [findings.md §5](findings.md#5-field-populated-rates-1020-job-stratified-sample) + [§13 seniority×language](findings.md#13-language-distribution-and-geo-language-regimes) — internships 26%, entry_level 25%, associate 10%, mid_senior 20%, senior 7%, director 4%, others <1%). No single value covers a majority. Defaulting to one would silently exclude candidates at any other career stage.

**Source**: findings.md §5 + §13.

**Revisit when**: candidate-side onboarding (V2) lets the user pick their own seniority once.

**What it changes**: candidate sees all seniority levels mixed; can apply the filter to narrow.

**Falsification test**: if >70% of sessions filter to one specific seniority, that's the default. Until we have that data, null is honest.

---

## `default_filters.work_mode = null`

**Why**: Per [findings.md §13/§5](findings.md): on_site dominates (~93%), with remote and hybrid tiny minorities. Defaulting to `on_site` would barely narrow the corpus; defaulting to `remote` would surface ~2% of records. Neither is informative. Plus per the [portal anatomy doc §2.11](investigation/imagine-portal-anatomy.md#211-work-mode-row-1--important-contradiction-with-findingsmd-5), Imagine collapses three enum values into two UI buckets (`On-site` includes hybrid; `Remote` may include hybrid) — work_mode is a low-signal filter for both candidate and corpus.

**Source**: findings.md §5 + portal-anatomy.md §2.11.

**Revisit when**: Phase 0+ analysis reveals a meaningful remote/hybrid sub-corpus we want to surface (currently it's noise-level).

**What it changes**: candidate sees all work modes; applying `Remote` cuts the corpus to ~2%.

**Falsification test**: if remote-work demand grows post-COVID-style and the corpus reflects it (>15% remote), revisit.

**UI overlay** (per [v1-design-log T15](v1-design-log.md#t15--workmode-32--follow-imagine-or-expose-three)): the filter UI exposes only TWO buckets, mirroring Imagine's pattern — `On-site` (subtext: "On-site and hybrid") and `Remote` (subtext: "May include hybrid"). The three-value enum (`on_site`, `remote`, `hybrid`) collapses to two user-facing options; Hybrid is bundled into both buckets. Hybrid is rare in the corpus (per findings.md §5; <2% observed) so candidates lose nothing meaningful by not having a Hybrid-only option.

---

## `default_filters.tech_stack = null`

**Why**: Tech stack is **opt-in, not opt-out**. Defaulting to specific technologies (e.g., `Laravel`, `Vue`, `Python`) would (a) bake in a software-bias which violates [design-principles.md §7](design-principles.md#7-persona-agnostic-design) — Imagine's audience includes retail, logistics, healthcare, sales candidates whose tech_stack should always be empty, and (b) make the demo feel "this is Ubey's app." The whole engine is built to *avoid* that.

**Source**: design-principles.md §7 + findings.md §17 (tech-stack vocabulary calibration — only ~9.8k of 22.5k records have any tech term at all; most jobs are non-software). *(Post-2026-05-09 refresh: 8,387 of 23,221 = 36.1%, ratio holds.)*

**Revisit when**: the candidate provides a profile (V2) — then their stated stack overrides the default.

**What it changes**: tech_stack filter is empty by default; software candidates explicitly add their stack to see relevant results.

**Falsification test**: if non-software candidates report being shown software jobs prominently in V1 (because no tech filter narrows it down), we may need a function-based pre-filter — but that's `role_category` territory, not `tech_stack`.

**Input UI** (per [v1-design-log T10](v1-design-log.md#t10--tech-stack--candidate-input-shape)): per-session text input with typeahead over the 389 canonical TECH_TERMS (per [findings.md §17](findings.md#17-tech-stack-vocabulary-and-extraction-calibration)). Two-way modality toggle: *"this is non-negotiable"* (required-only match) vs *"any mention is fine"* (default). No profile persistence across sessions in V1; matches the stateless flow.

---

## `default_filters.years_experience = null`

**Why**: No default applied; opt-in only. Per [findings.md §15](findings.md#15-years-of-experience-extraction-calibration), only ~19.6% of corpus records have an extractable years signal. Defaulting to a value would silently exclude ~80% of records (those with no signal). Filter is candidate-typed, not pre-defaulted.

**Filter semantics** (per [v1-design-log T09](v1-design-log.md#t09--years-filter--full-filter-sort-signal-or-drop)): heuristic-driven hard filter — hide ONLY when the JD explicitly requires more years than the candidate has. SQL: `WHERE extracted_years_min IS NULL OR extracted_years_min <= :n`. No-signal records always included (per design-principles.md §4 — don't be stricter than the source).

**Input UI copy** (per [v1-design-log T09](v1-design-log.md#t09--years-filter--full-filter-sort-signal-or-drop)):

- Label: **"Years of experience in your target field"**
- Helper text: *"Career-changers: count only your years doing the kind of work this job describes. If you have 15 years total but 2.5 in your target field, enter 2.5."*

The "in your target field" framing is critical for career-changers (per design-principles.md §14: "5 years total experience" in a JD means 5 years of THIS kind of work, not general career years).

**Symmetric upper-bound handling**: for JDs with extracted_years_max (e.g. "Maximum 3 years"), the filter also hides records where `extracted_years_max < candidate_years`. Records where candidate has more years than the JD's max are surfaced WITH an explicit comparison indicator: *"You stated 8 years; this job lists 1–3 years"* — replaces the misleading "over-qualified" framing (see v1-design-log T09 discussion log for why "over-qualified" was rejected).

**Source**: findings.md §15 + design-principles.md §4 + design-principles.md §14. Heuristic provided by the user (v1-design-log T09).

**Revisit when**: extraction recall improves materially (post-Phase-2 cleanup follow-ups, or LLM-assisted extraction in V2).

**What it changes**: years filter is empty by default; when set, hides ONLY records where the JD explicitly mismatches. No-signal records pass through.

**Falsification test**: if post-launch UX research shows candidates expect over-the-max records to be hidden (instead of shown with the comparison indicator), revisit. If career-changers report still entering total years instead of field years, the helper text isn't working hard enough.

---

## `default_filters.role_category = null`

**Why**: Per [findings.md §16](findings.md#16-job-role-taxonomy-and-classification), the role classifier is a soft signal: 26% leaf precision / 44% top-level precision on the 50-case acceptance set. Defaulting to a category would introduce false-negatives (jobs mis-classified as not-X get hidden from someone seeking X). The honest default is "no filter; sort and let the candidate scan."

**Source**: findings.md §16.

**Revisit when**: classifier precision improves (heuristic expansion, or a larger LLM after hardware floor changes).

**What it changes**: role_category filter is empty; candidates see all jobs. Applying a category surfaces high-confidence matches first but the soft-signal note in the UI should warn about precision.

**Falsification test**: if classifier precision climbs above ~70% leaf and 80% top-level after a future tuning pass, defaulting becomes safer.

---

## `default_filters.salary = null`

**Why**: No default value; opt-in only. Salary is populated on only ~22% of records (per [data-fields.md](reference/data-fields.md) — `compensation_amount_*` populated 21.7%). Defaulting to a value would exclude 78% of records that have no salary data. This is a hard-data-coverage problem.

**Filter semantics** (per [v1-design-log T16](v1-design-log.md#t16--salary-coverage--handle-22-populated-like-years)): when a candidate enters a minimum salary, records WITH salary are filtered against it; records WITHOUT salary are **included by default** via an explicit toggle defaulted ON. Toggle label: *"Include jobs without salary data"*. Candidate can flip OFF for strict salary-gating.

This preserves filter agency without silently hiding 78% of the corpus. The toggle makes the coverage gap visible: candidate sees "include without salary data ✓" and understands what's happening.

Per-card display: when salary is present, show it.

**Source**: data-fields.md + findings.md §3 + v1-design-log T16 (user pick of explicit toggle over my "sort signal only" lean — the toggle preserves filter agency more cleanly).

**Revisit when**: salary populated rate climbs above ~60% (would require either Imagine pushing employers to disclose, or our own pipeline extracting from description text — neither is on the V1 roadmap).

**What it changes**: salary filter empty by default. When set, candidate sees salary-gated records + (with toggle ON, default) records without salary. Strict mode hides records without salary.

**Falsification test**: if post-launch data shows candidates routinely flipping the toggle OFF, the default position is wrong. If they leave it ON and never engage with the salary filter at all, the filter has low value.

---

## `default_filters.industry = null`

**Why**: Industry overlaps heavily with role_category (and with company). Imagine surfaces it, but our derived `role_category` is the leading function-style signal; industry is downstream. Defaulting would compound the role_category soft-signal problem.

**Source**: findings.md §16 + portal-anatomy.md §2.5.

**Revisit when**: V2 candidate profile lets the user explicitly pick.

**What it changes**: industry filter empty; full corpus visible.

**Falsification test**: if candidates frequently filter by industry but never by role_category (i.e., they think in industries, not functions), the prominence ordering is wrong (industry should move to secondary).

**Cleanup at import** (per [v1-design-log T14](v1-design-log.md#t14--industry-tag-pollution--clean-or-show-raw)): industry tag dup variants (`Travel` / `Travel and Tourism` / `Travel & Tourism` all on the same record per [portal-anatomy.md §1](investigation/imagine-portal-anatomy.md#1-default-landing-jobs)) are normalized at import time via a hand-curated mapping. Display normalized tags everywhere; canonical mapping stays in a config file (similar to `pipeline/tech_vocabulary.py`). One-time effort; saves ongoing UI clutter.

---

## `default_filters.company = null`

**Why**: Company is the most personal of the filters — only 98 distinct companies in the network (per [portal-anatomy.md §6](investigation/imagine-portal-anatomy.md#6-per-company-page-anatomy)). Defaulting would imply "this is the candidate's preferred employer," which is nonsense without a profile.

**Source**: portal-anatomy.md §6.

**Revisit when**: V2 saved-profile feature lets a candidate flag "favorite employers."

**What it changes**: company filter empty; full corpus visible across all 98 organizations.

**Falsification test**: not applicable. Company default would always be wrong without per-user state.

---

## `filter_prominence` — three-tier visibility scheme

The filter UI has three visibility tiers:

- **primary** — always visible above the fold
- **secondary** — in an expandable "more filters" affordance
- **tertiary** — in an "advanced" panel further hidden

The choice of which tier each filter goes in shapes the candidate's first-paint mental model. Below is the rationale per filter; the underlying principle is **data-first surfacing — we elevate the filters our derived signals add value to, NOT the filters Imagine surfaces**.

**Why we don't mirror Imagine literally**: per [portal-anatomy.md §2.0](investigation/imagine-portal-anatomy.md#20-filter-bar-shape), Imagine's row 1 is search/work-mode/location and row 2 is seniority/salary/industry/imagine-top-choice/company-type/company. That ordering reflects what Imagine has (no language detection, no derived role taxonomy, no tech-stack extraction). We have all three, and they're our differentiator. Mirroring Imagine literally would bury our value-add.

### Primary tier — `language`, `country`

**Why these two**:

- **`language`** is the migrant-cohort's #1 pain point (per anecdote: "finding a job AND German language knowledge") and our biggest single differentiator vs Imagine. Imagine has no language filter. Putting language above the fold says "we know this is what blocks you."
- **`country`** is the strongest narrowing axis (Germany alone is 58% of Tier-4 jobs); candidates self-select on country first in the abstract job-search funnel.

`years_experience` was originally proposed as primary but was demoted to secondary per [v1-design-log T09](v1-design-log.md#t09--years-filter--full-filter-sort-signal-or-drop) — only ~20% of corpus has signal; the filter is candidate-typed (not pre-defaulted) and most candidates won't apply it. Doesn't earn primary placement.

**Source**: anecdote + design choice + findings.md §13/§14.

**Revisit when**: post-launch usage data shows one of these two is rarely touched; promote a more-used filter.

**What it changes**: candidate sees two filter chips immediately on landing; can apply either without scrolling/expanding.

**Falsification test**: if we observe candidates scrolling past the primary filters to find what they actually want, we've ranked the wrong filters.

### Secondary tier — `years_experience`, `role_category`, `tech_stack`

**Why secondary, not primary**: derived signals with sparser coverage and lower precision than the primary tier:

- `years_experience` has only ~20% corpus signal coverage (per findings.md §15); filter is candidate-typed, so it doesn't NEED to be above the fold.
- `role_category` is a soft signal (26% leaf / 44% top-level precision per findings.md §16) — used as a top-level multi-select filter only (no leaf surface, no card badges) per [v1-design-log T08](v1-design-log.md#t08--role-taxonomy--ship-or-kill). Filter logic: UNION-include via title-keyword match (catches LLM false negatives); composite sort favors classifier-confirmed matches. Multilingual keyword config in `web/config/role_filter_keywords.php` (V1 build TBD).
- `tech_stack` is meaningful for ~44% of records (the software slice); promoting it to primary would dominate the layout for the 56% of candidates who aren't software-targeted.

All three are valuable to the candidates who *do* use them; secondary is the right tier (one click away, not hidden).

**Source**: findings.md §15/§16/§17 + v1-design-log T08/T09.

**Revisit when**: years extraction recall improves materially; classifier precision lifts above ~60% leaf; tech-stack populated coverage rises above ~70%.

**What it changes**: candidate clicks "More filters" to surface these three.

**Falsification test**: if tech-targeted candidates report tech_stack feels too hidden (deep funnel friction), promote it. If most candidates are tech-targeted (e.g., the workshop cohort skews software per anecdote), tech_stack might belong in primary for that cohort even though the corpus average doesn't support it.

### Tertiary tier — `seniority`, `work_mode`, `salary`, `industry`, `company`

**Why tertiary**:

- `seniority` is partially redundant with `years_experience` — keeping both at primary would be noise.
- `work_mode` is low-signal (93% on_site; UI-collapsed to two buckets per portal-anatomy §2.11).
- `salary` is hard-data-bound (only 22% populated).
- `industry` is downstream of role_category.
- `company` is most-personal; needs a profile to be useful.

These match Imagine's hidden-by-default tier roughly — useful for some candidates, but burying them is the right default.

**Source**: data coverage findings + design choice.

**Revisit when**: a partner cohort's needs flip these (e.g. an industry-focused NGO partnership might want industry promoted).

**What it changes**: these five live in an "Advanced" panel, multiple clicks deep.

**Falsification test**: if a tertiary filter's usage rate is comparable to a secondary one, it should be promoted.

---

## `sort_weights` — composite ranking weights

Per [imagine_defaults.php](../web/config/imagine_defaults.php), the SHAPE of `sort_weights` is final but the VALUES are placeholders pending issue #29 (search engine pick). All four weights below carry `TODO[#29-calibrate]` markers in the config file.

**Why a composite**: per [portal-anatomy.md §1](investigation/imagine-portal-anatomy.md#1-default-landing-jobs), Imagine has no sort UI — order is hardcoded `createdAt desc`. We can do better: a composite that mixes recency with quality signals from our derived data. The shape captures what we want to mix.

### `recency` (calibrated: 0.1 — was placeholder 0.4)

**Why dominant**: recent postings are typically still open (older postings increasingly stale, deactivated, or filled). Time-decay is the most universally-true ranking signal in job-board UX.

**Source**: convention + findings.md §2 (sort key is `createdAt`).

**Recency INPUT (locked 2026-05-20, issue #85 / [findings.md §22](findings.md#22-composite-scorer-calibration))**: the scorer reads `description_last_updated_at` (DLU), NOT `created_at`. DLU captures the most recent moment Getro decided the listing had changed enough to be worth re-stamping — whether that change came from the employer editing the JD or from Getro's internal pipeline re-keying the record (see findings.md §22 for the mechanism analysis). For most records (the 75% with sub-day deltas) DLU is essentially the same as `created_at`; for the long-tail of evergreen listings (4-year-old "active" records whose JD was actually updated 3 months ago — the Sharpist Coach pattern) DLU gives those records the freshness credit they actually deserve. We don't claim DLU means editorial edits — only "this listing has been touched recently by someone, for some reason," which is the candidate-meaningful signal.

**Decay anchor (locked 2026-05-08, refined 2026-05-20)**: decay is computed relative to **`max(description_last_updated_at)` across the loaded corpus**, NOT relative to "now". Reason: V1 is a snapshot product. Today's run-time may be weeks or months after the crawl, so `now - dlu` would push every record toward "ancient" and flatten the recency component to ~0 across the entire corpus. Anchoring on the corpus-max-DLU preserves the intra-corpus ranking signal and keeps the semantics honest: "newest-touched in this snapshot," not "newest in the world." The audit ([investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 6) made this explicit by confirming `expiresAt` and `closedAt` are 0% populated — the corpus has no per-record freshness signal beyond `createdAt`/DLU.

**Decay WINDOW (locked 2026-05-20)**: the time scale at which freshness decays is no longer hardcoded. See the `recency_window_percentile` block below — the window is derived per-request from the active corpus's age distribution.

**Weight value (calibrated 2026-05-21, issue [#85](https://github.com/Ubeydu/imaginejobs/issues/85))**: tuned from placeholder `0.4` to **`0.1`** via the Phase 6 labelled-set calibration (10-query calibration, 5-query held-out; NDCG@10 0.690 → 0.848 → 0.827). Recency is meaningful but small — it serves as a tiebreaker among freetext-comparable listings rather than a primary signal. Iteration 7 of the tuning loop tested `recency = 0` (dropping the component entirely) and regressed NDCG@10 from 0.848 → 0.721, so the small positive weight is load-bearing. See [investigation/scorer_phase6_calibration.md](investigation/scorer_phase6_calibration.md) for the full tuning trail.

**Revisit when**: corpus shape changes meaningfully (a future V2 re-crawl pipeline lands and shifts the age distribution); or a user-reported ranking complaint suggests recency is mis-weighted in either direction.

**What it changes**: recently-touched postings rank higher than long-untouched ones (within the snapshot), with the time scale calibrated to the corpus shape.

**Falsification test**: if candidates report the top results feel stale, decay is too slow (raise `recency_window_percentile` toward smaller numbers — more aggressive decay). If they report stale-but-relevant jobs are buried, decay is too fast (raise toward larger numbers).

### `description_quality` (placeholder: 0.3)

**Why second-highest**: degenerate descriptions (per [findings.md §11 outliers](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption) + [§9 Bertelsmann-stub pattern](findings.md#9-data-quality-issues)) have no usable content. Filtering them at sort-time (rather than as a hard exclude) keeps them visible if a candidate explicitly searches the title, but pushes them down in default sort.

**Source**: findings.md §9 + §11.

**Revisit when**: pollution detection tightens (a "polluted_v2" content-pattern detector — see findings.md §18 closing notes — would replace this with a hard exclude rather than a soft sort signal).

**What it changes**: jobs with rendered description ≥ 500 chars and not flagged polluted rank higher than empty-description-stubs.

**Falsification test**: if candidates report "high-quality but obscure" jobs are buried while clean-template-only jobs surface, the threshold is wrong.

### `cluster_canonical_bonus` (placeholder: 0.1)

**Why low weight**: the dedup filter (`WHERE dedup_canonical_id IS NULL`) does most of the work — non-canonical members are already hidden. The bonus is a small additional nudge for clarity. Could be 0 if the filter alone suffices; left as a small positive signal because canonical members are *intentionally* the surface choice.

**Source**: findings.md §18.

**Revisit when**: post-launch data shows clusters expanding inline frequently (candidates engaging with non-canonicals) — the bonus is too high; or rarely (the bonus is too low and useless).

**What it changes**: canonical member of each cluster ranks slightly higher than identical-shaped competitor records (rare scenario; rare effect).

**Falsification test**: removing the bonus entirely (set to 0) and observing whether the surfaced canonical changes.

### `sponsorship_signal` (placeholder: 0.2 — RESERVED)

**Why placeholder**: visa-sponsorship signal is the candidate's #1 unmet need (per anecdote: "finding a job AND German language knowledge" — sponsorship is the implicit prerequisite). But we have no signal for it in the current corpus. Imagine doesn't expose a "sponsors visa" tag; we'd need either (a) a partnership with Imagine where they share their sponsorship-aware data, or (b) our own description-text extraction pass for sponsorship keywords.

The slot exists in the config so future contributions don't reshape the structure. Set to 0 effectively in V1 (no signal to multiply).

**Source**: anecdote + gap-in-corpus.

**Revisit when**: real signal lands. Likely paths: Imagine partnership → flag in the API; description-text extraction → derived per-record `mentions_visa_sponsorship` signal.

**What it changes**: nothing in V1 (placeholder; weight applies to a 0-signal). Once a signal lands, sponsoring jobs would rank higher.

**Falsification test**: when a real signal arrives, run side-by-side: with-sponsorship vs without-sponsorship sort, and check whether the with-sponsorship sort improves a "would I apply?" measure.

### `freetext` (calibrated: 3.0 — was placeholder 0.5)

**Why dominant when present**: when the candidate types a query, the free-text signal is the most direct expression of intent. The substrate uses SQLite FTS5 with column-weighted BM25 (`bm25(listings_fts, 20.0, 1.0, 5.0)` — title 20×, description 1×, organization 5×), so a strong title match against the candidate's query is already amplified at the FTS layer. The PHP normalization then maps the (negative) BM25 score to [0, 1) via `1 - 1/(1+|bm25|)` so stronger matches asymptote toward 1.

**Source**: search-architecture.md §3 + §5 + findings.md §22.

**Inversion-fix history (2026-05-20, issue #85)**: V1 originally shipped with `1/(1+|bm25|)` which inverted the signal — stronger matches scored *lower*. The exact-title-match probe for `q=Strategic Technology Lead` lands the target listing at rank 50/614 under the inverted formula. After the fix, the same query lands the target at rank ~14/614 (with weights still at placeholder values). The minimum-change un-inverter (`1 - 1/(1+|bm25|)`) is what shipped; alternative curve shapes (steeper, log-based, linear-with-cap, etc.) were not explored — see "Revisit when" below.

**Weight value (calibrated 2026-05-21, issue [#85](https://github.com/Ubeydu/imaginejobs/issues/85))**: tuned from placeholder `0.5` to **`3.0`** via the Phase 6 labelled-set calibration (NDCG@10 0.690 baseline → 0.848 calibration → 0.827 held-out). The 6× boost reflects that, with the inversion fix in place, FTS BM25 is now a clean signal and deserves to dominate ranking when present. Iter 13 tested `freetext = 4.0` and regressed slightly (0.847); iter 8 tested `freetext = 2.5` and tied at 0.848. The sweet spot is roughly 2.5–3.5. After the tuning, the named must-pass landed at **rank 1** for the target listing. See [investigation/scorer_phase6_calibration.md](investigation/scorer_phase6_calibration.md) for the iteration trail.

**Revisit when**: a future calibration pass would either (a) try alternative normalization curves (steeper / log-based / linear-with-cap), (b) re-tune the FTS column weights `(20.0, 1.0, 5.0)`, or (c) address [#94](https://github.com/Ubeydu/imaginejobs/issues/94) (FTS5 word-bag matching surfaces tangential descriptions on multi-common-word queries). The current weight is stable for V1 ergonomics.

**What it changes**: jobs whose title (or description, or organization name) strongly matches the candidate's query rank higher than weak matches. Skipped (no contribution) when no query was typed.

**Falsification test**: an exact-title query that doesn't surface its target on page 1 — the named must-pass from issue #85.

---

## `recency_window_percentile = 50`

**Why dynamic, not a hardcoded seconds value**: V1 is a snapshot product, but `bin/refresh.sh` is going to be run periodically. After each refresh the corpus age distribution shifts. A hardcoded "30 days" seconds value would silently go stale — possibly become too aggressive (most jobs would decay near zero) or too gentle (most jobs would look equally fresh). A percentile of the corpus age distribution self-heals across all future refreshes: as the corpus ages or refreshes, the percentile-derived window adapts automatically.

**Why 50 specifically**: at p50, a job aged at the median gets `exp(-(median_age) / median_age) = exp(-1) ≈ 0.37`. So median-age jobs lose ~63% of their recency value; jobs at p25 (much fresher than median) keep ~74%; jobs at p75 (much older than median) keep ~15%. This is a reasonable starting curve — meaningful differentiation across the corpus, not so aggressive that everything-but-the-freshest gets crushed.

The default is NOT load-bearing — Phase 6 calibration tunes it against the labeled query set.

**Source**: findings.md §22 (composite scorer calibration); issue #85.

**Mechanics**: `SearchService::computeRecencyParams(PDO, int $percentile)` runs one SQL with window functions over the active corpus to compute both anchor and window-seconds in one round-trip. The query is ~100ms on the 13k-record active corpus; the migration `2026_05_20_131241_add_description_last_updated_at_index_to_listings` (deferred application — run from main) adds an index on `description_last_updated_at` to keep this fast as the corpus grows.

**Revisit when**: Phase 6 calibration (issue #85). Lower the percentile (e.g. 25, 30) for more aggressive recency decay; raise it (e.g. 75) for more gentle decay. The candidate-side falsification test is in the `recency` block above.

**What it changes**: governs the time-scale at which recency decays. Lower percentile → faster decay → fresh jobs surface more decisively but older-but-relevant jobs are buried; higher percentile → slower decay → broader range of "considered fresh."

**Falsification test**: per the `recency` block above. The percentile knob is the single calibratable parameter; everything else in the recency component is locked.

---

## `snapshot.refresh_window_days = null`

**Why null**: V1 is a static snapshot product — there is no re-crawl pipeline (per [CLAUDE.md](../CLAUDE.md) "Snapshot-based v1" + [v2-candy.md](v2-candy.md) "Infrastructure caveat"). A non-null cadence here would let the UI promise a refresh that never happens; the settled [T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) ribbon copy therefore makes **no** refresh claim ("Snapshot of Imagine's board from {DATE}. Some listings may already be filled — apply via the company link to confirm availability."). The key exists so the V2 re-crawl work has a calibrated home rather than reshaping config later.

**Source**: [v1-design-log.md T17](v1-design-log.md#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) (settled 2026-05-08); FE-6 ([#63](https://github.com/Ubeydu/imaginejobs/issues/63)) wired the ribbon + this key.

**Revisit when**: a V2 re-crawl pipeline lands and its real cadence is measured. At that point the ribbon copy can gain an honest cadence sentence keyed off this value.

**What it changes**: nothing in V1 (the ribbon never reads it). Once set in V2, it would drive a "refreshes ~every N days" addition to the ribbon.

**Falsification test**: n/a in V1 (no behavior). In V2: if the measured re-crawl interval drifts from the configured value, candidates would see a stale cadence claim — reconcile config to the observed pipeline cadence.

---

## How to update this doc

1. Edit `web/config/imagine_defaults.php` first.
2. Update the corresponding rationale block here. Match the exact config key path (e.g. `default_filters.languages`).
3. If a new default is added, add a new block following the why/source/revisit/changes/falsification structure.
4. Cross-reference findings.md / portal-anatomy.md for the empirical source where applicable.
5. Commit prefix `docs:` (per project convention).

If a value changes without a corresponding rationale update, treat it as a bug — file an issue.
