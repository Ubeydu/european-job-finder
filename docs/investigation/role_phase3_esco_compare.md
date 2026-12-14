# Phase 3a final substep — ESCO comparison (light pass)

Hand-curated. Sanity-checks the data-driven 19-category draft from `role_phase3_cluster_review.md` against ESCO / ISCO-08, the EU's standard occupational taxonomy. Goal per [analysis-plan.md §3a](../analysis-plan.md#phase-3--job-taxonomy--role-classification): "Compare draft list against ESCO top-level occupational groups" — find function families our cluster review missed because the corpus under-represents them.

Method: enumerate ISCO-08's 10 top-level major groups (the EU standard, stable, well-known), map each against our 19 draft categories, then probe the corpus for keywords from any ISCO group that doesn't have a matching category. If a probe returns ≥30 corpus titles for a real function family, that's a candidate addition.

---

## ISCO-08 major groups (the ESCO seed)

| # | Major group | Skill level | Examples |
|---:|---|---|---|
| 1 | Managers | 4 | Chief executives, hospitality/retail/services managers, production managers |
| 2 | Professionals | 4 | Science & engineering, health, teaching, business, legal, ICT, social/cultural |
| 3 | Technicians and Associate Professionals | 3 | Engineering technicians, health associates, business associates, legal/social, ICT, other |
| 4 | Clerical Support Workers | 2 | General office, customer service, numerical/material recording, other |
| 5 | Services and Sales Workers | 2 | Personal services, sales, personal care, protective |
| 6 | Skilled Agricultural, Forestry and Fishery Workers | 2 | Crop, animal, fishery |
| 7 | Craft and Related Trades Workers | 2 | Building, metal/machinery/handicraft, electrical, food/wood/garment |
| 8 | Plant and Machine Operators, Assemblers | 2 | Stationary plant, assemblers, drivers/mobile-plant operators |
| 9 | Elementary Occupations | 1 | Cleaners, food helpers, labourers, refuse, street vendors |
| 0 | Armed Forces Occupations | varies | Officers, NCOs, other |

