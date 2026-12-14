# Phase 0 — outlier threshold calibration

_Source: `research/filtered_crawl/per_job/`. 22,464 valid non-empty descriptions analysed._

## How records are flagged

A record is flagged `artifact` if any of:
- contains `<title>` tag (real job descriptions never embed `<title>`)
- contains `<code>` block
- ≥50 unescaped JSON keys (`"key":`)
- ≥5 escaped JSON keys (`\"key\":`)
- ≥3 CSS custom properties (`--name:`)

These thresholds are deliberately conservative — they should fire on Redux-state / page-chrome / branding-data leaks but not on a job posting that incidentally mentions `"team": yes`.

## Artifact rate by length band

| Band | Count | % of corpus | Artifacts | Artifact rate |
|---|---:|---:|---:|---:|
| 0k–5k | 18,714 | 83.3% | 0 | 0.0% |
| 5k–10k | 3,305 | 14.7% | 0 | 0.0% |
| 10k–20k | 150 | 0.7% | 0 | 0.0% |
| 20k–30k | 0 | 0.0% | 0 | 0.0% |
| 30k–50k | 1 | 0.0% | 0 | 0.0% |
| 50k–80k | 0 | 0.0% | 0 | 0.0% |
| 80k–100k | 0 | 0.0% | 0 | 0.0% |
| 100k–120k | 0 | 0.0% | 0 | 0.0% |
| 120k–140k | 150 | 0.7% | 150 | 100.0% |
| 140k–200k | 142 | 0.6% | 142 | 100.0% |
| 200k+ | 2 | 0.0% | 2 | 100.0% |

**Read this table to find the cliff** — the band where artifact rate jumps from ~0% to high. That's the empirical threshold.

## Random samples per band (3 records each, five-point snippets)

Snippet positions: `head` = chars 0–250; `25%/50%/75%` = 500-char windows centred at those positions; `tail` = last 250 chars. For records under 2,000 chars only head + tail are shown.

### Band 0k–5k  (18,714 records)

#### id=67022380 — 'Assistant Manager - Foot Locker Enschede' @ Foot Locker

- length: 2,271 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Overzicht Je kan geen betere plaats bedenken om te werken. Je geniet ervan je team te coachen en te leren hoe ze klanten een geweldige winkelervaring kunnen bezorgen en dit continu kunnen verbeteren, en je bent er nu klaar voor om het team te leiden 
```

`[25%]`

```
ement, training, Human Resources, Visual Merchandising en bescherming van eigendommen. Bij afwezigheid van de Store Manager, neem je alle management taken op je. Je prestaties worden gemeten aan de hand van je vermogen om de verkoop te stimuleren en de winstdoelen voor een specifieke winkel te maximaliseren. Kwalificaties Aantoonbare leidinggevende ervaring met minimaal 1 jaar ervaring in een klantgerichte verkoopomgeving Je hebt zelfvertrouwen en je voelt je comfortabel bij het benaderen van kl
```

`[50%]`

```
m geweldige resultaten te behalen door je enthousiasme voor de interactie met klanten, sneakers en gerelateerde producten Je bent vindingrijk en veelzijdig in situaties van veranderende eisen en kansen in een snel veranderende omni-channel retail omgeving Je bent in staat om taken of activiteiten zelfstandig uit te voeren Je bent in staat om snel te schakelen en beschikt over sterke cognitieve en wiskundige vaardigheden, waaronder probleemanalyse, besluitvorming en financiële analyse Je hecht ve
```

`[75%]`

```
lexibele beschikbaarheid - waaronder avonden, weekenden en sommige feestdagen Verantwoordelijkheden Je team coachen en motiveren om de verkoop te stimuleren en geweldige klantenservice te verlenen Zorgen voor een hoge mate van klanttevredenheid door te beschikken over productkennis van alle aangeboden producten en samen te werken met collega's om een geweldige klantenservice te verlenen Het realiseren van sales, een geweldige klantenervaring, merchandising, visuele presentatie en operationele za
```

`[tail]`

```
nt Het actief opdoen en delen van kennis van producten en trends en deze afstemmen op de behoeften van klanten Altijd op de hoogte van alle productkennis en huidige of opkomende producten/trends Draagt bij aan een positieve en inclusieve werkomgeving
```

#### id=53597103 — 'WERKSTUDENT* IM VERKAUF' @ New Yorker SE

- length: 2,326 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
WERKSTUDENT* IM VERKAUF DAS SIND WIR „Dress for the moment.“ ist mehr als nur ein Slogan für uns. NEW YORKER macht Mode für echte Momente. Wir suchen Mitarbeiter mit Leidenschaft, Mut zu Innovationen und Spaß an Kreativität, die uns mit ihrer Persönl
```

`[25%]`

