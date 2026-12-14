# Recalibration delta report — `role_top_level` coverage (2026-06-11 full recrawl)

Sister to the [2026-05-09 reports](../recalibration_2026_05_09/) (`seniority_delta_report.md`, `years_delta_report.md`). Same method, new metric: this run's sanity report showed `role_top_level` populated-rate moving **>2pp** against the findings.md baseline, which trips the [#134](https://github.com/Ubeydu/imaginejobs/issues/134) acceptance criterion ("if any sanity rate moves >1–2pp, trace the mechanism — new-slice vs retained-slice").

**Verdict up front: no calibration weakness. The heuristic classifier is unchanged; the corpus composition moved toward titles it structurally cannot match.** Org-mix-driven drift; could partially reverse on the next refresh.

## The shift

| Rate | findings.md baseline | Pre-recrawl (measured) | Post-recrawl | Δ vs baseline |
| --- | ---: | ---: | ---: | ---: |
| `role_top_level` | 43.3% | 42.5% | **40.7%** | **−2.6pp** |

The 2026-05-09 corpus refresh (`--full-recrawl`) is the headline event of this run: **+8,270 new job IDs discovered, 10,128 deletions detected** (9,325 tombstoned, 469 re-listed-kept-active per the [#134](https://github.com/Ubeydu/imaginejobs/issues/134) import fix, 329 true ghosts, 5 malformed). Active corpus **23,221 → 21,982**.

## New-slice vs retained-slice (the decomposition)

Computed by attaching the pre-recrawl DB backup (`../imaginejobs-backups/database.sqlite.pre-recrawl-2026-06-10`) as `old` and comparing active-id sets:

| Slice | n | `role_top_level` populated | rate |
| --- | ---: | ---: | ---: |
| OLD active (before) | 23,221 | 9,870 | 42.5% |
| **NEW active (after)** | **21,982** | **8,938** | **40.7%** |
| new-slice (added this run; not in old corpus) | 7,945 | 2,500 | **31.5%** |
| retained-slice (kept active; in old active) | 13,896 | 6,390 | **46.0%** |

(The slices don't sum exactly to 21,982 — ~141 ids are re-listed-from-old-tombstone, in neither bucket. Immaterial to the mechanism.)

**The drop is pure composition, in two reinforcing directions:**

1. **Retained jobs classify *higher* than the old blend (46.0% vs 42.5%)** — the heuristic is deterministic on stable titles, and the jobs that were *deleted* this run had below-average role coverage, so removing them lifted the retained rate.
2. **The 7,945 new jobs classify at only 31.5%**, dragging the blended rate down past where the deletions lifted it. Net −1.8pp vs the measured pre-state (−2.6pp vs the older findings.md baseline).

## Why the new slice classifies at 31.5%

The new slice is dominated by industrial / engineering / MNC employers whose title shapes the title-keyword heuristic ([`pipeline/role_phase3_keywords.py`](../../pipeline/role_phase3_keywords.py)) does not match — **exactly the failure modes already catalogued in [findings.md §16](../../docs/findings.md#16-job-role-taxonomy-and-classification)** ("Industrial / mechanical / electrical engineering routinely mis-classified"; "maintenance technicians have no clean leaf"; branch-agent / template-retail titles):

| New-slice org | new jobs | role coverage |
| --- | ---: | ---: |
| Deutsche Post | 974 | 38% |
| Airbus | 789 | **20%** |
| Bosch | 786 | **11%** |
| ALDI Nord | 673 | 87% |
| Allianz | 479 | 28% |
| Rheinmetall AG | 327 | **22%** |
| Delivery Hero | 279 | 47% |
| E.ON | 219 | 30% |
| Kion Group AG | 187 | **13%** |
| Foot Locker | 184 | **5%** |
| New Yorker SE | 168 | 20% |
| Wolt | 165 | 45% |

ALDI Nord (87%) is the lone high-coverage exception — template `Ausbildung` / retail titles the heuristic *does* catch. The aerospace/automotive/defense engineering employers (Airbus, Bosch, Rheinmetall, Kion) sit at 11–22%, pulling the slice down.

**Not a language artifact.** The new slice is balanced EN/DE, but the EN new jobs themselves only reach 30% role coverage:

| New-slice language | n | role coverage |
| --- | ---: | ---: |
| en | 3,283 | 30% |
| de | 3,043 | 42% |
| fr | 459 | 19% |
| it | 211 | 8% |
| nl | 168 | 24% |
| es | 151 | 23% |

EN at 30% (well below the retained 46%) confirms the driver is **title shape, not language detection** — these are engineering/industrial titles the keyword vocabulary doesn't cover, in any language.

## Implication

This empirically reinforces the documented gotcha in [refresh.md](../../docs/refresh.md#what-to-expect-when-re-running-on-fresh-data) ("if the corpus shifts toward more ambiguous titles, this percentage can drift downward") and the soft-signal framing of [findings.md §16](../../docs/findings.md#16-job-role-taxonomy-and-classification). The deferred LLM full-corpus role pass (§16, "Phase 3 closing notes") would lift coverage on these titles, but it is not wired into `bin/refresh.sh`. **No action required for #134** — role is a soft signal (multi-select filter / sort key, never a hard cut), so a lower coverage rate degrades gracefully. The drift could partially reverse if a future refresh's new slice skews back toward template/retail titles.

## Reproduce

```sql
-- from project root; NEW = web/database/database.sqlite
ATTACH '../imaginejobs-backups/database.sqlite.pre-recrawl-2026-06-10' AS old;

-- overall before/after + new/retained slices
SELECT 'new-slice' AS slice, COUNT(*) AS n,
  ROUND(100.0*SUM(role_top_level IS NOT NULL)/COUNT(*),1) AS role_pct
FROM main.listings c WHERE c.is_deleted=0 AND c.id NOT IN (SELECT id FROM old.listings)
UNION ALL
SELECT 'retained-slice', COUNT(*),
  ROUND(100.0*SUM(role_top_level IS NOT NULL)/COUNT(*),1)
FROM main.listings c WHERE c.is_deleted=0 AND c.id IN (SELECT id FROM old.listings WHERE is_deleted=0);
```
