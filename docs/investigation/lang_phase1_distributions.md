# Phase 1 — language distributions

_Source: `pipeline/data/lang_phase1/per_record_lang.jsonl` (22,503 rows; 22,152 successfully detected)_

## 1. Overall primary-language histogram

Counts the top entry of `detect_langs` for each of the 22,152 successfully-detected records (excludes empty / polluted / `LangDetectException` rows). The full multi-language vector is preserved per-record in the JSONL and used by Increment 4.

`✔` in the **EU/EEA/CH/UK official** column means the language is in the official-languages superset for the Tier-4 region (drives the Increment 5 filter dropdown).

| Rank | Code | Language | Records | % of detected | EU/EEA/CH/UK official |
|---:|---|---|---:|---:|:---:|
| 1 | `de` | German | 11,703 | 52.83% | ✔ |
| 2 | `en` | English | 6,410 | 28.94% | ✔ |
| 3 | `fr` | French | 1,731 | 7.81% | ✔ |
| 4 | `es` | Spanish | 485 | 2.19% | ✔ |
| 5 | `nl` | Dutch | 469 | 2.12% | ✔ |
| 6 | `it` | Italian | 356 | 1.61% | ✔ |
| 7 | `pl` | Polish | 297 | 1.34% | ✔ |
| 8 | `hu` | Hungarian | 218 | 0.98% | ✔ |
| 9 | `cs` | Czech | 169 | 0.76% | ✔ |
| 10 | `pt` | Portuguese | 100 | 0.45% | ✔ |
| 11 | `sv` | Swedish | 54 | 0.24% | ✔ |
| 12 | `el` | Greek | 52 | 0.23% | ✔ |
| 13 | `ro` | Romanian | 34 | 0.15% | ✔ |
| 14 | `sk` | Slovak | 19 | 0.09% | ✔ |
| 15 | `no` | Norwegian | 17 | 0.08% | ✔ |
| 16 | `da` | Danish | 13 | 0.06% | ✔ |
| 17 | `sl` | Slovenian | 5 | 0.02% | ✔ |
| 18 | `hr` | Croatian | 5 | 0.02% | ✔ |
| 19 | `bg` | Bulgarian | 5 | 0.02% | ✔ |
| 20 | `ca` | Catalan | 3 | 0.01% |  |
| 21 | `so` | Somali | 3 | 0.01% |  |
| 22 | `ru` | Russian | 1 | 0.00% |  |
| 23 | `uk` | Ukrainian | 1 | 0.00% |  |
| 24 | `et` | Estonian | 1 | 0.00% | ✔ |
| 25 | `fi` | Finnish | 1 | 0.00% | ✔ |

Distinct primary languages: **25**. In EU/EEA/CH/UK official set: **21**.

## 2. Per-country language mix

Each record contributes weight `1 / (# Tier-4 countries in its `searchable_locations`)`. Records with no Tier-4 country in the field fall into `_unknown`.

_Tier-4 country set (loaded from `research/filtered_crawl/manifest.json`): 32 countries._
_`_unknown` (no Tier-4 country in `searchable_locations`): **0** records._

| Country | Records (weighted) | Top 3 languages |
|---|---:|---|
| Germany | 12833 | `de` 88%, `en` 12%, `pl` 0% |
| France | 2017 | `fr` 83%, `en` 17%, `de` 0% |
| Spain | 1282 | `en` 63%, `es` 36%, `fr` 0% |
| United Kingdom | 1023 | `en` 100%, `fr` 0% |
| Netherlands | 839 | `en` 50%, `nl` 45%, `de` 4% |
| Poland | 641 | `en` 56%, `pl` 43%, `fr` 0% |
| Italy | 553 | `it` 62%, `en` 29%, `de` 3% |
| Hungary | 438 | `en` 50%, `hu` 50%, `ca` 0% |
| Portugal | 422 | `en` 77%, `pt` 22%, `fr` 1% |
| Romania | 321 | `en` 85%, `ro` 11%, `it` 2% |
| Austria | 283 | `de` 76%, `en` 24% |
| Czechia | 249 | `cs` 63%, `en` 35%, `de` 1% |
| Belgium | 216 | `en` 46%, `nl` 44%, `fr` 9% |
| Switzerland | 195 | `de` 74%, `en` 22%, `fr` 4% |
| Sweden | 139 | `en` 59%, `sv` 38%, `de` 3% |
| Ireland | 133 | `en` 100% |
| Greece | 106 | `en` 52%, `el` 47%, `de` 1% |
| Lithuania | 104 | `en` 100% |
| Denmark | 64 | `en` 77%, `da` 20%, `de` 3% |
| Norway | 59 | `en` 60%, `no` 29%, `de` 11% |
| Bulgaria | 56 | `en` 91%, `bg` 9% |
| Finland | 40 | `en` 97%, `fi` 3% |
| Croatia | 38 | `en` 89%, `hr` 11% |
| Slovakia | 32 | `sk` 60%, `en` 37%, `sl` 3% |
| Luxembourg | 30 | `en` 60%, `fr` 37%, `it` 3% |
| Latvia | 15 | `en` 100% |
| Cyprus | 15 | `en` 87%, `el` 13% |
| Slovenia | 4 | `sl` 100% |
| Malta | 4 | `en` 86%, `fr` 14% |
| Estonia | 2 | `en` 100% |
| Iceland | 1 | `en` 88%, `de` 12% |