```
iert, inspirierend und immer bereit, in neue Welten einzutauchen und jeden Moment zu leben. Du suchst einen Einstieg in einem attraktiven und dynamischen Unternehmen, in dem du jeden Tag etwas bewirken kannst? Dann starte jetzt deine Karriere in einer der schönsten Branchen der Welt! Unsere Stores sind das Aushängeschild von NEW YORKER. Hier sind wir nah an unseren Kunden und begeistern sie für unsere Marke. Mit Leidenschaft für Mode, Trendgespür und ausgeprägter Serviceorientierung schaffen wir
```

`[50%]`

```
eren zudem den operativen Geschäftsablauf und sind maßgeblich für die Steuerung des Unternehmenserfolgs verantwortlich. Wir suchen dich für unsere Filiale in Husum als: WERKSTUDENT* IM VERKAUF DAS IST DER JOB Kundenberatung und Verkauf Übernehmen von Kassiertätigkeiten Warenpflege und Warenpräsentation DAS ÜBERZEUGT UNS Flexibilität und Engagement Teamfähigkeit und Kommunikationsstärke Modeaffinität und Identifikation mit NEW YORKER DAS SPRICHT FÜR UNS Als inhabergeführtes Unternehmen mit über 1
```

`[75%]`

```
RKER die flachen Hierarchien eines Familienbetriebs mit der Internationalität eines Großkonzerns. Kurze Entscheidungswege und viel Spielraum für eigene Ideen ergeben ein einzigartiges Arbeitsumfeld, in dem du dein Talent gewinnbringend zum Einsatz bringen kannst. Wenn du Teil unseres Teams aus über 23.000 Mitarbeitern werden möchtest, bewirb dich jetzt online in weniger als zehn Minuten! *Dein Geschlecht spielt für uns keine Rolle – Hauptsache, du passt zu uns! Aus Gründen der leichteren Lesbark
```

`[tail]`

```
 NEW YORKER ist offen für alle Menschen, die zu unserem Unternehmenserfolg beitragen möchten. SO SIND WIR ERREICHBAR NEW YORKER Zweite Retail GmbH Dein Recruiting-Team <phone redacted> - 9840 www.newyorker.de/Jobs Redaktionell empfohlener externer Inhalt
```

#### id=73322740 — 'Sales Representative ΟT Paros-Naxos' @ PepsiCo

- length: 1,407 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Overview PepsiCo is home to some of the world’s most loved food and drink products. Making everyday favourites like Lay's, Quaker, Pepsi, Doritos and IVI Juice, to name a few. We have a phenomenal reputation for developing and launching products that
```

`[tail]`

```
trong negotiation skills • Communication and social skills • Bachelor in Management, Business Administration, Economics (Desirable) • Good knowledge of English • 1 year minimum successful experience as Merchandiser O.T. • Knowledge of Computer System
```

### Band 5k–10k  (3,305 records)

#### id=70071635 — 'ATR - Propulsion System Integration Expert' @ Airbus

- length: 9,668 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Job Description: About us ATR is the world's number one aircraft manufacturer in regional aviation providing a new generation of turboprops. We are a joint venture between two European aeronautical heavyweights, Airbus and Leonardo. From the world’s 
```

`[25%]`

```
roups Contribute to ATR Expert community development About you Engineering Degree with a specialization in aeronautics, aircraft systems, Propulsion. 10+ years of experience in Propulsion System design, development or integration Good knowledge of CS/FAR 25, Part 21, V&V processes. Team spirit, Collaborative, open-minded, pro-active Rigor and ability to deliver clear and synthetic analyses Strong negotiation and persuasion skills Fluent in English and French (Italian is a plus) … but above all, 
```

`[50%]`

```
e Vous travaillerez avec des collègues passionnés pour faire la différence dans une entreprise à taille humaine avec des avantages attractifs ! Nous recherchons notre futur Expert technique intégration système propulsif pour rejoindre notre Direction Technique au sein de l'équipe de Système Propulsif et Système d’air : une équipe de 19 collaborateurs ! Votre activité sera principalement orientée vers le pilotage de projet et la validation de dossier technique en lien avec l’intégration du systèm
```

`[75%]`

```
r à connecter les communautés et les entreprises et à fournir les meilleurs produits ainsi que le meilleur soutien possible à nos clients ! Notre processus de recrutement Vous serez contacté(e) par Guillaume , responsable du service Système Propulsif, Évaluation innovante et numérique Pour apprendre à vous connaître : entretien avec Guillaume et ensuite avec Mehdi or Valeria RH Recruiter Ce que nous vous offrons Une rémunération très compétitive (prime d’intéressement et de participation, plan d
```

`[tail]`

```
mpersonation of Airbus to do so should be reported to <email redacted> . At Airbus, we support you to work, connect and collaborate more easily and flexibly. Wherever possible, we foster flexible working arrangements to stimulate innovative thinking.
```

#### id=69467298 — 'Quereinsteiger im Vertrieb im Homeoffice (w/m/d)' @ Finanzcheck

