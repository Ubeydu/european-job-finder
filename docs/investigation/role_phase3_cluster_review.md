# Phase 3a — cluster review (Claude's pre-pass)

A first-pass review of `role_phase3_cluster.md` to spare the user from scanning 60 multilingual cluster rows by hand. Output: per-cluster verdicts, a draft taxonomy, and a short list of structural decisions that need user judgment before we move to Phase 3b.

Hand-curated, not auto-generated. Update by editing this file directly.

---

## Post-fix update — 2026-05-03

The data-quality issues flagged in the original review (~800 titles in 5 stripping-artifact clusters) have been **patched and the pipeline re-run**. Diff:

- **`pipeline/role_vocabulary.py`** patched with three post-strip cleanup passes: trailing-asterisk strip (`Verkäufer*` → `Verkäufer`), leading-asterisk strip (`* IM VERKAUF` → `IM VERKAUF`), leading preposition/article strip (`im Verkauf` → `Verkauf`, `in Net Revenue Management` → `Net Revenue Management`), plus a fall-back-to-original safeguard for degenerate strips.
- **Pipeline re-run end-to-end**: strip → embed (65s) → cluster → label (cache cleared, ~3 min Ollama).
- **Result:** the 5 artifact clusters are gone. `Werkstudent (m/w/d) im Verkauf` now strips to `Verkauf` and clusters with other sales jobs.
- **Smaller residual issue surfaced:** ~235 titles previously stripped to `im X` are now stripped to bare single-noun `X` (`Talent Acquisition`, `Procurement`, `Social Media`, `Umweltschutz`). They form a single "short stripped fragment" cluster (k=100 #38, label "Business Operations Specialist") rather than redistributing by their actual function. Smaller blast radius (235 vs 800) and Phase 3c LLM classification handles individual titles by content, so this is acceptable to leave for 3c.
- **All cluster IDs in the per-cluster tables below are PRE-FIX.** Substantive findings (the 19 top-level categories, the 4 decisions, the title-shape suffix problem) are unchanged — those are based on cluster *contents*, not cluster IDs.

The post-fix `docs/investigation/role_phase3_cluster.md` reflects the new clustering. Original per-cluster tables in this review preserved below for traceability of the reasoning.

---

## TL;DR

- **Reviewed all 100 k=100 clusters + top-30 HDBSCAN** (130 clusters total covering 100% of corpus).
- **Calibration:** AI labels are accurate ~60% of the time — perfect on tight template clusters (Postbote, Verkäufer, Ausbildung), unreliable on diffuse polyglot clusters. Take labels as a *navigation aid*, not as ground truth.
- **Draft taxonomy:** **~19 working top-level function categories** after extending review to clusters #31–100 (5 new categories surfaced from the smaller clusters).
- **Four structural decisions need your call** before Phase 3b. Listed at the bottom.
- **Two data-quality issues confirmed** by extended review: ~635 titles in 3 separate clusters are pure stripping artifacts (`im Verkauf`, `* IM VERKAUF`, `in Net Revenue Management` etc.). Strip vocab needs a follow-up patch; deferred, not a blocker.

---

## Calibration spot-check (5 random k=100 clusters)

| Cluster | AI label | Sample contents | Verdict |
|---:|---|---|---|
| 19 | Postal Delivery Worker | All `Postbote für Pakete und Briefe` | ✅ accurate |
| 71 | Environmental Health and Safety Specialist | Officer Accounts Payable, Legal Counsel, Underwriter, Information Security GRC | ❌ wrong (it's insurance/compliance) |
| 23 | Retail Sales Associate | Mostly `Verkäufer`, with stray `Buyer` / `Merchandiser` mixed in | ⚠️ mostly accurate (~90%) |
| 96 | Production Operations Management | Systems Administration, Supply Chain, SW Products, Battery Passport, Import Distribution Planner | ❌ wrong (heterogeneous) |
| 13 | Retail Sales Associate Training | All `Ausbildung zum Verkäufer/Kaufmann im Einzelhandel` | ✅ accurate |

**3 of 5 are accurate.** Labels reliably summarize tight clusters; they confidently mislabel polyglot clusters with plausible-sounding names. **Verdict: trust labels for template clusters, verify samples for anything that sounds vague or generic.**

---

## Per-cluster verdicts — k=100 top-30

Verdict legend: 🟢 keep (clean function), 🔵 template (narrow but pure), 🟡 keep with caveat, 🔴 messy/polyglot, ⚪ title-shape cluster (groups by suffix, not function).

| # | Size | AI label | Verdict | Notes |
|---:|---:|---|---|---|
| 19 | 654 | Postal Delivery Worker | 🔵 | Pure Postbote template. → **Postal Delivery** |
| 52 | 546 | Financial Services Operations Specialist | 🔴 | Mostly stripping artifacts (`Supply Chain`, `IT`, `Initiative application`, `Mandatory in Sustainability`). Garbage cluster. |
| 71 | 535 | Environmental Health and Safety Specialist | 🟢 | Label wrong. Actual content: insurance / underwriting / legal counsel / compliance (mostly Allianz). → **Insurance & Compliance** |
| 95 | 482 | Revenue and Operations Management | 🟢 | Broad "Manager (X)" cluster across domains. → **General Management** |
| 7 | 470 | Postal Delivery Worker | 🔵 | Postbote variant. → **Postal Delivery** |
| 46 | 468 | Industrial Engineering Specialist | 🟢 | Quality, Safety, Manufacturing Process, Aircraft engineers. → **Industrial Engineering** |
| 65 | 467 | Backend Software Engineering | 🟢 | Software / iOS / Security / Fullstack. → **Software Engineering** |
| 23 | 452 | Retail Sales Associate | 🟢 | Mostly Verkäufer, a few Buyer/Merchandiser strays. → **Retail Sales** |
| 50 | 445 | Specialist Operations and Support Roles | ⚪ | **Title-shape cluster** — every title ends in "Specialist" but functions span Marketing, Finance, HR, IT, Quality, Investment. Don't trust as a category. |
| 36 | 432 | Post-Sales Service Technician | 🔴 | Polyglot mess: Courier, Buyer, HRIS, Actuary, Visual Merchandiser, LGV Driver. |
| 96 | 421 | Production Operations Management | 🔴 | Polyglot: Systems Admin, Supply Chain, SW Products, Manufacturing, Battery Passport. |
| 20 | 409 | Category Management Specialist | 🟡 | Manager-level with domain prefix; mostly genuine "Manager (X)". Overlaps cluster 95. → **General Management** |
| 2 | 407 | Retail Sales Associate | 🔵 | Verkäufer Teilzeit / Postfiliale. → **Retail Sales (part-time variant)** |
| 21 | 401 | Courier and Postal Delivery Specialist | 🔵 | Pure Ausbildung Kurier template. → **Apprenticeship → Courier** |
| 68 | 399 | Operations and Administrative Support | 🔴 | Heterogeneous: Coordinators + Directors mixed (Finance Director with Coordinator Payroll). |
| 13 | 385 | Retail Sales Associate Training | 🔵 | Ausbildung Verkäufer/Kaufmann. → **Apprenticeship → Retail** |
| 63 | 384 | Sales and Business Development | 🟢 | Sales Executive, Sales Manager, Sales Compensation Manager. → **Sales / Account Management** |
| 98 | 375 | Operations and Business Support | 🔴 | Mix of HR Ops, SC Ops, Production Ops, GTM Ops. Heterogeneous. |
| 3 | 367 | Postal Delivery Assistant | 🔵 | Postbote Minijob Aushilfe. → **Postal Delivery (part-time)** |
| 59 | 355 | Aircraft Maintenance Specialist | 🟢 | Maintenance Engineer / Technician (mostly Airbus/aerospace, plus AI Predictive Maintenance stray). → **Maintenance & Technician** |
| 31 | 354 | Human Resources Specialist | 🔴 | Label wrong: Director Data Science, E-Mobility Strategy, Change & Transformation. Looks like "Strategy / Director-level" but heterogeneous. |
| 97 | 353 | Manufacturing and Engineering Specialist | 🟢 | Label wrong but content clean: Rust / Kotlin / Full-Stack / ML / Computer Vision Engineers. → **Software Engineering (specialized stacks)** — could merge with 65. |
| 99 | 350 | Account Management and Sales | 🟢 | Account Executive, Key Account Manager. Clean. → **Sales / Account Management** |
| 34 | 346 | Software Development Engineer | 🟢 | Embedded Software, Flight Test SW, Robotics Research Engineer. → **Software Engineering (embedded/research)** — could merge with 65/97. |
| 11 | 345 | Customer Support Specialist | 🟢 | Customer Service Rep, Customer Care, multilingual support agents. → **Customer Service & Support** |
| 77 | 343 | Retail Sales Associate Training | 🔵 | Variant of cluster 13. → **Apprenticeship → Retail** |
| 12 | 341 | Business Data and Analytics Specialist | 🟢 | Data Scientist, Data Analyst, Pricing Analyst. → **Data & Analytics** |
| 86 | 327 | Retail Sales and Customer Support | ⚪ | **Title-shape cluster** — "Assistant" / "Associate" suffix; functions span Executive Assistant, Assistant Manager, Accounting Associate. |
| 69 | 305 | Retail Sales Associate | 🟢 | Foot Locker / sports retail templates. → **Retail Sales** |
| 51 | 297 | Warehouse and Inventory Management | 🟢 | Lagermitarbeiter, warehouse worker, warehouse helper. → **Warehouse & Logistics Operations** |

**k=100 verdict counts:** 🟢 keep × 13, 🔵 template × 8, 🟡 keep-with-caveat × 1, 🔴 messy × 6, ⚪ title-shape × 2.

**~70% of the top-30 clusters are usable as taxonomy seeds.** The remaining 30% (messy + title-shape) tell us *how* k-means fails on this corpus, not what categories exist.

---

## Per-cluster verdicts — HDBSCAN top-30

HDBSCAN found pure template families almost exclusively. Easy review.

| # | Size | AI label | Verdict | Notes |
|---:|---:|---|---|---|
| 44 | 314 | Postal Delivery Worker | 🔵 | Postbote. → **Postal Delivery** |
| 25 | 309 | Postal Delivery Worker Training | 🔵 | Ausbildung Kurier. → **Apprenticeship → Courier** |
| 59 | 236 | Retail Sales Associate | 🔵 | Verkäufer (DE/PL/NL). → **Retail Sales** |
| 0 | 231 | Wealth Management Financial Advisor | 🔵 | French Conseiller Patrimoine / Protection Sociale (Allianz France template). → **Sales / Financial Advisor** |
| 45 | 215 | Postal Delivery Worker | 🔵 | Postbote variant. |
| 40 | 172 | Postal Delivery Worker | 🔵 | Postbote Minijob variant. |
| 22 | 151 | Mechatronics Apprenticeship Program | 🔵 | Daimler Truck Ausbildung Mechatroniker. → **Apprenticeship → Industrial Mechanic** |
| 67 | 123 | Retail Sales Associate Training | 🔵 | Ausbildung Verkäufer/Kaufmann. |
| 55 | 118 | Backend Engineering Team Member | 🔵 | Software Engineer / Data Engineer. → **Software Engineering** |
| 48 | 111 | Sales and Business Training Program | 🔵 | Abiturientenprogramm Handelsfachwirt. → **Apprenticeship → Retail Trade Diploma** |
| 58 | 100 | Sales and Account Management | 🔴 | **Stripping artifact** — all titles are just `im Verkauf` (German preposition + noun, leftover after stripping `Werkstudent (m/w/d)`). |
| 2 | 100 | Retail Store Manager Assistant | 🔵 | DM-drogerie STOREMANAGER*/STELLVERTRETENDER template. → **Retail Management** |
| 20 | 100 | Commercial Driver Training Program | 🔵 | Ausbildung Berufskraftfahrer. → **Apprenticeship → Driver** |
| 31 | 99 | Retail Sales Associate | 🔵 | Italian `Addetto a Vendita` template. |
| 3 | 92 | Logistics and Supply Chain Management | 🔵 | Duales Studium BWL Logistik. → **Apprenticeship → Logistics** |
| 21 | 91 | Warehouse Logistics Specialist | 🔵 | Ausbildung Fachkraft Lagerlogistik. → **Apprenticeship → Warehouse** |
| 6 | 90 | Sales / Account Management Representative | 🔵 | French `Collaborateur Charge Des Ventes`. |
| 68 | 89 | Retail Sales Associate Training | 🔵 | Variant of 67. |
| 26 | 88 | Postal Delivery Worker Training | 🔵 | Variant of 25. |
| 10 | 84 | Industrial Training Apprentice Program | 🔵 | French `ALT 2026 Apprenti` (Airbus apprenticeships). → **Apprenticeship → French ALT programs** |
| 38 | 83 | Postal Delivery Courier Service Worker | 🔵 | Postbote Abrufkraft variant. |
| 52 | 82 | Retail Store Management | 🟢 | Label slightly off: actual content is Category Manager / Assistant Category Manager / Customer Development Assistant Manager. → **Category Management / Buying** |
| 19 | 82 | Part Time Sales Associate | 🔵 | DM-drogerie VERKÄUFER* TEILZEIT. |
| 47 | 80 | Sales and Business Development Training | 🔵 | Ausbildung Fachwirt Vertrieb. → **Apprenticeship → Sales/Business** |
| 11 | 75 | Store or Branch Manager | 🔵 | DE Filialverantwortlicher. → **Retail Management** |
| 1 | 75 | Leadership and Team Management | 🔴 | **Title-shape artifact** — mixes FÜHRUNGSKRAFT* (leadership) with REINIGUNGSKRAFT* (cleaning staff). Both end in `-KRAFT*` so cluster grouped them. |
| 57 | 74 | Sales and Product Management | 🟢 | Product Manager / Marketing Manager. → **Product Management** |
| 15 | 72 | Retail Sales Associate | 🔴 | **Stripping artifact** — `* IM VERKAUF` repeated (asterisk left over from gender-marker strip + preposition). |
| 18 | 71 | Part-time Sales Assistant | 🔵 | DM-drogerie VERKAUFSHILFE* TEILZEIT. |
| 13 | 71 | Heavy Goods Vehicle Driver | 🔵 | LKW Fahrer Nahverkehr. → **Driver / Logistics** |

**HDBSCAN verdict counts:** 🔵 template × 26, 🟢 keep × 2, 🔴 messy/artifact × 2.

**HDBSCAN is doing the template-discovery job perfectly** — almost every cluster is a clean template family. Two stripping artifacts surfaced (clusters 58 and 15) that I'd flag for follow-up on the strip vocab.

---

## Draft taxonomy (~14 top-level categories)

Built from the 🟢 + 🔵 verdicts above, organized by function not by template family.

| # | Top-level category | Source clusters (k=100, HDBSCAN) | Notes |
|---:|---|---|---|
| 1 | **Software & Data Engineering** | k=65, k=97, k=34, hdb=55 | Could split into "Software Engineering" + "Data Engineering" later |
| 2 | **Data & Analytics** | k=12 | Analyst / Data Scientist roles |
| 3 | **Industrial / Manufacturing Engineering** | k=46, k=59 | Quality, Safety, Aircraft, Maintenance |
| 4 | **Sales / Account Management** | k=63, k=99, hdb=0, hdb=6 | Includes financial advisor templates |
| 5 | **Customer Service & Support** | k=11 | Multilingual customer reps |
| 6 | **Marketing & Product Management** | hdb=57 | Product Manager / Marketing Manager / Brand Manager |
| 7 | **General / Cross-Functional Management** | k=95, k=20 | "Manager (domain)" without further function specificity |
| 8 | **Insurance & Compliance** | k=71 | Allianz-heavy: Underwriter, Compliance, Information Security GRC, Legal Counsel |
| 9 | **Category Management / Buying** | hdb=52 | Category Manager, Buyer |
| 10 | **Retail Sales (in-store)** | k=23, k=2, k=69, hdb=59, hdb=31, hdb=19, hdb=18 | Includes part-time and asterisk-template variants |
| 11 | **Retail Management (store/branch)** | hdb=2, hdb=11 | Filialverantwortlicher, Store Manager |
| 12 | **Postal Delivery (Postbote)** | k=19, k=7, k=3, hdb=44, hdb=45, hdb=40, hdb=38 | Deutsche Post template family |
| 13 | **Driver / Heavy Goods / Logistics Field** | hdb=13 | LKW Fahrer, courier driver |
| 14 | **Warehouse & Inventory Operations** | k=51 | Lagermitarbeiter, warehouse worker |
| 15 | **Apprenticeships / Training Programs** | k=21, k=13, k=77, hdb=22, hdb=20, hdb=21, hdb=3, hdb=10, hdb=25, hdb=26, hdb=47, hdb=48, hdb=67, hdb=68 | Discussed below — needs design decision |

That's **14 substantive top-level categories**, plus a 15th that depends on how you handle apprenticeships.

---

## Decisions needed from you

### 1. Apprenticeships — own bucket, or classify by target function?

The corpus has 14+ HDBSCAN cluster families that are pure apprenticeship templates: Ausbildung Verkäufer (retail), Ausbildung Kurier (postal), Ausbildung Mechatroniker (mechanic), Ausbildung Fachkraft Lagerlogistik (warehouse), Duales Studium BWL Logistik, French ALT 2026 programs (varied target functions), etc.

Two options:
- **(A) "Apprenticeship" as a top-level category** with sub-categories by target function. Simple but creates a parallel taxonomy.
- **(B) No "Apprenticeship" category** — each apprenticeship classifies by target function, and `seniority=internship` filter handles the contract type. Aligns with [design-principles.md §8](../design-principles.md#8-solution-oriented-not-exploration-oriented) (function-style) and §5 (multi-signal reconciliation, same as Phase 2).

I lean **(B)**. Apprentices and full-time staff in the same function compete for the same candidate's interest; separating them across taxonomy axes (one for function, one for contract type) is cleaner. But (B) means we need to *parse the target function out of the apprenticeship title* — Phase 3c's LLM step is well-suited for this since heuristic regex handles the cleanest templates.

### 2. Title-shape clusters — what to do with "Specialist" / "Assistant" / "Associate"?

Two of the top-30 k=100 clusters group by title suffix rather than function:
- Cluster 50 (n=445): everything ends in "Specialist" but spans Marketing, Finance, HR, IT, Quality, Investment.
- Cluster 86 (n=327): "Assistant" / "Associate" suffix; same diversity.

The bge-m3 embedding sees the suffix as a strong signal. For taxonomy purposes we should *split* these by their actual function (Phase 3c LLM step). For the cluster review, the question is: do you want me to flag these explicitly during the LLM classification step in 3c, or accept that ~700 titles will need re-classification later?

I'd flag them explicitly. The Phase 3c prompt should say: "ignore suffix words like Specialist/Assistant/Associate when picking a function category."

### 3. Software Engineering — one category or multiple?

Three k=100 clusters all look like software/hardware engineering: cluster 65 (general SW), cluster 97 (specialized stacks like Rust/Kotlin/ML), cluster 34 (embedded/research). bge-m3 splits them; a human probably wouldn't.

Two options:
- **(A) One "Software & Data Engineering" leaf**. Simpler, ignores stack specialization.
- **(B) Sub-leaves per stack/specialization**. Granular, but the data is split semi-arbitrarily between general and specialized.

I lean **(A)** for v1 — the candidate filter "is this software work" is the load-bearing one. Sub-categorization by stack is what the **tech-stack filter** (Phase 4) handles. Avoid duplicating the dimension.

### 4. ESCO comparison — still useful, or skip?

Per the analysis-plan, the next 3a substep is "compare draft list against ESCO top-level occupational groups." Now that we have a data-driven 14-category draft, the question is whether ESCO comparison adds rigor or is just bureaucracy.

Argument for: ESCO is the EU-official taxonomy; cross-checking against it surfaces categories we missed (e.g., Healthcare, Education, Public Administration, Hospitality — none of these appear in our top-30 because the corpus under-represents them, but they exist in our data).

Argument against: bureaucratic; we can spot the gaps ourselves if we list ESCO's top-level groups manually.

I'd do a *light* ESCO pass — list ESCO's ~10 top groups, ask whether any of them are functions we've missed, add them as empty buckets if so. ~30 minutes of work, not a full integration.

---

## What I skipped (and why)

- **k=20 and k=50 sections** in the cluster report — supersedes by k=100 for taxonomy purposes. k=20 is too coarse (every cluster is a polyglot blend); k=50 is intermediate.
- **HDBSCAN noise (76.5% of corpus, 18,101 titles)** — these are the diverse long tail. k-means k=100 covers them by forcing assignment; HDBSCAN correctly leaves them out of dense clusters. They're handled by the k=100 buckets.
- **Bottom 39 HDBSCAN clusters** — top-30 captures the meaningful template families.

---

## Extension — review of k=100 clusters #31–100 (added 2026-05-03)

The original review covered top-30 by size. Extended via `role_phase3_label_more.py` to label and review the remaining 70 clusters, closing the 48% coverage gap noted earlier. Below: the 5 new top-level categories that surfaced, plus the data-quality issues the extended sample confirmed.

### New top-level function families (not in original 14)

| # | Category | Source clusters | Approx. titles | Notes |
|---:|---|---|---:|---|
| 15 | **Automotive Service / Vehicle Repair** | #32, #76, #85, #98, #88 | ~600 | KFZ Mechatroniker, Diagnostic Technician, Daimler Truck mechanics, Spanish/Portuguese auto workers being recruited for Germany. Distinct candidate pool from general industrial engineering. |
| 16 | **Healthcare / Audiology** | #81 | 107 | Hearing Aid Audiologists across UK/FR/NL/BE/IT. Small but the only Healthcare cluster surfaced — hints there may be more healthcare in the diverse k=100 tail not captured here. |
| 17 | **Project Management** | #41 | 250 | Project Manager / Project Coordinator / Projektmanager. Currently folded into "General Management" but distinct enough to break out. |
| 18 | **Consulting** | #37 | 259 | AI/Privacy/Security Consultants, plus Allianz Consulting roles. Cleaner pull-out than "General Management". |
| 19 | **Finance & Accounting / Controlling** | #72 | 146 | Financial Controller, Sales Controller, Vinted Go Finance Control, Contrôleur de Gestion. Originally absorbed into "Insurance & Compliance" but Insurance is Allianz-specific while Controlling is broad. |

Optional sub-categories worth surfacing inside existing top-levels (NOT new top-levels):

- **Solution / Enterprise Architecture** (#62, ~177 titles) — sub of Software & Data Engineering.
- **Beauty / Cosmetics Retail** (#92 + #93, ~150 titles) — sub of Retail Sales.
- **IT Management & Operations** (#56, ~192 titles) — sub of Software & Data Engineering OR could become its own category if you want IT roles separate from software dev.
- **Shift Supervisor / Production Supervisor** (#79, ~117 titles) — sub of Production / Operations.
- **Working Student / Pflichtpraktikum / Trainee Programs** (#39, #59, #47, #100, ~700 titles total) — feeds into "Apprenticeship" or distributes by target function per Decision #1.

### Updated count: ~19 top-level function categories (was 14)

This is the working number for Phase 3b. ESCO comparison may surface 1–2 more (Healthcare in particular is under-represented in our top clusters because the corpus skews logistics/retail/MNC-tech).

### Data-quality issues confirmed at scale

Extended review surfaced 3 clusters that are *entirely* stripping artifacts — the strip script removed `Werkstudent (m/w/d)` or similar prefixes and left dangling preposition-noun fragments:

| Cluster | Size | Sample (representative) |
|---:|---:|---|
| k=100 #38 (c37) | 258 | `in Net Revenue Management`, `in CyberSecurity`, `in Logistics and Digital Supply Chain`, `im Bereich Group Controlling d m w` |
| k=100 #43 (c10) | 245 | `* IM VERKAUF`, `FÜHRUNGSKRAFT* DRITTKRAFT*` |
| k=100 #74 (c61) | 132 | `Sales`, `im Verkauf`, `im Einkauf` |
| HDBSCAN #58 | 100 | `im Verkauf` ×100 |
| HDBSCAN #15 | 72 | `* IM VERKAUF` ×72 |

**Total ≈ 800 titles affected.** That's 3.4% of the corpus. The strip vocab in `pipeline/role_vocabulary.py` is over-aggressive on a few constructions:
- DE pattern `Werkstudent (m/w/d) im Verkauf` strips to just `im Verkauf` (preposition+noun).
- DE pattern `Werkstudent (m/w/d) in Net Revenue Management` strips to `in Net Revenue Management`.
- DE pattern `WERKSTUDENT* IM VERKAUF` strips internship-marker but leaves the asterisk-noise + preposition.

**Fix candidates** (deferred, low priority):
1. After stripping internship markers, also strip leading preposition+article (`im`, `in`, `als`, `for`, `als`).
2. Strip leading bare asterisks `\*\s+`.
3. If after all stripping the title starts with a preposition, fall back to original title for embedding (we already cache the original).

Not a Phase 3a blocker — Phase 3c LLM classification will handle these titles correctly when fed the original (un-stripped) text. Worth a 30-minute strip-vocab patch in a follow-up.

### Title-shape clusters in the extended pull (Decision #2 reinforced)

Five more title-shape clusters surfaced in the extended review (in addition to "Specialist" and "Assistant/Associate" from the original):

| Cluster | Suffix | Size | Functions mixed inside |
|---:|---|---:|---|
| k=100 #50 (c35) | "Expert" | 214 | Cyberdefense Expert, Air Freight Expert, Information Security Expert, Accounting Expert |
| k=100 #58 (c88) | "Team Leader" / "Teamleider" / "Teamleiter" | 189 | Packaging Development, Plant Communication, Facility Utilities, Production |
| k=100 #64 (c24) | "Partner" | 167 | People Partner, Talent Acquisition Partner, Finance Business Partner, Consult Partner |
| k=100 #66 (c76) | "Minijob" | 159 | Verkäufer Minijob, Lagermitarbeiter Minijob, FINN Station Minijob |
| k=100 #40 (c6) | "Part Time / Full Time" | 251 | HGV Driver, Product Analyst, Manager Compensation, Servicekraft |

**Total ~1,000 additional titles** affected by suffix-driven clustering. Same Phase 3c-LLM-classification fix from Decision #2 applies — prompt tells the LLM to ignore suffix words like Expert/Team Leader/Partner/Minijob/Part Time.

### Coverage now

| Layer | Before extension | After extension |
|---|---:|---:|
| k=100 clusters reviewed | 30 | **100** |
| Titles covered by reviewed k=100 clusters | 12,215 (51.6%) | **23,653 (100%)** |
| New top-level categories surfaced | — | **+5** (Automotive Service, Healthcare, Project Mgmt, Consulting, Finance) |
| Stripping artifacts confirmed | 2 small HDBSCAN clusters | **5 clusters, ~800 titles** |
| Title-shape clusters confirmed | 2 | **7** (added Expert, Team Leader, Partner, Minijob, Part/Full Time) |

---

## Where this lands

Your review of this document → confirm/edit the 14-category draft + answer the 4 decisions. Then we move to Phase 3b: write the formal taxonomy in `docs/reference/job-taxonomy.md`, integrate any missing ESCO groups, and design the Phase 3c classifier prompt that handles apprenticeships and title-shape clusters per your decisions.