## 3. Per-organization language mix (top 30)

Top organizations by detected-record count. The mix surfaces monoglot template-driven orgs (e.g. Deutsche Post all-DE) versus multi-locale orgs (e.g. Accenture / Workday-feed companies).

| Organization | Records | Top 3 languages |
|---|---:|---|
| Deutsche Post | 5,003 | `de` 80%, `en` 8%, `nl` 3% |
| ALDI Nord | 2,411 | `de` 100% |
| Bosch | 1,729 | `de` 47%, `en` 32%, `hu` 6% |
| Airbus | 1,329 | `en` 51%, `fr` 34%, `de` 13% |
| Allianz | 1,243 | `en` 44%, `fr` 32%, `de` 12% |
| New Yorker SE | 880 | `de` 100%, `en` 0% |
| AUTO1 Group | 879 | `de` 39%, `es` 17%, `en` 13% |
| Foot Locker | 757 | `de` 27%, `fr` 22%, `it` 22% |
| Kion Group AG | 663 | `en` 33%, `de` 28%, `fr` 16% |
| Rheinmetall AG | 520 | `de` 81%, `en` 11%, `es` 5% |
| Delivery Hero | 458 | `en` 86%, `el` 9%, `hu` 1% |
| Adidas | 378 | `de` 39%, `en` 31%, `fr` 21% |
| BASF | 357 | `de` 51%, `en` 26%, `fr` 14% |
| Picnic | 322 | `de` 47%, `en` 34%, `nl` 11% |
| Nagel Logistik-Holding GmbH & Co. KG | 259 | `de` 100% |
| PepsiCo | 253 | `en` 66%, `fr` 12%, `nl` 6% |
| Daimler Truck | 246 | `de` 81%, `fr` 12%, `nl` 3% |
| Klüh Service Management GmbH | 241 | `de` 100% |
| E.ON | 215 | `de` 39%, `hu` 25%, `en` 16% |
| Beiersdorf | 215 | `en` 55%, `de` 21%, `pl` 10% |
| Douglas | 211 | `de` 92%, `en` 8% |
| Sonova Group | 207 | `en` 62%, `fr` 21%, `nl` 11% |
| Loreal | 198 | `en` 62%, `fr` 23%, `de` 14% |
| Accenture | 186 | `en` 84%, `fr` 7%, `no` 4% |
| Isar Aerospace | 167 | `en` 87%, `de` 13% |
| TravelPerk | 162 | `en` 99%, `fr` 1% |
| HelloFresh | 160 | `en` 76%, `de` 20%, `fr` 3% |
| Henkel | 157 | `en` 68%, `de` 10%, `pl` 8% |
| Infineon Technologies | 146 | `en` 82%, `de` 18% |
| Kyndryl | 145 | `en` 88%, `nl` 9%, `es` 3% |

## 4. Seniority × primary-language cross-tab

Percentages are within-row (per-seniority share). Languages outside the global top 8 are summed into `other`.

| Seniority | Records | `de` | `en` | `fr` | `es` | `nl` | `it` | `pl` | `hu` | other |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `internship` | 6,073 | 73.2% | 12.9% | 9.8% | 1.2% | 0.5% | 0.2% | 0.4% | 0.9% | 0.9% |
| `entry_level` | 5,675 | 67.1% | 11.9% | 5.6% | 2.1% | 2.6% | 4.2% | 1.7% | 0.9% | 3.9% |
| `mid_senior` | 4,570 | 24.4% | 51.7% | 11.3% | 2.6% | 3.9% | 0.8% | 1.9% | 1.2% | 2.2% |
| `associate` | 2,273 | 56.4% | 19.3% | 6.3% | 6.3% | 2.0% | 2.5% | 2.7% | 1.5% | 3.0% |
| `senior` | 1,592 | 14.4% | 76.4% | 3.3% | 1.0% | 2.4% | 0.3% | 1.1% | 0.4% | 0.5% |
| `(null)` | 1,044 | 58.4% | 30.6% | 4.8% | 0.2% | 1.5% | 0.5% | 0.3% | 1.4% | 2.3% |
| `director` | 870 | 23.7% | 65.9% | 5.7% | 0.6% | 1.6% | 0.6% | 0.9% | 0.0% | 1.0% |
| `vice_president` | 35 | 5.7% | 91.4% | 2.9% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `cxo` | 20 | 15.0% | 80.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 5.0% | 0.0% |