- length: 5,031 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Wir sind Finanzcheck – der Online-Kreditvergleich und Go-To-Place für Kredite in Deutschland. Wir gestalten den digitalen Kreditmarkt der Zukunft und wurden 2022 als Kununu Top Arbeitgeber ausgezeichnet. Werde jetzt Teil unserer Erfolgsgeschichte! Zu
```

`[25%]`

```
 Kreditvergleich Du begleitest deine Kund*innen vom Erstkontakt bis hin zum Vertragsabschluss und unterstützt sie dabei in allen Phasen Mit einer gründlichen Bedarfsanalyse findest du heraus, was unsere Kund*innen wirklich benötigen und hilfst ihnen, das optimale Kreditangebot zu finden Du unterstützt unsere Kunden dabei, ihre Wünsche zu erfüllen, und das ganz ohne Kaltakquise, da alle unsere Kunden aktiv ihre Daten bei uns hinterlassen haben Dank unserer modernen Kommunikationstools und den dig
```

`[50%]`

```
rchzustarten und beruflich zu wachsen? Wir fördern dein Potenzial und begleiten dich bei der Entwicklung vom Quereinsteiger zum Vertriebsprofi Mit unserer gründlichen Einarbeitung eignest du dir alle erforderlichen Fähigkeiten im Bereich Kreditberatung und Vertrieb an Deine Vorteile bei FINANZCHECK.de Deine Motivation wird bei uns belohnt: Profitiere von unserem Gehaltsmodell mit ungedeckelter Provision! Interne Karriereprogramme, Weiterbildungsmöglichkeiten und Coaching Angebote unterstützen di
```

`[75%]`

```
m als ein Team aus über 50 Nationen mit unseren verschiedenen Fähigkeiten, Ideen und Erfahrungen arbeiten wir aktiv daran, Vielfalt im Unternehmen zu repräsentieren. Wir setzen uns für ein diverses und inklusives Umfeld ein. Gemeinsam als ein Team aus über 50 Nationen mit unseren verschiedenen Fähigkeiten, Ideen und Erfahrungen arbeiten wir aktiv daran, Vielfalt im Unternehmen zu repräsentieren Bei Finanzcheck.de stehen wir für Vielfalt und schaffen ein Umfeld, das eine Vielzahl von Perspektiven
```

`[tail]`

```
n nur 2 Minuten über den “Jetzt bewerben“ Button. Lade hierzu einfach deinen Lebenslauf hoch (vorzugsweise als PDF-Datei) und wir melden uns innerhalb von wenigen Tagen zurück. Bewerbungen werden ausschließlich über das Bewerbungsformular angenommen.
```

#### id=66631419 — 'Senior Software Engineer - Web (m/f/d)' @ Flink Food

- length: 5,622 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Company Description Flink is the leading quick commerce player in Europe. We are on a mission to give people back time: You can order your groceries through our app and we deliver to your doorstep in minutes. We carry 2,500 products with a focus on t
```

`[25%]`

```
eatures that customers interact with daily, from secure authentication flows to engaging gamification experiences. Lead Complex Feature Delivery: Own the end-to-end delivery of significant features, from technical design through implementation to production monitoring. You will tackle challenging problems like building fraud-resistant systems, creating seamless onboarding experiences, and developing self-service profile management. Champion Web as an Experimentation Platform: Help establish our 
```

`[50%]`

```
s-Team Initiatives: Participate in frontend architecture discussions and contribute to shared tooling and patterns that benefit other teams in the Consumer domain. Your influence will extend beyond your immediate team as you help shape web best practices. Foster Security Awareness: In a team that handles authentication and fraud prevention, security is essential. You will follow security best practices, identify potential vulnerabilities, and help ensure customer data and accounts stay safe. Qua
```

`[75%]`

```
cation skills and the ability to collaborate effectively with cross-functional partners including Product, Design, and Marketing. AI-assisted development experience and enthusiasm, actively leveraging coding agents like Claude Code, Cursor, GitHub Copilot, or similar tools to accelerate your workflow. We believe AI tools are essential for modern development. Nice to Have Experience building authentication, identity, or security-focused features Background in gamification, loyalty programs, or ma
```

`[tail]`

```
 of delicious lunch spots available within short walking distance It is our commitment that every applicant will be evaluated according to their skills regardless of age, gender identity, ethnicity, sexual orientation, disability status, or religion.
```

### Band 10k–20k  (150 records)

#### id=65398715 — 'Entwicklungsingenieur mit Schwerpunkt eDrive Komponenten und Systementwicklung\u202f(' @ Daimler Truck

- length: 10,494 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Aufgaben Aufgaben Bei Daimler Buses gestalten wir rund um den Globus die Zukunft der Mobilität und erzielen damit gemeinsam echte Wirkung. Als weltweit führender Bushersteller entwickeln und bauen wir nicht nur die besten Busse, sondern bringen den g
```

`[25%]`

```
 entwickeln und bauen wir nicht nur die besten Busse, sondern bringen den gesamten öffentlichen Personennah- und Reiseverkehr mit intelligenten und innovativen Services weiter voran. Wir übernehmen Verantwortung für lebenswerte Städte und arbeiten daran, unsere Vision nachhaltiger und zukunftsfähiger Mobilität Wirklichkeit werden zu lassen. Als ein Tochterunternehmen der Daimler Truck AG bilden wir einen zentralen Bestandteil des globalen Daimler Truck-Produktionsnetzwerks. Wir arbeiten für alle
