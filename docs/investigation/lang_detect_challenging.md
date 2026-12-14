# Phase 0 — langdetect stress test on challenging samples

*Goal: validate whether langdetect's binary 1.0/0.0 confidence behaviour holds on deliberately challenging inputs, or whether challenging cases produce real gradients we could threshold against in Phase 1.*

Each sample is fed in full (no truncation). For each we report langdetect's full ranked language list with probabilities — these sum to ~1.0 across all detected languages, so the spread tells us whether the detector is confident or hesitant.

## Summary table

| ID | Type | Expected | Chars | Top language | Top probability | # langs returned | All langs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 40875393 | navigation-only short text | `?` | 234 | `en` | 1.0000 | 1 | en:1.000 |
| 36263423 | mixed-script (Cyrillic + Latin) | `de` | 3,635 | `de` | 1.0000 | 1 | de:1.000 |
| 29904394 | English doc that names 4 EU languages | `en` | 3,766 | `en` | 1.0000 | 1 | en:1.000 |
| 27276793 | bullet-list-heavy German | `de` | 3,963 | `de` | 1.0000 | 1 | de:1.000 |
| 35248003 | proper-noun-heavy German | `de` | 2,007 | `de` | 1.0000 | 1 | de:1.000 |

**Reading the table:**
- **Top probability ≈ 1.0** with **# langs = 1** → langdetect is fully confident, no gradient.
- **Top probability < 0.95** OR **# langs > 1** → genuine gradient that could be thresholded against.

## Per-sample details

### 40875393 — 'Full Stack Software Engineer II' @ Booking.com

- **Type:** navigation-only short text
- **Expected:** `?` — Booking.com job whose 'description' is 234 chars of UI breadcrumbs ('Teams Locations Life at Booking.com...') with no real job prose. Tests whether langdetect can produce a sensible verdict on near-empty, noun-salad inputs.
- **Length:** 234 chars
- **langdetect call time:** 120.3 ms

- **First 350 chars of text:**

```
Teams Locations Life at Booking.com Life at Booking.com Our Conversations Our Impact Our Impact Our Diversity Societal Impact Our Journey Start Your Journey Start Your Journey Early Careers Hybrid Ways of Working Benefits See all jobs
```

- **Last 250 chars of text:**

```
Teams Locations Life at Booking.com Life at Booking.com Our Conversations Our Impact Our Impact Our Diversity Societal Impact Our Journey Start Your Journey Start Your Journey Early Careers Hybrid Ways of Working Benefits See all jobs
```

- **langdetect ranked predictions (ALL — probabilities sum to ~1):**
  - `en` (probability 1.0000)

### 36263423 — 'Sales Manager B2B / Telesales - 100% Remote in Hamburg und U' @ AUTO1 Group

- **Type:** mixed-script (Cyrillic + Latin)
- **Expected:** `de` — AUTO1 German Sales Manager description with embedded Cyrillic characters somewhere in the body. Tests script-mixing robustness.
- **Length:** 3,635 chars
- **langdetect call time:** 3.4 ms

- **First 350 chars of text:**

```
This job is not available in English! Unternehmensbeschreibung Für unsere offene Position als Sales Manager suchen wir dich! Starte im Sales Team und unterstütze die Kunden bei allen Fragen und Anliegen, die im Zusammenhang mit dem Autokauf auftreten. Bei uns arbeiten Sales Manager, Promoter und Vertriebler im Vertriebsinnendienst zusammen, die für
```

- **Last 250 chars of text:**

```
, ethnischer Herkunft, Religion, Alter, sexueller Identität, Behinderung oder anderen Diskriminierungsgründen. Aus Gründen der besseren Lesbarkeit wird auf die gleichzeitige Verwendung der Sprachformen männlich, weiblich und divers verzichtet. #LI-A1
```

- **langdetect ranked predictions (ALL — probabilities sum to ~1):**
  - `de` (probability 1.0000)

### 29904394 — 'Product Support Team (General Application)' @ Autodesk

