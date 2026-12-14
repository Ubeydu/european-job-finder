# Phase 6 — Composite scorer calibration briefing

> **Status**: hand-curated. Increment 4 of [issue #85](https://github.com/Ubeydu/imaginejobs/issues/85).
>
> **Sister docs**: [findings.md §22](../findings.md#22-composite-scorer-calibration) (forward-reference — will be authored at issue close); [search-architecture.md §5–§6](../search-architecture.md); [design-principles.md §13 + §15](../design-principles.md).

This briefing is the input to a fresh-chat labelling session. It tells the labeller WHAT they are looking at, HOW to label, and WHY each stratum was chosen. It is self-contained — read it once, then label without re-deriving anything.

---

## 1. What we are calibrating

The V1 search engine ranks listings via a **composite scorer** that weights eight signals into one float per row (see [search-architecture.md §5](../search-architecture.md)). The signals' shapes were locked in [issue #29](https://github.com/Ubeydu/imaginejobs/issues/29); the **weight vector** was always provisional — placeholders carried through V1 launch, with empirical calibration deferred to a post-#30 "Phase 6" pass. This is that pass.

Two **defects** were fixed before calibration began (Increment 2 of #85):

1. **Recency input switched from `created_at` to `description_last_updated_at`** — captures both employer edits and Getro pipeline touches; honest signal for evergreen listings.
2. **Freetext normalization inversion fixed** — `1/(1+|raw|)` was rewarding *weaker* BM25 matches; now `1 - 1/(1+|raw|)` rewards stronger.

A third architectural change shipped alongside the defect fixes:

3. **Recency decay window made dynamic** — derived per-request from the corpus age distribution at percentile N (default 50, calibratable).

The scorer is now correct in shape. Phase 6 calibrates the *weight vector and the percentile choice* against a labelled query set.

---

## 2. Methodology

Mirrors the Phase 1–5 / Phase 9 pattern (design-principles §13 + §15):

1. **Assemble a stratified calibration set** — 40 queries across 8 strata (this briefing).
2. **Hand-label the ideal top-10** for each query (Increment 5).
3. **Draw a separate held-out set** — 30 queries, different strata mix, **never viewed during tuning** (Increment 6).
4. **Tune** the weight vector + percentile against the calibration set (Increment 8).
5. **Measure** on the held-out set, exactly once (Increment 9).

The calibration set and the held-out set are non-overlapping by construction. Re-measuring against the held-out set after tuning IS calibration-set leakage on the held-out set — if recall is needed, draw a fresh acceptance sample (per design-principles §15).

---

## 3. Strata for the calibration set (n = 40)

8 strata × 5 queries each.

### A — Exact title (5 queries)

**What**: a real listing's title, taken verbatim.

**Mechanically right answer**: the listing whose title matches **must** rank #1. This is the named must-pass from [issue #85](https://github.com/Ubeydu/imaginejobs/issues/85) generalised — `Strategic Technology Lead` is one such query.

**Why include**: lower bound for "the scorer must not be embarrassingly wrong." If an exact-title query doesn't put the matching listing in the top few results, the scorer has a real defect.

**Source**: random sample of 5 active-canonical listing titles, biased toward distinctive titles (not generic `Sales Representative` clones) AND restricted to `primary_language = 'en'` listings. The English bias is intentional: the default candidate language profile is `['en']` ([defaults-rationale.md](../defaults-rationale.md) `default_filters.languages`), so a German title drawn at random would get Layer-1-filtered out and return 0 results. Multilingual coverage of the calibration set is provided by strata G + H which set `languages` explicitly.

### B — Partial title keywords (5 queries)

**What**: a 2–3 word sub-phrase drawn from a real listing's title (e.g. title `Senior Backend Engineer (m/f/d)` → query `Senior Backend Engineer`).

**Mechanically right answer**: the source listing should appear in the top results — not necessarily #1, since other listings may share the sub-phrase.

**Why include**: simulates the realistic candidate pattern of typing what they remember from a job posting.

**Source**: 5 active-canonical listing titles. The sampler picks a contiguous 2–3 word substring per chosen title.

### C — Tech tokens (5 queries)

**What**: a single tech term (e.g. `python`, `react`, `sap`, `aws`, `kubernetes`).

**Right answer (ideal top-10)**: listings whose title/description prominently features the tech, ranked by relevance.

**Why include**: exercises the FTS5 free-text path on terms drawn from a known tech vocabulary. Bias toward terms that have meaningful corpus presence per [investigation/tech_phase4_discovery.md](tech_phase4_discovery.md).

**Source**: 5 terms from a hand-curated subset of `pipeline/tech_vocabulary.py`. Mix of programming languages, frameworks, cloud platforms, and enterprise software.

### D — Role / occupation (5 queries)

**What**: a common Anglo-style role name (e.g. `Sales Manager`, `Backend Engineer`, `Delivery Driver`, `Marketing Specialist`, `Data Scientist`).

**Right answer**: listings for that role across orgs and countries.

**Why include**: exercises the multilingual title-fuzzy-match behaviour. A `Sales Manager` query should surface German `Vertriebsmanager` listings via the language filter or via description matches.

**Source**: hand-curated list of 5 role names that have meaningful corpus presence per [reference/job-taxonomy.md](../reference/job-taxonomy.md).

### E — Free-text + country filter (5 queries)

**What**: a free-text query (drawn from C or D) **plus** `countries=["Germany"]` (or similar). One filter clause; no other narrowing.

**Right answer**: relevant listings restricted to that country, ranked by free-text relevance + recency + canonical preference.

**Why include**: exercises the most common filter combo (country narrowing + free-text query).

**Source**: sampler combines stratum C/D queries with a curated rotation of countries (Germany, Spain, France, Netherlands, UK).

### F — Free-text + role filter (5 queries)

**What**: a free-text query **plus** `roles_top_level=[N]` (a single top-level role category).

**Right answer**: free-text-relevant listings restricted to the role. Exercises `role_match` grading by `role_confidence`:
- `confidence=high` rows score 1.0
- `confidence=low` rows score 0.6
- NULL rows score 0.3

**Why include**: only filter that exercises `role_match` differentially. Without this stratum, the role component is a uniform 1.0 for all rows.

**Source**: sampler picks 5 role categories with meaningful corpus coverage and pairs each with a free-text query.

### G — Free-text + language filter (5 queries)

**What**: a free-text query **plus** `languages=[en, de]` or `languages=[en]`.

**Right answer**: listings whose `requires_languages ⊆ candidate.speaks`, ranked by free-text relevance.

**Why include**: exercises the set-subset language filter (Layer 1) interaction with the free-text component.

**Source**: sampler picks 5 free-text queries and rotates among 2–3 language sets.

### H — Filter-only (no free-text, 5 queries)

**What**: structured filters only — no `query` field.

**Right answer**: relevant listings in the filtered slice, ranked by recency + description_quality + cluster_canonical_bonus (the *only* signals that can differentiate when no query is typed).

**Why include**: tests the no-query path. The most common candidate state on first-visit is "I have not typed anything yet" — this stratum is the dominant browsing experience.

**Source**: sampler curates 5 distinct filter combinations (e.g. `country=Germany`; `country=Spain + role=Software`; `seniority=mid_senior + work_mode=remote`; etc.).

---

## 4. Labelling rubric

For each query, the labeller is shown the top-50 listings as the scorer currently ranks them. The task is to mark the **ideal top-10** — listings that, given the query and filters, *should* be at the top.

### Step 1 — Mark "relevant"

For each of the top-50 candidates, decide: does this listing belong in the ideal top-10? If yes, mark it as relevant.

A listing is **relevant** if the candidate looking for the query would feel "yes, this is what I wanted" upon seeing it.

A listing is **not relevant** if the candidate would mentally scroll past it (wrong country, wrong role, stale, irrelevant tech, etc.).

### Step 2 — Order the relevant set

Among the relevant listings, pick the top-10 in order. If fewer than 10 are relevant, the list is shorter (e.g. 7 entries).

The order expresses the labeller's judgement on which of the relevant listings is *most* worth the candidate's attention.

### Practical heuristics (not rules)

- **Exact title matches always rank top-1.** For stratum A.
- **Recency matters as a tiebreaker, not a primary signal.** A 4-year-old listing that's a perfect match outranks a fresh-but-tangential listing.
- **Trust the filter constraints.** If `roles_top_level=[Software]` is set, every candidate the labeller sees has already been filtered to software roles — don't penalize a row for being software.
- **For filter-only (stratum H), recency dominates the ideal ranking.** Without free-text, the candidate is essentially asking "what's fresh in this slice?" — newer listings should rank above stale ones.

### Edge cases

- **Bertelsmann-stub / cookie-policy text records** ([findings.md §9](../findings.md#9-data-quality-issues)): mark NOT relevant. Their JD content is degenerate.
- **Multi-country chip mismatch** ([findings.md §20.10](../findings.md#2010-multi-country-location-chip--hint-only-mitigation-79)): if a listing legitimately matches but the displayed country chip looks off, still mark relevant. The chip is a UI hint; the job itself fits.
- **Evergreen / "always hiring" listings** (e.g. Sharpist Coach, KONUX Talent Pool): mark relevant *if* the query matches, with a slight preference to fresher actually-touched listings.

---

## 5. Output schema

Each labelled query is one JSON object per line in `pipeline/data/scorer_phase6/calibration.jsonl`:

```json
{
  "id": "stratumA_q01",
  "stratum": "A",
  "query": "Strategic Technology Lead",
  "filters": {},
  "ideal_top_10": [77693833, 12345, 67890, ...],
  "notes": "exact-title test; must be top-1"
}
```

Field rules:

- `id` — stratum label + sequence (`stratumA_q01`, `stratumE_q03`, …). Set by the sampler; preserved in the labelled file.
- `stratum` — `A` through `H`.
- `query` — the free-text query (null for stratum H).
- `filters` — object matching `FilterState`'s public fields (e.g. `{"countries": ["Germany"]}`). Empty object for free-text-only strata.
- `ideal_top_10` — array of listing IDs, ordered (most-relevant first), length ≤ 10. If fewer than 10 relevant listings exist, shorter is correct.
- `notes` — optional free-text. Labeller's reasoning, edge cases noted, anything that would help future-review.

---

## 6. Worked examples

### Example 1 — Stratum A (exact title)

```json
{
  "id": "stratumA_q01",
  "stratum": "A",
  "query": "Strategic Technology Lead",
  "filters": {},
  "ideal_top_10": [77693833],
  "notes": "Adidas listing with this exact title; must be top-1. No other relevant titles in top-50."
}
```

### Example 2 — Stratum C (tech token)

```json
{
  "id": "stratumC_q03",
  "stratum": "C",
  "query": "python",
  "filters": {},
  "ideal_top_10": [47352161, 47122760, 41868273, 36432802, 41526870],
  "notes": "5 listings have Python prominently in title or description. Rest of top-50 are weak matches (Python mentioned in tangential context: 'Python script for testing', etc.). Cut off at 5."
}
```

### Example 3 — Stratum F (free-text + role filter)

```json
{
  "id": "stratumF_q02",
  "stratum": "F",
  "query": "engineer",
  "filters": {"roles_top_level": [1]},
  "ideal_top_10": [<10 listing ids>],
  "notes": "All 50 candidates are already in Software & Data Engineering (Layer 1 filter). Top-10 picked on freetext relevance + recency. High-confidence-role-tagged listings preferred over low-confidence on ties."
}
```

### Example 4 — Stratum H (filter-only)

```json
{
  "id": "stratumH_q03",
  "stratum": "H",
  "query": null,
  "filters": {"countries": ["Germany"], "seniority": ["mid_senior"]},
  "ideal_top_10": [<10 listing ids>],
  "notes": "No free-text → ranking is essentially recency-first. Top-10 are the freshest mid-senior listings in Germany. Cookie-policy Nagel record at rank 14 excluded (degenerate content)."
}
```

---

## 7. How to produce the candidate top-50 for labelling

1. Run the sampler to produce the unlabeled queries file:

   ```bash
   # run from the repository root
   python3 pipeline/scorer_phase6_sample.py \
       --output pipeline/data/scorer_phase6/queries_calibration.jsonl \
       --seed 42
   ```

2. Run the bench command to produce top-50 per query:

   ```bash
   cd web
   php artisan imagine:scorer-bench \
       ../pipeline/data/scorer_phase6/queries_calibration.jsonl \
       ../pipeline/data/scorer_phase6/bench_calibration_baseline.jsonl \
       --top=50
   ```

3. The labeller reviews `bench_calibration_baseline.jsonl` (50 rows per query, with full `score_breakdown`) and writes labelled output to `pipeline/data/scorer_phase6/calibration.jsonl`.

For convenience, a helper script can render the bench output as labellable markdown (one section per query). Increment 5 adds it.

---

## 8. Provenance

- Briefing: hand-curated 2026-05-20 as Increment 4 of [issue #85](https://github.com/Ubeydu/imaginejobs/issues/85).
- Sampler: `pipeline/scorer_phase6_sample.py` — stdlib + sqlite3 only; deterministic per `--seed`.
- Labels (calibration): `pipeline/data/scorer_phase6/calibration.jsonl` (Increment 5).
- Labels (held-out): `pipeline/data/scorer_phase6/holdout.jsonl` (Increment 6).
