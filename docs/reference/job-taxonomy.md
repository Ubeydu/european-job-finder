# Job role taxonomy

Function-style classification used by the role filter and by Phase 3c's classifier. Hierarchical: 22 **top-level categories** → 82 **leaf categories**. Hand-curated; built from the Phase 3a clustering reconnaissance ([investigation/role_phase3_cluster_review.md](../investigation/role_phase3_cluster_review.md)) anchored against ESCO/ISCO-08 ([investigation/role_phase3_esco_compare.md](../investigation/role_phase3_esco_compare.md)).

Single source of truth. Phase 3c reads this doc to drive title classification; the future app's role filter is generated from it.

---

## How to use this doc

- **For Phase 3c (classifier):** the prompt sent to the local Ollama LLM lists the leaves below. Each title is assigned to **exactly one leaf**. Where a title fits multiple leaves, pick the dominant function. Where no leaf fits, assign to **Other / Uncategorized**.
- **For the future filter UI:** group filters by top-level (21 buttons / dropdown items). Within each top-level, a "show sub-types" toggle reveals leaves. Default: top-level filtering only.
- **For maintenance:** when a new function family is observed in the data (Phase 7 top-up, future crawls), update this doc *first*, then re-run Phase 3c on the affected slice.

## Conflict-resolution rules (Decisions from Phase 3a review)

These resolve title shapes that don't map cleanly to a single leaf:

