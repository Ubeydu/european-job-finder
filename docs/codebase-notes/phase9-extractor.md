# Phase 9 extractor — navigation map

## What this covers

End-to-end shape of the candidate-utility signal pipeline that powers the V1 T19 affordances (sponsorship hide-toggle, relocation/sponsorship per-card badges, detail-page ATS heads-up) from issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57). Five new Python scripts in `pipeline/`, one wiring change in `web/app/Console/Commands/ImportImagineData.php`, one step in `bin/refresh.sh`, four DB columns.

Use this to orient before extending the keyword vocabulary, swapping the LLM model, modifying the canonical-propagation rule at import time, or touching anything else in the pipeline. Adjacent reference: [findings.md §19](../findings.md#19-residency--work-authorization--sponsorship-signal-density) (recon + extractor calibration story) and [reference/data-fields.md](../reference/data-fields.md) (the four DB columns + propagation rule per row). The model bake-off lives at [investigation/phase9_bakeoff.md](../investigation/phase9_bakeoff.md); held-out validation at [investigation/phase9_extract_validation.md](../investigation/phase9_extract_validation.md).

## Key findings

### 1. The five-script pipeline (where each piece lives)

```
pipeline/phase9_extract.py
  ↳ Pure keyword extractor. extract(text, primary_lang, url) → dict.
  ↳ 8 named template patterns (Bosch UK / HelloFresh UK / N26 / TravelPerk / Raisin / BASF Madrid / Bosch DE Pflichtpraktikum / Isar SÜG) + per-language anchors (EN / DE / ES / NL / CS).
  ↳ Empty-text / polluted disposition: writes none_stated directly + uncertainty_flag.
  ↳ Imports classify_url_host + render_with_paragraphs from phase9_sample.py (no duplication).
  ↳ Smoke test at bottom: runs against the 231-row labelled set, prints TP/FN/FP/TN per axis, exits non-zero on any FP.

pipeline/phase9_extract_llm.py
  ↳ OllamaClient wrapper. classify(text, primary_lang, url) → ClassifyResult.
  ↳ Reads OLLAMA_API_KEY, fails fast at construction if absent.
  ↳ System prompt: rubric + 8 compressed worked examples from phase9_briefing.md §7.
  ↳ Uses format='json' + temperature=0; exponential-backoff retries (2s → 4s → 8s).
  ↳ _strip_markdown_fences for Gemma-4-style ```json ... ``` wrapping.
  ↳ _repair_trailing_bracket for gpt-oss:120b's German-template ]]} bug (~0.07% of calls).
  ↳ Smoke test: --model NAME makes ONE call against Bosch UK (id 71372335).

pipeline/phase9_extract_corpus.py
  ↳ The production runner. The hot path.
  ↳ Local by default since #146 (gemma4:12b-it-qat @ localhost, keyless); --host / --model / --num-ctx / --timeout / --think override. Backend selection lives in bin/refresh.sh (§4).
  ↳ Driver: lang_phase1's per_record_lang.jsonl. Eligibility filter: phase5's dedup_canonical_id IS NULL (canonicals + singletons + skipped). Cluster members are filtered OUT here; they inherit at import time, not via LLM.
  ↳ Per-record decision tree (see §2 below).
  ↳ Append-mode JSONL + resume-by-id. _load_completed_ids() builds the skip set on startup.
  ↳ OUT_JSONL.parent.mkdir is ONE-SHOT in main(), not per-record. Don't move it back into _append_row.

pipeline/phase9_extract_validate.py
  ↳ Read-only. Compares per_record_phase9.jsonl against sample_labelled_final.jsonl.
  ↳ Runnable BOTH during and after extraction; resume-aware coverage table.
  ↳ Per-axis TP/FN/FP/VALUE_MISMATCH/TN + Wilson 95% CIs + per-stratum, per-language, per-extractor-path breakdowns.
  ↳ Calibration-leakage caveat printed in the report: keyword-path metrics are ceiling (patterns derived from labelled set); LLM-path metrics are honest held-out.

pipeline/phase9_bakeoff.py
  ↳ One-shot model-comparison tool. Ran in #57 increment 3.
  ↳ 12 hand-picked cases × N models. Same OllamaClient wrapper for both.
  ↳ Won by gpt-oss:120b-cloud (35/36 axis-decisions right); free-tier-accessible runners-up: gpt-oss:20b-cloud, gemma4:31b-cloud, nemotron-3-super:cloud.
  ↳ Treat as frozen documentation — don't edit unless re-running the bake-off.
```

### 2. Per-record decision tree in the corpus runner

```python
# In _process_one() (phase9_extract_corpus.py):

if polluted (lang_phase1.polluted == True):
    write {all axes = none_stated, ats_gate_suspected = url_host_class in ATS_GATE_HOSTS,
           extractor_path = "polluted", uncertainty_flags = ["polluted_text_cookie"]}
    return

kw = keyword_extract(text, primary_lang, url)

if kw indicates empty_description (text < 100 chars):
    write {all axes = none_stated, ats_gate_suspected = ..., extractor_path = "empty",
           uncertainty_flags = ["empty_description"]}
    return

if kw fired on at least one axis:
    # keyword has signal — trust it, skip LLM
    fill un-fired axes with none_stated, write, extractor_path = "keyword"
    return

if --skip-llm flag:
    write {all axes = none_stated, extractor_path = "keyword", flag = "llm_skipped"}
    return

result = llm_client.classify(text, primary_lang, url)

if result.data is None:
    # LLM deferred — DO NOT write a row. Resume-by-id retries it next invocation.
    return None

write {result.data, extractor_path = "llm", model = ..., latency_s = ...}
```

**Don't write deferral rows.** The resume mechanism distinguishes "processed" from "not-yet-reached" by row presence in the JSONL. Writing a row with NULL fields for a deferred record would make resume skip it forever.

### 3. Canonical → cluster-member propagation at import time

The pipeline only LLM-classifies canonicals + singletons + skipped (~17k records). Cluster members (~5k) inherit their canonical's values at import time. This propagation lives **inside** `seedListings()` in [`ImportImagineData.php`](../../web/app/Console/Commands/ImportImagineData.php), not inside the Python pipeline.

```php
// In seedListings()'s row-build loop (one ternary):
$canonicalId = $dedupRow['dedup_canonical_id'] ?? null;
$phase9Key   = $canonicalId !== null ? (int) $canonicalId : $id;
$phase9Row   = $phase9ById[$phase9Key] ?? null;          // null when extractor hasn't reached id

$rowsBuffer[] = $this->buildListingRow(
    $id, $listing, $perJob, $lang, $years, $role, $dedupRow, $phase9Row, false
);
```

`buildListingRow()` writes the 4 columns verbatim from `$phase9Row` (`?? null` for missing fields, `(bool)` coercion for `ats_gate_suspected`). Tombstone rows (deleted listings) hardcode all 4 to NULL via `buildTombstoneRow()`.

**Justification for the propagation design**: per Phase 5, cluster members share ≥85% Jaccard similarity with their canonical, and the Phase 9 signals (sponsorship language, relocation language, residency claims) are HR-template-level — essentially identical across cluster members of the same template family. Skipping the LLM on members saves ~24% of total calls without meaningful signal loss.

### 4. Backend selection + the graceful-skip chain (#146)

Since [#146](https://github.com/Ubeydu/imaginejobs/issues/146) the Phase 9 LLM layer is **local by default** — `bin/refresh.sh` runs `phase9_extract_corpus.py` against a localhost Ollama daemon (`gemma4:12b-it-qat`, keyless), and only goes cloud when you explicitly opt in. The step **skips gracefully** (never fails the chain) when its chosen backend isn't ready, and that skip is non-destructive thanks to #123. The chain:

```
bin/refresh.sh "Phase 9 ..." step (issue #146):
  PHASE9_CLOUD_MODEL set + OLLAMA_API_KEY set  → run CLOUD
                                                  (--host https://ollama.com --model $PHASE9_CLOUD_MODEL)
  PHASE9_CLOUD_MODEL set, no key               → SKIP (cloud opted-in, no key)
  else  phase9_local_ready(host, model) == 0   → run LOCAL  (the default)
                                                  (--host localhost --model gemma4:12b-it-qat --no-think)
  else  (local daemon down / model not pulled) → SKIP
  # Any SKIP is a no-op: the EXISTING JSONL is PRESERVED (#123 — Step 0 no
  # longer deletes it); it just isn't extended with new IDs this run.
        ↓
web/config/imagine_import.php:
  'phase9' lives under `optional_sources`, NOT `sources`.
  validateSources() iterates ONLY `sources`, so a missing JSONL doesn't block startup.
        ↓
ImportImagineData::seedListings():
  $phase9ById = $this->indexJsonlSlim(config('imagine_import.optional_sources.phase9'), [...]);
  indexJsonlSlim() reads the preserved JSONL; a genuinely-missing file
  (fopen returns false) still degrades gracefully to an empty array.
        ↓
buildListingRow():
  $phase9 is populated for every previously-classified id (from the preserved
  JSONL) → the four columns repopulate. Only never-classified ids land NULL
  (a first-ever run that never reached an id, or new --full-recrawl IDs the
  chosen backend wasn't available to classify).
        ↓
V1 UI (per FE-1 / v1-frontend-plan.md decision C):
  Empty-state-graceful rendering: T19 affordances render only when columns are non-null.
  NULL → affordances hidden, no broken state surfaces.
```

`phase9_local_ready()` (a `bin/refresh.sh` helper) curls the daemon's `/api/tags` and `grep -F`s the model tag — return 0 = ready, non-zero = skip. Env overrides: `PHASE9_LOCAL_MODEL` / `PHASE9_LOCAL_HOST` / `PHASE9_CLOUD_MODEL`. A stale `OLLAMA_API_KEY` alone does NOT trigger cloud — **both** the key and `PHASE9_CLOUD_MODEL` are required (Pro may be cancelled but the key can linger in the shell).

The import side is **backend-agnostic**: it reads whatever rows the JSONL contains, regardless of which model produced them. Since [#123](https://github.com/Ubeydu/imaginejobs/issues/123) preservation means prior classifications survive and repopulate; a fully-NULL outcome now requires *both* that no backend ever ran AND no preserved JSONL on disk. If you move `phase9` back into `sources` (validation-required), the chain breaks at the second layer — the import command aborts on a missing JSONL.

### 5. Resume-by-id mechanics

Two scripts implement this: `phase9_extract_corpus.py` and `phase9_bakeoff.py`. Same shape:

- Output is append-mode JSONL, one row per processed record.
- `_load_completed_ids()` (or `_load_completed_runs()` for the bake-off) reads existing rows on startup and builds a skip set.
- Main loop iterates the driver file, `if jid in completed: continue` early-exit.
- Append after each successful classification. **Never overwrite.**
- `--clean` flag wipes the output file for a fresh start.

This pattern survives Ctrl-C, network blips, quota chunks, lid-close, terminal-close, full machine reboots. Worst case: lose the partially-processed current record. **Don't write rows for deferred records** — see §2.

### 6. Cloud-variant model tag suffix

Ollama Cloud models use a `:cloud` tag suffix (e.g., `gpt-oss:120b-cloud`, `gemma4:31b-cloud`). The size-only tags (`gpt-oss:120b`, `gemma4:31b`) are local-download tags and 404 on the cloud API. The catalogue UI at `ollama.com/search?c=cloud` doesn't label this — only the per-model detail page does. Free-tier-accessibility is a separate axis from the `:cloud` tag: some `:cloud` models are Pro-only (`qwen3.5:cloud`, `deepseek-v4-flash:cloud`); the API surfaces this as a 403 with a `"this model requires a subscription"` message.

### 7. Known operational quirks (don't re-discover these)

- **Free-tier weekly cap on gpt-oss:120b is ~2,677 calls/week** (993 at 37.1%). Full corpus run = ~17k LLM calls → ~8 weeks on free, ~14h on Pro.
- **The `:cloud` suffix is mandatory** for cloud calls (see §6).
- **Gemma 4's JSON wrapping** (` ```json ... ``` `) is consistent on cloud — already handled by `_strip_markdown_fences`.
- **gpt-oss:120b emits `]]}` instead of `]}` on German Bosch Pflichtpraktikum templates** (~0.07% of calls) — already handled by `_repair_trailing_bracket`.
- **`bin/refresh.sh` PRESERVES `per_record_phase9.jsonl` by default ([#123](https://github.com/Ubeydu/imaginejobs/issues/123)).** Step 0 no longer deletes it (it was removed from the wipe list), and every refresh copies it to a dated out-of-repo backup under `../imaginejobs-backups/` before the wipe. A multi-hour run survives any refresh — keyless or Pro-cancelled — and the import repopulates the four columns from it. **To force a clean re-extract after changing extractor code** (prompt / keyword patterns), `rm pipeline/data/phase9/per_record_phase9.jsonl` by hand first, then refresh with the key set + Pro active — otherwise the append-only / skip-seen resume (§5) will only fill new IDs and leave old rows on the old code's output.
- **`phase9_extract_corpus.py` must import `ATS_GATE_HOSTS` AND `ATS_GATE_REASON` from `phase9_extract`.** Both are used inside `_process_one`'s polluted-disposition branch (lines ~212, ~219). The original `a5fdf04` commit shipped without them; the script ran fine until it hit the first polluted record (row 6 in driver order) and crashed with `NameError`. Fix shipped in [#110](https://github.com/Ubeydu/imaginejobs/issues/110). If a future refactor reshuffles the import block, keep both constants — they have no other home.
- **The per-record `phrasings` array from the JSONL is dropped at import time.** The extractor emits a `phrasings` field per row (literal text snippets the LLM/keyword pass keyed on), but [#58](https://github.com/Ubeydu/imaginejobs/issues/58) only added four DB columns (`apply_gate`, `sponsorship`, `relocation`, `ats_gate_suspected`) — no `phrasings` column. `indexJsonlSlim()` doesn't index the field; `buildListingRow()` doesn't write it. Consequence: the FE-7 detail-page "What this job description says" `<section v-if="hasPhrasings">` is dead code today and will stay dead until a future PR (a) adds a `phrasings` column or side-table, (b) extends `indexJsonlSlim()` to load it, and (c) populates the Vue prop from the controller. The data is *in* the JSONL — no re-extraction needed when that PR happens, just an import-side wiring pass.

### 8. Local-model evaluation path ([#135](https://github.com/Ubeydu/imaginejobs/issues/135) — Gemma 4 12B, the Pro-cancellation fallback)

Added when Ollama Pro was cancelled, to test whether a **local** model can replace the cloud `gpt-oss:120b` as the Phase 9 LLM layer. Verdict: local `gemma4:12b-it-qat` matched the cloud on the 231-row held-out set — recall parity on all three axes, *fewer* false positives ([findings.md §19.2](../findings.md#192-local-model-fallback-validated--gemma412b-it-qat-matches-the-cloud-135-2026-06-18)). The reusable pieces:

- **`OllamaClient` (`phase9_extract_llm.py`) is now host-agnostic.** It requires + sends `OLLAMA_API_KEY` (Bearer header) **only when the host is the cloud host** (`"ollama.com" in host`); a `localhost` host runs **keyless**. New `think` knob is passed to `.chat()` **only when set** — `think=False` suppresses Gemma's reasoning trace (~4× faster, no accuracy cost observed; avoids `num_predict` truncation on the role task), and the cloud path passes `think=None` so it stays byte-for-byte unchanged. Smoke CLI gained `--host` / `--no-think` / `--num-ctx` / `--timeout`.
- **`phase9_eval_model.py` is the held-out eval driver** (NOT a production runner). It drives the SAME hybrid over the **231 labelled IDs** (`sample_labelled_final.jsonl`), reusing `_process_one` (and `_summary`) verbatim, into a **scratch** `eval_<model-slug>.jsonl` — the production `per_record_phase9.jsonl` is never touched. Drives over all 231 regardless of dedup status (NOT the canonical filter — the labelled set is the yardstick). Defaults: `gemma4:12b-it-qat` @ `http://localhost:11434`, `think=False`, `num_ctx=16384`, `timeout=300`. Append-mode + resume-by-id.
- **`phase9_extract_validate.py` gained `--extractor` / `--report`** so it can score the scratch eval file into a candidate-specific report without clobbering the production validation report. Default args still score the production file (the cloud baseline).
- **Operational notes:** `num_ctx` does NOT drive per-call latency (cost tracks the *actual* prompt length, not the context ceiling), so 16384 — matching the cloud, no truncation — cost ~nothing over 8192. On the M2 Pro 16 GB the model sits at ~7.4 GB / 100% GPU; **quit Docker** (it ate ~7.5 GB) for green memory pressure. Full 231-row eval ≈ 29 min at ~18s/LLM-call. The Phase-3 sibling `pipeline/role_phase3_rebake.py` (role re-bake on the same `think=False` local pattern) lives outside this note's scope — see findings.md §16.
- **Wired into production ([#146](https://github.com/Ubeydu/imaginejobs/issues/146)).** `phase9_extract_corpus.py` now defaults to the local model and accepts `--host` / `--num-ctx` / `--timeout` / `--think`; `bin/refresh.sh`'s Phase 9 step runs it local + keyless by default, with cloud as an explicit `PHASE9_CLOUD_MODEL` + key opt-in. See §4 for the full selection chain.

## Files involved

- [pipeline/phase9_extract.py](../../pipeline/phase9_extract.py) — keyword extractor + smoke test
- [pipeline/phase9_extract_llm.py](../../pipeline/phase9_extract_llm.py) — Ollama client wrapper (cloud + local-host keyless; `think`/`num_ctx`/`timeout` knobs since [#135](https://github.com/Ubeydu/imaginejobs/issues/135))
- [pipeline/phase9_extract_corpus.py](../../pipeline/phase9_extract_corpus.py) — production runner (local model by default + `--host`/`--num-ctx`/`--timeout`/`--think` since [#146](https://github.com/Ubeydu/imaginejobs/issues/146))
- [pipeline/phase9_extract_validate.py](../../pipeline/phase9_extract_validate.py) — validator against labelled set (`--extractor`/`--report` since #135)
- [pipeline/phase9_eval_model.py](../../pipeline/phase9_eval_model.py) — held-out eval driver (#135); runs the hybrid over the 231 labelled IDs into a scratch JSONL via `_process_one`
- [pipeline/phase9_bakeoff.py](../../pipeline/phase9_bakeoff.py) — model comparison (frozen artifact)
- [pipeline/phase9_sample.py](../../pipeline/phase9_sample.py) — predecessor sampler; source of `classify_url_host()` + `render_with_paragraphs()`
- [pipeline/data/phase9/per_record_phase9.jsonl](../../pipeline/data/phase9/) — extractor output (gitignored)
- [pipeline/data/phase9/sample_labelled_final.jsonl](../../pipeline/data/phase9/) — 231-row hand-labelled ground truth (gitignored data)
- [web/config/imagine_import.php](../../web/config/imagine_import.php) — `phase9` under `optional_sources`
- [web/app/Console/Commands/ImportImagineData.php](../../web/app/Console/Commands/ImportImagineData.php) — `seedListings()` does the canonical-propagation lookup; `buildListingRow()` emits the 4 columns; `buildTombstoneRow()` hardcodes all 4 to NULL
- [bin/refresh.sh](../../bin/refresh.sh) — Phase 9 step between Phase 5 finalize and the tech-terms seed export (local-by-default backend selection + `phase9_local_ready` preflight since [#146](https://github.com/Ubeydu/imaginejobs/issues/146))
- [web/tests/Unit/Console/ImportPhase9RowTest.php](../../web/tests/Unit/Console/ImportPhase9RowTest.php) — 6 tests covering the four-column emission contract
