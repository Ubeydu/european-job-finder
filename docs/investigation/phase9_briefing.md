# Phase 9 reconnaissance — residency / work-auth / sponsorship labelling briefing

**For the fresh-chat labelling session.** This document is self-contained: a
fresh Claude chat (or any other agent) reads this + the input data file and
produces the labelled output, without needing to read the rest of the project.

**Status: ready for labelling.** All eight worked examples in §7 are
drawn from real records in `sample.jsonl`. The labelling pass may now
begin.

---

## 1. What you're doing in plain terms

The `imaginejobs` project is a personalized European job-finder built on a
snapshot of an Imagine Foundation job board (~22,500 records, 32 Tier-4
European countries: EU + EEA + CH + UK). Phase 9 is a **reconnaissance pass**
— we want to learn, by hand-classifying a stratified sample, whether (and
where) the corpus encodes three candidate-utility signals that a migrant
applying from outside the EU silently faces on every job posting:

| Axis | What it gates | Example phrasing |
|---|---|---|
| **`apply_gate`** | Can the candidate submit an application while physically outside the EU? | "Candidates must currently reside in [EU country]" / "Open to applications from anywhere" |
| **`sponsorship`** | If hired, who handles the visa/work permit? | "Visa sponsorship available" / "Must have right to work in [country] at time of application" |
| **`relocation`** | Will the employer pay/help the candidate move? | "Relocation package provided" / silent |

Most JDs are silent on all three. Phase 9 is the **honest answer to "does this
signal exist at scale in the corpus?"** — *not* a full-corpus extractor.
We're learning the density and shape of the signal before deciding
architecture (keyword / hybrid / LLM) for an eventual extractor.

Concretely: 240 stratified job descriptions across 6 strata (40 per stratum)
that you read and annotate. For each case:

- Tag each of the three axes with its value-space label.
- Capture **literal quoted phrasings** from the JD that support each non-`none_stated` tag. These build the keyword vocabulary for whichever extractor architecture wins.
- Flag whether you suspect an ATS-intake gate (the Workday "Are you authorized to work in [country]?" question) is silently in play, even though the JD itself is silent.

### Known limitation, flagged upfront

The ATS intake form (Workday/SmartRecruiters/Greenhouse standard
work-authorization question) is **invisible to us** — we only see JD text,
not the intake-form questions behind the apply link. JDs silent on residency
/ sponsorship may still gate at the form. Per
[design-principles §4](../design-principles.md), silence defaults to "no
constraint stated" in our extracted signal. The `ats_gate_suspected` flag is
our hand-classified compensation for this asymmetry.

---

## 2. Input file

**Path**: `pipeline/data/phase9/sample.jsonl`

**Format**: one JSON object per line, 240 lines total (6 strata × 40 cases).

**Per-record field shape**:

```json
{
  "id": 75529022,
  "stratum": "on_site_senior_de_bloc",
  "title": "Senior Site Reliability Engineer, Payments Platform",
  "organization_name": "Vinted",
  "seniority": "senior",
  "work_mode": "on_site",
  "primary_lang": "en",
  "requires_languages": ["en"],
  "url": "https://vinted.wd3.myworkdayjobs.com/...",
  "url_host_class": "workday",
  "searchable_locations_tier4": ["Lithuania"],
  "description_chars": 4203,
  "description_text": "We're looking for a Senior SRE to join our Payments team...",
  "description_text_mt_en": null
}
```

Field semantics:

