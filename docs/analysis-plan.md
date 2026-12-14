# Descriptive Analytics Plan

The phase-by-phase plan for the descriptive analytics work on the 22.5k Tier-4 description corpus. This doc is the *operational* plan — what to do, in what order, with what success criteria, and how to know we're done. Update progress in-place as we go.

For *why* we're doing this, see [design-principles.md](design-principles.md). For *what we already know* about the data, see [findings.md](findings.md). For chronological history of work done, see [investigation/worklog.md](investigation/worklog.md).

---

## How to use this doc

- **Status table** below shows phase-level progress at a glance.
- **Per-phase sections** have concrete subtasks with `- [ ]` checkboxes; check them off as completed.
- **Open questions** per phase capture decisions deferred until calibration data exists.
- **Decision checkpoints** are explicit "stop and re-evaluate" moments — don't blow through them.
- After each session, update statuses + check off completed boxes + commit with `docs:` prefix.

---

## Status at a glance

| Phase | Status | Effort | Dependencies | Last touched |
|---|---|---|---|---|
| 0. Pre-flight setup | Done | 1–2 h (~4 h actual) | — | 2026-04-28 |
| 1. Language detection | Done | 2–4 h (~12 h actual) | Phase 0 | 2026-04-29 |
| 2. Years extraction | Done (v2 cleared at point estimate, residual cleanup in #7-followup) | 2–4 h (~18 h v1+v2+cleanup) | Phase 0 | 2026-04-30 |
| 3. Job taxonomy | Done (reframed to soft-signal — original 80% leaf-precision bar replaced after acceptance test surfaced calibration-set leakage and hardware floor for 70b) | 4–8 h (~21 h actual) | Phases 0, 4a | 2026-05-04 |
| 4. Tech stack vocabulary | Done (P 63.9% / R 63.9% / 3-bucket modality 82.1% on 100-case held-out validation; corpus extraction over all 22,503 records) | 4–8 h (~30 h actual incl. discovery+validation+matcher+corpus run) | Phase 0 | 2026-05-06 |
| 5. Dedup by content hash | Done (S1 within-org exact-hash + S2 within-org MinHash ≥0.85 on residue; 41.5% of corpus collapses, dedup view 13,158 records) | 2–4 h (~6 h actual) | Phases 1–4 | 2026-05-07 |
| 6. Outlier investigation | Not started | 1–2 h | Phase 0 | — |
| 7. Top-up to 47k listings | Not started | ~25 min crawl + analysis | none (parallelizable) | — |
| 8. Documentation roll-up | Not started | 1–2 h | Phases 1–6 | — |
| 9. Residency / work-auth / sponsorship signal recon | Not started | ~2 days hand-labelling + analysis | none (parallelizable with Phases 6–8) | — |

**Estimated total**: 18–35 hours across multiple sessions. Realistic timeline: 2–4 weeks of part-time work.

Status values: `Not started`, `In progress`, `Blocked` (with reason), `Done`, `Skipped` (with reason).

---

## Operating principles for upcoming phases

Four strategic lessons surfaced after the v2 cleanup pass (#7, #11). They sit here, ahead of the phase scaffolding, because they govern *how* every remaining phase is run — not as a retrospective on phases already shipped. Read them before opening any new phase.

- **Match engineering effort to filter coverage.** Phase 1 (language) covers 100% of jobs; Phase 2 (years) covers ~20% after extraction. Both got similar engineering hours. For each future phase, ask: *what fraction of records does this signal apply to, what's it worth at that fraction?* Time-box accordingly.
- **Set the precision bar in advance, stop when you hit it.** Calibration-driven engineering (borderline sample → pattern catalog → cleanup pass) rewards diminishing returns by design — there's always a next pattern to chase. Decide the bar **before** sampling, not after. Phase 2 cleared the 85% bar but spent extra hours getting from 78% to 87%.
- **Regex/heuristic vs LLM is a per-phase choice.** Bounded vocabulary + numeric/enum output → heuristic (Phase 2's shape). Semantic understanding required → LLM (Phase 3's shape, per design-principles §9). Default to LLM when uncertain; the cost is compute time, the saving is engineering time.
- **A small calibration sample is a fact, not a problem.** ~100 hand-labelled cases is the standard regardless of tooling. The honest response to "we only verified N out of 22k" is to surface uncertainty in the UI (design-principles §3 + §13), not to validate more cases.

---

## Phase 0 — Pre-flight setup

**Goal**: get tooling, sample views, and any quick clean-up out of the way before the substantive phases begin. No deep analysis here, just preparation.

### Subtasks

- [x] Install Ollama locally; pull a 7B-class model. **Done 2026-04-28.** Installed via `brew install ollama`, started as a launchd service via `brew services start ollama`. Pulled `llama3.1:8b` (4.9 GB, 128k context window) — chosen over 70B given hardware constraints (16 GB / M2 Pro). Sanity-prompt round-trip verified (`ollama run llama3.1:8b "..."` answered correctly). Will be used by Phase 4 (tech-vocabulary discovery) and Phase 3c (role classification ambiguous cases) per design-principles §9.
- [x] Pick a language-detection library. **Decision: `langdetect`.** Compared head-to-head with `lingua-language-detector` on 10 curated samples covering EN/DE/NL/FR/IT/ES/SV/HU + EN+FR bilingual stress case (see [investigation/lang_detect_comparison.md](investigation/lang_detect_comparison.md)), then stress-tested on 5 deliberately challenging inputs (see [investigation/lang_detect_challenging.md](investigation/lang_detect_challenging.md)). Both libraries scored 10/10 on top-prediction accuracy. langdetect won on three other axes: 4–8× faster (full-corpus projected ~6 min vs ~23 min); 5 MB vs 172 MB; and `detect_langs()` returns proportional probabilities for mixed-language documents (ATR: en:0.286, fr:0.714) — exactly the multi-language signal §1 needs. lingua's `detect_multiple_languages_of` oversegments badly on monolingual content (9–22 false segments per clean document). *(Plan originally said `cld3` and 5 samples; `pycld3` 0.22 doesn't build on Python 3.12 — `longintrepr.h` was removed from CPython public headers. Swapped to `lingua-language-detector` and raised sample size from 5 to 10 to better cover EU language diversity.)*
- [x] Quick sanity glance at the 22,503 valid per-job records: confirm parsing still works, no fresh anomalies. *(Done 2026-04-28; report at [investigation/sanity_check.md](investigation/sanity_check.md). All 22,503 records parse cleanly; 13 null-record files; 22,464 with non-empty descriptions; length distribution matches docs.)*
- [x] Identify the **294 outlier descriptions (≥120k chars, 1.3% of corpus)**. Empirical calibration ([investigation/outlier_threshold_calibration.md](investigation/outlier_threshold_calibration.md)) revealed a sharply bimodal distribution with an empty desert between ~50k and 120k chars. **Cleanup rule (documented in [findings.md §11](findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)):** flag records ≥30k as `polluted=true` and exclude from description-text analysis only — covers the 294 scraping artifacts (Infineon `<code>` blocks, Axel Springer Redux-state leaks) plus 1 BASF content-corruption case. Surgical recovery deferred per design-principles §11.
  - This subtask covers Phase 6 substantively.
- [x] Decide where derived data lives at runtime: **a new `pipeline/` Python module under the project root** (decided 2026-04-28). Keeps `research/` stdlib-only for exploration; `pipeline/` will house third-party-dep code (`langdetect`/`cld3`, Ollama HTTP client, etc.) with its own venv.

### Deliverable

- Ollama running locally with a chosen model.
- A picked language-detection library, tested.
- Sanity-check log: confirmation the corpus is still healthy (or new issues to file).
- Outlier disposition decision (notes added to findings.md if new info).

### Success criteria

- Tooling is invocable with a one-liner from the project root.
- Outliers are not blocking subsequent phases.

### Open questions for the user

- **Where should derived-data Python code live?** `research/` (mixed with exploration) or a new `pipeline/` (production-shaped)? Affects how we organize Phase 1+ work.
- **Which Ollama model size are you OK running?** 7B (faster, broader compatibility) vs. 70B (slower, higher quality, requires beefier hardware).

---

## Phase 1 — Language detection

**Goal**: validate that automatic language detection on description text supports the language filter at adequate precision.

### Subtasks

- [x] Run primary-language detection across all 22,503 valid descriptions. *Done — 22,152 detected (98.4%) in 80s; see [investigation/lang_phase1_scan.md](investigation/lang_phase1_scan.md).*
- [x] Compute distributions:
  - [x] Overall language histogram. *Done — 25 distinct primary languages; see [investigation/lang_phase1_distributions.md](investigation/lang_phase1_distributions.md).*
  - [x] Per-country (Germany jobs 88% DE / 12% EN; Spain 36% ES / 63% EN — confirmed multinational-EN regimes per findings.md §13 four-class model).
  - [x] Per-organization (top-30 mix; surfaced monoglot retail templates vs. mixed-locale MNCs).
  - [x] Cross-tab with `seniority` — **strongest signal of phase**: English share rises monotonically from 13% at internship to 91% at vice_president, with the flip between `associate` and `mid_senior`.
- [x] Hand-classify 30 borderline cases. *Done — 4-stratum sample with v2 candidate-utility rubric (`requires_languages` set), AI first-pass + user-spot-check labels in [investigation/lang_phase1_borderline.md](investigation/lang_phase1_borderline.md). Original "calibrate X% confidence threshold" sub-decision was deprecated mid-Phase-0 (per findings.md §12) — confidence is binary on this corpus; the live calibration target became the keyword-pass + paragraph-level thresholds.*
- [x] Build the mixed-signal detector. *Done — [pipeline/lang_detect.py](../pipeline/lang_detect.py), with companion [pipeline/lang_vocabulary.py](../pipeline/lang_vocabulary.py) holding 413 LANGUAGE_NAMES patterns + 266 NICE_TO_HAVE modifier patterns across 21 EU/EEA/CH/UK official languages (cross-reviewed by ChatGPT and Gemini). Validation on the 30 cases: **100% precision, 97.2% recall, 29/30 exact match** (target was ≥95% precision). Paragraph-level signal disabled in v1; see findings.md §13 detector subsection. Single FN: Case 27 (Kyndryl) where rule-3 senior-MNC inference was textually unsupported.*
- [x] Build the language list. *Done — [reference/languages.md](reference/languages.md): 19 default-visible languages (≥10 records-as-required), 8 show-all-tail (sl, et below threshold + ga/is/lt/lv/mt/rm zero-presence), 2 excluded (ru, uk mis-detections). See [investigation/lang_phase1_filter_list.md](investigation/lang_phase1_filter_list.md) for the analysis.*

### Deliverable

- Per-description language column in a working dataset (CSV / parquet / JSON-lines).
- Calibrated threshold (with hand-classified evidence behind it).
- Language list for the filter dropdown.
- New section in findings.md: "Language distribution and detection calibration".

### Success criteria

- ≥95% precision on hand-classified borderline cases at the chosen threshold.
- The mixed-signal detector improves recall on the "English description with German requirement" case meaningfully (i.e., catches cases primary-language alone misses).

### Open questions for the user

- Will surface during the analysis. Likely calibration choices: which threshold value, which measurement unit (chars / sentences / paragraphs), how to handle bilingual.
- Whether the "show all languages found in data" toggle is part of v1 or deferred.

---

## Phase 2 — Years of experience extraction

**Goal**: validate that years requirements can be extracted from description text reliably enough to drive a years filter.

### Subtasks

- [x] Build regex patterns that capture explicit years statements (`X+ years`, `minimum X`, `X-Y years`, `at least X years`, etc.). *Done — multilingual phrasebook in [pipeline/years_vocabulary.py](../pipeline/years_vocabulary.py) covering 11 languages (en/de/fr/es/it/nl/pl/cs/hu/pt/ro). Per-language: year_pattern + umbrella_nouns + sub_preps + split_connectors + required/preferred markers + internship_markers + exclude_markers (age / training-duration / company-tenure / benefits-cadence suppressors).*
- [x] Run extraction across all 22,503 valid descriptions. *Done — [pipeline/years_phase2_scan.py](../pipeline/years_phase2_scan.py) writes per-record `min/max/role_specific/lang_used/all_matches` to `pipeline/data/years_phase2/per_record_years.jsonl` (gitignored). 21,972 eligible (97.6%); 4,309 with usable signal (19.6%). See [investigation/years_phase2_scan.md](investigation/years_phase2_scan.md).*
- [x] Apply Principle 14 (interpret-text-within-job-context). *Done — bare "X years" defaults to umbrella; HR shorthand "X years total" treated as role-type years.*
- [x] Apply minimum-of-range interpretation. *Done — within a single match (e.g. "3-5 years"), `value_lo=3, value_hi=5`. Across multiple matches, **MAX** of `value_lo` is binding (per Principle 4 "don't be stricter than the source" — taking min across separate AND-stacked requirements is looser than the source).*
- [x] Multi-signal: combine description-extracted years with `seniority` enum. *Done — `seniority=internship` forces min=null at apply step (Principle 5 multi-signal reconciliation). Other seniorities kept independent — composed by AND in the future filter UI, not merged into the years signal.*
- [x] Hand-classify 30 cases for precision/recall. *Done — [investigation/years_phase2_borderline.md](investigation/years_phase2_borderline.md). Stratified 10/10/10 (explicit_single / none / multiple); diversified per-language ≤4 and per-org ≤2.*
- [x] Cross-tab: years extraction outcome × seniority enum value. *Done — included in [investigation/years_phase2_scan.md](investigation/years_phase2_scan.md). Signal density rises monotonically: entry_level 9% → mid_senior 43% → senior 59% (expected shape; soft confirmation that extracted signal correlates with HR convention).*

### Deliverable

- Per-description extracted-years column (`{min: int|null, max: int|null, role_specific: bool}`).
- Conflict-resolution table: how each (description-says, enum-says) pair resolves.
- New section in findings.md: "Years-of-experience extraction calibration".

### Success criteria

- ≥85% extraction precision on hand-classified cases.
- ≥60% recall on jobs that *do* state years (we already know ~62% of descriptions mention years per the 50-description sample; should hold on 22.5k).

### Open questions for the user

- ~~Whether internships should count as "experience"~~ — **resolved**: do not count. Implemented as `seniority=internship` → force min=null at apply step.
- ~~For ambiguous text like "X years experience including Y in Z", which number wins?~~ — **resolved**: take MAX across all required matches. Multi-statement JDs are AND-stacked requirements; the binding floor is the highest stated bar. (Original working hypothesis "smaller wins" was wrong — would have been looser than the source. Reframed during borderline labelling; see findings.md §15.)

### Phase 2 closing notes

- **Detector is production-shaped**: zero LLM calls at runtime, ~3,000 rec/sec on M2 Pro for full-pipeline extraction (rendering + regex + classification + aggregation across 11 languages).
- **v1 validation (30 cases, [investigation/years_phase2_borderline.md](investigation/years_phase2_borderline.md))**: 28/30 exact match, 88.9% precision (n=18), 94.1% recall (n=17). Both targets cleared *on paper*, but the 18-extraction precision sample was small enough that one disagreement moved the headline by ~5.5 points.
- **v2 calibration (100 cases, [investigation/years_phase2_borderline_v2.md](investigation/years_phase2_borderline_v2.md))** — issue #8 — widened the net to 12 EN + 88 non-EN with machine-translation labelling support. Headline: **76/100 exact (95% CI: 66.8–83.3%); precision 66.7% (95% CI: 54.4–77.1%, n=63 non-null extractions); recall 80.8% (95% CI: 68.1–89.2%, n=52 non-null labels)**. Recall holds well above the 60% target; **precision is below the 85% target with the CI upper bound (77.1%) still under the bar** — failure modes are systematic, not sampling noise.
- **24 v2 disagreements grouped into a 16-pattern catalog** (P1–P16), captured in findings.md §15 "v2 pattern catalog". Dominant pattern was P14 (multilingual company-tenure boast) with 7 instances template-amplified across E.ON Czech and Bosch Hungary recruitment templates.
- **Cleanup pass on `feature/phase-2-cleanup` (PR for #7)** shipped four increments — P11 upper-bound semantics, P14 multilingual exclude_markers (CS+HU), modality classifier refactor (subsumes P5+P10+P16), then P2/P13/title-override. Cumulative deltas: **76/100 → 89/100 exact; precision 66.7% → 87.0% (≥85% target cleared at point estimate); recall 80.8% → 92.2%**. Per-pattern shipped/deferred status in findings.md §15 "Cleanup status".
- **11 v2 disagreements remain post-cleanup**: 4 actionable recall-side patches (P6, P8, P9, plus a CS sentence-scope refinement for Case 82) and 7 unannotated NL/PL multi-match cases (Cases 63–69) needing user-time triage. Tracked in the #7 follow-up issue. Phase 2 is "Done at point estimate"; full graduation to "v2-cleared at lower CI bound" awaits the recall pass.

---

## Phase 3 — Job taxonomy / role classification

**The biggest phase.** Build a function-style category system from data + ESCO seed, then classify the 22.5k corpus.

**Stop-rule (original):** 12-hour time-box OR ≥80% spot-check precision (per Phase 3c success criteria, n=50 random classifications), whichever comes first. If 12h elapses without clearing 80%, stop and reframe scope — do **not** continue calibrating.

**Stop-rule outcome:** the 50-case acceptance test (2026-05-04) returned **26% leaf / 44% top-level precision** — the original bar didn't clear, the planned escape valve (`llama3.1:70b`) crashed on 16 GB RAM, and cumulative phase time (~21 h) was past the 12h reframe trigger. **The phase reframed to a soft-signal deliverable** rather than continuing to tune. See "Phase 3c reframe" below for the full reasoning.

### Subtasks

#### 3a. Reconnaissance (title-only clustering) — DONE

- [x] Strip vocabulary (`pipeline/role_vocabulary.py`) for internship + seniority + gender markers, with post-strip cleanup for asterisks + leading prepositions; ~800 stripping-artifact titles recovered after iteration. *See [investigation/role_phase3_strip.md](investigation/role_phase3_strip.md).*
- [x] Embed all 23,653 stripped titles. Bake-off picked `BAAI/bge-m3` over `paraphrase-multilingual-MiniLM-L12-v2` based on cluster-content quality (cleaner cross-language function families). *See [investigation/role_phase3_bakeoff.md](investigation/role_phase3_bakeoff.md), [role_phase3_bakeoff_ksweep.md](investigation/role_phase3_bakeoff_ksweep.md), [role_phase3_embed.md](investigation/role_phase3_embed.md).*
- [x] Cluster at k=20/50/100 (k-means) + HDBSCAN(min_cluster_size=30). HDBSCAN's 76.5% noise rate revealed the corpus structure: a few dozen mega-templates concentrated in ~24% of records, with the remaining 76% genuinely diverse. *See [investigation/role_phase3_cluster.md](investigation/role_phase3_cluster.md).*
- [x] Per-cluster English labels via local Ollama `llama3.1:8b` for non-multilingual review.
- [x] Claude pre-pass review of all 100 k=100 clusters + top-30 HDBSCAN: per-cluster verdict (keep / template / messy / title-shape), draft 19-category taxonomy, 4 structural decisions. *See [investigation/role_phase3_cluster_review.md](investigation/role_phase3_cluster_review.md).*
- [x] ESCO/ISCO-08 light pass — confirmed the data-driven draft and added 3 more top-levels (Healthcare, Creative/Media/Content, Security/Protective; Cleaning + Security merged into Facilities & Security per user). *See [investigation/role_phase3_esco_compare.md](investigation/role_phase3_esco_compare.md).*

#### 3b. Define the taxonomy — DONE

- [x] 22 top-level categories × 82 leaves + 1 "Other" catch-all = 83 total leaves. Within the 50–80 soft target. *See [reference/job-taxonomy.md](reference/job-taxonomy.md).*
- [x] Per-leaf one-line definitions + 2–3 anchor titles from the corpus (real strip outputs, double as Phase 3c few-shot examples).
- [x] 4 conflict-resolution rules baked into the taxonomy doc front matter (apprenticeship-by-target-function, ignore title-shape suffixes, description-text-wins, software-stack-lives-in-tech-filter-not-here).

#### 3c. Apply at scale — DONE (reframed)

- [x] **Step 1:** heuristic title-keyword classifier (`pipeline/role_phase3_classify_heuristic.py` + `role_phase3_keywords.py`). Strict-to-medium aggression. **43.3% confidently assigned at near-100% precision** (10,251 / 23,656 titles). Remaining 56.7% kicked to LLM. *See [investigation/role_phase3_classify_heuristic.md](investigation/role_phase3_classify_heuristic.md).*
- [x] **Step 2:** signal-source calibration. 200-title × 3-condition (title_only / +1k chars / +5k chars) Ollama `llama3.1:8b` pass scored against 30 Claude-curated hand-labels. **Leaf-accuracy 23.3% / 36.7% / 40.0%** — far below 80% target. *See [investigation/role_phase3_signal_compare.md](investigation/role_phase3_signal_compare.md).*
- [x] **Step 3:** A+B follow-up. **A** (few-shot prompt with 5 worked examples covering in-store retail / body shop / firefighter / production-supervisor-vs-engineering / apprenticeship-by-target-function) lifted title_only leaf-accuracy on the calibration set from 23.3% → **43.3%** and top-level from 43.3% → **56.7%**. **B** (`llama3.1:70b`) crashed on first call: 42 GB Q4 model on 16 GB unified memory, runner OOM-killed. **B infeasible on this hardware floor.** Production condition picked: `title_only` (cheapest of A2's tied-best conditions; ~1.3s/call; ~5 hr for the full 13.4k LLM-eligible pile). *See updated [investigation/role_phase3_signal_compare.md](investigation/role_phase3_signal_compare.md).*
- [x] **Step 4:** acceptance test. 50 freshly-sampled ambiguous titles (excluding the 200-case calibration set) classified `title_only` on 8b + A2 prompt; Claude-curated labels with user spot-check on 15 (all confirmed). **26% leaf / 44% top-level — well below the original 80% / 60% bars.** Per-leaf bar (≥60%) cleared on only 7 of 33 expected leaves. *See [investigation/role_phase3_acceptance_50.md](investigation/role_phase3_acceptance_50.md).*
- [x] **Step 5:** reframe. Original bars were set assuming role would be a *hard binary filter*. Reframed to **soft-signal deliverable** — see "Phase 3c reframe" below. Phase 3 declared done at the reframed deliverable. Full-corpus LLM run (the only outstanding execution step needed to populate `role_category` data for all 23,656 records) handled when convenient; further tuning deliberately *not* scheduled.

##### Phase 3c — what we actually delivered

A two-layer pipeline producing per-job `role_category` with explicit confidence:

- `confidence: "high"` — 43.3% of corpus, near-100% precision (heuristic title-keyword match).
- `confidence: "low"` — 56.7% of corpus, ~26% leaf / ~44% top-level precision (LLM call: `llama3.1:8b` + few-shot prompt with 5 worked examples + `num_ctx=8192` + `num_predict=200`).

The taxonomy ([reference/job-taxonomy.md](reference/job-taxonomy.md)) is final: 22 top-level categories, 82 leaves, 1 OTHER catch-all. The Phase 3c artifact is the *layered classifier* + the explicit confidence field, not a high-precision binary classifier.

##### Phase 3c reframe — from hard filter to soft signal

The 80% leaf-precision bar implicitly assumed the seeker would use role as a *hard binary filter* that hides jobs. After the acceptance test failed that bar, we re-examined the bar against the actual UX:

- **Role is NOT a primary filter.** By the time a seeker reaches it, the corpus is already cut by language (Phase 1, 100% precision), country (API, 100%), seniority (API enum, 90% populated), years (Phase 2, 87% precision), salary (API). Role operates on ~500–2,000 jobs already narrowed by reliable filters.
- **At 26% leaf / 44% top-level, role is still 6–10× better than random** across 83 leaves and 22 top-levels. Useful for *sorting* and *multi-select narrowing*, just not for *hiding*.
- **Hiding jobs at this confidence violates [design-principles.md §3](design-principles.md#3-trust-the-candidates-judgment) (trust the candidate's judgment) and [§4](design-principles.md#4-dont-be-stricter-than-the-source) (don't be stricter than the source).**

**Reframed deliverable**: per-job `role_category = {top_level, leaf, path, confidence}` ([reference/data-fields.md](reference/data-fields.md)) where downstream UI uses it as:

1. **Tag on each card** with confidence indicator ("Backend Engineering" vs. "Backend?")
2. **Multi-select filter** (`[Software, Data]` or `[Sales, Customer Service]`) — within-family LLM confusion (1.6 vs 1.5; 4.2 vs 4.3; 14.1 vs 14.2) doesn't hurt
3. **Sort key** for ranking jobs by relevance to a stated profile, not as a binary cut

**Calibration-set leakage finding (worth flagging permanently).** The 30-case calibration suggested 43% leaf accuracy; the 50-case acceptance landed at 26%. The few-shot prompt was effectively trained on 30 of the 200, then evaluated on the same 200 — and the 30 were specifically picked as borderline. The fresh 50 surfaced failure modes the prompt was never tuned for (3.x industrial-engineering routinely mis-classified as 1.x software; no clean leaf for industrial-equipment maintenance technicians; Auto1/Tasador shape; HR-side controlling vs Finance-side). A fairer pre-acceptance metric would have used a held-out validation set; we used the same 30 for tuning + measurement. Captured in [findings.md §16](findings.md#16-job-role-taxonomy-and-classification) as a methodology lesson.

##### Outstanding execution (not tuning)

- **Full-corpus LLM run.** ~13,400 ambiguous titles × ~1.3s/call ≈ 5 hr wall-time on 8b + A2 prompt. Produces the final per-job `role_category` data; right now the classifier exists as code but has only run on the 200 calibration + 50 acceptance sample titles. Pure compute, no decisions, no further tuning. Run when convenient (probably as part of integrating Phase 3 output into the eventual app data layer, not as a standalone pre-Phase-4 task).

##### Deliberately NOT scheduled (would be more tuning, against the lock-in agreement)

The failure-mode catalog in [findings.md §16](findings.md#16-job-role-taxonomy-and-classification) lists 8 systematic LLM error patterns surfaced during the acceptance test. Two natural responses (heuristic-expansion regex patches; mid-size model retry on `qwen2.5:14b`) were considered and **deliberately declined** at phase close — the decision was to ship what we have as a soft-signal deliverable, not to keep tuning. The catalog stays in findings.md as future-reference knowledge if anyone later wants to revisit, but neither is on the schedule.

### Deliverable

- [reference/job-taxonomy.md](reference/job-taxonomy.md): the canonical taxonomy (22 / 82 / OTHER). **Done.**
- Per-job `role_category = {top_level, leaf, path, confidence}` field, calibrated and shaped. **Done** (calibrated; full-corpus run is a separate one-shot compute step — see "Outstanding execution" above).
- Precision report at [findings.md §16](findings.md#16-job-role-taxonomy-and-classification) and [investigation/role_phase3_acceptance_50.md](investigation/role_phase3_acceptance_50.md). **Done.**

### Success criteria — REFRAMED

Original criteria (≥80% leaf precision, no leaf <60%, >90% real-category coverage) were predicated on hard-binary use. **Replaced** with the soft-signal criteria:

- **Heuristic layer ≥40% coverage at near-100% precision.** ✅ Met (43.3%).
- **LLM layer adds value beyond random** across 83 leaves and 22 top-levels. ✅ Met (26% / 44% vs 1.2% / 4.5% random).
- **Per-job output exposes confidence** so downstream UI can tier behavior. ✅ Met (`{confidence: "high" | "low"}`).
- **Failure modes catalogued** so the knowledge survives if anyone later revisits. ✅ Met (findings.md §16). Note: cataloguing was the goal; acting on the catalog (heuristic expansion / mid-size LLM retry) was deliberately declined at phase close.

### Open questions for the user

- ~~Initial taxonomy review. Is the proposed leaf list capturing real work types, or is something missing / over-split?~~ **Resolved during 3b draft review (2026-05-03)**: 22 top-level / 82 leaves / OTHER, with 4 conflict-resolution rules. Resolved questions documented in [reference/job-taxonomy.md](reference/job-taxonomy.md) "Resolved during 3b draft review".
- ~~How to surface "ambiguous" jobs in UI: as "other" silently, or as "uncategorized" explicitly?~~ **Resolved by reframe**: the UI surfaces ALL jobs with a role tag + confidence indicator. `OTHER` is a real leaf (catch-all) shown as such; `confidence: "low"` is rendered with explicit uncertainty (e.g. "Backend?" instead of "Backend"). No silent hiding.

---

## Phase 4 — Tech stack vocabulary

**Goal**: support the include / exclude tech-stack filters via description text. Mostly tech-oriented but works for any domain (legal, sales tooling, etc. once we generalize).

### Subtasks

#### 4a. Vocabulary discovery (LLM-assisted, sample-based)

- [ ] Sample 500 software-category descriptions (per Phase 3's classification).
- [ ] Run Ollama with a structured-extraction prompt: "extract tech-stack mentions, classified as required vs. nice-to-have".
- [ ] Aggregate the LLM output → master vocabulary list (deduplicated, normalized).
- [ ] Compare to our existing keyword list (in `analyze_descriptions.py`); identify gaps.

#### 4b. Heuristic layer (apply at scale)

- [ ] Build keyword matcher with the discovered vocabulary.
- [ ] For each description, output: `{required: [...], mentioned: [...], confidence: float}`.
- [ ] Confidence rules: "required" if appears in a context like "must have", "X+ years with"; "mentioned" otherwise.

#### 4c. LLM layer (ambiguous cases)

- [ ] Identify low-confidence matches (e.g., a tech word appears once with no clear context).
- [ ] Send those descriptions through Ollama for nuanced classification.
- [ ] Merge results into the heuristic output.

#### 4d. Validation

- [ ] Spot-check 30 examples spanning include / exclude / ambiguous edge cases.
- [ ] Verify the user's specific filters work: "must have Laravel" includes the right jobs; "no React" excludes the right jobs.

### Deliverable

- Per-job `detected_tech_stack` column with required + nice-to-have lists.
- Tech vocabulary documented in `docs/reference/tech-vocabulary.md` (new).
- New findings.md section: "Tech stack extraction calibration".

### Success criteria

- ≥80% precision on hand-classified cases (required vs. mentioned).
- The user's own filter (`Laravel/Vue/AWS in`, `React/Angular/Java/.NET/C# out`) returns a sensible result when applied.

### Open questions for the user

- How strict on the "required" interpretation? Per design-principles, "Laravel is a plus" doesn't satisfy must-have.
- Whether to extract framework versions (e.g., "Vue 3" vs. "Vue 2") or just the framework name.

---

## Phase 5 — Dedup by content hash

**Goal**: collapse genuinely-similar listings while preserving variation that matters. Per design-principles §11–12: relevance > volume; let data tell us what varies.

### Subtasks

- [x] Analysis pass scope: full 22.5k corpus (the eventual UI applies dedup post-filter, but the per-record `dedup_canonical_id` signal has to exist for every record so the UI can apply it).
- [x] Strategy 1: full content hash after stripping URLs / dates / salary / 3,657 location-dictionary terms / numeric tokens. Within-org clustering. **1,389 clusters, 7,382 records, largest 259**.
- [x] Strategy 2: MinHash + LSH on the S1 residue at threshold 0.85 (calibrated by spot-check). Within-org. **886 clusters, 4,238 records, largest 257**.
- [x] Per-cluster variation drill-down — `pipeline/dedup_phase5_variation.py` learns what fields vary (city dominant at 63.1%, title 33.4%, country 31.1%, 19.5% pure byte-duplicates).
- [x] Cross-org side report: 4 cross-org groups, 8 records, all Allianz/simplesurance corporate-family — clean.
- [x] UI recommendation note in [findings.md §18](findings.md#18-content-hash-deduplication).

### Deliverable — shipped

- Per-record `dedup_canonical_id` populated for all 22,503 records in `pipeline/data/phase5/per_record_dedup_final.jsonl` (gitignored, regenerable). Co-fields: `cluster_strategy` (`s1` / `s2_t085` / null), `cluster_size`, `is_canonical`. See [reference/data-fields.md](reference/data-fields.md).
- 41.5% of corpus collapses (9,345 records) → deduplicated corpus is **13,158 unique entries** (canonicals + singletons + skipped).
- Investigation reports: [phase5_strategy1_hash.md](investigation/phase5_strategy1_hash.md), [phase5_strategy1_clusters.md](investigation/phase5_strategy1_clusters.md), [phase5_strategy1_variation.md](investigation/phase5_strategy1_variation.md), [phase5_strategy2_minhash.md](investigation/phase5_strategy2_minhash.md), [phase5_final.md](investigation/phase5_final.md).

### Success criteria

- [x] Clusters identified are actually duplicates: spot-checked at threshold 0.85/0.90/0.95; SequenceMatcher 0.976–0.997 on sampled pairs; only diffs are city/zip/route variations within single templates.
- [x] Variation across cluster members captured: per-cluster axis tally + drill-down report.

### Notable findings

- **Nagel Logistik 259-cluster = data-quality issue**: every record's description field captured the LinkedIn-Apply consent panel instead of the JD body. Same failure mode as the Bertelsmann-stub pattern in [findings.md §9](findings.md#9-data-quality-issues), but at much larger scale. Length-based pollution check (§11) doesn't catch them. Tracked as a future "polluted_v2" content-pattern detection.
- **Deutsche Post Postbote bulk surfaced via S2**: S1 caught only 26% of the org's 5,003 records (text varies too much from city to city); S2 MinHash caught a substantial additional slice via near-duplicate matching at ≥85% Jaccard.

---

## Phase 6 — Outlier investigation

**Goal**: understand the ~225 descriptions in the 140k+ char range. Decide on cleanup.

(May fold into Phase 0 if quick.)

### Subtasks

- [ ] Sample top 10 outliers by length.
- [ ] For each: examine the HTML. What's making it long? Embedded SVGs? Image data URLs? Genuinely long text? Boilerplate appendix?
- [ ] Classify into types (HTML pollution / real content / mixed).
- [ ] Decide cleanup rule per type: truncate / strip / preserve.
- [ ] Apply rule across the full corpus during Phase 7's documentation pass.

### Deliverable

- Outlier classification (a section in findings.md).
- Cleanup rule applied (or scheduled to apply during ingestion).

---

## Phase 7 — Top-up to all 47k listings

**Standalone, parallelizable. Optional but cheap.**

**Goal**: have all 47k listings ingested for the demo "47k → 30" narrative.

### Subtasks

- [ ] Crawl listings (only) for non-Tier-4 jobs. Modify `filtered_crawl.py` to either (a) take an arbitrary country list or (b) drop the filter entirely.
- [ ] Save to `research/all_listings/` (new dir).
- [ ] Verify total count ≈ 47,228 (whatever the current API total is).
- [ ] Document in findings.md: full board listings now ingested.

### Deliverable

- ~47k listings on disk (Tier-4 in `research/filtered_crawl/listing_pages/`, non-Tier-4 in `research/all_listings/`).

### Note

- Per findings.md §10: do NOT crawl per-job HTML for non-Tier-4 jobs. Listings only.

---

## Phase 8 — Documentation roll-up

**Goal**: consolidate every finding from Phases 1–6 into the canonical docs.

### Subtasks

- [ ] Update findings.md with new sections (one per phase).
- [ ] Update data-fields.md: derived columns now have real shapes (replace "TBD" entries).
- [ ] Update worklog.md with phase-by-phase summary.
- [ ] Update plan.md: cross out resolved items in "Open questions" section.
- [ ] If any new design principles emerged, append them to design-principles.md.
- [ ] Verify all cross-tree links still work.

### Deliverable

- A consistent docs state where every reference to a derived column has a defined shape and findings cite real numbers.

---

## Phase 9 — Residency / work-auth / sponsorship signal recon

**Goal**: hand-classify a stratified sample of JDs to surface whether (and where) the corpus encodes signals about (a) apply-from-abroad acceptability, (b) visa/work-authorization sponsorship, (c) relocation support — the three candidate-utility axes a migrant-from-outside-EU faces before the job-location filter is even meaningful.

**Origin**: falls out of the #50 discussion. The shape of the question shifted there from "which jobs require EU residency?" (single axis, slicer-on-`work_mode`) to three distinct axes across the full corpus with no pre-narrowing — because the most interesting question lives in the on-site 23.3k slice (which European employers will entertain a candidate applying from outside Europe), not the 193-record remote slice.

### Subtasks

- [ ] Stratified sample: 6 strata × 40 records = ~240 cases total. Strata: (1) remote, (2) on-site senior+ English-primary-lang Workday/SmartRecruiters host, (3) on-site senior+ local-language primary, (4) on-site mid-senior+ LinkedIn / direct-careers host, (5) on-site junior/internship template retail/logistics, (6) random control.
- [ ] Per-case rubric tagging: `apply_gate ∈ {required_eu_residency, required_country_residency, none_stated, open_to_anywhere}`; `sponsorship ∈ {sponsoring_stated, no_sponsorship_stated, none_stated}`; `relocation ∈ {provided, not_provided, none_stated}`; quoted phrasings (literal strings, builds the keyword vocabulary); `phrasing_lang` (ISO 639-1); `ats_gate_suspected` (bool).
- [ ] Cross-reference `organization.name` against external sponsor registries: Germany Bundesagentur für Arbeit / "Make it in Germany" Blue Card sponsor list; UK Home Office Skilled Worker / Tier-2 sponsor register; other Tier-4 country registries as available.
- [ ] Per-stratum signal-density report; multilingual phrasing catalog; ATS-gate-suspected counts.
- [ ] Architecture decision (keyword pass / hybrid heuristic+LLM / full LLM) made **after** the 240 cases are labelled, not before.

### Deliverable

- `pipeline/data/phase9/` per-record tag JSONL across the 240 stratified cases.
- `docs/investigation/phase9_recon.md` — per-stratum signal density, phrasing catalog, multilingual coverage, sponsor-registry cross-reference notes.
- Architecture pick for the future full-corpus extractor (or a justified "signal too sparse to extract, drop" call).

### Success criteria

- Honest answer to "does this signal exist at scale in the corpus?" with hand-validated evidence behind it.
- Phrasing catalog rich enough that whichever architecture wins, the keyword/LLM pass starts with corpus-derived vocabulary rather than invented-in-a-vacuum guesses.
- Sponsor-registry cross-reference produces a known-truth comparison set that sharpens the JD-text interpretation.

### Known limitation flagged upfront

- The ATS intake-form gate (Workday's "Are you authorized to work in [country]?" question) is invisible to us — we only see JD text, not the intake forms behind the apply link. JDs silent on residency/sponsorship may still gate at the form. Per design-principles §4, silence defaults to "no constraint stated" in our extracted signal; the UI should surface this asymmetry honestly per §13.

### Out of scope for Phase 9

- Building the full-corpus extractor itself. Phase 9 is recon → decision → vocabulary; the build is downstream.
- V1 build (#42 chain) — Phase 9 is post-V1 data work that may surface candidate-utility filters for a future filter pass.

---

## Decision checkpoints

Explicit "stop and re-evaluate" moments. Don't roll past these without acknowledging.

1. **End of Phase 0**: confirm tooling works, decide where derived-data Python code lives. Without this, every later phase is rougher.
2. **End of Phase 3a (clustering reconnaissance)**: review the natural taxonomy *before* committing to ESCO integration. The data may suggest a different structure than expected.
3. **End of Phase 4a (vocabulary discovery)**: review the LLM-discovered vocabulary. Does it match the user's stack and exclusions? If gaps, refine prompt before scaling to 22.5k.
4. **Mid-Phase 5**: examine the first dedup clusters. Do they look like real duplicates? Adjust strategy if not.
5. **Before Phase 7 (top-up)**: decide if the demo narrative actually requires all 47k listings, or if we can defer to "if Imagine pitch happens".

---

## Out of scope for this analytics phase

- Implementing UI screens for filters. That's app-build work, downstream of this.
- Database schema design. Comes after analysis tells us what shapes exist.
- Search engine choice (Meilisearch vs. SQLite FTS vs. custom). Decided after analysis informs ranking needs.
- Real-time data refresh / scheduled jobs. v1 is snapshot-based per [plan.md](plan.md).

---

## Parking lot (deferred questions)

Things we'll decide later but want to remember:

- Whether to fetch the ~1,140 Tier-4 `has_description=False` per-job HTML for richer metadata (`jobFunctions`, `expiresAt`, etc.).
- Whether to crawl non-Tier-4 per-job HTML in any future "expand the app to other geographies" scenario.
- Whether to maintain the keyword-bug fix in `analyze_descriptions.py` (`Go(?:lang)?` false positives).
- Whether to expose `organization.stage` as a filter in our UI (it's filterable via API but Imagine doesn't expose it).

---

## Working principles for this plan

- **Each phase ends with a docs update.** Findings live in `docs/findings.md`; not in private notes.
- **Spot-check before deploying any signal**, per design-principles §13.
- **Pause at decision checkpoints**, even when momentum is good.
- **Update this plan as it evolves.** If a phase splits, add subphases. If a phase becomes obviously unneeded, mark Skipped with reasoning.
- **One commit per logical change**, with `docs:` or `feat:` etc. prefix.
