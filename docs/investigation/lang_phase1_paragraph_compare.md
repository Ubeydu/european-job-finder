# Phase 1 4d-compare — paragraph-level signal: ON vs OFF

_Stratified sample of 708 records (50 per primary language, capped at pool size). Both detector versions run side-by-side: "OFF" = post-4c calibrated (paragraph signal disabled), "ON" = paragraph signal at default 15% / 2 paragraphs._

## Overall headline

| Metric | OFF (current) | ON (paragraphs at default) | Δ |
| --- | --- | --- | --- |
| Monolingual records | 369 (52.1%) | 303 (42.8%) | -66 |
| Bilingual records | 329 (46.5%) | 395 (55.8%) | +66 |
| **Records that change between versions** | — | — | **78 (11.0%)** |

## What does paragraph-level add?

Counts how often each language code is *added* by the paragraph signal (i.e. present in ON but not in OFF for the same record):

| Language added | Records | % of all changed |
| --- | --- | --- |
| `en` | 77 | 98.7% |
| `da` | 1 | 1.3% |

## Per-primary-language diff rate

How often does the paragraph signal change the result, per JD primary language?

| Primary | Sample | Changed | % changed |
| --- | --- | --- | --- |
| `el` | 50 | 36 | 72.0% |
| `fr` | 50 | 8 | 16.0% |
| `nl` | 50 | 7 | 14.0% |
| `no` | 17 | 7 | 41.2% |
| `ro` | 34 | 5 | 14.7% |
| `bg` | 5 | 4 | 80.0% |
| `da` | 13 | 2 | 15.4% |
| `sv` | 50 | 2 | 4.0% |
| `de` | 50 | 1 | 2.0% |
| `es` | 50 | 1 | 2.0% |
| `hr` | 5 | 1 | 20.0% |
| `hu` | 50 | 1 | 2.0% |
| `it` | 50 | 1 | 2.0% |
| `pl` | 50 | 1 | 2.0% |
| `pt` | 50 | 1 | 2.0% |
| `ca` | 3 | 0 | 0.0% |
| `cs` | 50 | 0 | 0.0% |
| `en` | 50 | 0 | 0.0% |
| `et` | 1 | 0 | 0.0% |
| `fi` | 1 | 0 | 0.0% |
| `ru` | 1 | 0 | 0.0% |
| `sk` | 19 | 0 | 0.0% |
| `sl` | 5 | 0 | 0.0% |
| `so` | 3 | 0 | 0.0% |
| `uk` | 1 | 0 | 0.0% |

## 20 sample disagreement cases (random)

For each: the OFF (current) and ON (paragraphs-on) outputs, plus a 300-char snippet from the *end* of the JD (where corporate boilerplate trailers usually live). Use this to judge: are the +languages added by paragraph signal *real* requirements or boilerplate-driven false-positives?

### Sample 1 — id `74765729` — primary `ro` — chars 4,140

- **OFF:** `ro`
- **ON:**  `en+ro`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
e. One means to achieve this is a regular rotation of Allianz Executive employees across functions, Allianz entities and geographies. Therefore, the company expects from its employees a general openness and a high motivation to regularly change positions and collect experiences across Allianz Group.
```

_[per-job JSON](../../research/filtered_crawl/per_job/74765729.json)_

---

### Sample 2 — id `73491603` — primary `ro` — chars 4,118

- **OFF:** `ro`
- **ON:**  `en+ro`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
hange in the frame of a recruitment process. Any impersonation of Airbus to do so should be reported to <email redacted> . At Airbus, we support you to work, connect and collaborate more easily and flexibly. Wherever possible, we foster flexible working arrangements to stimulate innovative thinking.
```

_[per-job JSON](../../research/filtered_crawl/per_job/73491603.json)_

---

### Sample 3 — id `72853748` — primary `bg` — chars 4,778

- **OFF:** `bg`
- **ON:**  `bg+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
• Work collaboratively and driving sales by supporting merchandise management (deliveries and replenishment) to win together as a team to achieve store goals. • Take ownership and be proactive in your own learning by completing all applicable training and effectively applying them on the shop floor.
```

_[per-job JSON](../../research/filtered_crawl/per_job/72853748.json)_

---

### Sample 4 — id `70073138` — primary `fr` — chars 6,060

- **OFF:** `fr`
- **ON:**  `en+fr`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
hange in the frame of a recruitment process. Any impersonation of Airbus to do so should be reported to <email redacted> . At Airbus, we support you to work, connect and collaborate more easily and flexibly. Wherever possible, we foster flexible working arrangements to stimulate innovative thinking.
```

_[per-job JSON](../../research/filtered_crawl/per_job/70073138.json)_

---

### Sample 5 — id `70695745` — primary `no` — chars 2,248

- **OFF:** `no`
- **ON:**  `da+no`
- **Languages added by paragraph signal:** ['da']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
rende temperaturer. Hva vi tilbyr: Konkurransedyktig lønn og fordelspakke. Mulighet for vekst og utvikling i en stor internasjonal virksomhet. Et støttende og samarbeidende teammiljø. Omfattende opplæring i våre systemer og prosesser. Gode pensjonsordninger, gunstige personalkjøp og helseforsikring.
```

_[per-job JSON](../../research/filtered_crawl/per_job/70695745.json)_

---

### Sample 6 — id `67904909` — primary `el` — chars 3,798

