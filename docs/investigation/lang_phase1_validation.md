# Phase 1 4b — detector validation against 30 hand-labels

_Validation of `pipeline/lang_detect.py` against the v2 `requires_languages` labels in [lang_phase1_borderline.md](lang_phase1_borderline.md). Success criterion (analysis-plan §1): **≥95% precision overall**._

## Headline metrics

| Metric | Value |
| --- | --- |
| Cases evaluated | 30 |
| Exact-match cases (predicted set == labelled set) | 29 / 30 (96.7%) |
| Total TP (both ticked) | 35 |
| Total FP (predicted not labelled) | 0 |
| Total FN (labelled not predicted) | 1 |
| **Overall precision** | **100.0%** |
| **Overall recall** | **97.2%** |

**Success criterion (≥95% precision):** ✅ MET

## Per-language confusion

| Code | TP | FP | FN | Precision | Recall |
| --- | --- | --- | --- | --- | --- |
| `cs` | 1 | 0 | 0 | 100% | 100% |
| `de` | 11 | 0 | 0 | 100% | 100% |
| `el` | 2 | 0 | 0 | 100% | 100% |
| `en` | 9 | 0 | 1 | 100% | 90% |
| `es` | 2 | 0 | 0 | 100% | 100% |
| `fr` | 2 | 0 | 0 | 100% | 100% |
| `nl` | 1 | 0 | 0 | 100% | 100% |
| `uncertain` | 7 | 0 | 0 | 100% | 100% |

## Mismatches (predicted ≠ labelled)

| Case | id | Labelled | Predicted | Diff |
| --- | --- | --- | --- | --- |
| 27 | 50489504 | `en` `nl` | `nl` | FN: `en` |

## All cases (full table)

| Case | id | chars | Labelled | Predicted | Match? |
| --- | --- | --- | --- | --- | --- |
| 1 | 63507519 | 2,778 | `de` | `de` | ✓ |
| 2 | 44652670 | 2,517 | `fr` | `fr` | ✓ |
| 3 | 70288783 | 15 | `uncertain` | `uncertain` | ✓ |
| 4 | 70072861 | 3,498 | `de` `en` | `de` `en` | ✓ |
| 5 | 69420919 | 2,756 | `cs` `en` | `cs` `en` | ✓ |
| 6 | 65037450 | 3,655 | `es` | `es` | ✓ |
| 7 | 62516476 | 4,457 | `en` `fr` | `en` `fr` | ✓ |
| 8 | 74924203 | 40 | `uncertain` | `uncertain` | ✓ |
| 9 | 61454553 | 3,910 | `de` `en` | `de` `en` | ✓ |
| 10 | 76128418 | 2,679 | `es` | `es` | ✓ |
| 11 | 72715622 | 189 | `de` | `de` | ✓ |
| 12 | 60300302 | 15 | `uncertain` | `uncertain` | ✓ |
| 13 | 60300275 | 15 | `uncertain` | `uncertain` | ✓ |
| 14 | 64405487 | 286 | `de` | `de` | ✓ |
| 15 | 68667356 | 293 | `de` | `de` | ✓ |
| 16 | 68959453 | 15 | `uncertain` | `uncertain` | ✓ |
| 17 | 73967773 | 258 | `de` | `de` | ✓ |
| 18 | 75378806 | 8 | `uncertain` | `uncertain` | ✓ |
| 19 | 58493165 | 5,227 | `de` `en` | `de` `en` | ✓ |
| 20 | 75565426 | 4,127 | `de` | `de` | ✓ |
| 21 | 68072217 | 2,620 | `de` | `de` | ✓ |
| 22 | 76109137 | 4,785 | `de` | `de` | ✓ |
| 23 | 74767091 | 4,562 | `en` | `en` | ✓ |
| 24 | 71535484 | 2,178 | `en` | `en` | ✓ |
| 25 | 75315415 | 6,194 | `en` | `en` | ✓ |
| 26 | 72916716 | 2,409 | `en` | `en` | ✓ |
| 27 | 50489504 | 5,579 | `en` `nl` | `nl` | ✗ |
| 28 | 65064272 | 2,883 | `el` | `el` | ✓ |
| 29 | 73374591 | 2,691 | `el` | `el` | ✓ |
| 30 | 72942650 | 15 | `uncertain` | `uncertain` | ✓ |

