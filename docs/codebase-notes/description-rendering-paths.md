# Description rendering paths (HTML → text/signals)

## What This Covers

Where a listing's scraped `description` HTML gets turned into text and derived signals — and the load-bearing fact that there is **no single chokepoint**: display/FTS are rendered in PHP, while every derived signal is rendered independently in Python. Read this before touching anything that cleans, strips, or re-extracts from description text.

## Key Findings

### Two independent render layers, no shared chokepoint

The raw per-job `description` HTML is rendered by **two separate stacks** that never share code:

- **PHP — display + FTS.** `ImportImagineData::renderHtmlText()` (`strip_tags` + entity-decode + whitespace-collapse) builds `description_html` (→ FE-7 detail page, after `HtmlSanitizer`) and `description_text` (→ FTS5 index + result-card preview + scorer). Both `buildListingRow` and `buildTombstoneRow` read `$perJob['description']`.
- **Python — derived signals.** `pipeline/lang_detect.render_text()` is the *shared* Python renderer, imported by the **lang (Phase 1)**, **years (Phase 2)**, and **tech (Phase 4)** extractors. **Phase 9** uses its own `render_with_paragraphs` (from `phase9_sample`); **Phase 5 dedup** has its own `render()` in `dedup_phase5_hash.py`. **Role (Phase 3) is title-only** — it never reads the description.

### Consequence: cleaning descriptions requires fixing BOTH layers

A transform applied in only one layer does not reach the other. A **PHP-only** transform cleans `description_html` / `description_text` (display + search) but **not** the Python-computed columns: `primary_language`, `extracted_years_*`, `detected_tech_stack`, and the Phase-9 `apply_gate` / `sponsorship` / `relocation` / `ats_gate_suspected`. Those recompute from the **raw** per-job JSON on every refresh, so the PHP fix never "heals" them.

### The per-job JSON is the durable source; the DB is rebuilt from it

`research/filtered_per_job.py` dumps `__NEXT_DATA__.currentJob` verbatim → `research/filtered_crawl/per_job/{id}.json`. Both stacks read that raw file; **neither rewrites it**. So a one-layer transform stays one-layer across re-imports and phase re-runs — there is no convergence point downstream.

### #89 `ChromeStripper` lives in the PHP layer only

`App\Imagine\Description\ChromeStripper` (slice-before-first-`<h2>` for iCIMS records) is wired into the two `ImportImagineData` build methods — PHP only. That is exactly why the Phase-9 `relocation = not_provided` artifact on ~9 iCIMS records (driven by the template's "Relocation: No" line) **persists**: Phase 9 reads the raw, still-chrome-laden per-job JSON. Fixing it would require porting the same slice into `pipeline/phase9_extract_corpus.py` + re-running Phase 9 on those ids. See [findings.md §21.3](../findings.md#213-description_html-icims-template-chrome--resolved-89).

## Files Involved

- `web/app/Console/Commands/ImportImagineData.php` — `renderHtmlText()` (PHP render); `buildListingRow` / `buildTombstoneRow` read `$perJob['description']` and apply `ChromeStripper`
- `web/app/Imagine/Description/ChromeStripper.php` — #89 iCIMS strip (PHP layer only)
- `web/app/Imagine/Description/HtmlSanitizer.php` — display-time allow-list sanitize (removes `<code id="branding-data">` blobs etc. — handles the §11 pollution at render time)
- `pipeline/lang_detect.py` — `render_text()`, the shared Python renderer (lang / years / tech import it)
- `pipeline/phase9_extract_corpus.py` — Phase 9 reads `description` via `render_with_paragraphs` (its own path)
- `pipeline/dedup_phase5_hash.py` — dedup's own `render()`
- `research/filtered_per_job.py` — produces the raw per-job JSON both stacks consume
