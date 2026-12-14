# Phase 9 reconnaissance — residency / work-authorization / sponsorship signal recon

**Hand-curated by Claude.** Aggregate stats and phrasing catalog tables are
derived programmatically from
[pipeline/data/phase9/sample_labelled_final.jsonl](../../pipeline/data/phase9/)
(gitignored — regenerable via
[pipeline/phase9_sample.py](../../pipeline/phase9_sample.py) +
[pipeline/phase9_merge.py](../../pipeline/phase9_merge.py)); narrative reasoning is
hand-written.

Issue: [#51](https://github.com/Ubeydu/imaginejobs/issues/51).

**UI follow-up**: Phase 9's findings drove V1 UI design decisions captured in
[v1-design-log T19](../v1-design-log.md#t19--residency--workauth--sponsorship-ui-affordances).
Three-tier treatment: hard refusals → opt-in toggle; explicit positives → sort
weight + per-card badge; suggestive cases (ats_gate_suspected, ambiguity flags)
→ detail-page heads-up only. The big-picture decision was that this is
**sort-weights-and-badges data**, not filter-calibre data — sparse-and-asymmetric
signal would make hard filters over-promise on incomplete information and
penalize silent-but-friendly employers.

---

## 1. Origin and methodology

Phase 9 answers one empirical question: **do the corpus's job descriptions
talk about apply-from-abroad / sponsorship / relocation, and if so, where
and how?** Behind that question is the candidate the app serves — a
prospective migrant outside Europe who needs to know "can I apply to this?"
before investing time in an application.

**Sample design**: 232 stratified cases drawn from a 13,263-record eligible
pool (canonicals/singletons per Phase 5 dedup, with detected primary_lang
per Phase 1, non-polluted per [findings.md §11](../findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)).
Six strata (Option A — country-bloc + seniority + work_mode, abandoning the
brittle JD-language and ATS-host proxies the original briefing draft used):

| # | Stratum | Filter | n drawn |
| --- | --- | --- | ---: |
| 1 | `remote` | `work_mode = remote` | 32 (org-diversity-capped from 40) |
| 2 | `on_site_senior_de_bloc` | `work_mode = on_site` AND `seniority` ∈ senior+ AND searchable_locations includes DE/AT/CH | 40 |
| 3 | `on_site_senior_uk_bloc` | … AND searchable_locations includes UK/IE | 40 |
| 4 | `on_site_senior_rest_tier4` | … AND not in DE-bloc or UK-bloc | 40 |
| 5 | `on_site_junior_template` | `work_mode = on_site` AND `seniority` ∈ {entry_level, internship, associate} | 40 |
| 6 | `random_control` | uniform draw across full eligible pool | 40 |

Total target 240; actual 232 due to remote-slice org concentration (only 18
distinct organizations in the 161-record remote pool); after the merge step
deduped one sampler-bug-induced duplicate, 231 unique rows.

**Labelling pass**: hand-classification by two LLMs running in parallel,
producing independent labelled outputs:

- **Claude (Opus 4.7 1M context)** → `sample_labelled.jsonl` (231 rows)
- **Codex** → `sample_labelled_codex.jsonl` (231 rows)
- **Merge** → `sample_labelled_final.jsonl` (231 rows) via
  [pipeline/phase9_merge.py](../../pipeline/phase9_merge.py), applying the
  ["surface ambiguity, let candidate judge" heuristic](../design-principles.md#3-trust-the-candidates-judgment):
  when LLMs disagreed on an axis value, the merge prefers conservative
  `none_stated` + ambiguity flag + captured phrasing over a confident claim.

Cross-LLM agreement was 93.5% across rows (216/231). Per-axis: relocation
100%, sponsorship 98.3%, apply_gate 95.7%, ats_gate_suspected 97.0%. The 15
disagreement rows clustered into ~6 named patterns; see §6 below.

**Briefing**: [phase9_briefing.md](phase9_briefing.md) defines the rubric
(3 axes + phrasings + ats_gate_suspected), six edge-case codes, and eight
worked examples. All labelling decisions follow that document.

---

## 2. Aggregate signal density

### 2.1 Per-axis distribution (full 231-row sample)

| Axis | Value | Count | % |
| --- | --- | ---: | ---: |
| `apply_gate` | `none_stated` | 227 | 98.3% |
| | `required_country_residency` | 3 | 1.3% |
| | `required_eu_residency` | 1 | 0.4% |
| | `open_to_anywhere` | 0 | 0.0% |
| `sponsorship` | `none_stated` | 224 | 97.0% |
| | `no_sponsorship_stated` | 4 | 1.7% |
| | `sponsoring_stated` | 3 | 1.3% |
| `relocation` | `none_stated` | 212 | 91.8% |
| | `provided` | 19 | 8.2% |
| | `not_provided` | 0 | 0.0% |
| `ats_gate_suspected` | `true` | 104 | 45.0% |
| | `false` | 127 | 55.0% |

**Two surprises against the briefing's pre-labelling priors**:

- **`relocation: provided` is 8.2%, not the 3-4% I'd estimated** from a
  pre-labelling keyword scan. The keyword list was too narrow ("relocation
  package", "relocation assistance") and missed templated soft phrasings
  like Raisin's *"You are moving from another country or city to join us?
  We may support your relocation"* and Delivery Hero's narrative paragraph.
- **`apply_gate` non-zero, contrary to my 0% prior.** Pre-labelling keyword
  scan returned zero hits because the load-bearing phrasings (Accenture's
  *"5 years continuous UK address history"*, Kion's Czech *"Bydliště..."*,
  Kyndryl's Dutch passport requirement, Airbus VIE's EU-citizenship gate)
  don't match common-vocabulary probes. The labelling pass surfaced 4 hard
  apply_gate cases.

### 2.2 Per-stratum non-silent rate

A row is "non-silent" if any of `apply_gate / sponsorship / relocation` is
something other than `none_stated`.

| Stratum | Non-silent | Rate | Flagged-ambiguous |
| --- | --- | ---: | ---: |
| `on_site_senior_uk_bloc` | 8 / 40 | **20.0%** | 6 |
| `on_site_senior_de_bloc` | 7 / 40 | 17.5% | 6 |
| `random_control` | 5 / 40 | 12.5% | 5 |
| `on_site_senior_rest_tier4` | 4 / 40 | 10.0% | 1 |
| `remote` | 2 / 31 | 6.5% | 3 |
| `on_site_junior_template` | 1 / 40 | **2.5%** | 6 |

**UK-bloc is densest** (20%, 8/40) — driven by the UK Skilled Worker visa
regime making employers state sponsorship policy more explicitly than
EU-bloc employers do. Three of the 4 `no_sponsorship_stated` cases land
here (Bosch UK × 2, HelloFresh UK × 2 — actually 2 records with 4 phrasings
combined, see §3); the only hard `required_country_residency` lands here
too (Accenture UK).

**Junior-template is sparsest** (2.5%, 1/40) — confirms the briefing's
prior that template retail/logistics JDs are hyper-local-by-design and
don't address foreign-applicant scenarios. The 1 non-silent case is the
Airbus VIE EU-only graduate program (a citizenship-gated graduate role
mis-classified into the junior-template stratum by the sampler, since VIE
is an "internship-like" program by Airbus's labels).

### 2.3 Corpus-wide signal estimate (random_control stratum only)

Stratum 6 is the only stratum that mirrors the corpus's natural distribution
(strata 1-5 are deliberately weighted for catalog richness). Corpus-wide
estimates come from stratum 6 alone:

| Axis | Non-silent in random_control | Implied corpus-wide rate |
| --- | --- | ---: |
| `relocation` | 4 / 40 | **~10%** |
| `apply_gate` | 1 / 40 | **~2.5%** |
| `sponsorship` | 0 / 40 | **~0%** (estimate; tiny sample → wide CI) |

The corpus-wide estimate for sponsorship is the noisiest because no
positive or negative sponsorship cases landed in stratum 6 — implying the
true corpus rate is somewhere between 0% and ~5% with the 95% Wilson CI
upper bound. The non-zero corpus-wide rates come from
strata 1-5; sponsorship signal heavily concentrates in the UK-bloc slice
that stratum 6 may or may not catch by chance.

### 2.4 Per-language non-silent rate

| primary_lang | Non-silent / total |
| --- | ---: |
| `en` | 22 / 140 (15.7%) |
| `de` | 2 / 58 (3.4%) |
| `cs` | 1 / 2 (50%) |
| `es` | 1 / 4 (25%) |
| `nl` | 1 / 4 (25%) |
| `fr` | 0 / 12 |
| `it` | 0 / 4 |
| `pl` | 0 / 2 |
| `hu` | 0 / 2 |
| `no, sv, pt` | 0 / 1 each |

**English dominates as the signal language** (22 of 26 non-silent rows are
English). That's not because employers prefer English for sponsorship
language — it's because UK-bloc and senior+ DE-bloc MNC postings are
where sponsorship signals concentrate, and those slices are written in
English regardless of country (per [findings.md §13](../findings.md#13-language-distribution-and-geo-language-regimes)).

### 2.5 Uncertainty flag aggregate

| Flag | Count |
| --- | ---: |
| `apply_gate_genuinely_ambiguous` | 18 |
| `empty_description` | 7 |
| `sponsorship_genuinely_ambiguous` | 2 |

The high `apply_gate_genuinely_ambiguous` count (18) reflects two things:
(a) the merge step explicitly added this flag to all 6 TravelPerk
template cases (which Claude had labelled `open_to_anywhere` and Codex had
labelled silent — merged to silent+flag); (b) the 6 security-clearance
cases (Airbus BPSS/SC × 4, Rheinmetall × 1, Isar Aerospace SÜG × 2 — yes,
counts double-count one phrasing as Isar appears in 2 records) which both
LLMs eventually agreed to flag because the rubric doesn't have a
`security_clearance_required` axis. See §5 for the rubric gaps.

---

## 3. Recurring templates

A "template" is a phrasing that appears in two or more records across the
corpus. **Templates account for ~50% of all captured phrasings** (25 of ~50
phrasings come from 8 templates). The remaining ~25 phrasings are
singletons. The template-heavy shape of the signal is the single most
important input to the architecture decision in §7.

### 3.1 TravelPerk — "from anywhere in the world"

**Phrasing**: *"For certain roles, we can help with relocation from anywhere
in the world"*

| Records | 6 |
| --- | --- |
| Language | en |
| Strata | remote (2), on_site_senior_de_bloc (1), on_site_senior_uk_bloc (2), random_control (1) |
| Axes touched | `apply_gate` (none_stated + ambig flag per merge), `relocation: provided` |
| IDs | 74661097, 70542579, 67338894, 70542519, 73991331, 73705169 |

The TravelPerk template was the load-bearing cross-LLM disagreement of the
merge step (see §6). The merged labels classify it as
`relocation: provided` + `apply_gate: none_stated + apply_gate_genuinely_ambiguous`,
with the literal phrasing captured for the candidate's reading. **Reading
this template literally**, "from anywhere in the world" addresses
applicant location ("from anywhere"); reading it functionally, it
describes the geographic scope of relocation support, not an apply-time
gate. Both reads have rubric basis; the candidate decides.

### 3.2 Bosch UK Skilled-Worker template

**Phrasing pattern** (two records, slightly different but structurally
identical):

> "You will be required to evidence your right to work in the UK, as we
> are unable to sponsor the employment of international workers in this
> role. International applicants would not be provided with a Skilled
> Worker visa for this role and will only be able to take up this role if
> they can demonstrate an alternative right to work in the UK."

| Records | 2 (id 67956213, 71372335) |
| --- | --- |
| Language | en |
| Strata | on_site_senior_uk_bloc |
| Axes touched | `sponsorship: no_sponsorship_stated` |
| Captured phrasings | 4 (each record contributed 2 phrasings) |

Strongest `no_sponsorship_stated` template in the corpus. The HydraForce
subsidiary uses verbatim repeating boilerplate; the second sentence's
reinforcement (*"We are unable to provide visa sponsorship beyond the
program"*) is itself templated.

### 3.3 HelloFresh UK Skilled-Worker template

**Phrasing**: *"To be considered for this role, you'll need to have the
independent right to work in the UK, as we're unfortunately unable to
provide sponsorship at this time"*

| Records | 2 (id 75390456, 75390273) |
| --- | --- |
| Language | en |
| Strata | on_site_senior_uk_bloc |
| Axes touched | `sponsorship: no_sponsorship_stated` |

The "at this time" hedging suggests this is an HR-side template that may
update over time. Worth treating as boilerplate but not aggressive — the
"unfortunately" + "at this time" softening would matter if the extractor
ever wanted to grade the strength of the no-sponsorship claim.

### 3.4 Raisin — "moving from another country or city"

**Phrasing**: *"You are moving from another country or city to join us? We
may support your relocation"*

| Records | 3 (id 70355928, 73817066, plus another) |
| --- | --- |
| Language | en |
| Strata | on_site_senior_de_bloc, random_control |
| Axes touched | `relocation: provided` |

Notable for the question-mark-style direct-address ("You are moving from
another country?") that signals the JD is explicitly addressing
foreign-origin candidates. Closest single template to an
`apply_gate: open_to_anywhere` claim in the corpus, but Raisin doesn't
extend that to apply-time positioning, so labelled relocation-only per
the merge heuristic.

### 3.5 N26 — "Relocation package with visa support"

**Phrasing variants** (two slightly different verbatim strings):

- *"Relocation package with visa support for those who need it"*
- *"A relocation package with visa support for those who need it"*

| Records | 2-3 across strata |
| --- | --- |
| Language | en |
| Strata | on_site_senior_de_bloc, on_site_senior_rest_tier4 |
| Axes touched | `sponsorship: sponsoring_stated` + `relocation: provided` (same sentence drives both axes) |

One of two cleanest multi-axis-in-one-sentence patterns in the corpus
(the other being PepsiCo's bulleted-benefits format). Demonstrates that
the same phrasing can legitimately appear in `phrasings[]` for two axes —
not a bug, the truth of the JD's structure.

### 3.6 Isar Aerospace — § 13 SÜG security-clearance template

**Phrasing**: *"Due to security clearance requirements, affiliations with
countries listed under § 13 para. 1 no. 17 SÜG may affect the application
process"*

| Records | 2 (id 77316957, 74832684) |
| --- | --- |
| Language | en (referencing German legal code) |
| Strata | on_site_senior_de_bloc |
| Axes touched | `apply_gate: none_stated + apply_gate_genuinely_ambiguous` (rubric gap) |

German Federal Security Clearance Act (Sicherheitsüberprüfungsgesetz)
references appear in defense/space-tech employers' JDs in Germany. Not a
literal `apply_gate` claim per §4.1 of the briefing, but a
post-application screening filter that the candidate from certain
countries (the § 13 list — DPRK, Iran, etc.) would fail. Flagged
ambiguous per the rubric gap.

### 3.7 Bosch DE Pflichtpraktikum template

**Phrasing**: *"Bitte füge deiner Bewerbung deinen Lebenslauf, deinen
aktuellen Notenspiegel, eine aktuelle Immatrikulationsbescheinigung,
deine Prüfungsordnung sowie ggf. eine gültige Arbeits- und
Aufenthaltserlaubnis bei"* ("Please attach your CV, current grade
report, current enrollment certificate, your examination regulations,
and **if applicable a valid work and residence permit**")

| Records | 2 (id 75670415, 73944874) |
| --- | --- |
| Language | de |
| Strata | on_site_junior_template, random_control |
| Axes touched | `sponsorship: none_stated + sponsorship_genuinely_ambiguous` |

The "ggf." ("if applicable") hedge is what makes this ambiguous: the
phrasing acknowledges that some applicants will have permits and some
won't, without committing the employer to sponsoring. Both Bosch
Pflichtpraktikum (mandatory student internship) instances use verbatim
boilerplate. Closest single template to neutral on the sponsorship
axis — the employer makes neither promise.

### 3.8 BASF Madrid relocation template

**Phrasing**: *"Relocation assistance to Madrid provided"*

| Records | 2 (id 46860764, 64653669) |
| --- | --- |
| Language | en |
| Strata | on_site_senior_rest_tier4, random_control |
| Axes touched | `relocation: provided` |

Terse single-line bullet, similar shape to PepsiCo's UK template but
city-specific. BASF appears to use this template consistently across its
Madrid hiring; whether the same template appears for BASF's other
European hubs is an unknown for this sample.

---

## 4. Per-axis phrasing catalog

Singletons (phrasings appearing once across the sample), grouped by axis
outcome. Together with the templates above, this is the complete set of
captured corpus phrasings on the three axes.

### 4.1 `apply_gate`

#### `required_country_residency` — hard cases

- **EN**: Accenture UK (id 59660516, on_site_senior_uk_bloc) — *"Any offer of employment is subject to satisfactory BPSS and SC security clearance which requires 5 years continuous UK address history (typically including no periods of 30 consecu[tive]…)"* — textbook required_country_residency, no ambiguity flag.

#### `required_country_residency (ambiguous)` — rubric-gap cases

- **CS**: Kion Group (id 29949873, random_control) — *"Bydliště Plzeň, Tachov, Bor u Tachova a okolí"* (Czech: "Residence in Plzeň, Tachov, Bor u Tachova and surrounding area"). Caught only by Codex during the labelling pass; the Czech phrasing was effectively invisible to Claude despite the MT block. Notable as the only non-EN, non-DE hard apply_gate hit in the sample.
- **NL**: Kyndryl NL MOD (id 50489504, on_site_senior_rest_tier4) — *"om voor Defensie te mogen werken moet je in het bezit zijn van een Nederlands paspoort en een VGB-B veiligheidsscreening doorlopen"* (Dutch: "to work for Defense you must hold a Dutch passport and undergo a VGB-B security screening"). Citizenship gate, mapped to required_country_residency because the rubric has no `required_citizenship` axis.

#### `required_eu_residency (ambiguous)` — citizenship gate

- **EN**: Airbus VIE Germany (id 76587556, on_site_junior_template) — *"We are looking for highly motivated graduates aged 18 to 28 years, who are citizens of the European Union (all E.U. nationals, plus Norway, Iceland and Liechtenstein)"*. Airbus VIE (Volontariat International en Entreprise) is a French government program legally restricted to EU/EEA citizens. The single `required_eu_residency` hit in the corpus.

#### `apply_gate_genuinely_ambiguous` — surfaced for analyst review

Beyond the TravelPerk template (6 cases, §3.1) and Isar SÜG template (2
cases, §3.6), the remaining ambiguity-flagged singletons:

- **Parloa** (id 56833707, remote) — *"Hybrid work environment - we believe in hiring the best talent, no matter where they are based"* — open-language qualified by the next sentence about hybrid office days. Adjudicated to `none_stated + flag` during the first-10 calibration checkpoint.
- **Airbus UK BPSS/SC** (rows 60111790, 65811077, 74813619, 74813700) — security clearance language similar to Isar's SÜG.
- **Rheinmetall UK BPSS/SC** (id 70649110) — same shape as Airbus's.
- **AUTO1 Spain → Germany** (id 73705169, random_control) — Spanish JD explicitly recruiting Spanish painters for Germany, *"En Autohero buscamos pintores/as de vehículos interesados en crecer profesionalmente y trabajar en nuestro taller de HEMAU, Alemania"*. Closest single non-EN case to `apply_gate: open_to_anywhere` semantically; not labelled as such because the language is recruitment-marketing rather than an explicit applicant-location claim.

### 4.2 `sponsorship`

#### `sponsoring_stated` — explicit yes

- **PepsiCo UK** (id 66873378, on_site_senior_uk_bloc) — *"Visa sponsorship."* — terse bullet, the entire phrasing.
- **N26 template** — see §3.5.

#### `no_sponsorship_stated` — explicit no

- **Bosch UK Skilled-Worker template** — see §3.2 (2 records, 4 phrasings).
- **HelloFresh UK Skilled-Worker template** — see §3.3 (2 records).

#### `sponsorship_genuinely_ambiguous`

- **Bosch DE Pflichtpraktikum template** — see §3.7 (2 records).

### 4.3 `relocation`

#### `provided`

- **Templated phrasings** (see §3): TravelPerk × 6, Raisin × 3, BASF Madrid × 2, N26 × 2 (sentence drives sponsorship + relocation).
- **Singleton phrasings**:
  - **EN**: PepsiCo UK (*"Relocation package."*), Henkel SK (*"referral and relocation bonus"*), HelloFresh DE (*"Berlin relocation support"*), Delivery Hero DE (*"how Delivery Hero can support you"* — Berlin-relocation hub paragraph)
  - **DE**: Zalando × 2 (*"Umzugshilfe verfügbar (vorbehaltlich vorheriger Vereinbarung)"* and *"Ein Relocation Package (nach vorheriger Vereinbarung), falls du für die neue Rolle umziehst"*), TravelPerk DE (*"Relocation-Support für einen Umzug in einen unserer Hubs"*)
  - **ES**: AUTO1 Group / Autohero (id 73705169, random_control — three distinct phrasings in a single JD): *"Alojamiento incluido proporcionado por la empresa desde el primer día, totalmente equipado"* (housing included from day one); *"Ayuda económica para el traslado, así como apoyo en la gestión documental"* (financial relocation aid + document support); *"Curso de alemán para una mejor adaptación tanto profesional como personal en el país"* (German language course)

The AUTO1 Spain→Germany case is the **single most generous relocation
package** in the entire labelled sample, combining housing + financial
aid + visa-document-management + integration support. Notable because it's
a Spanish-language JD recruiting Spanish vehicle painters specifically
for German operations — the corpus's clearest example of explicit
foreign-recruitment language.

### 4.4 Empty-description edge cases

7 records flagged `empty_description` (description renders to title +
location string only, <100 chars). All were labelled `none_stated` on
all 3 axes per §5 of the briefing.

| Org | IDs | Count |
| --- | --- | ---: |
| Douglas | 72715627, 73623631, 64261134, 62720697, 66892041 | 5 |
| Unilever | 76573536, 70231607 | 2 |

The Douglas template-stub pattern (5 instances) is new corpus knowledge —
distinct from the Bertelsmann-stub pattern in [findings.md §9](../findings.md#9-data-quality-issues),
which produced *"Job Description"* literal text. Douglas's pattern is
*"Title — Region, Country"* only. **Worth a callout in findings.md §9
alongside Bertelsmann** so future analysts know about both.

---

## 5. Two rubric gaps surfaced

The labelling pass surfaced two cases where the rubric's closed value
spaces don't cleanly map the corpus's real signal shapes. Both were
handled by flagging during labelling; both warrant V2 rubric expansion.

### 5.1 Citizenship gates vs. residency gates

**Cases**: Kyndryl NL MOD (Dutch passport), Airbus VIE Germany (EU
citizenship).

**Gap**: the briefing's `apply_gate` value space — `{required_eu_residency,
required_country_residency, none_stated, open_to_anywhere}` — covers
*where the applicant must physically be at application time* but not
*what nationality the applicant must hold*. Citizenship and residency are
distinct legal concepts: a German citizen residing in Argentina satisfies
EU-citizenship but not EU-residency; a Brazilian permanent resident of
Germany satisfies German-residency but not German-citizenship.

During the labelling pass, both LLMs flagged these cases ambiguously.
The merge chose Claude's apply_gate framing
(`required_country_residency` / `required_eu_residency`) over Codex's
sponsorship framing on the reasoning that apply_gate is the
candidate-utility-relevant axis (it answers "can I apply?"). But the
proper V2 fix is a `required_citizenship` axis with values like
`{required_country_citizenship, required_eu_citizenship, none_stated}`.

**V2 recommendation**: add `required_citizenship` as a fourth axis. Keep
`apply_gate` for residency-at-application claims (Accenture's address-history,
Kion's Bydliště).

### 5.2 Security-clearance gates

**Cases**: Airbus UK BPSS/SC × 4 records, Rheinmetall UK BPSS+SC × 1, Isar
Aerospace § 13 SÜG × 2.

**Gap**: security clearance is a real candidate-utility signal — a
candidate from certain countries cannot pass BPSS or SC, and § 13 SÜG
explicitly lists affiliated-country restrictions — but it's neither an
apply-time gate (you can apply without clearance; clearance happens
post-hire) nor a visa-sponsorship axis. It's a third category.

The labelling pass flagged all security-clearance cases
`apply_gate_genuinely_ambiguous` and captured the phrasings. The rubric
gap is documented; a V2 `security_clearance_required` axis with values
`{required, willingness_to_clear, none_stated}` would handle these
cleanly without abusing apply_gate.

**V2 recommendation**: add `security_clearance_required` as a fifth
axis. Empirically: the corpus has ~8 such cases across 232 sampled rows,
implying a corpus-wide rate of ~3-4% — not large enough to be a primary
filter for V1 but worth distinguishing from apply_gate noise in V2.

---

## 6. Methodology lessons from the cross-LLM pass

Running Claude and Codex in parallel surfaced three categorical findings
that a single-LLM pass would have missed.

### 6.1 The 6 ats_gate Codex miscalibration

Codex labelled `ats_gate_suspected: false` for 6 records where the
briefing's §6.1 step 4 rule mechanically required `true` (workday or
named_ats hosts). Investigation traced this to worked example #1 in the
briefing, whose original reasoning paragraph contained the sentence:

> *"Note `ats_gate_suspected: false` even though sponsorship is being
> discussed — when the JD itself addresses the work-auth question, the
> intake-form question becomes moot."*

Both clauses are individually true (PepsiCo's value IS false, AND its JD
DOES address work-auth), but the connective *"when"* implies causation.
Codex generalized this as *"JD addresses work-auth → ats_gate=false"* and
applied it across Workday-hosted records. Fix landed in commit `c02d0ea`:
the sentence was rewritten to explicitly name the load-bearing field
(`url_host_class: other` for PepsiCo's path-based careers page) and add
a counterfactual ("If this PepsiCo role were hosted on Workday,
ats_gate_suspected would be `true` regardless of how explicit the JD
body is").

**Methodology lesson**: worked-example reasoning paragraphs need
explicit-causation marking. Any sentence that combines two true clauses
with a causal connective gets generalized as a rule. Future briefings
should phrase worked-example reasoning more carefully.

### 6.2 The TravelPerk template disagreement

The TravelPerk "from anywhere in the world" template provoked a
6-case systematic disagreement (Claude: `apply_gate: open_to_anywhere`;
Codex: `apply_gate: none_stated`). Both readings are rubric-defensible.

The merge applied the user's "surface ambiguity" heuristic: when
defensible-both-ways, prefer the conservative `none_stated` value plus
the `apply_gate_genuinely_ambiguous` flag plus the captured phrasings.
This preserves the literal text for the analyst (and eventually the
candidate viewing it through a UI) while not making a confident claim
either way.

**Methodology lesson**: template-driven disagreements have higher value
than singleton disagreements because the template's resolution affects
multiple corpus instances. The 6-case TravelPerk merge changed the
corpus's `apply_gate: open_to_anywhere` count from 6 to 0 — a
substantial aggregate shift driven by one template.

### 6.3 The Kion CZ residency catch

Codex labelled the Kion CZ record (id 29949873) as
`required_country_residency + apply_gate_genuinely_ambiguous` based on
the literal Czech *"Bydliště Plzeň, Tachov, Bor u Tachova a okolí"*
("residence in Plzeň, Tachov, Bor u Tachova and surrounding area").
Claude labelled it `none_stated` — missed the signal despite the
description's MT-to-English block being present.

The likely root cause: the word "Bydliště" (Czech for "residence") at
the start of the line was not flagged as load-bearing by Claude's
in-document attention; the MT block translates it as "Place of
residence:" which reads more like an HR-form-field than a constraint.

**Methodology lesson**: non-EN literal-text signals are vulnerable to
MT-driven re-interpretation. The cross-LLM merge caught this because
Codex used a different attention pattern. In a single-LLM regime, this
hit would have been missed entirely.

### 6.4 The sampler dedup bug

Codex's labelling pass surfaced that id 74521660 (DHL Senior Industrial
Projects Specialist) appeared at rows 12 and 19 of `sample.jsonl`, both
in `stratum=remote`. Root cause: `iter_listings()` in
`pipeline/phase9_sample.py` yielded from all `page-*.json` files without
deduplicating by `id` — and the listing crawl has time-based
pagination overlap, so a record created during the crawl can appear in
two consecutive pages. Three-line fix landed in commit `6a9aa20`. The
existing labelled sample collapsed naturally in the merge step (keying
by `id`).

**Methodology lesson**: cross-LLM pass also catches data-pipeline bugs.
Codex's pre-labelling validation (`wc -l sample.jsonl`, `JSON parses`)
flagged the data shape; the human-readable per-row labelling caught the
duplicate substantively.

---

## 7. Architecture decision for the eventual full-corpus extractor

**The question**: when (post-Phase-9) someone builds a full-corpus
extractor for the three axes — running over all 22,500 Tier-4 records —
what architecture should they pick? Keyword pass, hybrid heuristic+LLM,
or full LLM?

**Empirical inputs from the labelling pass**:

1. **Signal density is sparse corpus-wide**: random_control suggests
   ~10% relocation, ~2.5% apply_gate, ~0% sponsorship per axis. Most JDs
   say nothing.
2. **Signal is template-driven**: ~50% of all captured phrasings come
   from 8 named templates (§3). The TravelPerk template alone accounts
   for 6 of 232 records. The Bosch UK and HelloFresh UK templates each
   appear in 2 records as boilerplate.
3. **Signal is multilingual**: phrasings appear in ≥5 languages (EN, DE,
   ES, NL, CS). English dominates (22 of 26 non-silent rows) because
   senior+ MNC postings are EN-default, but non-EN coverage is real and
   non-trivial.
4. **Edge cases need flexibility**: security clearance, conditional
   language ("if applicable"), narrative paragraphs (HelloFresh's
   "Berlin relocation support" buried in a benefits paragraph) all
   surface variation that hard-coded patterns miss.

**Three candidate architectures**:

### Option A — Pure keyword pass

Hand-curated multilingual keyword/template patterns per axis. Per
[design-principles §9](../design-principles.md#9-use-llms-for-nuance-heuristics-for-clarity)
this would handle the easy ~70% of cases (templates, clear keywords).

- **Strengths**: fast (regex-cheap), reproducible, free, auditable.
- **Weaknesses**: misses long-tail phrasings (HelloFresh's narrative
  paragraph would be missed; the Czech "Bydliště" requires knowing the
  Czech word for residence; security clearance language varies too much
  to enumerate). Cross-LLM disagreement on the TravelPerk template shows
  even hand-classification has trouble with templates — a regex would
  be blind to the ambiguity.

### Option B — Pure LLM (Ollama-local)

Run a single LLM call per record. Per [design-principles §9](../design-principles.md#9-use-llms-for-nuance-heuristics-for-clarity)
this handles semantic distinctions and novel vocabulary.

- **Strengths**: catches everything the LLM understands (including the
  Czech and narrative cases).
- **Weaknesses**: signal density is too low. Running 22,500 LLM calls
  for an expected ~2,250 hits (10% non-silent rate) is wasteful when
  the templates account for half the hits. Wall-clock at typical
  llama3.1:8b inference rates: ~6-12 hours, with no guarantee of
  higher precision than the labelling pass already produced.

### Option C — Hybrid heuristic + LLM (recommended) ✅

**Two-pass architecture**:

1. **Keyword pass first** — apply hand-curated regex patterns derived
   from the §3 templates and §4 catalog. Target: catch the easy ~70-80%
   of cases at near-100% precision. Multilingual coverage: EN templates
   (TravelPerk, Bosch UK, HelloFresh UK, N26, PepsiCo, etc.) + DE
   (Zalando "Umzugshilfe", Bosch Pflichtpraktikum) + ES (AUTO1
   relocation cluster) + a small set of language-specific anchors
   ("Bydliště" CS, "Aufenthaltserlaubnis" DE, "permis de travail" FR,
   etc. — Phase-1-vocabulary pattern).
2. **LLM fallback on the residue** — for records the keyword pass
   didn't match, run a single LLM call with the briefing's rubric +
   3-5 worked examples. Target: catch the long-tail ~20-30%.
3. **Cross-LLM validation on a sub-sample** — at deployment time, run
   the 240 already-labelled cases through the extractor and verify
   precision/recall against `sample_labelled_final.jsonl`. The labelled
   set IS the held-out validation set the extractor's calibration
   needs.

**Why this beats A or B**:

- Pure keyword (A) under-covers: corpus precision would be high but
  recall would miss the long-tail phrasings (HelloFresh paragraph, the
  AUTO1 Spanish cluster's 3-phrasing JD, the Kion Czech case).
- Pure LLM (B) over-spends: 22,500 LLM calls for ~2,250 expected hits is
  ~10× more compute than necessary. The template-driven nature of the
  signal means a keyword pass can handle half the work at ~0 cost per
  record.
- Hybrid lets keywords handle templates (cheap, precise, scalable) and
  LLM handle long-tail (expensive per call, but called on far fewer
  records).

**LLM choice for the fallback layer**: stay with the local Ollama
pattern from [Phase 3](../findings.md#16-job-role-taxonomy-and-classification)
and [Phase 4](../findings.md#17-tech-stack-vocabulary-and-extraction-calibration) —
`llama3.1:8b` with a few-shot prompt seeded from the briefing's §7
worked examples. Reasons: zero API cost, reproducible, fits the project's
[design-principles §9](../design-principles.md#9-use-llms-for-nuance-heuristics-for-clarity)
LLM-for-nuance pattern. Avoid larger models (Phase 3's `llama3.1:70b`
attempt OOM-crashed on this hardware — see [findings.md §16](../findings.md#16-job-role-taxonomy-and-classification)).

**Calibration plan when the extractor is built** (downstream issue, not
this one):

- Held-out validation set = `sample_labelled_final.jsonl` (231 rows,
  already labelled, already validated by cross-LLM pass).
- Target metrics: precision ≥85% per axis (matches Phase 2's bar);
  recall ≥60% per axis. The sparseness of positive signals means recall
  is harder to measure with confidence on a 231-row sample — wide CIs.
- If recall is low on the held-out, expand the keyword vocabulary first
  before tuning the LLM (per [design-principles §13](../design-principles.md#13-empirical-human-validated-calibration)).

---

## 8. Sponsor-registry deferral

The original issue #51's "Adjacent in-scope" section listed cross-referencing
`organization.name` against DE Blue Card / UK Skilled Worker registries
as a sister deliverable that would "sharpen what the JD-text extractor is
doing."

**Deferred to follow-up issue [#55](https://github.com/Ubeydu/imaginejobs/issues/55)** during the Phase 9 merge step,
on the reasoning that:

1. The labelled-text-only findings here are independently strong enough
   to drive the architecture decision in §7 (which is the issue's
   load-bearing deliverable).
2. The registry data is gnarlier than initial framing assumed — DE
   sponsor-registry content isn't a clean CSV, UK CSV has ~90,000 rows
   requiring fuzzy matching against ~13k corpus orgs. Realistic cost:
   1-2 days, not a few hours.
3. The "adjacent in-scope" framing in #51 itself signaled this was
   supporting evidence ("sharpens" — refines, doesn't decide), not a
   gating deliverable.

**What we DON'T lose by deferring**: the architecture decision (§7), the
template catalog (§3), the corpus-wide signal density estimates (§2),
and the rubric-gap findings (§5) all stand on JD-text evidence alone.
The registry overlay would have added validation cross-checks (e.g.,
confirming Bosch UK is NOT a Skilled-Worker sponsor for the roles they
say they won't sponsor) but those are additional confidence, not new
information.

The follow-up issue [#55](https://github.com/Ubeydu/imaginejobs/issues/55)
contains the full scope, inputs, and known gotchas for the deferred
work.

---

## 9. Out of scope / future work

Beyond the sponsor-registry deferral (§8), these items are NOT addressed
in Phase 9 and live in separate future-work issues:

- **Building the full-corpus extractor** — the architecture decision in
  §7 picks the shape; an implementation issue would build the keyword
  patterns + LLM fallback + corpus-wide run. **Recommended as a separate
  feature-development issue** once the V1 app's filter-axis design
  catches up to using these signals.
- **V2 rubric refinements** (§5) — `required_citizenship` axis,
  `security_clearance_required` axis. **Worth a small "rubric v2" issue**
  when the V1 app build needs them; otherwise can wait until V2.
- **Per-country sub-stratification refinements** — Phase 9 grouped
  Tier-4 into DE/UK/rest-bloc. A V2 reconnaissance might want to break
  rest-tier4 into smaller regions (Netherlands has a clean
  Skilled-Migrant residency permit regime; France has a different
  apply-from-abroad culture; etc.). Out of scope for V1.
- **Other Tier-4 country sponsor-registries** (Netherlands IND, Ireland
  CSEP, Sweden Migrationsverket, etc.) — V2+ work, only worth pursuing
  if V1 surfaces the need.

---

## References

- [phase9_briefing.md](phase9_briefing.md) — labelling rubric + worked
  examples (the briefing the Claude and Codex labelling sessions read).
- [pipeline/phase9_sample.py](../../pipeline/phase9_sample.py) — sampler
  script that produced `sample.jsonl`.
- [pipeline/phase9_merge.py](../../pipeline/phase9_merge.py) — merge
  script that produced `sample_labelled_final.jsonl`.
- Issue #51 — origin issue.
- Issue [#55](https://github.com/Ubeydu/imaginejobs/issues/55) —
  follow-up for sponsor-registry cross-reference.
- [findings.md §13](../findings.md#13-language-distribution-and-geo-language-regimes) —
  language regime context.
- [findings.md §17](../findings.md#17-tech-stack-vocabulary-and-extraction-calibration) —
  prior-art for hybrid-heuristic+LLM architecture.
- [design-principles §3](../design-principles.md#3-trust-the-candidates-judgment),
  [§4](../design-principles.md#4-dont-be-stricter-than-the-source),
  [§9](../design-principles.md#9-use-llms-for-nuance-heuristics-for-clarity),
  [§13](../design-principles.md#13-empirical-human-validated-calibration),
  [§15](../design-principles.md#15-held-out-validation-separated-from-calibration).
