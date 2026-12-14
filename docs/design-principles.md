# Design Principles

Stake in the ground. Captures the principles that guide every architectural, algorithmic, and UX decision in this project. Referenced when implementing filters, choosing tooling, designing screens, etc. When in doubt, return here.

This document is **before-the-analysis**: principles arrived at through philosophical alignment between the user and the AI agent before running the descriptive-analytics pass. It will be referenced (not contradicted) by all subsequent work.

Sister docs: [findings.md](findings.md) for evergreen factual knowledge about the data; [plan.md](plan.md) for direction and open questions; [analysis-plan.md](analysis-plan.md) for the phase-by-phase operational plan, including the §"Operating principles for upcoming phases" that govern time-boxing and stop-rules for Phase 3+.

---

## Foundational principles

These apply across every dimension of the project. Each is a short statement followed by the *why* and the kind of decision it should govern.

### 1. Threshold over binary

Real-world data is messy. Calibrated continuous thresholds beat hard rules. Binary cutoffs over-prune (false negatives) or under-prune (false positives) — and they hide the tradeoff under a deceptively confident interface.

Examples this governs: language detection (X% non-English text counts), tech-stack required-vs-mentioned (confidence score), years-of-experience extraction (range vs. point).

### 2. Agency framing in UX

Filters express the *candidate's* willingness to engage, not declarations about *the job's* properties. Wording matters: prefer **"I'm comfortable applying to jobs that expect me to know..."** over **"Filter out jobs that require..."**.

The candidate is the decision-maker. The filter is a tool that helps them allocate their attention; it isn't a perfect classifier of jobs. Two candidates with the same German skill level may want different filtering behavior, and that's fine.

### 3. Trust the candidate's judgment

Provide good information; let the candidate decide whether to apply. Don't aggressively pre-filter on their behalf. The candidate knows things we don't: their visa status, their relocation tolerance, their language comfort level, their willingness to stretch.

This also means: surface uncertainty honestly. When a signal is low-confidence ("we *think* this requires German"), say so. Don't hide ambiguity behind a clean filter chip.

### 4. Don't be stricter than the source

If HR doesn't specify a constraint, don't impose one ourselves. Default to **include** for unspecified attributes. *Absence of a constraint in the source is meaningful — the constraint isn't there.*

Examples this governs: years-of-experience filter includes jobs that don't state years; tech-stack filter includes jobs that don't list specific tech; language filter doesn't penalize bilingual jobs that don't insist on the secondary language.

### 5. Multi-signal reconciliation

When more than one source of truth exists (description text + structured enum, title + description, etc.), combine them with explicit reconciliation rules. Each source has different failure modes; using both increases robustness.

For year-of-experience extraction: combine the description-text signal with the seniority enum. For role classification: combine title with description. For language: combine primary-language detection with English-mentions-X-required keywords.

### 6. Description text wins over structured enums

When description text and a structured field (seniority, work_mode, employmentTypes, etc.) conflict, the description text usually wins. The text is hand-written by an HR person; the enum is a categorization choice that may be templated, defaulted, or simply wrong.

Concrete example: if the description says "1-2 years experience" but the seniority enum is `senior`, trust the description.

### 7. Persona-agnostic design

The app must serve **any candidate type** that Imagine's data could be useful to: software, sales, legal, HR, customer support, retail, logistics — the full surface of European job-seekers, not just one persona. Don't bake in assumptions about who the user is.

This means: don't hardcode "web-dev-only" filtering logic. Don't assume keyword vocabularies that match one industry. Build the architecture so that the *user's profile* drives filtering — not the *developer's profile*.

**Canonical implementation**: the V1 build operationalizes this principle through the **smart-defaults engine** — see [`web/config/imagine_defaults.php`](../web/config/imagine_defaults.php) for the structured defaults, and [defaults-rationale.md](defaults-rationale.md) for the transparent assumption map (why each default exists, where it came from, when to revisit). Every default carries a rationale block; no default is unexplained. The engine replaces the earlier "hardcoded profile" framing in plan.md.

### 8. Solution-oriented, not exploration-oriented

Imagine's core user is a migrant seeking visa-sponsored European employment — often from a poorer country, often with limited time and energy, looking for **outcomes** rather than **features**. They want fast narrow-down to "jobs I can actually apply to", not rich exploration of the dataset.

This is a strong design constraint. Examples it governs:

- Job-role classification should be **function-style** (Backend Engineering, Sales, Customer Support, etc.) rather than industry-style (Tech, Retail) or role-specific (Senior Backend Python Engineer). Function is what the user knows they can do; industry is exploratory; role-specific is overwhelming.
- UI should default to "show me actionable jobs" over "show me the dataset's structure".
- Filters should compose toward narrowness; the default state should not feel like a directory to browse.

