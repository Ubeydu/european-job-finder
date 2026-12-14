---
issue: 135
title: "Evaluate gemma4:12b as local-LLM upgrade — Phase 3 role re-bake-off candidate + Phase 9 fallback if Pro cancelled"
validated-against: d3749cc
date: 2026-06-18
status: groomed
---

# #135 — Evaluate gemma4:12b as local-LLM upgrade (Phase 9 fallback + Phase 3 rider)

## Problem

Imagine Jobs runs a local AI model in two pipeline stages. **Phase 9** reads each job description and tags three soft signals — sponsorship, relocation, apply-time residency gate (plus a URL-derived `ats_gate_suspected`) — which drive the V1 T19 badges and the "hide jobs that refuse sponsorship" toggle. **Phase 3** reads each title and assigns a job-function category (the `role_category` soft tag). Today Phase 9 runs on a **cloud** model (`gpt-oss:120b-cloud`) that needs an Ollama **Pro** subscription; Phase 3 runs on a **local** model (`llama3.1:8b`) that is the pipeline's weakest link (~26% leaf / ~44% top-level on the 50-case acceptance set, findings.md §16).

**Why it's live now:** the user **cancelled Ollama Pro** (auto-renewed 2026-06-21; the issue's latest comment: *"I cancelled my pro subs on ollama a few days ago, now this test became essential"*). Pro's only role in this project was Phase 9 cloud extraction. So the primary question is **Slot 2**: can Google's **Gemma 4 12B** — pitched for 16 GB laptops — run Phase 9 *locally* well enough to keep Pro cancelled permanently? Future `--full-recrawl`s add new jobs that need Phase-9 classification; without a working local fallback, those new jobs land with NULL Phase-9 columns (soft degradation per #123 — badges silently absent on new postings, not a breakage). **Slot 1 (the Phase 3 role re-bake-off)** rides along — once the model is pulled, testing whether 12B beats `llama3.1:8b`'s 26% is ~50 cheap calls — but it **gates nothing**.

**Arc:** this is the local-LLM-independence milestone. It closes the "role-LLM full-corpus pass / local-fallback" open design decision flagged in [maintenance.md Tier 2](../maintenance.md). If Slot 2 passes, `pipeline/phase9_extract_corpus.py` can point at localhost for all future refreshes.

## Findings

All file:line references validated against `d3749cc`.

### Environment (verified in-session, 2026-06-18)

- **Ollama installed** (v0.21.2, daemon up). Local models present: `llama3.1:8b` (current Phase 3 model, ~13.6s/call on this M2 Pro per `acceptance_50/results.jsonl` wall times) and `llama3.1:70b` (42 GB — the findings.md §16 OOM-freeze model). **`gemma4:12b` / `gemma4:12b-it-qat` is NOT installed** — needs a ~7.6 GB pull (issue cites ollama.com/library/gemma4).
- **`OLLAMA_API_KEY` is still set in the env** even though Pro was cancelled. Consequence: the *cloud* `gpt-oss:120b-cloud` reverts to free-tier (weekly-capped, not 403 — it was free-tier-accessible-but-capped per findings.md §19.1); the *local* eval path must NOT require or send the key.
- **All 231 held-out per-job JSONs are on disk** (231/231) → the eval runs **fully offline**. Confirms the issue's "no #134 dependency" — VERIFIED.

### Held-out data + the load-bearing sparsity gotcha

- `pipeline/data/phase9/sample_labelled_final.jsonl` — 231 rows, gold `apply_gate`/`sponsorship`/`relocation` + `stratum`. **Positive labels are SPARSE: apply_gate 4, sponsorship 7, relocation 19 (of 231).** The cloud baseline's "100% recall across all three axes" (findings.md §19.1) is over those tiny denominators — one missed `relocation` = 94.7%, one missed `sponsorship` = 85.7%, one missed `apply_gate` = 75%. **Any recall comparison must read the validator's per-path breakdown, not just the headline** — the deterministic keyword pass (model-independent) catches the templated positives, so the LLM's true contribution is only the LLM-path positives.
- `pipeline/data/phase9/per_record_phase9.jsonl` — **22,400 rows** (Jun 11, from the #134 recrawl), all LLM-path from `gpt-oss:120b-cloud` (20,736 llm / 917 keyword / 528 polluted / 219 empty). **This is the preserved #123/#134 production asset — the eval must NOT overwrite it.**
- `pipeline/data/role_phase3/acceptance_50/` — `results.jsonl` (50 `llama3.1:8b` classifications, the current baseline), `worksheet.md` + `labels.jsonl` (existing hand-labels). The Gemma re-bake reuses these labels.

### Plumbing — the two slots invoke models DIFFERENTLY

- **Slot 1 (Phase 3) is already local.** `pipeline/role_phase3_signal_compare.py:44-45` — `OLLAMA_URL = "http://localhost:11434/api/generate"`, `OLLAMA_MODEL = "llama3.1:8b"` (hardcoded), called via raw `urllib` with `options={temperature:0.1, num_predict:200, num_ctx:8192, seed}`. `pipeline/role_phase3_acceptance_50.py:32-39` imports `OLLAMA_MODEL`, `PROMPT_TEMPLATE`, `_ollama_classify`, etc. from `signal_compare`. To eval Gemma: parameterize the model name + write to a model-specific results path. The Gemma markdown-fence quirk is already tolerated — `_parse_response` (`signal_compare.py:200-216`) regex-extracts the first `{...}` object regardless of surrounding fences.
- **Slot 2 (Phase 9) is cloud-only.** `pipeline/phase9_extract_llm.py` `OllamaClient.__init__` (lines 272-302): `DEFAULT_HOST = "https://ollama.com"` (line 164), **hard-exits via `sys.exit(1)` if `OLLAMA_API_KEY` is empty** (lines 286-295), and injects `headers={"Authorization": f"Bearer {key}"}` (line 300). The `.chat(format="json", options={temperature, num_ctx})` call (lines 374-385) works identically for a local model — only the host + auth differ. `DEFAULT_NUM_CTX = 16384` (line 166) is significant RAM for a local 12B; a knob to tune at the RAM gate. The Gemma fence quirk is handled by `_strip_markdown_fences` (lines 115-127).
- **The hybrid decision tree is reusable.** `phase9_extract_corpus.py::_process_one` (lines 187-295) takes `(jid, primary_lang, polluted, llm_client)` and returns a row dict **without writing** (the caller's `_append_row` writes). So a new eval driver can import `_process_one`, drive it over the 231 labelled IDs with a local `OllamaClient`, and write to a scratch file — zero decision-tree duplication, production file untouched.
- **The validator hardcodes its paths.** `phase9_extract_validate.py` — `EXTRACTOR_PATH` (line 56) and `REPORT_PATH` (line 58) are module constants; `_classify` (lines 85-95) already does TP/FN/FP/VALUE_MISMATCH/TN per axis with Wilson CIs + per-path breakdown. Adding `--extractor`/`--report` args lets it score the scratch eval file into a scratch report.

### Hypothesis verdicts (per the issue's "Hypothesis (unverified)" section)

- **Slot 1 ("a 12B with near-26B reasoning might lift the 26% leaf accuracy"):** UNTESTABLE at groom time (model not pulled) but the harness is fully wired and cheap (~50 calls against existing labels). Remains a hypothesis; the eval makes it a ~15-min test.
- **Slot 2 ("local 12B presumably weaker than the 31B Gemma that lost the Phase 9 bake-off"):** *Capability*-weaker is likely true (12B < `gemma4:31b-cloud` which scored 33/36 vs gpt-oss's 35/36 in phase9_bakeoff.md). But the success bar is **recall on sparse positives**, not raw capability — exactly the soft-signal framing the priority comment invokes — so the *operational* question is genuinely open and is the whole point of the eval.
- **"No #134 dependency":** VERIFIED (231/231 per-job JSONs on disk; offline).
- **"Markdown-fence quirk handled":** VERIFIED both paths (Phase 9 `_strip_markdown_fences`; Phase 3 `_parse_response` regex).

## Decisions

| # | Question | Decision | Rationale | Date |
|---|---|---|---|---|
| D1 | Slot scope / sequencing | **Both slots; Slot 2 (Phase 9 local fallback) gating, Slot 1 (Phase 3 re-bake) rider.** Run Slot 2 first, then Slot 1 in the same session (model already pulled). | Settled in the issue's 2026-06-10 priority comment; re-confirmed by investigation (both cheaply runnable once pulled). Not reopened. | 2026-06-18 |
| D2 | `gemma4:12b` vs `gemma4:12b-it-qat` | **`-it-qat` only.** Escalate to also pulling the non-QAT build *only if* `-it-qat` lands borderline. | QAT is the variant the announcement pitched for 16 GB laptops (same-quality claim, lower memory, faster); one pull, least RAM pressure. The eval is a pass/fail gate, not a variant beauty contest; the non-QAT build is heavier, so if `-it-qat` fails the RAM gate the plain build fails worse. | 2026-06-18 (user) |
| D5 | Slot 2 "pass" bar (given sparse positives) | **Tolerant soft-signal bar.** PASS if local Gemma's per-axis recall is within a small tolerance of the cloud baseline (≥ ~90% / at most 1–2 missed positives across the sparse axes); precision secondary. | Phase 9 is soft signal — it drives optional badges and never hides a job (findings.md §19). The right question is "good enough for the portfolio/demo without Pro", not "matches the paid 120B exactly." The report still surfaces strict-parity numbers so the user can see what was given up. | 2026-06-18 (user) |
| §15 | Does Slot 1 need a fresh acceptance sample? | **No — reuse the existing 50-case set with the FROZEN A2 prompt.** Draw a fresh sample only if the prompt is later tuned for Gemma. | The A2 prompt was tuned on the separate 30-case *calibration* set; the 50-case *acceptance* set is an untouched held-out yardstick. Comparing two models on a fixed held-out set with an unchanged prompt is methodologically clean (design-principles §15). Tuning the prompt against the 50-case results *would* leak — at which point a fresh sample is required. | 2026-06-18 |
| D4 | Full-corpus Phase 3 role re-run threshold | **Deferred until the eval produces a lift number.** Role is a soft signal, so the bar for a multi-hour full-corpus re-run + re-import is high. | Premature to settle before knowing the lift. Recorded as an open question, not a blocker. | 2026-06-18 |

## Implementation plan

Staged empirical protocol. **Gate 0 is the first hard gate** (the freeze history makes RAM the make-or-break). Each increment is independently verifiable. Most runs are user-executed (model pull + local inference are heavy/state-changing); the agent makes the code edits and interprets output. Per the issue: **no production switch (Increment 5b) without Slot 2 clearing the D5 bar.**

**Increment 0 — Gate 0: pull + RAM/throughput probe (FIRST GATE).**
- Confirm the exact current tag at ollama.com/library/gemma4, then `ollama pull gemma4:12b-it-qat` (~7.6 GB).
- Run one representative classification via `ollama run` (or the Increment-1 smoke) on a long-ish JD while the machine is in normal use; watch RAM + swap in Activity Monitor and note tokens/sec.
- Decide a safe `num_ctx` for the local runs — probe 8192 vs the Phase-9 default 16384; descriptions can be long but prompt+JD rarely needs full 16k.
- **Stop-rule:** if it swaps/freezes like the `llama3.1:70b` episode, halt — drop `num_ctx`, or declare the RAM gate failed (the eval's honest answer becomes "12B doesn't run usably on this 16 GB machine").
- Verifiable: model pulls; one classification returns parseable JSON; no swap-death.

**Increment 1 — Slot 2 plumbing: local-host support in `OllamaClient`.**
- `phase9_extract_llm.py`: let `OllamaClient` target a local host. When the host is local (or an explicit `--local` / key-optional path), skip the `OLLAMA_API_KEY` fail-fast and omit the `Authorization` header. **Leave the cloud path (default host + key-required + Bearer) byte-unchanged.**
- Add `--host` to the smoke CLI (`_smoke_main`). Smoke: `python3 pipeline/phase9_extract_llm.py --model gemma4:12b-it-qat --host http://localhost:11434` → one local call on Bosch UK id 71372335, expect `sponsorship=no_sponsorship_stated`.
- Verifiable: smoke prints PASS with a local model, no key needed; cloud smoke still works unchanged.

**Increment 2 — Slot 2 eval driver (new script, scratch output).**
- New `pipeline/phase9_eval_model.py`: read the 231 IDs from `sample_labelled_final.jsonl`; index `primary_lang`+`polluted` from `lang_phase1/per_record_lang.jsonl`; for each id call the imported `_process_one(jid, primary_lang, polluted, llm_client)` with a **local** `OllamaClient`; write rows to a scratch JSONL `pipeline/data/phase9/eval_gemma4_12b_it_qat.jsonl`. Drive over the 231 labelled IDs **directly** (NOT the canonical filter — the held-out set may include cluster members). Mirror the resume-by-id + append pattern so a crash mid-run is survivable.
- Verifiable: produces a 231-row scratch JSONL; `git status`/file mtime confirms `per_record_phase9.jsonl` untouched.

**Increment 3 — Slot 2 validation + cloud-vs-local comparison.**
- Add `--extractor <path>` + `--report <path>` to `phase9_extract_validate.py` (defaults = current constants).
- Run it twice on the SAME 231 records: once against the production cloud file (baseline) and once against the scratch Gemma file → two reports. Diff per-axis recall AND the **per-path breakdown** (keyword vs llm).
- Apply the **D5 tolerant bar**. Record PASS / BORDERLINE / FAIL with the exact missed-positive list and which path each miss took.
- Verifiable: scratch report exists; documented call with per-axis recall + per-path numbers.

**Increment 4 — Slot 1 (rider): Phase 3 role re-bake-off.**
- Parameterize the Phase-3 model: add an env-var / CLI override for `OLLAMA_MODEL` in `role_phase3_signal_compare.py` (consumed transitively by `role_phase3_acceptance_50.py`), and write the acceptance run to a model-specific path (`acceptance_50/results_gemma4_12b_it_qat.jsonl`) so the `llama3.1:8b` baseline isn't clobbered.
- Re-run the 50-case acceptance (`title_only`, FROZEN A2 prompt) with `gemma4:12b-it-qat`.
- Score against the EXISTING `worksheet.md` labels: add `--results <path>`/`--report <path>` to `role_phase3_acceptance_score.py` (or a thin wrapper) → leaf/top-level precision for Gemma vs the `llama3.1:8b` 26%/44% baseline and the 80%/60% bars.
- Verifiable: a Gemma acceptance report with leaf/top-level precision next to the llama baseline.

**Increment 5 — Decision + docs (+ conditional production switch).**
- **5a (always):** write up the verdict. Update findings.md §19.1 (Phase 9 local-fallback result) and §16 (Phase 3 Gemma re-bake), maintenance.md Tier 2a/2b (local fallback now exists/chosen), and codebase-notes/phase9-extractor.md (the local-host path) if shipped. `docs:` commits. Feed the Slot-1 number into the D4 full-corpus-rerun decision.
- **5b (only if Slot 2 PASSES the D5 bar):** wire the production switch — point `phase9_extract_corpus.py` at the local model for future refreshes (a `--local` flag or a `DEFAULT_MODEL` + host change; precise shape decided at implementation time). This is the "production switch" the issue gates on a passing validation.
- Verifiable: docs updated; decision comment on #135; (if 5b) a refresh dry-run uses the local model.

## Key files

- pipeline/phase9_extract_llm.py
- pipeline/phase9_extract_corpus.py
- pipeline/phase9_extract_validate.py
- pipeline/phase9_extract.py
- pipeline/phase9_sample.py
- pipeline/role_phase3_signal_compare.py
- pipeline/role_phase3_acceptance_50.py
- pipeline/role_phase3_acceptance_score.py
- pipeline/requirements.txt
- bin/refresh.sh
- docs/findings.md
- docs/maintenance.md
- docs/codebase-notes/phase9-extractor.md

(New file to be created: `pipeline/phase9_eval_model.py`. Gitignored data inputs — not staleness-trackable but load-bearing: `pipeline/data/phase9/sample_labelled_final.jsonl`, `pipeline/data/phase9/per_record_phase9.jsonl`, `pipeline/data/lang_phase1/per_record_lang.jsonl`, `pipeline/data/role_phase3/acceptance_50/{results,labels}.jsonl` + `worksheet.md`, `pipeline/data/role_phase3/heuristic_classifications.jsonl`.)

## Verification

**Slot 2 (primary):**
```bash
source pipeline/venv/bin/activate                              # ollama lib lives here
ollama pull gemma4:12b-it-qat                                  # Gate 0
python3 pipeline/phase9_extract_llm.py --model gemma4:12b-it-qat --host http://localhost:11434   # Inc 1 smoke → PASS sponsorship=no_sponsorship_stated
python3 pipeline/phase9_eval_model.py --model gemma4:12b-it-qat --host http://localhost:11434    # Inc 2 → 231-row scratch JSONL
python3 pipeline/phase9_extract_validate.py \
    --extractor pipeline/data/phase9/eval_gemma4_12b_it_qat.jsonl \
    --report docs/investigation/phase9_eval_gemma4_12b.md       # Inc 3 → per-axis P/R + per-path
# Baseline for comparison (production cloud file, default args):
python3 pipeline/phase9_extract_validate.py --quiet
```
Expected: Gemma per-axis recall within the D5 tolerance of the cloud baseline (relocation ≥ ~17–19/19, sponsorship ≥ ~6–7/7, apply_gate ≥ ~3–4/4), with misses (if any) attributable to LLM-path records and enumerated. Confirm `per_record_phase9.jsonl` mtime unchanged after the eval run.

**Slot 1 (rider):**
```bash
OLLAMA_MODEL=gemma4:12b-it-qat python3 pipeline/role_phase3_acceptance_50.py   # writes results_gemma4_12b_it_qat.jsonl
python3 pipeline/role_phase3_acceptance_score.py \
    --results pipeline/data/role_phase3/acceptance_50/results_gemma4_12b_it_qat.jsonl \
    --report docs/investigation/role_phase3_acceptance_50_gemma4.md
```
Expected: leaf / top-level precision printed next to the `llama3.1:8b` baseline (26% / 44%). Any lift documented; clearing the 80%/60% bars is a bonus, not required.

**RAM gate evidence:** Activity Monitor memory-pressure + swap stays green during a full eval run; tokens/sec recorded.

## Risks & open questions

- **RAM gate is the real risk (Gate 0).** 16 GB shared memory + the `num_ctx=16384` default + the machine being in normal use is exactly the regime that froze on `llama3.1:70b`. Mitigation: probe `num_ctx` first; the eval has a clean "doesn't run usably" failure mode that is itself a valid answer ("$20/mo bought Phase 9 working at all on this hardware").
- **Sparse-positive denominators** (4/7/19) make recall noisy — see Findings. The per-path breakdown is the honest read; a single LLM-path miss is meaningful, a keyword-path miss signals a harness bug not a model gap.
- **Exact Gemma tag drift.** `gemma4:12b-it-qat` is the issue's cited tag (2026-06-10); confirm the live tag at ollama.com/library/gemma4 at Gate 0 before pulling.
- **Local vs cloud chat-API parity.** The cloud run used `ollama.chat(format="json")`; local Ollama supports the same call, but `format="json"` behavior + the fence quirk should be re-confirmed on the first local call (Inc 1 smoke covers this).
- **D4 (full-corpus role re-run) stays open** — decided post-eval from the Slot-1 lift number.

## Out of scope

- **Re-classifying the full corpus with Gemma** (Phase 3 `role_category` or Phase 9 all-records) — the issue is evaluation-only; a full re-run is the deferred D4 decision / a follow-up.
- **Prompt re-tuning for Gemma** — would invalidate the §15 reuse of the existing acceptance set; if pursued, needs a fresh held-out sample (separate work).
- **#134 recrawl** — independent; already ran with the cloud model. This eval does not depend on it.
- **Comparing non-QAT `gemma4:12b`** — only if `-it-qat` lands borderline (D2).
- **Multi-model bake-off beyond Gemma** (other local candidates) — out of frame; this issue tests one model against the existing baselines.