```

`[50%]`

```
jedoch deine Motivation. #MAKEYOURMOVE und bewirb Dich jetzt - Wir freuen uns auf Dich! Bei Daimler Truck fördern wir Vielfalt und stehen für eine inklusive Unternehmenskultur. Wir schätzen die individuellen Stärken unserer Mitarbeiter:innen, denn diese führen zur besten Teamleistung und somit zum Erfolg unseres Unternehmens. Inklusion und Chancengleichheit sind uns wichtig. Wir freuen uns auf Bewerbungen von Personen aller Kulturen und Geschlechter, Eltern, Menschen mit Behinderungen und Mensch
```

`[75%]`

```
ndertenvertretung des Standorts wenden, die Dich gerne nach Deiner Bewerbung im weiteren Bewerbungsprozess unterstützt. Bei Problemen mit der Bewerbung oder Fragen zum Bewerbungsprozess steht Dir gerne das Recruiting Team unter <email redacted> zur Verfügung. Unsere Unternehmenskultur Unsere Unternehmenskultur Bei Daimler Truck fördern wir Vielfalt und stehen für eine inklusive Unternehmenskultur. Wir schätzen die individuellen Stärken unserer Mitarbeiter:innen, denn dies
```

`[tail]`

```
abatte möglich;Gesundheitsmaßnahmen;Kinderbetreuung;Internetnutzung;Mitarbeiter Events;Barrierefreiheit;Mitarbeiterhandy möglich Zum Standort: Mannheim, Daimler Buses GmbH Kontakt Mitarbeiter sagen Quelle: Kununu Das sagen unsere Mitarbeiter über uns
```

#### id=75721459 — 'Praktikum im Bereich „erweiterte Gewährleistung und ServiceVerträge“ - Customer ' @ Daimler Truck

- length: 12,338 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Aufgaben Aufgaben Bei Daimler Buses gestalten wir rund um den Globus die Zukunft der Mobilität und erzielen damit gemeinsam echte Wirkung. Als weltweit führender Bushersteller entwickeln und bauen wir nicht nur die besten Busse, sondern bringen den g
```

`[25%]`

```
oran. Wir übernehmen Verantwortung für lebenswerte Städte und arbeiten daran, unsere Vision nachhaltiger und zukunftsfähiger Mobilität Wirklichkeit werden zu lassen. Als ein Tochterunternehmen der Daimler Truck AG bilden wir einen zentralen Bestandteil des globalen Daimler Truck-Produktionsnetzwerks. Wir arbeiten für alle, die die Welt bewegen – das ist unser gemeinsamer Antrieb. Werde Teil unseres globalen Teams: Du machst den Unterschied – YOU MAKE US Wir sind verantwortlich für die erweiterte
```

`[50%]`

```
uns wichtig. Wir freuen uns auf Bewerbungen von Personen aller Kulturen und Geschlechter, Eltern, Menschen mit Behinderungen und Menschen aus der LGBTIQ+ Community. ZUSÄTZLICHE INFORMATIONEN Es handelt sich um eine befristete Stelle auf 6 Monate. Du fühlst Dich von unserem Angebot angesprochen und möchtest Teil des Teams werden? Dann bewirb Dich direkt online mit Deinen Bewerbungsunterlagen! Wir freuen uns über Onlinebewerbungen schwerbehinderter und ihnen gleichgestellter behinderter Menschen. 
```

`[75%]`

```
zug, einen Nachweis zur Regelstudienzeit sowie Zeugnisse beizufügen (max. Gesamtgröße der Anhänge 6 MB). Bei Problemen mit der Bewerbung oder Fragen zum Bewerbungsprozess steht Dir gerne das Recruiting Team unter <email redacted> zur Verfügung. Unsere Unternehmenskultur Unsere Unternehmenskultur Bei Daimler Truck haben wir einen gemeinsamen Antrieb: Wir arbeiten für alle, die die Welt bewegen. Als globales Transportunternehmen entfalten wir unsere volle Wirkung durch den 
```

`[tail]`

```
ice möglich;Flexible Arbeitszeit möglich;Betriebliche Altersvorsorge;Betriebsarzt;Essenszulagen;Gute Anbindung;Mitarbeiter Events Zum Standort: Neu-Ulm, Daimler Buses GmbH Kontakt Mitarbeiter sagen Quelle: Kununu Das sagen unsere Mitarbeiter über uns
```

#### id=62399818 — 'Ausbildung zum Kfz-Mechatroniker, Fachrichtung Nutzfahrzeugtechnik (m/w/d), Daim' @ Daimler Truck