### 9. Use LLMs for nuance, heuristics for clarity

Layered approach. Heuristics handle the easy 70% of cases (clear keywords, obvious patterns). Local LLM handles the ambiguous 30% (subtle distinctions like "required" vs. "mentioned in passing").

This combines the strengths of both:

- Heuristics: fast, reproducible, auditable, free.
- LLM: handles semantics, edge cases, novel vocabulary, multilingual content.

LLM choice: **local via Ollama**, not API-based. Cost zero at inference; enables exploration without budget anxiety.

### 10. Build taxonomy from data, anchored in standards

For job-role classification specifically: hybrid approach. Use **ESCO** (the EU's standard occupational taxonomy) as the seed structure. Refine within each ESCO category using bottom-up clustering from our data. Validate clusters by hand.

Pure bottom-up gives unnamed clusters without consensus meaning. Pure top-down imposes external categories that may not match what's actually in the data. Hybrid keeps both.

### 11. Relevance is the problem, dedup is downstream

Heavy presence of one company is fine *if* their jobs are relevant. The "I see 500 Postbote jobs" annoyance is downstream of the real problem: those jobs aren't relevant to the candidate. Filters fix the noise (relevance); dedup is polish on the surviving signal.

This means: don't dedupe before filtering. Let relevance filters pre-narrow. Then dedup what's left. The post-filter dedup problem is much smaller than the pre-filter one.

### 12. Surface variation honestly; don't hard-code variation axes

When a single template-driven role appears in many forms (Postbote across 200 cities), let *the data* tell us what varies (city? pay? shift? hours?), then surface that variation explicitly in the UI. Don't pre-decide that "city is the variation" or "pay is the variation".

Different role types vary along different axes. Retail varies by city. Tech varies less by city, more by stack. Surface what differs; don't bake assumptions.

### 13. Empirical, human-validated calibration

Don't pull thresholds from "industry standard" or convention. Hand-classify a sample (~30-50 examples), find the threshold that best separates them, document the choice. Spot-check every automated classification before deploying it.

Human judgment must be in the loop for any signal we'll filter on. Machine outputs are imperfect; human review catches systematic errors before they become baked into the product.

### 14. Interpret text within job context

When extracting structured signals from description text, contextualize the numbers and claims within the role being advertised — not as standalone facts.

Concrete example: "5 years of total work experience, with at least 2 years in Vue" *in a web-dev job posting* almost always means "5 years of **web-dev** experience" (not general career experience). HR shorthand: "total" within a role posting = "total *in this kind of work*". Treating "5 years" as career-years would systematically over-include jobs the candidate isn't qualified for.

### 15. Held-out validation, separated from calibration

When tuning any signal that will be measured (extraction precision, classifier accuracy, modality detection), **the validation sample must be drawn from outside the calibration sample.** Tuning + measuring on the same set is a textbook bias source: it produces inflated accuracy numbers that don't survive contact with new data.

This was the methodology lesson that Phase 3 surfaced empirically — a few-shot prompt was tuned on 30 borderline cases, then evaluated on the same 30. Calibration showed 43% leaf accuracy; a fresh 50-case acceptance test landed at 26%. The 17pp gap is the measurement of calibration-set leakage. Phase 2 v2 and Phase 4 then applied the held-out methodology correctly: 100-case validation sets drawn from records OUTSIDE the calibration/discovery samples. Both phases produced numbers that are honest baselines rather than inflated calibration artifacts.

Operationally:

1. Reserve the held-out set BEFORE building any prompt / classifier / threshold against the calibration set
2. The held-out set lives in a separate file, with provenance documented
3. Resist the urge to peek at held-out results during tuning — once you've measured against the held-out set, additional tuning IS calibration-set leakage on the held-out set itself
4. If post-validation cleanup is needed, draw a NEW second-acceptance sample for re-measurement (per [analysis-plan §3 "Phase 3c reframe"](analysis-plan.md))

This applies to every future signal: tech-stack matcher in Phase 4, dedup quality in Phase 5, any later LLM-tuning work. **The calibration sample and the validation sample are non-overlapping by construction.**

---

## Per-dimension decisions made so far

Decisions arrived at during the framework alignment, before analysis runs. Some are settled; others are deferred until pre-analysis surfaces calibration data. Marked accordingly.

### Dimension 1 — Language detection

| Decision | Status | Notes |
|---|---|---|
| Detection method | Settled | Use a real library (`langdetect` or `cld3`), not stopword heuristic |
| Threshold-based filtering | Settled | Job *requires* language X if ≥ N% of description is in X |
| Threshold value (N) | **Deferred** | Calibrate empirically against ~30 hand-classified borderline cases |
| Threshold measurement unit | **Deferred** | Chars / sentences / paragraphs — to be chosen during pre-analysis (paragraph-level is the leading hypothesis) |
| UX framing | Settled | Style 2: "I'm comfortable applying to jobs that expect me to know..." |
| UX widget | Settled | Multi-select dropdown |
| Language list source | Settled | Hybrid: EU + EEA + UK official languages ∩ what our data contains (with frequency threshold), plus a "show all languages found in data" toggle for niche speakers |

### Dimension 2 — Years of experience

| Decision | Status | Notes |
|---|---|---|
| Range interpretation | Settled | Use minimum (HR's lower bound signals openness) |
| Unspecified jobs | Settled | Include by default (don't be stricter than source — see Principle 4) |
| Multi-signal | Settled | Combine description-extracted years + seniority enum |
| Conflict resolution | Settled | Description wins (Principle 6) |
| User's own profile semantics | Settled | "≤4 years web-dev experience" = 4 years writing web code (per Principle 14: text within job context = web-dev years) |
| Years-context interpretation rule | Settled | "X years total experience" in a role posting = X years *of that role's work*, not general career years |

### Dimension 3 — Tech stack: include / exclude

| Decision | Status | Notes |
|---|---|---|
| Overall approach | Settled | Hybrid layered (Principle 9) |
| Heuristics layer | Settled | Handle clear ~70% of cases (clear required-vs-mentioned, common vocabulary) |
| LLM layer | Settled | Local LLM via Ollama for ambiguous ~30% (semantic distinction, novel vocabulary, compound expressions) |
| LLM model | **Deferred** | Choose between Llama 3.1 8B / Mistral 7B / Qwen 2.5 7B during analysis |
| Vocabulary discovery | Settled | Use LLM to surface tech terms in sample descriptions; build keyword list from output |
| Spot-check | Settled | User commits to manual validation pass on ~50 examples |
| Required-vs-mentioned strictness | **Deferred** | Calibrate empirically; default hypothesis: weak mentions ("plus", "exposure to") count as nice-to-have, not required |

### Dimension 4 — Job role / area classification

| Decision | Status | Notes |
|---|---|---|
| Granularity | Settled | **Fine, function-style** (~50+ categories: Backend Engineering, Frontend Engineering, Mobile Dev, DevOps, Data Engineering, Sales, Customer Support, Operations, Legal, HR, Logistics, Retail, Manufacturing, Healthcare, etc.) |
| Granularity rationale | Settled | Per Principle 8: solution-oriented users need actionable categories. Industry is too coarse; role-specific titles are too granular and expensive. Function-style hits the sweet spot. |
| Taxonomy approach | Settled | Hybrid: ESCO seed + bottom-up refinement (Principle 10) |
| Classification signal | **Deferred** | Choose between title-only / title+first-paragraph / title+full-description after running a pre-analysis pass; data will dictate |
| Investment level | Settled | Substantial — this is a foundational architectural decision affecting every UI filter |

### Dimension 5 — Deduplication

| Decision | Status | Notes |
|---|---|---|
| Whole approach | **Deferred** | Run pre-analysis first; patterns will emerge from data |
| Hard constraint | Settled | Per Principle 12: let the data tell us what varies; don't hard-code "city is the variation" |
| Hard constraint | Settled | Per Principle 11: dedup is downstream of relevance filtering — don't dedup before filtering |
| Hard constraint | Settled | Server-side hiding is forbidden — candidates must be able to access everything; dedup is a UI/UX concern, not a data concern |

### Dimension 6 — Long-tail outliers

| Decision | Status | Notes |
|---|---|---|
| Approach | Settled | Investigate first; default to "preserve content but sanity-check by hand" |
| No design questions for the user yet | — | — |

---

## Things this doc deliberately does NOT decide

To preempt scope creep:

- **Specific UI mockups or screen designs.** This doc is principles, not designs. Designs come later, anchored in these principles.
- **Specific database schema.** Schema follows from analysis findings, not principles.
- **Choice of search engine** (Meilisearch vs. SQLite FTS vs. custom). To be decided after analysis tells us how much custom ranking we actually need.
- **Whether the app is single-tenant or multi-tenant.** Out of scope for v1.
- **Deployment / hosting decisions.** Per [plan.md](plan.md), local-only initially.

---

## How this doc evolves

When new principles emerge during analysis or app development, append them here with a brief note about origin. When existing principles are superseded by evidence, mark them deprecated with a date and reasoning — don't delete them silently. This doc is a living record of *why* we make the architectural choices we make.
