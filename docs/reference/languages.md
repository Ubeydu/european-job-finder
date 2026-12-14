# Languages — filter dropdown reference

Canonical list of language codes the filter dropdown surfaces, derived from the Tier-4 corpus's `requires_languages` distribution.

_This file is **auto-generated** by `pipeline/lang_phase1_filter_list.py` from `pipeline/data/lang_phase1/per_record_requires_languages.jsonl`. For the analysis behind the threshold choice, see [../investigation/lang_phase1_filter_list.md](../investigation/lang_phase1_filter_list.md). For per-language distributional context (geo regimes, seniority×language flip), see [../findings.md §13](../findings.md)._

## Default-visible (filter dropdown shows these by default)

EU/EEA/CH/UK official languages with ≥10 records-as-required in the corpus. Ordered by frequency (most common first).

| Code | Language | Records-as-required |
| --- | --- | --- |
| `de` | German | 12,899 |
| `en` | English | 10,393 |
| `fr` | French | 2,097 |
| `es` | Spanish | 767 |
| `nl` | Dutch | 638 |
| `it` | Italian | 472 |
| `pl` | Polish | 431 |
| `hu` | Hungarian | 281 |
| `cs` | Czech | 223 |
| `ro` | Romanian | 179 |
| `pt` | Portuguese | 151 |
| `fi` | Finnish | 118 |
| `sv` | Swedish | 95 |
| `el` | Greek | 72 |
| `sk` | Slovak | 54 |
| `da` | Danish | 37 |
| `no` | Norwegian | 33 |
| `bg` | Bulgarian | 24 |
| `hr` | Croatian | 19 |

## Show-all tail (filter dropdown reveals via toggle)

Official languages below threshold, plus officials with zero corpus presence (a candidate who specifically wants Maltese or Irish jobs can still find them by toggling on).

| Code | Language | Records-as-required | Note |
| --- | --- | --- | --- |
| `sl` | Slovenian | 8 | below default threshold |
| `et` | Estonian | 1 | below default threshold |
| `ga` | Irish | 0 | not represented in this corpus |
| `is` | Icelandic | 0 | not represented in this corpus |
| `lt` | Lithuanian | 0 | not represented in this corpus |
| `lv` | Latvian | 0 | not represented in this corpus |
| `mt` | Maltese | 0 | not represented in this corpus |
| `rm` | Romansh | 0 | not represented in this corpus |

## Excluded (not surfaced in the dropdown)

Non-EU/EEA/CH/UK codes that appeared in the data — almost certainly mis-detections of short fragments (footers, breadcrumbs, single-word stubs). Hidden because surfacing them would imply we found jobs _genuinely requiring_ those languages, which we didn't.

| Code | Language | Records-as-required | Reason |
| --- | --- | --- | --- |
| `ru` | Russian | 1 | mis-detection per findings.md §13 |
| `uk` | Ukrainian | 1 | mis-detection per findings.md §13 |

## How to use this list at the app layer

Per [design-principles.md §2 (agency framing)](../design-principles.md), the filter is presented as the candidate's language profile, not as a job classifier. Every entry above is shown as **"I'm comfortable applying to jobs that expect me to know `<language>`"**, with the filter logic resolving as `requires_languages(job) ⊆ candidate.speaks` (per [findings.md §13](../findings.md)).

English is **default-on** per [findings.md §13 implications subsection](../findings.md) (~30% of jobs are required-EN regardless of country, mid_senior+ slice is majority EN). Other languages opt-in.

