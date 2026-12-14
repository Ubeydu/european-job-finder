# Phase 0 — language detection comparison

*10 curated samples comparing `langdetect` vs. `lingua-language-detector`. Per design-principles §1 (threshold over binary) and §5 (multi-signal reconciliation), we evaluate three axes: top-prediction accuracy, speed, and multi-language fidelity.*

`lingua` build time (one-time cost, **not** included in per-sample timing): **0.00s**.

Each sample's description is rendered to plain text and fed in full to both libraries (no truncation — earlier 1.5k-char cap was cutting off the French half of the ATR bilingual sample, breaking the multi-language test).

## Summary table

| ID | Org | Chars | Expected | langdetect top | langdetect ms | lingua top | lingua ms | lingua seg ms | lingua segments (first 8) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 66631419 | Flink Food | 5,622 | `en` | `en:0.9999975905200784` | 120.3 | `en` | 497.2 | 273.2 | en:948c, la:39c, en:934c, tl:17c, en:1768c, pt:19c, en:173c, nl:37c, … (+11 more) |
| 53597103 | New Yorker SE | 2,326 | `de` | `de:0.9999968884247231` | 3.1 | `de` | 32.7 | 69.9 | de:533c, is:20c, de:813c, ca:8c, de:670c, la:48c, de:136c, en:71c, … (+1 more) |
| 67022380 | Foot Locker | 2,271 | `nl` | `nl:0.9999963248241182` | 3.4 | `nl` | 10.6 | 87.3 | nl:83c, de:30c, nl:127c, de:18c, nl:217c, nb:7c, nl:913c, af:12c, … (+1 more) |
| 70071635 | Airbus | 9,668 | `en+fr` | `fr:0.7142836526756031` | 11.6 | `fr` | 25.8 | 375.2 | en:150c, fr:14c, en:215c, tl:6c, en:414c, fr:15c, la:26c, it:67c, … (+38 more) |
| 73322740 | PepsiCo | 1,407 | `en` | `en:0.9999949154291408` | 2.4 | `en` | 5.5 | 49.4 | en:186c, la:26c, en:90c, fr:16c, en:358c, es:66c, en:665c |
| 74767543 | Allianz | 2,497 | `fr` | `fr:0.999998096096943` | 2.8 | `fr` | 9.0 | 65.3 | fr:90c, nb:17c, fr:353c, nb:6c, fr:844c, sw:14c, fr:121c, bs:17c, … (+5 more) |
| 68146971 | Foot Locker | 2,077 | `it` | `it:0.9999983438793617` | 2.6 | `it` | 7.0 | 71.3 | it:1194c, en:20c, it:176c, sw:10c, it:86c, nb:5c, it:179c, pt:20c, … (+3 more) |
| 75683211 | Allianz | 4,526 | `es` | `es:0.9999958989336935` | 4.6 | `es` | 16.5 | 159.0 | es:448c, pt:137c, es:84c, ca:167c, es:494c, ms:64c, es:289c, pt:79c, … (+16 more) |
| 72506669 | Bosch | 3,080 | `sv` | `sv:0.9999953302434879` | 3.4 | `sv` | 14.2 | 95.1 | en:41c, sv:1398c, id:34c, sv:403c, en:15c, sv:55c, de:65c, en:15c, … (+3 more) |
| 74314515 | Delivery Hero | 2,034 | `hu` | `hu:0.9999982621201453` | 2.4 | `hu` | 6.2 | 43.6 | hu:1718c, ts:22c, hu:294c |

**Totals** across 10 samples: langdetect = 156.4ms, lingua single-best = 624.7ms, lingua multi-segment = 1289.3ms.

**Read the `lingua segments` column:** `en:1240c` means a 1,240-char segment classified as English. For a clean monolingual document expect one segment; for the bilingual ATR sample expect two or more.

## Per-sample details

### 66631419 — 'Senior Software Engineer - Web (m/f/d)' @ Flink Food