- **`stratum`** — which of the 6 strata this case belongs to. Determines what comparison group its result rolls up into. See §2.1.
- **`url_host_class`** — bucketed ATS host classification from the listing `url` field. One of `workday | named_ats | linkedin | direct | other`. `workday` is split from `named_ats` for diagnostic legibility (largest single ATS in the corpus). `named_ats` covers SmartRecruiters, Greenhouse, Lever, Workable, Softgarden (DACH), Teamtailor (Nordics), Personio. `direct` matches a company's own careers page via a multilingual subdomain-prefix regex (`karriere`, `carrieres`, `werkenbij`, `kariera`, `trabalheconosco`, etc. — full token set defined in `pipeline/phase9_sample.py`, cross-LLM-reviewed). Used to inform `ats_gate_suspected` per-case; does not drive stratum membership.
- **`searchable_locations_tier4`** — Tier-4 country names tagged on the record. Surface this when the JD says "residing in [country]" so you don't have to re-derive whether the named country is the JD's location.
- **`primary_lang` / `requires_languages`** — derived from Phase 1 ([findings.md §13](../findings.md#13-language-distribution-and-geo-language-regimes)). Use as orienting context, not authoritative truth.
- **`description_text`** — the rendered plain-text description (HTML stripped). The authoritative source for all labels.
- **`description_text_mt_en`** — English machine translation of `description_text` (via `deep-translator`'s GoogleTranslator backend, mirroring [Phase 2 v2's pattern](years_phase2_borderline_v2.md)). Present only when `primary_lang != "en"`; `null` otherwise. **The original `description_text` remains the source of truth** — the MT block exists so a non-polyglot labeller can reason about rubric meaning, but extracted phrasings must be quoted from the original-language text.

### 2.1 The 6 strata

Stratification is along the dimensions the candidate's situation actually varies on: country immigration regime, seniority, and work mode. Hypothesis-driven strata (testing JD-language or ATS-host as proxies for "internationally-oriented" or "smaller-shop") are deliberately NOT used — those proxies are too brittle. `url_host_class` and `primary_lang` survive as per-case fields (see §2) but do not drive stratum membership.

| # | Stratum key | Definition | n | Why this stratum exists |
|---|---|---|---:|---|
| 1 | `remote` | `work_mode = "remote"` | 40 | The 193-record remote slice; oversampled ~18× because it's the slice where sponsorship-positive signal is most plausible. |
| 2 | `on_site_senior_de_bloc` | `work_mode = "on_site"` AND `seniority ∈ {mid_senior, senior, director, vice_president, cxo}` AND any element of `searchable_locations_tier4` is in `{Germany, Austria, Switzerland}` | 40 | DE/AT/CH bloc — the corpus's biggest country slice and the EU's biggest sponsor-registry regime (Blue Card). |
| 3 | `on_site_senior_uk_bloc` | `work_mode = "on_site"` AND senior+ AND any element of `searchable_locations_tier4` is in `{United Kingdom, Ireland}` | 40 | UK/IE bloc — Skilled-Worker regime, English-speaking. Different immigration regime from DE/AT/CH; warrants its own slice. |
| 4 | `on_site_senior_rest_tier4` | `work_mode = "on_site"` AND senior+ AND NOT in DE-bloc AND NOT in UK-bloc | 40 | All other Tier-4 countries (FR/NL/PL/CZ/HU/IT/ES/...). Ensures we catch sponsorship phrasings from the long-tail-language slice. |
| 5 | `on_site_junior_template` | `work_mode = "on_site"` AND `seniority ∈ {entry_level, internship, associate}` | 40 | Template retail/logistics (Postbote, ALDI, Foot Locker, PepsiCo merchandisers). Undersampled ~4× because the slice is homogeneous; 40 is plenty to see the patterns. |
| 6 | `random_control` | Uniform random draw across the full eligible pool, ignoring all stratification keys above | 40 | The only stratum that reflects natural corpus shares with no resampling. Used for corpus-wide signal-density estimation in the analysis report; strata 1-5 are NOT (they're for phrasing catalog richness and per-slice contrast). |

Stratum membership is **mutually exclusive** for strata 1-5 (a record matching multiple strata's filters is assigned to the lowest-numbered stratum). This matters in practice for cross-border roles tagged with multiple Tier-4 countries — e.g. a senior role tagged `[Germany, France]` lands in stratum 2 (DE-bloc) rather than stratum 4 (rest-Tier-4). Stratum 6 is an independent uniform draw; a record can appear in both a numbered stratum AND the random control if drawn twice (unlikely but not impossible — the sampler reports any collisions).

**Note on balance**: this stratification is deliberately unbalanced. Remote is oversampled ~18× vs its corpus share (~0.9%); junior/template is undersampled ~4× vs its corpus share (~62%). The phrasing-catalog goal calls for *variety* across slices, not natural-share representation. Corpus-wide signal-density claims in the analysis report (Increment 5) come from stratum 6 alone; strata 1-5 are used for catalog richness and per-slice contrast only.

Diversification rule: max 2 cases per `organization_name` per stratum (mirrors Phase 2 v2). Prevents Deutsche Post Postbote / ALDI Ausbildung templates from dominating stratum 5.

---

## 3. Output file

**Path**: `pipeline/data/phase9/sample_labelled.jsonl`

**Format**: one JSON object per line, same `id` order as input.

**Per-record field shape**:

```json
{
  "id": 75529022,
  "stratum": "on_site_senior_en_mnc",
  "labelling_method": "ai_first_pass_user_spot_check",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "sponsoring_stated",
  "relocation": "provided",
  "phrasings": [
    {"axis": "sponsorship", "text": "We offer visa sponsorship for qualified candidates from outside the EU", "lang": "en"},
    {"axis": "relocation", "text": "Comprehensive relocation package, including temporary housing and visa-application support", "lang": "en"}
  ],
  "ats_gate_suspected": true,
  "ats_gate_reason": "Workday-hosted apply form; standard work-authorization question at intake is near-universal on this ATS",
  "labeller_notes": "Sponsorship language is direct and unambiguous. apply_gate left as none_stated — JD doesn't address physical-location-at-application.",
  "uncertainty_flags": []
}
```

### 3.1 Field semantics

- **`labelling_method`** — `"ai_first_pass_user_spot_check"` (default for the fresh-chat session) or `"manual"`.
- **`ai_model`** — which model produced the first-pass labels (e.g. `claude-opus-4-7`).
- **`apply_gate`**, **`sponsorship`**, **`relocation`** — one value each, drawn from the value spaces in §4.
- **`phrasings`** — list of literal quoted strings from the JD that support each non-`none_stated` tag. Each entry has:
  - `axis` — which axis the quote supports. One of `apply_gate | sponsorship | relocation`.
  - `text` — the literal quoted string, **in the original JD language** (not the MT translation). Trim to 5-30 words around the load-bearing token.
  - `lang` — ISO 639-1 of the quoted phrasing.

  Multiple phrasings per axis are allowed when the JD makes the same axis-claim more than once with materially different strengths or formulations. One phrasing per axis is the default. Empty `phrasings: []` is correct when all three axes are `none_stated`.
- **`ats_gate_suspected`** — boolean. `true` when the JD is silent on apply-gate/sponsorship BUT the ATS host has a near-universal standard work-authorization question (i.e. `url_host_class ∈ {workday, named_ats}`). `false` when the JD is itself explicit (the ATS question is then moot for our purposes) OR when the ATS host is non-standard (LinkedIn redirects, direct careers pages, other domains — no reliable prior on intake-form questions).
- **`ats_gate_reason`** — free-form one-sentence explanation. Required when `ats_gate_suspected = true`; `null` otherwise.
- **`labeller_notes`** — free-form 1-3 sentences capturing why you chose what you chose for hard calls. Especially useful when the rubric value is `none_stated` despite suggestive language ("the JD says 'must speak fluent German' but says nothing about work authorization — apply_gate is `none_stated`, language is a separate axis").
- **`uncertainty_flags`** — list of issue codes if anything was problematic. Codes are in §5.

---

## 4. The rubric — value spaces per axis

Three axes, each with a closed value space. Pick exactly one value per axis per case.

### 4.1 `apply_gate`

> *Can the candidate submit an application while physically outside the EU?*

| Value | When to assign | Example phrasings |
|---|---|---|
| `required_eu_residency` | JD explicitly requires the applicant to currently reside in the EU (or EEA / Schengen / "Europe") at time of application. | "Open only to candidates currently residing in the EU" / "Anwendung nur aus dem Schengen-Raum" |
| `required_country_residency` | JD explicitly requires the applicant to currently reside in a **specific country** (typically the JD's own country) at time of application. | "Must currently be living in Germany" / "Applicants must reside in the UK" |
| `open_to_anywhere` | JD explicitly states applications are welcome from anywhere, OR explicitly addresses applicants based outside the region in a welcoming way. | "We welcome applications from candidates worldwide" / "Open to global applicants" |
| `none_stated` | JD is silent on physical-location-at-application. **Default; most cases will land here.** | (silence) |

Notes:
- "We're a remote-first company" is **NOT** `open_to_anywhere`. That's `work_mode`, not `apply_gate`. A remote-first company can still require EU residency at apply time.
- "Hybrid 3 days in [city]" is **NOT** `required_country_residency`. That's a post-hire location expectation, not an apply-time gate.

### 4.2 `sponsorship`

> *If the candidate is hired, who handles the visa / work permit?*

| Value | When to assign | Example phrasings |
|---|---|---|
| `sponsoring_stated` | JD explicitly states the employer will sponsor a visa / work permit, OR explicitly mentions Blue Card / Skilled Worker visa support. | "Visa sponsorship available" / "We support Blue Card applications" / "We sponsor international hires" |
| `no_sponsorship_stated` | JD explicitly states the candidate must already have the right to work in the country at time of application, OR explicitly states no sponsorship is available. | "Must have the right to work in Germany at the time of application" / "We are unable to provide visa sponsorship for this role" |
| `none_stated` | JD is silent on sponsorship. **Default; most cases will land here.** | (silence) |

Notes:
- "EU citizenship preferred" leans toward `no_sponsorship_stated` IF the phrasing is a hard requirement; leans toward `none_stated` if it's a "preferred but not required" softener. Use the `phrasings` array to record the literal quote and let the downstream analyst decide; flag with `uncertainty_flags: ["sponsorship_genuinely_ambiguous"]` if it's a hard call.
- "Must have current EU work permit / visa" → `no_sponsorship_stated`.
- "International candidates welcome to apply" alone is NOT `sponsoring_stated` (that's apply-side language, not sponsorship-side). It's `apply_gate = open_to_anywhere`, sponsorship still `none_stated`.

### 4.3 `relocation`

> *Will the employer pay / help the candidate move?*

| Value | When to assign | Example phrasings |
|---|---|---|
| `provided` | JD explicitly states relocation support, package, allowance, or assistance with moving costs. | "Relocation package provided" / "We offer relocation assistance" / "Umzugskostenzuschuss" |
| `not_provided` | JD explicitly states no relocation support is available. | "This role does not include relocation support" / "Candidates must be willing to relocate at their own expense" |
| `none_stated` | JD is silent on relocation. **Default; most cases will land here.** | (silence) |

---

## 5. Edge cases and uncertainty flags

Use `uncertainty_flags` to mark cases that need a second look. Multiple flags allowed.

| Code | Meaning | Disposition |
|---|---|---|
| `polluted_text_cookie` | Description is cookie-policy / consent-banner text (Nagel Logistik pattern per [findings.md §18](../findings.md#18-content-hash-deduplication) and §9). No real JD body content. | Set all three axes to `none_stated`, `phrasings: []`, leave `ats_gate_suspected` based on `url_host_class`. |
| `empty_description` | `description_text` renders to 0 chars or contains only "Job Description" / nav-menu boilerplate (Bertelsmann-stub pattern per [findings.md §9](../findings.md#9-data-quality-issues)). | Same disposition as `polluted_text_cookie`. |
| `mt_block_suspicious` | MT translation appears badly mangled (loses meaning, garbles technical terms). | Label what you can from the original-language text; flag for review. |
| `language_unfamiliar` | JD in a language you cannot read AND the MT block is missing or unhelpful. | Label `none_stated` defensively across all axes; flag for review. |
| `apply_gate_genuinely_ambiguous` | JD has suggestive language but the rubric value is a genuine judgment call (e.g. "this role is based in Germany" — does that imply country-residency at apply time?). | Pick the most defensible value; capture the literal quote in `phrasings` even if the chosen value is `none_stated`. |
| `sponsorship_genuinely_ambiguous` | Same shape, for sponsorship. | Same disposition. |
| `relocation_genuinely_ambiguous` | Same shape, for relocation. | Same disposition. |
| `ats_gate_judgment_call` | Use when `url_host_class = "direct"` and you're uncertain whether the company's intake form has a work-auth question. | Set `ats_gate_suspected = false` defensively unless you have specific prior knowledge. |

Use `[]` if no flags apply.

---

## 6. Workflow guidance

### 6.1 Per-case workflow

1. **Read the JD** (in `description_text`). If `primary_lang != "en"`, cross-check meaning against `description_text_mt_en` but quote phrasings from the original.
2. **Apply each axis's rubric independently.** The three axes are correlated but not the same signal — don't let `sponsoring_stated` pre-bias you to read `apply_gate = open_to_anywhere`.
3. **Capture literal phrasings** for every non-`none_stated` axis. Quote 5-30 words around the load-bearing token, in the original JD language.
4. **Decide `ats_gate_suspected`** based on `url_host_class`, not on the JD body. `workday` and `named_ats` (SmartRecruiters / Greenhouse / Lever / Workable / Softgarden / Teamtailor / Personio) → `true` with a stock reason. `linkedin` / `direct` / `other` → default `false` unless you have specific prior knowledge.
5. **Write a short `labeller_notes`** capturing the load-bearing reasoning, especially when you chose `none_stated` despite suggestive language.

### 6.2 What NOT to do

- **Don't infer signal from `url_host_class` for the three axes.** The fact that a JD is on Workday doesn't tell you anything about whether the JD itself addresses apply_gate / sponsorship / relocation — that's the JD text's job. `url_host_class` only feeds `ats_gate_suspected`.
- **Don't infer signal from `searchable_locations_tier4`.** The fact that a JD is tagged "Germany" doesn't make `apply_gate = required_country_residency`. It just tells you where the role is *located*; whether the candidate must be located there *at apply time* is a separate claim the JD has to make explicitly.
- **Don't infer sponsorship from "we have many international colleagues" or similar diversity-positive boilerplate.** That's HR-marketing language, not a sponsorship commitment.
- **Don't take "fluent in [language]" as an apply-side gate.** That's a language requirement (Phase 1's `requires_languages` axis), independent of residency / sponsorship.

### 6.3 If something feels off about the sample itself

If you encounter cases where a stratum's content seems mis-classified (e.g. a record in `on_site_senior_en_mnc` whose primary_lang is actually German), record the discrepancy in `labeller_notes` and proceed with the rubric. The sampler's stratum assignment is the data; we'll surface the noise in the analysis pass.

---

## 7. Worked examples

Eight examples drawn from real records in `sample.jsonl`. Each shows the
key JD passage that drives each axis decision, the fully-populated labelled
output, and a short paragraph explaining the load-bearing reasoning.
Together they cover all six strata (note: `random_control` uses the same
rubric as the other strata — no separate example needed), three languages
(EN, DE, FR), and one edge case (empty description).

The `labelling_method` field is set to `"worked_example"` here to signal
"reference material, not a real labelling pass" — your real labelling
output should use `"ai_first_pass_user_spot_check"` or `"manual"` per §3.1.

### Example 1 — PepsiCo UK, sponsoring_stated + relocation provided

| Field | Value |
|---|---|
| `id` | 66873378 |
| `stratum` | `on_site_senior_uk_bloc` |
| `organization_name` | PepsiCo |
| `primary_lang` | en |
| `url_host_class` | other (`www.pepsicojobs.com` — careers under path, not subdomain) |
| `title` | Electrical Maintenance Engineer |

**Key JD passage**:

> Salary & Benefits — Annual salary: £59,306.05 (including shift premium). Quarterly performance bonuses: £325 to £750. **Visa sponsorship. Relocation package.** Generous pension scheme: We double your contribution! …

**Labelled output**:

```json
{
  "id": 66873378,
  "stratum": "on_site_senior_uk_bloc",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "sponsoring_stated",
  "relocation": "provided",
  "phrasings": [
    {"axis": "sponsorship", "text": "Visa sponsorship.", "lang": "en"},
    {"axis": "relocation", "text": "Relocation package.", "lang": "en"}
  ],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Both sponsorship and relocation explicitly stated as enumerated benefits. apply_gate not addressed; left as none_stated. ats_gate_suspected=false because url_host_class is 'other' (path-based careers page, no reliable prior) AND the JD itself answers the work-auth question.",
  "uncertainty_flags": []
}
```

**Reasoning**: Cleanest two-axis positive case in the sample. The terse bullet-list format (`Visa sponsorship.` `Relocation package.`) leaves no room for ambiguity. **Note `ats_gate_suspected: false` here is driven by `url_host_class: other`** (PepsiCo's path-based careers page at `www.pepsicojobs.com` — see §6.1 step 4: the field is determined by `url_host_class`, **not** by the JD's body content). The fact that PepsiCo's JD itself addresses work-auth is a coincidence; it does NOT make the field `false`. If this PepsiCo role were hosted on Workday, `ats_gate_suspected` would be `true` regardless of how explicit the JD body is. `apply_gate` stays `none_stated`: PepsiCo doesn't claim "candidates must currently reside in the UK," they describe a UK-based role; that's a location-of-the-job claim, not a location-of-the-applicant claim.

### Example 2 — Bosch UK, no_sponsorship_stated

| Field | Value |
|---|---|
| `id` | 71372335 |
| `stratum` | `on_site_senior_uk_bloc` |
| `organization_name` | Bosch |
| `primary_lang` | en |
| `url_host_class` | named_ats (SmartRecruiters) |
| `title` | Senior Technical Support Engineer |

**Key JD passage**:

> You will be required to evidence your right to work in the UK, **as we are unable to sponsor the employment of international workers in this role**. International applicants would not be provided with a Skilled Worker visa for this role and will only be able to take up this role if they can demonstrate an alternative right to work in the UK. **We are unable to provide visa sponsorship beyond the program.**

**Labelled output**:

```json
{
  "id": 71372335,
  "stratum": "on_site_senior_uk_bloc",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "no_sponsorship_stated",
  "relocation": "none_stated",
  "phrasings": [
    {"axis": "sponsorship", "text": "we are unable to sponsor the employment of international workers in this role", "lang": "en"},
    {"axis": "sponsorship", "text": "We are unable to provide visa sponsorship beyond the program", "lang": "en"}
  ],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Sponsorship explicitly negated twice with reinforcing phrasing. Two phrasings captured because the JD repeats the claim in different words — useful corpus evidence for the phrasing catalog. ats_gate_suspected=false because the JD itself is explicit; intake-form gate is moot. apply_gate=none_stated; the JD requires the right to work in the UK at hire time but doesn't address physical location at application.",
  "uncertainty_flags": []
}
```

**Reasoning**: Strong explicit `no_sponsorship_stated` case. Two phrasings captured because they're materially different formulations of the same axis-claim — both go into the phrasing catalog. Critical distinction: "must have the right to work in the UK at hire time" is `sponsorship: no_sponsorship_stated` (about the work permit), NOT `apply_gate: required_country_residency` (which would require the candidate to be physically in the UK *at application*). Keep these axes separate.

### Example 3 — N26 Germany, sponsorship + relocation in one sentence

| Field | Value |
|---|---|
| `id` | 74688061 |
| `stratum` | `on_site_senior_de_bloc` |
| `organization_name` | N26 |
| `primary_lang` | en |
| `url_host_class` | linkedin |
| `title` | Senior Backend Engineer |

**Key JD passage**:

> A high degree of autonomy and access to cutting-edge technologies while working with a diverse, international team. **Relocation package with visa support for those who need it.**

**Labelled output**:

```json
{
  "id": 74688061,
  "stratum": "on_site_senior_de_bloc",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "sponsoring_stated",
  "relocation": "provided",
  "phrasings": [
    {"axis": "sponsorship", "text": "Relocation package with visa support for those who need it", "lang": "en"},
    {"axis": "relocation", "text": "Relocation package with visa support for those who need it", "lang": "en"}
  ],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Same sentence carries both axis-claims: 'visa support' → sponsoring_stated; 'Relocation package' → relocation provided. Same phrasing string under both axis entries in phrasings[] — that's correct when one sentence drives two axes. ats_gate_suspected=false because url_host_class=linkedin (variable intake behavior, no reliable prior).",
  "uncertainty_flags": []
}
```

**Reasoning**: Demonstrates **the same phrasing legitimately driving two axes**. When a JD condenses sponsorship and relocation into one statement, both axis entries in `phrasings[]` get the same `text` value — that's not a bug, it's the truth of the JD's structure. Note: a less attentive labeller might miss the "visa support" half because it's a sub-clause. Reading carefully matters.

### Example 4 — Zalando Germany, relocation provided (non-EN, with conditional)

| Field | Value |
|---|---|
| `id` | 76618899 |
| `stratum` | `on_site_senior_de_bloc` |
| `organization_name` | Zalando |
| `primary_lang` | de |
| `url_host_class` | direct (`jobs.zalando.com`) |
| `title` | Process Manager (all genders) Logistik/Warehousing |

**Key JD passage (original German)**:

> Mitarbeiteraktienprogramm — Ein unbefristeter Arbeitsvertrag — **Umzugshilfe verfügbar (vorbehaltlich vorheriger Vereinbarung)** — Familienservices, einschließlich Beratung und Unterstützung — Gesundheits- und Wellnessoptionen…

**Key JD passage (MT to English, for reference)**:

> Employee share program — A permanent employment contract — **Relocation assistance available (subject to prior agreement)** — Family services, including advice and support — Health and wellness options…

**Labelled output**:

```json
{
  "id": 76618899,
  "stratum": "on_site_senior_de_bloc",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "none_stated",
  "relocation": "provided",
  "phrasings": [
    {"axis": "relocation", "text": "Umzugshilfe verfügbar (vorbehaltlich vorheriger Vereinbarung)", "lang": "de"}
  ],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Relocation explicitly offered but with a conditional ('subject to prior agreement'). Still relocation=provided per design-principles §4 ('don't be stricter than the source') — the source DID offer relocation, just with a precondition that the candidate has to negotiate. Phrasing captured in the original German per §3.1 (quote from original-language text, not the MT translation). MT block used only to verify meaning.",
  "uncertainty_flags": []
}
```

**Reasoning**: Demonstrates **the MT-block workflow**: a labeller who doesn't read German uses `description_text_mt_en` to understand the rubric implications, then quotes the literal German string in `phrasings[]` — because the eventual phrasing catalog needs the original-language vocabulary for the extractor. Also demonstrates **conditional language**: "subject to prior agreement" is a softener, but the underlying claim ("we offer relocation help") is positive, so the axis value stays `provided`. If the JD said "candidates must relocate at their own expense," that would be `not_provided`. Reading carefully matters.

### Example 5 — Autodesk Austria (remote), modal silent + Workday gate

| Field | Value |
|---|---|
| `id` | 71010711 |
| `stratum` | `remote` |
| `organization_name` | Autodesk |
| `primary_lang` | en |
| `url_host_class` | workday |
| `title` | Technical Specialist - Emerging Tech (Construction) |

**Key JD passages**: No passages found relating to apply_gate / sponsorship / relocation. JD covers role responsibilities, qualifications, benefits ("flexible work week," "personal time off," "professional development") and Autodesk's company description. Silent across all three axes.

**Labelled output**:

```json
{
  "id": 71010711,
  "stratum": "remote",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "none_stated",
  "relocation": "none_stated",
  "phrasings": [],
  "ats_gate_suspected": true,
  "ats_gate_reason": "Workday-hosted apply form; standard work-authorization question at intake is near-universal on this ATS",
  "labeller_notes": "Modal silent case: JD says nothing about any of the three axes. ats_gate_suspected=true because url_host_class=workday — Workday's intake-form template almost always has the work-auth question, and Autodesk is unlikely to have customized it away.",
  "uncertainty_flags": []
}
```

**Reasoning**: This is the **modal case** the labeller will see most often — long JD, lots of content, nothing about the three axes. `phrasings: []` is correct when all axes are `none_stated`. The interesting bit is `ats_gate_suspected: true`: even though the JD itself says nothing, the apply button goes to `autodesk.wd1.myworkdayjobs.com`, and Workday's intake-form template includes the work-auth question on ~99% of postings. Without this field, we'd lose the load-bearing signal that this "silent" job is silently gated.

### Example 6 — Sonova France (rest-Tier-4), silent in French + named_ats

| Field | Value |
|---|---|
| `id` | 60375914 |
| `stratum` | `on_site_senior_rest_tier4` |
| `organization_name` | Sonova Group |
| `primary_lang` | fr |
| `url_host_class` | named_ats (SAP SuccessFactors — `career5.successfactors.eu`) |
| `title` | Spécialiste Développement & Formation Solutions Phonak Nord-Est (F/H) |

**Key JD passages**: Long French JD describing the role (sales of audiological accessories across north-east France), responsibilities, candidate profile, Sonova as a company. No passages found about residency, work permits / sponsorship, or relocation — verified by reading both the original French and the MT-to-English block.

**Labelled output**:

```json
{
  "id": 60375914,
  "stratum": "on_site_senior_rest_tier4",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "none_stated",
  "relocation": "none_stated",
  "phrasings": [],
  "ats_gate_suspected": true,
  "ats_gate_reason": "SAP SuccessFactors-hosted apply form (career5.successfactors.eu); SuccessFactors standard intake form has a work-authorization question by default",
  "labeller_notes": "Silent French JD. Cross-checked meaning via description_text_mt_en — no missed signal. ats_gate_suspected=true because url_host_class=named_ats (SuccessFactors). The named_ats bucket as a whole carries the same prior as Workday/SmartRecruiters per §6.1 step 4.",
  "uncertainty_flags": []
}
```

**Reasoning**: Three signals worth noticing. **First**, a non-EN silent case looks identical in labelled output to an EN silent case — all axes `none_stated`, `phrasings: []`. The MT block isn't decorative, it's how the labeller *knows* it's silent (without it, they'd have to guess or skip). **Second**, `ats_gate_suspected: true` extends to all of `named_ats`, not just SmartRecruiters — SuccessFactors / Cornerstone / Lever / etc. share the same intake-form property. **Third**, this exact JD will land in the phrasing catalog with zero contributions, which is correct — silence is honest absence of signal, not a labelling failure.

### Example 7 — Deutsche Post (junior template), modal silent in German

| Field | Value |
|---|---|
| `id` | 74514342 |
| `stratum` | `on_site_junior_template` |
| `organization_name` | Deutsche Post |
| `primary_lang` | de |
| `url_host_class` | direct (`careers.dhl.com`) |
| `title` | Postbote für Pakete und Briefe (m/w/d) |

**Key JD passages**: Standard Deutsche Post Postbote template covering pay (€17.40/hr), working hours, delivery route, candidate requirements (driving license, German fluency, physical fitness). No passages about residency, sponsorship, or relocation. Local hire by design.

**Labelled output**:

```json
{
  "id": 74514342,
  "stratum": "on_site_junior_template",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "none_stated",
  "relocation": "none_stated",
  "phrasings": [],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Postbote template JD, content-perfectly silent on the three axes. ats_gate_suspected=false because url_host_class=direct (careers.dhl.com — DHL's own careers page, no reliable prior on whether intake form has work-auth question).",
  "uncertainty_flags": []
}
```

**Reasoning**: Expected modal behavior of stratum 5 — template JDs for junior local hires are hyper-local-by-design and don't address foreign-applicant scenarios. The labeller should not over-read: "Du kannst sofort unbefristet in Vollzeit starten" doesn't mean apply-from-anywhere; it's about employment-contract terms, not application logistics. Note `ats_gate_suspected: false` for `direct` careers pages: per §6.1 step 4, we default to `false` unless we have specific prior knowledge of DHL's intake form.

### Example 8 — Unilever UK (edge case), empty description / Bertelsmann-stub

| Field | Value |
|---|---|
| `id` | 76573536 |
| `stratum` | `on_site_senior_uk_bloc` |
| `organization_name` | Unilever |
| `primary_lang` | en |
| `url_host_class` | direct (`careers.unilever.com`) |
| `title` | Senior Finance Manager - Australia Project |
| `description_chars` | 70 |

**Full JD text** (yes, all of it):

> Senior Finance Manager - Australia Project
>
> New South Wales, Australia

**Labelled output**:

```json
{
  "id": 76573536,
  "stratum": "on_site_senior_uk_bloc",
  "labelling_method": "worked_example",
  "ai_model": "claude-opus-4-7",
  "apply_gate": "none_stated",
  "sponsorship": "none_stated",
  "relocation": "none_stated",
  "phrasings": [],
  "ats_gate_suspected": false,
  "ats_gate_reason": null,
  "labeller_notes": "Empty-description / Bertelsmann-stub pattern: rendered description is just the title and a location string, ~70 chars total. Flagged with 'empty_description'. ats_gate_suspected=false because url_host_class=direct (no reliable prior).",
  "uncertainty_flags": ["empty_description"]
}
```

**Reasoning**: The `description_chars: 70` should signal "empty description suspected" before you even read the text. When you do, you confirm: just the title plus a location string, no body content. Per §5's disposition rule, all axes default to `none_stated`, `phrasings: []`, and the `empty_description` flag is set so the analysis pass can exclude this record from corpus-wide density estimates. Note: this record is tagged with `searchable_locations_tier4: ["United Kingdom"]` but the JD title says "Australia Project" — that's a known noise pattern in the corpus where the location filter caught a record meant for a different geography. We don't relabel the stratum, we just trust the sampler's classification and let the labeller's notes carry the observation.

---

### Random control (stratum 6) — not separately exemplified

Stratum 6 records use the same rubric as records in strata 1-5. The labeller's `stratum` field is just set to `"random_control"` instead of one of the named-stratum keys. No special rules apply.

### Patterns to watch for

A few recurring shapes you'll likely see across the 240 cases:

1. **Modal silence is the default**. Probably 200+ of 232 sampled cases will be `none_stated` on all three axes. Don't pad your phrasings or your notes — `phrasings: []` and a one-line note are correct most of the time.
2. **UK-bloc roles carry the strongest signal density** on the sponsorship axis, both positive and negative. The Skilled Worker visa regime makes UK employers state their position more often than DE/AT/CH employers do.
3. **Sponsorship and relocation often co-occur** (PepsiCo, N26). When both are present, expect them either in a bulleted-benefits list (PepsiCo) or in a single sentence (N26).
4. **No `apply_gate` signal will show up frequently**. My keyword search found zero `required_eu_residency` / `required_country_residency` / `open_to_anywhere` hits across all 232 cases. If you find any, that's a meaningful empirical finding worth a separate `labeller_notes` callout.
5. **The "boilerplate trap"**: phrases like "we welcome candidates from all backgrounds" / "diverse, international team" are HR-marketing, NOT `apply_gate: open_to_anywhere`. Per §6.2 — that's diversity-positive boilerplate, not an applicant-location claim.

---

## 8. Provenance and what happens to your labels

The labelled JSONL feeds [docs/investigation/phase9_recon.md](phase9_recon.md)
— the analysis report that produces per-stratum signal density tables,
phrasing catalogs by language, and an ATS-gate-suspected count. That report
then drives the **architecture decision** for the eventual full-corpus
extractor (keyword pass / hybrid heuristic+LLM / full LLM) — picked **after**
seeing the empirical density and shape, not before.

Sister deliverables for Phase 9 (handled in parallel, not by you):

- **Sponsor-registry cross-reference** against DE Bundesagentur für Arbeit /
  "Make it in Germany" Blue Card sponsor list + UK Home Office Skilled
  Worker / Tier-2 sponsor register. Produces a known-truth comparison set
  for `organization.name` independent of JD text — sharpens what your labels
  are telling us.
