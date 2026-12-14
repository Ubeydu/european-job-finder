# Refresh: rebuilding the data layer

## TL;DR

You changed pipeline code (or you just want a clean rebuild)? Run this:

```bash
bin/refresh.sh
```

About an hour (measured 52m36s and 53m23s on 2026-08-03). Walk away. Come back to a freshly rebuilt SQLite database. Done.

For everything else (genuinely fresh data, recovery from a crash, what the script actually does), keep reading.

For the technical step-by-step chain (which scripts run in which order, what they read, what they write), see the long docblock at the top of [`web/config/imagine_import.php`](../web/config/imagine_import.php).

---

## Before we talk about refreshing — the data model

You can't pick the right command until you know the data model. The Imagine job board has **two layers of data per job**, each fetched by a **separate crawler**:

### Layer 1 — listing pages (the search-results layer)

Think of the search-results page on `jobs.joinimagine.com`: a grid of job cards showing title, company, location, salary range, posted date, etc. — **but not the full job description**. Just the metadata.

- **Crawled by:** `research/filtered_crawl.py`
- **Output:** `research/filtered_crawl/listing_pages/page-*.json` (~1,183 files)
- **Volume:** ~23,656 jobs in metadata form
- **Cost (first crawl):** ~5-15 minutes (1,183 paginated HTTP requests, throttled).
- **Cost (re-runs):** Seconds-to-minutes. The script is incremental: it always re-fetches page 0 (where new jobs surface), walks forward, and stops as soon as it hits a page where every job ID is already on disk. So a re-run after a typical week of new postings only fetches the first 2-4 pages.

### Layer 2 — per-job pages (the detail-page layer)

Click any job card and you get a dedicated page with the **full description** (paragraphs of HTML), posted date, apply URL, employment types, job functions, etc.

- **Crawled by:** `research/filtered_per_job.py`
- **Output:** `research/filtered_crawl/per_job/{id}.json` (one file per job, ~22,503 total)
- **Volume:** 22,503 individual pages
- **Cost (first crawl):** Hours (22,503 separate HTTP requests, one per job).
- **Cost (re-runs):** Seconds-to-minutes. The script is incremental: it walks the known job IDs from Layer 1, skips any that already have a per-job JSON on disk, and only fetches the truly-new ones. A re-run after 50 new jobs were discovered = 50 HTTP requests, not 22,500.

The Python pipeline (language detection, years extraction, tech-stack mining, dedup, etc.) operates on Layer 2 data. Layer 1 supplies the metadata join keys + the location_details.

**Key things to internalize:**

1. **Layer 2 only fetches pages for jobs already known from Layer 1.** If a brand-new job got posted on Imagine yesterday and your Layer 1 baseline is from last month, **Layer 2 won't find it.** You have to refresh Layer 1 first to discover it.
2. **Default Layer 1 refresh stops early and can't detect deletions.** The incremental design walks pages 0 forward and stops as soon as a page introduces no new IDs — it never reaches the part of the listing where a deleted job *used to* sit, so it can't notice the gap. To detect deletions you need a **full** Layer 1 walk (`--full` flag), which produces `research/filtered_crawl/deleted_ids.json`. The import command reads that sidecar to flag `is_deleted=true` on the corresponding listings. This is the ghost-job detection added in #42 Increment 14.

---

## Decision table — what to run when

Two real choices. Pick whichever matches your situation.