- **Expected:** `en` (Flink (Berlin) — software engineering role, clean English)
- **Snippet (first 300 chars):**

```
Company Description Flink is the leading quick commerce player in Europe. We are on a mission to give people back time: You can order your groceries through our app and we deliver to your doorstep in minutes. We carry 2,500 products with a focus on the leading brands in each category. We aim for sus
```

- **langdetect** ranked predictions (top 3):
  - `en` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `en` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `en` @ chars 0–948 (948 chars):
    > Company Description Flink is the leading quick commerce player in Europe. We are on a mission to give people back time: ...
  - `la` @ chars 948–987 (39 chars):
    > Description Architect & Build: Design, ...
  - `en` @ chars 987–1921 (934 chars):
    > develop, and operate resilient, high-performance, and secure web experiences using technologies like Vue.js, Node.js, Ty...
  - `tl` @ chars 1921–1938 (17 chars):
    > in testing, code ...
  - `en` @ chars 1938–3706 (1768 chars):
    > quality, and frontend architecture within your team. You will lead code reviews, mentor other engineers, and raise the b...
  - `pt` @ chars 3706–3725 (19 chars):
    > end-to-end, mentor ...
  - `en` @ chars 3725–3898 (173 chars):
    > other engineers, and drive quality improvements within a team. Experience with modern development practices including CI...
  - `nl` @ chars 3898–3935 (37 chars):
    > E2E), and observability for frontend ...
  - `fr` @ chars 3935–3973 (38 chars):
    > applications. Excellent communication ...
  - `en` @ chars 3973–3996 (23 chars):
    > skills and the ability ...
  - `it` @ chars 3996–4011 (15 chars):
    > to collaborate ...
  - `en` @ chars 4011–4903 (892 chars):
    > effectively with cross-functional partners including Product, Design, and Marketing. AI-assisted development experience ...
  - `so` @ chars 4903–5017 (114 chars):
    > 30 days A mobility budget of 35 EUR per month for Deutschland Ticket subsidy A discount on your Urban Sports Club ...
  - `en` @ chars 5017–5073 (56 chars):
    > membership Attractive company pension options Unlimited ...
  - `it` @ chars 5073–5086 (13 chars):
    > access to an ...
  - `en` @ chars 5086–5359 (273 chars):
    > e-learning and development platform, MyAcademy, including online German courses Online discounts with Corporate Benefits...
  - `de` @ chars 5359–5398 (39 chars):
    > Berlin - lots of delicious lunch spots ...
  - `en` @ chars 5398–5538 (140 chars):
    > available within short walking distance It is our commitment that every applicant will be evaluated according to their s...
  - `da` @ chars 5538–5622 (84 chars):
    > age, gender identity, ethnicity, sexual orientation, disability status, or religion....

### 53597103 — 'WERKSTUDENT* IM VERKAUF' @ New Yorker SE

- **Expected:** `de` (NEW YORKER — Werkstudent, clean German)
- **Snippet (first 300 chars):**

```
WERKSTUDENT* IM VERKAUF DAS SIND WIR „Dress for the moment.“ ist mehr als nur ein Slogan für uns. NEW YORKER macht Mode für echte Momente. Wir suchen Mitarbeiter mit Leidenschaft, Mut zu Innovationen und Spaß an Kreativität, die uns mit ihrer Persönlichkeit und Begeisterung vorantreiben und ständig 
```

