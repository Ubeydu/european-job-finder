# Phase 1 4a-ii — vocabulary validation

_For each primary language with ≥5 records, 5 JDs were sampled (deterministic seed=42). For each, the report shows what LANGUAGE_NAMES patterns matched across all 21 target languages, plus which matches were suppressed by a nice-to-have modifier in the source language. Author reviews the report and flags gaps (false-positives or unmatched-but-implied-required languages)._

**Goal**: surface vocabulary gaps. Look for:
- **False positives** — matches that read as country/nationality, not language requirement
- **False negatives** — JDs containing CEFR markers (B1/B2/C1/C2) or obvious language-skill phrasings where no LANGUAGE_NAME pattern fired
- **Suppressor gaps** — matches that should have been suppressed (i.e. the JD says "X is a plus" in a phrasing the vocabulary missed)

## Pool sizes per primary language

| Code | Tier | Records | Sampled |
| --- | --- | --- | --- |
| `de` | HIGH | 11,703 | 5 |
| `en` | HIGH | 6,410 | 5 |
| `fr` | HIGH | 1,731 | 5 |
| `es` | HIGH | 485 | 5 |
| `nl` | HIGH | 469 | 5 |
| `it` | HIGH | 356 | 5 |
| `pl` | MEDIUM | 297 | 5 |
| `hu` | MEDIUM | 218 | 5 |
| `cs` | MEDIUM | 169 | 5 |
| `pt` | HIGH | 100 | 5 |
| `sv` | LOW | 54 | 5 |
| `el` | MEDIUM | 52 | 5 |
| `ro` | MEDIUM | 34 | 5 |
| `sk` | MEDIUM | 19 | 5 |
| `no` | LOW | 17 | 5 |
| `da` | LOW | 13 | 5 |
| `sl` | LOW | 5 | 5 |
| `hr` | LOW | 5 | 5 |
| `bg` | LOW | 5 | 5 |
| `ca` | — | 3 | 3 |
| `so` | — | 3 | 3 |
| `ru` | — | 1 | 1 |
| `uk` | — | 1 | 1 |
| `et` | LOW | 1 | 1 |
| `fi` | LOW | 1 | 1 |

---

## `bg` — primary language (LOW tier, 5 records, sampling 5)

### `bg` sample 1: id `72853748` — Adidas — *Продавач-консултант на пълен работен ден - adidas Plovdiv*
_chars: 4,778_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72853748.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `bg` sample 2: id `74518510` — Deutsche Post — *Junior Coordinator Customs Development*
_chars: 2,921_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74518510.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...ния процес. Добро владеене на английски език. Добро познаване на митн...` | — |

### `bg` sample 3: id `72853757` — Adidas — *Продавач-консултант на пълен работен ден - adidas Plovdiv 1*
_chars: 4,780_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72853757.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `bg` sample 4: id `72853751` — Adidas — *Продавач-консултант на пълен работен ден*
_chars: 4,602_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72853751.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `bg` sample 5: id `72853758` — Adidas — *Продавач-консултант на пълен работен ден*
_chars: 4,602_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72853758.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `ca` — primary language (— tier, 3 records, sampling 3)

### `ca` sample 1: id `70231571` — Unilever — *Internship Sales*
_chars: 42_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70231571.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `ca` sample 2: id `76171515` — Unilever — *Global Procurement Excellence Intern (d/f/m)*
_chars: 60_  •  _[per-job JSON](../../research/filtered_crawl/per_job/76171515.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `ca` sample 3: id `75484205` — Deutsche Post — *AFR Expert*
_chars: 10_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75484205.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `cs` — primary language (MEDIUM tier, 169 records, sampling 5)

### `cs` sample 1: id `74524626` — Deutsche Post — *Skladník s VZV (m/ž) - PŘÍJEM AŽ 42 800,- Kč*
_chars: 1,496_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74524626.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `cs` sample 2: id `62439913` — E.ON — *Solution architekt pro vývoj nové mobilní aplikace (m/ž)*
_chars: 4,015_  •  _[per-job JSON](../../research/filtered_crawl/per_job/62439913.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `cs` sample 3: id `74766304` — Allianz — *Konzultant / Konzultantka Centra služeb zákazníkům*
_chars: 3,461_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74766304.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `cs` | `...ista | [[filter11]] | Allianz Czech Republic | Plný úvazek | Doba...` | — |

### `cs` sample 4: id `74518240` — Deutsche Post — *Courier/Kurýr*
_chars: 2,076_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74518240.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `cs` | `...stup společnosti DHL Express (Czech Republic) s.r.o. k uchazečům...` | — |

### `cs` sample 5: id `37720944` — E.ON — *DevOps Engineer (m/ž)*
_chars: 5,867_  •  _[per-job JSON](../../research/filtered_crawl/per_job/37720944.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `da` — primary language (LOW tier, 13 records, sampling 5)

### `da` sample 1: id `70405173` — Kion Group AG — *Multiskilled Technician*
_chars: 1,906_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70405173.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...e systemer Kan kommunikere på engelsk Har et godt kendskab til IT o...` | — |