- **OFF:** `da+el`
- **ON:**  `da+el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
ious people whose ultimate goal is to maintain efood as the ideal workplace! Hungry enough to join us? Additional Information efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/67904909.json)_

---

### Sample 7 — id `65231688` — primary `el` — chars 2,881

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
ordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details. efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/65231688.json)_

---

### Sample 8 — id `73516501` — primary `fr` — chars 6,843

- **OFF:** `fr`
- **ON:**  `en+fr`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
es possible Internet Connection Internet Connection Health Benefits;Company Retirement;Events for employees;Flexitime possible;Good public transport;Inhouse Doctor;Canteen-Cafeteria;Discounts for employees possible;Internet Connection To Location: Molsheim, Mercedes-Benz Trucks Molsheim SASU Contact
```

_[per-job JSON](../../research/filtered_crawl/per_job/73516501.json)_

---

### Sample 9 — id `57372774` — primary `el` — chars 2,879

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
ordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details. efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/57372774.json)_

---

### Sample 10 — id `73374593` — primary `el` — chars 3,055

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
with talented and ambitious people whose ultimate goal is to maintain efood as the ideal workplace! Hungry enough to join us? efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/73374593.json)_

---

### Sample 11 — id `61063667` — primary `el` — chars 4,039

- **OFF:** `da+el`
- **ON:**  `da+el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
with talented and ambitious people whose ultimate goal is to maintain efood as the ideal workplace! Hungry enough to join us? efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/61063667.json)_

---

### Sample 12 — id `76195714` — primary `el` — chars 2,772

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
inclusive community within our company, industry, and cities. That’s why we hire and cultivate diverse teams of people from all backgrounds, experiences, and perspectives. We believe that true innovation happens when everyone has room at the table and the tools, resources, and opportunity to excel.
```

_[per-job JSON](../../research/filtered_crawl/per_job/76195714.json)_

---

### Sample 13 — id `70492402` — primary `el` — chars 3,080

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
with talented and ambitious people whose ultimate goal is to maintain efood as the ideal workplace! Hungry enough to join us? efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/70492402.json)_

---

### Sample 14 — id `60375923` — primary `nl` — chars 3,588

- **OFF:** `nl`
- **ON:**  `en+nl`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
the market place. We guarantee every person equal treatment in regard to employment and opportunity for employment, regardless of a candidate’s ethnic or national origin, religion, sexual orientation or marital status, gender, genetic identity, age, disability or any other legally protected status.
```

_[per-job JSON](../../research/filtered_crawl/per_job/60375923.json)_

---

### Sample 15 — id `73122243` — primary `el` — chars 3,075

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
ious people whose ultimate goal is to maintain efood as the ideal workplace! Hungry enough to join us? Additional Information efood collects and processes personal data in accordance with applicable data protection laws. If you are a European Job Applicant see the privacy notice for further details.
```

_[per-job JSON](../../research/filtered_crawl/per_job/73122243.json)_

---

### Sample 16 — id `72853757` — primary `bg` — chars 4,780

- **OFF:** `bg`
- **ON:**  `bg+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
• Work collaboratively and driving sales by supporting merchandise management (deliveries and replenishment) to win together as a team to achieve store goals. • Take ownership and be proactive in your own learning by completing all applicable training and effectively applying them on the shop floor.
```

_[per-job JSON](../../research/filtered_crawl/per_job/72853757.json)_

---

### Sample 17 — id `74765879` — primary `pt` — chars 4,611

- **OFF:** `pt`
- **ON:**  `en+pt`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
refore welcome applications regardless of ethnicity or cultural background, age, gender, nationality, religion, social class, disability or sexual orientation, or any other characteristics protected under applicable local laws and regulations. Great to have you on board. Let's care for tomorrow. xxx
```

_[per-job JSON](../../research/filtered_crawl/per_job/74765879.json)_

---

### Sample 18 — id `72551275` — primary `pl` — chars 3,247

- **OFF:** `cs+pl+sk`
- **ON:**  `cs+en+pl+sk`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
nds, perspectives, and life experiences. We believe the uniqueness of all our employees is the power in us. Become part of the team and bring your uniqueness to us! We welcome all applications across different genders, origins, cultures, religions, sexual orientations, disabilities, and generations.
```

_[per-job JSON](../../research/filtered_crawl/per_job/72551275.json)_

---

### Sample 19 — id `70428701` — primary `el` — chars 1,304

- **OFF:** `el`
- **ON:**  `el+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
αχείριση χρόνου, οργανωτικότητα Options Apply for this job online Apply Share Email this job to a friend Refer Sorry the Share function is not working properly at this moment. Please refresh the page and try again later. Share on your newsfeed Application FAQs Software Powered by iCIMS www.icims.com
```

_[per-job JSON](../../research/filtered_crawl/per_job/70428701.json)_

---

### Sample 20 — id `75971411` — primary `da` — chars 4,430

- **OFF:** `da`
- **ON:**  `da+en`
- **Languages added by paragraph signal:** ['en']

**Last 300 chars of rendered text** (corporate-trailer territory):

```
the market place. We guarantee every person equal treatment in regard to employment and opportunity for employment, regardless of a candidate’s ethnic or national origin, religion, sexual orientation or marital status, gender, genetic identity, age, disability or any other legally protected status.
```

_[per-job JSON](../../research/filtered_crawl/per_job/75971411.json)_

---

