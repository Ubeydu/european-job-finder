# Tactical sample analysis

- Listing jobs sampled: **1000** across 50 pages
- Per-job pages fetched: **80**
- Real-query samples: **5**

## 1. `has_description` distribution
- Across the full 1000-job stratified sample: **954/1000 (95.4%)**.

By page bucket (roughly chronological — page 1 = newest, page 2360 = oldest):
| Page range | Sample size | has_description=True |
|---|---|---|
| 1–250 | 120 | 83/120 (69.2%) |
| 251–500 | 100 | 100/100 (100.0%) |
| 501–750 | 100 | 100/100 (100.0%) |
| 751–1000 | 100 | 100/100 (100.0%) |
| 1001–1250 | 120 | 115/120 (95.8%) |
| 1251–1500 | 100 | 96/100 (96.0%) |
| 1501–1750 | 100 | 100/100 (100.0%) |
| 1751–2000 | 100 | 100/100 (100.0%) |
| 2001–2250 | 100 | 100/100 (100.0%) |
| 2251–2500 | 60 | 60/60 (100.0%) |

## 2. Listing field populated rates
| Field | Populated |
|---|---|
| `seniority` | 907/1000 (90.7%) |
| `work_mode` | 974/1000 (97.4%) |
| `compensation_amount_min_cents` | 217/1000 (21.7%) |
| `compensation_amount_max_cents` | 217/1000 (21.7%) |
| `compensation_currency` | 217/1000 (21.7%) |
| `compensation_period` | 1000/1000 (100.0%) |
| `compensation_offers_equity` | 217/1000 (21.7%) |
| `skills` (non-empty) | 794/1000 (79.4%) |
| `featured` | 0/1000 (0.0%) |

### `seniority` value distribution
- `mid_senior`: 273
- `entry_level`: 208
- `internship`: 165
- `associate`: 111
- `senior`: 96
- `None`: 93
- `director`: 53
- `cxo`: 1

### `work_mode` value distribution
- `on_site`: 953
- `None`: 26
- `remote`: 21

### `organization.stage` value distribution
- `other`: 935
- `ipo`: 27
- `seed`: 20
- `series_c_plus`: 11
- `pre_seed`: 7

## 3. Coverage
### Top 15 organizations in sample
| Org | Jobs |
|---|---|
| Deutsche Post | 140 |
| PepsiCo | 88 |
| Infineon Technologies | 83 |
| Accenture | 77 |
| Foot Locker | 61 |
| Bosch | 58 |
| ALDI Nord | 51 |
| Unilever | 50 |
| Airbus | 50 |
| Allianz | 40 |
| Adidas | 25 |
| AUTO1 Group | 23 |
| E.ON | 22 |
| Delivery Hero | 20 |
| Picnic | 20 |

*(distinct organizations: 49)*

### Top 15 locations
| Location | Jobs |
|---|---|
| United States | 51 |
| Bengaluru, Karnataka, India | 32 |
| Germany | 26 |
| Munich, Germany | 23 |
| Delaware, USA | 23 |
| Remote | 21 |
| Berlin, Germany | 19 |
| Hamburg, Germany | 17 |
| North Rhine-Westphalia, Germany | 17 |
| Hyderabad, Telangana, India | 15 |
| Jaipur, Rajasthan, India | 14 |
| India | 13 |
| Shanghai, China | 12 |
| Malacca, Malaysia | 11 |
| France | 11 |

*(distinct locations: 588)*

## 4. Per-job page analysis
- `jobFunctions` populated: **57/80 (71.2%)**
- `employmentTypes` populated: **0/80 (0.0%)**
- description text length (rendered): min=0 median=3998 max=9851 mean=3191

### Description text length, split by listing's `has_description` flag
| `has_description` | n | min | median | max |
|---|---|---|---|---|
| True | 50 | 2375 | 5120 | 9851 |
| False | 30 | 0 | 0 | 0 |