- length: 11,478 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Aufgaben Aufgaben Begeisterst Du dich für Busse im Premiumbereich? Willkommen in deiner beruflichen Zukunft. Mit der Ausbildung zum Kraftfahrzeugmechatroniker (m/w/d) für Nutzfahrzeugtechnik startest Du bei uns voll durch. Ab dem ersten Tag lernst Du
```

`[25%]`

```
 Kantine (Frühstücksservice und Mittagessen) Sehr gute Anbindung zum ÖPNV (100 Meter zur nächsten U-Bahnstation) Begeisterst Du dich für Busse im Premiumbereich? Willkommen in deiner beruflichen Zukunft. Mit der Ausbildung zum Kraftfahrzeugmechatroniker (m/w/d) für Nutzfahrzeugtechnik startest Du bei uns voll durch. Ab dem ersten Tag lernst Du bei uns alles rund um die Beurteilung und Instandsetzung der Busse unserer Kunden. Du sorgst dafür, dass die Busse wieder dorthin gelangen, wo sie hingehö
```

`[50%]`

```
 du mit Einen erfolgreichen Schulabschluss Technisches Verständnis und handwerkliches Geschick Überdurchschnittliche Kenntnisse in Mathematik und Physik Sicheres Farbseh- und räumliches Vorstellungsvermögen Interesse an Elektrik, Elektronik und Mechanik in Kraftfahrzeugen Verantwortungsbewusste, sorgfältige und selbstständige Arbeitsweise Zusätzliche Informationen: Anlagen für Online-Bewerbung: ein Anschreiben, deinen Lebenslauf und die zwei letzten Zeugnisse Interessierst du dich für unterschie
```

`[75%]`

```
gens: Wenn Du bereits in unserer Ausschreibung mit Du angesprochen wirst, nicht wundern – einfach zurückduzen. Im Service Center Neu-Ulm leben wir eine „Du-Kultur“. Falls Du Dich mit einem „Sie“ wohler fühlst – kleiner Hinweis genügt. Unsere Stärken: Hochmotivierte und begeisterte Mitarbeiter*innen mit großem Zusammengehörigkeitsgefühl und dem Willen, etwas zu bewegen. Denn bei Daimler Buses machst du den Unterschied. YOU MAKE US. #MAKEYOURMOVE und bewirb Dich jetzt – wir freuen uns auf Dich! Un
```

`[tail]`

```
rnetnutzung;Mitarbeiter Events;Parkplatz;Gesundheitsmaßnahmen;Homeoffice möglich Zum Standort: München (Garching), Daimler Buses GmbH, Daimler Buses Service Center München Kontakt Mitarbeiter sagen Quelle: Kununu Das sagen unsere Mitarbeiter über uns
```

### Band 20k–30k  (0 records)

_No records in this band._

### Band 30k–50k  (1 records)

#### id=31186062 — 'Rechtsreferendar:in (m/w/d)' @ BASF

- length: 40,371 chars
- verdict: clean
- signals: title=0, code=0, json_keys=0, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
Datenschutzbestimmungen Die BASF freut sich über Ihren Besuch auf unserer Website und Ihr Interesse an unserem Unternehmen. Das Thema Datenschutz hat bei der BASF höchste Priorität. Daher möchten wir Sie im Folgenden ausführlich darüber informieren: 
```

`[25%]`

```
d regelmäßig überprüft werden. Auch geschlechtsspezifische Variationen der gleichen Berufsbezeichnung erhalten den gleichen Code. So führt beispielsweise das Wort "Verkäufer" in einem Lebenslauf zu denselben Ergebnissen wie das Wort "Verkäuferin". Um das Risiko von Fehlern beim Verstehen von Dokumenten durch die KI-Engine zu verringern, werden regelmäßig zwei Methoden eingesetzt: Die für das maschinelle Lernen verwendeten Trainingsdatensätze werden anhand einer Fairness-Checkliste (basierend auf
```

`[50%]`

```
 bleiben" ist Ihre Einwilligung, § 25 Abs. 1 Telekommunikations-Telemedien-Datenschutz-Gesetz (TTDSG). 2. Anmeldung über Login Services Sie können sich auf dieser Website auch über einen der von Google, LinkedIn, Microsoft oder Apple bereitgestellten Login-Buttons anmelden (nachfolgend "Login-Dienste" genannt). Wenn Sie einen Login-Service nutzen, bestätigt uns der jeweilige Anbieter der spezifischen Plattform Ihr bestehendes Konto, indem er ein Login-Token sowie Ihre E-Mail-Adresse an uns überm
```

`[75%]`

```
lichen Daten Sie im Beratungschat von sich preisgeben. Es ist nicht erforderlich, dass Sie uns Ihren Namen nennen. Die von Ihnen zur Verfügung gestellten Daten werden ausschließlich zum Zweck der Durchführung der Beratung und deren Qualitätssicherung verarbeitet. Es werden nur Daten verwendet, die zur Erbringung der Beratungsleistung oder zur Bearbeitung Ihres Anliegens notwendig sind. Diese Daten werden außer von den oben genannten Dienstleistern und uns von niemandem verarbeitet. Die Übertragu
```