### `da` sample 2: id `70560297` — Sonova Group — *Audiologist - Birkerød/Glostrup*
_chars: 4,379_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70560297.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `da` sample 3: id `72309609` — Bosch — *Servicetekniker*
_chars: 4,093_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72309609.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `da` | `...sfejlfinding Taler og forstår dansk samt læser og forstår engelsk...` | — |
| `en` | `...r dansk samt læser og forstår engelsk, bl.a. i manualer Er ansvarsb...` | — |

### `da` sample 4: id `75378684` — Deutsche Post — *Customs Agent / Toldagent*
_chars: 2,611_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75378684.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `da` | `...oldbehandlinger i henhold til dansk lovgivning og DHL’s interne p...`<br>`...Du taler og skriver flydende dansk og engelsk • Du kan håndtere...` | — |
| `en` | `...og skriver flydende dansk og engelsk • Du kan håndtere flere opgav...` | — |

### `da` sample 5: id `74520183` — Deutsche Post — *Disponent søges til DHL Freight i Erritsø*
_chars: 3,514_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74520183.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `da` | `...er god til at kommunikere på dansk og engelsk. Ydermere besidder...` | — |
| `en` | `...il at kommunikere på dansk og engelsk. Ydermere besidder du følgend...` | — |

---

## `de` — primary language (HIGH tier, 11,703 records, sampling 5)

### `de` sample 1: id `74655570` — Rheinmetall AG — *Werkstudent Arbeitsschutz / Umweltschutz (m/w/d)*
_chars: 2,112_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74655570.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | — | `...g mit MS-Programmen Sehr gute Deutsch- und Englischkenntnisse in Wo...`<br>by `\bvon Vorteil\b` |
| `en` | — | `...rammen Sehr gute Deutsch- und Englischkenntnisse in Wort und Schrift Hohes Maß...`<br>by `\bvon Vorteil\b` |

