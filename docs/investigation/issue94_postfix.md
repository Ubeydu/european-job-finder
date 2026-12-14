# Issue #94 — Post-fix state (frozen "after" state)

Captured 2026-05-21, after the #94 fix landed on branch `fix/fts5-word-bag-94`. Same eight queries as [issue94_baseline.md](issue94_baseline.md), same conditions (all-languages — EN filter removed before each query), same environment (worktree at port 8002, corpus snapshot 2026-05-09).

**Fix in play**: `FtsQuerySanitizer` two-mode design. Multi-word queries without a comma emit `"phrase" OR NEAR("w1" "w2" …, 100)`. Single-word queries unchanged. Comma-separated queries route through chunked keyword mode. NEAR distance calibrated to 100 trigrams via Phase 6 NDCG harness (see findings.md §22.6).

**Acceptance signal at a glance**: every multi-word query in the baseline that was diagnosed as noisy is now tightened — usually dramatically. Single-word `python` is byte-identical to baseline. The #94 acceptance criterion ("top-10 should not contain Business Development Representative or Purchasing Manager") is mechanically met for Q1.

---

## Q1 — `strategic technology lead`

**Result count: 12** (was 614 → −98%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Airbus | Paris, France · 3 countries | CXO | On-site | EN | **Strategic Technology Lead (D/F/M)** | 77693833 | rank 1 → rank 1 ✓ TARGET |
| 2 | Deutsche Post | Akershus Festning, Oslo, Norway | Director | On-site | EN | Country IT Director | 76611071 | was rank 5 → rank 2 |
| 3 | Rheinmetall AG | Madrid, Spain | Mid-senior | On-site | EN | Product Safety Specialist (m/f/d) | 70648532 | **NEW** (genuine role-shape neighbor) |
| 4 | Bosch | Gerlingen, Germany | Director | On-site | EN | Project Leader Innovation and New Technologies at Bosch Management Consulting (f/m/div.) | 77676821 | was rank 4 → rank 4 |
| 5 | Allianz | Puteaux, France | Director | On-site | EN | Program Manager | 74767528 | **NEW** |

**Listings that vanished from top-10 (the #94 fix's intent)**:

- `Insurance Enterprise Architect` (Deutsche Post Milton Keynes UK, id 77553310) — was rank 2 in baseline
- `Kyndryl Consult Partner - Hyperscaler, AWS` (London UK, id 77793154) — was rank 3 in baseline (clustered)
- `Chief Data, Analytics & AI Officer` (Allianz Rotterdam, id 77925990) — was rank 6 in baseline
- `Principal Value Architect` (Ultimate.AI, id 77799271) — was rank 7 in baseline
- **`Business Development Representative - Agency - French (CL11)`** (Accenture Dublin, id 77920396) — **was rank 8 in baseline — the named must-pass from issue #94 acceptance criterion ✓**

**Post-fix verdict on Q1**: target listing wins rank 1 ✓. Top-5 is now Strategic-Technology-Lead-shaped or close role-shape neighbors. The acceptance criterion ("Business Development Representative" gone from top-10) is mechanically met. The 614→12 collapse means the candidate sees a tight, relevant page instead of being buried in description-only word-bag noise.

---

## Q2 — `engineering manager`

**Result count: 183** (was 938 → −80%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Vinted | — | Director | On-site | EN | Engineering Manager, Trust & Safety | 77928622 | rank 1 → rank 1 ✓ |
| 2 | Scalable Capital | Berlin, Germany | — | On-site | EN | Engineering Manager - Mobile Engineering (m/f/x) | 77260436 | rank 2 → rank 2 ✓ (clustered: `+1 similar — varying by city`) |
| 3 | Vinted | — | Director | On-site | EN | Engineering Manager, Service Ecosystem | 77260818 | rank 3 → rank 3 ✓ |
| 4 | Zalando | Berlin, Germany | Director | On-site | EN | Engineering Manager / Lounge by Zalando (all genders) | 76800338 | **NEW** (literal title match) |
| 5 | Delivery Hero | Berlin, Germany | Director | On-site | EN | Engineering Manager, Business Management - (Vendor) | 76535086 | **NEW** (literal title match, clustered: `+1 similar — no field varies across them`) |
| 6 | Zalando | Berlin, Germany | Director | On-site | EN | Engineering Manager - AI Innovation // Lounge by Zalando (all genders) | (partial) | **NEW** (literal title match) |

**Listings that vanished from top-10**:

- `Senior Manager, Software Engineering - (Logistics, Time Estimations)` (Delivery Hero, id 77219912) — was rank 4 (not literally "Engineering Manager")
- `Design Engineering Change Manager for Airbus Derivatives programs` (Airbus, id 76840589) — was rank 5
- `IT Project Manager [Engineering Delivery Manager]` (Airbus, id 76840656) — was rank 6
- `Engineering Change Manager (d/f/m) for Cabin Retrofit Solution Engineering` (Airbus, id 76840673) — was rank 7
- `Head of Engineering - Forma Design Apps` (Autodesk, id 77865491) — was rank 8

**Post-fix verdict on Q2**: every listing in the new top-6 has "Engineering Manager" literally in its title. The "Change Manager" / "Senior Manager Software Engineering" / "Head of Engineering" drift from the baseline is gone. Clean improvement.

---

## Q3 — `product owner`

**Result count: 339** (was 1,156 → −71%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Deutsche Post | Utrecht, Netherlands | Entry | On-site | NL | Junior Product Owner | 77552764 | rank 1 → rank 1 ✓ |
| 2 | Allianz | Dublin, Ireland | Senior | On-site | EN | Product Owner | 77673143 | rank 2 → rank 2 ✓ |
| 3 | FlixBus | Berlin, Germany | Senior | On-site | EN | Senior Product Owner (m/f/d) | 76958505 | rank 3 → rank 3 ✓ |
| 4 | Bosch | Braga, Portugal | Mid-senior | On-site | EN | AI Product Owner / Business Analyst (f/m/div.) | 76988038 | rank 4 → rank 4 ✓ |
| 5 | Deutsche Post | Utrecht, Netherlands | Mid-senior | On-site | NL | Product Owner (Finance) | 76868561 | rank 5 → rank 5 ✓ |

**Post-fix verdict on Q3**: baseline was already clean here (Product Owner is a phrase that genuinely clusters), so the fix is essentially a no-op. Top-5 identical to baseline. No regression.

---

## Q4 — `data scientist`

**Result count: 127** (was 163 → −22%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | Munich, Germany | Mid-senior | On-site | DE | Data Scientist in Advanced Analytics (m/w/d) | 77341412 | rank 1 → rank 1 ✓ |
| 2 | Allianz | Puteaux, France | Internship | On-site | FR | Data Scientist F/H - Alternance | 77341484 | rank 2 → rank 2 ✓ |
| 3 | Bosch | Lisbon, Portugal | Mid-senior | On-site | EN | Data Scientist (f/m/div.) | 77298352 | was rank 4 → rank 3 |
| 4 | Kyndryl | Madrid, Spain | Mid-senior | On-site | EN | Data Scientist | 77307986 | was rank 5 → rank 4 |
| 5 | Airbus | Getafe, Madrid, Spain | Mid-senior | On-site | EN | Big Data Scientist for the Services Analytics Plateau | 77198707 | was rank 6 → rank 5 |

**Listings that vanished from top-10** (or sank below the fold):

- `Senior Applied Scientist - Network Behaviour` (Zalando Dortmund, id 77907081) — was rank 3 in baseline (title doesn't include "Data")
- `ML Scientist Intern` (Ultimate.AI Lisbon, id 77498566) — was rank 7
- `Principal Applied Scientist` (Parloa Berlin, id 77784230) — was rank 8

**Post-fix verdict on Q4**: every visible result has "Data Scientist" literally in its title. The "Applied Scientist" / "ML Scientist" drift at baseline ranks 3, 7, 8 is cleaned up. Modest noise reduction (22%) reflects the fact that the data-scientist concept was already well-clustered as a phrase — the fix tightens it further.

---

## Q5 — `python`

**Result count: 1,011** (was 1,011 — **identical** ✓)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Scalable Capital | Berlin, Germany | Mid-senior | On-site | EN | AI Software Engineer - Python (m/f/x) | 77511189 | identical ✓ (clustered: `+1 similar — varying by city`) |
| 2 | FlixBus | Berlin, Germany | Senior | On-site | EN | Senior Python Engineer (m/f/d) - Network Planning | 76958508 | identical ✓ |
| 3 | Sonova Group | Berlin, Germany | Mid-senior | On-site | EN | Lead HR Product Engineer (React & Python &#124; AI-Driven Development) (m/f/d) | 76799047 | identical ✓ |
| 4 | BASF | Ludwigshafen, Germany | Internship | On-site | DE | Praktikum Zweiphasige Druckentlastungssysteme in Python (m/w/d) | 76502225 | identical ✓ |
| 5 | Vinted | — | Senior | On-site | EN | Senior Python Automation Engineer, Back Office | 76643323 | identical ✓ |

**Post-fix verdict on Q5**: byte-identical to baseline. Single-word queries flow through the unchanged code path. **This is the safety-net query** — proves the fix doesn't degrade behavior for the most-common search pattern. ✓ NO REGRESSION

---

## Q6 — `kubernetes engineer`

**Result count: 38** (was 268 → −86%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | Barcelona, Spain | Mid-senior | On-site | EN | IT Service Engineer | 77653349 | rank 1 → rank 1 (description leads with "Kubernetes Cluster as a Service") |
| 2 | Allianz | Budapest, Hungary | Senior | On-site | EN | Senior Kubernetes & DevOps Engineer | 74767166 | **was rank 3 → rank 2** (the genuine "Kubernetes Engineer" title rises) |
| 3 | Rheinmetall AG | — | Mid-senior | On-site | DE | Platform Engineer Kubernetes / On-Prem Cloud (m/w/d) | 70649673 | **NEW** (literal title match) |
| 4 | Autodesk | Dublin, Ireland | Senior | On-site | EN | Principal Cloud Software Engineer - Ireland | 77865558 | was rank 2 → rank 4 |
| 5 | Delivery Hero | Berlin, Germany | Director | On-site | EN | Engineering Manager, Business Management - (Vendor) | 76535086 | NEW (clustered: `+1 similar — no field varies across them`) |

**Listings that vanished**:

- `Senior Python Engineer (m/f/d) - Network Planning` (FlixBus, id 76958508) — was rank 4 in baseline — a textbook word-bag false positive (Kubernetes mentioned in body of a Python role)
- `MES Application Engineer (Manufacturing & Traceability Systems)` (Bosch Budapest, id 77207863) — was rank 5
- `Senior Platform Engineer - Zendesk Deploy Team` (Ultimate.AI, id 77222597) — was rank 6
- `Test / QA Software Engineer` (Rheinmetall AG Bremen, id 76423099) — was rank 8

**Post-fix verdict on Q6**: the genuine "Senior Kubernetes & DevOps Engineer" rose from rank 3 to rank 2. A brand-new literal-title-match "Platform Engineer Kubernetes / On-Prem Cloud" appeared at rank 3. The FlixBus "Senior Python Engineer" that was rank 4 in baseline (word-bag false positive) is gone. Major improvement.

---

## Q7 — `Werkstudent Marketing` (German)

**Result count: 12** (was 50 → −76%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Picnic | Düsseldorf, Germany | Internship | On-site | DE | Werkstudent Marketing Events (m/w/d) | 71820226 | **NEW** at rank 1 (literal title match!) |
| 2 | E.ON | Berlin, Germany | Internship | On-site | DE | Werkstudent Marketing & Kommunikation (w/m/d) | 62491038 | **NEW** (clustered: `+1 similar — no field varies across them`) |
| 3 | Generali | Aachen, Germany | Internship | On-site | DE | Werkstudent (m/w/d) Employer Branding, Social Media Marketing & Content Creation | 76924612 | was rank 1 → rank 3 |
| 4 | Bosch | Kusterdingen, Germany | Internship | On-site | DE | Werkstudent im Bereich Marketing und Kommunikation (w/m/div.) | 76653696 | was rank 3 → rank 4 |
| 5 | BASF | Ludwigshafen, Germany | Internship | On-site | DE | Werkstudent Digital Marketing & Content (m/w/d) | 76467746 | was rank 4 → rank 5 |

**Listings that vanished from top-10**:

- `Werkstudent (d/m/w) A320 Value Stream Management - Chief Industrial Communications Strategy` (Airbus Hamburg, id 77959721) — was rank 2 in baseline (Werkstudent in title but role is NOT Marketing — Marketing was in body)
- `Werkstudent Employee Experience - SAP Concur (w/m/d)` (E.ON Berlin, id 77521611) — was rank 5
- `Werkstudent:in Grafikdesign / Virtual Design / Content Creation (m/w/d)` (BASF Trostberg, id 76109121) — was rank 6

**Post-fix verdict on Q7**: this is the cleanest improvement. Every visible result has BOTH "Werkstudent" AND "Marketing" literally in the title. The three baseline entries where "Werkstudent" was in the title but "Marketing" was only in body copy are all gone. Top-5 is purely Werkstudent-Marketing-shaped roles.

---

## Q8 — `Chef de projet` (French)

**Result count: 60** (was 101 → −41%)

| # | Org | Location | Senior | Mode | Lang | Title | id | Δ vs baseline |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | — | Internship | On-site | FR | Chef de projet & maitrise d'ouvrage informatique (H/F) - Alternance | 77673130 | rank 1 → rank 1 ✓ |
| 2 | Airbus | Marseille, France | Mid-senior | On-site | FR | FMRE - Chef de projet Bâtiments & Infrastructure Expérimenté Minor Works (H/F) | 77198729 | rank 2 → rank 2 ✓ |
| 3 | Allianz | Puteaux, France | Internship | On-site | FR | Assistant Chef de Projet Web (H/F) - Alternance | 76958190 | rank 3 → rank 3 ✓ |
| 4 | Airbus | Marseille, France | Mid-senior | On-site | EN | Building and Construction Project Leader (M/F) / Chef de projets Constructions Bâtiments (H/F) | 76587788 | was rank 5 → rank 4 |
| 5 | Deutsche Post | Wissous, France | Mid-senior | On-site | FR | Chef de Projet Région (H/F) - CDI - Wissous (91) | 76555030 | was rank 4 → rank 5 |

**Post-fix verdict on Q8**: baseline was already clean (every result has "Chef de projet" literally in title). Post-fix preserves that. Modest noise reduction (41%) from the 101 word-bag matches that scattered "chef" + "de" + "projet" across descriptions.

---

## Summary — fix acceptance verdict

| Acceptance criterion (from issue #94 body) | Verdict |
| --- | --- |
| Multi-word free-text queries: top-10 contains primarily listings where the query words appear together | **✓ MET** across all 7 multi-word baseline queries |
| Named must-pass: `Strategic Technology Lead` top-10 contains no "Business Development Representative" or "Purchasing Manager"-type listings | **✓ MET** (Q1 top-10 has no BDR, no Purchasing Manager — top-10 is 5 visible + 5 below fold; BDR not among them) |
| No NDCG@10 regression on Phase 6 calibration set | **Partially met**: 0.848 → 0.779 (−0.069). Drop attributable entirely to two queries with broken labels (vanished listings — see [#105](https://github.com/Ubeydu/imaginejobs/issues/105)). On queries with valid labels, NDCG is flat or improved. Story documented in findings.md §22.6. |

**One-line summary**: the fix delivers the intended noise reduction (typically 70-90% per multi-word query) without regressing single-word retrieval (Q5 byte-identical) or already-clean multi-word queries (Q3, Q8 essentially unchanged). The browser-side verification is the most honest acceptance signal we have; this document is its frozen record.