### Top jobFunctions across per-job sample
| Function | Count |
|---|---|
| IT | 16 |
| (Other) | 10 |
| Customer Service | 9 |
| Operations | 8 |
| Software Engineering | 7 |
| Quality Assurance | 4 |
| Design | 4 |
| Data Science | 2 |
| Marketing & Communications | 2 |
| Administration | 2 |
| Sales & Business Development | 2 |
| Other Engineering | 1 |
| (Marketing & Communications) | 1 |
| People & HR | 1 |
| Product | 1 |

*(distinct functions: 18)*

### Sample descriptions: 3 shortest non-empty + 3 longest
- **2375 chars** — `Maintenance Technician` @ Bosch — 'Company Description Bosch Rexroth is one of the world’s leading specialists in the field of drive and control technologies. Under the brand name of Rexroth, the company supplies customers with tailore'
- **2460 chars** — `Master Thesis in Laser-Based Manufacturing of Silicon-Based Microoptics` @ Bosch — 'Company Description At Bosch, we shape the future by inventing high-quality technologies and services that spark enthusiasm and enrich people’s lives. Our promise to our associates is rock-solid: we g'
- **2662 chars** — `Produktmanager Mittelspannung für innovative Elektrodenkessel (w/m/div.)` @ Bosch — 'Unternehmensbeschreibung Bei Bosch gestalten wir Zukunft mit hochwertigen Technologien und Dienstleistungen, die Begeisterung wecken und das Leben der Menschen verbessern. Unser Versprechen an unsere '
- **8781 chars** — `Genesys Contact Center Operation` @ Accenture — 'Ready to join Accenture’s team of empowered people? We’re looking for candidates with the following skills and experience for this role. Do you fit the profile? If you do, we’d love to hear from you! '
- **8991 chars** — `Inside Sales Account Rep Analyst` @ Accenture — 'As an Inside Sales Account Representative Analyst within our Digital Inside Sales (DIS) organization, you’ll play a key role in supporting the client’s enterprise sales motion through proactive lead e'
- **9851 chars** — `Trust & Safety New Associate` @ Accenture — 'As an Accenture Flex employee, you will apply your skills and experience to help drive business transformation for leading organizations and communities. In addition to delivering innovative solutions'

## 5. Real-query samples

### `berlin` (top 10 of 20)
- `74522117` **Minijob/ Aushilfe - Postbote für Pakete und Briefe in Berlin Siemensstadt (m/w/d)** — Deutsche Post — Berlin, Germany
- `74522111` **Minijob/ Aushilfe - Postbote für Pakete und Briefe in Berlin Grunewald (m/w/d)** — Deutsche Post — Berlin, Germany, Germany
- `74522107` **Minijob/ Aushilfe - Postbote für Pakete und Briefe in Berlin Reinickendorf (m/w/d)** — Deutsche Post — Berlin, Germany
- `74522106` **Minijob/ Aushilfe - Postbote für Pakete und Briefe in Berlin Buch (m/w/d)** — Deutsche Post — Berlin, Germany
- `74521615` **Aushilfsjob auf Abrufbasis / Postbote in Berlin Mahlow (m/w/d)** — Deutsche Post — Brandenburg, Germany, Blankenfelde-Mahlow, Germany
- `74521402` **Paketzusteller (m/w/d) in Berlin-Neukölln** — Deutsche Post — Berlin, Germany, Neukölln, Berlin, Germany
- `74520943` **Paketzusteller in Berlin Reinickendorf (m/w/d)** — Deutsche Post — Berlin, Germany
- `74520778` **Postbote für Briefe und Pakete in Berlin-Kaulsdorf (m/w/d)** — Deutsche Post — Brandenburg, Germany
- `74520768` **Postbote für Briefe in Berlin-Lichterfelde (m/w/d)** — Deutsche Post — Berlin, Germany
- `74520614` **Paketzusteller (m/w/d) in Berlin Marzahn** — Deutsche Post — Marzahn-Hellersdorf, Berlin, Germany