ISCO is **skill-level oriented** (manager > professional > technician > clerk > skilled trade > elementary), mixing function with hierarchy. Our taxonomy is **function-style** (Backend Engineering, Sales, Postal Delivery), per [design-principles §8](../design-principles.md#8-solution-oriented-not-exploration-oriented). The two won't map 1:1 — that's expected. ESCO's role here is a sanity check on coverage, not a structural template.

---

## Our 19 draft categories mapped to ISCO

| Our draft category | Maps roughly to ISCO |
|---|---|
| Software & Data Engineering | 2.5 ICT Professionals |
| Industrial / Manufacturing Engineering | 2.1 Science & Engineering Professionals + 3.1 Eng. Technicians |
| Sales / Account Management | 2.4 Business / 3.3 Business associates / 5.2 Sales |
| Customer Service & Support | 4.2 Customer service / 5.2 Sales |
| Marketing & Product Management | 2.4 Business + 1.2 Admin/Commercial Managers |
| General / Cross-Functional Management | 1.x Managers (across sub-groups) |
| Insurance & Compliance | 2.4 Business + 2.6 Legal |
| Category Management / Buying | 2.4 Business / 3.3 Business associates |
| Retail Sales (in-store) | 5.2 Sales workers |
| Retail Management (store/branch) | 1.4 Hospitality, retail, services managers |
| Postal Delivery | 9.6 Refuse and elementary / 4.4 Other clerical |
| Driver / Heavy Goods / Logistics Field | 8.3 Drivers and mobile-plant operators |
| Warehouse & Inventory Operations | 9.3 Labourers |
| Apprenticeships / Training Programs | (cross-cutting; resolves by target function per Decision #1) |
| Automotive Service / Vehicle Repair | 7.2 Metal/machinery (mechanics) + 3.1 Eng. Technicians |
| Healthcare / Audiology | 2.2 Health Professionals + 3.2 Health Associates |
| Project Management | 1.2 Admin / 2.4 Business |
| Consulting | 2.4 Business |
| Finance & Accounting / Controlling | 2.4 Business / 3.3 Business associates |

**Coverage verdict:** our 19 cover ISCO groups 1, 2, 3, 4, 8, 9 strongly, group 5 partially, group 7 partially, groups 6 and 0 not at all.

---

## Gap probe — what's in the corpus that our 19 don't cover?

For each candidate-gap ISCO area, multilingual keyword probes across all 23,654 titles. Hits are indicative — full inspection happens in 3c.

| Candidate gap | ISCO area | Raw matches | Real hits (after dedup of false positives) | Verdict |
|---|---|---:|---:|---|
| **Healthcare (broad — nurses/doctors/pharmacists/audiologists/therapists)** | 2.2 + 3.2 | 99 | ~40–50 real medical roles + the 107 Audiology cluster from cluster review = **~150** | ✅ **Add as new top-level** |
| **Creative / Media / Content** (graphic designers, journalists, photographers, content creators, technical writers) | 2.6 + 3.4 | 25 | ~20 real creative roles | ⚠️ **Add as new top-level** (small but distinct candidate pool — graphic designers won't apply to engineering filters) |
| **Security / Protective Services** (security guards, firefighters) | 5.4 | 44 | ~40 real security roles | ⚠️ **Add as new top-level** OR fold with Cleaning into "Facilities & Security" |
| **Hospitality** (chefs, cooks, waiters, hotel staff) | 5.1 | 98 | ~10–15 real (most matches are FR `Chef de` = manager prefix, not literal chef) | ❌ Skip — fold tiny presence into "Other" |
| **Education / Teaching** (teachers, professors, educators) | 2.3 | 108 | ~10 real (most matches are corporate Trainer/Instructor/Coach roles already covered by Industrial Eng / Customer Service / Sales) | ❌ Skip — formal education essentially absent from corpus |
| **Construction / Skilled Trades** (electricians, plumbers, carpenters, masons, welders) | 7.x | 37 | ~10 real construction trades (welders already in Industrial Eng cluster) | ❌ Skip — fold into Industrial Engineering |
| **Public Sector / Civil Service** | 1.1 + 2.6 | 2 | 0 real | ❌ Skip — corpus contains essentially zero government roles |
| **Agriculture / Forestry / Fishery** | 6.x | 1 | 0 real | ❌ Skip — corpus is private-sector, primary-sector absent |
| **Architecture / Real Estate** (building architects, real estate agents) | 2.1 + 3.3 + 5.2 | 220 | ~10–20 real (most matches are tech "Solution Architect" / "Data Architect" already in Software & Data Engineering) | ❌ Skip — fold tiny presence into existing categories |

### Sample evidence for the three ✅/⚠️ adds

**Healthcare (in addition to the 107-record Audiology cluster from cluster review):**
- `Medical Representative (m/f)`, `Clinical Specialist / Audiologe (m/w/d)`, `Flying Audiologist`, `Diätassistentin, Ökotrophologe, Koch diätetisch geschult, Ernährungsberaterin Vollzeit (m/w/d)` (dietitian/nutritionist), `Associate Medical Editor (Anesthesiology/Intensive Care)`.
- The 107-record Audiology cluster is real medical-device-fitting work (Hearing Aid Audiologist), not just sales. Distinct candidate population.

**Creative / Media / Content:**
- `Graphic Designer (m/f/d)`, `Video Editor Working Student`, `Werkstudent Content Creator`, `Senior Financial Editor (m/w/d)`, `Technischer Redakteur Ersatzteilkatalog (m/w/d)`, `Journaliste interne (H/F)`, `Project Editor - DK + - DKUK`.

**Security / Protective Services:**
- `Sicherheitsmitarbeiter (m/w/d)` (multiple, also in cluster review template family), `Security Guard (all genders)`, `Spezialist:in Feuerwehr und Gefahrenabwehr (m/w/d)`, `Sicherheitsmitarbeiter militärische Liegenschaften`.

---

## Recommendation

**Update the draft taxonomy from 19 to 22 top-level categories** by adding:

1. **Healthcare** — covers the Audiology cluster + scattered medical roles (~150 titles).
2. **Creative / Media / Content** — covers graphic designers, content creators, journalists, technical writers (~25–30 titles, small but distinct candidate pool).
3. **Security / Protective Services** — covers security guards, fire/emergency (~40 titles).

Open question for taxonomy doc: **should Cleaning (the 126-title REINIGUNGSKRAFT cluster from cluster review) and Security (~40 titles) merge into one "Facilities & Security" top-level**, or stay separate? Both are small. Both are blue-collar / shift-work patterns. Candidates who consider one might consider the other.

**Recommended categories to NOT add:**

- **Hospitality** — corpus has ~15 real hospitality roles (mostly `Servicekraft Gemeinschaftsverpflegung` cafeteria-style, plus 1 hotel head chef). Too small to anchor a category. Lands in "Other" or folds into Retail (cafeteria/canteen workers are Servicepersonal, similar shape to retail).
- **Education / Teaching** — basically zero formal teachers in corpus. Corporate trainers (~100 matches) already classify under Industrial Engineering / Customer Service / Sales depending on what they train.
- **Construction / Skilled Trades** — welders are already in Industrial Engineering; the rest of the trades (plumbers, carpenters, masons) are essentially absent from this corpus. Skip.
- **Public Sector**, **Agriculture** — absent from the corpus. Note in taxonomy doc as "future-proof if corpus expands" but no bucket needed for v1.
- **Architecture / Real Estate** — tech "Architect" titles are in Software & Data Engineering; building architects + real estate agents are 10–20 titles total. Skip.

---

## What this means for Phase 3b

Updated working count: **22 top-level function categories** (was 19) plus open question about Cleaning + Security merger (would land at 21 or 22).

ESCO confirmed:
- Our 19 cover the ISCO groups well where the corpus has substance.
- The 3 missing ISCO areas with real corpus presence (Healthcare, Creative, Security) become new top-levels.
- The ISCO areas without corpus presence (Agriculture, Public Sector, formal Education, Hospitality, Construction trades) we deliberately skip.

Per [design-principles §10](../design-principles.md#10-build-taxonomy-from-data-anchored-in-standards): "Hybrid: ESCO seed + bottom-up refinement." This is the bottom-up refinement step — ESCO gave us the seed sanity-check; the data tells us which seeds to use and which to drop.

Next: hand to the user for review of the 22-category list. After confirmation, draft `docs/reference/job-taxonomy.md` with sub-leaves per category (3b proper).
