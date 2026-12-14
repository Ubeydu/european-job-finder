# Tech-stack extraction pipeline

Navigation map for how a JD's `detected_tech_stack` tags get produced, where the false-positive guards live, and the operational cycle to change them. Sister to [findings.md §17](../findings.md#17-tech-stack-vocabulary-and-extraction-calibration) (the calibration/findings register) and the [`detected_tech_stack` row in data-fields.md](../reference/data-fields.md). Read on demand when touching the tech vocabulary, the guards, or anything that consumes `listing_tech_stack`.

## The 5-stage flow

`tech_vocabulary.py` (config) → `tech_extract.py` (matcher) → `tech_phase4_extract_corpus.py` (corpus runner) → `pipeline/data/tech_phase4/per_record_tech.jsonl` (gitignored output) → `ImportImagineData::seedListingTechStack()` (loads the jsonl into the `listing_tech_stack` DB table).

- **`pipeline/tech_vocabulary.py`** — pure data, no logic: `TECH_TERMS` (canonical terms + regex patterns), `PROXIMITY_REQUIRED_BARE` (±50-guard token sets), `COMPANION_REQUIRED_TERMS` (whole-listing-guard config), `EXCLUDE_NAMES`, modality-marker tables.
- **`pipeline/tech_extract.py`** — the matcher: `extract(text, primary_lang, title)`. All filtering logic.
- **`pipeline/tech_phase4_extract_corpus.py`** — runs `extract()` over the corpus, writes the jsonl.
- **`pipeline/tech_vocabulary_smoke.py`** — the regression gate (140 cases). Run after any vocab/matcher edit.
- **`web/app/Console/Commands/ImportImagineData.php` `seedListingTechStack()`** — loads the jsonl into `listing_tech_stack` (joins term names → `tech_terms.id`; buckets `required_high`+`required_medium` → `required`).

## `extract()` pipeline order (load-bearing)

`_find_all_matches` → `_apply_proximity_filter` → `_dedupe_overlaps` → `_apply_exclude_names` → `_apply_companion_reconciliation` → modality classification.

- Proximity runs **before** dedup, so an explicit-form match (e.g. `React.js`) survives as non-bare and the shorter contained bare match is dropped/collapsed.
- Companion reconciliation runs **last** — it needs the full set of matched canonical names (the companion check) plus the job title.

## The two false-positive guard mechanisms (#119)

| Mechanism | For | Config | Rule |
|---|---|---|---|
| **±50 proximity** | promiscuous common words / tool-list-adjacent terms (Go, Vue, C, R, Combine, Harness, Glue, Vault) | `PROXIMITY_REQUIRED_BARE` (vocabulary) + `BARE_PATTERN_INDICES` (extract) | a bare match survives only if a companion token is within ±50 chars (case-insensitive) |
| **whole-listing companion + title-bypass** | role-name / common-word terms (React, Spring, iOS, Compose, Chef, Tempo) | `COMPANION_REQUIRED_TERMS` (vocabulary) | keep iff a companion tech term is tagged on the listing, OR the term is in the job **title**, OR an explicit spelling appears (React.js) |

**Which to use:** if the FP sense (verb/metaphor) *co-occurs* with the companions in the same JD but the real platform sits inside a tool list → ±50. If the term is the job's *role-name* and the stack is described paragraphs away → whole-listing. Full reasoning in findings.md §17 "#119".

**Coupling gotcha (easy to miss, fails silently):** adding a `PROXIMITY_REQUIRED_BARE` term in `tech_vocabulary.py` **requires** a matching entry in `BARE_PATTERN_INDICES` in `tech_extract.py` (which pattern index is the "bare" form). Without it the match is never flagged `is_bare`, so `_apply_proximity_filter` skips the term and the guard does nothing.

## Re-extract → re-import cycle (to apply a vocabulary change)

```bash
cd pipeline
rm -f data/tech_phase4/per_record_tech.jsonl   # extractor is APPEND-ONLY / skip-seen — must clear first
source venv/bin/activate
python -u tech_phase4_extract_corpus.py        # ~7 min over 28,706 records; needs the venv (render_text)
cd ../web && php artisan imagine:import         # ~25 s bulk-load — NOT the ~20-min bin/refresh.sh figure
```

- Extractor inputs: `pipeline/data/lang_phase1/per_record_lang.jsonl` + `research/filtered_crawl/per_job/<id>.json`.
- `imagine:import` rebuilds the whole DB but is fast; it changes `listing_tech_stack` content, never `tech_terms` (the term list is stable across vocab-guard edits).
- **Smoke first:** `python3 pipeline/tech_vocabulary_smoke.py` runs `extract()` end-to-end, so it validates vocab + matcher changes without the 7-min corpus run.

## Verifying a change

- **UI lens:** the candidate include filter (`QueryBuilder::clauseTechInclude`, `modality='required'`) surfaces "jobs tagged with term X" — the direct view of the data you changed. The include filter *logic* is literal; #119 changed only the tag *data*.
- **Audit BOTH directions:** the *kept* set (precision — are the survivors real?) AND the *drop* set (recall — did real jobs get dropped?). The #119 Harness bug was a kept-set precision miss that drop-set-only auditing didn't catch.
- **Counts differ by scope:** the jsonl spans all 28,706 `lang_phase1` records (all modalities); the active-corpus required count (`is_canonical=1 AND is_deleted=0 AND is_polluted=0 AND modality='required'`) is the ~13.3k subset the UI shows. Don't compare jsonl totals to active counts directly.
- **DB-text caveat:** the DB `description_text` mirrors but can diverge from the extractor's fresh per-job HTML render; tag-based checks (using extracted tags) are more faithful than regex-scanning `description_text`.

## Files involved
- `pipeline/tech_vocabulary.py` — term/pattern + guard-config constants
- `pipeline/tech_extract.py` — the matcher (`extract()`, the filter steps, `BARE_PATTERN_INDICES`)
- `pipeline/tech_phase4_extract_corpus.py` — corpus runner → jsonl
- `pipeline/tech_vocabulary_smoke.py` — regression gate (140 cases)
- `web/app/Console/Commands/ImportImagineData.php` — `seedListingTechStack()` (jsonl → `listing_tech_stack`)
- `web/app/Imagine/Search/QueryBuilder.php` — `clauseTechInclude` / `clauseTechExclude` (consume the tags)