- **langdetect** ranked predictions (top 3):
  - `de` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `de` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `de` @ chars 0–533 (533 chars):
    > WERKSTUDENT* IM VERKAUF DAS SIND WIR „Dress for the moment.“ ist mehr als nur ein Slogan für uns. NEW YORKER macht Mode ...
  - `is` @ chars 533–553 (20 chars):
    > kannst? Dann starte ...
  - `de` @ chars 553–1366 (813 chars):
    > jetzt deine Karriere in einer der schönsten Branchen der Welt! Unsere Stores sind das Aushängeschild von NEW YORKER. Hie...
  - `ca` @ chars 1366–1374 (8 chars):
    > UNS Als ...
  - `de` @ chars 1374–2044 (670 chars):
    > inhabergeführtes Unternehmen mit über 1.200 Filialen in 47 Ländern weltweit und Hauptsitz in Braunschweig vereint NEW YO...
  - `la` @ chars 2044–2092 (48 chars):
    > im Text die männliche Form. Aber NEW YORKER ist ...
  - `de` @ chars 2092–2228 (136 chars):
    > offen für alle Menschen, die zu unserem Unternehmenserfolg beitragen möchten. SO SIND WIR ERREICHBAR NEW YORKER Zweite R...
  - `en` @ chars 2228–2299 (71 chars):
    > Recruiting-Team <phone redacted> - 9840 www.newyorker.de/Jobs Redaktionell ...
  - `de` @ chars 2299–2326 (27 chars):
    > empfohlener externer Inhalt...

### 67022380 — 'Assistant Manager - Foot Locker Enschede' @ Foot Locker

- **Expected:** `nl` (Foot Locker Enschede — Dutch (often mis-classified as German))
- **Snippet (first 300 chars):**

```
Overzicht Je kan geen betere plaats bedenken om te werken. Je geniet ervan je team te coachen en te leren hoe ze klanten een geweldige winkelervaring kunnen bezorgen en dit continu kunnen verbeteren, en je bent er nu klaar voor om het team te leiden op alle aspecten van de klantenervaring, waaronder
```

- **langdetect** ranked predictions (top 3):
  - `nl` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `nl` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `nl` @ chars 0–83 (83 chars):
    > Overzicht Je kan geen betere plaats bedenken om te werken. Je geniet ervan je team ...
  - `de` @ chars 83–113 (30 chars):
    > te coachen en te leren hoe ze ...
  - `nl` @ chars 113–240 (127 chars):
    > klanten een geweldige winkelervaring kunnen bezorgen en dit continu kunnen verbeteren, en je bent er nu klaar voor om he...
  - `de` @ chars 240–258 (18 chars):
    > te leiden op alle ...
  - `nl` @ chars 258–475 (217 chars):
    > aspecten van de klantenervaring, waaronder: het winkelmanagement, training, Human Resources, Visual Merchandising en bes...
  - `nb` @ chars 475–482 (7 chars):
    > je. Je ...
  - `nl` @ chars 482–1395 (913 chars):
    > prestaties worden gemeten aan de hand van je vermogen om de verkoop te stimuleren en de winstdoelen voor een specifieke ...
  - `af` @ chars 1395–1407 (12 chars):
    > aan ethiek, ...
  - `nl` @ chars 1407–2271 (864 chars):
    > normen en waarden, integriteit en vertrouwen Flexibele beschikbaarheid - waaronder avonden, weekenden en sommige feestda...

### 70071635 — 'ATR - Propulsion System Integration Expert' @ Airbus

- **Expected:** `en+fr` (ATR — bilingual English+French in same description)
- **Snippet (first 300 chars):**

```
Job Description: About us ATR is the world's number one aircraft manufacturer in regional aviation providing a new generation of turboprops. We are a joint venture between two European aeronautical heavyweights, Airbus and Leonardo. From the world’s largest cities, to our planet’s most remote region
```

- **langdetect** ranked predictions (top 3):
  - `fr` (probability 0.714)
  - `en` (probability 0.286)