| You want… | Run | Wall time |
| --- | --- | --- |
| **Rebuild the DB from existing data on disk.** You changed pipeline code (`tech_vocabulary.py`, role taxonomy, etc.), or just want a clean rebuild. Doesn't touch the network. Doesn't discover new jobs. Doesn't detect deletions. | `bin/refresh.sh 2>&1 \| tee /tmp/refresh-$(date +%s).log` | ~55 min |
| **Rebuild + pull new jobs from Imagine + detect deletions.** The "give me the freshest possible state" mode. Walks every Layer 1 page to find new jobs and notice gaps where jobs used to sit, fetches per-job HTML for the new IDs, runs the full pipeline + import. Detects deletions, writes them to `deleted_ids.json`, and the import inserts a tombstone row (`is_deleted=true`) for each one using the preserved `per_job/` JSON on disk (per [#48](https://github.com/Ubeydu/imaginejobs/issues/48); tombstones are excluded from the FTS5 search index). **Auto-creates a backup of `listing_pages/` + sidecars + the SQLite DB at the very start** so a misbehaving API can't silently corrupt the irreplaceable raw data — see [Recovery from a corrupted refresh](#recovery-from-a-corrupted-refresh). | `bin/refresh.sh --full-recrawl 2>&1 \| tee /tmp/refresh-full-$(date +%s).log` | **up to ~24 h — plan an overnight run** |

The `2>&1 | tee /tmp/refresh-…log` part captures the output to a timestamped log file in `/tmp/` while still showing it live in your terminal. Useful when the run takes the better part of an hour — you can walk away, come back, and `tail` the log if anything looks off.

**Budget a full day for `--full-recrawl`.** The Phase 9 step classifies every newly-discovered record through a local LLM (~0.11 records/sec), and that dominates the wall-clock: 11 h on 2026-06-29, 21 h on 2026-08-02. Treat ~24 h as the planning number and start it before you stop for the night.

**Keep the machine awake, or the numbers above mean nothing.** Since `05b5371` the script holds its own `caffeinate -i -s -w $$` assertion for the whole chain, so you no longer need to wrap the command yourself. What it cannot protect against is closing the lid, which is a hard sleep that overrides every caffeinate assertion. Keep the lid open, and stay on AC power (the `-s` half is a no-op on battery). On 2026-08-03, before the fix, two runs over identical data took 53m and 5h44m; per-step throughput was the same (71 vs 69 records/sec) and `pmset -g log` showed the laptop entering sleep four times on battery during the slow one. Nothing breaks (the chain resumes and output is byte-identical), but an unattended run that sleeps can stall for hours. See [findings.md §25](findings.md#25-the-raw-per-job-html-archive-measured-and-retired) "Adjacent finding".

The first option is what you'll run 90% of the time (after every meaningful pipeline-code change). The second is what you run when you specifically want to sync against Imagine — typically every few weeks, or whenever you have a reason to believe jobs have been added/removed.

### Don't run a refresh — do this instead

Some tasks look like they might need a refresh but don't:

- **You only changed Laravel code (controllers, views, Vue components).** The data layer is fine. Restart the dev server: `npm run dev` from `web/`. Seconds.
- **You only changed a schema migration and want to test it in isolation.** Run `cd web && php artisan migrate:fresh` first. Seconds. (Then run `bin/refresh.sh` afterwards to repopulate the now-empty tables.)

### Rare cases

`bin/refresh.sh --with-crawler` is a third mode that's almost never what you want. It runs the **Layer 2** per-job crawler (description fetcher) WITHOUT the **Layer 1** full walk. So it only fetches per-job HTML for IDs already in your local listing pages — no new jobs discovered, no deletions detected. The only realistic use case is "I have specific reason to believe job descriptions on the source were edited since my last crawl, but no new jobs were added," which is rare. **For practical purposes, pretend `--full-recrawl` is the only "refresh from network" mode** and ignore `--with-crawler`. (`--full-recrawl` automatically runs the Layer 2 crawler too.)

---

## The default mode (`bin/refresh.sh`) in detail

Banner you'll see when it starts:

```text
════════════════════════════════════════════════════════════════
 imagine-jobs refresh chain (2026-05-09 09:06)
 Mode: rebuild-from-disk (skip crawler; reuses local per-job data)
 Note: this mode WIPES and REGENERATES all derived JSONLs + the SQLite DB.
════════════════════════════════════════════════════════════════
```

What it does, in order:

1. **Step 0** — Deletes 10 derived JSONL files in `pipeline/data/` (the expensive Phase 9 JSONL is deliberately **preserved** — see the Phase 9 note under [Things to know before pressing the button](#things-to-know-before-pressing-the-button)). Clean slate so code changes always take effect. Just before this, every refresh copies the Phase 9 asset to a dated out-of-repo backup.
2. **Steps 1–11** — Runs the 11 Python pipeline scripts in dependency order (lang scan, lang apply, years, role strip, role classify, tech extract, dedup hash, dedup cluster, dedup minhash, dedup finalize, tech seed export).
3. **Step 12** — Runs `php artisan imagine:import`, which wipes the SQLite DB, re-runs all migrations, and imports all 9 tables + the FTS5 search index.
4. Prints a sanity report at the end with row counts and percent-populated stats.

Successful completion looks like:

```text
✓ refresh complete in 20m18s (mode: rebuild-from-disk)
```

### Real timing, measured run (M2 Pro, 2026-05-09)

| Slow step | Wall time |
| --- | --- |
| Phase 1 — language apply | ~4m 50s |
| Phase 4 — tech-stack extraction | ~5m 10s |
| Phase 5 — dedup hash | ~7m 35s |
| Phase 5 — dedup minhash | ~50s |
| Artisan import (12 sub-steps including FTS5 rebuild) | ~23s |
| Everything else combined | ~1m 30s |
| **Total** | **20m 18s** |

You can walk away after the first few status lines print. The `tee` form in the decision table writes a timestamped log to `/tmp/` so you can review what happened later.

---

## What if a step fails?

The script uses `set -euo pipefail`, so the first non-zero exit halts the chain. You'll see the failing step's error message and an exit code of 1.

**To recover:** fix the underlying issue, then re-run `bin/refresh.sh`. The chain restarts from the top, deletes any partial output from the failed run, and re-runs everything. There's no "resume from step N" — at ~55 min a clean restart is still cheaper than building resume machinery.

**Common failure modes:**

| Error | What it means | Fix |
| --- | --- | --- |
| `pipeline venv not found at .../pipeline/venv/bin/python3` | The Python venv isn't set up. | `cd pipeline && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt` |
| Out-of-disk-space | The chain produces ~1 GB of intermediate JSONLs + a 726 MB SQLite DB. | Free disk space, re-run. |
| Python traceback in a phase script | Code regression in pipeline code. | Read the traceback, fix the script, re-run. |
| Artisan command failed (Step 12 only) | Pipeline ran fine but the import blew up. | `cd web && php artisan imagine:import` to see the error in isolation, fix, re-run full chain. |
| You hit Ctrl-C | Same as any other crash. | Re-run `bin/refresh.sh`. Step 0 cleans up partial output. |

---

## Recovery from a corrupted refresh

`bin/refresh.sh --full-recrawl` is the only mode that can corrupt your raw data — it overwrites `research/filtered_crawl/listing_pages/page-*.json` in place during the Layer 1 walk. If the source API misbehaves mid-walk (returns garbage, rate-limits, account-locks, etc.), the listing pages can end up in a degraded state and the original is gone.

**The safety net:** before every `--full-recrawl`, the script automatically copies the irreplaceable raw data to a timestamped backup directory:

```text
research/filtered_crawl/_backup_2026-05-09T10-35-00/
├── listing_pages/        (full copy of the 1,183 page-*.json)
├── manifest.json         (if present)
├── deleted_ids.json      (if present)
└── database.sqlite       (cheap insurance; covers DB-corruption too)
```

The most-recent **3** backups are kept; older ones get pruned automatically at the start of each `--full-recrawl` run. Backups live under `research/filtered_crawl/` which is gitignored, so they never end up in commits.

**If a `--full-recrawl` produces bad results** (numbers in the sanity report wildly off, listings count crashes, network drop mid-walk, etc.), the one-command rollback is:

```bash
bin/refresh.sh --restore
```

This auto-finds the most recent `_backup_<timestamp>/` directory and copies `listing_pages/`, `manifest.json`, `deleted_ids.json`, and `database.sqlite` back over their live locations. After it finishes (a few seconds), your web app is fully functional on the pre-failure DB. **No network needed, no chain runs.**

If you want to also regenerate the derived JSONLs in `pipeline/data/` afterwards (e.g. so a future `--full-recrawl` has a fresh starting point), run `bin/refresh.sh` next — ~55 min, no network, safe.

### Knowing whether `--restore` is needed (post-run check)

After ANY `--full-recrawl`, before deciding whether to use `--restore`, **always check the log first.** The decision rule is binary:

| What you see in the log | What it means | What to do |
| --- | --- | --- |
| `✓ refresh complete in MMmSSs (mode: rebuild-with-full-recrawl)` near the end | Chain finished successfully | Nothing. Verify the delta numbers look sensible. |
| A Python traceback / log just stops mid-stream / no "refresh complete" line | Chain crashed | Run `bin/refresh.sh --restore` |

The one-liner check (run after waking the laptop, after a long walk-away, or any time you're not sure):

```bash
tail -10 "$(ls -t /tmp/refresh-full-*.log | head -1)"
```

This tails the last 10 lines of your most-recent `--full-recrawl` log. Read what's there:

- **Last few lines show `✓ refresh complete in MMmSSs`** → success. The web app is on fresh data. You're done.
- **Last few lines show a traceback** (e.g. `urllib.error.URLError: <urlopen error [Errno 64] Host is down>`, `ConnectionResetError: [Errno 54] Connection reset by peer`, or any `Traceback (most recent call last):` block) → chain crashed. Run `bin/refresh.sh --restore`. The web app keeps working from the untouched DB while you restore; no urgency.
- **Last lines show `── Step N/14: ...`** with no final banner and no traceback → the script might still be running. Check with `ps aux | grep refresh.sh`. Wait for it to finish (or crash) before deciding.

**General guideline.** This same protocol applies to ANY failure mode of `--full-recrawl`: lid-close + network drop, manual Ctrl+C, hardware glitch, API rate-limit, full disk, the source returning garbage — doesn't matter the cause. The check is uniform: **success banner present → done; absent → run `--restore`.**

**Why this works without ambiguity.** The success path is deterministic — the literal string `✓ refresh complete` is printed by `bin/refresh.sh` ONLY after every step (backup + cleanup + Layer 1 + Layer 2 + 11 pipeline scripts + import + sanity report) has succeeded. `set -euo pipefail` halts the chain before that line is printed if anything fails. So presence of the success banner in the log is a perfect proxy for chain success — no interpretation needed.

The manual restore recipe (for when you want to pick a specific backup or just understand what `--restore` does):

```bash
# Show the most recent backup (or all of them — pick one).
ls -dt research/filtered_crawl/_backup_*/

# Restore (replace path with the one you want).
BACKUP="research/filtered_crawl/_backup_2026-05-09T10-35-00"
rm -rf research/filtered_crawl/listing_pages
cp -R "${BACKUP}/listing_pages" research/filtered_crawl/listing_pages
cp "${BACKUP}/manifest.json"     research/filtered_crawl/manifest.json     2>/dev/null || true
cp "${BACKUP}/deleted_ids.json"  research/filtered_crawl/deleted_ids.json  2>/dev/null || true
cp "${BACKUP}/database.sqlite"   web/database/database.sqlite
```

**The default `bin/refresh.sh` mode does NOT need backups** — it never touches raw data. Only `--full-recrawl` overwrites the irreplaceable bits, so backups only happen in that mode. Disk cost: ~850 MB per backup × 3 retained = ~2.5 GB ongoing.

### Verifying the backup mechanism without running the full chain

Before trusting `--full-recrawl` with the safety net for the first time, you can dry-run just the backup function:

```bash
bin/refresh.sh --backup-only
```

This runs ONLY the backup function and exits. No chain steps, no API calls, no destructive ops. Verify the resulting directory has everything it should:

```bash
ls -lh research/filtered_crawl/_backup_*/
```

You should see, in the most-recent `_backup_<timestamp>/` directory:

- `listing_pages/` — sub-dir with ~1,183 `page-*.json` files, totaling ~120 MB
- `manifest.json` — a few KB (if a previous crawler run produced it)
- `deleted_ids.json` — a few KB (if a previous `--full-recrawl` produced it)
- `database.sqlite` — ~726 MB (assuming the DB exists from a prior run)

If the backup looks complete, you have empirical evidence the safety net works. The next `--full-recrawl` will create a fresh backup using exactly the same code path.

If you want to test pruning specifically: run `bin/refresh.sh --backup-only` four times in a row. After the fourth run, you should have exactly 3 `_backup_*/` directories (the oldest one auto-pruned).

You can safely delete test backups any time with `rm -rf research/filtered_crawl/_backup_*` — the gitignore covers them, and the next `--full-recrawl` (or `--backup-only`) will create fresh ones.

---

## What to expect when re-running on fresh data

Two operational gotchas worth knowing about *before* you stare at the sanity report and wonder why the numbers shifted.

- **Role classifier coverage stays at ~43%.** The pipeline only runs the heuristic title-keyword classifier; the LLM full-corpus pass that would lift coverage to ~70%+ is deferred per [findings.md §16](findings.md#16-job-role-taxonomy-and-classification). New jobs get classified by the same heuristic — about 43% match cleanly against the keyword vocabulary, 57% land in the database as `role_top_level=NULL`. If the corpus shifts toward more ambiguous titles, this percentage can drift downward; if it shifts toward more obvious software/sales/logistics titles, it drifts upward.
- **Sanity-check numbers may shift slightly with new data.** The percentages in `findings.md` were measured on the 2026-05-08 snapshot of 22,503 records. If a refresh adds new jobs with a different language mix, work-mode mix, seniority distribution, etc., the canonical percentages won't be byte-identical. **For strict drift detection, compare against your previous run's sanity report (e.g. `tail -30 /tmp/refresh-<timestamp>.log`)**, not against `findings.md`'s frozen numbers. `findings.md` is the historical baseline; today's run is the current state.

## Things to know before pressing the button

- **Step 0 is destructive.** The script deletes 10 JSONL files in `pipeline/data/` at the very start (the Phase 9 JSONL is **not** among them — see the next bullet). If you have analysis work in progress that depends on those exact outputs, save copies first. The chain rebuilds them all, but you can't recover the *old* contents without re-running.
- **✅ Phase 9 data is preserved across every refresh (issue [#123](https://github.com/Ubeydu/imaginejobs/issues/123)).** Step 0 no longer deletes `pipeline/data/phase9/per_record_phase9.jsonl` — the single, expensive (originally ~14 hr / ~17k cloud calls) Phase 9 asset. The extractor is append-only / skip-seen, so the file only ever grows, and the import reads it to keep all four Phase 9 columns (`apply_gate` / `sponsorship` / `relocation` / `ats_gate_suspected`) **populated** for every previously-classified row. Since [#146](https://github.com/Ubeydu/imaginejobs/issues/146) the Phase 9 step runs the **local** model (`gemma4:12b-it-qat`, keyless) by default, so a refresh now **classifies new IDs locally** (no key, no Pro) as long as the local Ollama daemon is up and the model is pulled — new IDs land NULL only if that backend is unavailable, which is fine because Phase 9 is soft signal (it drives optional T19 badges, never hides a job). As a belt-and-suspenders safety net, every refresh also copies the JSONL to a dated out-of-repo backup at `../imaginejobs-backups/per_record_phase9.<timestamp>.jsonl` (last 5 kept) **before** Step 0 runs — a location no refresh, `git clean`, or worktree-destroy can reach. **To force a full re-extract after changing the Phase 9 extractor *code*** (not a resume), delete the JSONL by hand first, then refresh — the local model re-extracts the whole corpus (no key/Pro needed). This makes preservation automatic and supersedes the old manual copy-aside dance once documented in [maintenance.md § "If you cancel Ollama Pro"](maintenance.md#if-you-cancel-ollama-pro-preservation-is-now-automatic).
- **The full SQLite DB gets wiped and rebuilt** — including the inherited Laravel starter tables (users, sessions, cache). V1 is stateless ([no saved jobs, no apply tracker, no user accounts](findings.md#18-content-hash-deduplication)), so nothing of value is lost. The day user-state lands in the DB, this contract will need to selectively preserve those tables.
- **`--with-crawler` is only multi-hour on a first-ever crawl.** Layer 2's incremental design means a re-run against an existing corpus only fetches per-job HTML for the new IDs Layer 1 just discovered. If you have 22k JSONs on disk and Imagine added 50 new jobs, the crawler portion of `--with-crawler` is ~50 seconds, not hours. The "multi-hour" warning applies only to: (a) your very first crawl, or (b) running it after manually deleting the per-job JSONs.
- **Re-running is idempotent.** Two refreshes against identical source data produce byte-identical SQLite databases. If you suspect something weird, just run again and compare.
- **Numbers should match [findings.md](findings.md).** The sanity report at the end shows canonical percentages: 98.4% `primary_language` populated, 43.3% `role_top_level` (heuristic match), 41.5% dedup redundancy, 28.4% `comp_min_cents`, etc. If a number drifts noticeably, something changed unexpectedly — investigate before assuming the new state is correct.
- **The crawler step is opt-in for a reason.** Most refreshes are because pipeline code changed, not because the source board updated. Keeping `--with-crawler` off by default avoids hitting the network for no reason.
- **`research/filtered_crawl.py` (Layer 1) is deliberately a separate manual step in the basic refresh chain, but `bin/refresh.sh --full-recrawl` orchestrates it for you.** Reasoning: Layer 1 is a different layer of work (discovering jobs + detecting deletions vs. processing known ones), and the *full* walk is slow enough (~5-15 min) that you don't want it on every refresh. The default refresh chain skips it; the explicit `--full-recrawl` flag opts you in.
- **Ghost-job detection (`is_deleted` column) only updates on `--full-recrawl` runs.** Default refreshes leave the previous `deleted_ids.json` sidecar untouched, so each tombstoned listing carries forward from the last full walk. If a "deleted" job actually came back (Imagine re-listed it), the flag stays `true` until the next `--full-recrawl` re-derives the sidecar from a fresh walk. The import command tombstones each deleted ID by reading its preserved `per_job/{id}.json` (per [#48](https://github.com/Ubeydu/imaginejobs/issues/48)) — IDs without a per-job JSON on disk (true ghosts) are silently skipped and counted in the run summary. For a candidate-facing UI, a `WHERE is_deleted = 0` filter is the right default; tombstones live in the DB only for historical lookups and a future "recently removed" UI affordance.
- **`--full-recrawl` automatically backs up your raw data** before the destructive Layer 1 walk. Backups go to `research/filtered_crawl/_backup_<timestamp>/` and contain `listing_pages/` + sidecars + the SQLite DB. The most-recent 3 are kept; older ones get pruned. Disk cost: ~2.5 GB ongoing. See [Recovery from a corrupted refresh](#recovery-from-a-corrupted-refresh) for restore instructions.
