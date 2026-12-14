# V1 design log

Working doc for V1 product/UX decisions before app code starts. **Workspace, not destination.** Final answers flow to canonical docs ([plan.md](plan.md), [defaults-rationale.md](defaults-rationale.md), [reference/data-fields.md](reference/data-fields.md), [design-principles.md](design-principles.md)) once threads close — this doc captures the deliberation that gets us there.

> **2026-05-09 refresh note.** Mentions of "22.5k records" / "23.6k Tier-4" throughout this doc reflect the **2026-04-28 baseline**. Post-refresh: 23,221 has-description records / 23,841 Tier-4 / 13,575 deduplicated. Architectural conclusions in this doc are not affected (sub-millisecond at 22.5k = sub-millisecond at 23.5k). See [findings.md](findings.md)'s top callout.

## Why this doc exists

Product decisions are scattered across 6+ docs (`design-principles.md`, `findings.md`, `plan.md`, `v2-candy.md`, `defaults-rationale.md`, `investigation/imagine-portal-anatomy.md`). For someone joining mid-build (or a fresh AI session), there's no single place to see "what's actively being deliberated and what's already settled." Inline chat deliberation is worse — nothing persists. This doc fixes both: structured threads, opinionated starting positions, captured back-and-forth.

## How to use this doc

1. **Status table** below — every thread with one-line state and where it points in the doc.
2. **Per-thread sections** — each has: what's at stake, current state (with cross-refs), tension, my current lean, discussion log, resolution.
3. **My current lean** is opinionated and meant to be pushed back on. It's a *starting position*, not a decision.
4. **Discussion log** captures the back-and-forth as we deliberate, in both voices.
5. **When a thread settles**: status flips to SETTLED, resolution captures the agreed answer, discussion log freezes. Back-port to the canonical doc (plan.md, defaults-rationale.md, data-fields.md) is a separate step — until back-port lands, the resolution here is the source of truth.
6. **Thread IDs (T01–T16)** are stable — cross-reference from any other doc later.

Sister docs (where decisions ultimately land):

- [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) — the V1 spec
- [defaults-rationale.md](defaults-rationale.md) — config defaults + rationale
- [reference/data-fields.md](reference/data-fields.md) — schema + field-to-column map
- [design-principles.md](design-principles.md) — load-bearing principles
- [findings.md](findings.md) — empirical corpus knowledge underneath everything
- [investigation/imagine-portal-anatomy.md](investigation/imagine-portal-anatomy.md) — Imagine portal UX reference
- [v2-candy.md](v2-candy.md) — features deferred to V2

---

## Status table

