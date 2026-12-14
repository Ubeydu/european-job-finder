# Phase 1 — primary-language scan

_Source: `research/filtered_crawl/per_job`_
_Per-record output: `pipeline/data/lang_phase1/per_record_lang.jsonl` (gitignored)_

## Run summary

| Metric | Count | % of total |
|---|---:|---:|
| Total `.json` files | 54,562 | 100.0% |
| Parse errors | 0 | 0.00% |
| Null records | 38 | 0.07% |
| **Valid records** | **54,524** | **99.9%** |

| Description metric | Count | % of valid |
|---|---:|---:|
| Empty (no text) | 31 | 0.06% |
| Polluted (>= 30,000 chars, findings.md §11) | 951 | 1.74% |
| Successfully detected | 53,513 | 98.15% |
| `LangDetectException` errors | 29 | 0.05% |

**Wall-clock**: 206.0s (260 detections/sec).

**Listing-side merge**: 19,667 hits, 34,857 misses (per-job IDs not present in `listing_pages/`). Misses keep `searchable_locations` empty and `seniority`/`work_mode` null.

## Primary-language histogram (top 20)

Counts the top entry of each record's `detect_langs` vector. The full vector (used for multi-language signals in later increments) is preserved per-record in the JSONL output.

| Rank | Language | Records | % of detected |
|---:|---|---:|---:|
| 1 | `de` | 25,545 | 47.74% |
| 2 | `en` | 18,928 | 35.37% |
| 3 | `fr` | 3,404 | 6.36% |
| 4 | `nl` | 1,068 | 2.00% |
| 5 | `es` | 943 | 1.76% |
| 6 | `hu` | 761 | 1.42% |
| 7 | `it` | 712 | 1.33% |
| 8 | `pl` | 700 | 1.31% |
| 9 | `cs` | 476 | 0.89% |
| 10 | `pt` | 228 | 0.43% |
| 11 | `ro` | 189 | 0.35% |
| 12 | `sv` | 160 | 0.30% |
| 13 | `el` | 102 | 0.19% |
| 14 | `sk` | 72 | 0.13% |
| 15 | `da` | 57 | 0.11% |
| 16 | `no` | 38 | 0.07% |
| 17 | `hr` | 29 | 0.05% |
| 18 | `bg` | 23 | 0.04% |
| 19 | `sl` | 19 | 0.04% |
| 20 | `lt` | 16 | 0.03% |

**Total distinct primary languages detected**: 31.

## First detection errors (up to 10)

| Job ID | Error |
|---|---|
| 59144780 | `No features in text.` |
| 60461742 | `No features in text.` |
| 60694657 | `No features in text.` |
| 60694661 | `No features in text.` |
| 69811836 | `No features in text.` |
| 70172235 | `No features in text.` |
| 74510514 | `No features in text.` |
| 74510516 | `No features in text.` |
| 74519258 | `No features in text.` |
| 74519677 | `No features in text.` |