### `data scientist` (top 10 of 20)
- `75390445` **Staff Data Scientist, Growth** — HelloFresh — Toronto, ON, Canada
- `75390433` **Senior Data Scientist, Risk and Fraud Management, Growth Alliance** — HelloFresh — Masovian Voivodeship, Poland
- `75390287` **Senior Data Scientist, Menu Personalization** — HelloFresh — Masovian Voivodeship, Poland
- `75390238` **Senior Data Scientist, Communications Tribe, Growth Alliance (f/m/x)** — HelloFresh — Masovian Voivodeship, Poland
- `75390201` **Senior Data Scientist, Growth** — HelloFresh — Toronto, ON, Canada
- `75389990` **Senior Data Scientist, Growth Alliance (m/f/d)** — HelloFresh — Masovian Voivodeship, Poland
- `74947143` **Staff Data Scientist (AI & ML)** — Delivery Hero — Dubai - United Arab Emirates
- `74814181` **Werkstudent (d/m/w): Data Scientist im Bereich Supply Chain** — Airbus — Manching, Germany
- `74802582` **Senior Data Scientist** — Forto — Berlin, Germany
- `74766741` **Data Scientist for Pricing and Underwriting** — Allianz — Milan, Italy


### `junior` (top 10 of 20)
- `76124368` **Junior Sales Manager (w/m/div.) für Sicherheitssysteme im Außendienst (Region NRW)** — Bosch — Bielefeld, Germany
- `76124343` **FT Junior for HS & Export Compliance (Temporary position)** — Bosch — Belgrade, Serbia
- `76109597` **Junior Buying Assistance Coordinator - 1 year contract** — Mytheresa — Munich, Germany
- `76106598` **Data Governance Specialist (Junior / mid-level) (m/f/x)** — Allianz — Munich, Germany
- `76092990` **Chef de produit junior** — Beiersdorf — Paris, France
- `76029355` **Junior Analyst - Tax Compliance** — Delivery Hero — Barcelona, Spain
- `75992725` **Coordinador/a Junior Mantenimiento Industrial** — PepsiCo — Spain, Alcantarilla, Murcia, Spain
- `75990019` **(Junior) KYC Operations Expert (m/w/d) - deutschsprachig** — Scalable Capital — Berlin, Germany
- `75990015` **(Junior) Anti-Financial Crime Expert (m/f/x) - German speaking** — Scalable Capital — Berlin, Germany
- `75989640` **Accounts Payable Junior Accountant** — Airbus — Coimbra, Portugal


### `remote` (top 10 of 20)
- `73145254` **French Market | Remote Car Repair Assistance** — Bosch — Lisbon, Portugal
- `73024631` **Territory Account Manager - Remote** — Bosch — Philadelphia, PA, USA
- `73024622` **Technical Sales Engineer - Remote** — Bosch — Philadelphia, PA, USA
- `72942639` **Senior Machine Learning Scientist - Pricing (Open to Remote)** — Bertelsmann SE & Co. KGaA — New York, NY, USA
- `72491646` **SVP, Key Account Management (Remote, East or West Coast)** — Evotec SE — South San Francisco, CA, USA, Princeton, NJ, USA
- `72323478` **VP Business Development Discovery, East Coast (Remote)** — Evotec SE — Cambridge, MA, USA, Princeton, NJ, USA
- `72309726` **Technical Support Specialist for Remote Automotive Diagnostics (f/m/div.)** — Bosch — Aveiro District, Portugal
- `72194963` **Sr. Project Manager, Construction (Remote)** — Foot Locker — Multiple locations
- `72194362` **Customer Care Agent (Remote)** — Delivery Hero — Athens, Greece
- `72191621` **Territory Account Manager - Remote** — Bosch — New York County, NY, USA


### `software engineer` (top 10 of 20)
- `76156420` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156419` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156418` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156417` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156416` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156415` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156414` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156410` **Custom Software Engineer** — Accenture — Hyderabad, Telangana, India
- `76156409` **Custom Software Engineer** — Accenture — Bengaluru, Karnataka, India
- `76156408` **Custom Software Engineer** — Accenture — Bengaluru, Karnataka, India