- **lingua `compute_language_confidence_values`** (top 3):
  - `fr` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `en` @ chars 0–150 (150 chars):
    > Job Description: About us ATR is the world's number one aircraft manufacturer in regional aviation providing a new gener...
  - `fr` @ chars 150–164 (14 chars):
    > joint venture ...
  - `en` @ chars 164–379 (215 chars):
    > between two European aeronautical heavyweights, Airbus and Leonardo. From the world’s largest cities, to our planet’s mo...
  - `tl` @ chars 379–385 (6 chars):
    > in an ...
  - `en` @ chars 385–799 (414 chars):
    > innovative, sustainable and modern way. If you strive for excellence, are driven by ambition , trust and respect as we a...
  - `fr` @ chars 799–814 (15 chars):
    > our Propulsion ...
  - `la` @ chars 814–840 (26 chars):
    > System integration Expert ...
  - `it` @ chars 840–907 (67 chars):
    > to come onboard in our Engineering Directorate in Propulsion & Air ...
  - `en` @ chars 907–1201 (294 chars):
    > systems team : a team of 19 collaborators! Propulsion & Air systems team missions covers the full range of Engineering a...
  - `fr` @ chars 1201–1245 (44 chars):
    > dossier validation associated to Propulsion ...
  - `la` @ chars 1245–1301 (56 chars):
    > System integration including Propeller, thermal engine, ...
  - `fr` @ chars 1301–1330 (29 chars):
    > Nacelle ventilation and fire ...
  - `en` @ chars 1330–1516 (186 chars):
    > detection/extinguishing. Career Path : Expert Your Mission Lead or support Propulsion System Projects and design changes...
  - `fr` @ chars 1516–1535 (19 chars):
    > actions Propulsion ...
  - `en` @ chars 1535–1643 (108 chars):
    > teams’ technical deliverables validation : Specifications, SoW, Certification Program, Means of Compliance, ...
  - `fr` @ chars 1643–1666 (23 chars):
    > Concessions… Encourage ...
  - `en` @ chars 1666–1935 (269 chars):
    > cross sharing of information inside the Propulsion team Contribute to collaborators development and learnings (product k...
  - `da` @ chars 1935–1946 (11 chars):
    > budget for ...
  - `en` @ chars 1946–2355 (409 chars):
    > those activities Meet operators to share and explain ATR technical decisions Manage technical alignment with Propulsion ...
  - `la` @ chars 2355–2397 (42 chars):
    > System design, development or integration ...
  - `en` @ chars 2397–2431 (34 chars):
    > Good knowledge of CS/FAR 25, Part ...
  - `lv` @ chars 2431–2478 (47 chars):
    > 21, V&V processes. Team spirit, Collaborative, ...
  - `en` @ chars 2478–3811 (1333 chars):
    > open-minded, pro-active Rigor and ability to deliver clear and synthetic analyses Strong negotiation and persuasion skil...
  - `da` @ chars 3811–3899 (88 chars):
    > age, gender, disability, sexual orientation or religious belief. A propos d'ATR ATR est ...
  - `fr` @ chars 3899–5232 (1333 chars):
    > le premier constructeur mondial d'avions régionaux et propose une nouvelle génération de turbopropulseurs. Nous sommes u...
  - `en` @ chars 5232–5253 (21 chars):
    > Career Path : Expert ...
  - `fr` @ chars 5253–5410 (157 chars):
    > Votre mission Piloter ou supporter les changements de design et projets liés au système propulsif Valider les documents ...
  - `en` @ chars 5410–5463 (53 chars):
    > (Statements of Work), programmes de certification et ...
  - `fr` @ chars 5463–5488 (25 chars):
    > les moyens de conformité ...
  - `en` @ chars 5488–5510 (22 chars):
    > (Means of Compliance) ...
  - `fr` @ chars 5510–6509 (999 chars):
    > Assurer le support à la production, aux essais en vol, au troubleshooting, aux problématiques en service et à la gestion...
  - `eu` @ chars 6509–6539 (30 chars):
    > 25, du Part 21, des processus ...
  - `lv` @ chars 6539–6555 (16 chars):
    > V&V. Capacité à ...
  - `fr` @ chars 6555–6602 (47 chars):
    > communiquer avec différentes parties prenantes ...
  - `es` @ chars 6602–6632 (30 chars):
    > (internes / externes) dans un ...
  - `fr` @ chars 6632–8267 (1635 chars):
    > environnement multiculturel Esprit d’équipe, sens de la collaboration, autonomie, proactivité, ouverture d’esprit Rigueu...
  - `la` @ chars 8267–8300 (33 chars):
    > distinction d'origine sociale et ...
  - `fr` @ chars 8300–8413 (113 chars):
    > culturelle, d'âge, de sexe, de handicap, d'orientation sexuelle ou de croyance religieuse . This job requires an ...
  - `en` @ chars 8413–8640 (227 chars):
    > awareness of any potential compliance risks and a commitment to act with integrity, as the foundation for the Company’s ...
  - `la` @ chars 8640–8656 (16 chars):
    > Permanent ----- ...
  - `fr` @ chars 8656–8774 (118 chars):
    > Classe Emploi (France): Classe G14 Experience Level: Professional Job Family: Powerplant and Propulsion <JF-EN-EI> By ...
  - `en` @ chars 8774–8990 (216 chars):
    > submitting your CV or application you are consenting to Airbus using and storing information about you for monitoring pu...
  - `lt` @ chars 8990–9021 (31 chars):
    > Airbus. Airbus is committed to ...
  - `en` @ chars 9021–9174 (153 chars):
    > achieving workforce diversity and creating an inclusive working environment. We welcome all applications irrespective of...
  - `da` @ chars 9174–9250 (76 chars):
    > age, gender, disability, sexual orientation or religious belief. Airbus is, ...
  - `en` @ chars 9250–9668 (418 chars):
    > and always has been, committed to equal opportunities for all. As such, we will never ask for any type of monetary excha...

### 73322740 — 'Sales Representative ΟT Paros-Naxos' @ PepsiCo

- **Expected:** `en` (PepsiCo Greece — English-language role in Greek location)
- **Snippet (first 300 chars):**

```
Overview PepsiCo is home to some of the world’s most loved food and drink products. Making everyday favourites like Lay's, Quaker, Pepsi, Doritos and IVI Juice, to name a few. We have a phenomenal reputation for developing and launching products that our consumers love. We pride ourselves on being a
```

- **langdetect** ranked predictions (top 3):
  - `en` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `en` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `en` @ chars 0–186 (186 chars):
    > Overview PepsiCo is home to some of the world’s most loved food and drink products. Making everyday favourites like Lay'...
  - `la` @ chars 186–212 (26 chars):
    > phenomenal reputation for ...
  - `en` @ chars 212–302 (90 chars):
    > developing and launching products that our consumers love. We pride ourselves on being an ...
  - `fr` @ chars 302–318 (16 chars):
    > excellent place ...
  - `en` @ chars 318–676 (358 chars):
    > to work and have recently won The Top Employer award for Greece. On a larger scale, PepsiCo produces the world’s largest...
  - `es` @ chars 676–742 (66 chars):
    > – paros - naxos Responsibilities • Implements the Sales plans for ...
  - `en` @ chars 742–1407 (665 chars):
    > assigned accounts / area• Develops & maintains effective relationship with all account personnel at store level• Reports...

### 74767543 — 'Conseiller Commercial en Protection Sociale Expérimenté H/F ' @ Allianz

- **Expected:** `fr` (Allianz France — Conseiller Commercial, clean French)
- **Snippet (first 300 chars):**

```
Vous souhaitez rejoindre le 1er réseau salarié multi-spécialiste en Gestion de Patrimoine et en Protection Sociale ? Nous recherchons un/une Conseiller(e) ayant une expérience significative dans l’idéal au moins 3 ans dans le domaine de la Protection Sociale et une très bonne maitrise des solutions 
```

- **langdetect** ranked predictions (top 3):
  - `fr` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `fr` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `fr` @ chars 0–90 (90 chars):
    > Vous souhaitez rejoindre le 1er réseau salarié multi-spécialiste en Gestion de Patrimoine ...
  - `nb` @ chars 90–107 (17 chars):
    > et en Protection ...
  - `fr` @ chars 107–460 (353 chars):
    > Sociale ? Nous recherchons un/une Conseiller(e) ayant une expérience significative dans l’idéal au moins 3 ans dans le d...
  - `nb` @ chars 460–466 (6 chars):
    > en se ...
  - `fr` @ chars 466–1310 (844 chars):
    > déplacant au domicile ou sur le lieu de travail de leurs clients et un conseil personnalisé avec une méthode de vente ba...
  - `sw` @ chars 1310–1324 (14 chars):
    > (OAV) Allianz ...
  - `fr` @ chars 1324–1445 (121 chars):
    > propose des solutions personnalisées et adaptées et s'appuie sur toutes les expertises du Groupe et de leurs partenaires...
  - `bs` @ chars 1445–1462 (17 chars):
    > (UNIM, UNICED…). ...
  - `fr` @ chars 1462–1928 (466 chars):
    > Quels sont nos avantages ? - Un parcours d’intégration opérationnelle pour gagner en expertise sur nos gammes de produit...
  - `es` @ chars 1928–1935 (7 chars):
    > de vos ...
  - `fr` @ chars 1935–2299 (364 chars):
    > compétences tout au long de votre carrière avec des formations diplômantes (Skema) Et maintenant Vous souhaitez rejoindr...
  - `sw` @ chars 2299–2315 (16 chars):
    > ! Chez Allianz, ...
  - `fr` @ chars 2315–2497 (182 chars):
    > nous sommes convaincus de la valeur et de la richesse apportée par toutes les diversités, et nous encourageons les colla...

### 68146971 — 'Addetto / a Vendita' @ Foot Locker

- **Expected:** `it` (Foot Locker Italy — Addetto Vendita, clean Italian)
- **Snippet (first 300 chars):**

```
Panoramica I nostri Stripers sono il cuore pulsante della nostra attività! Per essere un CX Team Member di Foot Locker devi essere appassionato di servizio al cliente e di creare un'esperienza eccezionale all’interno del negozio. Contribuirai a mantenere un'atmosfera energica che favorisce connessio
```

- **langdetect** ranked predictions (top 3):
  - `it` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `it` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `it` @ chars 0–1194 (1194 chars):
    > Panoramica I nostri Stripers sono il cuore pulsante della nostra attività! Per essere un CX Team Member di Foot Locker d...
  - `en` @ chars 1194–1214 (20 chars):
    > team in un ambiente ...
  - `it` @ chars 1214–1390 (176 chars):
    > frenetico. Qualifiche Hai: Idealmente un po' di esperienza in un lavoro a contatto con il pubblico. Passione per un ecce...
  - `sw` @ chars 1390–1400 (10 chars):
    > Una buona ...
  - `it` @ chars 1400–1486 (86 chars):
    > conoscenza dell’italiano e dell'inglese. Voglia di imparare. Sei: Energic*, sicur* di ...
  - `nb` @ chars 1486–1491 (5 chars):
    > te e ...
  - `it` @ chars 1491–1670 (179 chars):
    > dinamic*. Appassionato di creare connessioni con i clienti. Impegnato a offrire un'esperienza al cliente di livello mond...
  - `pt` @ chars 1670–1690 (20 chars):
    > ambiente inclusivo. ...
  - `it` @ chars 1690–1890 (200 chars):
    > Appassionato di moda e sneakers. Dovrai stare in piedi per la maggior parte del tuo turno, oltre a inginocchiarti, china...
  - `sw` @ chars 1890–1904 (14 chars):
    > i 14 chili. È ...
  - `it` @ chars 1904–2077 (173 chars):
    > richiesto lavorare di sera, nei fine settimana e durante le festività. Di tanto in tanto sarà necessario viaggiare. Il l...

### 75683211 — 'Asesor/a Comercial' @ Allianz

- **Expected:** `es` (Allianz Spain — Asesor Comercial, clean Spanish)
- **Snippet (first 300 chars):**

```
Allianz es una compañía dinámica en continua transformación donde tu opinión importa y donde tú eres parte y protagonista del cambio. Escuchamos y valoramos nuevas ideas alineadas con nuestro propósito que nos impulsan a seguir siendo el #EmployerOfChoice #4all. ¿Te gustaría trabajar en la empresa d
```

- **langdetect** ranked predictions (top 3):
  - `es` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `es` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `es` @ chars 0–448 (448 chars):
    > Allianz es una compañía dinámica en continua transformación donde tu opinión importa y donde tú eres parte y protagonist...
  - `pt` @ chars 448–585 (137 chars):
    > Norte para desarrollar tus funciones en el área comercial, en la sucursal de Álava. ¿Qué es lo que harás en Allianz? Ges...
  - `es` @ chars 585–669 (84 chars):
    > mediadores asignados y captación, mantenimiento de cartera. Fomentar venta cruzada, ...
  - `ca` @ chars 669–836 (167 chars):
    > elaborar planes de negocio, fomentar digitalización y profesionalización de la red. Contribuir al crecimiento global de ...
  - `es` @ chars 836–1330 (494 chars):
    > Formación Académica Universitaria o Formación Profesional Superior finalizada correctamente (deseable). Al menos 5 años ...
  - `ms` @ chars 1330–1394 (64 chars):
    > da la entrada a descuentos exclusivos solo por formar parte del ...
  - `es` @ chars 1394–1683 (289 chars):
    > equipo. Cuidarte a ti y a los tuyos es nuestra prioridad, por ello podrás contratar tus seguros a precios especiales par...
  - `pt` @ chars 1683–1762 (79 chars):
    > para comida y teletrabajo en todo el territorio y con menús de alta calidad en ...
  - `es` @ chars 1762–2167 (405 chars):
    > los edificios de BCN y MAD. Además contamos con Clubes deportivos y el evento deportivo más esperado cada 4 años: nuestr...
  - `en` @ chars 2167–2255 (88 chars):
    > You Learn, We Pay: tú eliges, te acompañamos. Cuidas tu bienestar con Wellhub (app para ...
  - `es` @ chars 2255–2499 (244 chars):
    > mantenerte activo). ¿Una pausa saludable? Tienes fruta y snacks gratuitos en la oficina. ¿Te apetece cambiar de país? Pu...
  - `it` @ chars 2499–2535 (36 chars):
    > con equilibrio, Allianz es para ti. ...
  - `es` @ chars 2535–2701 (166 chars):
    > ¿Sabías que tenemos beneficios adicionales para empleados/as con discapacidad y/o que tengan algún familiar directo con ...
  - `pt` @ chars 2701–2758 (57 chars):
    > gratuito durante el proceso de gestión del certificado y ...
  - `es` @ chars 2758–2952 (194 chars):
    > más horas de permiso, si eres tú el que tiene discapacidad y nos la acreditas recibirás 1500€ en tu primera nómina. 9696...
  - `pt` @ chars 2952–3001 (49 chars):
    > completa | Indefinido El Grupo Allianz es una de ...
  - `es` @ chars 3001–3110 (109 chars):
    > las compañías de seguros y gestión de activos más confiables del mundo. El cuidado por nuestros/as empleados/...
  - `et` @ chars 3110–3118 (8 chars):
    > as, sus ...
  - `es` @ chars 3118–3512 (394 chars):
    > ambiciones, sueños y desafíos es lo que nos hace un empleador único. Juntos/as, podemos crear un entorno donde todos/as ...
  - `pt` @ chars 3512–3583 (71 chars):
    > constantemente oportunidades iguales para todos/as. La base de esto es ...
  - `es` @ chars 3583–4169 (586 chars):
    > nuestro lugar de trabajo inclusivo, donde las personas y el rendimiento importan y donde se cultiva una cultura basada e...
  - `pt` @ chars 4169–4192 (23 chars):
    > cultura corporativa de ...
  - `sw` @ chars 4192–4331 (139 chars):
    > Allianz. Una manera de lograr esto es la rotación regular de los/as ejecutivos/as de Allianz entre funciones, entidades ...
  - `es` @ chars 4331–4526 (195 chars):
    > geográficas. Por lo tanto, la empresa espera de sus empleados/as una apertura general y una alta motivación para cambiar...

### 72506669 — 'Plant Controller på Bosch Home Comfort' @ Bosch

- **Expected:** `sv` (Bosch Sweden — Plant Controller, Swedish)
- **Snippet (first 300 chars):**

```
Företagsbeskrivning Bosch Home Comfort i Tranås utvecklar, tillverkar och säljer avancerade värmepumpar som tar tillvara på energin från naturens egna resurser – berg, vatten och luft. I Tranås finns både vår produktionsenhet och vårt kompetens‑ och utvecklingscenter, där vi ständigt strävar efter a
```

- **langdetect** ranked predictions (top 3):
  - `sv` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `sv` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `en` @ chars 0–41 (41 chars):
    > Företagsbeskrivning Bosch Home Comfort i ...
  - `sv` @ chars 41–1439 (1398 chars):
    > Tranås utvecklar, tillverkar och säljer avancerade värmepumpar som tar tillvara på energin från naturens egna resurser –...
  - `id` @ chars 1439–1473 (34 chars):
    > SAP (ERP, BW), Excel och Power BI ...
  - `sv` @ chars 1473–1876 (403 chars):
    > samt kunskap om intern IT‑infrastruktur. Kunskaper i svenska språket. Personliga egenskaper Du är en kommunikativ och en...
  - `en` @ chars 1876–1891 (15 chars):
    > Home Comfort i ...
  - `sv` @ chars 1891–1946 (55 chars):
    > Sverige Tranås, vackert beläget vid den idylliska sjön ...
  - `de` @ chars 1946–2011 (65 chars):
    > Sommen och omgiven av skogar och naturreservat, är hem för Bosch ...
  - `en` @ chars 2011–2026 (15 chars):
    > Home Comfort i ...
  - `sv` @ chars 2026–2431 (405 chars):
    > Sverige. Här arbetar över 600 medarbetare inom produktion samt forskning och utveckling av innovativa värmelösningar för...
  - `da` @ chars 2431–2441 (10 chars):
    > eller tid ...
  - `sv` @ chars 2441–3080 (639 chars):
    > för familj och fritidsintressen. Hos oss blir du en del av en arbetsplats som värdesätter individualitet, öppenhet och t...

### 74314515 — 'Shift Manager' @ Delivery Hero

- **Expected:** `hu` (Delivery Hero Hungary — Shift Manager, Hungarian (non-Indo-European))
- **Snippet (first 300 chars):**

```
Cég leírása A foodora, a Delivery Hero Group része, mely a világ úttörő kézbesítési platformja. Küldetésünk, hogy fantasztikus rendelési élményt nyújtsunk– gyorsan, egyszerűen és egészen az ajtóig. Világszerte több, mint 70 országban működünk. A Delivery Hero Group székhelye Berlinben, Németországba
```

- **langdetect** ranked predictions (top 3):
  - `hu` (probability 1.000)

- **lingua `compute_language_confidence_values`** (top 3):
  - `hu` (confidence 1.000)
  - `af` (confidence 0.000)
  - `sq` (confidence 0.000)

- **lingua `detect_multiple_languages_of`** (segmented):
  - `hu` @ chars 0–1718 (1718 chars):
    > Cég leírása A foodora, a Delivery Hero Group része, mely a világ úttörő kézbesítési platformja. Küldetésünk, hogy fantas...
  - `ts` @ chars 1718–1740 (22 chars):
    > havi foodora kuponok. ...
  - `hu` @ chars 1740–2034 (294 chars):
    > Belső szabályzat szerint plusz szabadnapok. A foodoránál támogatjuk a befogadó vállalati kultúrát, mert hiszünk abban, h...

