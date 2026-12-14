# Search-term title-vs-description distribution analysis

**Drives**: V1 search-engine Path-A-vs-Path-B decision (issue #29).
**Script**: `research/search_term_analysis/term_distribution.py` (stdlib only).
**Outputs**: `research/search_term_analysis/data/coverage.json` + `samples_<term>.jsonl` (one per term).
**Generated**: 2026-05-08.

---

## TL;DR

Across 8 representative terms, **the description-only false-positive rate is highly term-dependent — and so is the recall cost of restricting search to titles**. Occupation-style terms (Postbote, Werkstudent, Manager) and tech-style terms (Postgres, Kubernetes, React, SAP, Frontend) sit on opposite halves of a sharp split:

- **Occupation terms** are mostly *titled* when the role is that thing. Description-only matches are a mix of "title varies but role is X" hits (Postbote: 100% real) and tangential "candidate did X previously" / "reports to a Manager" pollution (Werkstudent: 33% real; Manager: 20% real).
- **Tech terms** are rarely titled — they live almost exclusively inside the description's tech-stack list. Title-only search would surface 2 of 124 Postgres matches, 6 of 341 Kubernetes matches, 21 of 311 React matches. The stack-list mentions are mostly real (Postgres 87% / Kubernetes 93%) with the prominent exceptions of short-word substring FPs (React → "react/reactive" in English prose; SAP → ASAP/WhatsApp/Hansaplast; Frontend → Infineon scraping artifacts).

**Recommendation: Path A (multi-field with title column-weight boost), medium-to-high confidence**, because Path B's title-only default would catastrophically under-recall on tech-term searches (≥77% of real tech-term jobs reachable only via description) for ~5% noise reduction on occupation-term searches. Path A's noise risk on short/common terms (Manager: 58% of matches are description-only at 20% real) is mitigated — though not eliminated — by BM25 column-weight ranking and by the §11 corpus-pollution filter that the V1 indexer should apply at ingest.

Confidence: **medium-to-high**. Findings are sharp and directional; main caveats are sample size (8 terms is small to draw firm pollution-vs-term-shape rules) and a documented confound from §11-polluted Infineon records that inflate tech-term description-only counts (see §7).

---

## §1 — Methodology

### Term selection

Eight terms covering the description-pollution spectrum. Rationale per term:

| Term | Type | Why this term |
|---|---|---|
| `Postbote` | Occupation, multi-field favorable | High-volume Deutsche Post role; title often uses Zusteller/Fachkraft instead so description-only matches are *real Postbote jobs with non-Postbote titles* — the strongest case for multi-field |
| `Werkstudent` | Occupation, intermediate | Often *titled* as Werkstudent / Working Student; also frequently mentioned as "previous experience" in non-Werkstudent JDs — exposes the experience-history pollution pattern |
| `Postgres` | Tech, central | Common DB; rarely a job title but frequently the central data-store of a backend role — high signal for stack-list matches |
| `Kubernetes` | Tech, central | Same shape as Postgres; tests the cluster of tech-stack-listed-as-required matches |
| `React` | Tech, ambiguous English | Tests the worst case for substring matching: collides with English verb "react", noun "reaction", adjective "reactive", LLM-framework "ReAct", and French "réacteur"/"réactif" |
| `SAP` | Tech, short-name FP-prone | 3-letter substring; collides with `ASAP`, `WhatsApp`, `Hansaplast` brand etc. |
| `Manager` | High-frequency noise | Appears in nearly every JD as "hiring manager", "engineering manager", "report to a manager", "Google Tag Manager" — worst case for description-pollution |
| `Frontend` | Compound EN, polluted-by-corpus | Mostly used in tech-stack lists; ALSO collides with Infineon's CDN-path branding-data leak (§11 polluted records) |

### Matching rule

Case-insensitive Python `substring in text` match. No tokenization, no word boundaries — this matches what a trigram-tokenizer FTS index would do (and is the simplest read on what the SQLite FTS5 tokenizer would surface). Case-folded via `str.lower()` per Python's default (no Unicode-folding; German umlauts are preserved as-is).

Tokenization caveat: substring matching makes `SAP` match inside `ASAP`/`WhatsApp` and `React` match inside `réactif`. These appear as false positives in §3. The trigram-tokenizer pick is settled; this analysis treats those FPs as part of the description-pollution signal Path A would need to live with.

### Ground-truth labelling rubric

For each description-only match, classified as one of:

- **REAL X JOB** — the role meaningfully uses X such that a candidate searching for X would be satisfied finding this job. For occupations: title varies but the role IS X (e.g., "Zusteller" titled job that says "Werde Postbote..."). For tech: X is a central / required tool of the role's tech stack.
- **TANGENTIAL** — X is mentioned as nice-to-have, in a 30-tool soup, in surrounding context (company tagline, similar-jobs sidebar, "report to a Manager"), or as substring-matched-inside-other-word (ASAP, reactive, Hansaplast).
- **POLLUTED** — Infineon scraping artifact per [findings.md §11](../findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption); the actual JD body isn't visible because the description field captured the Redux/branding-data blob. *Treated as tangential* for the §3 numbers, but called out separately because the V1 indexer is expected to filter these upstream (`polluted=true` flag, ≥30k chars rule).

Ambiguous cases default to tangential per the brief's instruction. Borderline judgments noted inline.

### Sample size

15 description-only-matched records per term, sampled with `random.Random(42)` from each term's per-term pool. All 8 × 15 = 120 excerpts hand-classified by Claude in this session, with the JSON record's title + org and a ±150-char text excerpt around the first match.

### Tier-4 scoping note

The brief allowed accepting non-Tier-4 contamination (path b). It turned out unnecessary: the per-job corpus is `research/filtered_crawl/per_job/*.json` which was crawled only for Tier-4 records with `has_description=True` (per [findings.md §10](../findings.md#10-board-composition-geographic-split-and-partner-feed-pattern) "no need to crawl per-job HTML for non-European jobs"). The script iterated 22,503 records — exact match to the §13 Tier-4-valid count. Effectively already Tier-4-scoped. No contamination.

---

## §2 — Per-term coverage table

| Term | Total mentions | Title only | Title + desc | Org name only | Org + desc | Desc only | % desc-only |
|---|---:|---:|---:|---:|---:|---:|---:|
| Postbote | 2,675 | 36 | 2,128 | 0 | 0 | 511 | 19.1% |
| Werkstudent | 625 | 207 | 338 | 0 | 0 | 80 | 12.8% |
| Postgres | 124 | 0 | 2 | 0 | 0 | 122 | 98.4% |
| Kubernetes | 341 | 0 | 6 | 0 | 0 | 335 | 98.2% |
| React | 311 | 1 | 20 | 0 | 0 | 290 | 93.2% |
| SAP | 2,752 | 14 | 131 | 0 | 0 | 2,607 | 94.7% |
| Manager | 4,889 | 357 | 1,707 | 0 | 0 | 2,825 | 57.8% |
| Frontend | 480 | 3 | 32 | 0 | 0 | 445 | 92.7% |

Notes:
- "Title only" includes records where the title contains the term but the description does not (the matcher returns this bucket regardless of whether the org name also matches; tested combinations showed 0% co-occurrence with org-only matches in this corpus).
- "Org name only" = 0 across all 8 terms in this corpus. The Imagine network's organization names (Deutsche Post, Bosch, Allianz, Airbus, etc.) don't contain any of these terms as substrings.
- The "% desc-only" column is the fraction of *all matches* (not all records) that are description-only. It represents how much extra match volume Path A surfaces vs Path B.

---

## §3 — False-positive rate of description-only matches

Per-term hand-classification of the 15-record samples. **Real / Total** is the load-bearing number; example excerpts ground each category.

### Postbote — 15/15 real (100%)

All 15 description-only matches are Deutsche Post postal-delivery roles. Title is one of:
- `Ausbildung Fachkraft Kurier-, Express- u. Postdienstleistungen (m/w/d) in 2026` — postal-services apprenticeship (12 of 15)
- `Fahrer / Paketzusteller - Minijob / Aushilfe (m/w/d)` (1)
- `Zusteller - Minijob / Aushilfe (m/w/d)` (1)
- `Zusteller für Briefe und Pakete in Issum (m/w/d)` (1)

Description-side excerpt (representative): *"Deine Aufgaben als Postbote in Ausbildung: Zustellung mit unseren modernen Geschäftsfahrzeugen..."*

The pattern is unambiguous: Deutsche Post titles its postal-delivery roles with formal/abstract titles (Zusteller, Fachkraft Postdienstleistungen) and uses "Postbote" colloquially in the body. Multi-field is essential to surface these.

### Werkstudent — 5/15 real (33%)

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 5 | Role title is "Working Student" / "Studentische Aushilfe" / "Trainee" — body uses "Werkstudent" as the German-language equivalent of the role |
| Tangential | 10 | "als Werkstudent:in konntest Du bereits erste berufliche Erfahrungen sammeln" — Werkstudent mentioned as *prior experience* in Trainee/Praktikum/Industriepraktikum JDs |

Real example (id 70647569, Generali Studentische Aushilfe Data Science): *"unterstütze unser Team... als Werkstudent (m/w/d) am Standort München"* — role IS Werkstudent.

Tangential example (id 74766598, Allianz Trainee Maklervertrieb): *"Im Rahmen von Praktika, einem Ehrenamt oder als Werkstudent:in konntest Du bereits erste berufliche Erfahrungen sammeln."* — describes prior experience the candidate may have, role advertised is Trainee.

### Postgres — 13/15 real (87%)

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 13 | Backend / fullstack / DBA / SRE / DevOps roles where Postgres is in the central tech stack |
| Tangential (borderline) | 2 | Kyndryl Network Software Developer (id 61043504, 61043506) — Postgres listed in "advanced databases preferred", role's primary domain is TACACS+ servers and Cisco ISE |

Real example (id 71441751, Airbus #CORE Database Administrator): *"Manage and optimize production, development and test environments for ORACLE, SQL Server, PostgreSQL and other DB technologies."* — DBA role explicitly including Postgres.

The 2 tangential cases are both the same Kyndryl JD reposted — would collapse to 1 cluster after Phase 5 dedup.

### Kubernetes — 14/15 real (93%)

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 14 | DevOps / SRE / backend / fullstack roles with Kubernetes as central infrastructure |
| Tangential (borderline) | 1 | Trade Republic Senior PostgreSQL Platform Engineer (id 72806361) — Kubernetes mentioned in surrounding company description ("From Kubernetes fleet management..."), but the role itself is Postgres-platform engineering |

The 1 tangential case is a company-wide platform-team overview leaking into individual role descriptions — same boilerplate appears in case 1 (Trade Republic Observability Tech Lead) where it IS the role's primary domain.

### React — 6/15 real (40%)

The first term where description-only pollution becomes severe. Pattern breakdown:

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 6 | Fullstack / frontend roles with React.js as a stack requirement |
| Tangential — English prose | 4 | "react to unforeseen situations" / "DETECTION and REACTION" / "reactions are overwhelmingly positive" / "reactive work assignments" / "monitoring competitive products and reactions" |
| Tangential — adjective | 1 | "fast-paced, reactive environment" |
| Tangential — French | 0 | (None hit in the 15-record sample, but expected pattern: "réacteur"/"réactif"/"bioréacteurs") |
| Tangential — different domain | 1 | id 65929928 Evotec Bioréacteur — French JD with "Bioréacteurs" in title, contains "react" substring |
| Tangential — LLM framework | 1 | id 63710987 Kyndryl Agentic AI Architect — "ReAct, Tree-of-Thought, and Plan-and-Execute to enable robust agent behaviour" — ReAct is an LLM reasoning framework, not React.js |
| Tangential — security observability with React side-skill | 1 | id 64844505 Kyndryl Elastic Security — Dutch JD lists React as observability-plugin tech stack, role primary is security |
| Tangential — sales/business | 1 | "monitoring competitive products and reactions from clients" |

Real example (id 73030604, AMBOSS Senior/Mid-level Fullstack Engineer, Shop & Payments (React/Go)): *"Hands-on experience with Docker, CI/CD, and AWS/Kubernetes... intuitive, responsive frontends. API Design..."* — title literally has React, role is React-frontend.

Tangential example (id 73941909, DeepL Senior Technical Support Engineer): *"the reactions are overwhelmingly positive"* — noun "reactions" in employee-feedback boilerplate.

### SAP — 9/15 real (60%) — and a 3-letter substring problem

The shortest term tested. Most varied set of failure modes:

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 8 | Procurement / Controller / DBA / accounting / supply-chain roles using SAP modules (SAP eWM, SAP FI/CO, SAP MM, SAP ERP, SAP PGI, SAP PEA) |
| Real (borderline — listed alongside MS Office) | 1 | Bosch Quality Engineer (id 67956309): *"Proficiency in common IT tools (Windows, MS Office, SAP, outlook...)"* — SAP is one of N tools |
| Polluted (Infineon scraping) | 3 | ids 65721693, 74247576, 71156130 — Infineon `__NEXT_DATA__` Redux-state leak; "sap" substring lives in the JSON config block, not actual JD content |
| Substring FP | 3 | id 70071580 (ASAP — "starting ASAP"), id 73032701 (Hansaplast — Beiersdorf brand line), ids 68342728 + 72031477 (WhatsApp — AUTO1 EU branch contact-by-WhatsApp recruitment template) |

Real example (id 75367755, Beiersdorf Internship Supply Chain): *"Maintain accurate master data in SAP and promo tool for VAS materials"* — interns will operate SAP daily.

Tangential example (id 70071580, Airbus UAS Autonomy Architect): *"based in Getafe, starting ASAP"* — `\bASAP\b` substring-overlaps "SAP".

If polluted+substring-FP are excluded from the denominator (which the V1 indexer would do for the polluted category), real-rate becomes 9/9 = **100%** on actual SAP-content matches. The substring-FP cases (ASAP, WhatsApp, Hansaplast) survive any tokenizer-agnostic substring matcher; with whole-word tokenization they would not.

### Manager — 3/15 real (20%) — the worst case

The most polluted term in the sample. 12 of 15 description-only matches fall into one of these tangential patterns:

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 3 | Role IS a management lead (Bertelsmann Product Mgmt Lead; Airbus Approvisionnement role with "Manager une équipe Achats"; Celonis Engagement Manager titled differently) |
| Tangential — colleague reference | 3 | "report to the Supply Chain Manager", "collaborate closely with product managers", "partnering with senior managers and functional leaders" |
| Tangential — career-path future | 2 | "Nach drei Jahren als Store Manager dein eigenes Team zu leiten" (Ausbildung lead-up); "career paths such as becoming a Make-Up Artist, Counter Manager and more" |
| Tangential — describes follow-on role | 1 | Internship description: "A Key Account Manager is expected to make the difference..." (the *future* role, not the advertised internship) |
| Tangential — boilerplate apply text | 1 | "if you apply to more than one job, these documents can be seen by other Hiring Managers" |
| Tangential — company description | 1 | Allianz: "leading insurers and asset managers" (sector descriptor) |
| Tangential — reports-to context | 1 | "Werk nauw samen met de Engineering Manager en Tech Lead" |
| Tangential — Google Tag Manager | 1 | Nagel Logistik cookie-policy text leaked into description (related to §11's polluted_v2 pattern) |

Real example (id 60300380, Bertelsmann Product Management Lead): role title and description both confirm management-lead.

Tangential example (id 73121854, Celonis Client Value Partner): *"Accountable Program Lead & Engagement Manager"* — sub-classified as borderline real because the role descriptor includes "Engagement Manager"; many readers would call it tangential.

### Frontend — 4/15 real (27%) — corpus-pollution dominates

| Outcome | Count | Pattern |
|---|---:|---|
| Real | 2 | Agile Robots Full Stack (uses frontends as part of stack); Infineon SW Developer with explicit frontend-tech requirement |
| Real (borderline) | 2 | Raisin Engineering Lead (oversees frontend + backend team); Bosch UX Specialist (designs frontend tools' UX) |
| Polluted (Infineon scraping) | 10 | All 10 are Infineon roles where "frontend" appears inside `https://www.infineon.com/frontend/release_2024-03/dist/...` CDN paths within the leaked Redux state |
| Tangential — different domain | 1 | Bosch PreMaster Lean Semiconductor: "Halbleiter-Frontend" = wafer-fab front-end-of-line, NOT web frontend |

If polluted records are excluded (which V1 will do at index-time), real-rate is 4/5 = **80%** on actual JD content. The polluted records are not pollution-of-search; they're pollution-of-data and §11 already prescribes the fix.

### §3 summary table

| Term | Real | Tangential | Polluted | %real (raw) | %real (excl. polluted) |
|---|---:|---:|---:|---:|---:|
| Postbote | 15 | 0 | 0 | **100%** | 100% |
| Werkstudent | 5 | 10 | 0 | **33%** | 33% |
| Postgres | 13 | 2 | 0 | **87%** | 87% |
| Kubernetes | 14 | 1 | 0 | **93%** | 93% |
| React | 6 | 9 | 0 | **40%** | 40% |
| SAP | 9 | 3 | 3 | **60%** | 75% |
| Manager | 3 | 12 | 0 | **20%** | 20% |
| Frontend | 4 | 11* | 10 | **27%** | 80% |

\* Frontend tangential count = 1 (Halbleiter-Frontend) + 10 polluted treated-as-tangential per the rubric.

The "%real (excl. polluted)" column reflects what the V1 search index will see post-pollution-filter (per §11's `polluted=true` rule excluding Infineon's branding-data-leak records and Axel Springer's Redux-state records — 295 records total at ingest).

---

## §4 — Cross-term pattern

Eight data points is too few to assert laws, but two strong tendencies emerge:

### Tendency 1 — Term shape predicts pollution

| Cluster | Terms | %real range | Mechanism |
|---|---|---|---|
| Occupation, distinctive | Postbote | 100% | Long German-specific noun; almost no surface of substring collision; appears in role-body when title is abstract |
| Occupation, ambiguous | Werkstudent | 33% | Mentioned as *prior experience* in many JDs targeting Trainee/Praktikum candidates |
| Occupation, common-word | Manager | 20% | Universal organisational vocabulary — appears in colleague references, career-path text, boilerplate, even cookie-policy ("Google Tag Manager") |
| Tech, distinctive long-form | Kubernetes, Postgres | 87–93% | 8+ char compound names; no English-prose collision; appears in stack lists which are high-signal contexts |
| Tech, English-prose-collision | React, Frontend | 27–40% (raw) / 40–80% (excl. polluted) | "react/reactive/reactions" verb-and-noun forms; "frontend" overlaps semiconductor industry usage and CDN paths |
| Tech, short-name | SAP | 60% (raw) / 75% (excl. polluted) | 3-letter substring matches inside ASAP/WhatsApp/Hansaplast |

### Tendency 2 — Description-pollution is bimodal, not gradient

The 8 terms split into a "high signal" group (Postbote, Postgres, Kubernetes — all ≥87% real) and a "low-to-mixed signal" group (≤60% real). Nothing landed in the 70–85% middle. This may be because pollution is mechanism-driven (substring collisions, prior-experience patterns, colleague references) rather than continuous along a single dimension.

### Tendency 3 — Term length doesn't directly predict pollution but the *English prose surface* does

`Postbote` (8 chars, 100% real) and `SAP` (3 chars, 60% real) tell you length matters, but the real predictor is whether the term has a surface in everyday English/German prose:

- `Kubernetes` (10 chars, 93%) — never appears outside tech contexts → high signal
- `Postgres` (8 chars, 87%) — only tech contexts → high signal
- `Frontend` (8 chars, 27%–80%) — occurs in semiconductor industry vocabulary AND in CDN paths → low signal
- `React` (5 chars, 40%) — common English verb/noun → low signal
- `Manager` (7 chars, 20%) — ubiquitous noun → low signal

This is a tendency, not a law — eight terms is too few to confirm. But it suggests the per-term pollution is predictable from the term's surface area in non-job-related text, NOT from term length alone.

---

## §5 — Title-only's recall cost

Path B (title-only default + opt-in description toggle) loses real-X-jobs that are reachable only via description matches. The cost differs sharply per term.

For each term, treating title-only and title+desc matches as ~100% real (a reasonable approximation for occupation terms; for tech terms there are so few title-route matches that the approximation is moot), and applying the §3 description-only %real:

| Term | Real via title-route | Real via desc-only (est.) | Path B recall cost |
|---|---:|---:|---:|
| Postbote | 2,164 | 511 (511 × 100%) | **511 / 2,675 = 19.1%** |
| Werkstudent | 545 | 26 (80 × 33%) | **26 / 571 = 4.6%** |
| Postgres | 2 | 106 (122 × 87%) | **106 / 108 = 98.1%** |
| Kubernetes | 6 | 312 (335 × 93%) | **312 / 318 = 98.1%** |
| React | 21 | 116 (290 × 40%) | **116 / 137 = 84.7%** |
| SAP | 145 | 1,564 (2,607 × 60%) | **1,564 / 1,709 = 91.5%** |
| Manager | 2,064 | 565 (2,825 × 20%) | **565 / 2,629 = 21.5%** |
| Frontend | 35 | 120 (445 × 27%) raw / 89 (445 × 20% non-polluted real fraction) | **77.4% raw / 71.8% excl. polluted** |

The split is severe:

- **Tech-style terms**: Path B loses 77–98% of all real-X-jobs (Postgres / Kubernetes / React / SAP / Frontend). Almost none of these jobs are titled with the tech name — they're all "Senior Backend Engineer" / "DevOps Engineer" / "Full-Stack Engineer" etc. with the tech in the stack list. *Path B is unworkable for tech-term searches.*
- **Occupation-style terms**: Path B loses 5–22% recall (Werkstudent / Manager / Postbote). The Werkstudent loss (4.6%) is small; Postbote (19%) is substantive — those are the Deutsche Post Zusteller-titled jobs that ARE Postbote roles; Manager (22%) is mostly real management-adjacent jobs with non-Manager titles.

A candidate who searches "Postgres" expecting to find Postgres-using backend roles would see 2 results under Path B vs ~106 real Postgres-content roles under Path A. Same shape for Kubernetes (6 vs 312), React (21 vs 116), SAP (145 vs 1,564). The recall cost is not a small tax — it's a complete loss of utility for tech searches.

---

## §6 — Recommendation

**Path A (multi-field with title column-weight boost), confidence medium-to-high.**

The decisive evidence is §5: Path B's title-only default would lose 77–98% of real-X-jobs for every tech-style term tested. The 5 tech terms (Postgres, Kubernetes, React, SAP, Frontend) are not a coincidence — they reflect a structural property of how European job postings are written. Tech requirements live in the description's stack list, not in the title.

Path A handles both regimes gracefully:

- **For occupation-style terms** (Postbote, Werkstudent, Manager): title-only + title+desc matches supply the bulk of real results; BM25 column-weight boost (`bm25(fts, 20.0, 1.0, 5.0)`) ranks these above the description-only matches; description-only matches (which include both the long-tail real cases and the tangential noise) appear lower-ranked but reachable.
- **For tech-style terms** (Postgres, Kubernetes, etc.): the description-only bucket IS the primary signal source. BM25 ranking among description-only matches still works — terms appearing in tech-stack-list sections (high local frequency, structural list shape) outrank terms appearing once in surrounding prose.

The strongest counter-evidence — Manager's 20% real-rate on description-only — supports Path A nonetheless, because Manager has 357 + 1,707 = 2,064 records with "Manager" in the title that BM25's column-weight boost (×20 for title vs ×1 for body) ranks above the 2,825 description-only noisy matches. The candidate sees real Manager jobs first.

### Caveat — short-word substring FPs persist

Path A's noise risk is most acute for terms like SAP (substring matches inside ASAP/WhatsApp/Hansaplast) — these survive any tokenizer-agnostic matching. Trigram tokenization compounds this. They were 3 of 15 SAP description-only matches (20% of the sample). Not a blocker, but worth surfacing as a known UX caveat: a search for `SAP` will surface a small number of WhatsApp-recruitment / ASAP-mentioning JDs at the long tail.

### Caveat — §11 pollution must be filtered at index time

Frontend's 27% raw real-rate would alarm; the 80% real-rate excluding Infineon polluted records is the production-relevant number. The V1 indexer needs to honor §11's `polluted=true` flag and exclude those 295 records from the FTS index. Already mandated by §11; restating here because this analysis surfaced how much it matters for tech-term search quality. *If the indexer skips this step, Frontend (and to a lesser extent SAP) will surface garbage.*

### Most-influential terms

The pick is most strongly influenced by the tech terms (Postgres / Kubernetes / React / Frontend / SAP). Manager and Werkstudent influence the noise-tolerance side but Path A's BM25 ranking handles them. Postbote is purely supportive — it shows multi-field is *also* essential for occupation terms where the body uses the colloquial form and the title uses the formal one.

---

## §7 — Caveats and what would change the answer

### Sample-size caveats

- **8 terms is small.** The bimodal split (high-signal cluster vs low-signal cluster) is a hypothesis, not a confirmed law. Adding terms could surface a third cluster: e.g., medium-signal middle-frequency German vocabulary like "Vertrieb" or "Logistik" or "Buchhaltung" might land in the 50–70% middle.
- **15 records per term is small for fine-grained breakdown.** Per-cluster numbers here are point estimates with non-trivial sampling error. The 95% Wilson CI for "Manager 3/15 real" is roughly 7–46% — the *direction* (poor signal) is solid; the *exact rate* is not.
- **Per-term sampling can be amplified by templated repetition.** Postbote's 15-of-15 real classification is partly a consequence of one Deutsche Post template appearing in many descriptions. After Phase-5 dedup that one template collapses to a single canonical, but the underlying signal-rate per *unique* JD shape may differ. Same caveat applies to the Allianz Trainee + Picnic Working Student templates inflating Werkstudent's tangential count.

### Methodology caveats

- **Substring matching is the right model for trigram-tokenized FTS, not for unicode61.** If the tokenizer pick changed (it won't, per the brief), the SAP substring-FP rate would drop sharply (`\bSAP\b` doesn't match inside ASAP/WhatsApp). The recommendation holds for Path A under either tokenizer.
- **Description-only recall estimates assume title-route matches are ~100% real.** This is reasonable for the 8 terms tested; for unusual terms (e.g., a single-letter token, an extremely common word) the assumption could break.
- **Hand-classification has bias.** The classifier is the same agent making the recommendation. Borderline cases noted but not double-blinded. Confidence-tier matters: Postbote (no borderline calls) is a more solid 100% than Frontend's 4/5 (which had 2 borderline-real calls).

### What would change the answer

- **If the corpus had more software-shop / web-dev jobs:** the tech-term description-pollution rate could change — more genuinely-required Vue/Laravel/PHP roles would lift Frontend / React real-rate, more "we use Postgres" mentions might push Postgres lower (more nice-to-have, less central). Per [§17](../findings.md#17-tech-stack-vocabulary-and-extraction-calibration), small-shop web-dev is structurally under-represented in this corpus. Recommendation direction is unchanged but the noise margin would shift.
- **If `Manager` were tested with multilingual variants (`Geschäftsführer`, `Directeur`, etc.):** German/French-language management terms might pollute differently (more work-history mentions, different colleague-reference patterns). Worth a check before locking in.
- **If the V1 indexer doesn't filter §11-polluted records:** Frontend goes from 80% real to 27% real, SAP from 75% to 60%. The recommendation remains Path A but the noise floor on tech-term searches becomes meaningfully worse.
- **If the candidate's search vocabulary is dominated by rare tech terms** (Laravel, Vue, Astro, etc.) where corpus presence is single-digit: BM25 ranking still works but the result-set shrinks to the point that "noise" stops mattering — there's only one or two results either way.

### Path C — third options not on the table

- **Multi-field by default but excluding Org Name from default:** the org-name-only bucket was 0 across all 8 terms in our corpus, so this would be a no-op for the terms tested. But for queries like `Deutsche Post` (the org name itself), org-name matching is what makes the search work. Worth surfacing as "include org name; the cost is zero per our 8-term sample."
- **Multi-field with description weight scaled by term length / specificity:** the Manager case shows that BM25's flat column-weights are blunt — a candidate searching `Manager` gets less-relevant description-only results below the title-route ones; a candidate searching `Kubernetes` gets the description-only stack-list matches as primary results. A weighting scheme that adjusts the title-vs-description weight ratio per query (longer / more-distinctive terms = lower title boost) would improve UX. Out of scope for this analysis; flagging as a Phase-2-improvement.

### What was NOT measured

- **Recall-cost of Path B was estimated, not measured.** §5 assumes title-route matches are 100% real and applies the description-only %real. Real measurement would require classifying samples from the title-only and title+desc buckets too — out of scope per the time-box.
- **Cross-term correlation.** Some tangential terms might co-occur (e.g., a JD mentioning both `Manager` and `React` tangentially is one JD, not two). Doesn't change per-term analysis but matters for compound queries.
- **The ranking-quality side of Path A.** This analysis answers "does Path A surface enough true matches?" It doesn't answer "are they ranked well?" That requires a separate eval against BM25 column-weight-tuned output.

---

## Companion artifacts

- Coverage data: `research/search_term_analysis/data/coverage.json`
- Sample files (one per term): `research/search_term_analysis/data/samples_<term>.jsonl` — `{id, title, org, excerpt}` per row, 15 rows per term, deterministic sample from `random.Random(42)`
- Script: `research/search_term_analysis/term_distribution.py` — stdlib only, run from project root: `python3 research/search_term_analysis/term_distribution.py`