`[tail]`

```
ich an unsere federführende Datenschutzbehörde wenden: Landesbeauftragter für den Datenschutz und die Informationsfreiheit Rheinland-Pfalz Hintere Bleiche 34 55116 Mainz https://www.datenschutz.rlp.de/de/general-storage/footer/ueber-den-lfdi/kontakt/
```

### Band 50k–80k  (0 records)

_No records in this band._

### Band 80k–100k  (0 records)

_No records in this band._

### Band 100k–120k  (0 records)

_No records in this band._

### Band 120k–140k  (150 records)

#### id=63275077 — 'Gruppenpraktikum im Bereich Kaufleute für Büromanagement (w/m/d)* - Juli 2026' @ Infineon Technologies

- length: 139,705 chars
- verdict: **artifact**
- signals: title=0, code=3, json_keys=3989, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "pri
```

`[25%]`

```
 job reference to support data confidentiality requirements throughout the application process. For internal candidates we also do not expect an additional cover letter. Please note, if you apply to more than one job, these documents can be seen by other Hiring Managers as well."}], "title": "Additional Personal Information"}, {"questions": [{"label": "Salary Expectation", "questionId": "Empfaenger.BenutzerdefiniertStammdaten13", "type": "text-row", "help": " This field is not mandatory but you 
```

`[50%]`

```
 "time": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel": "Duration", "required": false, "editable": true, "type": "date_range", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "duration": {"type": "standard", "viewMode": {"fieldLabel": "Months"}, "editMode": {"fieldLabel": "", "required": true, "editable": false, "type": "text", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false
