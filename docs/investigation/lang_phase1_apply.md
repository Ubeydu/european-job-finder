# Phase 1 4d — full-corpus `requires_languages` apply

_Detector applied across all 54,524 records in `per_record_lang.jsonl`. Output: `pipeline/data/lang_phase1/per_record_requires_languages.jsonl` (gitignored). Wall-clock: 772.7s (71 records/sec)._

## Detector input/output summary

| Bucket | Count | % |
| --- | --- | --- |
| Records processed | 54,524 | 100.0% |
| Polluted (≥30k chars per §11) | 951 | 1.74% |
| Empty rendered text | 31 | 0.06% |
| Detection errors (LangDetectException) | 29 | 0.05% |
| Monolingual (single language required) | 36,738 | 67.38% |
| Bilingual or multilingual (2+ languages) | 16,344 | 29.98% |
| Uncertain (incl. polluted/empty/error) | 1,442 | 2.64% |

## Top 25 `requires_languages` sets

| Required set | Records | % of corpus |
| --- | --- | --- |
| `de` | 19,455 | 35.68% |
| `en` | 12,714 | 23.32% |
| `de+en` | 8,161 | 14.97% |
| `en+fr` | 1,881 | 3.45% |
| `fr` | 1,794 | 3.29% |
| `uncertain` | 1,442 | 2.64% |
| `en+es` | 1,061 | 1.95% |
| `nl` | 692 | 1.27% |
| `en+pl` | 665 | 1.22% |
| `en+nl` | 609 | 1.12% |
| `en+it` | 589 | 1.08% |
| `en+ro` | 456 | 0.84% |
| `en+hu` | 420 | 0.77% |
| `es` | 368 | 0.67% |
| `hu` | 355 | 0.65% |
| `pl` | 333 | 0.61% |
| `it` | 273 | 0.50% |
| `cs` | 257 | 0.47% |
| `cs+en` | 248 | 0.45% |
| `de+en+fr` | 202 | 0.37% |
| `pt` | 150 | 0.28% |
| `de+en+es` | 139 | 0.25% |
| `en+fr+nl` | 130 | 0.24% |
| `ro` | 121 | 0.22% |
| `en+pt` | 120 | 0.22% |

Total distinct `requires_languages` sets: **199**.

## Bilingual sets — 175 distinct combinations, 16,344 total records

| Required set | Records | % of bilingual | Notable case from 30 hand-labels |
| --- | --- | --- | --- |
| `de+en` | 8,161 | 49.93% | Cases 4 (Airbus Rechtsreferendar), 9 (Sonova HVAC CH), 19 (BASF Jurist) |
| `en+fr` | 1,881 | 11.51% | Case 7 (Sonova Contrôleur) |
| `en+es` | 1,061 | 6.49% |  |
| `en+pl` | 665 | 4.07% |  |
| `en+nl` | 609 | 3.73% | (would have included Case 27 Kyndryl, but rule-3 inference was JD-textually unsupported; v1 limitation) |
| `en+it` | 589 | 3.60% |  |
| `en+ro` | 456 | 2.79% |  |
| `en+hu` | 420 | 2.57% |  |
| `cs+en` | 248 | 1.52% | Case 5 (Wolt Czech grocery) |
| `de+en+fr` | 202 | 1.24% |  |
| `de+en+es` | 139 | 0.85% |  |
| `en+fr+nl` | 130 | 0.80% |  |
| `en+pt` | 120 | 0.73% |  |
| `el+en` | 116 | 0.71% |  |
| `en+sv` | 109 | 0.67% |  |
| `de+en+hu` | 81 | 0.50% |  |
| `de+fr` | 71 | 0.43% |  |
| `da+en` | 64 | 0.39% |  |
| `en+sk` | 58 | 0.35% |  |
| `de+en+fi` | 57 | 0.35% |  |
| `en+fi` | 55 | 0.34% |  |
| `en+fi+sv` | 54 | 0.33% |  |
| `cs+en+sk` | 52 | 0.32% |  |
| `bg+en` | 52 | 0.32% |  |
| `fi+sv` | 51 | 0.31% |  |

## Calibration evidence

This output reflects the post-4c calibrated detector:
- **Primary signal**: `langdetect` primary-detection language.
- **Keyword pass**: ~412 LANGUAGE_NAMES regex patterns across 21 EU/EEA/CH/UK official languages, with modifier-aware suppression by ~266 NICE_TO_HAVE_MODIFIERS_BY_SOURCE patterns within ±80 chars.
- **Paragraph-level signal**: deliberately disabled in v1 (over-fires on EN corporate boilerplate). See `pipeline/lang_detect.py`'s threshold defaults and accompanying comment.

Validation against the 30 v2 hand-labels in [lang_phase1_borderline.md](lang_phase1_borderline.md): **100.0% precision, 97.2% recall, 29/30 exact-match** (see [lang_phase1_validation.md](lang_phase1_validation.md)).