- **Type:** English doc that names 4 EU languages
- **Expected:** `en` — Autodesk Product Support Team — English description that explicitly mentions 'French', 'German', 'Italian', 'Spanish' (multilingual support role). Tests whether named language tokens nudge the verdict.
- **Length:** 3,766 chars
- **langdetect call time:** 3.6 ms

- **First 350 chars of text:**

```
Job Requisition ID # 21WD52564 NOTE: This is NOT an open position. Please submit your CV here for future consideration. WHO IS AUTODESK? From the greenest buildings to the cleanest cars, from the smartest factories to the biggest stories, amazing things are created every day with Autodesk. Over four decades we’ve worked together with our customers 
```

- **Last 250 chars of text:**

```
rientation, gender, gender identity, national origin, disability, veteran status or any other legally protected characteristic. We also consider for employment all qualified applicants regardless of criminal histories, consistent with applicable law.
```

- **langdetect ranked predictions (ALL — probabilities sum to ~1):**
  - `en` (probability 1.0000)

### 27276793 — '(SENIOR) PROJEKTMANAGER* CORPORATE DEVELOPMENT/ VORSTANDSPRO' @ New Yorker SE

- **Type:** bullet-list-heavy German
- **Expected:** `de` — NEW YORKER German Projektmanager role with 23 <li> items — fragment-heavy, short bullets. Tests whether bullet density produces low-confidence.
- **Length:** 3,963 chars
- **langdetect call time:** 3.9 ms

- **First 350 chars of text:**

```
(SENIOR) PROJEKTMANAGER* CORPORATE DEVELOPMENT/ VORSTANDSPROJEKTE DU SUCHST EINEN JOB & WIR SUCHEN DICH DO WHAT YOU LOVE – als eines der größten internationalen Modeunternehmen, mit mehr als 1.200 Filialen weltweit, kreieren wir Mode für Erlebnismomente. NEW YORKER ist nicht nur ein Arbeitgeber, sondern auch ein Netzwerk aus motivierten und vielfäl
```

- **Last 250 chars of text:**

```
 Geschlecht spielt für uns keine Rolle, NEW YORKER ist offen für alle Menschen – Hauptsache, du passt zu uns! Zur leichteren Lesbarkeit verwenden wir bei personenbezogenen Begriffen im Text die männliche Form. Redaktionell empfohlener externer Inhalt
```

- **langdetect ranked predictions (ALL — probabilities sum to ~1):**
  - `de` (probability 1.0000)

### 35248003 — 'Sicherheitsmitarbeiter (m/w/d)' @ Klüh Service Management GmbH

- **Type:** proper-noun-heavy German
- **Expected:** `de` — Klüh Service Sicherheitsmitarbeiter (security guard) — 64% of words start with a capital, due to German noun-capitalization plus proper nouns (Klüh, Burghausen, etc.). Tests whether the lib confuses 'highly capitalized' with another language.
- **Length:** 2,007 chars
- **langdetect call time:** 2.0 ms

- **First 350 chars of text:**

```
Sicherheitsmitarbeiter (m/w/d) Security Burghausen Vollzeit Jetzt direkt bewerben Mit WhatsApp bewerben Zurück zur Übersicht Eine sichere Zukunft bei Klüh Security! Werden Sie Teil unseres Teams, als Sicherheitsmitarbeiter (m/w/d) in Burghausen. Ihre Vorteile Tarifgerechte Bezahlung Sonn-, Nacht- und Feiertagszulage steuerfrei 32 Kalendertage Urlau
```

- **Last 250 chars of text:**

```
anche spezialisiert und somit Ihr erster Ansprechpartner, um Ihre benötigte(n) Qualifikation(en) zu erlangen. Füllen Sie jetzt das Kontaktformular für ein unverbindliches Beratungsgespräch aus, um bald bei Klüh durchzustarten. Qualifizierungsformular
```

- **langdetect ranked predictions (ALL — probabilities sum to ~1):**
  - `de` (probability 1.0000)