1. **Apprenticeships / Training programs classify by target function**, not as their own bucket. *Examples:* `Ausbildung zum Kraftfahrzeugmechatroniker` → `Automotive Service > Vehicle Mechanic`. `ALT 2026 Apprenti Data Analyst` → `Data & Analytics > Data Analyst`. `Duales Studium BWL Logistik` → `Warehouse & Inventory Ops > Logistics Coordinator`. Internships are filtered separately via the `seniority` enum (`internship`); contract-type and function are independent dimensions per [design-principles §5](../design-principles.md#5-multi-signal-reconciliation).

2. **Ignore title-shape suffix words** (`Specialist`, `Assistant`, `Associate`, `Expert`, `Team Leader`, `Partner`, `Minijob`, `Part Time`, `Full Time`) when picking a function. *Examples:* `Digital Marketing Specialist` → `Marketing & Product Management > Digital Marketing`. `Finance Specialist` → `Finance & Accounting > Accountant`. `Executive Assistant` → `General Management > Executive Support`. `HR Services Specialist` → `(no HR top-level — see Other; or General Management > Operations)`. The suffix tells you about *level* or *contract type*, not *function*.

3. **Description text wins over title cues** for ambiguous cases (per [design-principles §6](../design-principles.md#6-description-text-wins-over-structured-enums)). For Phase 3c, *if title is ambiguous and description is available*, pass description excerpt to the LLM.

4. **Software-engineering specializations live as sub-leaves**, not as separate top-levels. Stack-specific filtering (Laravel vs React) belongs to the **tech-stack filter** (Phase 4), not the role filter. The role filter answers "is this software work?"; the tech filter answers "is the stack what I want?"

5. **Internal "no-fit" rule:** if a title's function doesn't match any of the 78 leaves, classify as **Other / Uncategorized**. Do not stretch a leaf to absorb misfits; better to have a clean 5–10% "Other" tail than to pollute leaves.

---

## The 22 top-level categories

| # | Top-level | # leaves | What's in it |
|---:|---|---:|---|
| 1 | Software & Data Engineering | 6 | Backend, Frontend/Mobile, Full-Stack, Data Engineering, DevOps/Infrastructure, ML/AI |
| 2 | Data & Analytics | 4 | Data Analyst, Data Scientist, Business Analyst, Quant/Pricing Analyst |
| 3 | Industrial / Manufacturing Engineering | 5 | Mechanical, Electrical/Electronics, Production, Quality, Aerospace |
| 4 | Sales / Account Management | 4 | Sales Rep, Account Mgmt, Business Development, Field Sales |
| 5 | Customer Service & Support | 4 | CSR, Customer Success, Technical Support, Claims Handling |
| 6 | Marketing & Product Management | 4 | Product Mgmt, Brand Mgmt, Digital Marketing, Marketing Ops |
| 7 | General / Cross-Functional Management | 4 | General Mgmt, Operations Mgmt, Department/Team Lead, Strategy/Transformation |
| 8 | Insurance & Compliance | 5 | Underwriting, Claims Adj, Risk/Compliance, Actuarial, Legal Counsel |
| 9 | Category Management / Buying | 3 | Category Mgr, Buyer/Procurement, Sourcing |
| 10 | Retail Sales (in-store) | 3 | Sales Associate, Beauty/Cosmetics Advisor, Visual Merchandiser |
| 11 | Retail Management (store/branch) | 2 | Store/Branch Manager, Assistant Store Manager |
| 12 | Postal Delivery | 2 | Postal Carrier, Parcel Courier |
| 13 | Driver / Heavy Goods / Logistics Field | 3 | HGV Driver, Last-Mile Delivery Driver, Forklift Operator |
| 14 | Warehouse & Inventory Operations | 3 | Warehouse Worker, Warehouse Supervisor, Logistics Coordinator |
| 15 | Automotive Service / Vehicle Repair | 3 | Vehicle Mechanic, Vehicle Inspector, Body Shop/Painter |
| 16 | Healthcare | 3 | Audiologist, Medical Representative, Clinical Specialist |
| 17 | Project Management | 3 | Project Mgr, Program Mgr, Project Coordinator |
| 18 | Consulting | 4 | Strategy, Tech/IT, AI/Data, Business Consultant |
| 19 | Finance & Accounting / Controlling | 4 | Accountant, Financial Controller, Tax Specialist, Treasury/Investment |
| 20 | Creative / Media / Content | 5 | Graphic Designer, Content Creator/Copywriter, Editor, Photographer/Videographer, Journalist |
| 21 | Facilities & Security | 3 | Cleaner/Sanitation, Security Guard, Facilities Coordinator |
| 22 | HR / People Operations | 5 | HR Generalist, Talent Acquisition, HR Business Partner, Compensation & Benefits, People Operations / HRIS |

Plus **Other / Uncategorized** (1 catch-all leaf) for the residual.

**Leaf count: 82 + 1 = 83.** Slightly over the [analysis-plan §3b](../analysis-plan.md#phase-3--job-taxonomy--role-classification) soft target of 50–80; acceptable given the corpus has more distinct function families than the original draft anticipated.

---

## Detailed leaves

Each leaf has a one-line definition and 2–3 anchor titles from the corpus. Anchor titles are *real* (after Phase 3a stripping) — used by Phase 3c's prompt as classification examples.

### 1. Software & Data Engineering

What software / data systems are designed, built, or maintained.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Backend Engineering** | Server-side-only application development (Python, Java, Go, Node, .NET, PHP/Laravel, Ruby). For roles spanning both server and client, see Full-Stack. | `Backend Engineer`; `Senior Backend Engineer Marketplace Payments`; `Java Developer Springboot` |
| **Frontend / Mobile Engineering** | Browser/mobile UI development (React, Angular, Vue, iOS, Android, Flutter). | `iOS Engineer`; `Frontend Engineer Consumer Alliance`; `Angular Developer` |
| **Full-Stack Engineering** | Roles spanning both server and client. Distinct from pure Backend/Frontend in this corpus (~72 titles, ~35% of SW dev population). | `Full-stack Developer`; `Senior Full-Stack Software Engineer`; `Full-stack (Kotlin) Engineer Team Payments` |
| **Data Engineering** | Data pipelines, ETL, platform infrastructure, streaming. Distinct from data science. | `Data Engineer`; `Cloud Data Engineer`; `Kafka Platform Engineer` |
| **DevOps / Infrastructure / Security Engineering** | Reliability, deployment, cloud infrastructure, application & infrastructure security. | `DevSecOps Engineer`; `Information Security Engineer`; `Site Reliability Engineer` |
| **ML / AI Engineering** | Applied machine learning, model deployment, AI tooling, deep learning research. | `Machine Learning Engineer eBike`; `Deep Learning Engineer Audatic`; `Research Engineer Computer Vision` |

### 2. Data & Analytics

Roles that *consume* data to inform decisions, distinct from those who *build* the data systems.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Data Analyst** | Descriptive and exploratory analysis, reporting, dashboards. | `Data Analyst`; `Sales Planning and Performance Analyst`; `Audit Data Analyst` |
| **Data Scientist** | Statistical / ML modelling, hypothesis testing, applied science. | `Data Scientist`; `Data Scientist AdTech Ranking`; `Data Scientist for Pricing and Underwriting` |
| **Business Analyst** | Process and requirement analysis; bridge between business and engineering. | `Business Analyst`; `Business Analyst im IAM mit Schwerpunkt Service Management`; `Finance Business Analyst` |
| **Pricing / Quantitative Analyst** | Domain analysts in pricing, finance modelling, actuarial-adjacent work. | `Pricing Analyst`; `Pricing Analyst Product Operations`; `Quant Portfolio Manager` |

### 3. Industrial / Manufacturing Engineering

Hardware, mechanical, electrical, and production engineering. Not software.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Mechanical Engineering** | Mechanical design, mechatronics, structural & dynamic analysis. | `Mechanical Engineer`; `Mechanical Equipment Maintenance Technician`; `Structures Dynamics Engineer` |
| **Electrical / Electronics Engineering** | Hardware electronics, ASIC, PCB, electrical systems, power electronics. | `EPLAN Electrical Design Engineer`; `Space Systems Electrical Engineer`; `Electrical Power and Infrastructure Specialist` |
| **Production / Manufacturing Engineering** | Manufacturing process, assembly, plant operations, additive mfg. | `Manufacturing Process Engineer`; `Production Engineer Electronic Systems`; `Plant Quality Manager` |
| **Quality Engineering** | QA at the hardware/process level, regulatory compliance, certification. | `Quality Engineer`; `Quality Assurance Specialist`; `Certification Engineer Cabin Safety & Interior` |
| **Aerospace Engineering** | Aircraft- and space-specific engineering (Airbus / aviation / satellites). | `A350 Maintenance System designer`; `A400M Flight Line Manufacturing Engineer`; `Satellite Ground Segment Deployment` |

### 4. Sales / Account Management

Revenue-generating customer-facing roles — distinct from in-store retail (top-level 10).

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Sales Representative** | B2B/B2C sales reps and executives, outbound and inbound. Includes specialized financial advisor roles (`Conseiller en Gestion de Patrimoine`, `Wealth Management Financial Advisor`) — licensing requirements live at description level, not taxonomy level. | `Sales Representative`; `Sales Executive`; `Conseiller en Gestion de Patrimoine Expérimenté` |
| **Account Management** | Existing-customer growth and retention; key accounts. | `Account Executive`; `Key Account Manager`; `Enterprise Account Executive UKI` |
| **Business Development** | Prospecting, partnerships, market expansion. | `Business Development Manager`; `Sales Development Program`; `Strategic Programme Manager` |
| **Field Sales** | Territory- or location-based external sales reps, often industrial or fleet. | `Regional Sales Manager`; `Power Tools Area Sales Manager`; `Territory Sales Manager Dortmund` |

### 5. Customer Service & Support

Inbound and outbound customer interactions (not in-store).

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Customer Service Representative** | Tier-1 customer support, multilingual call centres. | `Customer Service Representative`; `FlixBus Shop Customer Service Agent`; `Travel & Expenses Customer Support German Speaker` |
| **Customer Success** | Tier-2+ relationship management for retention/expansion. | `Customer Success Manager Water Engineering UK`; `Customer Success Manager Broker Tax & Trading German speaking`; `Client Value Partner` |
| **Technical Support** | Tooling, application, or product-knowledge support. Hands-on. | `Technical Support Specialist AutoCAD`; `1st Level Support Customer Care`; `Premium Support Specialist` |
| **Claims Handling** | Insurance claims intake and processing (distinct from underwriting). | `Claims Officer Motor Extended Warranty`; `Motor Bodily Injury Claims Hanlder`; `Gestionnaire Sinistres Majeurs Dommages Aux Biens` |

### 6. Marketing & Product Management

Demand generation and product strategy.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Product Management** | Roadmap and feature ownership for software / consumer products. | `Product Manager`; `Product Manager Investment and Pension Products`; `Product Manager Mobile Apps` |
| **Brand Management** | Brand strategy, brand custodianship, integrated marketing. | `Marketing Brand Management Nivea`; `Brand Manager Tobacco Romania`; `Global Social Media Manager` |
| **Digital Marketing** | Performance, SEO/SEM, paid acquisition, marketing automation. | `Digital Marketing Specialist Performance Marketing & Analytics`; `Marketing Automation IT Specialist`; `Digital Analytics Specialist` |
| **Marketing Operations** | Campaign ops, marketing tech, analytics, lifecycle. | `Campaign Strategy & Planning`; `Trade Marketing POS Nivea`; `Communications Manager Press Office` |

### 7. General / Cross-Functional Management

Manager roles that don't fit a more specific top-level.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **General Manager** | Country managers, division heads, BU leaders. | `Managing Director for DHL Freight in the Czech Republic`; `Director FP&A`; `General Management Trainee` |
| **Operations Management** | Cross-functional ops; not specifically logistics or warehouse. | `Operations Manager`; `Service Delivery Operations`; `Onsite FS & Qlty Ops Team` |
| **Department / Team Lead** | First-line management roles outside engineering / sales / retail. | `Team Lead GBS Acct & Sales Ops`; `First Line Manager`; `Frontline Manager` |
| **Strategy / Transformation** | Strategic projects, change management, transformation programmes. | `Change & Transformation Projects`; `Strategic Process Improvement Manager`; `Director Consult Partner Insurance` |

### 8. Insurance & Compliance

Allianz-heavy in this corpus but generalizable.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Underwriting** | Risk evaluation and pricing for insurance products. | `Senior Underwriter Construction`; `Delegated Authority Underwriter`; `Account Underwriter` |
| **Claims Adjuster** | Claims investigation, evaluation, settlement (distinct from inbound claims handling at Tier-1 — top-level 5). | `Senior Claims Specialist Natural Resources`; `Claims Investigator`; `Field Compliance Summer Associate` |
| **Risk & Compliance** | Regulatory compliance, internal risk management, GRC. | `IT Compliance & Data Protection Analyst`; `ICT GRC Risk & Compliance Manager`; `Compliance Investigator` |
| **Actuarial** | Statistical and financial modelling for insurance / pensions. | `Actuarial Specialist`; `Actuary`; `Pricing Actuary Large Corp Financial Lines` |
| **Legal Counsel** | In-house legal — corporate, data privacy, contracts. | `Legal Counsel`; `Legal Counsel Data Privacy`; `Legal Counsel Alternative Risk Transfer` |

### 9. Category Management / Buying

Procurement-side commercial roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Category Manager** | Category strategy and supplier portfolio for retailers / corporates. | `Category Manager`; `Assistant Category Manager`; `Category Manager Operations` |
| **Buyer / Procurement** | Purchasing, vendor management, strategic procurement. | `Buyer`; `Project Buyer`; `Buyer Non food` |
| **Sourcing** | Strategic sourcing, RFx management, vendor onboarding. | `International Sourcing Manager Nordics`; `Strategic Purchaser with German for Marketing`; `Regional Sourcing Purchasing` |

### 10. Retail Sales (in-store)

Customer-facing retail floor roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Sales Associate** | Generalist in-store retail clerk. | `Verkäufer`; `Sales Associate Foot Locker`; `Addetto a Vendita` |
| **Beauty / Cosmetics Advisor** | Specialty beauty/perfumery retail. | `L'Oréal Luxe Multi Brand Beauty Advisor`; `NYX PM Beauty Advisor`; `Parfümerieverkäufer Geringfügig` |
| **Visual Merchandiser** | In-store visual presentation, displays, merchandising. | `Visual Merchandiser Vollzeit 39h FO Wertheim`; `VISUAL MERCHANDISER`; `Stockroom Coordinator adidas Factory Outlet` |

### 11. Retail Management (store/branch)

In-store leadership roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Store / Branch Manager** | Store leader, P&L responsibility for a single location. | `Filialverantwortlicher`; `Store Manager`; `Floor Manager adidas Battersea` |
| **Assistant Store Manager** | Deputy / second-in-command for a store. | `STELLVERTRETENDER STOREMANAGER FILIALLEITER`; `Assistant Store Manager`; `Deputy Store Manager FO Ursus` |

### 12. Postal Delivery

Deutsche Post / DHL-style delivery work (heavy template family).

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Postal Carrier** | Letter / parcel route delivery on foot or by bike — full-time/part-time/Aushilfe. | `Postbote für Pakete und Briefe`; `Postbote Zusteller für Pakete und Briefe`; `Postbote Minijob Aushilfe` |
| **Parcel Courier** | Vehicle-based parcel delivery. | `Paketzusteller`; `Paketzusteller in Herford`; `Bezorger B Kleingoed` |

### 13. Driver / Heavy Goods / Logistics Field

External, vehicle-based logistics roles (not warehouse internal, not postal).

| Leaf | Definition | Anchor titles |
|---|---|---|
| **HGV / Heavy Goods Vehicle Driver** | Class 1/2 truck drivers, long-haul, regional. | `Lkw Fahrer Nahverkehr`; `HGV Class 1 Driver`; `Truck Driver long haul traffic Car Transport` |
| **Last-Mile / Home Delivery Driver** | Smaller-vehicle final-mile delivery. | `HGV Class 2 Home Delivery`; `Class 2 Home Delivery Driver`; `Drivers Mate` |
| **Forklift Operator** | Industrial vehicle operators; warehouse-adjacent. | `Staplerfahrer`; `Hochregalstaplerfahrer`; `Schubmaststaplerfahrer` |

### 14. Warehouse & Inventory Operations

Internal logistics inside a building.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Warehouse Worker** | Lager, picker, packer, shipping/receiving operatives. | `Lagermitarbeiter`; `Warehouse Operative`; `Mitarbeiter Service Delivery` |
| **Warehouse Supervisor / Team Lead** | Shift supervisor, group leader within a warehouse. | `Warehouse First Line Manager`; `Schichtleiter Logistik`; `Teamleiter im Paketzentrum` |
| **Logistics Coordinator** | Cross-functional logistics, transport planning, supply-chain coordination. | `Logistics Transport Planner`; `Transport Shift Manager`; `Disponent in Logistik Nahverkehr` |

### 15. Automotive Service / Vehicle Repair

Cars / trucks / fleet maintenance and inspection.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Vehicle Mechanic / KFZ Mechatroniker** | Mechanic / mechatronics technician for cars and commercial vehicles. | `KFZ Mechatroniker mechaniker LKW Daimler Truck AG`; `Kfz Mechatroniker für Nutzfahrzeugtechnik`; `Passenger Cars Diagnostic Technician` |
| **Vehicle Inspector / Tasador** | Insurance- and resale-side vehicle damage / valuation roles. | `Tasador a Comercial V.O. Sevilla`; `Inspetor Automóvel Relocação Alemanha`; `Perito a de vehículos para Alemania` |
| **Body Shop / Painter** | Karosserie, paint, finish work. | `Karosseriemechaniker KFZ Lackierer`; `Pintor a de vehículos para Alemania`; `Mobiler KFZ Trainer Lackierer Meister` |

### 16. Healthcare

Medical, paramedical, and adjacent clinical roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Audiologist / Hearing Aid Specialist** | Hearing tests, fittings, audiology consults. | `Hearing Aid Audiologist`; `Audiologist`; `Audicien Audioloog Lapperre Leuven` |
| **Medical Representative** | Pharma/device sales rep visiting clinics. | `Medical Representative`; `Clinical Engagement Representative UK`; `Medical Education Partner European Universities` |
| **Clinical Specialist** | Clinical advisory, medical-device fitting, medical-content roles. | `Clinical Specialist Audiologe`; `Associate Medical Editor Anesthesiology`; `Senior Financial Editor` |

### 17. Project Management

Cross-functional delivery roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Project Manager** | Single-project ownership, time/cost/scope. | `Project Manager`; `Project Manager Inhouse Consulting Regulatory Change`; `Projektmanager` |
| **Program Manager** | Multi-project programmes, portfolio-level coordination. | `Strategic Programme Manager`; `Apprentice Engineer Programme 2026`; `Allianz Apprenticeship Programme` |
| **Project Coordinator** | Junior PM, scheduling, status reporting. | `Project Coordinator`; `Project Coordinator Flight Test Means`; `Industrial Projects Coordinator` |

### 18. Consulting

External / internal advisory roles.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Strategy Consultant** | Top-level strategic advisory, transformation, corporate strategy. | `Transformation Consultant`; `Consultant Allianz Consulting`; `Consult Partner Insurance` |
| **Technology / IT Consultant** | Implementation and integration consulting (SaaS, ERP, cyber). | `Consultant Success Factors`; `Privacy Consultant`; `Automotive Security Consultant` |
| **AI / Data Consultant** | Applied AI/ML/data consulting. | `Applied AI Solution Consultant`; `AI Business Consultant Multi Industry`; `AI Business Consultant FSS` |
| **Business Consultant** | Generalist process / management consulting. | `CRM Sales and Service Functional Consultant`; `Solutions Consultant`; `Business Consultant` |

### 19. Finance & Accounting / Controlling

Internal finance.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Accountant** | GL, AR, AP, accounting operations. | `Accountant General Ledger`; `Accountant Accounts Receivable Debitorenbuchhaltung`; `P&C Accountant` |
| **Financial Controller** | Cost and profitability control, FP&A, controlling. | `Financial Controller Workforce Cost Management`; `Vinted Go Finance Control Manager`; `Contrôleur de Gestion` |
| **Tax Specialist** | Corporate tax, VAT, transfer pricing. | `Tax Accountant`; `Staff Product Manager Billing VAT`; `Specialist GBS Credit & Collections` |
| **Treasury / Investment** | Treasury, FX, cash management, investment management. | `Investment Treasury Specialist`; `Manager Corporate Treasury Asset Based Finance`; `Quant Portfolio Manager` |

### 20. Creative / Media / Content

Visual, written, audiovisual creative work.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Graphic / Visual Designer** | Visual design, brand assets, graphic production. | `Graphic Designer`; `Product Designer`; `Product Designer Mobile App` |
| **Content Creator / Copywriter** | Written content for marketing, blogs, social. | `Werkstudent Content Creator`; `Content Marketing`; `Copywriter` |
| **Editor (Publication / Video)** | Editorial roles for publications or post-production. | `Senior Financial Editor`; `Project Editor DK + DKUK`; `Video Editor Working Student` |
| **Photographer / Videographer** | Lens-based content production. | `Mobiler Produktfotograf`; `Fotografo Automotive`; `Videographer` |
| **Journalist / Communications** | Journalism, technical writing, internal comms. | `Technischer Redakteur Ersatzteilkatalog`; `Journaliste interne H/F`; `Communications Manager Press Office & Issues Management` |

### 21. Facilities & Security

Building services and protective services. Merged per 3a final review (small categories with overlapping candidate audience).

| Leaf | Definition | Anchor titles |
|---|---|---|
| **Cleaner / Sanitation** | Cleaning, refuse, sanitation operatives. | `Reinigungskraft`; `REINIGUNGSKRAFT`; `Auto Poetser` |
| **Security Guard** | Site security, patrol, access control. | `Sicherheitsmitarbeiter`; `Security Guard`; `Sicherheitsmitarbeiter militärische Liegenschaften` |
| **Facilities Coordinator** | Building maintenance, facility management, HSE site roles. | `Facility Manager`; `Facility Coordinator`; `Health and Safety Associate H/F` |

### 22. HR / People Operations

People-side functions inside the company. Distinct candidate population — HR generalists and recruiters won't apply to engineering filters and vice versa.

| Leaf | Definition | Anchor titles |
|---|---|---|
| **HR Generalist** | Multi-function HR role at smaller orgs or junior level — admin, employee relations, basic payroll. | `HR Generalist Schwerpunkt Payroll & Administration`; `HR`; `People Generalist Poland` |
| **Talent Acquisition / Recruiter** | Sourcing, screening, hiring; pipelines and employer branding. | `Talent Acquisition Partner`; `Corporate Recruiter 32 40 uur`; `Recruiter` |
| **HR Business Partner** | Strategic HR partner aligned to a business unit; performance management, organizational design. | `HR Business Partner`; `People Partner Revenue`; `HR Scaling Manager Europe` |
| **Compensation & Benefits** | Comp, benefits, payroll specialists, total reward design. | `Manager Compensation`; `CZ&SK Payroll Manager`; `Core HR and Payroll Specialist` |
| **People Operations / HRIS** | HR systems, automation, ops, analytics, shared services. | `People Operations Manager`; `HR Operations Specialist`; `HR Shared Services Benelux` |

### Other / Uncategorized

Single catch-all leaf for titles that genuinely don't fit any of the 82 leaves above. Acceptable to land 5–10% of the corpus here. Examples that should land here: one-off niches (the n=1 "Women's Professional Soccer Player"), highly degraded titles where Phase 3a strip leaves nothing classifiable, dietitians / nutritionists / physiotherapists (the small Allied Health cohort folded here per Phase 3b decision), public-sector / government / agriculture roles if any (essentially absent from this corpus).

---

## Resolved during 3b draft review (2026-05-03)

Four open questions raised in the initial draft, resolved by the user:

1. **HR / People Operations as own top-level → YES.** Added as top-level #22 with 5 leaves (HR Generalist, Talent Acquisition / Recruiter, HR Business Partner, Compensation & Benefits, People Operations / HRIS).
2. **Customer Service depth → keep at 4 leaves.** Don't split deeper for v1; the 4-leaf grain (CSR, Customer Success, Technical Support, Claims Handling) is enough for filter-as-narrow-down purposes.
3. **Allied Health → fold into Other.** The corpus has only ~5 dietitian/nutritionist/physiotherapist titles. Not enough to anchor a leaf; future-proof if corpus expands by re-introducing.
4. **Wealth / Financial Sales → fold into Sales Representative.** The 230-title Allianz `Conseiller en Gestion de Patrimoine` family is template-noise inside generic Sales Rep. Licensing requirements are description-level signal, not role-taxonomy signal. Per design-principles §11 (relevance > volume), sub-leaving by company template is over-specification.

Plus a fifth point caught during review:

1. **Full-Stack Engineering as own leaf in Software & Data → YES.** Initial draft folded Full-Stack into Backend; corpus probe found 72 distinct `Full-stack` titles (~35% of SW dev population). Subjective error in the draft, corrected to its own leaf.

---

## What this doc enables (forward-looking)

- **Phase 3c** reads this as the prompt's classification target. Each title is assigned to exactly one leaf.
- **Phase 4 (tech stack)** uses the **Software & Data Engineering** subtree to scope its analysis — only titles classified under leaves 1.1–1.6 get tech-stack-vocab analysis.
- **Phase 5 (dedup)** runs *within* leaves, not across — collapsing 600 Postbote variants is fine; collapsing across distinct functions is not.
- **The future filter UI** materializes this as a 22-button or 22-row dropdown with optional sub-leaf refinement.

When new corpus data arrives (Phase 7), this doc updates first; then the classifier re-runs.