| ID | Thread | Status |
|---|---|---|
| **Big architectural threads — UI shape** | | |
| [T01](#t01--cluster-card-rendering) | Cluster card rendering | ✅ SETTLED — back-port pending |
| [T02](#t02--cluster-card-applynow-semantics) | Cluster card apply-now semantics | ✅ SETTLED — back-port pending |
| [T03](#t03--clusters-with-no-variation--show-or-hide) | Clusters with no variation — show or hide? | ✅ SETTLED — back-port pending (depends on T13) |
| [T04](#t04--sort-ui--visible-or-invisible) | Sort UI — visible dropdown or invisible? | ✅ SETTLED — back-port pending |
| [T05](#t05--emptystate-recovery) | Empty-state recovery — subscribe-only or hint? | ✅ SETTLED — back-port pending |
| [T06](#t06--demo-narrative--empirically-validated) | Demo narrative — "47k → 247" empirically validated? | ✅ SETTLED — validation step pending |
| **Filter shape threads — per signal** | | |
| [T07](#t07--language-filter--default-and-semantics) | Language filter — default + set-semantics + UX surfaces | ✅ SETTLED — back-port pending |
| [T08](#t08--role-taxonomy--ship-or-kill) | Role taxonomy — ship or kill? | ✅ SETTLED — back-port pending |
| [T09](#t09--years-filter--full-filter-sort-signal-or-drop) | Years filter — heuristic-driven hard filter | ✅ SETTLED — back-port pending |
| [T10](#t10--tech-stack--candidate-input-shape) | Tech stack — candidate input shape | ✅ SETTLED — back-port pending |
| **UI hint / affordance threads** | | |
| [T11](#t11--city-counts-in-typeahead--v1-or-v2) | City counts in typeahead + radius / "outside Berlin" handling | ✅ SETTLED — back-port pending |
| [T12](#t12--live-filtermix-banner--v1-or-v2) | Live filter-mix banner — V1 or V2? | ✅ SETTLED — defer to V2 |
| **Data quality / cleanup threads** | | |
| [T13](#t13--pollution-v2--extend-to-cookietext-patterns) | Pollution v2 — extend to cookie-text patterns? | ✅ SETTLED — defer to V2 |
| [T14](#t14--industry-tag-pollution--clean-or-show-raw) | Industry tag pollution — clean or show raw? | ✅ SETTLED — back-port pending |
| [T15](#t15--workmode-32--follow-imagine-or-expose-three) | Work_mode 3→2 — follow Imagine or expose three? | ✅ SETTLED — back-port pending |
| [T16](#t16--salary-coverage--handle-22-populated-like-years) | Salary coverage — handle 22%-populated like years | ✅ SETTLED — back-port pending |
| **Audit-driven threads (added 2026-05-08)** | | |
| [T17](#t17--snapshotstaleness-ux--ribbon-and-recency-anchor) | Snapshot-staleness UX — ribbon copy + recency-decay anchor | ✅ SETTLED — back-port pending |
| [T18](#t18--locationtype-design-pass) | `location_details.area_type` design pass — typeahead, radius, result-card naming | ✅ SETTLED — back-port pending |
| **Phase-9-driven threads (added 2026-05-12)** | | |
| [T19](#t19--residency--workauth--sponsorship-ui-affordances) | Residency / sponsorship / relocation — filter, sort weight, or badge? | ✅ SETTLED — back-port pending |
| **Liveness threads (added 2026-05-12)** | | |
| [T20](#t20--kill-count-chip-on-just-clicked-filter) | Kill-count chip on just-clicked filter | ✅ SETTLED — no back-port (UI-only) |
| [T21](#t21--result-header-transparency-line-dedup-collapse--polluted-exclusion) | Result-header transparency line: dedup collapse + polluted exclusion | ✅ SETTLED — no back-port (UI-only) |
| [T22](#t22--tightest-binder-badge-on-the-most-narrowing-filter-chip) | Tightest-binder badge on the most-narrowing filter chip | ✅ SETTLED — no back-port (UI-only) |

**Summary**: 22 settled · 0 active · 0 dropped.

---

## Open threads

### T01 — Cluster card rendering

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: The cluster card is V1's most load-bearing UI element. Per [findings.md §18](findings.md#18-content-hash-deduplication), 41.5% of corpus is redundant; the card is how we collapse it (~22.5k → ~13.2k unique entries). Per [design-principles.md §12](design-principles.md#12-surface-variation-honestly-dont-hard-code-variation-axes), variation must be surfaced honestly.

**Resolution**:

- Render canonical's normal listing card + a one-line variation-axis footer summary
- Footer lists varying-axes by *axis name* (not values), keeps it short: `+ 86 similar listings · varying by city, seniority`
- Click card body → opens canonical detail page (per T02)
- Click chevron → expands inline showing all 86 members as smaller rows
- No-variation clusters render `+ 86 identical listings` (no axis claim, see T03)
- Variation axes computed at import time from Phase 5 output (already pre-computed per [phase5_strategy1_variation.md](investigation/phase5_strategy1_variation.md))

**Back-port targets**: plan.md "App build — V1 lock-in" (cluster-card section), v1-build issue set when those issues are filed.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled. Card design locked.

---

### T02 — Cluster card apply-now semantics

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: Imagine's per-card "Apply now" goes to one external URL. Cluster cards represent N members with potentially different `url` fields. What does "Apply now" mean on the cluster?

**Resolution**:

- Card-level "Apply now" → canonical's URL (default, simplest)
- Expanding the cluster reveals per-member rows, each with its own "Apply now"
- No auto-resolve from filter context (too clever; candidate doesn't see the pick)
- Acceptable tradeoff: candidate who filtered to Berlin clicks chevron → sees Berlin variant → clicks its Apply. Two clicks for a real choice.

**Back-port targets**: plan.md "App build — V1 lock-in".

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T03 — Clusters with no variation — show or hide?

**Status**: ✅ SETTLED (2026-05-07) — back-port pending (note dependency below)

**What's at stake**: 19.5% of dedup clusters have NO variation across any axis. Some are genuine batch-uploads (~1,800 records); the Nagel-Logistik 259 cluster is cookie-policy text. What does the candidate see?

**Resolution**:

- Clusters where ALL members are content-empty (cookie-text Nagel pattern) → don't render. Tied to T13.
- Clusters with no variation BUT real content (genuine batch-upload of identical-text postings) → render normally; `+ 87 identical listings` footer is fine.

**Dependency**: T13 (pollution v2) was deferred to V2. Without v2 detection, the Nagel cluster cannot be programmatically excluded in V1. **Implication**: in V1 the Nagel canonical IS surfaced (with cookie-text content). It will display poorly. We accept this as a known V1 ugliness; it's a single 259-cluster edge case, the candidate can scroll past it, and it's a clear demo prompt for "we know about this; v2 fixes it."

**Back-port targets**: plan.md "App build — V1 lock-in"; mention the Nagel-cluster known-ugliness in the V1 demo notes; v2-candy.md gets the Nagel-fix item.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file. (T13 deferred to V2 separately.)
- **Claude (2026-05-07)**: Settled. With T13 deferred, Nagel cluster surfaces as known ugliness in V1. Adding a v2-candy entry for "polluted_v2 detection + Nagel-cluster fix" pending.

---

### T04 — Sort UI — visible or invisible?

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: Imagine has no sort UI. We have a 4-component composite. Visible dropdown or invisible?

**Resolution**:

- **No sort UI in V1.**
- The composite quietly does its job; the candidate filters, sees results, scrolls.
- Match Imagine.
- Defer sort UI to V2 if real usage data shows demand.

**Back-port targets**: plan.md "App build — V1 lock-in" (explicitly state: no sort UI); defaults-rationale.md sort_weights section can note this.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T05 — Empty-state recovery

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: When filters return 0 jobs, what does the page show? Imagine shows subscribe-only.

**Resolution**:

- **Subscribe + counterfactual hints** in V1.
- Limit hints to ≥10%-unlock cases (per [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes)) to avoid hint-overload.
- Render under the subscribe card: "Loosen `language=de` → +234 jobs · Loosen `country=Germany` → +12,400 jobs · ..."
- Honest, action-oriented, demo-able as a clear differentiator vs Imagine.

**Back-port targets**: plan.md "App build — V1 lock-in" (add empty-state spec); v1-build issue set.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T06 — Demo narrative — "47k → 247" empirically validated?

**Status**: ✅ SETTLED (2026-05-07) — validation step pending

**What's at stake**: plan.md sells V1 as "From 47k to 247 in a few clicks." Validated or aspirational?

**Resolution**:

- Run the validation as a SQL query against the corpus once the schema lands and import is done.
- Define a "typical candidate journey" with explicit filter steps so the narrative is reproducible. Suggested test case: candidate-anecdote-derived ("English+German speaker, Germany target, mid-senior, software role").
- Adjust the headline if the actual range is materially different from ~247.
- This step happens AFTER the import script (issue #30). Mark the validation as a pre-launch task in the V1 build issue set.

**Back-port targets**: plan.md "App build — V1 lock-in" (replace the speculative `~200–500` with an empirically-derived range once measured); add the validation step to the v1-launch checklist.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled. Validation queued for post-import.

---

### T07 — Language filter — default and semantics

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: V1's biggest single differentiator vs Imagine. Default value AND set semantics shape what the candidate sees on first paint.

**Current state** (unchanged from initial draft):

- Defaults-rationale.md committed to default `['en', 'de']`, citing corpus coverage (~96% combined) AND workshop anecdote
- Filter logic was never explicitly specified (subset vs OR)
- [Findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes) has full distribution by primary + required languages

**Discussion log**:

- **Ubey (2026-05-07)**: Expand on this with concrete terms. We need to help the user. User knows which languages they can use comfortably at work and which languages they can not. That is it. That is what we need to serve. but serve with honesty. Tell me what powers our data gives us in this domain.
- **Claude (2026-05-07)**: Reframing around what the data gives us, expressed as features that map to the candidate's mental model.

#### What the data gives us — concrete capabilities

Per record (post Phase 1, [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes)):

- **`primary_language`** (single ISO-639-1 code): which language the JD is written in. 100% precision / 97% recall on 30-case validation. ~98.4% corpus coverage.
- **`requires_languages`** (set of ISO-639-1 codes): set of languages the candidate must know to do the job. Same validation.
- **2.16% are `uncertain`** — polluted, empty, detection-error, or genuinely ambiguous JDs. Honest fallback: include with a "language requirements unclear" indicator.

Corpus shape:

- 21 official EU/EEA/CH/UK languages observed in the corpus
- 138 distinct `requires_languages` set combinations across records
- Top 10 sets: `de` (41%) · `en` (19%) · `de+en` (14%) · `fr` (4.5%) · `en+fr` (3.7%) · `uncertain` (2.2%) · `en+es` (1.8%) · `nl` (1.4%) · `en+pl` (1.1%) · `en+nl` (1.0%)
- The bilingual `de+en` slice (3,177 records) = jobs where a German+English-fluent candidate qualifies and a German-only candidate does NOT (because English is also explicitly required)

#### Concrete UX surfaces this data powers

##### 1. The core filter — set containment

Candidate states: "I can comfortably work in these languages" → checkbox per language. We compute: `requires_languages ⊆ candidate.languages`.

**This is the core mechanic.** It maps cleanly to the candidate's binary "yes I can / no I can't" mental model.

Examples:

- Candidate `{en}` → sees jobs requiring `{en}` only (1,943 records). Hidden: `{de}`, `{de, en}`, `{fr}`, etc.
- Candidate `{en, de}` → sees jobs requiring `{en}` OR `{de}` OR `{en, de}` (~16k records). Hidden: jobs requiring FR, IT, ES, etc.
- Candidate `{en, de, fr}` → sees jobs requiring any subset of `{en, de, fr}`. Three-language profile unlocks +600 records over `{en, de}`.

**Default**: `['en']` only (single language, gentlest default). Aligns with the workshop anecdote ("English IS load-bearing for this audience; German is aspirational"). Defaulting `['en','de']` includes German-required jobs the candidate may not actually be able to do.

##### 2. Per-card language indicator

Every result card shows what languages the job requires, as small badges or text:

```
React Native Developer, Growth · HelloFresh
Berlin, Germany · Today · Requires: EN
```

```
Werkstudent IT-Support · Bosch
Stuttgart, Germany · Today · Requires: DE + EN
```

So the candidate sees AT A GLANCE why a job qualified — no hidden filtering claims. Per [design-principles.md §13](design-principles.md#13-empirical-human-validated-calibration) (surface uncertainty honestly).

##### 3. Counterfactual hints when filtered set is small

When the candidate's filter narrows results below some threshold (~50 jobs), surface concrete unlock hints:

```
Showing 12 jobs. Adding 'de' to your languages would unlock +234 jobs.
```

Tied to T05's empty-state design but applies to small-result-set states too. Cheap to compute (one query per language not yet in candidate's set).

##### 4. Honest handling of `uncertain` records

For the 2.16% (~486 records) where `requires_languages = uncertain`:

- Include in default results (per [design-principles.md §4](design-principles.md#4-dont-be-stricter-than-the-source) — don't be stricter than source)
- Render with a small "language requirements unclear" tag on the card
- Hidden filter toggle: "Hide jobs with unclear language requirements" (defaulted OFF)

#### What we're NOT doing in V1

- **Three-state per language** ("fluent" / "learning" / "no") — V2 candy. The candidate's mental model the user described is binary.
- **Stretch / "I'm learning" loose semantics** — V2. Strict subset only.
- **Per-language proficiency levels (CEFR)** — V2. The data partly supports this (we tag CEFR keywords) but introduces complexity.

#### Proposal summary

| Decision | Value |
|---|---|
| Default | `['en']` |
| Set semantics | Strict subset (`requires_languages ⊆ candidate.languages`) |
| Uncertain handling | Include by default; toggle to exclude |
| Per-card display | Languages required shown as small text/badges |
| Counterfactual hints | "Add X to unlock +N jobs" when filtered set is small (powered by `requires_languages`) |

#### Claude follow-up (2026-05-07) — semantic distinction between primary_language and requires_languages

You're right and the distinction is load-bearing. Two fields, two different things:

| Field | What it answers | Example |
|---|---|---|
| `primary_language` | What language is this JD *written in*? | A FlixBus JD whose body text is mostly English → `primary_language = en` |
| `requires_languages` | What languages must the candidate *speak* to do the job? | Same FlixBus JD, but the description says "fluent German required" → `requires_languages = {de, en}` |

These usually correlate but materially diverge:

- A German company writes the JD in EN to attract international talent, but the role still requires fluent German for daily work → `primary_language=en`, `requires_languages={de, en}`. The candidate filter MUST use requires_languages here; using primary_language would surface this as "EN-doable" when it isn't.
- A Spanish company writes the JD entirely in EN; the role uses English in the office → `primary_language=en`, `requires_languages={en}`. Both fields agree.
- Per [findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes) "Class 2" countries (Spain 63% EN, Portugal 77% EN, etc.): those percentages are about `primary_language` — what the JD is *written in*. They do NOT directly tell you the % of jobs a non-Spanish-speaker can do, because some EN-written Spanish jobs still require Spanish for client interaction.

**Implication for the original "country × language banner" proposal**: the banner I sketched ("63% of Spain jobs are written in English; only 36% require Spanish") conflated the two. The "63%" was a primary_language statistic; the "only 36%" was a guess at requires_languages. Mixing them in user-facing copy is dishonest in exactly the way you flagged.

**The cleanest fix**: drop the standalone country×language banner from V1. The counterfactual hint pattern (T05, already settled) covers the candidate-relevant case — when a candidate has filtered to Spain with `['en']` only, the hint engine naturally surfaces "Adding `es` would unlock +N jobs" using requires_languages-derived counts. That's the right answer; the banner adds nothing the hint pattern doesn't already deliver, and the banner risks the conflation mistake.

**What we DO keep from this thread's UX surfaces**:

1. The core filter — uses `requires_languages` (set containment).
2. Per-card language indicator — shows what the JD requires (`Requires: EN+DE`), uses `requires_languages`.
3. Counterfactual hints in result-set or empty-state — uses `requires_languages`-derived counts.
4. Honest handling of `uncertain` records — included by default with a "language requirements unclear" tag.

**What we DROP**: the country×language banner. Redundant with (3) and risks the very conflation you raised.

**Note on `primary_language`**: still kept in the schema. It powers the language-detection layer that produces `requires_languages` (per Phase 1 detector logic). UI never directly displays primary_language statistics. If a future banner-style surface needs it (e.g. "this JD is written in DE; you'll arrive on a German careers page"), that's a V2 honesty enhancement, not V1.

#### Final proposal summary

| Decision | Value |
|---|---|
| Default | `['en']` (single language) |
| Set semantics | Strict subset (`requires_languages ⊆ candidate.languages`) |
| Field used by filter | `requires_languages` (NOT `primary_language`) |
| Per-card display | "Requires: EN" / "Requires: EN+DE" — derived from `requires_languages` |
| Uncertain handling | Include by default; toggle to exclude; small "language requirements unclear" tag |
| Counterfactual hints | Engine surfaces "Adding X would unlock +N jobs" using `requires_languages` counts (T05) |
| `primary_language` user-facing surface | None in V1 (kept for the detection pipeline only) |

**Resolution**: settled per the table above. Defaults-rationale.md needs back-port to flip default from `['en','de']` → `['en']`.

**Discussion log**:

- **Ubey (2026-05-07)**: Expand on this with concrete terms. We need to help the user. User knows which languages they can use comfortably at work and which languages they can not. That is it. That is what we need to serve. but serve with honesty. Tell me what powers our data gives us in this domain.
- **Claude (2026-05-07)**: Reframed around concrete UX surfaces (filter / card display / counterfactual / country×language / uncertain handling). Proposed default `['en']` + strict subset.
- **Ubey (2026-05-07)**: I am on board with everything. One thing I noticed — the country×language banner conflated `primary_language` ("written in") and `requires_languages` ("require"). These are different. Let's discuss this and settle.
- **Claude (2026-05-07)**: Acknowledged. Two fields are different (primary = JD-written-in; requires = candidate-must-speak); they correlate but materially diverge. The banner mistake was real. Cleanest fix: drop the country×language banner entirely — the counterfactual hint pattern (T05) already covers the candidate-relevant case using `requires_languages` correctly. Settled with revised proposal table above.

#### FE-5 implementation closing notes (2026-05-13)

Two design refinements settled during the FE-5 sanity-check pass that aren't visible from the 2026-05-07 settle alone:

**1. Sidebar count semantic — Path 1 click-aligned-with-delta.**

The number next to each language in the sidebar reads as follows:

- **CHECKED option Y**: count = current result count (matches §03 Results). The candidate sees the same number on the chip-row label AND next to the checkbox.
- **UNCHECKED option X**: count = `+N`, where N is the number of *additional* results unlocked by adding X to the candidate's set (so French shows `+520` when the candidate has English checked — clicking adds 520 jobs).
- **From opt-out (current = `[]`)**: every option shows an absolute count (e.g. `Spanish 94`) — the meaning becomes "if you claim ONLY this language."

Why this asymmetry: language uses set-subset semantics. A purely click-aligned count for a singly-checked option would show ~13k (the opt-out total reached by clicking to remove it) — visually contradicting the result count and confusing every user. A purely isolated count for every option produces a sidebar where adding common-corpus languages (e.g. Bulgarian to a German speaker) reads as ~3,059 because the delta is invisible — every number looks roughly the same. Path 1 special-cases the checked options to absolute current-total and shows deltas for the rest; the candidate scans the sidebar and immediately sees which languages are levers (`+6,259`) vs. no-ops (`+0`).

Other axes (country / industry / seniority / role) use β isolated — "if you picked just this one value, how many?" — which has no equivalent confusion because none of them have a non-null default. Implementation lives in `web/app/Imagine/Search/FilterOptionsProvider::withLanguageCounts`; details in [findings.md §20.5](findings.md#205-click-aligned-counts-vs-isolated-counts--different-per-axis).

**2. Explicit `[]` opt-out sentinel.**

To express "no language filter, show all languages" the URL carries `languages: []` (an empty list), distinct from "languages axis absent from URL" (which the `SmartDefaultsResolver` fills with the EN default). This required two coordinated changes:

- **`FilterStateCodec::coerceListString` / `::coerceListInt`** preserve empty lists round-trip (they previously returned null, which dropped the axis).
- **`QueryBuilder::clauseLanguages`** returns null (skips the WHERE clause) when `$state->languages === []`.

The sentinel is what the "Clear all" button writes; it's also what unchecking the last remaining language writes. Without it, the candidate could never opt out of the EN default — every uncheck of the last language would silently restore EN on the next render. See [findings.md §20.7](findings.md#207-languages--is-an-explicit-opt-out-sentinel).

**Frontend chip behavior**: `ActiveFilterChips.vue` reads `filterState.languages` (resolved) for the language chip — so the EN default appears as a chip on first paint. Click × → writes `languages: []` to URL → chip disappears (resolved state becomes empty list) → empty-state caption surfaces. The candidate sees a consistent triple: chip + checkbox + result count all reflect the same state.

---

### T08 — Role taxonomy — ship or kill?

**Status**: 🟡 ACTIVE (2026-05-07) — mockups provided; awaiting your call

**What's at stake**: 26% leaf precision is the project's weakest stat. If we render role tags, half-or-more of leaf classifications are wrong.

**Current state** (unchanged):

- Phase 3 acceptance test: 26% leaf / 44% top-level on 50-case fresh-set
- [Findings.md §16](findings.md#16-job-role-taxonomy-and-classification) has full breakdown
- Heuristic layer: 43% of corpus, near-100% precision (high confidence)
- LLM layer: 57% of corpus, the lower 26%/44% precision

**Discussion log**:

- **Ubey (2026-05-07)**: I think we need a way to benefit from this data without misleading candidate.
- **Claude (2026-05-07)**: Reframing — "kill" was too aggressive. We have data; the question is what surfaces are honest. Three layers below.

#### Three options graded by "useful but not misleading"

##### Option A — top-level filter only, no badges/chips on cards

- **Filter**: multi-select over the 22 top-level categories (`Software & Data Engineering`, `Sales`, `Customer Support`, etc.)
- **Precision at top-level**: 44% (6× random across 22 categories)
- **No leaf tags rendered anywhere** — leaf precision is too low (26%)
- **No per-card role badge** — same reason
- **Honesty marker**: when role filter is active, result header reads "Role classification is auto-generated and ~44% accurate at top level. Spot-check titles."
- **What it gives the candidate**: a meaningful filter that cuts the result set by function family without making any visible "this is Backend" claim that could be wrong
- **Failure mode**: false negatives still hurt — a software job mis-classified as "Industrial" gets hidden when candidate filters to "Software". Mitigation: multi-select lets candidate pick `[Software, Industrial]` if they want both.

##### Option B — role used only as composite-sort signal, never visible

- **No filter chip** for role
- **No card badge** for role
- **Composite sort uses role** (per defaults-rationale.md `sort_weights`): jobs whose top-level matches a candidate-stated role get a small bonus; non-matching sort lower
- **What it gives the candidate**: better default ordering when their query has a role hint, with no visible claim
- **Failure mode**: candidate has no agency to filter by role; they scroll the full set
- **Trust**: untouchable — we never assert anything visible

##### Option C — confidence-tiered display

- **Heuristic-matched records (43%, near-100% precision)**: render the role badge on the card (`Backend Engineering`)
- **LLM-classified records (57%, lower precision)**: render NO badge
- **Filter operates on both** but the visual is honest about confidence
- **Failure mode**: tag visibility correlates with title-language regularity (English titles → heuristic match → tag visible; multilingual junior titles → LLM-only → no tag). Coverage is biased toward English titles, which our corpus doesn't lean on.

#### My recommendation

**Combine A + B**: 

- **Top-level multi-select filter** (44% precision is meaningful, mitigated by multi-select)
- **No card badges, no leaf tags** anywhere
- **Composite sort uses role** as one input (top-level match gets a small bonus)
- **Honesty marker** above the result list when role filter is active: "Role classification is auto-generated; spot-check titles before applying."
- **Don't expose leaf level at all in V1**. Keep the data; revisit when precision earns it.

This benefits from the data (filter narrows, sort biases) without making any claim on a specific card.

#### What this means for canonical docs

- Defaults-rationale.md currently has `role_category` as SECONDARY tier filter — keep, but rename the rationale to "top-level only"
- data-fields.md `role_category` derived field stays as documented; UI just doesn't surface leaf or confidence in V1
- Schema: keep `role_top_level`, `role_leaf`, `role_path`, `role_confidence`. UI uses only `role_top_level` in V1.

#### Proposal summary

| Decision | Value |
|---|---|
| Filter UI | Top-level multi-select only (22 categories) |
| Card-level role badge | None |
| Leaf-level surface | None |
| Sort signal | Top-level role match gets small composite bonus |
| Honesty marker | Banner when role filter active |
| Schema | Keep all role columns; V1 just doesn't render leaf/confidence |

#### Claude follow-up (2026-05-07) — concrete mockups

Sketches in monospace, what would render at desktop width.

##### Mockup 1: filter dropdown open

```
┌────────────────────────────────────────────────┐
│ Role family (multi-select)              [×]   │
│ ──────────────────────────────────────────────│
│ ☐ Administration & Office                     │
│ ☐ Construction & Trades                       │
│ ☐ Customer Service & Support                  │
│ ☐ Education & Training                        │
│ ☐ Engineering (Industrial / Mechanical)       │
│ ☐ Facilities & Security                       │
│ ☐ Finance & Accounting                        │
│ ☐ Healthcare                                  │
│ ☐ Hospitality & Food Service                  │
│ ☐ Human Resources                             │
│ ☐ Legal                                       │
│ ☐ Logistics & Supply Chain                    │
│ ☐ Manufacturing & Production                  │
│ ☐ Marketing & Communications                  │
│ ☐ Media & Creative                            │
│ ☐ Operations & General Management             │
│ ☐ Procurement                                 │
│ ☐ Retail Sales                                │
│ ☐ Sales & Business Development                │
│ ☑ Software & Data Engineering                 │
│ ☑ Technology Operations / IT Support          │
│ ☐ Other / Unclassified                        │
│                                                │
│                              [Clear] [Done]   │
└────────────────────────────────────────────────┘
```

22 top-level categories (per [reference/job-taxonomy.md](reference/job-taxonomy.md)). Plain checkbox list. Multi-select. No leaves shown anywhere — leaf precision (26%) is too low to expose.

##### Mockup 2: result list with role filter active

```
┌──────────────────────────────────────────────────────────────────┐
│ [language: en+de ×] [country: Germany ×]                         │
│ [role: Software & Data Eng., IT Support ×]            [+ filter] │
│                                                                  │
│ ⚠ Role family is auto-classified from job titles                │
│   (~44% precision). Spot-check titles before applying.           │
│                                                                  │
│ Showing 1,247 jobs                                               │
│ ──────────────────────────────────────────────────────────────── │
│                                                                  │
│ ┌──────────────────────────────────────────────────────────┐    │
│ │ [LOGO]  Senior Backend Developer                          │    │
│ │         Allianz · Berlin, Germany · 1 day                 │    │
│ │         Requires: EN+DE · 5+ years experience             │    │
│ │                                          [Read more →]   │    │
│ └──────────────────────────────────────────────────────────┘    │
│                                                                  │
│ ┌──────────────────────────────────────────────────────────┐    │
│ │ [LOGO]  IT Support Specialist                             │    │
│ │         HelloFresh · Berlin, Germany · 2 days             │    │
│ │         Requires: EN                                      │    │
│ │                                          [Read more →]   │    │
│ └──────────────────────────────────────────────────────────┘    │
│                                                                  │
│ ┌──────────────────────────────────────────────────────────┐    │
│ │ [LOGO]  Senior Tax Manager (m/f/d)  ← FALSE POSITIVE     │    │
│ │         Allianz · Berlin, Germany · 1 day                 │    │
│ │         Requires: EN+DE · 7+ years experience             │    │
│ │                                          [Read more →]   │    │
│ └──────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

Things to notice in the mockup:

1. **No role badge on any card.** Cards show: title, company, location, date, languages required, years (if known). The role filter is in the filter chip strip; the card never asserts a role.
2. **The honesty banner sits above the result list** when role filter is active. One sentence; visible above the fold.
3. **The third card is a deliberate false positive** — "Senior Tax Manager" isn't software/IT, but if the LLM mis-classified its top-level as Software & Data Engineering, it surfaces. The candidate sees the title and skips. **Cost of false positive: 1 second of attention.** That's the worst case.
4. **False negatives** (a software job classified as Industrial that the candidate wanted) — those are invisible to the candidate. Mitigation: candidate selects multiple top-levels (`Software & Data Engineering` + `Engineering (Industrial)` + `Technology Operations`).

##### Mockup 3: composite sort signal at work (invisible to candidate)

This is a "what's happening underneath" mockup, not a UI surface:

```
Composite sort calculation per record, for a candidate with role filter
[Software & Data Eng., IT Support] active:

  recency_score             ×  0.4
+ description_quality       ×  0.3
+ cluster_canonical_bonus   ×  0.1
+ role_match_bonus          ×  0.2   ← jobs whose role_top_level
+                                       matches a selected filter
+                                       value get a small bonus

Records that ALSO match the role filter sort higher within
the filtered set. False positives in the filter still appear
but rank lower than the high-confidence matches.
```

The candidate doesn't see this. They see results sorted in an order that "feels right" — high-confidence software jobs at top, false positives near the bottom of the filtered set.

##### What V1 deliberately does NOT render

```
NOT IN V1:

❌  ┌─────────────────────────────────────┐
    │ [LOGO]  Senior Backend Developer    │
    │ [Backend Engineering] Allianz       │  ← Don't render leaf badge
    └─────────────────────────────────────┘

❌  ┌─────────────────────────────────────┐
    │ [LOGO]  Senior Backend Developer    │
    │ [Backend?] Allianz · low confidence │  ← Don't render confidence
    └─────────────────────────────────────┘

❌  Filter dropdown showing 83 leaves     ← Don't expose leaves at all
    (Backend Engineering, Frontend Eng,
     Mobile Dev, DevOps, Data Eng, ...)
```

These all surface the low-precision data in ways that mislead. The candidate either sees a wrong claim ("Backend?") or has to navigate 83 categories where 56 are wrong on any given job. We deliberately render none of them in V1.

#### Claude follow-up (2026-05-07) — solving the false-negative blind spot

You called out the right gap: **multi-select alone is a weak mitigation**. The candidate has to GUESS which adjacent categories the classifier might have shoved their target jobs into. That's a recall failure on us, dressed up as candidate agency.

##### The pattern in the failure-mode catalogue

[Findings.md §16](findings.md#16-job-role-taxonomy-and-classification)'s catalogued failure modes — industrial mis-classified as software, biology lab mis-classified as data, dispatcher mis-classified as driver — share a property: **every false negative has a clean title signal that the LLM ignored**. "Avionics Software Developer" got mis-classified as Engineering(Industrial), but the word "Developer" is right there in the title. The classifier fumbled; the title didn't.

That's the recovery path: extend the filter to UNION-include records whose TITLE matches strong keywords for the candidate's selected top-level, regardless of what the classifier said.

##### Option F — hybrid filter: classifier match OR title-keyword match

```
Filter SQL (logical):

  WHERE
    role_top_level IN (selected_ids)            -- classifier match
    OR
    title MATCHES any-keyword-of-selected-categories   -- title fallback
```

When candidate selects "Software & Data Engineering":
- Include all jobs where `role_top_level = 1` (classifier agrees)
- ALSO include jobs whose title contains `developer`, `programmer`, `software engineer`, `frontend`, `backend`, `fullstack`, `mobile dev`, `iOS dev`, `Android dev`, `data engineer`, `ML engineer`, `machine learning` — regardless of `role_top_level`
- For German-language titles (53% of corpus), include keyword variants: `Entwickler`, `Programmierer`, `Backend-Entwickler`, `Frontend-Entwickler`, `Datenanalyst`, etc.

The "Avionics Software Developer" classified as Industrial gets surfaced in the Software filter via the `developer` keyword.

##### Trade-off: more false positives, far fewer false negatives

| Failure type | Cost to candidate |
|---|---|
| False positive (e.g. "Sales Engineer" surfaces in Software via `engineer` keyword) | ~1 second of attention; candidate reads title, skips |
| False negative (e.g. perfect-fit "Avionics Software Developer" never shown) | Never see it; opportunity cost is full |

The asymmetry is enormous. **For job search, recall matters more than precision.** Time cost of false positive ≪ time cost of false negative.

##### Composite ranking still favors high-confidence matches

The filter UNIONs both pools, but the composite sort distinguishes:

```
role_match_bonus per record:

  +0.20  if role_top_level matches a selected filter value
         (the classifier agreed)

  +0.05  if title matches any keyword of a selected category
         (title-only signal)

  Both bonuses can stack. Records that match BOTH ways
  (classifier + title) sort highest.
```

So jobs where the classifier and title agree surface at the top; title-only matches surface lower in the same filtered set. The candidate gets recall without losing visible-confidence ordering.

##### Implementation

- New config file: `web/config/role_filter_keywords.php` mapping top-level ID → keyword set per language
- ~10 keywords per top-level × 22 top-levels × 2-3 language variants ≈ 500-700 entries
- Hand-curated, sourced from [reference/job-taxonomy.md](reference/job-taxonomy.md) anchor titles + Phase 3a strip-vocab work
- Filter SQL becomes a UNION; sub-millisecond at 22.5k records
- Schema impact: zero. Title is already a column; keyword lookup is config-side.

##### What this means for the mockups

The earlier mockups (filter dropdown, result list with honesty banner) still hold. Three things to add visually:

1. **The honesty banner copy gets a sentence about recall**:
   > ⚠ Role family is auto-classified from job titles (~44% precision).
   > We also include jobs whose titles match keywords for your selected
   > categories. Spot-check titles before applying.

2. **The result list gets MORE jobs** (better recall) for the same filter selection. Counts go up vs the earlier mockup.

3. **The deliberate "false positive" card in the earlier mockup** (Senior Tax Manager mis-included via classifier) now joins title-keyword false positives (Sales Engineer surfaces via `engineer`). Candidate's skim cost stays low; visual title-scan handles both.

##### Updated proposal summary

| Decision | Value |
|---|---|
| Filter UI | Top-level multi-select only (22 categories) |
| Filter logic | UNION: `role_top_level IN (selected) OR title matches selected-categories' keywords` |
| Card-level role badge | None |
| Leaf-level surface | None |
| Sort signal | `+0.20` if classifier matches; `+0.05` if title-keyword matches; bonuses stack |
| Honesty banner | Updated to mention keyword-based recall layer |
| Schema | Keep all role columns; V1 just doesn't render leaf/confidence |
| New config | `web/config/role_filter_keywords.php` (per-top-level keyword sets, multilingual) |

**Resolution**: settled per the table above. Defaults-rationale.md needs back-port to (a) keep `role_category` as secondary filter (was secondary already), (b) document the UNION-include logic, (c) note the new config file. Schema stays as designed in #28.

**Implementation note (added 2026-05-08)**: `web/config/role_filter_keywords.php` must use **stem / substring matching** (e.g., `LIKE '%developer%'`), NOT exact phrase matching. Per [investigation/jobfunctions_analysis.md](investigation/jobfunctions_analysis.md) §10, the parallel jobFunctions investigation found that an exact-phrase keyword vocabulary leaves a 4,291-record "unique slice" only because it misses things like `Software Testing Engineer` (vs keyword `software engineer`) or `Field Marketing` (vs `digital marketing`). Stem/substring matching closes that gap structurally and removes most of the apparent jobFunctions value-add. Multilingual variants (e.g., `Entwickler` for German) follow the same rule.

**Cross-reference**: [investigation/jobfunctions_analysis.md](investigation/jobfunctions_analysis.md) — full evidence record for why we did NOT add jobFunctions as a parallel signal in V1. Path A confirmed on data; jobFunctions stays stored only.

**Discussion log**:

- **Ubey (2026-05-07)**: I think we need a way to benefit from this data without misleading candidate.
- **Claude (2026-05-07)**: Reframed as "use without misleading"; proposed top-level-only filter + composite-sort signal + honesty banner; provided three mockups.
- **Ubey (2026-05-07)**: analysis is great. The only thing bothering me: false negatives (a software job classified as Industrial) are invisible to the candidate. Multi-select mitigation is weak. Is there a way to mitigate without killing the whole thing?
- **Claude (2026-05-07)**: Yes — the failure-mode catalogue shows every false negative has a clean title signal. Proposed UNION-include via title-keyword match (Option F). Catches "Avionics Software Developer" mis-classified as Industrial; cost is more false positives that candidate skips visually. Composite sort still favors classifier-confirmed matches. Settled.

---

### T09 — Years filter — heuristic-driven hard filter

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**Discussion log**:

- **Ubey (2026-05-07)**: I think we need a way to benefit from this data without misleading candidate. Basically, we need a heuristic like this. Candidate's POV: "if a job lists years of experience as a clear, hard requirement and doesn't match my inputted value then don't show it to me".
- **Claude (2026-05-07)**: Heuristic is clean. Translating to mechanics + edge cases.

#### Translating the heuristic to SQL

The heuristic, in plain language:

> Hide a job ONLY IF the JD explicitly requires more years than I have. Otherwise show it.

In SQL:

```sql
WHERE extracted_years_min IS NULL              -- no extracted signal: include
   OR extracted_years_min <= :candidate_years  -- meets the floor: include
```

**This hides exactly the records the heuristic targets**: jobs where the JD listed `≥ N years` with N > candidate. Everything else surfaces.

#### Concrete mechanics

| Decision | Value |
|---|---|
| Input UI | Single numeric input ("Your years of experience: ___") |
| Filter on | `extracted_years_min` (the floor) |
| Default state | No filter applied (input empty) |
| When set to N | Hide records where `extracted_years_min > N` |
| Records with no extracted signal | Include (per heuristic — JD didn't say) |
| Records where candidate is over-qualified | Include (heuristic only filters under-qualified); add a small "you're over-qualified" indicator on the card |
| Per-card display | When years are present in the JD: show "Requires 3+ years" indicator |
| `extracted_years_max` (upper-bound JDs, "Maximum 3 years" pattern, P11 in Phase 2) | Treat symmetrically: hide records where `extracted_years_max < candidate_years` |
| Default position in filter prominence | Demoted to SECONDARY (was primary); the filter is candidate-typed, not pre-defaulted |

#### Edge cases this handles

- **No-signal records (80% of corpus)**: included. Heuristic says: "JD didn't specify, so don't filter."
- **JD says "5 years" and candidate has 3**: hidden. Hard requirement, candidate doesn't meet.
- **JD says "5 years" and candidate has 8**: included with "over-qualified" indicator. Candidate decides.
- **JD says "Maximum 3 years" and candidate has 8**: hidden. Symmetric to under-qualified.
- **JD says "1-3 years" and candidate has 5**: hidden (over the max). Same logic.
- **Role-specific years per design-principles.md §14**: same heuristic; the floor/ceiling apply.
- **German-language JDs (4% signal coverage)**: filter is mostly a no-op (most pass through because no signal). Honest. We don't fabricate signal we don't have.

#### Per-card display

When years are present in the JD, every result card shows:

```
Senior Backend Engineer · Allianz
Berlin, Germany · 1 day · Requires 5+ years
```

Or for upper-bound JDs:

```
Junior Software Engineer · DHL
Hamburg, Germany · Today · Requires 0-3 years
```

#### What we're NOT doing

- **No "include records with no years signal" toggle** — the heuristic implicitly includes them; adding a toggle adds cognitive load
- **No filter on `role_specific` boolean** — role-specific years already pass through the same min/max filter
- **No fuzzy matching** — "you have 4, JD wants 5" is hidden. Candidate can apply if they want; that's an external-job-portal decision.

#### Proposal summary

| Mechanism | Value |
|---|---|
| Filter UI | Numeric input + chip |
| SQL | `WHERE extracted_years_min IS NULL OR extracted_years_min <= :n` (and analogous max check for upper-bound JDs) |
| Default | No filter applied |
| No-signal records | Included |
| Over-qualified | Included + indicator on card |
| Per-card display | Show "Requires N+ years" when known |

#### Claude follow-up (2026-05-07) — two critical copy fixes

##### Fix 1: "Over-qualified" → explicit comparison

You're right; "over-qualified" is overloaded. It can mean *too senior*, *too educated*, *too old*, *PhD when none required*, etc. None of those are what we mean — we mean specifically *the candidate has more years in this field than the job lists as a maximum*.

**Replacement copy** (per-card indicator when candidate's years > extracted_years_max):

```
"You stated 8 years; this job lists 1–3 years"
```

Or shorter:

```
"More years than this job's listed range (1–3)"
```

Both forms make the comparison explicit and unambiguous. No room to read it as "you have a PhD" or "too senior" — the indicator IS the math.

For the under-qualified case (which we hide entirely per the heuristic, no card surface), no copy needed.

##### Fix 2: "Years of experience" → "Years in the kind of work you're seeking"

This is critical for career-changers (your example: 15 total / 2.5 in web dev). A naive "Years of experience" input invites total career years, which silently overcounts and hides too many jobs.

This aligns with [design-principles.md §14 "Interpret text within job context"](design-principles.md#14-interpret-text-within-job-context): "5 years total experience" in a JD means *5 years of THIS kind of work*, not general career years. We must apply the same principle when the candidate inputs THEIR years.

**Replacement input copy**:

```
Years of experience in your target field
[___]

Career-changers: count only your years doing the kind of work
this job describes. If you have 15 years total but 2.5 in
your target field, enter 2.5.
```

The label is sharper ("in your target field"); the helper text addresses the career-changer case explicitly with a concrete example.

For someone with a continuous career (say a Bachelor's in Computer Science → 8 years backend dev) the helper text is unnecessary but doesn't mislead — they enter 8.

For a career-changer (your case) the helper text is load-bearing — they correctly enter 2.5 instead of 15, the filter behaves correctly, and they see jobs they can actually land.

This input is also where the "What if I'm transitioning?" question lives. If the candidate is *targeting* web dev with 2.5 years in it, they enter 2.5 even though they have 12 more years of unrelated work. The filter then surfaces jobs requiring ≤ 2.5 years of web dev experience — correctly.

##### Updated proposal summary

| Mechanism | Value |
|---|---|
| Filter UI | Numeric input + chip |
| Input label | "Years of experience in your target field" |
| Helper text | "Career-changers: count only your years doing the kind of work this job describes. If you have 15 years total but 2.5 in your target field, enter 2.5." |
| SQL | `WHERE extracted_years_min IS NULL OR extracted_years_min <= :n` (and analogous max check for upper-bound JDs) |
| Default | No filter applied |
| No-signal records | Included |
| Over-the-max records | Included with explicit comparison indicator: "You stated N years; this job lists X–Y years" |
| Per-card display | Show "Requires N+ years" when known |

**Resolution**: settled per the table above. Defaults-rationale.md needs back-port to (a) demote `years_experience` from primary to secondary in filter_prominence, (b) capture the input label / helper-text spec, (c) note the dual min/max filter semantics.

**Discussion log**:

- **Ubey (2026-05-07)**: I think we need a way to benefit from this data without misleading candidate. Basically, we need a heuristic like this. Candidate's POV: "if a job lists years of experience as a clear, hard requirement and doesn't match my inputted value then don't show it to me".
- **Claude (2026-05-07)**: Translated heuristic to SQL + edge cases (no-signal included, over-max included with indicator, symmetric min/max). Proposed mechanics table.
- **Ubey (2026-05-07)**: I am on board. Great analysis. But two critical notes for copy: (1) "over-qualified" is misleading — too general, can mean PhD/too senior/etc. Use phrasing that explicitly says they have more years of work experience than the job requires. (2) Make extremely clear that "years filter" means industry/field experience, NOT total years worked in your life. Critical for mid-life career changers.
- **Claude (2026-05-07)**: Both fixes folded in. Per-card "over-qualified" indicator replaced with explicit comparison ("You stated N years; this job lists X–Y years"). Input label rewritten as "Years of experience in your target field" with explicit career-changer helper text per design-principles §14. Settled with revised proposal table above.

---

### T10 — Tech stack — candidate input shape

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**What's at stake**: Where does the candidate tell us their stack? V1 has no profile UI.

**Resolution**:

- **Per-session text input** with typeahead over canonical TECH_TERMS (389 terms across 12 categories, per [findings.md §17](findings.md#17-tech-stack-vocabulary-and-extraction-calibration))
- **Two-way modality toggle**: "this is non-negotiable" (required-only match) vs "any mention is fine" (default)
- Filter chips show current tech selections
- No profile persistence

**Back-port targets**: defaults-rationale.md (tech_stack section, add the input-shape spec); plan.md "App build — V1 lock-in" (filter UI section).

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T11 — City counts in typeahead + radius / "outside Berlin" handling

**Status**: 🟡 ACTIVE (2026-05-07) — radius expansion awaiting your call

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file. But also, we talked at some point about a problem with typehead kind of location filtering. because, what if there is a great job just "outside berlin" but candidate doesn't see it because they put berlin in the filter without much thinking? we need a smarter approach. maybe a radius thing. let's think hard.
- **Claude (2026-05-07)**: Right — the typeahead-as-only-affordance trap is a real problem. The data supports radius search; the UX question is how to expose it.

#### What the data gives us

Per [findings.md §14](findings.md#14-location-data-geo-coverage-city-distribution-and-city-filter-mechanics):

- **`location_details[].point`** populated on **23,654 / 23,656 records (99.99%)** as `POINT (lon lat)` WKT. Real lat-lon for almost every record.
- 88.6% of records have exactly one city-shaped entry; multi-location records are rare.
- Median 4-5 entries per record (city + region + country + Europe meta-tag), but only ~1 city-shaped entry.

So radius search is **trivially computable** in V1 — Haversine distance in raw SQL or a precomputed flag.

#### The four UX options for radius

##### Option A — Radius slider next to the city chip

- Candidate picks "Berlin" from typeahead
- A "Within X km" slider appears next to the chip: 10 / 25 / 50 / 100 km
- Result count updates as the candidate moves the slider
- Pro: candidate has full control
- Pro: count-feedback is concrete
- Con: another control to learn

##### Option B — "+ surrounding area" toggle (single fixed radius)

- Candidate picks "Berlin" from typeahead
- Toggle next to the chip: `[ ] Include surrounding area (50km)`
- Default OFF; candidate explicitly opts in
- Pro: simple, single yes/no
- Pro: keeps the chip semantically clean (Berlin = Berlin city; toggle = expand)
- Con: 50km is hardcoded; might feel arbitrary

##### Option C — Two typeahead suggestions per city

- Candidate types "Berl" → typeahead shows BOTH:
  - `Berlin, Germany — 1,243 jobs`
  - `Berlin + 50km area — 2,841 jobs`
- Candidate picks one explicitly
- Pro: counts are visible at the choice point
- Pro: candidate sees the tradeoff
- Con: typeahead clutter; doubles the suggestion list

##### Option D — Smart suggestion banner after picking the city

- Candidate picks "Berlin" → result list loads with 1,243 jobs
- A banner above results: `Want to include nearby jobs? +50km adds 1,598 more jobs (Potsdam, Brandenburg, …) [Include]`
- Pro: candidate sees Berlin first, then makes an informed expand decision
- Pro: shows specific nearby cities so the candidate understands what "+50km" means
- Pro: declines gracefully (just don't click)
- Con: another banner above results

#### My recommendation

**Option D** (smart suggestion banner). Reasoning:

- Candidate makes the obvious choice (Berlin) without cognitive load
- Sees the result count
- Then sees an honest, explicit, dismissible prompt — "want to broaden? here's what you'd add"
- The named-city list ("Potsdam, Brandenburg, …") demystifies "+50km"
- Per [design-principles.md §3](design-principles.md#3-trust-the-candidates-judgment) — provide good information, let the candidate decide

**Radius value**: 50km in V1. That's enough for "outside Berlin but reasonably commutable" without absorbing other major cities (Berlin to Hamburg is ~290km, well outside). Could revisit; expose as a config (`web/config/imagine_defaults.php` candidate already has structure).

**Implementation**: Haversine distance in SQL on per-query, computed against `(lat, lon)` from the locations table. For 22.5k records this is sub-millisecond; no precomputation needed. We can add a precomputed `is_within_50km_of_<city>` if performance becomes a concern (it won't).

#### Proposal summary

| Mechanism | Value |
|---|---|
| Default city filter | Typeahead-driven exact city match (e.g., "Berlin, Germany") |
| Radius affordance | Banner above results — "Want to include nearby jobs? +50km adds N jobs" |
| Radius value | 50km (V1; configurable) |
| Implementation | Haversine in SQL on demand |
| Counts | Live for both the city alone and the +50km variant |

#### Claude follow-up (2026-05-07) — slider + named-cities feedback (combined Option A and Option C)

You're right to reject the hardcoded 50km. Berlin → Hamburg is 290km; Brussels → Antwerp is 45km; Munich → Salzburg (different country!) is 145km; Lisbon → Porto is 280km. Same number means radically different things in different geographies. The candidate needs a continuous control AND visible feedback so they can see what each km-value actually unlocks.

##### The proposal: continuous slider with live count + named-cities feedback below

```
┌──────────────────────────────────────────────────────────────┐
│ Location: [Berlin, Germany ×]                                │
│                                                              │
│ Radius:                                                      │
│ ━━━━━━━━●━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━ │
│ 0                  25                  50               150  │
│                  current                                     │
│                                                              │
│ ▶ 1,398 jobs within 25 km of Berlin                          │
│   Includes: Potsdam (78), Falkensee (35),                    │
│   Schönefeld (22), Bernau (18), Erkner (12)                  │
└──────────────────────────────────────────────────────────────┘
```

What's happening on each control:

1. **Slider**: continuous, range 0–150 km, step 1 km. Default position when a city is first picked: 0 (city itself only).
2. **Live count below the slider**: updates as the candidate drags. Format: `1,398 jobs within 25 km of Berlin`. Debounced 200ms so we don't query on every pixel of drag.
3. **"Includes:" line**: top-5 nearest cities currently within the radius, ordered by job count, with per-city counts. Updates with the slider. As radius grows, more cities appear; as it shrinks, they drop off.
4. **No commit button**: filter applies live as the slider moves. Result list above re-renders.

The "Includes" line is the load-bearing UX move — it transforms an abstract "+25km" into "Potsdam, Falkensee, Schönefeld, Bernau, Erkner" which the candidate can read and either accept ("yes, all reasonable commutes from Berlin") or reject ("Bernau is too far, I'll narrow").

##### Why the range is 0–150 km

- **0 = strict city-name match only** (no radius extension). The starting case.
- **150 km cap** is generous: Berlin → Hamburg is 290 km (well outside), Brussels → Antwerp is 45 km (well within), Lisbon's nearest sizable city Setúbal is 50 km. 150 covers most candidate-meaningful "near my city" cases without absorbing different metros.
- **The cap is configurable** via `web/config/imagine_defaults.php`. We set `default_radius_max_km = 150` and a candidate filter could override per-deployment. Different cohorts may want different defaults (rural-targeting cohort: 200 km; dense-metro cohort: 50 km).
- **The cap is a slider ceiling, not a hard maximum**: nothing prevents a candidate from typing a value into a numeric input. We could expose a small "..." or "Larger?" affordance for edge cases. Defer that detail.

##### Why a continuous slider over discrete steps

Discrete steps (10/25/50/100) feel cleaner but force candidates into 4 buckets. The actual job-density curve around a city isn't bucketed; it's continuous. A candidate near Augsburg might want 35 km (Munich's outskirts at 60 km would be too far). A candidate near Brussels might want 30 km (covers Antwerp, Leuven, Mechelen). The continuous slider lets each candidate find their own threshold.

##### Implementation

- **HTML range input** with min=0, max=150, step=1
- **On `input` event** (drag): 200ms debounce, then fire one query per stable position
- **Backend query** (sub-millisecond at 22.5k records):

  ```sql
  SELECT
    COUNT(*) AS total,
    -- top 5 nearby cities by count (within radius, excluding the candidate's chosen city)
    json_group_array(...) AS top_cities
  FROM listings
  JOIN locations ON locations.listing_id = listings.id
  WHERE
    listings.dedup_canonical_id IS NULL
    AND haversine(locations.lat, locations.lon, :city_lat, :city_lon) <= :radius
    -- ...plus other active filters...
  ```

- **`haversine()`** is a small SQL helper (PHP UDF or computed inline as `2 * R * asin(sqrt(...))`); SQLite doesn't ship with it but it's ~5 lines to register
- **City centroid**: when candidate picks "Berlin, Germany" from typeahead, we resolve to the centroid lat/lon (precomputed once per canonical city)
- **Top-5 cities feedback**: `GROUP BY locations.city, COUNT(*), ORDER BY COUNT(*) DESC LIMIT 5`

##### What about cities where the slider is meaningless?

Some candidate-typed locations are NOT cities — they're regions (`North Rhine-Westphalia, Germany`) or countries (`Germany`). The radius slider doesn't apply to those. Two paths:

1. **Hide the slider** when the chip is region-or-country level. Candidate selecting `Germany` doesn't see a slider.
2. **Show but disable** the slider with explanatory text ("Radius applies to city-level filters only").

I'd lean (1) — hide it. Less UI clutter; clearer mental model.

##### Alignment with T11's earlier-settled point about counts in typeahead

The candidate-facing flow becomes:

1. Candidate types `Berl` → typeahead shows `Berlin, Germany — 1,243 jobs` (per the T11 city-counts-in-typeahead settled point)
2. Candidate selects `Berlin, Germany` → slider appears, defaulted to 0 km, results show 1,243 jobs
3. Candidate drags slider to 25 km → results re-render to 1,398 jobs; "Includes: Potsdam (78), Falkensee (35), …" appears
4. Candidate keeps dragging or stops — filter is live

The typeahead count and the slider count are consistent (the slider at 0 = the typeahead count for that city, modulo other active filters).

##### Updated proposal summary

| Mechanism | Value |
|---|---|
| Default city filter | Typeahead-driven exact city match (per earlier T11 settled point) |
| Radius affordance | Continuous slider, range 0–150 km, step 1 km |
| Default slider position | 0 km (city only) |
| Live count below slider | "N jobs within X km of [City]" — updates with debounced slider input |
| Named-cities feedback | Top-5 nearest cities within radius, with per-city job counts |
| Commit pattern | Live (no Apply button) |
| Slider for non-city locations | Hidden when chip is region/country level |
| Implementation | Haversine in SQL; sub-ms at 22.5k records |
| Configurable cap | `default_radius_max_km` in `imagine_defaults.php`, default 150 |

#### Claude follow-up (2026-05-07) — does the data cleanly support city-vs-region detection?

You're right to be skeptical. Real-world location data IS messy. Let me audit what we actually have and propose a robust wiring.

##### What we have to work with

Per [findings.md §14](findings.md#14-location-data-geo-coverage-city-distribution-and-city-filter-mechanics):

- **99.99% of records** have `location_details[].point` (lat/lon)
- `location_details[].area_type` is populated with values: `locality` (cities), `regional` (regions like "Bavaria, Germany"), and a long tail
- The Imagine portal already uses these distinctions internally (per [portal-anatomy.md §2.2](investigation/imagine-portal-anatomy.md#22-seniority-filter-row-2))

So we DO have a typed signal. But: trust requires verification. The right approach is to use `area_type` AND have a robust fallback for cases where it's missing or wrong.

##### The rule (in priority order)

```
1.  area_type = 'locality'           → SHOW slider
                                       (city semantics work cleanly)

2.  area_type IN ('regional',        → HIDE slider
    'country', 'subregion', etc.)      (radius from a region centroid is
                                        UX-confusing; "Bavaria + 50 km"
                                        misses Nuremberg)

3.  area_type IS NULL OR              → HIDE slider (CONSERVATIVE)
    unrecognized                       (better under-show than confuse)
```

##### Robustness layer

Three things make this resilient against the "smart UI collapses in the wild" failure mode you're worried about:

**(a) Conservative default** — when uncertain, hide. The candidate gets exact-name filtering only; that always works. The slider only appears when we're CONFIDENT it'll behave right.

**(b) Import-validation pass** — at import time, audit `area_type` distribution and flag anomalies:
- A city-named entry tagged `regional`? Flag.
- A region-named entry tagged `locality`? Flag.
- Distinct `area_type` values we don't recognize? Flag.
- Records with NULL area_type but city-shape names (single-comma `City, Country`)? Flag.

Anomalies surface in a one-time audit report. Manual override patches go in a small config (e.g. `web/config/location_overrides.php`) — for any record whose `area_type` we want to override at import. Few entries expected; cheap to maintain.

**(c) Slider component handles its own visibility** — the typeahead-API response carries `area_type` per suggestion; the chip preserves it; the slider component reads it and decides. No "smart" detection logic in the UI. Just: this chip says it's a `locality`? Show. Anything else? Hide.

##### What the candidate sees per scenario

| Selected location chip | `area_type` | Slider behavior |
|---|---|---|
| `Berlin, Germany` | `locality` | Visible, works |
| `Lichtenberg, Berlin, Germany` (sub-locality) | `locality` (or `sublocality` if it exists) | Visible, works |
| `Bavaria, Germany` | `regional` | **Hidden** + small note: "Radius applies to city-level filters. Pick a city in Bavaria for radius search." |
| `North Rhine-Westphalia, Germany` | `regional` | **Hidden** + note |
| `Germany` | `country` | **Hidden** + note |
| `Europe` (meta-tag) | rare; any non-locality value | **Hidden** + note |
| Imported record with `area_type IS NULL` | NULL | **Hidden** (conservative; assume non-city) |
| Future API change adds new `area_type` we don't recognize | unknown | **Hidden** (conservative) |
| `3, Berlin, MD, USA` (the geocoder-leak record from portal-anatomy.md §2.2) | `locality` likely (it's tagged as a city by Imagine's geocoder) | Visible BUT: this is a US city; if candidate accidentally picks it, slider operates from MD-Berlin's centroid — produces few/no jobs locally; candidate sees the empty result and re-types |

The critical property: in EVERY edge case, the worst outcome is "slider doesn't appear" — the candidate falls back to exact-name filter, which is always correct. There's no scenario where the slider appears AND misbehaves.

##### Sanity check against your worry

> "What if there's a great job just outside Berlin but candidate doesn't see it because they put Berlin in the filter without much thinking?"

For the Berlin case: candidate types `Berlin` → typeahead returns `Berlin, Germany` (`area_type=locality`) → chip selected → slider visible at 0 km. Candidate sees 1,243 jobs. Slider drag → "+25 km" → 1,398 jobs, with named cities. Behavior matches your intent.

For a degenerate case where `Berlin, Germany` somehow comes back with NULL area_type: slider hidden. Candidate sees 1,243 jobs (exact match). They don't get the radius-expansion UX, but they ALSO don't see weird behavior. The graceful-degradation is "less feature, never wrong."

##### Updated proposal summary

| Mechanism | Value |
|---|---|
| Default city filter | Typeahead-driven exact city match (per earlier T11 settled point) |
| Radius affordance | Continuous slider, range 0–150 km, step 1 km |
| Default slider position | 0 km (city only) |
| Live count below slider | "N jobs within X km of [City]" — debounced 200ms |
| Named-cities feedback | Top-5 nearest cities within radius, with per-city job counts |
| Commit pattern | Live (no Apply button) |
| **Slider visibility** | **`area_type = 'locality'`** → show; **anything else (regional, country, NULL, unrecognized)** → hide with explanatory note |
| Robustness | Import-time audit pass; manual override config for anomalies; conservative default |
| Implementation | Haversine in SQL; `area_type` carried in typeahead response → chip → slider component |
| Configurable cap | `default_radius_max_km` in `imagine_defaults.php`, default 150 |

**Resolution**: settled per the table above. Defaults-rationale.md back-port: add `radius` rationale block (default off, slider for `locality` chips only, configurable max). Schema back-port (when #28 reopens): `locations.area_type` column already in the migration; add the import-time audit script. New file: `web/config/location_overrides.php` (initially empty; populated as anomalies surface).

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file. But also — what if there's a great job just "outside Berlin" but candidate doesn't see it because they put Berlin in the filter without much thinking? We need a smarter approach. Maybe a radius thing. Let's think hard.
- **Claude (2026-05-07)**: Proposed Option D (smart suggestion banner with hardcoded 50 km).
- **Ubey (2026-05-07)**: Totally NOT on board with hard-coding any km value. 50km is myopic — different cities, different geographies. Going for Option A (slider). But love the idea from Option C (showing additional job counts as radius increases). Combine them. Show me your genius.
- **Claude (2026-05-07)**: Designed continuous slider (0–150 km, configurable max) with live count + named-cities feedback. Hide-for-non-cities heuristic raised "what about messy data" concern.
- **Ubey (2026-05-07)**: Smart solution, but does the data cleanly support this? Location data is not pure — country, region, city, multiple cities, etc. How are we wiring this up? Don't want smart UI that collapses in the wild.
- **Claude (2026-05-07)**: Audited: 99.99% lat/lon coverage; `area_type` field carries the city-vs-region tag from Imagine. Robust wiring: trust `area_type` with conservative-default-hide for missing/unknown values. Three-layer robustness (conservative default + import-time audit + override config). Worst case in any edge scenario: slider hidden, candidate falls back to exact-match filter. No scenario where slider appears AND misbehaves. Settled.

---

### T12 — Live filter-mix banner — V1 or V2?

**Status**: ✅ SETTLED (2026-05-07) — defer to V2

**Resolution**:

- Defer to V2.
- V1 ships clean: filter bar + result count + cluster cards.
- The banner is nice-to-have V2 candy where it joins counterfactual hints, smart re-discovery, etc.

**Back-port targets**: v2-candy.md gets the live-mix-banner item (probably alongside #5 smart re-discovery).

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T13 — Pollution v2 — extend to cookie-text patterns?

**Status**: ✅ SETTLED (2026-05-07) — defer to V2

**Resolution**:

- **Defer to V2.** V1 ships with `is_polluted` (length-based) only.
- The Nagel 259-cluster surfaces with cookie-text content as known V1 ugliness (per T03).
- v2-candy.md absorbs a "polluted_v2 + Nagel cluster fix" item.

**Back-port targets**: v2-candy.md.

**Discussion log**:

- **Ubey (2026-05-07)**: defer it to V2.
- **Claude (2026-05-07)**: Settled. Adjusted T03 resolution accordingly (Nagel cluster surfaces in V1 as known ugliness).

---

### T14 — Industry tag pollution — clean or show raw?

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**Resolution**:

- **Clean at import.** Build a small normalization mapping (~50-100 dup pairs) based on the corpus distribution.
- Display normalized tags everywhere; canonical mapping stays in a config file (similar to `pipeline/tech_vocabulary.py`).
- One-time effort; saves ongoing UI clutter.

**Back-port targets**: import-script issue (#30) gets the cleanup pass; data-fields.md gets a note on the normalization.

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T15 — Work_mode 3→2 — follow Imagine or expose three?

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**Resolution**:

- **Follow Imagine's 2-bucket model.**
- Replicate their subtext exactly: `On-site` ("On-site and hybrid") + `Remote` ("May include hybrid")
- Hybrid is rare in the corpus; one less filter value to explain.

**Back-port targets**: defaults-rationale.md (work_mode rationale block); data-fields.md (note the UI overlay).

**Discussion log**:

- **Ubey (2026-05-07)**: I am on board with your recommendations in the file.
- **Claude (2026-05-07)**: Settled.

---

### T16 — Salary coverage — handle 22%-populated like years?

**Status**: ✅ SETTLED (2026-05-07) — back-port pending

**Resolution**:

- **Filter with explicit "include jobs without salary data" toggle defaulted ON.**
- When candidate enters a minimum salary, records WITH salary are filtered against it; records without salary are included by default.
- Toggle lets candidate flip to strict mode: "Hide jobs without salary data" — useful for serious salary-gating.
- Per-card display: when salary is present, show it.

**Back-port targets**: defaults-rationale.md (salary section); plan.md "App build — V1 lock-in" (filter UI).

**Discussion log**:

- **Ubey (2026-05-07)**: filter with explicit "include jobs without salary data" toggle defaulted ON.
- **Claude (2026-05-07)**: Settled. Cleaner mental model than my "sort signal only" lean — preserves filter agency.

---

### T17 — Snapshot-staleness UX — ribbon and recency anchor

**Status**: ✅ SETTLED (2026-05-08) — back-port pending

**Driven by**: [investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 6 — `expiresAt` and `closedAt` are 0% populated across the full 22,503-record corpus. We have no per-record freshness signal.

**The two intertwined questions**:

1. How do we communicate to the candidate that the corpus is a snapshot, not live?
2. How does the recency-sort signal behave when the snapshot is older than its decay window?

**Decisions**:

#### 1 — Snapshot-date ribbon

A small ribbon at the top of every result page reads:

> *"Snapshot of Imagine's board from {DATE}. Some listings may already be filled — apply via the company link to confirm availability."*

Tiny copy commitment, big honesty payoff. Aligns with [design-principles.md §3 (trust the candidate's judgment)](design-principles.md#3-trust-the-candidates-judgment) and §13 (surface uncertainty honestly). Implementation note: `{DATE}` is the corpus crawl date (or `max(created_at)` as a proxy if the crawl date isn't separately stored).

#### 2 — Recency anchor on `max(created_at)`, NOT on `now`

The composite scorer's `recency` weight (per [defaults-rationale.md `recency`](defaults-rationale.md)) decays relative to **`max(created_at)` across the loaded corpus**, NOT relative to "now". Reason: V1 is a snapshot; today's run-time may be weeks or months after the crawl. A "now"-anchored decay would push every record toward "ancient" and flatten the recency component to ~0 across the entire corpus, killing the signal. Anchoring on the corpus-max-date preserves intra-corpus ranking ("newest in this snapshot ranks higher") with honest semantics.

**Cross-references**:

- [plan.md "App build — V1 lock-in" "Snapshot honesty"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) (commitment locked)
- [defaults-rationale.md `recency`](defaults-rationale.md) (anchor decision recorded)
- [imagine_defaults.php `sort_weights.recency`](../web/config/imagine_defaults.php) (TODO[calibrate] for window value, anchor itself locked)
- [v2-candy.md "Infrastructure caveat"](v2-candy.md) (V2 candy items #1/#3/#5 need a live re-crawl pipeline, not just an enabled field)

---

### T18 — `location_details.area_type` design pass

**Status**: ✅ SETTLED (2026-05-08) — analyst report at [investigation/area_type_design_pass.md](investigation/area_type_design_pass.md); back-port to findings.md / data-fields.md / plan.md landed in [PR #XX](https://github.com/Ubeydu/imaginejobs/issues/38) (this branch).

**Driven by**: [investigation/data_claims_audit.md](investigation/data_claims_audit.md) check 13 — the `area_type` field in `location_details` is **not** the clean `{locality, regional}` binary previously assumed. Full-corpus actuals: 12 distinct values:

| `area_type` | Records | Represents |
|---|---:|---|
| `locality` | 21,742 | Cities (Berlin, Munich, Paris) |
| `administrative_area_level_1` | 3,603 | States/regions (Bavaria, Île-de-France) |
| `country` | 3,106 | Country-level entries |
| `administrative_area_level_2` | 475 | Counties/districts |
| `sublocality_level_1` | 331 | Neighborhoods within cities |
| `global` | 205 | "Europe" meta-tag |
| `administrative_area_level_3` | 126 | Smaller districts |
| `neighborhood` | 51 | Other neighborhoods |
| `sublocality_level_2` | 37 | Sub-neighborhoods |
| `political` | 13 | Google Maps catch-all |
| `postal_town` | 12 | Postal-towns (mostly UK) |
| `continent` | 10 | Continent-level |

**Why this needs a design pass**:

The T11 radius-slider design assumed a clean `city ↔ region` binary. With 12 enum values, several real design questions surface:

1. **Typeahead population** — which `area_type`s should appear as picks in the location filter dropdown? `locality + postal_town` only? Plus admin-level-1? Everything?
2. **Same-name disambiguation** — "Berlin" exists as `locality` AND `administrative_area_level_1` AND `political`. How does the typeahead show the difference?
3. **Radius-slider behavior on non-locality picks** — what does "within 50 km of Germany" mean? (Centroid is meaningless for country-shaped picks.)
4. **The 14.9% no-locality records** — [audit check 1](investigation/data_claims_audit.md): only 85.1% of records have ≥1 `locality` entry. What happens to the remaining ~3,500 records when a candidate sets a city-radius filter?
5. **Result-card location chip** — when a record has multiple `location_details` entries spanning multiple `area_type`s, which one do we surface as the user-visible chip? Most-specific available? Locality-preferred?

**Approach**: rather than design-resolve inline, this thread is **delegated to a parallel analyst session** (the same data-analyst agent that produced [investigation/data_claims_audit.md](investigation/data_claims_audit.md) and [investigation/search_term_distribution.md](investigation/search_term_distribution.md)). The analyst's brief is the recommendation in this thread; the analyst's deliverable lands as `docs/investigation/area_type_design_pass.md`, then the recommendation comes back here for the final settle.

**Why not just decide it now**: questions 1, 3, 4 in particular need empirical answers. *"How many records would each typeahead-population rule cover?"*; *"For the 14.9% no-locality records, how do their `administrative_area_level_*` entries roll up against the locality entries of nearby records?"*; *"What does the same-name overlap look like at corpus scale — is 'Berlin (city)' uniquely a locality, or do candidates see name collisions across multiple area_types?"* All answerable from the existing corpus, none answerable from inline reasoning.

#### Settled decisions (2026-05-08)

Analyst report: [investigation/area_type_design_pass.md](investigation/area_type_design_pass.md) (script + data: `research/area_type_design_pass/`). Confidence: medium-high overall (Q1/Q2/Q3 high; Q4/Q5 medium / medium-high).

**Q1 — Typeahead population**

- **Primary "Cities" surface**: include `locality + postal_town` (covers 85.14% of records; 2,340 distinct names). Postal towns are 12 records, mostly UK — they travel with locality.
- **Secondary "Regions" tab** (separate UI surface): include `administrative_area_level_1 + administrative_area_level_2`. Adding admin levels to the *primary* surface would mix scales (Berlin city vs Bavaria state) and complicate the radius-slider gating.
- **Skip from typeahead**: `country`, `continent`, `global`, `political` — adding these would gain 0.5pp reachability for high UX cost (surfacing entries like "Germany", "Europe", "Remote" that aren't user-pickable city names).

**Q2 — Same-name disambiguation**

- **No disambiguation UI needed.** Only **0.72%** of distinct names collide across area_types (20 of 2,795). 19 of the 20 collisions are the same place tagged at multiple scales (e.g., `Berlin, Germany` as both `locality` and `administrative_area_level_1` for the city-state).
- If admin levels ever merge into the primary typeahead, append `(region)` parenthetically only for the 20 colliding names — never universally.

**Q3 — Radius behavior on non-locality picks**

- **Disable the radius slider entirely** when the picked entry is one of `country / continent / global / political / administrative_area_level_1/2/3`.
- **Empirical proof**: Spain country-centroid is 6 km from Madrid (effectively coincident) but **508 km from Barcelona** — a `within-50km-of-Spain` filter would inconsistently include Madrid roles while excluding Barcelona ones. Europe continent-centroid spans 254–2,106 km from European capitals.
- **Radius is meaningful only for `locality + postal_town + sublocality_*  + neighborhood`** (the city-shaped types).

**Q4 — The 14.9% no-locality records**

- **Two fallbacks** depending on query type:
  - **Radius queries** (e.g., "within 50 km of Munich"): **don't surface** no-locality records. Per [design-principles.md §4](design-principles.md#4-dont-be-stricter-than-the-source) — don't impose a constraint the source didn't, but also don't fake radius precision the data doesn't have. A record tagged only `admin_level_1=Bavaria` could be in Munich, Augsburg, or Bayreuth (300 km apart).
  - **Region/country queries**: surface them through their highest-precision-available area_type. A `admin_level_1=Bavaria` record matches "Bavaria" or "Germany" queries.
- **Surface the gap honestly** in the result-list footer when a city-radius is set — *"3,513 records hidden because they don't have a city-precise location — try filtering by region or country instead."*
- **The Lyon problem** (out of scope for V1 fix; flagged): ~15% of records have city info in the title that's lost from `location_details` entirely (e.g., "Alternance — LYON" tagged only `country=France`). Title-derived city extraction is V2 candy.

**Q5 — Result-card location chip priority rule**

```text
locality > postal_town > sublocality_level_1 > sublocality_level_2 >
neighborhood > administrative_area_level_3 > administrative_area_level_2 >
administrative_area_level_1 > country > continent > global > political
```

- **Coverage**: 91.3% of multi-type records resolve to a city-shaped chip (2,762 of 3,026).
- **Hand-validation**: 30-record stratified sample → 24/30 ✅ + 4/30 ⚠️ + 2/30 ❌ = **93.3% pass+borderline** (clears the 80% bar).
- **Two open sub-questions, both flagged for follow-up** (not blocking V1 ship):
  - **Tie-breaker for multiple localities in one record**: rule currently picks first-seen. A title-substring-match tie-breaker would resolve 2 of 4 borderline cases. Worth implementing if cheap.
  - **Non-Tier-4 contamination filter**: 6.7% of multi-type records have US-state-level entries leaking into Tier-4 records (e.g., a CZ Foot Locker job has `Republic, PA, USA` as its only locality entry). Tracked separately as [issue #39](https://github.com/Ubeydu/imaginejobs/issues/39); blocks #30.

> **Back-port note (#79, 2026-05-18).** This chip-priority rule is **filter-unaware**: for the ~0.9% of listings tagged across 2+ Tier-4 countries it can show a country the candidate didn't filter (e.g. filter Finland → chip `Paris, France`). Accepted as a V1 limitation (Lyon-problem class) — *not* fixed by making the chip filter-aware (that would thread positional bindings through the hot query + `ClusterMemberLoader`; bad risk/value trade). Mitigated by a soft country-count hint (`CountryHint.vue`); the subquery itself is unchanged. Full rationale: [findings.md §20.10](findings.md#2010-multi-country-location-chip--hint-only-mitigation-79). Subquery-duplication cleanup refiled as [#86](https://github.com/Ubeydu/imaginejobs/issues/86).

#### Implications for the V1 build

- **Schema (#28's `locations` table)**: no change needed. `area_type` is already a string column; we don't need to enum-constrain it.
- **Import script (#30)**: needs two new rules at ingest:
  1. `is_searchable = area_type IN ('locality', 'postal_town', 'sublocality_level_1', 'sublocality_level_2', 'neighborhood')` — drives the typeahead-eligible set
  2. Tier-4 contamination filter (per [issue #39](https://github.com/Ubeydu/imaginejobs/issues/39)) — drop `location_details` entries whose `country` field maps to a non-Tier-4 country before inserting into the `locations` table
- **Vue components (later issue)**:
  - Typeahead has a primary "Cities" tab + secondary "Regions" tab
  - Radius slider visibility gated on whether the picked entry's `area_type` is one of `locality/postal_town/sublocality_*/neighborhood`
  - Result-card chip uses the priority rule above

#### Cross-references

- [investigation/area_type_design_pass.md](investigation/area_type_design_pass.md) — full analyst report (the source of every recommendation above)
- [findings.md §14](findings.md#14-location-data-geo-coverage-city-distribution-and-city-filter-mechanics) — back-ported with the design decision
- [reference/data-fields.md `location_details`](reference/data-fields.md) — back-ported
- [plan.md "App build — V1 lock-in"](plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07) — added "Lyon problem" known-limitation entry
- [T11](#t11--city-counts-in-typeahead--radius--outside-berlin-handling) — T18 *refines* T11's settled "gated by `area_type='locality'`" rule (now extended to `+ postal_town + sublocality_* + neighborhood`); T11 itself does not need re-opening
- [issue #38](https://github.com/Ubeydu/imaginejobs/issues/38) — the parent tracking issue
- [issue #39](https://github.com/Ubeydu/imaginejobs/issues/39) — Tier-4 contamination follow-up

---

### T19 — Residency / work-auth / sponsorship UI affordances

**Status**: ✅ SETTLED (2026-05-12) — back-port pending. Phase 9 reconnaissance ([investigation/phase9_recon.md](investigation/phase9_recon.md)) produced the empirical evidence; this thread translates it into V1 UI shape.

**The question**: how should the V1 UI surface signals about whether a job is open to candidates applying from outside Europe — given that the empirical signal density is sparse and the data is asymmetric (positive signals come from a minority of employers, silence dominates)?

**Pre-resolution context**: Phase 9's hand-classification of 231 stratified records produced three axes of signal — `apply_gate` (1.7% non-silent), `sponsorship` (3.0%), `relocation` (8.2%) — plus an `ats_gate_suspected` boolean (45% of jobs hosted on Workday-class ATSes with near-universal work-auth intake questions). The candidate-utility question is real (a non-EU candidate genuinely needs to know "can I apply?"), but the JD-text-only evidence is **sparse and asymmetric**: most jobs are silent, and the small fraction that says something is heavily concentrated in templated boilerplate at ~8 large employers (TravelPerk, Bosch UK, HelloFresh UK, N26, PepsiCo, Raisin, BASF, Zalando). The naive product instinct — "build a 'visa-sponsoring jobs' filter" — would over-promise on incomplete data and be unfair to silent-but-friendly employers.

**Why hard filters were rejected for the positive signals**:

1. **Incomplete data → unfair to job posters**. A "show only visa-sponsoring jobs" filter would hide the ~97% of jobs whose JDs are silent on sponsorship — many of which might actually sponsor if asked. The 3% with explicit language is a subset of the friendly-employer population, not the whole.
2. **Over-promising sets candidate expectations we can't deliver**. A candidate ticking "relocation provided" filter sees ~2,250 jobs and thinks "these are the ones with relocation." But many of the silent ~20,000 also provide it; we just don't know. The filter creates a false binary that the data doesn't support.
3. **Per design-principles [§3 (trust the candidate's judgment)](design-principles.md#3-trust-the-candidates-judgment) and [§4 (don't be stricter than the source)](design-principles.md#4-dont-be-stricter-than-the-source)**, the candidate should see what the data actually says — explicit positives where present, honest silence where absent — not a forced filter that hides silent-might-be-friendly jobs.

**Why hard filters ARE acceptable for hard refusals**:

Asymmetric reasoning. When an employer explicitly says **"we won't sponsor"** (Bosch UK, HelloFresh UK — ~4 cases in sample) or **"you must currently reside in [country]"** (Accenture UK, Kion CZ, Kyndryl NL, Airbus VIE — ~3-4 cases), they're stating their own position in their own words. Hiding these jobs from a candidate without right-to-work is honoring what the JD said, not over-promising. The candidate doesn't lose opportunity; they save time. The employer isn't misrepresented; they're respected.

#### Resolution: three-tier UI treatment matching three confidence levels

**Tier 1 — Hard refusals → opt-in toggle (~5-10 jobs corpus-wide)**

For records where the JD explicitly **refuses** something (`sponsorship: no_sponsorship_stated` or `apply_gate: required_country_residency` / `required_eu_residency`, **not** ambiguity-flagged), a single power-user toggle in an expandable "More filters" section:

```
☐  Hide jobs that explicitly refuse visa sponsorship
☐  Hide jobs that require existing residency in a specific country/region
```

Default unchecked. Filter pool is tiny (~10 jobs corpus-wide), but the toggle is candidate-protective: a non-EU candidate without existing work rights saves time. Per design-principles [§4](design-principles.md#4-dont-be-stricter-than-the-source) — this honors what the source said, not what we inferred. **Ambiguity-flagged cases (e.g. `apply_gate_genuinely_ambiguous`, security-clearance JDs) are NOT included in the toggle's filter pool** — those stay visible because the JD didn't speak unambiguously.

**Tier 2 — Explicit positives → sort weight + per-card badge (~3-10% of jobs)**

For records where the JD explicitly mentions sponsorship-positive language or relocation-positive language, both surfaces work together:

1. **Sort-by option** (alongside existing relevance / recency / etc. options) — "Prioritize jobs mentioning relocation or visa sponsorship." Doesn't hide anything; just bubbles the explicit-friendly jobs higher in the listing.
2. **Per-card badges** rendered in soft-evidence language:
   - `✓ Mentions visa sponsorship`
   - `✓ Mentions relocation package`
   - (Soft phrasing matters — "mentions" is what the JD did; not "offers" which would be our inference.)

**The candidate retains full visibility**. Silent-but-might-be-friendly employers aren't penalized; they just don't get the badges. Explicit-friendly employers get attention. Per design-principles [§3](design-principles.md#3-trust-the-candidates-judgment) — surface the evidence, let the candidate decide.

**Tier 3 — Suggestive-but-uncertain → job-detail-page badge only (~45% + ambiguous cases)**

For the `ats_gate_suspected: true` records (jobs on Workday/SmartRecruiters/Greenhouse/Lever/etc., where the apply form likely asks a work-auth question) and the `apply_gate_genuinely_ambiguous` cases (TravelPerk's "from anywhere," security-clearance language, etc.), the signal is real but soft. **These badges appear ONLY on the job detail page**, not on the result cards.

Reason: 45% of jobs would carry the ATS heads-up badge — putting it on cards turns it into wallpaper and dilutes its informational value. Moving it to the detail page means the candidate sees the heads-up **at the moment it's actionable**: right before clicking Apply. Card layout stays clean; the heads-up lands when it matters.

Detail-page badge phrasing (deliberately soft):

```
ⓘ  Apply form may ask about work authorization
    (This job is hosted on Workday / SmartRecruiters / Greenhouse / ...,
    whose standard intake forms typically include a "Are you authorized to
    work in [country]?" question. The JD itself doesn't address this — you'll
    find out at the apply step.)
```

#### Per-card layout (Tier 2 only on cards)

```
┌─────────────────────────────────────────────────────────────────┐
│ Senior Backend Engineer                          Posted 3d ago  │
│ N26 · Berlin, Germany · Mid-senior                              │
│                                                                 │
│ We're hiring a Senior Backend Engineer to join our payments...  │
│                                                                 │
│ ✓ Mentions visa sponsorship    ✓ Mentions relocation package    │
└─────────────────────────────────────────────────────────────────┘
```

#### Job-detail-page additions (Tier 3 lands here)

Detail page shows the full JD plus any explicit Tier-2 badges plus the Tier-3 ATS heads-up if applicable. The "I'm about to click Apply" moment carries the most informational density.

#### Filter panel structure

```
Filters
├── Primary (always visible)
│   ├── Country
│   ├── Role category
│   ├── Language requirements
│   └── Years of experience
└── More filters [expand ▾]
    ├── Seniority
    ├── Work mode
    ├── Salary
    └── Non-EU candidate options
        ├── ☐ Hide jobs that explicitly refuse visa sponsorship
        ├── ☐ Hide jobs that require existing residency in a country
        └── Sort by: [Default ▾ | Mentions relocation/sponsorship first ▾]
```

The Tier-1 toggles + Tier-2 sort option live together under "Non-EU candidate options" — a single expandable group makes their relationship clear, and the location-out-of-primary placement honestly reflects that these are supplementary (not primary) filters.

#### What's deliberately NOT in V1

- **A "Show me visa-sponsoring jobs" hard filter.** Over-promises, unfair to silent-friendly employers, deprives candidate of opportunity.
- **Card-level ATS heads-up badge.** Would appear on ~45% of cards = wallpaper. Moved to detail page.
- **Negative badges** ("✗ Says no sponsorship" on card). Tier-1 jobs that are explicitly refusing are *hidden* if the candidate ticked the toggle; otherwise they remain visible but without a scary badge. The badge-with-checkmark format is reserved for positive signals.

#### What this gets us

- **No over-promising**. Candidate never sees a hard claim about all jobs.
- **No unfairness to job posters**. Silent JDs aren't penalized in listings; they appear with the same prominence as explicit-friendly ones.
- **Signal preserved where present**. Explicit-friendly jobs get badged + sort-prioritized; explicit-refusal jobs are hideable via opt-in toggle.
- **Heads-ups land at actionable moments**. ATS gate warning appears on the detail page, right before the Apply click.

#### Implementation notes (back-port to canonical docs pending)

- **`web/config/imagine_defaults.php`**: add a new `default_filters` block (or sub-block under "supplementary filters") for the Tier-1 toggles. Defaults: both unchecked.
- **Schema implications**: V1 needs the three Phase 9 axes (`apply_gate`, `sponsorship`, `relocation`) + the `ats_gate_suspected` boolean as derived columns. These are NOT yet populated corpus-wide — the labelled JSONL covers only the 231-row sample. **Path to corpus-wide population: hybrid heuristic+LLM extractor per [phase9_recon.md §7](investigation/phase9_recon.md#7-architecture-decision-for-the-eventual-full-corpus-extractor) — separate future-work issue, not blocking this UI design.**
- **Until the extractor lands**: V1 can ship the UI affordances with empty/null derived columns; the Tier-2 sort and Tier-1 toggles become live as soon as the extractor populates the columns. Cards/detail pages render gracefully with no badges in the meantime.
- **Tier-2 (result-card) badges shipped in FE-5** ([`Badge.vue`](../web/resources/js/components/Badge.vue), reused by `ResultCard.vue` and `ClusterCard.vue`); invisible today, comes alive on #57 land.
- **Tier-3 detail-page affordances shipped in FE-7** ([#64](https://github.com/Ubeydu/imaginejobs/issues/64), 2026-05-20): the ATS heads-up `<aside>` in `§ 01 Job` of [`JobDetail.vue`](../web/resources/js/pages/JobDetail.vue) (gated on `ats_gate_suspected === true`), the same `Badge.vue` sponsorship/relocation pair in the same section, and the conditional `What this JD says` section that renders per-axis literal `phrasings[]` quoted under soft "On visa sponsorship / On relocation support / On who can apply" labels. All gated empty-state-graceful per decision C — invisible today across every record; come alive automatically the day #57 populates the columns + adds the `phrasings` column.
- **[reference/data-fields.md](reference/data-fields.md)**: needs rows for the four new derived fields when the schema lands.

#### Source

Phase 9 reconnaissance ([investigation/phase9_recon.md](investigation/phase9_recon.md)) + chat discussion 2026-05-12 (Ubey's "this is not filtering-calibre data, more like sort-weights algorithm informing data" framing + the three-option menu of hard filter / sorting / badge that converged into the three-tier shape above).

---

### T20 — Kill-count chip on just-clicked filter

**Status**: ✅ SETTLED (2026-05-12) — no back-port (UI-only)

**What's at stake**: When the candidate clicks a filter chip, conventional apps just refresh the result list and update the total count. We have the data to do more: show the candidate, in the moment, *how much that one click eliminated*. This is the cheapest "feel alive" affordance available — one extra COUNT query, transient UI element.

**Resolution**:

- When a filter is added or modified, the just-clicked chip shows a transient annotation: *"+ Germany · –8,449 jobs"*.
- Annotation fades after ~3 seconds (or on the next filter interaction).
- When a filter is removed, mirror the affordance: *"– Germany · +8,449 jobs"* — same chip-attached fade.
- Mobile: same affordance, slightly smaller font.
- No effect on the surrounding UI (no extra panels, no banner above results). The annotation lives on the chip; everything else just refreshes normally.

**Data dependency**: the counterfactual hints engine ([FE-2 deliverable, issue #59](https://github.com/Ubeydu/imaginejobs/issues/59)) already computes per-axis deltas for the Lens-C *removal* hints. The kill-count uses the same primitive in reverse — query the result count *before* the click, then *after*, take the delta. Cost: one extra COUNT query per filter interaction.

**Why this won V1**:

- Costs effectively zero on the data side (engine already exists for counterfactuals).
- Doesn't add permanent visual weight (transient).
- Direct answer to *"why did the page just change?"* — a moment of friction conventional apps leave silent.

**Back-port targets**: none — purely UI; no canonical-doc change.

**Discussion log**:

- **Ubey (2026-05-12)**: I want my app alive. Conventional apps just refresh + update count — too few. Can we tell the user how many jobs the filter they just clicked killed? But also more — do you have ideas?
- **Claude (2026-05-12)**: Yes — cheap. The counterfactual hints engine already computes per-axis deltas; this is the same primitive applied to the user's most recent click. Goes in V1. Broader ideas brainstormed across seven lenses (A: kill-count + breakdowns; B: survivor distributions; C: counterfactual + relaxation; D: data-confidence; E: snapshot drift; F: search transparency; G: cluster substrate).
- **Ubey**: I am on board with your suggestions. Preserve them, split V1/V2.

---

### T21 — Result-header transparency line: dedup collapse + polluted exclusion

**Status**: ✅ SETTLED (2026-05-12) — no back-port (UI-only)

**What's at stake**: Imagine's portal shows a single total ("47,228 jobs") with no acknowledgement that ~41.5% are duplicate template-batched postings ([findings.md §18](findings.md#18-content-hash-deduplication)) and ~1.3% are scraping artifacts ([findings.md §11](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)). Our app filters both out by default. Without honesty, the candidate sees our "13,158 unique listings" and wonders where the other ~10k went.

**Resolution**:

A one-line transparency strip above the result list:

```
Showing 4,832 unique listings · 3,281 duplicates collapsed · 23 records hidden as scraping artifacts.
```

- Each clause renders only when the underlying count is non-zero (so a fully-clean filter slice with no dedup/pollution drops just shows *"Showing 4,832 listings"*).
- Each clause has a small `(?)` info popover explaining the mechanism (one sentence each).
- Default ON; no toggle to hide. This is a *commitment to transparency*, not an option.

**Data dependency**:

- *"X duplicates collapsed"* = count of records with `dedup_canonical_id IS NOT NULL` matching filters — the redundant cluster members that would have surfaced under Imagine's flat count.
- *"Y records hidden as scraping artifacts"* = count of records with `is_polluted = 1` matching filters.
- Both are COUNT queries against the same filter clauses, just relaxing one corpus-baseline gate at a time. Cheap.

**Why this won V1**:

- Per [design-principles.md §3](design-principles.md#3-trust-the-candidates-judgment) and [§13](design-principles.md#13-empirical-human-validated-calibration), the candidate is owed honesty about what's filtered behind the scenes.
- One line; no surface-area cost.
- Distinguishes our experience from Imagine's at zero engineering cost.

**Back-port targets**: none — purely UI; no canonical-doc change. The data substrate (`dedup_canonical_id`, `is_polluted`) is already in place per the Phase 5 + §11 work.

**Discussion log**:

- **Claude (2026-05-12)**: Brainstormed under "Lens D — Honesty about what's hidden". The dedup-collapse counter + polluted-exclusion counter together cost ~one line of UI and explain the corpus-shape difference between our view and Imagine's. We're already filtering them out at the data layer; the strip just makes the filtering legible.
- **Ubey (2026-05-12)**: I am on board with your suggestions.

---

### T22 — Tightest-binder badge on the most-narrowing filter chip

**Status**: ✅ SETTLED (2026-05-12) — no back-port (UI-only)

**What's at stake**: When a candidate stares at a small result set (*"only 47 jobs"*), the natural question is *which of my chips is the biggest narrowing?* Conventional apps make this opaque — the candidate has to remove each chip one at a time to find out. The counterfactual hints engine (FE-2 deliverable) computes this delta for every chip anyway; surfacing the largest one as a badge on its chip is one UX line on top of existing data.

**Resolution**:

- Among all active filter chips, find the chip whose removal would unlock the highest absolute count of new jobs.
- Render a small badge on that chip (exact icon and copy is FE-5's call; suggested *"📉 tightest"* placeholder).
- Only render the badge when BOTH conditions hold:
  - The "tightest" chip would unlock ≥ 25% more jobs than is currently visible (it's *meaningfully* the bottleneck, not a tie).
  - The current visible count is ≤ 200 (the badge only shows when the candidate is feeling narrow — irrelevant on broad searches).
- Tap/click the badge → opens the existing T07 counterfactual hint affordance (*"Removing X would unlock Y jobs"*); does NOT auto-remove the filter. Candidate decides.

**Data dependency**: the counterfactual hints engine (FE-2 / [issue #59](https://github.com/Ubeydu/imaginejobs/issues/59)) is already producing per-axis deltas as part of the existing hint affordance. T22 is purely a *presentation* layer: same data, different surface.

**Why this won V1**:

- Zero extra computation; the data is already paid for.
- Maps directly to the existing counterfactual hint affordance (T07 pattern).
- Helps the candidate escape narrow result sets without empty-state recovery ([T05](#t05--empty-state-recovery)) being the only path.

**Back-port targets**: none — purely UI; no canonical-doc change.

**Discussion log**:

- **Claude (2026-05-12)**: Lens C of the brainstorm. Counterfactual hints answer *"what would removing X unlock?"*; T22 just renders *which X is the biggest unlock* visually. Cheap; surfaces information the engine already computed.
- **Ubey (2026-05-12)**: I am on board with your suggestions.

---

## Settled decisions — summary

| ID | Decision (one-line) |
|---|---|
| T01 | Cluster card = canonical's listing card + 1-line variation footer + chevron expand |
| T02 | Card "Apply now" → canonical's URL; expanded rows have per-member Apply |
| T03 | No-variation real-content clusters render normally; Nagel cookie-text cluster surfaces as V1 known ugliness (T13 deferred) |
| T04 | No sort UI in V1 |
| T05 | Empty state = subscribe-to-alerts + counterfactual hints (≥10%-unlock cases) |
| T06 | Empirically validate "47k → 247" post-import; adjust headline if needed |
| T07 | Language: default `['en']` (single language); strict subset semantics on `requires_languages`; per-card "Requires: EN+DE" indicator; counterfactual hints powered by `requires_languages`; country×language banner DROPPED (redundant with hints + risked primary/requires conflation) |
| T08 | Role: top-level multi-select filter only (22 categories, no leaves); UNION-include via title-keyword match for recall (catches LLM false negatives); composite sort favors classifier-confirmed matches; honesty banner; multilingual keyword config in `web/config/role_filter_keywords.php` |
| T09 | Years: heuristic-driven hard filter (hide ONLY when JD explicitly requires more than candidate has); input label "Years of experience in your target field" + career-changer helper text; over-the-max indicator uses explicit comparison ("You stated N years; this job lists X–Y years") |
| T10 | Tech stack input = per-session typeahead over 389 canonical terms; two-way modality toggle |
| T11 | Location: typeahead with city counts + continuous radius slider (0–150 km, configurable max); live count + named-cities feedback; slider visibility gated by `area_type = 'locality'` with conservative hide-when-uncertain default; import-time audit + `location_overrides.php` for anomalies |
| T12 | Live filter-mix banner: defer to V2 |
| T13 | Pollution v2: defer to V2 (Nagel cluster surfaces in V1) |
| T14 | Industry tags: clean dup variants at import |
| T15 | Work_mode: follow Imagine's 2-bucket UX |
| T16 | Salary: filter + explicit "include without salary data" toggle defaulted ON |
| T17 | Snapshot-staleness UX: honesty ribbon ("Snapshot from YYYY-MM-DD; refreshed every N days") + recency-decay sort weight with calibrate-window TODO |
| T18 | `location_details.area_type`: primary "Cities" tab on `locality + postal_town`, secondary "Regions" tab on `admin_1/2`; radius slider gated to locality+postal_town+sublocality_*+neighborhood; result-card chip priority by `area_type`; Tier-4 contamination filter at import |
| T19 | Residency / sponsorship / relocation: sort-weights + badges, NOT hard filters. Tier 1 opt-in toggle for hard refusals (~5-10 jobs); Tier 2 sort weight + per-card "✓ Mentions visa sponsorship / relocation" badge for explicit positives (~3-10%); Tier 3 detail-page-only heads-up for suggestive cases (~45% ats_gate). Empty-derived-columns acceptable in V1 until the hybrid heuristic+LLM extractor (phase9_recon.md §7) populates |
| T20 | Kill-count chip: transient "–N jobs" annotation on just-clicked chip; ~3s fade; mirrored on removal. Free piggyback on counterfactual hints engine (FE-2) |
| T21 | Result-header transparency strip: "Showing N unique · X duplicates collapsed · Y records hidden as scraping artifacts"; clauses conditional on non-zero; (?) popovers; no hide toggle (transparency is a commitment, not an option) |
| T22 | Tightest-binder badge: rendered on the most-narrowing chip only when removal would unlock ≥25% AND current visible count ≤200; click = T07 counterfactual hint, no auto-remove. Pure presentation layer on FE-2 engine output |

**Active**: none — all 22 threads settled.

---

## Back-port pass — 2026-05-07

Settled threads landed in canonical docs. Affected files + specific changes:

### `web/config/imagine_defaults.php`

- **T07** — `default_filters.languages`: `['en','de']` → `['en']` (single-language default per workshop anecdote).
- **T09** — `filter_prominence.years_experience`: `primary` → `secondary` (only ~20% of corpus has signal; doesn't earn primary placement).

### `docs/defaults-rationale.md`

- **T07** — `default_filters.languages` block fully rewritten: new default value, set-semantics note (strict subset on `requires_languages`, NOT `primary_language`), source includes workshop anecdote + design-principles.md §3/§4.
- **T08** — Secondary-tier prominence section updated: `role_category` UNION-include logic + multilingual `role_filter_keywords.php` config noted.
- **T09** — `default_filters.years_experience` block fully rewritten: heuristic SQL semantics, input copy + career-changer helper text, symmetric upper-bound handling, explicit comparison indicator.
- **T10** — `default_filters.tech_stack` block extended: per-session typeahead + two-way modality toggle.
- **T11** — `default_filters.countries` block extended: radius slider + `area_type='locality'` rule + `location_overrides.php` config.
- **T14** — `default_filters.industry` block extended: dup-tag cleanup at import.
- **T15** — `default_filters.work_mode` block extended: 2-bucket UI overlay matching Imagine.
- **T16** — `default_filters.salary` block fully rewritten: filter + "include without salary data" toggle defaulted ON.
- **filter_prominence** sections: years_experience demoted from primary tier to secondary; primary tier rationale updated.

### `docs/v2-candy.md`

- **T12** — added item #7 "Live filter-mix banner" with the explicit primary_language vs requires_languages distinction in the copy-care note.
- **T13** — added item #8 "Polluted_v2 detection + Nagel cluster fix".

### `docs/plan.md`

- "App build — V1 lock-in" intro: added a pointer to v1-design-log.md as the source of truth for product/UX deliberation.
- **T06** — Headline-scope-reduction line annotated with empirical-validation-pending callout.

### `docs/reference/data-fields.md`

- Top-of-file cross-reference pointing to v1-design-log.md for V1 UI usage of derived fields.

### `docs/v1-design-log.md` (this doc)

- Status table updated: 16/16 settled.
- Settled summary table at the bottom captures one-line resolution per thread.
- This back-port log section.

### What did NOT change

- **Schema migration** (`web/database/migrations/2026_05_07_000001_create_listings_schema.php`, dangling on `feature/issue-28-v1-schema`): the settled decisions do NOT force a schema change. T08's UNION-include keyword config lives outside the schema (config file). T11's `area_type` is already an existing column. T13's polluted_v2 deferred to V2 means no `is_polluted_v2` column needed in V1. The dangling migration can be merged as-is when #28 reopens — verified compatible.
- **`docs/contents.md`**: already updated when v1-design-log.md was first created.

### Resume points

- **Issue #28** (V1 SQLite schema): unblocked. Migration on `feature/issue-28-v1-schema` aligns with settled decisions. Reopen, verify, merge.
- **Issue #29** (search-engine pick): unblocked. T08 UNION-include + T11 Haversine + T04 no-sort-UI together inform the substrate choice.
- **Issue #30** (JSONL → SQLite import script): blocked by #28 + #29 per original issue body. Plus needs the new config files (`role_filter_keywords.php`, `location_overrides.php`) which the import script will populate.

---

## How to update this doc

- **Adding a thread**: append a new section at the end of "Open threads", give it the next thread ID (T17, T18, …), add a row to the status table.
- **Discussion in a thread**: append entries to the Discussion log section. Each entry is dated + voiced (e.g., `**Ubey (2026-05-08)**: I'd rather…` then `**Claude**: agreed; the tradeoff…`).
- **Settling a thread**: freeze the discussion log; populate the Resolution section; flip status to SETTLED in the status table; add a one-liner to the "Settled decisions — summary" section.
- **Reopening a SETTLED thread**: don't edit the resolved Resolution section. Add a new thread (T17 etc.) that links back to the original.
- **Cross-referencing this doc**: from any other doc, link to a thread by its ID (e.g., `[T08](v1-design-log.md#t08--role-taxonomy--ship-or-kill)`). Anchor links use the lowercase-hyphenated pattern Markdown auto-generates from headings.
