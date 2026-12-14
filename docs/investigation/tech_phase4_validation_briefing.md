# Phase 4 increment 4 — Tech-stack validation labelling briefing

**For the fresh-chat labelling session.** This document is self-contained: a fresh
Claude chat (or any other agent) reads this + the input data file and produces
the labelled output, without needing to read the rest of the project.

---

## 1. What you're doing in plain terms

The `imaginejobs` project is a personalized European job-finder built on a snapshot
of an Imagine Foundation job board (~22,500 records). Phase 4 is building a
**tech-stack vocabulary** that powers an include/exclude filter ("must have Laravel"
/ "no React"). You're labelling a held-out validation set that will measure how
well that vocabulary works on JDs the system has never seen.

Concretely: 100 hand-picked job descriptions, in 4 strata, that you read and
annotate with:
- **Which tech terms appear** (per-record list)
- **What modality** each term has (5-tier graded confidence scale, defined below)

These labels become ground truth for measuring the heuristic matcher (Increment 5).
Without honest validation, we can't tell if the matcher actually works.

The 100 cases were deliberately drawn from records OUTSIDE the discovery sample
(the 780 records the LLM already extracted vocabulary from). Phase 3's lesson is
that tuning + measuring on the same set produces inflated calibration numbers
([Phase 3 calibrated at 43% leaf, acceptance came in at 26%](../findings.md#16-job-role-taxonomy-and-classification)).
Path B's targeted expansion + this held-out validation are the two methodological
guards against that mistake repeating.

---

## 2. Input file

**Path**: `pipeline/data/tech_phase4/validation_cases.jsonl`

**Format**: one JSON object per line, 100 lines total. Per-record fields:

```json
{
  "id": 75529022,
  "title": "Senior Site Reliability Engineer, Payments Platform",
  "stripped_title": "Site Reliability Engineer Payments Platform",
  "organization_name": "Vinted",
  "seniority": "senior",
  "primary_lang": "en",
  "role_category": null,
  "description_chars": 4203,
  "description_text": "We're looking for a Senior SRE to join our Payments team. You'll be working with AWS, Kubernetes, Terraform... [rest of description]",
  "stratum": "senior_mnc_control",
  "matched_small_shop_terms": []
}
```

The `stratum` field tells you which test bucket the case is in. The 4 strata:
- `junior_tech_holdout` (25 cases) — junior dev/IT roles the role-tagger missed
- `non_en_holdout` (25 cases) — tech roles in German/French/etc.
- `senior_mnc_control` (25 cases) — senior eng roles, control baseline
- `small_shop_web_dev` (25 cases) — records mentioning small-shop tech (Laravel/Vue/PHP/etc.)

---

## 3. Output file

**Path**: `pipeline/data/tech_phase4/validation_cases_labelled.jsonl`

**Format**: one JSON object per line, same `id` order as input. Per-record fields:

```json
{
  "id": 75529022,
  "stratum": "senior_mnc_control",
  "labelling_method": "ai_first_pass_user_spot_check",
  "ai_model": "claude-opus-4-7" | "llama3.1:8b" | "manual",
  "labels": [
    {"name": "AWS", "category": "cloud_platform", "modality": "required_high", "confidence": "high"},
    {"name": "Kubernetes", "category": "devops_tool", "modality": "required_high", "confidence": "high"},
    {"name": "Terraform", "category": "devops_tool", "modality": "required_medium", "confidence": "medium"},
    {"name": "Datadog", "category": "data_tool", "modality": "nice_to_have", "confidence": "high"},
    {"name": "Go", "category": "language", "modality": "mentioned_only", "confidence": "medium"}
  ],
  "labeller_notes": "Required section was clear. Datadog appeared under 'Bonus skills'. Go was mentioned in 'we use Go for our backend' — descriptive, not a requirement.",
  "uncertainty_flags": []
}
```

Field semantics:
- **`labels`** — list of per-term labels. The full list of every tech term you identified in the description.
- **`labelling_method`** — `"ai_first_pass_user_spot_check"` or `"manual"`.
- **`ai_model`** — which AI was used for first-pass (or `"manual"` if no AI).
- **`labeller_notes`** — free-form 1-3 sentences per case capturing why you chose what you chose for hard calls.
- **`uncertainty_flags`** — list of issue codes if anything was problematic. Codes:
  - `"description_unparseable"` — broken/empty/junk description
  - `"polluted_text"` — Redux blob / privacy policy / nav menu (per [findings.md §11](../findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption))
  - `"language_unfamiliar"` — JD in a language you can't read (Czech/Hungarian/Polish/etc.)
  - `"modality_genuinely_ambiguous"` — couldn't decide between two modalities
  - `"truncated_at_5000_chars"` — description exceeded 5000 chars and you only labelled the first 5000

Use `[]` if no flags apply.

---

## 4. The 5-tier modality scheme

Modality is "how much does this JD require this tech?" from the candidate's
perspective. Five graded tiers; assign exactly one per term.

### `required_high`
Explicit must-have language. Strong qualifiers.
- "must have 5+ years of experience with Python"
- "fluent in TypeScript"
- "expertise in Kubernetes"
- "you must be proficient in Terraform"
- A term in a "Required:" or "Must have:" section header

### `required_medium`
A bare term (no modality marker) in a clearly-tagged stack section, or possession
phrasing. Default for in-stack-list mentions.
- "Tech stack: React, TypeScript, Node, AWS, PostgreSQL" — each term gets `required_medium`
- "You bring strong React experience" — `required_medium`
- "We use Java daily" without qualifier in a skills section
- Any item in a section under "Your profile:" / "Anforderungen:" without specific markers

### `required_low`
A bare term in a kitchen-sink list (8+ items), or a vague qualifier ("knowledge of"
without "strong"/"deep"). The candidate likely doesn't need to know all of these.
- A bullet list with 12 different cloud services + databases + tools mixed
- "knowledge of any of: Python, Ruby, Go, Java, Kotlin, Scala, Rust" — each `required_low`
- "familiarity with the JVM ecosystem" — vague enough to be `required_low`

### `nice_to_have`
Explicit nice-to-have markers. Optional/bonus tech.
- "Docker is a plus"
- "exposure to GraphQL would be beneficial"
- "ideally you have Kubernetes experience"
- "Bonus points for Rust"
- A term in a "Nice to have:" / "Bonus:" / "Plus:" section header
- "if you have Terraform experience..."

### `mentioned_only`
Tech mentioned descriptively in prose, not framed as a candidate requirement.
- "We process billions of events daily using Kafka"
- "Our team has been migrating from Redshift to Snowflake"
- "the platform is built on AWS infrastructure"
- "[Company]'s engineering culture leverages GitHub Copilot for code review"

---

## 5. What counts as a "tech term" — extraction rules

### Include
- Languages (Python, Java, TypeScript, Rust, Go, etc.)
- Frameworks (React, Vue, Angular, Spring Boot, Django, Laravel, etc.)
- Libraries (PyTorch, TensorFlow, dbt, Pandas, Eloquent, etc.)
- Databases (PostgreSQL, MongoDB, Redis, Snowflake, etc.)
- Cloud platforms (AWS, Azure, GCP)
- Cloud services (S3, Lambda, EC2, BigQuery, CloudFront, etc.)
- DevOps tools (Docker, Kubernetes, Terraform, Jenkins, GitHub Actions, etc.)
- Data tools (Kafka, Airflow, Tableau, Power BI, Databricks, etc.)
- Enterprise software (SAP, Salesforce, ServiceNow, Microsoft Dynamics, Jira, etc.)
- Operating systems (Linux, Windows, macOS) — only when explicitly required as a
  skill (e.g. "experience with Linux administration"), NOT mere development OS context
- Compliance frameworks (ISO 27001, NIST, OWASP, etc.) — for security/cyber roles

### Exclude (do NOT label these)
- Job functions ("Backend Engineer", "Data Scientist") — these are roles, not tech
- Methodologies without specific tools (Scrum, Agile, Kanban, GitOps, MLOps as concepts)
- Generic concepts (CI/CD, REST APIs, microservices, serverless architecture, AI, ML)
- Soft skills (communication, teamwork, leadership)
- Company names (Booking.com, Airbus, Bosch, even if they appear in the JD)
- Languages people speak (English, German, French)
- Architectural patterns (MVVM, Dependency Injection, Event-Driven Architecture)
- Generic product classes ("relational databases" alone — but specific products like
  PostgreSQL/MySQL count)
- Learning platforms (LinkedIn Learning, DataCamp)

### Categorization
Use one of these category strings:
```
language | framework | library | database | cloud_platform |
cloud_service | devops_tool | data_tool | enterprise_software |
operating_system | compliance | other
```

If a term genuinely doesn't fit, use `other` and mention why in `labeller_notes`.

---

## 6. Worked examples

### Example 1 — Clean senior MNC JD with structured sections

**Excerpt**:
> Required:
> - 5+ years of experience with Python
> - Strong knowledge of Kubernetes
> - Familiarity with AWS
>
> Nice to have:
> - Experience with Terraform
> - Exposure to Datadog or Grafana

**Labels**:
```json
[
  {"name": "Python", "category": "language", "modality": "required_high", "confidence": "high"},
  {"name": "Kubernetes", "category": "devops_tool", "modality": "required_high", "confidence": "high"},
  {"name": "AWS", "category": "cloud_platform", "modality": "required_medium", "confidence": "high"},
  {"name": "Terraform", "category": "devops_tool", "modality": "nice_to_have", "confidence": "high"},
  {"name": "Datadog", "category": "data_tool", "modality": "nice_to_have", "confidence": "high"},
  {"name": "Grafana", "category": "data_tool", "modality": "nice_to_have", "confidence": "high"}
]
```

Notes: Python gets `required_high` because of explicit "5+ years experience".
AWS gets `required_medium` because "Familiarity with" is weaker than "Strong
knowledge of" but still in the Required section. Terraform/Datadog/Grafana are
under "Nice to have" so all `nice_to_have`.

### Example 2 — Bare stack list with no modality markers

**Excerpt**:
> Tech stack: React, TypeScript, Node.js, AWS, PostgreSQL, Docker, Kafka.
> We have been growing for 15 years and our platform processes 10M requests/day.

**Labels**:
```json
[
  {"name": "React", "category": "framework", "modality": "required_medium", "confidence": "high"},
  {"name": "TypeScript", "category": "language", "modality": "required_medium", "confidence": "high"},
  {"name": "Node", "category": "framework", "modality": "required_medium", "confidence": "high"},
  {"name": "AWS", "category": "cloud_platform", "modality": "required_medium", "confidence": "high"},
  {"name": "PostgreSQL", "category": "database", "modality": "required_medium", "confidence": "high"},
  {"name": "Docker", "category": "devops_tool", "modality": "required_medium", "confidence": "high"},
  {"name": "Kafka", "category": "data_tool", "modality": "required_medium", "confidence": "high"}
]
```

Notes: All terms in a bare "Tech stack:" list default to `required_medium` —
the section preceder establishes that this is the working stack but no specific
must-have language. "Node.js" canonicalizes to "Node".

### Example 3 — Kitchen-sink "any of" list (rare but real)

**Excerpt**:
> You should have working knowledge of at least one of: Python, Ruby, Go, Java,
> Kotlin, Scala, Rust, C++, JavaScript, or TypeScript. We're flexible on language.

**Labels**:
```json
[
  {"name": "Python", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Ruby", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Go", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Java", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Kotlin", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Scala", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "Rust", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "C++", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "JavaScript", "category": "language", "modality": "required_low", "confidence": "high"},
  {"name": "TypeScript", "category": "language", "modality": "required_low", "confidence": "high"}
]
```

Notes: 10-term "at least one of" list — `required_low` for all. The candidate
needs ANY of these, not all of them; the requirement is weak per-term.

### Example 4 — Descriptive mention, not requirement

**Excerpt**:
> About our team:
> We process 5 billion events per day using Kafka and store data in a Snowflake
> warehouse. We're migrating from Redshift over the past year.
>
> What you'll bring:
> - Strong SQL skills
> - 3+ years working with data pipelines

**Labels**:
```json
[
  {"name": "Kafka", "category": "data_tool", "modality": "mentioned_only", "confidence": "high"},
  {"name": "Snowflake", "category": "data_tool", "modality": "mentioned_only", "confidence": "high"},
  {"name": "Redshift", "category": "data_tool", "modality": "mentioned_only", "confidence": "high"},
  {"name": "SQL", "category": "language", "modality": "required_high", "confidence": "high"}
]
```

Notes: Kafka/Snowflake/Redshift are described as the team's existing infra —
the candidate isn't required to have used them. SQL is in the "What you'll bring"
section with "Strong" qualifier — `required_high`.

### Example 5 — German JD with multilingual modality markers

**Excerpt**:
> Sie verfügen über fundierte Kenntnisse in Python und SQL.
> Erfahrung mit Kubernetes wäre wünschenswert.
> Idealerweise haben Sie auch mit AWS gearbeitet.

**Labels**:
```json
[
  {"name": "Python", "category": "language", "modality": "required_high", "confidence": "high"},
  {"name": "SQL", "category": "language", "modality": "required_high", "confidence": "high"},
  {"name": "Kubernetes", "category": "devops_tool", "modality": "nice_to_have", "confidence": "high"},
  {"name": "AWS", "category": "cloud_platform", "modality": "nice_to_have", "confidence": "high"}
]
```

Notes: "fundierte Kenntnisse" (solid knowledge) = `required_high`. "wäre
wünschenswert" (would be desirable) = `nice_to_have`. "Idealerweise" (ideally) =
`nice_to_have`.

---

## 7. Workflow guidance

### How to decide on AI first-pass model

Three options for the AI first-pass:

- **Use Claude Opus (this fresh chat)**: highest quality on semantic classification.
  You read the JD, propose labels, the user spot-checks. Token cost: ~5K tokens
  per case for description + ~1K for labels = ~600K tokens for 100 cases.
  Recommended unless API budget is a concern.

- **Use Ollama llama3.1:8b**: cheaper but noisier. Need to write a small script
  to call it; `pipeline/role_phase3_signal_compare.py` has the helper code to copy.
  Set `ai_model: "llama3.1:8b"` in output. Recommended only if Claude budget is tight.

- **Manual labelling, no AI**: most rigorous; slowest. Set `ai_model: "manual"`.
  Recommended if you have time and want maximum trust in labels.

For this validation set (100 cases, 5-tier modality), Claude Opus first-pass +
spot-check is the pragmatic default.

### Time budget

- AI first-pass + user spot-check: ~3-5 min/case → 5-8 hours total
- Manual labelling: ~5-10 min/case → 8-15 hours total

Don't try to do all 100 in one sitting. Per-stratum batches (25 each) is a
natural pause point.

### Per-case workflow

1. **Read the JD's description** (`description_text` field). Skim title/org/seniority/lang for context.
2. **Identify all tech terms** present. Apply the inclusion/exclusion rules in §5.
3. **Classify each term's modality** using the 5-tier scheme. When in doubt,
   default to `required_medium` (the neutral case for in-stack-list mentions)
   and flag uncertainty.
4. **Write 1-3 sentences** in `labeller_notes` for any non-obvious calls.
5. **Add `uncertainty_flags`** if you encountered: broken description, unfamiliar
   language, ambiguous modality, or truncation.
6. **Append the labelled record** to `validation_cases_labelled.jsonl`.
7. **Continue to next case**. Save progress incrementally — append-only JSONL is
   resumable.

### When you can't read the language (Czech, Hungarian, Polish, etc.)

Some non-EN cases will be in languages neither you nor the user reads fluently.
Two options:

a. **Skip the modality call**, label tech terms only, and assign all modalities
   `required_medium` (the neutral default). Add `uncertainty_flags: ["language_unfamiliar"]`.
b. **Use machine translation** (e.g., Google Translate) to render the JD in
   English, then label as usual. Note `labeller_notes`: "labels derived from
   machine translation".

Option (a) is faster; option (b) is more rigorous. For 2-5 cases this matters,
either is fine.

### When the description is truncated, polluted, or unparseable

If `description_text` has fewer than 1500 chars (shouldn't happen — the inventory
filter prevents this), looks like nav-breadcrumbs, contains JSON blobs, or is
otherwise junk: assign empty `labels: []`, add the appropriate `uncertainty_flags`,
move on. Don't guess.

---

## 8. References (read these for deeper context)

These project files anchor the methodology:

- [pipeline/tech_vocabulary.py](../../pipeline/tech_vocabulary.py) — the file
  this validation tests. Read the docstring + `TECH_TERMS` structure for the
  vocabulary you're checking against.
- [pipeline/data/tech_phase4/validation_cases.jsonl](../../pipeline/data/tech_phase4/validation_cases.jsonl)
  — your input. 100 cases, one JSON per line.
- [docs/findings.md §16](../findings.md#16-job-role-taxonomy-and-classification)
  — the calibration-set leakage lesson from Phase 3. Why held-out validation matters.
- [docs/investigation/tech_phase4_discovery.md](tech_phase4_discovery.md) — the
  v2/Path B sampling design that produced the discovery vocabulary; documents
  the residual MNC-shape bias this validation set is designed to test.
- [docs/design-principles.md §1](../design-principles.md#1-threshold-over-binary)
  — why we chose the 5-tier modality (graded confidence over binary required/optional).
- [docs/design-principles.md §13](../design-principles.md#13-empirical-human-validated-calibration)
  — why hand-validation matters even (especially) when the AI does first-pass.

---

## 9. When you're done

Save `validation_cases_labelled.jsonl` to `pipeline/data/tech_phase4/`. Confirm
the file has exactly 100 lines (one per case). Return to the original chat with:

- The labelled file ready
- A 1-paragraph summary of what you found (cases that surprised you, modalities
  that were ambiguous, language gaps, recurring patterns in the corpus)

The original chat picks up at Increment 5: building the heuristic matcher in
`pipeline/tech_extract.py` and running it against your labels.
