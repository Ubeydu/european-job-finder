# Phase 6 — composite scorer calibration results

> **Status**: hand-curated by Claude, generated 2026-05-21. Closes Increment 10 of [issue #85](https://github.com/Ubeydu/imaginejobs/issues/85).
>
> **Sister docs**: [scorer_phase6_briefing.md](scorer_phase6_briefing.md) (methodology + labelling rubric); [findings.md §22](../findings.md#22-composite-scorer-calibration) (canonical narrative); [search-architecture.md §5](../search-architecture.md) (component inventory); [defaults-rationale.md `sort_weights`](../defaults-rationale.md#sort_weights--composite-ranking-weights) (per-weight reasoning).

This report documents the post-#30 weight-vector calibration of `App\Imagine\Search\CompositeScorer`. Two pre-calibration defect fixes and one architectural change shipped first (Increment 2); then a Phase-style labelled-set tuning loop ran on a 10-query calibration set; finally a one-shot held-out measurement on a 5-query sealed set confirmed the result generalized.

---

## 1. Pre-calibration defect fixes

Two scoring defects were found and fixed in Increment 2 of #85 before any calibration began. Both were exposed by an investigative probe on the named must-pass query `Strategic Technology Lead`, where the target listing landed at **rank 50 of 614 total matches**:

### 1a — Recency input switched from `created_at` to `description_last_updated_at` (DLU)

`description_last_updated_at` captures the most recent moment Getro decided the listing had changed enough to be re-stamped — whether that change came from the employer editing the JD or from Getro's internal pipeline re-keying the record. For most records (75% with sub-day delta) DLU is essentially the same as `created_at`; for the long-tail of evergreen listings (4-year-old "always-hiring" placeholders whose JD was actually updated within months) DLU gives appropriate freshness credit.

Empirical analysis on the active 13,281-record corpus surfaced a mixed signature for DLU (Phase 6 / #85 Increment 1b):

- Median delta `dlu - created_at` ≈ 7.7 hours (suggests system-side refresh dominates)
- 90th percentile delta ≈ 4 days, max ≈ 3.8 years (real editorial action visible in tail)
- 12 listings sharing the exact-second DLU timestamp `2026-04-28 14:18:51` (batch processing signature)
- Per-org variation 0.3–9.4 mean delta days across top-10 orgs (employer behavior visible)
- Hour-of-day peak at 14:00–15:00 UTC (business-hours editorial activity)

Mixed-source signal, but **strictly less wrong than `created_at`** for the candidate's "is this opportunity still live" question. Switched in [`CompositeScorer::componentRecency`](../../web/app/Imagine/Search/CompositeScorer.php), [`SearchService::computeRecencyAnchor`](../../web/app/Imagine/Search/SearchService.php), and the relevant Pest fixtures. Decision rationale recorded in [defaults-rationale.md `recency` block](../defaults-rationale.md#recency-placeholder-04).

### 1b — Freetext normalization un-inverted

Original code in [`CompositeScorer::componentFreetext`](../../web/app/Imagine/Search/CompositeScorer.php):

```php
$normalized = 1.0 / (1.0 + abs($raw));
```

SQLite FTS5 BM25 returns *negative* scores; more-negative = stronger match. Under `1/(1+|raw|)`, a strong match (`bm25 = -15`) gets `0.0625` and a weak match (`bm25 = -2`) gets `0.333`. **The signal was inverted** — stronger title matches scored *lower* on the freetext component.

Direct FTS bm25 probe for `Strategic Technology Lead` confirmed: target listing 77693833 had the most-negative bm25 in the result set (−10.881) but the PHP normalization mapped it to `0.0625`, well below the FTS-weak matches at ~0.30. Combined with the ~1.15 baseline from uniform components at default state, the inverted freetext dropped the target to composite rank 50.

Fixed to the minimum-change un-inverter:

```php
$normalized = 1.0 - 1.0 / (1.0 + abs($raw));
```

After this single change (still with original weights), the target moved from rank 50 → rank 13. The Phase 6 calibration that follows is calibrating the *weight vector* on top of the corrected normalization. The curve shape itself (whether `1 - 1/(1+|x|)` is optimal, vs. steeper / log / linear) is a future calibration question (see §6 below).

### 1c — Recency window made dynamic / percentile-derived

The hardcoded `30 * 86_400` second window was replaced with a per-request computation: the window equals the time gap between the corpus's max-DLU anchor and the Nth-percentile-aged listing's DLU. Default `N = 50` (median-age decay: a job aged at the corpus median gets `exp(-1) ≈ 0.37`). Self-heals across all future `bin/refresh.sh` cycles without manual recalibration. Implementation: [`SearchService::computeRecencyParams`](../../web/app/Imagine/Search/SearchService.php). Migration [`2026_05_20_131241_add_description_last_updated_at_index_to_listings.php`](../../web/database/migrations/2026_05_20_131241_add_description_last_updated_at_index_to_listings.php) adds an index on DLU to keep the percentile SQL fast.

---

## 2. Methodology

Mirrors Phases 1–5 + Phase 9 (design-principles §13 + §15):

1. **Assembled a stratified calibration set** — 40 queries / 8 strata via [`scorer_phase6_sample.py`](../../pipeline/scorer_phase6_sample.py) at `--seed 42`. Sample later reduced to 10 queries (one per stratum + 2 extras) due to labelling-time constraints; this is explicit in the briefing.
2. **Hand-labelled the calibration set** — 10 queries via Excel-friendly .xlsx files on Desktop, binary relevance (y / blank). 9 hand-labelled + 1 stratum-H using heuristic top-by-recency seed.
3. **Drew a separately-sampled held-out set** — 5 queries (one each across strata B/C/D/E/F) at `--seed 123`, hand-curated to be DISJOINT from the calibration queries (raw `--seed 123` overlapped 20/40 with the seed-42 set due to fixed token lists). Also hand-labelled via .xlsx. SEALED — not viewed during tuning.
4. **Tuned the weight vector** against calibration NDCG@10 (Increment 8). 13 iterations of `(weights × recency_window_percentile)` combinations.
5. **Measured once** on the held-out set with the winning config (Increment 9).

The calibration and held-out sets are non-overlapping by construction. The held-out file was viewed only once, at Increment 9 measurement time.

---

## 3. Calibration set — composition + per-query labels

8 strata; 10 queries total. Labels are *binary relevance* — the candidate either typed `y` next to a row or left it blank. Ordering within the marked set preserves the original bench rank.

| Query ID | Stratum | Query / filter | n relevant (label) |
| --- | --- | --- | ---: |
| `stratumA_q03` | A — exact title | `UI/UX Designer - Digital Products & Services (f/m/div.)` | 1 |
| `stratumB_q04` | B — partial title | `Maintenance Planner` | 11 |
| `stratumC_q01` | C — tech token | `java` | 3 |
| `stratumC_q03` | C — tech token | `python` | 7 |
| `stratumD_q04` | D — role name | `Operations Manager` | 1 |
| `stratumD_q05` | D — role name | `Software Engineer` | 12 |
| `stratumE_q01` | E — free-text + country | `Sales Manager` + `Germany` | 2 |
| `stratumF_q01` | F — free-text + role filter | `manager` + `roles_top_level=[4]` (Sales) | 13 |
| `stratumG_q01` | G — free-text + language filter | `sap` + `languages=['en']` | 14 |
| `stratumH_q01` | H — filter-only | `countries=['Germany']` | 10 (heuristic seed) |

Labels: `pipeline/data/scorer_phase6/calibration.jsonl`.

---

## 4. Held-out set — composition

Hand-curated to avoid overlap with the calibration set. Strata B/C/D/E/F (the strata where the heuristic and the scorer most diverged in baseline measurement).

| Query ID | Stratum | Query / filter | n relevant (label) |
| --- | --- | --- | ---: |
| `holdout_B` | B | `Team Lead` (partial title) | 2 |
| `holdout_C` | C | `kubernetes` (tech token; not in calibration) | 6 |
| `holdout_D` | D | `Data Scientist` (role; not in calibration) | 12 |
| `holdout_E` | E | `react` + `countries=['Netherlands']` | 1 |
| `holdout_F` | F | `controller` + `roles_top_level=[19]` (Finance; not in calibration) | 14 |

Labels: `pipeline/data/scorer_phase6/holdout.jsonl` (sealed during tuning).

---

## 5. Tuning loop — 13 iterations

Tuning explored:

- `freetext` weight (was 0.5; tried 1.0, 1.5, 2.0, 2.5, 3.0, 4.0)
- `recency` weight (was 0.4; tried 0.4, 0.3, 0.2, 0.1, 0.0)
- `recency_window_percentile` (was 50; tried 25, 50)
- A combined "boost role_match" run + a "cut uniform components" run as sanity checks

All other weights (description_quality 0.3, cluster_canonical_bonus 0.1, role_match 0.3, language_match 0.2, tech_stack_match 0.2, sponsorship_signal 0.2) were left at their original values for the winning config; experimenting with them (iter 11–12) made no measurable difference because, in this corpus at default filter state, those components return uniform 1.0 (or 0.5 for sponsorship) per query and therefore can't differentiate.

| Iter | freetext | recency | percentile | NDCG@10 | Note |
| --- | ---: | ---: | ---: | ---: | --- |
| baseline | 0.5 | 0.4 | 50 | 0.690 | placeholder values from V1 launch |
| 1 | 1.0 | 0.4 | 50 | 0.735 | |
| 2 | 1.5 | 0.2 | 50 | 0.767 | |
| 3 | 2.0 | 0.1 | 50 | 0.840 | |
| 4 | 1.0 | 0.4 | 25 | 0.764 | |
| 5 | 1.5 | 0.3 | 25 | 0.790 | |
| **6** | **3.0** | **0.1** | **50** | **🏆 0.848** | **winner** |
| 7 | 2.0 | 0.0 | 50 | 0.721 | regression — recency = 0 too aggressive |
| 8 | 2.5 | 0.1 | 50 | 0.848 | tied with winner; less aggressive freetext |
| 9 | 2.0 | 0.2 | 50 | 0.834 | |
| 10 | 2.0 | 0.1 | 25 | 0.845 | |
| 11 | 3.0 | 0.1 | 50 | 0.848 | + boost role_match 0.3 → 0.6; no change |
| 12 | 3.0 | 0.1 | 50 | 0.848 | + cut uniform components way down; no change |
| 13 | 4.0 | 0.1 | 50 | 0.847 | slight regression — past sweet spot |

**Winner**: `freetext=3.0, recency=0.1, recency_window_percentile=50`, other weights unchanged. **NDCG@10 0.690 → 0.848 (+0.158 absolute, +23% relative).**

Applied to [`web/config/imagine_defaults.php`](../../web/config/imagine_defaults.php).

---

## 6. Held-out measurement — ONE-SHOT

The winning config was applied to `config/imagine_defaults.php`, the held-out queries were re-benched, and the score script ran once.

### Overall

| metric | value |
| --- | ---: |
| **NDCG@10** | **0.827** |
| MRR | 0.900 |
| Recall@10 | 0.843 |

### Per-query

| query_id | stratum | n_rel (label) | first_rel_rank | NDCG@10 |
| --- | --- | ---: | ---: | ---: |
| holdout_B (Team Lead) | B | 2 | 1 | 0.832 |
| holdout_C (kubernetes) | C | 6 | 1 | 0.672 |
| holdout_D (Data Scientist) | D | 12 | 1 | **1.000** |
| holdout_E (react + Netherlands) | E | 1 | 2 | 0.631 |
| holdout_F (controller + Finance) | F | 14 | 1 | **1.000** |

### Generalization

Calibration NDCG@10 0.848 vs held-out NDCG@10 0.827. **Gap: 0.021** (2.4% relative drop).

Small gap → no significant overfit. The tuning generalized cleanly to queries it never saw.

---

## 7. Per-query before/after (calibration set)

The before-tuning baseline measurement and the post-tuning measurement on the same calibration queries:

| Query | NDCG@10 baseline | NDCG@10 final | Δ |
| --- | ---: | ---: | ---: |
| stratumA_q03 (UI/UX Designer…) | 0.500 | **1.000** | +0.500 |
| stratumB_q04 (Maintenance Planner) | 0.863 | 0.864 | +0.001 |
| stratumC_q01 (java) | 0.967 | **1.000** | +0.033 |
| stratumC_q03 (python) | 0.677 | 0.677 | 0.000 |
| stratumD_q04 (Operations Manager) | 0.000 | 0.289 | +0.289 |
| stratumD_q05 (Software Engineer) | 0.780 | **1.000** | +0.220 |
| stratumE_q01 (Sales Manager + DE) | 0.264 | 0.651 | +0.387 |
| stratumF_q01 (manager + Sales role) | 0.852 | **1.000** | +0.148 |
| stratumG_q01 (sap + en) | 1.000 | **1.000** | 0.000 |
| stratumH_q01 (filter-only DE) | 1.000 | **1.000** | 0.000 |

**Headline**: 5 queries moved to perfect 1.000. The named must-pass shape (stratum A) fixed cleanly. The catastrophic miss (D_q04 Operations Manager) improved from a complete miss to relevant-in-top-10. No regressions.

---

## 8. Named must-pass — final state

The original symptom from [#85](https://github.com/Ubeydu/imaginejobs/issues/85)'s issue body: typing `Strategic Technology Lead` should land the matching listing on page 1.

| Stage | Rank of target listing 77693833 |
| --- | ---: |
| Pre-fix (original inverted code) | 50 of 614 |
| Post-defect-fix (freetext inversion fixed, weights still default) | 13 of 614 |
| **Post-tuning (winning config)** | **1 of 614** |

User-verified in the live UI at `localhost:8002/?q=Strategic Technology Lead`.

---

## 9. Remaining limitations

Three things the calibration *can't* fix because they're not weight-tunable:

1. **FTS5 word-bag matching surfaces tangential descriptions on multi-common-word queries.** When the candidate types `Strategic Technology Lead`, listings whose *descriptions* contain all three words scattered through body copy (e.g. "we're looking for someone to *lead* a *strategic* shift in our *technology* stack…") rank in the top-15. The target listing still wins (rank 1) but the tail of the top-N includes "Business Development Representative" and "Purchasing Manager"-shaped listings whose titles are clearly off-topic. Filed as [#94](https://github.com/Ubeydu/imaginejobs/issues/94).

2. **The freetext normalization curve `1 - 1/(1+|x|)` is the minimum-change un-inverter, not necessarily optimal.** Steeper curves (`tanh`, log-based, linear-with-cap) may discriminate strong-vs-medium matches better. Not explored in this calibration pass — the weight-only tuning already cleared a useful improvement bar.

3. **Stratum A queries can still have the target outside top-50** if the title is generic (e.g. `Specialist Product Engineering (f/m/div)` from the original 40-query sample — too many "Specialist" / "Product" / "Engineering" matches in the corpus). These are real limitations of the term-matching layer; #94's proposed fixes (phrase matching, common-word handling) would address them.

---

## 10. Provenance

- Methodology: [scorer_phase6_briefing.md](scorer_phase6_briefing.md) — written 2026-05-20.
- Sampler: [`pipeline/scorer_phase6_sample.py`](../../pipeline/scorer_phase6_sample.py) — deterministic per `--seed`.
- Labelling helper: [`pipeline/scorer_phase6_render_labelling.py`](../../pipeline/scorer_phase6_render_labelling.py) (markdown view) + [`pipeline/scorer_phase6_seed_labels.py`](../../pipeline/scorer_phase6_seed_labels.py) (heuristic first-pass).
- Bench command: [`web/app/Console/Commands/ScorerBenchCommand.php`](../../web/app/Console/Commands/ScorerBenchCommand.php) (`imagine:scorer-bench` artisan command) + 6 Pest tests in [`web/tests/Unit/Console/ScorerBenchCommandTest.php`](../../web/tests/Unit/Console/ScorerBenchCommandTest.php).
- Score script: [`pipeline/scorer_phase6_score.py`](../../pipeline/scorer_phase6_score.py) — NDCG@k + MRR + Recall@k, binary relevance.
- Calibration labels: `pipeline/data/scorer_phase6/calibration.jsonl` (gitignored data dir).
- Held-out labels: `pipeline/data/scorer_phase6/holdout.jsonl` (gitignored, sealed).
- Final config: [`web/config/imagine_defaults.php`](../../web/config/imagine_defaults.php) `sort_weights` block — calibrated values + recalibration narrative inline.
- Spinoff issues: [#90](https://github.com/Ubeydu/imaginejobs/issues/90) (worktree autoloader fix), [#94](https://github.com/Ubeydu/imaginejobs/issues/94) (FTS word-bag limitation surfaced during verification).
