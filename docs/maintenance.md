# Maintenance: keeping Imagine Jobs useful and up to date

This product is a **snapshot** of a live job board. The moment the snapshot was taken it began going stale — Imagine adds new jobs daily, removes filled/expired ones, and occasionally edits descriptions. V1 is deliberately snapshot-based (no live sync; see [findings.md §18](findings.md#18-content-hash-deduplication) on the stateless-mirror constraint), so staying current is a matter of running a handful of processes **occasionally** rather than continuously.

This doc is the single canonical answer to *"what do I run periodically, how often, and what triggers it?"* It is the superset view: the data-sync mechanics live in [refresh.md](refresh.md) and this doc links there rather than re-explaining them; the value here is gathering **everything** — including the processes that live outside `bin/refresh.sh` — into one place, and marking each as **recurring**, **one-time**, or **automatic** so they don't get conflated.

> Issue [#122](https://github.com/Ubeydu/imaginejobs/issues/122) (investigation). Sister docs: [refresh.md](refresh.md) (the rebuild command in depth), [findings.md](findings.md) (the descriptive knowledge each process is grounded in), [git-discipline.md](git-discipline.md).

---

## The mental model: three frequency types

The biggest trap is treating this as a flat checklist. Processes fall into three genuinely different categories:

- **🔁 Recurring** — run again and again, forever. The actual "occasional maintenance."
- **1️⃣ One-time** — run (or build) once, then it's done — often because the fix gets baked into the import pipeline and runs automatically thereafter.
- **⚙️ Automatic** — already happens with zero manual action; listed only so you know it's covered.

A second trap: **a plain `bin/refresh.sh --full-recrawl` only keeps Tier 1 current.** Tier 2's Phase 9 pass now classifies new jobs with a **local** model by default (since [#146](https://github.com/Ubeydu/imaginejobs/issues/146) — it only skips if the local Ollama daemon is down or the model isn't pulled), and Tiers 3–4 don't self-heal at all — they need deliberate, separate attention when the corpus composition moves.

---

## Cadence at a glance

| Process | Type | Cadence / trigger | Cost | Command |
| --- | --- | --- | --- | --- |
| **Tier 1 — Source-data sync** (re-crawl, drop dead jobs) | 🔁 | Every few weeks, or when you believe jobs were added/removed | ~25–30 min | `bin/refresh.sh --full-recrawl` |
| **Tier 2a — Phase 9 LLM extraction** (sponsorship / relocation / apply-gate / ATS) | 🔁 | Bundled into every sync; **local model by default** (skips only if the local daemon/model isn't ready) | new IDs only, local — **no Pro** | (in-chain; #146) |
| **Tier 2b — Role-LLM full-corpus pass** (43% → ~70% coverage) | ❓ open | Deferred — see [§ ambiguous case](#the-ambiguous-case-role-llm-full-corpus-pass) | ~5 hr | not wired in |
| **Tier 3 — Calibration drift / re-validation** | 🔁 (rare) | When you suspect ranking drift or labels rot | hours of labelling | per sub-process below |
| **Tier 4 — Vocabulary / taxonomy upkeep** | 🔁 (event-driven) | When a sync surfaces terms the extractors don't know | varies | per sub-process below |
| **Tier 5 — Data-quality cleanups** (#89 / #55 / #49 / polluted_v2) | 1️⃣ each | Once, opportunistically | varies | per issue |
| **WAL mode** | 1️⃣ | Once (persists in DB header) | seconds | `PRAGMA journal_mode=WAL` |
| **`ANALYZE`, backup pruning** | ⚙️ | Automatic on every import / `--full-recrawl` | — | none |

---

## Tier 1 — Source-data sync 🔁

**This is the issue's headline example and the only thing most people mean by "keeping it up to date."** It's the one process that is unambiguously recurring and fully built.

```bash
bin/refresh.sh --full-recrawl 2>&1 | tee /tmp/refresh-full-$(date +%s).log
```

What it does, in order: walks **every** Layer 1 listing page to discover new jobs **and** detect deletions (writes `research/filtered_crawl/deleted_ids.json`) → incrementally fetches per-job HTML for the newly-discovered IDs (Layer 2) → runs the full Phase 1–9 pipeline → `php artisan imagine:import` rebuilds the SQLite DB and **tombstones the dead jobs** (`is_deleted=true`, excluded from the FTS5 search index). It **auto-backs up** raw data + the DB first, so a misbehaving API can't silently corrupt the irreplaceable listing pages.

**Post-run check (always do this):** tail the log for the success banner.

```bash
tail -10 "$(ls -t /tmp/refresh-full-*.log | head -1)"
```

`✓ refresh complete in MMmSSs` present → done. A traceback / no banner → run `bin/refresh.sh --restore` to roll back to the pre-failure DB (no network, a few seconds).

**Cadence:** every few weeks, or whenever you have reason to believe the source board changed. ~25–30 min wall-clock.

Full mechanics — the two data layers, the decision table, the backup/restore safety net, every failure mode — live in **[refresh.md](refresh.md)**. Don't duplicate that depth here.

> ⚠️ **Never run `bin/refresh.sh` from a worktree.** The SQLite DB and `pipeline/data/` are symlinked to main, so a refresh from a worktree mutates every worktree and main at once. Run it from the main checkout. See `WORKTREE_README.md`.

---

## Tier 2 — LLM-dependent passes

### 2a — Phase 9 extraction 🔁 (bundled into each sync, local by default)

The Phase 9 columns — `apply_gate`, `sponsorship`, `relocation`, `ats_gate_suspected` — come from a hybrid keyword + LLM extractor ([findings.md §19.1](findings.md#191-full-corpus-extractor--calibration-story-issue-57)). It is a **step inside `bin/refresh.sh`**. Since [#146](https://github.com/Ubeydu/imaginejobs/issues/146) the LLM layer is the **local, keyless `gemma4:12b-it-qat`** by default (validated in #135 to match the old cloud `gpt-oss:120b` — recall parity, fewer false positives; [findings.md §19.2](findings.md#192-local-model-fallback-validated--gemma412b-it-qat-matches-the-cloud-135-2026-06-18)). Cloud is an explicit opt-in now (`PHASE9_CLOUD_MODEL` + `OLLAMA_API_KEY`). Either way:

- **It skips gracefully when its backend isn't ready** — local daemon down / model not pulled, or cloud opted-in without a key. Since [#123](https://github.com/Ubeydu/imaginejobs/issues/123) skip-mode is **non-destructive**: Step 0 no longer deletes the JSONL and the import reads it, so the columns stay **populated** for every previously-classified row; only never-classified new IDs land `NULL`, and the V1 UI's T19 affordances simply stay hidden for those per the empty-state-graceful contract.
- It is **resume-not-redo** since [#123](https://github.com/Ubeydu/imaginejobs/issues/123): the Phase 9 JSONL survives Step 0 and the extractor is append-only / skip-seen, so a refresh only classifies IDs not already in the file. (Before #123, Step 0 wiped the file every run, making each refresh a from-scratch ~17k-call run.)
- **Cost:** the original ~17k-call full classification (the preserved cloud asset) is already done; going forward a refresh only fills **new** IDs, locally, with **no Pro and no key**. The local model runs on the M2 Pro 16 GB (quit Docker for green memory pressure; ~18s/LLM-call warm — [findings.md §19.2](findings.md#192-local-model-fallback-validated--gemma412b-it-qat-matches-the-cloud-135-2026-06-18)). Resumable — Ctrl-C / network hiccup preserves written rows; re-running continues.

**To classify new IDs:** just run the refresh with a local Ollama daemon up and `gemma4:12b-it-qat` pulled — no key, no Pro ([#146](https://github.com/Ubeydu/imaginejobs/issues/146)). (For the cloud path instead: `export OLLAMA_API_KEY=…` **and** `export PHASE9_CLOUD_MODEL=gpt-oss:120b-cloud`, then run the refresh — both are required.) **Preserving the existing asset is now automatic** — Step 0 keeps `pipeline/data/phase9/per_record_phase9.jsonl`, and every refresh also copies it to a dated out-of-repo backup under `../imaginejobs-backups/` before the wipe. No manual copy-aside dance is needed (see [the Pro-cancelled note](#if-you-cancel-ollama-pro-preservation-is-now-automatic) below).

#### If you cancel Ollama Pro: preservation is now automatic

**Since [#123](https://github.com/Ubeydu/imaginejobs/issues/123), cancelling Ollama Pro (or running keyless) no longer destroys the Phase 9 asset.** It used to: a refresh deleted the JSONL at Step 0, skipped the extractor, and the import wrote `NULL` into all four columns while still printing `✓ refresh complete`. That trap is closed — you can cancel Pro and keep refreshing safely.

**Why it's safe now (the mechanism).** The classifications live in exactly two places: the file `pipeline/data/phase9/per_record_phase9.jsonl` and the four DB columns. Two changes protect both:

1. **Step 0 no longer deletes the JSONL.** It was removed from the clean-rebuild wipe list, and the extractor is append-only / skip-seen, so the file only ever grows.
2. **Every refresh copies the JSONL out-of-repo before Step 0** — to a dated `../imaginejobs-backups/per_record_phase9.<timestamp>.jsonl` (last 5 kept), a location no refresh, `git clean`, gitignore, or worktree-destroy can reach.

So when the refresh runs with the key unset *or* Pro cancelled, the extractor skips, but the import reads the preserved JSONL and **repopulates every previously-classified row**. No manual copy-aside dance, no reinject recipe — it just works.

**How it ages.** Gracefully. Existing jobs keep their classification forever (sponsorship/relocation language is HR-template-level and doesn't change). And since [#146](https://github.com/Ubeydu/imaginejobs/issues/146), **new jobs** discovered by a future `--full-recrawl` are classified by the **local** model on the next refresh (no Pro) — so the NULL fringe no longer grows, as long as the local Ollama daemon is up and `gemma4:12b-it-qat` is pulled. If the local backend is unavailable too, new jobs stay `NULL` (soft signal — T19 badges just stay hidden, never a breakage) until a refresh runs with it ready.

**Shipped ([#146](https://github.com/Ubeydu/imaginejobs/issues/146), 2026-06-19): the local model now fills that fringe by default, no Pro.** [#135](https://github.com/Ubeydu/imaginejobs/issues/135) validated that local `gemma4:12b-it-qat` matches the cloud `gpt-oss:120b` on the 231-row held-out set (recall parity on all three axes, fewer false positives — [findings.md §19.2](findings.md#192-local-model-fallback-validated--gemma412b-it-qat-matches-the-cloud-135-2026-06-18)); #146 then wired it into production. `bin/refresh.sh`'s Phase 9 step now runs the local model keyless **by default** (it no longer gates on `OLLAMA_API_KEY`), so a keyless refresh **classifies new IDs locally** rather than leaving them NULL — as long as the local Ollama daemon is up and the model is pulled. Cloud stays reachable as an explicit opt-in (`PHASE9_CLOUD_MODEL` + `OLLAMA_API_KEY`).

**Forcing a full re-extract.** Preservation means a refresh will *not* re-run Phase 9 over already-seen IDs — so if you change the extractor *code* (prompt, keyword patterns) and want a clean re-classification rather than a resume, delete the JSONL by hand first, then refresh. The **local** model re-extracts the whole corpus (no key, no Pro — just the local daemon up + model pulled):

```bash
rm pipeline/data/phase9/per_record_phase9.jsonl
bin/refresh.sh --full-recrawl    # local Gemma re-extracts (no key / no Pro)
```

(A manual out-of-repo backup never hurts as extra insurance, but is no longer required — one was taken 2026-06-03 per [#122](https://github.com/Ubeydu/imaginejobs/issues/122), and every refresh now makes its own.)

### 2b — Role-LLM full-corpus pass ❓ (open design decision — see below)

Deferred; not wired into the chain. Discussed under [the ambiguous case](#the-ambiguous-case-role-llm-full-corpus-pass).

**Update ([#135](https://github.com/Ubeydu/imaginejobs/issues/135), 2026-06-18):** local `gemma4:12b-it-qat` roughly **doubles** the role LLM's accuracy vs the current `llama3.1:8b` (26%→48% leaf / 44%→70% top-level on the same held-out 50, [findings.md §16](findings.md#16-job-role-taxonomy-and-classification)) at ~2.8s/call — so a full re-run is now **~10h overnight** (~13.4k LLM-pending records), not weeks. Still below the 80% leaf bar (role stays a soft signal) and still **unwired** (the chain re-runs only the heuristic), so the three options below stand — now better-quantified: option (3) "wire an LLM-apply step" would use the local Gemma, no Pro needed.

---

## Tier 3 — Calibration drift / re-validation 🔁 (rare, when you suspect drift)

These keep the *analysis quality* honest as the corpus composition moves. They are recurring but infrequent — most syncs don't need them, and the tuned outputs (scorer weights, etc.) persist in config until you deliberately re-tune.

- **Scorer NDCG re-calibration.** Deferred follow-up after [#116](https://github.com/Ubeydu/imaginejobs/issues/116): the unicode61 `NEAR(25)` distance was a *reasoned* word-equivalent of trigram's `NEAR(100)`, not a measured optimum. Re-run the Phase 6 NDCG harness against the labelled query set when ranking quality matters. See [findings.md §22.7.1](findings.md#2271-116--rank-blended-unicode61--trigram-index-post-fix-verification). Tooling: `pipeline/scorer_phase6_*.py`.
- **Label rot ([#105](https://github.com/Ubeydu/imaginejobs/issues/105)).** The Phase 6 relevance labels point at listings that have since been deleted / deduped / flagged polluted, so a harness re-run "regresses" on those queries purely from broken labels, not real quality loss ([findings.md §22.6](findings.md#226-94--fts-word-bag-fix-two-mode-sanitizer--smart-empty-state)). Re-label against the current corpus before trusting harness deltas. Tooling: `scorer_phase6_render_xlsx.py` → label in Excel → `scorer_phase6_read_xlsx_labels.py`.
- **Drift detection ([#46](https://github.com/Ubeydu/imaginejobs/issues/46)).** *Partially already automatic:* every refresh writes `pipeline/data/refresh_state.json` and prints a run-over-run DB-count delta (listings / active / tombstoned) at the end. The fuller systemic drift-detection infrastructure (per-field populated-rate drift alarms, etc.) is the one-time build tracked in #46 — see Tier 5.

---

## Tier 4 — Vocabulary / taxonomy upkeep 🔁 (event-driven)

Recurring but driven by *data events*, not a clock: a sync can introduce a new org / language / tech mix that the extractors don't yet recognise. Per [design-principles.md §13](design-principles.md#13-empirical-human-validated-calibration), every addition is **evidence-gated** — you add a term only after observing it in the corpus, never speculatively.

- **`pipeline/tech_vocabulary.py`** — new tech terms surfaced by a corpus shift ([findings.md §17](findings.md#17-tech-stack-vocabulary-and-extraction-calibration)). Watch for short-name false-positive regressions; the smoke test (`python3 pipeline/tech_vocabulary_smoke.py`) guards the proximity/suffix rules.
- **`pipeline/lang_vocabulary.py`** — language-requirement keyword patterns ([findings.md §13](findings.md#13-language-distribution-and-geo-language-regimes)). Long-tail languages (sv/da/no/fi/sl/hr/bg/et) remain LOW confidence.
- **Role taxonomy** ([reference/job-taxonomy.md](reference/job-taxonomy.md) + `pipeline/role_vocabulary.py`) — heuristic keyword expansion if a new function family appears at scale.

**Trigger to watch:** if the post-refresh sanity report shows a populated-rate or language-mix that drifts noticeably from the last run, a vocabulary gap is a likely cause — investigate before assuming the new state is correct.

---

## Tier 5 — One-time cleanups & automatic hygiene

### One-time 1️⃣ (build once → runs automatically forever after)

Each of these is a *single engineering task*, not a recurring chore. Once the rule is baked into the import pipeline it applies to every future refresh with no further action.

- **[#123](https://github.com/Ubeydu/imaginejobs/issues/123) — Phase 9 preservation by default ✅ DONE.** Step 0 no longer deletes `per_record_phase9.jsonl`, and every refresh copies it out-of-repo first, so cancelling Ollama Pro (or running keyless) no longer destroys the asset — see the [Tier 2a note](#if-you-cancel-ollama-pro-preservation-is-now-automatic). The old manual backup-and-reinject dance is retired.
- **[#89](https://github.com/Ubeydu/imaginejobs/issues/89) — ATS template chrome stripping.** iCIMS / Workday / etc. inject template scaffolding into `description_html` ([findings.md §21.3](findings.md#213-description_html-carries-per-ats-template-chrome-data-quality-deferred)). Fix belongs at the import/pipeline layer, not the frontend sanitizer.
- **polluted_v2 cookie-text detection.** The Nagel Logistik 259-record cluster is cookie-policy text that evades §11's length-based pollution flag ([findings.md §18](findings.md#18-content-hash-deduplication)). A content-pattern detector would re-flag them; will recur the moment fresh data is ingested from the same scrape, so worth building once.
- **[#55](https://github.com/Ubeydu/imaginejobs/issues/55) — sponsor-registry cross-reference.** DE Blue Card / UK Skilled-Worker register match against `organization.name` ([findings.md §19](findings.md#19-residency--work-authorization--sponsorship-signal-density)).
- **[#46](https://github.com/Ubeydu/imaginejobs/issues/46) — systemic drift-detection infra** (the build; the run-over-run delta already auto-runs — see Tier 3).
- **[#49](https://github.com/Ubeydu/imaginejobs/issues/49) — orphan per-job JSON cleanup.** ~2,041 disk orphans (~150 MB) from the original crawl whose listings vanished pre-baseline. A literal one-time `rm`; cleanup deliberately out of scope so far.
- **WAL mode.** `PRAGMA journal_mode=WAL` — one-time, persists in the DB file header; required for the multi-process `composer run dev` workflow ([findings.md §20.2](findings.md#202-wal-mode-required-for-multi-process-composer-run-dev)). Only re-apply if a refresh ever recreates the DB file from scratch.

### Automatic ⚙️ (no manual action — listed so you know it's covered)

- **`ANALYZE`** — run automatically at the end of every `php artisan imagine:import`. Without it the first filter click after a refresh can take 5–30 s ([findings.md §20.1](findings.md#201-sqlite-query-planner-needs-analyze-after-every-binrefreshsh)). If you ever see a slow first click post-refresh, `sqlite3 web/database/database.sqlite "ANALYZE;"` is the manual fallback.
- **Backup pruning** — `--full-recrawl` keeps the most-recent 3 raw-data backups and prunes older ones automatically (~2.5 GB ongoing).

---

## The ambiguous case: role-LLM full-corpus pass

This one resists the recurring/one-time split and is called out separately because it's an **open design decision, not a settled task.**

[Findings.md §16](findings.md#16-job-role-taxonomy-and-classification) frames it as "one execution step remains: the full-corpus LLM run (~5 hr) needed to populate `role_category` for all records" — lifting role coverage from the heuristic's ~43% to ~70%. It *looks* like a run-once task.

But as currently architected it **won't survive a refresh.** Step 0 of `bin/refresh.sh` deletes the `role_phase3` JSONLs, and the chain only re-runs the *heuristic* classifier (`role_phase3_classify_heuristic.py`) — there is no LLM-apply step in the chain. So today the realistic options are:

1. **Never run it** — accept ~43% heuristic coverage (current state; role is a soft-signal tag, not a hard filter, so this is defensible per [findings.md §16](findings.md#16-job-role-taxonomy-and-classification)).
2. **Run it once manually** — but the next refresh wipes it, so it's really "re-run every sync," making it recurring and ~5 hr per sync.
3. **Wire an LLM-apply step into the chain** (like Phase 9's) — turning it into a recurring, infra-gated pass.

Pick (1), (2), or (3) deliberately when role coverage actually matters; until then it stays deferred.

---

## See also

- [refresh.md](refresh.md) — the data-sync command (Tier 1) in full depth.
- [findings.md](findings.md) — §16 (role), §17 (tech), §18 (dedup), §19 (Phase 9), §20 (FE-5 perf / ANALYZE / WAL), §21.3 (ATS chrome), §22 (scorer calibration).
- [codebase-notes/phase9-extractor.md](codebase-notes/phase9-extractor.md) — the Phase 9 pipeline + local-by-default LLM backend selection (#146).
- GitHub issues: [#46](https://github.com/Ubeydu/imaginejobs/issues/46), [#49](https://github.com/Ubeydu/imaginejobs/issues/49), [#55](https://github.com/Ubeydu/imaginejobs/issues/55), [#89](https://github.com/Ubeydu/imaginejobs/issues/89), [#105](https://github.com/Ubeydu/imaginejobs/issues/105), [#116](https://github.com/Ubeydu/imaginejobs/issues/116).