```

`[75%]`

```
dataType": "feed", "feedName": "new_employee_feed", "feedSettings": {"maxTries": 1}}, "notificationLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "recommendedArticlesNotification": {"enabled": false, "notificationKeyRateLimit": 30000, "channels": {"mobileappPush": {"templateCategory": "recommended_articles_notification"}, "slack": {"templat
```

`[tail]`

```
on and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

#### id=63275076 — 'Gruppenpraktikum im Bereich Elektrotechnik (w/m/d)* - Ende Juli 2026' @ Infineon Technologies

- length: 139,581 chars
- verdict: **artifact**
- signals: title=0, code=3, json_keys=3987, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "pri
```

`[25%]`

```
ditional cover letter. Please note, if you apply to more than one job, these documents can be seen by other Hiring Managers as well."}], "title": "Additional Personal Information"}, {"questions": [{"label": "Salary Expectation", "questionId": "Empfaenger.BenutzerdefiniertStammdaten13", "type": "text-row", "help": " This field is not mandatory but you can help us understand your expected minimum annual salary. "}, {"choices": [{"value": 1001214, "label": "104.com.tw"}, {"value": 1001166, "label":
```

`[50%]`

```
se, "editable": true, "type": "date_range", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "duration": {"type": "standard", "viewMode": {"fieldLabel": "Months"}, "editMode": {"fieldLabel": "", "required": true, "editable": false, "type": "text", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "description": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMo
```

`[75%]`

```
 "notificationLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "recommendedArticlesNotification": {"enabled": false, "notificationKeyRateLimit": 30000, "channels": {"mobileappPush": {"templateCategory": "recommended_articles_notification"}, "slack": {"templateCategory": "recommended_articles_notification"}, "appPlatform": {"templateCategory":
```

`[tail]`

```
on and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

#### id=63575183 — 'Software Engineer (Angular + NestJS) (f/m/div)' @ Infineon Technologies

- length: 139,487 chars
- verdict: **artifact**
- signals: title=0, code=3, json_keys=3991, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "pri
```

`[25%]`

```
ription": "Please consider to only upload application-related documents without any job reference to support data confidentiality requirements throughout the application process. For internal candidates we also do not expect an additional cover letter. Please note, if you apply to more than one job, these documents can be seen by other Hiring Managers as well."}], "title": "Additional Personal Information"}, {"questions": [{"label": "Salary Expectation", "questionId": "Empfaenger.Benutzerdefinie
```

`[50%]`

```
pleteSelectOptions": {"dictionary": "work"}}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "time": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel": "Duration", "required": false, "editable": true, "type": "date_range", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "duration": {"type": "standard", "viewMode": {"fieldLabel": "Months"}, "editMode": {"field
```

`[75%]`

```
edSettings": {"maxTries": 1}}, "notificationLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "recommendedArticlesNotification": {"enabled": false, "notificationKeyRateLimit": 30000, "channels": {"mobileappPush": {"templateCategory": "recommended_articles_notification"}, "slack": {"templateCategory": "recommended_articles_notification"}, "appP
```

`[tail]`

```
on and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

### Band 140k–200k  (142 records)

#### id=72194644 — 'Senior Staff Product & Test Engineer for Power ICs (f/m/div)' @ Infineon Technologies

- length: 140,021 chars
- verdict: **artifact**
- signals: title=1, code=3, json_keys=3992, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
/* Change Footer year date dynamically */ Senior Staff Yield & Product Engineer for Power ICs (f/m/div) | Infineon {"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--
```

`[25%]`

```
dates we also do not expect an additional cover letter. Please note, if you apply to more than one job, these documents can be seen by other Hiring Managers as well.", "type": "file-input", "maxFiles": 5, "questionId": "Bewerber.Dokumente", "fileFormats": ".doc, .docx, .pdf", "help": " Maximum of 5 files possible ", "description": "Please consider to only upload application-related documents without any job reference to support data confidentiality requirements throughout the application process
```

`[50%]`

```
ompleteSelect", "customOptions": {"autoCompleteSelectOptions": {"dictionary": "work"}}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "time": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel": "Duration", "required": false, "editable": true, "type": "date_range", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "duration": {"type": "standard", "viewMode": {"f
```

`[75%]`

```
ettings": {"dataType": "feed", "feedName": "new_employee_feed", "feedSettings": {"maxTries": 1}}, "notificationLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "recommendedArticlesNotification": {"enabled": false, "notificationKeyRateLimit": 30000, "channels": {"mobileappPush": {"templateCategory": "recommended_articles_notification"}, "slack
```

`[tail]`

```
on and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

#### id=72320015 — 'Internship - Configuration and Change Management Support (f/m/div)' @ Infineon Technologies

- length: 140,404 chars
- verdict: **artifact**
- signals: title=1, code=3, json_keys=3992, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
/* Change Footer year date dynamically */ Internship - Configuration and Change Management Support (f/m/div) | Infineon {"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "v
```

`[25%]`

```
iniertDatumStammdaten2", "type": "date-advanced"}, {"label": " Further Documents (e.g. Cover Letter) Please consider to only upload application-related documents without any job reference to support data confidentiality requirements throughout the application process. For internal candidates we also do not expect an additional cover letter. Please note, if you apply to more than one job, these documents can be seen by other Hiring Managers as well.", "type": "file-input", "maxFiles": 5, "questio
```

`[50%]`

```
}, "disableNameFallbackOnEmail": false}, "work": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel": "Company", "required": false, "editable": true, "type": "autoCompleteSelect", "customOptions": {"autoCompleteSelectOptions": {"dictionary": "work"}}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "time": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel": "Duration", "required": false, "editable"
```

`[75%]`

```
mployee_notification"}}, "enabledChannels": ["mobileapp_push", "app_platform", "slack"], "dataSettings": {"dataType": "feed", "feedName": "new_employee_feed", "feedSettings": {"maxTries": 1}}, "notificationLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "recommendedArticlesNotification": {"enabled": false, "notificationKeyRateLimit": 30000, 
```

`[tail]`

```
on and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

#### id=75836706 — 'Working Student - Technical Marketing Ambient Sensing (f/m/div)' @ Infineon Technologies

- length: 140,440 chars
- verdict: **artifact**
- signals: title=0, code=3, json_keys=3997, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "pri
```

`[25%]`

```
pplication", "questionId": "Bewerbung.Korrespondenz", "required": true}, {"choices": [{"value": 20000604, "label": "Yes"}, {"value": 20000606, "label": "No"}], "type": "radio", "label": "In case you chose German as language, could you also be contacted in English?", "questionId": "[Empfaenger.BenutzerdefiniertListeStammdaten3]"}, {"label": "Preferred Start Date", "questionId": "Empfaenger.BenutzerdefiniertDatumStammdaten2", "type": "date-advanced"}, {"label": " Further Documents (e.g. Cover Lett
```

`[50%]`

```
": {"autoCompleteSelectOptions": {"dictionary": "title"}}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "logo": {"type": "standard", "viewMode": {"fieldLabel": "Logo"}, "editMode": {"fieldLabel": "", "required": true, "editable": false, "type": "text", "customOptions": {}}, "onboardingConfig": {"disablePrePopulation": false}, "disableNameFallbackOnEmail": false}, "work": {"type": "standard", "viewMode": {"fieldLabel": ""}, "editMode": {"fieldLabel":
```

`[75%]`

```
tionLimit": -1, "frequencySettings": {"frequencyType": "recurring", "scheduleType": "interval", "interval": 7, "scheduleTime": "15:00:00", "defaultScheduleTime": "14:00:00"}, "notificationToolEnabled": true}, "newEmployeeNotification": {"enabled": false, "channels": {"mobileappPush": {"templateCategory": "new_employee_notification"}, "slack": {"templateCategory": "new_employee_notification"}, "appPlatform": {"templateCategory": "new_employee_notification"}}, "enabledChannels": ["mobileapp_push",
```

`[tail]`

```
protection has a high priority for Infineon and its subsidiaries. We comply with the data protection legislation of the countries in which we do business. Information on the processing of your personal data can be found under Privacy Policy Statement
```

### Band 200k+  (2 records)

#### id=76170440 — '(Senior) Software Engineer - Kotlin, Java, AWS (m|w|d)' @ Axel Springer SE

- length: 267,333 chars
- verdict: **artifact**
- signals: title=0, code=0, json_keys=4988, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings
```

`[25%]`

```
e und fundierte Kaufentscheidungen zu treffen. Unsere Mission: Den gesamten E-Commerce-Markt verständlich, strukturiert und inspirierend abzubilden. Wir entwickeln Tools, die unsere Content-Teams bei der Produktanlage und -pflege unterstützen, und tragen gleichzeitig die Verantwortung für die zugrunde liegende Datenhaltung. Die kommenden Herausforderungen sind besonders spannend: Wir treiben die automatisierte Erstellung und Pflege unseres Produktkatalogs mithilfe von Machine Learning und KI vor
```

`[50%]`

```
rtung für dein Agentur-Portfolio Identifikation und Aktivierung von Retail-Media-Budgets (Onsite & Offsite) Durchführung von Jahresgesprächen, Business Reviews und Verhandlungen Enge Zusammenarbeit mit dem (Brand/Merchant) Sales-Teams zur Hebung gemeinsamer Potenziale Enge Zusammenarbeit mit Ad Operations, Product, Marketing und Data zur erfolgreichen Kampagnenumsetzung Unterstützung bei Rahmenverträgen und Incentive-Modellen Pipeline-Management, Forecasting und Reporting Repräsentation von idea
```

`[75%]`

```
t":null,"type":"web-address","url":"https://medium.com/idealolife"},"url":null}},"type":"medium"}],"theme":{"backgroundColor":"rgba(10, 55, 97, 1)","dividerColor":null,"linkColor":"rgba(255, 255, 255, 1)"}},"pageIds":[298454,100688,307140,350396,272115,389539,390373,346649,100642,350274,350372,350324,350370,100628,295799,343490,37796,37795,100703,346514,346594,100625,333456,101009,346945,346975,326906,326975,347067,281356,344096,347125,327184,337668,337701,337708,350161,347265,261455,100700,2658
```

`[tail]`

```
arding this topic. For the inclusion of people with disabilities, our office is accessible without steps. When you start with us, we will see what else is needed! Über uns Events Benefits Studierende & Absolvent:innen Ausbildung Datenschutz Impressum
```

#### id=76170442 — 'Merchant Sales Manager - Retail Media (m|w|d)' @ Axel Springer SE

- length: 267,782 chars
- verdict: **artifact**
- signals: title=0, code=0, json_keys=4988, esc_json_keys=0, css_vars=0, style=0, script=0

`[head]`

```
\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings
```

`[25%]`

```
d Produktinformationen , die Kund:innen helfen, bessere und fundierte Kaufentscheidungen zu treffen. Unsere Mission: Den gesamten E-Commerce-Markt verständlich, strukturiert und inspirierend abzubilden. Wir entwickeln Tools, die unsere Content-Teams bei der Produktanlage und -pflege unterstützen, und tragen gleichzeitig die Verantwortung für die zugrunde liegende Datenhaltung. Die kommenden Herausforderungen sind besonders spannend: Wir treiben die automatisierte Erstellung und Pflege unseres Pr
```

`[50%]`

```
rung von Retail-Media-Budgets (Onsite & Offsite) Durchführung von Jahresgesprächen, Business Reviews und Verhandlungen Enge Zusammenarbeit mit dem (Brand/Merchant) Sales-Teams zur Hebung gemeinsamer Potenziale Enge Zusammenarbeit mit Ad Operations, Product, Marketing und Data zur erfolgreichen Kampagnenumsetzung Unterstützung bei Rahmenverträgen und Incentive-Modellen Pipeline-Management, Forecasting und Reporting Repräsentation von idealo bei Kundenterminen, Branchen-Events und Roadshows ","hig
```

`[75%]`

```
nkColor":"rgba(255, 255, 255, 1)"}},"pageIds":[298454,100688,307140,350396,272115,389539,390373,346649,100642,350274,350372,350324,350370,100628,295799,343490,37796,37795,100703,346514,346594,100625,333456,101009,346945,346975,326906,326975,347067,281356,344096,347125,327184,337668,337701,337708,350161,347265,261455,100700,265823,100687,100689,271146,259047,256996,253575,347935,347023,100633,100638,100639,244441,100632,262930,346877,371066],"primaryButtonTextColor":null,"recruiteeBranding":"hidd
```

`[tail]`

```
ne. Für die Inklusion von Menschen mit Behinderungen ist unser Büro stufenlos erreichbar. Gemeinsam schauen wir, was noch benötigt wird, wenn du bei uns startest! Über uns Events Benefits Studierende & Absolvent:innen Ausbildung Datenschutz Impressum
```