### `de` sample 2: id `48264163` — BASF — *Ausbildung Kunststoff- und Kautschuktechnologe:in (m/w/d)*
_chars: 5,310_  •  _[per-job JSON](../../research/filtered_crawl/per_job/48264163.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `de` sample 3: id `74522906` — Deutsche Post — *Ausbildung Mechatroniker/-in (m/w/d) in 2026*
_chars: 2,593_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74522906.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...bschluss oder Fachabitur gute Deutschkenntnisse (mind. auf B2-Niveau) mitbrin...`<br>`...tbringst Gute Noten in Mathe, Deutsch und Physik Handwerkliches Ges...`<br>`...0 8010333 (kostenfrei aus dem deutschen Fest- und Mobilfunknetz). Das...` | — |

_CEFR markers in JD_: ['B2']

### `de` sample 4: id `70048376` — E.ON — *CRM Data Analyst (m/w/d)*
_chars: 4,362_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70048376.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...rständlich darzustellen – auf Deutsch (C1) und Englisch (mindestens...`<br>`...id Gesellschaft: E.ON Energie Deutschland GmbH Stellen-ID: 241845 Solan...` | — |
| `en` | `...tellen – auf Deutsch (C1) und Englisch (mindestens B2) Umgang mit SA...` | — |

_CEFR markers in JD_: ['B2', 'C1']

### `de` sample 5: id `75591272` — New Yorker SE — *WERKSTUDENT* IM VERKAUF*
_chars: 2,349_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75591272.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `el` — primary language (MEDIUM tier, 52 records, sampling 5)

### `el` sample 1: id `73675227` — Delivery Hero — *Υπάλληλος Αποθήκης (Κορωπί)*
_chars: 2,499_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73675227.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `el` sample 2: id `73122243` — Delivery Hero — *Picker (efood market) - Βόρειος/Νότιος/Δυτικός/Κεντρικός Τομέας Αθηνών/Πειραιάς*
_chars: 3,075_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73122243.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `el` sample 3: id `70492402` — Delivery Hero — *Cleaner (efood market) - Θεσσαλονίκη (Χαριλάου)*
_chars: 3,080_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70492402.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `el` sample 4: id `65064268` — Delivery Hero — *Picker (efood market) - Ζωγράφου*
_chars: 2,930_  •  _[per-job JSON](../../research/filtered_crawl/per_job/65064268.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `el` sample 5: id `71275503` — Delivery Hero — *HUB Dispatcher (efood market) - Νέο Ψυχικό*
_chars: 4,067_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71275503.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `da` | `...ς Ξέρεις πως να βρίσκεις την ιδανική λύση σε κάθε πρόβλημα Δίνεις...` | — |
| `el` | `...άδα Επικοινωνείς άπταιστα στα Ελληνικά και πολύ καλά στα Αγγλικά, τό...` | — |
| `en` | `...τα Ελληνικά και πολύ καλά στα Αγγλικά, τόσο στο γραπτό όσο και στον...` | — |

---

## `en` — primary language (HIGH tier, 6,410 records, sampling 5)

### `en` sample 1: id `74766625` — Allianz — *Cyber Security Risk Analyst*
_chars: 5,916_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74766625.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...nd initiative. Proficiency in English with excellent international...` | — |

### `en` sample 2: id `70947502` — Beiersdorf — *Marketing Brand Management Internship - Hansaplast*
_chars: 2,059_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70947502.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...written & verbal) in French & English OR Dutch & English; Fascinate...`<br>`...n French & English OR Dutch & English; Fascinated by the FMCG unive...` | — |
| `fr` | `...skills (written & verbal) in French & English OR Dutch & English;...` | — |
| `nl` | `...erbal) in French & English OR Dutch & English; Fascinated by the...` | — |

### `en` sample 3: id `46860764` — BASF — *IT Solution Architect (m/f/d)*
_chars: 4,004_  •  _[per-job JSON](../../research/filtered_crawl/per_job/46860764.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...cellent communication skills (English) and familiarity with IT infr...` | — |

### `en` sample 4: id `76138328` — Booking.com — *FI/MM SAP Functional Specialist*
_chars: 192_  •  _[per-job JSON](../../research/filtered_crawl/per_job/76138328.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `en` sample 5: id `68069213` — Bertelsmann SE & Co. KGaA — *QEHS Coordinator*
_chars: 15_  •  _[per-job JSON](../../research/filtered_crawl/per_job/68069213.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `es` — primary language (HIGH tier, 485 records, sampling 5)

### `es` sample 1: id `73856927` — Bosch — *Prácticas Ing. Fabricación e Inyección Plásticos (MOE1)*
_chars: 1,875_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73856927.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...MS Excel •Conocimientos altos inglés. •Se valora conocimientos Aut...`<br>by `\bse valor\w*\b` |

### `es` sample 2: id `69758485` — AUTO1 Group — *Tasador/a Comercial V.O. - Sevilla*
_chars: 1,581_  •  _[per-job JSON](../../research/filtered_crawl/per_job/69758485.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...This job is not available in English! Descripción de empresa ¿Quie...` | — |

### `es` sample 3: id `66733299` — Foot Locker — *Store Manager*
_chars: 2,925_  •  _[per-job JSON](../../research/filtered_crawl/per_job/66733299.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...y las zapatillas. ▪ Nivel de inglés básico para comprender y conv...` | — |

### `es` sample 4: id `63993937` — AUTO1 Group — *Tasador/a Comercial VO - Palma de Mallorca*
_chars: 1,025_  •  _[per-job JSON](../../research/filtered_crawl/per_job/63993937.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...This job is not available in English! ¿Quieres formar parte de la...` | — |

### `es` sample 5: id `61024753` — Foot Locker — *Empleado/a de Ventas*
_chars: 1,951_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61024753.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `et` — primary language (LOW tier, 1 records, sampling 1)

### `et` sample 1: id `74511099` — Deutsche Post — *ATS Testjob*
_chars: 4_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74511099.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `fi` — primary language (LOW tier, 1 records, sampling 1)

### `fi` sample 1: id `74524484` — Deutsche Post — *Transport Coordinator*
_chars: 3,203_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74524484.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...jestelmiä · sujuvaa suomen ja englannin kielen taitoa, ruotsin kielen...`<br>by `\beduksi\b` |
| `sv` | — | `...n ja englannin kielen taitoa, ruotsin kielen taito on eduksi · aito...`<br>by `\beduksi\b` |

---

## `fr` — primary language (HIGH tier, 1,731 records, sampling 5)

### `fr` sample 1: id `61025692` — Foot Locker — *Collaborateur Charge Des Ventes H/F*
_chars: 1,967_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61025692.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `fr` sample 2: id `61025414` — Foot Locker — *Collaborateur Charge Des Ventes H/F*
_chars: 1,967_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61025414.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `fr` sample 3: id `72318831` — Unilever — *Stage-Assistant Chef de Produit Pharma*
_chars: 67_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72318831.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `fr` sample 4: id `61025528` — Foot Locker — *Collaborateur Charge Des Ventes H/F*
_chars: 1,967_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61025528.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `fr` sample 5: id `71968526` — Kion Group AG — *Auditeur.trice Mécano-Soudure*
_chars: 3,678_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71968526.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `hr` — primary language (LOW tier, 5 records, sampling 5)

### `hr` sample 1: id `74518537` — Deutsche Post — *Vozaci paketa i pisama*
_chars: 1,656_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74518537.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...anost poslu Postani kurir kod Deutsche Post DHL Kao kurir, dostavlja...`<br>`...ategorije Sporazumijevanje na njemačkom ili engleskom jeziku Otpornos...` | — |
| `en` | `...azumijevanje na njemačkom ili engleskom jeziku Otpornost na vremenske...` | — |

### `hr` sample 2: id `75978627` — Deutsche Post — *Query Handling Agent*
_chars: 1,326_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75978627.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...ješavanja problema Poznavanje engleskog jezika Iskustvo korištenja MS...` | — |

### `hr` sample 3: id `69667930` — Wolt — *Grocery Associate - Zagreb*
_chars: 2,986_  •  _[per-job JSON](../../research/filtered_crawl/per_job/69667930.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...rema 🔹 Poznavanje hrvatskog i engleskog jezika 🎁 Što ti nudimo? 💰 Poč...`<br>by `\bplus\b` |
| `hr` | — | `...a stručna sprema 🔹 Poznavanje hrvatskog i engleskog jezika 🎁 Što ti n...`<br>by `\bplus\b` |

### `hr` sample 4: id `74511969` — Deutsche Post — *Courier*
_chars: 1,258_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74511969.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `hr` sample 5: id `74521112` — Deutsche Post — *Customs Clearance Broker*
_chars: 1,179_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74521112.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `..., ali nije uvjet Dobro znanje engleskog jezika Visoku razinu odgovorn...`<br>by `\bnije\s+(?:uvjet|uslov|obvezno|obavezan|nužno|potrebno)\b` |

---

## `hu` — primary language (MEDIUM tier, 218 records, sampling 5)

### `hu` sample 1: id `71726509` — E.ON — *Számlázási rendszerek szakértő (Budapest, Debrecen, Győr, Pécs, Zalaegerszeg)*
_chars: 3,287_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71726509.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `hu` sample 2: id `65330638` — Bosch — *Raktári operátor*
_chars: 2,274_  •  _[per-job JSON](../../research/filtered_crawl/per_job/65330638.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `hu` sample 3: id `73856781` — Bosch — *Beszerző gyakornok*
_chars: 3,118_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73856781.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...képesség ► Kommunikációképes angol nyelvismeret ► Heti legalább...` | — |

### `hu` sample 4: id `70694889` — Bosch — *Műszaki szakoktatót támogató gyakornok*
_chars: 2,748_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70694889.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...mmunikációs szintű angol vagy német nyelvtudás Felhasználói szint...` | — |
| `en` | `...gzettség Kommunikációs szintű angol vagy német nyelvtudás Felhasz...` | — |

### `hu` sample 5: id `76124365` — Bosch — *Data engineer gyakornok*
_chars: 3,530_  •  _[per-job JSON](../../research/filtered_crawl/per_job/76124365.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...dés nemzetközi csapattagokkal angol nyelven Képzettség Elvárások...`<br>`...bázis‑ismeretek Tárgyalóképes angol nyelvtudás szóban és írásban...` | — |

---

## `it` — primary language (HIGH tier, 356 records, sampling 5)

### `it` sample 1: id `75243693` — AUTO1 Group — *Impiegato Amministrativo Verona_Posizione riservata alle categorie protette (L. *
_chars: 3,811_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75243693.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...This job is not available in English! La nostra Azienda Sei appass...` | — |

### `it` sample 2: id `75243136` — AUTO1 Group — *Autista addetto alle consegne (Patente C e CQC)*
_chars: 1,951_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75243136.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `it` sample 3: id `62698360` — Foot Locker — *Assistant Store Manager*
_chars: 2,644_  •  _[per-job JSON](../../research/filtered_crawl/per_job/62698360.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...noscenza dell’italiano e dell'inglese. Una passione per la moda e l...`<br>`...noscenza dell’italiano e dell'inglese. Una passione per la moda e l...` | — |
| `it` | `...ri. Una buona conoscenza dell’italiano e dell'inglese. Una passione...`<br>`...ri. Una buona conoscenza dell’italiano e dell'inglese. Una passione...` | — |

### `it` sample 4: id `74519680` — Deutsche Post — *Industrial Projects Junior Coordinator*
_chars: 2,036_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74519680.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...internazionale, della lingua inglese. Completano il profilo motiva...`<br>`...internazionale, della lingua inglese. Completano il profilo motiva...` | — |

### `it` sample 5: id `61024610` — Foot Locker — *Addetto / a Vendita*
_chars: 1,932_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61024610.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `nl` — primary language (HIGH tier, 469 records, sampling 5)

### `nl` sample 1: id `74766419` — Allianz — *Tussenpersonenbeheer & UBO Specialist*
_chars: 3,973_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74766419.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `nl` sample 2: id `57238954` — AUTO1 Group — *Auto Inkoper - gem. €3,300 OTE per maand*
_chars: 3,297_  •  _[per-job JSON](../../research/filtered_crawl/per_job/57238954.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...This job is not available in English! Ons verhaal Over Wijkopenaut...` | — |

### `nl` sample 3: id `51820169` — Foot Locker — *Assistant Manager*
_chars: 2,271_  •  _[per-job JSON](../../research/filtered_crawl/per_job/51820169.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `nl` sample 4: id `74524204` — Deutsche Post — *Senior Frontend developer*
_chars: 4,904_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74524204.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...beheersing van Nederlands en Engels Pré: Ervaring met complexe UI...`<br>by `\bpr[ée]\b` |
| `nl` | — | `...egraties Goede beheersing van Nederlands en Engels Pré: Ervaring met c...`<br>by `\bpr[ée]\b` |

### `nl` sample 5: id `67956295` — Bosch — *Customer Service Engineer*
_chars: 2,247_  •  _[per-job JSON](../../research/filtered_crawl/per_job/67956295.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `no` — primary language (LOW tier, 17 records, sampling 5)

### `no` sample 1: id `70489088` — Delivery Hero — *Warehouse Manager*
_chars: 2,742_  •  _[per-job JSON](../../research/filtered_crawl/per_job/70489088.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...g systemer Har gode norsk- og engelskkunnskaper, både skriftlig og muntlig Ha...` | — |
| `no` | `...e med og skape historie innen norsk dagligvare? Vi er nå på jakt...`<br>`...-verktøy og systemer Har gode norsk- og engelskkunnskaper, både s...` | — |

### `no` sample 2: id `53758357` — Accenture — *Bli med å kvalitetssikre samfunnskritiske IT-løsninger med Quality Engineering o*
_chars: 5,243_  •  _[per-job JSON](../../research/filtered_crawl/per_job/53758357.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `no` | `...planer om å ta den) Flytende norsk muntlig og skriftlig (minimum...` | — |

_CEFR markers in JD_: ['C1']

### `no` sample 3: id `74220861` — Accenture — *Skap endring med oss i Accenture Technology, Utvikler - Trondheim*
_chars: 4,320_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74220861.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `no` | `...d å jobbe i team Du behersker norsk eller et annet skandinavisk s...`<br>`...våre krever tett samarbeid på norsk. Bachelor- eller mastergrad i...` | — |

### `no` sample 4: id `53758401` — Accenture — *Strategy & Consulting Public Service, Consultant/ Consulting Manager*
_chars: 6,998_  •  _[per-job JSON](../../research/filtered_crawl/per_job/53758401.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...utdannelse Flytende norsk og engelsk er en forutsetning for å lykk...` | — |
| `no` | `...astergrad utdannelse Flytende norsk og engelsk er en forutsetning...` | — |

### `no` sample 5: id `53758353` — Accenture — *Bli med og sikre Norges fremtid med teknologi som utvikler i Accenture Technolog*
_chars: 3,991_  •  _[per-job JSON](../../research/filtered_crawl/per_job/53758353.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `no` | `...samfunn Kommuniserer godt på norsk eller et annet skandinavisk s...` | — |

---

## `pl` — primary language (MEDIUM tier, 297 records, sampling 5)

### `pl` sample 1: id `74520705` — Deutsche Post — *Przedstawiciel Handlowy ds. Telesprzedaży*
_chars: 1,617_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74520705.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...pakiet MS Office, Znasz język angielski na poziomie min. B1. Nasze be...` | — |

_CEFR markers in JD_: ['B1']

### `pl` sample 2: id `74516069` — Deutsche Post — *Wave Planner (k/m)*
_chars: 1,684_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74516069.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `pl` sample 3: id `74525332` — Deutsche Post — *Koordynator/ka Transportu i Operacji 15310*
_chars: 5,782_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74525332.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `pl` | `...L eCommerce (Poland) to lider polskiego rynku przesyłek krajowych i p...`<br>`...L eCommerce (Poland) to lider polskiego rynku przesyłek krajowych i p...` | — |

### `pl` sample 4: id `74520483` — Deutsche Post — *Analityk Biznesowy / Analityczka Biznesowa IT 15019*
_chars: 6,182_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74520483.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...pierających. Znajomość języka angielskiego na poziomie umożliwiającym pr...` | — |

### `pl` sample 5: id `72215707` — Kion Group AG — *Młodszy Specjalista ds. Administracji Magazynowej*
_chars: 1,621_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72215707.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...jęcia językowe (angielski lub niemiecki), Dofinansowane posiłki, Ubez...` | — |
| `en` | `..., Bezpłatne zajęcia językowe (angielski lub niemiecki), Dofinansowane...` | — |

---

## `pt` — primary language (HIGH tier, 100 records, sampling 5)

### `pt` sample 1: id `73156446` — AUTO1 Group — *Inspetor Automóvel - Relocação Alemanha (M/F/D)*
_chars: 2,164_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73156446.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...nas nossas oficinas em Hemau, Alemanha (Relocação) 🚨 O que oferecemo...`<br>`...s custos de deslocação para a Alemanha. Bónus de entrada: 750€ 28 di...` | `...oportunidade internacional na Alemanha e queres fazer parte de uma e...`<br>by `\bvalorizad\w*\b` |
| `en` | `...This job is not available in English! Descrição da Empresa Quem So...` | — |

### `pt` sample 2: id `73156415` — AUTO1 Group — *Assistente de Oficina - Relocação Alemanha (M/F/D)*
_chars: 2,149_  •  _[per-job JSON](../../research/filtered_crawl/per_job/73156415.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | `...nas nossas oficinas em Hemau, Alemanha (Relocação) 🚨 O que oferecemo...`<br>`...s custos de deslocação para a Alemanha. Bónus de entrada: 750€ 28 di...`<br>`...oportunidade internacional na Alemanha e queres fazer parte de uma e...` | — |
| `en` | `...This job is not available in English! Descrição da Empresa Quem So...` | — |

### `pt` sample 3: id `67422430` — Adidas — *Sales Associate*
_chars: 1,472_  •  _[per-job JSON](../../research/filtered_crawl/per_job/67422430.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `pt` sample 4: id `74766204` — Allianz — *Técnico/a de Compliance - Data Analyst (m/f/d)*
_chars: 2,728_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74766204.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...eferencial) Domínio da língua inglesa Conhecimentos de IA, nomeadam...`<br>by `\bpreferenc\w*\b` |

### `pt` sample 5: id `71372788` — Bosch — *Estágio Curricular em Informática (f/m/div.)*
_chars: 4,042_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71372788.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `ro` — primary language (MEDIUM tier, 34 records, sampling 5)

### `ro` sample 1: id `69466752` — Henkel — *QC Technician*
_chars: 1,751_  •  _[per-job JSON](../../research/filtered_crawl/per_job/69466752.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...privind calibrarea acestora. Engleza, nivel incepatur/intermediate...`<br>by `\bavantaj\w*\b` |

### `ro` sample 2: id `71160258` — Adidas — *Asistent Vanzari adidas (M/F/D) - Full Time*
_chars: 2,613_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71160258.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...lități de comunicare în limba engleză. ACTIVITĂȚILE DVS.: Sunteți u...` | — |

### `ro` sample 3: id `72200740` — Airbus — *Practicant Inginer Tehnolog Logistica*
_chars: 3,840_  •  _[per-job JSON](../../research/filtered_crawl/per_job/72200740.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...* Fluență în limba română și engleză (atât scris, cât și vorbit)....` | — |
| `ro` | `...învățare. * Fluență în limba română și engleză (atât scris, cât ș...` | — |

### `ro` sample 4: id `74767169` — Allianz — *Manager relații clienți*
_chars: 2,253_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74767169.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `ro` | `...companie solidă pe piața din România, cu acces la programe și know...` | — |

### `ro` sample 5: id `74765972` — Allianz — *Programator*
_chars: 3,876_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74765972.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `ro` | `...companie solida pe piata din Romania, cu acces la programe si know...` | — |

---

## `ru` — primary language (— tier, 1 records, sampling 1)

### `ru` sample 1: id `56651197` — BASF — *Менеджер по продажам УЗР в Северном регионе*
_chars: 6,380_  •  _[per-job JSON](../../research/filtered_crawl/per_job/56651197.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...ное владение русским языком и английским языком (на уровне upper inter...` | — |

---

## `sk` — primary language (MEDIUM tier, 19 records, sampling 5)

### `sk` sample 1: id `75978655` — Deutsche Post — *Administratívny pracovník v sklade - práca na zmeny*
_chars: 2,025_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75978655.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | — | `...výhodou, • Základné znalosti anglického jazyka, plynulá znalosť slove...`<br>by `\bvýhod\w*\b` |
| `sk` | `...voj štruktúrovaný životopis v slovenskom jazyku. Pre viac info zavolaj...`<br>`...é spoločnosťou DHL Logistics (Slovakia), spol. s.r.o., DHL Exel Slov...`<br>`...akia), spol. s.r.o., DHL Exel Slovakia, s.r.o., DHL Supply Chain (Sl...`<br>(+1 more) | `...ckého jazyka, plynulá znalosť slovenského jazyka, • Dobré komunikačné s...`<br>by `\bvýhod\w*\b` |

### `sk` sample 2: id `74521962` — Deutsche Post — *Dlhodobá brigáda pre študentov v DHL Sereď - Nový Majer*
_chars: 2,389_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74521962.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `sk` | `...voj štruktúrovaný životopis v slovenskom jazyku na mailovú adresu prac...`<br>`...é spoločnosťou DHL Logistics (Slovakia), spol. s r.o., DHL Exel Slov...`<br>`...akia), spol. s r.o., DHL Exel Slovakia, s.r.o., DHL Supply Chain (Sl...`<br>(+1 more) | — |

### `sk` sample 3: id `74527057` — Deutsche Post — *Debrief manipulant*
_chars: 1,234_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74527057.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `sk` sample 4: id `61333931` — Kion Group AG — *Servisný technik*
_chars: 1,389_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61333931.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `sk` sample 5: id `61333936` — Kion Group AG — *Servisný technik Bratislava, Trnava a okolie*
_chars: 1,061_  •  _[per-job JSON](../../research/filtered_crawl/per_job/61333936.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `sl` — primary language (LOW tier, 5 records, sampling 5)

### `sl` sample 1: id `68262472` — Bosch — *Vzdrževalec strojnih naprav (m/ž)*
_chars: 2,194_  •  _[per-job JSON](../../research/filtered_crawl/per_job/68262472.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `hr` | `...ji stranke v Sveti Nedelji na Hrvaškem. 2 izmensko delo. Vsak uspeh...` | — |
| `sk` | `...emno pismo z življenjepisom v slovenskem jeziku , s prijavo na povezav...` | — |

### `sl` sample 2: id `74741050` — Bosch — *Programski inženir (m/ž)*
_chars: 2,374_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74741050.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...odobnem delovnem mestu znanje angleškega jezika za strokovne namene vo...` | — |
| `hr` | `...aciji stranke v Kerestincu na Hrvaškem. pripravljenost na 2 izmensko...` | — |
| `sk` | `...emno pismo z življenjepisom v slovenskem jeziku , s prijavo na povezav...` | — |

### `sl` sample 3: id `69469683` — Henkel — *Projektni inženir*
_chars: 1,863_  •  _[per-job JSON](../../research/filtered_crawl/per_job/69469683.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `de` | — | `...enščini in angleščini, znanje nemščine je prednost, imate vozniški i...`<br>by `\bprednost\b` |
| `en` | — | `...porazumevate v slovenščini in angleščini, znanje nemščine je prednost,...`<br>by `\bprednost\b` |

### `sl` sample 4: id `75378806` — Deutsche Post — *Skladnik*
_chars: 8_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75378806.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `sl` sample 5: id `75956904` — Bosch — *Key user manager / Skrbnik ključnih uporabnikov*
_chars: 2,421_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75956904.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...PowerPoint), znanje poslovne angleščine, pripravljenost potovati tako...`<br>`...emno pismo z življenjepisom v angleškem jeziku na povezavi do 03.05.2...` | — |

---

## `so` — primary language (— tier, 3 records, sampling 3)

### `so` sample 1: id `74517580` — Deutsche Post — *Process Engineer*
_chars: 1_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74517580.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `so` sample 2: id `74519534` — Deutsche Post — *Referent námořních přeprav*
_chars: 2_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74519534.json)_

**No LANGUAGE_NAME matches found anywhere.**

### `so` sample 3: id `74522460` — Deutsche Post — *Referent námořní přepravy*
_chars: 2_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74522460.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `sv` — primary language (LOW tier, 54 records, sampling 5)

### `sv` sample 1: id `75378433` — Deutsche Post — *DHL Freight söker: Terminalarbetare deltid Uppsala*
_chars: 3,619_  •  _[per-job JSON](../../research/filtered_crawl/per_job/75378433.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `fi` | `...vi respekterar varandra. Här finns mycket medarbetarengagemang s...`<br>`...går i koncernen DHL group som finns i 220 länder och har 570 000...` | — |

### `sv` sample 2: id `74521068` — Deutsche Post — *Kurir till Landvetter - Behovsanställning*
_chars: 3,375_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74521068.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...icera väl på både svenska och engelska, såväl i tal som i skrift. En...`<br>`...igt - Körkort B - Svenska och engelska, i tal och skrift - Erfarenhe...` | — |
| `sv` | `...u kan kommunicera väl på både svenska och engelska, såväl i tal som...`<br>`...ller likvärdigt - Körkort B - Svenska och engelska, i tal och skrif...` | — |

### `sv` sample 3: id `74516184` — Deutsche Post — *FREIGHT FORWARDING SPECIALIST - AIR FREIGHT*
_chars: 4,684_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74516184.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `en` | `...skrift samt goda kunskaper i engelska, vilket är vårt koncernspråk...` | — |
| `fi` | `...är vi ca 200 medarbetare som finns på våra 4 olika kontor runt o...` | — |
| `sv` | — | `...eriterande · Goda kunskaper i svenska i både tal och skrift samt go...`<br>by `\bmeriterande\b` |

### `sv` sample 4: id `74518153` — Deutsche Post — *DHL freight söker: lastbilschaufför - sommarvikariat dag/natt*
_chars: 3,272_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74518153.json)_

**Language matches:**

| Target lang | Un-suppressed matches | Suppressed (showing first) |
| --- | --- | --- |
| `fi` | `...vi respekterar varandra. Här finns mycket medarbetarengagemang s...` | — |

### `sv` sample 5: id `71726514` — E.ON — *Projektör*
_chars: 5,088_  •  _[per-job JSON](../../research/filtered_crawl/per_job/71726514.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

## `uk` — primary language (— tier, 1 records, sampling 1)

### `uk` sample 1: id `74511075` — Deutsche Post — *Оператор складу*
_chars: 1,652_  •  _[per-job JSON](../../research/filtered_crawl/per_job/74511075.json)_

**No LANGUAGE_NAME matches found anywhere.**

---

