# Issue #94 — Pre-fix baseline (frozen "before" state)

Captured 2026-05-21, before any code change for [#94](https://github.com/Ubeydu/imaginejobs/issues/94). The fix lives on branch `fix/fts5-word-bag-94`; this file records what the candidate sees at `http://localhost:8002/?q=<query>` on that branch BEFORE any sanitizer / retrieval change has been made. Re-run the same eight queries after the code change and diff against this file.

**Captured by**: hand-taken screenshots of the live UI; transcribed into this file by Claude. Each query was run with the EN language filter explicitly removed at page load, so these are all-languages results (the default EN filter is auto-applied on a cold page load — the candidate's first action was to clear it).

**Environment**: worktree `imaginejobs-wt-fts5-word-bag-94` at branch `fix/fts5-word-bag-94`. App on port 8002. Corpus snapshot 2026-05-09.

**What's in scope for capture per result**: rank, organization, location chip(s), seniority chip, work-mode chip, language chip, title, listing id, role-path breadcrumb if shown, compensation if shown, description preview (truncated as the UI shows). Clustered cards are noted with their `+N similar — varying by …` label.

**What's NOT captured** (out of viewport in the screenshots, or not relevant for #94 diff): score breakdowns, hints engine output, page-2+ rows, the `MARK APPLIED` / `READ MORE` controls.

---

## Q1 — `strategic technology lead`

The named must-pass from #94. Pre-fix expectation: target listing (Strategic Technology Lead at Airbus, id 77693833) wins rank 1, but the top results include several tangential matches.

- **Results banner**: `614 jobs` — page 1 of 31
- **Filter sidebar — Country counts**: Germany 127 / Spain 104 / United Kingdom 90 / France 38 / Netherlands 38 / Poland 29 / (show all 24)
- **Filter sidebar — Role counts**: Software & Data Engineering 27 / Data & Analytics 17 / Industrial / Manufacturing Engineering 6 / Sales / Account Management 33 / Customer Service & Support 4 / Marketing & Product Management 21 / (show all 22)
- **Filter sidebar — Language counts**: German 0 / English 437 / French 1 / Spanish 0 / Dutch 0 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Airbus | Paris, France · 3 countries | CXO | On-site | EN | Strategic Technology Lead (D/F/M) | 77693833 | The intended target |
| 2 | Deutsche Post | Milton Keynes, UK | Senior | On-site | EN | Insurance Enterprise Architect | 77553310 | Off-topic — "technology strategy" mentioned in body |
| 3 | Kyndryl | London, UK | VP | On-site | EN | Kyndryl Consult Partner - Hyperscaler, AWS | 77793154 | Clustered: `+1 similar — varying by title` |
| 4 | Bosch | Gerlingen, Germany | Director | On-site | EN | Project Leader Innovation and New Technologies at Bosch Management Consulting (f/m/div.) | 77676821 | Off-topic — leadership + technology words |
| 5 | Deutsche Post | Akershus Festning, Oslo, Norway | Director | On-site | EN | Country IT Director | 76611071 | Off-topic — "Technology and Leadership" in body |
| 6 | Allianz | Rotterdam, Netherlands · 2 countries | CXO | On-site | EN | Chief Data, Analytics & AI Officer | 77925990 | Off-topic — leadership / strategy phrasing |
| 7 | Ultimate.AI | — | Director | Remote | EN | Principal Value Architect | 77799271 | Off-topic — "lead" / "architect" in body |
| 8 | Accenture | Dublin, Ireland | Mid-senior | On-site | EN | Business Development Representative - Agency - French (CL11) | 77920396 | **Tangential match flagged in issue #94 body**. Role chip: `Sales / Account Management > Business Development` |

**Pre-fix verdict on Q1**: target wins rank 1 ✓ (correct), but ranks 2–8 are dominated by "technology" + "lead" word-bag matches in description body where neither the title nor the role-shape resembles Strategic Technology Lead. The named must-pass ("Business Development Representative" must drop out of top-10) is currently failing.

---

## Q2 — `engineering manager`

Two ultra-common words — exactly the bug class. Expect the page to be flooded with anything containing both "engineering" and "manager" anywhere.

- **Results banner**: `938 jobs` — page 1 of 47
- **Filter sidebar — Country counts**: Germany 245 / Spain 111 / France 106 / United Kingdom 101 / Romania 56 / Poland 38 / (show all 24)
- **Filter sidebar — Role counts**: Software & Data Engineering 59 / Data & Analytics 14 / Industrial / Manufacturing Engineering 28 / Sales / Account Management 31 / Customer Service & Support 4 / Marketing & Product Management 67 / (show all 22)
- **Filter sidebar — Language counts**: German 12 / English 566 / French 6 / Spanish 0 / Dutch 8 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Vinted | — | Director | On-site | EN | Engineering Manager, Trust & Safety | 77928622 | Compensation: €6,658 – €9,008 / monthly |
| 2 | Scalable Capital | Berlin, Germany | — | On-site | EN | Engineering Manager - Mobile Engineering (m/f/x) | 77260436 | Clustered: `+1 similar — varying by city` |
| 3 | Vinted | — | Director | On-site | EN | Engineering Manager, Service Ecosystem | 77260818 | Compensation: €6,658 – €9,008 / monthly |
| 4 | Delivery Hero | Berlin, Germany | Senior | On-site | EN | Senior Manager, Software Engineering - (Logistics, Time Estimations) | 77219912 | Clustered: `+1 similar — no field varies across them` |
| 5 | Airbus | Getafe, Madrid, Spain | Mid-senior | On-site | EN | Design Engineering Change Manager for Airbus Derivatives programs | 76840589 | Role chip: `General / Cross-Functional Management > Strategy / Transformation` |
| 6 | Airbus | Bucharest, Romania | Mid-senior | On-site | EN | IT Project Manager [Engineering Delivery Manager] | 76840656 | Role chip: `Project Management > Project Manager` |
| 7 | Airbus | Hamburg, Germany | Mid-senior | On-site | EN | Engineering Change Manager (d/f/m) for Cabin Retrofit Solution Engineering | 76840673 | Role chip: `General / Cross-Functional Management > Strategy / Transformation` |
| 8 | Autodesk | Oslo, Norway | Director | On-site | EN | Head of Engineering - Forma Design Apps | 77865491 | Title doesn't contain "manager"; body does |
| 9 | N26 | Berlin, Germany | Senior | On-site | EN | (title cut off — chip row only visible) | — | Below the fold |

**Pre-fix verdict on Q2**: top-3 (Vinted/Scalable Capital/Vinted) are real "Engineering Manager" titles ✓. Ranks 4–8 drift into "Senior Manager — Software Engineering", "Engineering Change Manager", "Head of Engineering" — adjacent-but-different roles where the two words appear but not as the candidate's intended phrase.

---

## Q3 — `product owner`

Same pattern as Q2: two ultra-common words. Expect noise.

- **Results banner**: `1,156 jobs` — page 1 of 58
- **Filter sidebar — Country counts**: Germany 311 / Spain 161 / United Kingdom 154 / Poland 60 / Netherlands 58 / France 51 / (show all 25)
- **Filter sidebar — Role counts**: Software & Data Engineering 116 / Data & Analytics 22 / Industrial / Manufacturing Engineering 11 / Sales / Account Management 63 / Customer Service & Support 11 / Marketing & Product Management 74 / (show all 22)
- **Filter sidebar — Language counts**: German 4 / English 725 / French 13 / Spanish 1 / Dutch 10 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Deutsche Post | Utrecht, Netherlands | Entry | On-site | NL | Junior Product Owner | 77552764 | Role: `Marketing & Product Management > Product Management`. Compensation: €3,600 – €4,500 / monthly |
| 2 | Allianz | Dublin, Ireland | Senior | On-site | EN | Product Owner | 77673143 | Exact title match |
| 3 | FlixBus | Berlin, Germany | Senior | On-site | EN | Senior Product Owner (m/f/d) | 76958505 | Role: `Marketing & Product Management > Product Management` |
| 4 | Bosch | Braga, Portugal | Mid-senior | On-site | EN | AI Product Owner / Business Analyst (f/m/div.) | 76988038 | |
| 5 | Deutsche Post | Utrecht, Netherlands | Mid-senior | On-site | NL | Product Owner | 76868561 | Role: `Marketing & Product Management > Product Management`. Compensation: €4,500 – €6,000 / monthly |
| 6 | Henkel | Düsseldorf, Germany | Internship | On-site | EN | Internship Product Owner | 76202588 | Role: `Marketing & Product Management > Product Management`. Compensation: €1,050 – €2,270 / monthly |
| 7 | Allianz | London, UK | Mid-senior | On-site | EN | Product Owner, Submission Ingestion Team (Sub Hub) | 76759174 | |
| 8 | Allianz | Guildford, UK | Director | On-site | EN | Asset, Configuration & Lifecycle Product Owner | 76958216 | |

**Pre-fix verdict on Q3**: surprisingly clean already — top-8 are all real Product Owner titles. The bug surfaces more weakly here because "Product Owner" as a two-word phrase happens to be the most common title shape for jobs containing both words. Still expect some improvement at deeper ranks but the top of page is reasonable.

---

## Q4 — `data scientist`

Standard role title — sanity baseline. Top results should already be clean today, and they must stay clean after the fix (no regression).

- **Results banner**: `163 jobs` — page 1 of 9
- **Filter sidebar — Country counts**: Germany 56 / Spain 18 / Portugal 14 / France 8 / Netherlands 6 / Lithuania 5 / (show all 18)
- **Filter sidebar — Role counts**: Software & Data Engineering 44 / Data & Analytics 43 / Industrial / Manufacturing Engineering 0 / Sales / Account Management 0 / Customer Service & Support 0 / Marketing & Product Management 9 / (show all 22)
- **Filter sidebar — Language counts**: German 5 / English 125 / French 1 / Spanish 0 / Dutch 0 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | Munich, Germany | Mid-senior | On-site | DE | Data Scientist in Advanced Analytics (m/w/d) | 77341412 | Role: `Data & Analytics > Data Scientist` |
| 2 | Allianz | Puteaux, France | Internship | On-site | FR | Data Scientist F/H - Alternance | 77341484 | |
| 3 | Zalando | Dortmund, Germany | Senior | On-site | EN | Senior Applied Scientist - Network Behaviour (all genders) | 77907081 | Title doesn't include "Data"; body does |
| 4 | Bosch | Lisbon, Portugal | Mid-senior | On-site | EN | Data Scientist (f/m/div.) | 77298352 | Role: `Data & Analytics > Data Scientist` |
| 5 | Kyndryl | Madrid, Spain | Mid-senior | On-site | EN | Data Scientist | 77307986 | Role: `Data & Analytics > Data Scientist` |
| 6 | Airbus | Getafe, Madrid, Spain | Mid-senior | On-site | EN | Big Data Scientist for the Services Analytics Plateau | 77198707 | Role: `Data & Analytics > Data Scientist` |
| 7 | Ultimate.AI | Lisbon, Portugal | Internship | Remote | EN | ML Scientist Intern | 77498566 | Title doesn't include "Data"; body does |
| 8 | Parloa | Berlin, Germany | Senior | On-site | EN | Principal Applied Scientist | 77784230 | Title doesn't include "Data"; body does |

**Pre-fix verdict on Q4**: top-8 is mostly clean — ranks 3, 7, 8 ("Senior Applied Scientist", "ML Scientist Intern", "Principal Applied Scientist") are description-only matches where "data" appears in the body but the title is about a different (adjacent) role. Whether these should rank above pure "Data Scientist" titles like rank 5 is debatable; after the fix we expect those three to slide down.

---

## Q5 — `python`

**Single-word regression check**. The fix only affects 2+ word queries. The single-word path through the sanitizer is unchanged. Top results after the fix should be identical (or trivially re-ranked by the composite scorer if anything in DLU shifted; they shouldn't).

- **Results banner**: `1,011 jobs` — page 1 of 51
- **Filter sidebar — Country counts**: Germany 412 / Spain 119 / France 65 / United Kingdom 58 / Portugal 53 / Poland 38 / (show all 25)
- **Filter sidebar — Role counts**: Software & Data Engineering 173 / Data & Analytics 81 / Industrial / Manufacturing Engineering 3 / Sales / Account Management 1 / Customer Service & Support 2 / Marketing & Product Management 4 / (show all 22)
- **Filter sidebar — Language counts**: German 48 / English 547 / French 27 / Spanish 2 / Dutch 6 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Scalable Capital | Berlin, Germany | Mid-senior | On-site | EN | AI Software Engineer - Python (m/f/x) | 77511189 | Clustered: `+1 similar — varying by city` |
| 2 | FlixBus | Berlin, Germany | Senior | On-site | EN | Senior Python Engineer (m/f/d) - Network Planning | 76958508 | |
| 3 | Sonova Group | Berlin, Germany | Mid-senior | On-site | EN | Lead HR Product Engineer (React & Python &#124; AI-Driven Development) (m/f/d) | 76799047 | |
| 4 | BASF | Ludwigshafen, Germany | Internship | On-site | DE | Praktikum Zweiphasige Druckentlastungssysteme in Python (m/w/d) | 76502225 | |
| 5 | Vinted | — | Senior | On-site | EN | Senior Python Automation Engineer, Back Office | 76643323 | Compensation: €4,817 – €6,517 / monthly |
| 6 | Bosch | Reutlingen, Germany | Internship | On-site | EN | Internship - C#/Python Test Automation Engineering for the Bosch Airbag Project | 74741133 | |
| 7 | Allianz | Bucharest, Romania | Associate | On-site | EN | Actuarial Specialist L&H with Python | 74786715 | Role: `Insurance & Compliance > Actuarial`. Clustered: `+2 similar — varying by title, seniority` |
| 8 | Sonova Group | Warsaw, Poland | Mid-senior | On-site | EN | Software Engineer - Tools and Infrastructure (Python) | 73984599 | |
| 9 | Bosch | Stuttgart, Germany | Internship | On-site | DE | (title cut off — chip row only visible) | — | Below the fold |

**Pre-fix verdict on Q5**: clean — every visible result has "Python" in the title. This is exactly what we expect from a single-word query and we expect IDENTICAL ordering after the fix (the sanitizer's single-word branch isn't changing).

---

## Q6 — `kubernetes engineer`

Two-word technical query. Expect the bug to surface in a milder form than Q1 — both words are technical so the noise has a smaller surface area than "manager" / "lead", but description-only matches where "kubernetes" and "engineer" are in separate paragraphs should still appear.

- **Results banner**: `268 jobs` — page 1 of 14
- **Filter sidebar — Country counts**: Germany 85 / Spain 21 / United Kingdom 21 / Netherlands 16 / Portugal 16 / Poland 14 / (show all 20)
- **Filter sidebar — Role counts**: Software & Data Engineering 145 / Data & Analytics 1 / Industrial / Manufacturing Engineering 1 / Sales / Account Management 1 / Customer Service & Support 1 / Marketing & Product Management 1 / (show all 22)
- **Filter sidebar — Language counts**: German 3 / English 171 / French 1 / Spanish 0 / Dutch 8 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | Barcelona, Spain | Mid-senior | On-site | EN | IT Service Engineer | 77653349 | Title doesn't say "Kubernetes"; body opens with "Kubernetes Cluster as a Service" |
| 2 | Autodesk | Dublin, Ireland | Senior | On-site | EN | Principal Cloud Software Engineer - Ireland | 77865558 | Title doesn't say "Kubernetes"; body mentions Kubernetes |
| 3 | Allianz | Budapest, Hungary | Senior | On-site | EN | Senior Kubernetes & DevOps Engineer | 74767166 | Role: `Software & Data Engineering > DevOps / Infrastructure / Security`. Pure phrase match in title |
| 4 | FlixBus | Berlin, Germany | Senior | On-site | EN | Senior Python Engineer (m/f/d) - Network Planning | 76958508 | Title doesn't say "Kubernetes"; body mentions it |
| 5 | Bosch | Budapest, Hungary | Mid-senior | On-site | EN | MES Application Engineer (Manufacturing & Traceability Systems) | 77207863 | Manufacturing role — Kubernetes likely in body as one of many tools |
| 6 | Ultimate.AI | Kraków, Poland | Senior | On-site | EN | Senior Platform Engineer - Zendesk Deploy Team | 77222597 | Role: `Software & Data Engineering > DevOps / Infrastructure / Security` |
| 7 | Infineon Technologies | — | Mid-senior | On-site | EN | AI DevOps Engineer (f/m/div) | 77636170 | Role: `Software & Data Engineering > DevOps / Infrastructure / Security` |
| 8 | Rheinmetall AG | Bremen, Germany | Mid-senior | On-site | DE | Test / QA Software Engineer (m/w/d) | 76423099 | German body mentions "Kubernetes-basierten Umgebungen" |

**Pre-fix verdict on Q6**: rank 3 is the genuine "Senior Kubernetes & DevOps Engineer" — but it's at rank 3, not rank 1. Ranks 1–2 ("IT Service Engineer", "Principal Cloud Software Engineer") are descriptions that happen to lead with Kubernetes context. Rank 4 (Senior Python Engineer) is the same Flixbus listing that appears at rank 2 in Q5. After the fix, the genuine "Kubernetes Engineer"-shaped titles should rise toward the top.

---

## Q7 — `Werkstudent Marketing` (German)

German two-word query. "Werkstudent" is the German term for working-student / intern. "Marketing" is universal. Tests that the fix works with German vocabulary, and confirms that the trigram tokenizer + phrase semantics don't degrade for non-English text.

- **Results banner**: `50 jobs` — page 1 of 3
- **Filter sidebar — Country counts**: Germany 46 / Netherlands 3 / France 1
- **Filter sidebar — Role counts**: Software & Data Engineering 0 / Data & Analytics 3 / Industrial / Manufacturing Engineering 0 / Sales / Account Management 0 / Customer Service & Support 0 / Marketing & Product Management 0 / (show all 22)
- **Filter sidebar — Language counts**: German 18 / English 2 / French 0 / Spanish 0 / Dutch 0 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Generali | Aachen, Germany | Internship | On-site | DE | Werkstudent (m/w/d) Employer Branding, Social Media Marketing & Content Creation | 76924612 | Both words in title |
| 2 | Airbus | Hamburg, Germany | — | On-site | DE | Werkstudent (d/m/w) A320 Value Stream Management - Chief Industrial Communications Strategy | 77959721 | "Werkstudent" in title but title is NOT a marketing role; "Marketing" not in title — must be in body |
| 3 | Bosch | Kusterdingen, Germany | Internship | On-site | DE | Werkstudent im Bereich Marketing und Kommunikation (w/m/div.) | 76653696 | Both words in title — genuine match |
| 4 | BASF | Ludwigshafen, Germany | Internship | On-site | DE | Werkstudent Digital Marketing & Content (m/w/d) | 76467746 | Both words in title — genuine match |
| 5 | E.ON | Berlin, Germany | Internship | On-site | DE | Werkstudent Employee Experience - SAP Concur (w/m/d) | 77521611 | "Werkstudent" in title; "Marketing" must be in body |
| 6 | BASF | Trostberg, Germany | Internship | On-site | DE | Werkstudent:in Grafikdesign / Virtual Design / Content Creation (m/w/d) | 76109121 | "Werkstudent:in" in title; "Marketing" in body. Compensation: €1,643 / monthly |
| 7 | Picnic | Düsseldorf, Germany | Internship | On-site | DE | Marketing Werkstudent (m/w/d) | 74580270 | Both words in title — genuine match. Compensation: €15 – €16 / hourly |
| 8 | Picnic | Düsseldorf, Germany | Internship | On-site | DE | App Kampagnen Werkstudent (m/w/d) | 76134380 | "Werkstudent" in title; below the fold |

**Pre-fix verdict on Q7**: ranks 1, 3, 4, 7 are genuine "Werkstudent — Marketing" titles. Ranks 2, 5, 6 contain "Werkstudent" but the title role is something else (A320 strategy, SAP Concur, Grafikdesign) — "Marketing" is in body copy as adjacent context. After the fix, the four genuine matches should rise to the top of the page; the three description-only matches should slide.

---

## Q8 — `Chef de projet` (French)

French three-word phrase. The literal French for "project manager". Tests French language path. All three words individually are common — "chef" (head/chief), "de" (of), "projet" (project). Strict-phrase should dominate.

- **Results banner**: `101 jobs` — page 1 of 6
- **Filter sidebar — Country counts**: France 92 (only country shown above the fold)
- **Filter sidebar — Role counts**: Software & Data Engineering 0 / Data & Analytics 1 / Industrial / Manufacturing Engineering 17 / Sales / Account Management 1 / Customer Service & Support 0 / Marketing & Product Management 0 / (show all 22)
- **Filter sidebar — Language counts**: German 0 / English 0 / French 35 / Spanish 0 / Dutch 0 / Italian 0 / (show all 19)

| Rank | Org | Location | Seniority | Work mode | Lang | Title | id | Notes |
| ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Allianz | — | Internship | On-site | FR | Chef de projet & maîtrise d'ouvrage informatique (H/F) - Alternance | 77673130 | Exact phrase in title |
| 2 | Airbus | Marseille, France | Mid-senior | On-site | FR | FMRE - Chef de projet Bâtiments & Infrastructure Expérimenté Minor Works (H/F) | 77198729 | Exact phrase in title |
| 3 | Allianz | Puteaux, France | Internship | On-site | FR | Assistant Chef de Projet Web (H/F) - Alternance | 76958190 | Exact phrase in title (capitalization differs: "Projet") |
| 4 | Deutsche Post | Wissous, France | Mid-senior | On-site | FR | Chef de Projet Région (H/F) - CDI - Wissous (91) | 76555030 | Exact phrase in title |
| 5 | Airbus | Marseille, France | Mid-senior | On-site | EN | Building and Construction Project Leader (M/F) / Chef de projets Constructions Bâtiments (H/F) | 76587788 | Phrase in title (English+French bilingual title; "chef de projets" plural form) |
| 6 | Deutsche Post | Saint-Denis, France | Mid-senior | On-site | EN | Chef de projet Logistique (F/H) - La Plaine Saint-Denis (93) | 76389779 | Exact phrase in title (English-tagged JD but French title) |
| 7 | Bosch | Vénissieux, France | Mid-senior | On-site | FR | Chef de projet Bureau d'études (F/M/D) | 76124530 | Exact phrase in title |
| 8 | Airbus | Saint-Nazaire, France | Mid-senior | On-site | FR | Airbus Atlantic - Chef de Projet Travaux Neufs (All Gender) | 75890656 | Role: `Industrial / Manufacturing Engineering > Aerospace Engineering`. Exact phrase in title |

**Pre-fix verdict on Q8**: top-8 is already clean — every visible title contains "Chef de projet" (or the plural "Chef de projets"). This is the rare case where the current word-bag retrieval happens to work well because the three words "chef", "de", "projet" co-occur most often as the exact phrase. After the fix we expect identical or near-identical top-8 ordering (no regression).

---

## Summary — what to compare in the post-fix re-run

| Query | Pre-fix problem to fix | Post-fix pass criterion |
| --- | --- | --- |
| Q1 `strategic technology lead` | Rank-7+ tangential matches (incl. "Business Development Representative", #94's named example) | Top-10 contains only Strategic-Technology-Lead-shaped roles; "Business Development Representative" gone |
| Q2 `engineering manager` | Ranks 4–8 drift to adjacent roles ("Senior Manager — Software Engineering", "Engineering Change Manager", "Head of Engineering") | Top-10 contains genuine "Engineering Manager" titles |
| Q3 `product owner` | Top-8 already clean; expect deeper-rank improvement | No regression in top-8 |
| Q4 `data scientist` | Ranks 3, 7, 8 are description-only ("Applied Scientist", "ML Scientist Intern") | Either those move down, or no regression (acceptable either way — they're adjacent roles, not bad matches) |
| Q5 `python` | Top-8 clean (single-word query) | **Must be identical** — single-word branch isn't changing |
| Q6 `kubernetes engineer` | Rank 3 is genuine but ranks 1–2 are description-only Kubernetes-context jobs | "Senior Kubernetes & DevOps Engineer" rises toward rank 1 |
| Q7 `Werkstudent Marketing` | Ranks 2, 5, 6 contain Werkstudent + Marketing-in-body but title is different role | Genuine "Werkstudent Marketing" titles (ranks 1, 3, 4, 7) rise; description-only slides |
| Q8 `Chef de projet` | Top-8 already clean | No regression in top-8 |

Re-run identical eight queries after the fix lands. The re-run report goes alongside this file as `issue94_postfix.md`.
