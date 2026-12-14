# verify-refresh — determinism harness for the data pipeline

Three read-mostly scripts for proving that `bin/refresh.sh` produced what you expected. Born from the raw-HTML retirement experiment ([findings.md §25](../../docs/findings.md#25-the-raw-per-job-html-archive-measured-and-retired)) but useful after any refresh or pipeline-code change.

## Why it exists

`bin/refresh.sh` is deterministic: two runs over identical source data produce byte-identical derived JSONLs and an identical SQLite database. That was a documented claim for months and had never been tested. Once it is *proven*, any difference after a change becomes attributable to that change rather than to noise — which is what makes a controlled experiment on the pipeline possible at all.

Run the control first. Without it, a clean result after a change is equally consistent with "the change was safe" and "the pipeline is noisy and we got lucky."

## Usage

```bash
bin/verify-refresh/snapshot.sh before
# ...make a change, or change nothing at all for a control run...
bin/refresh.sh
bin/verify-refresh/snapshot.sh after
bin/verify-refresh/compare.sh before after
```

`compare.sh` exits 0 when every corpus-bearing artifact matches, 1 otherwise. Snapshots land in `research/filtered_crawl/_snapshots/` (gitignored); override with `SNAPSHOT_DIR`.

What it fingerprints: the 11 derived files Step 0 wipes and regenerates, the preserved Phase 9 JSONL (a tripwire — a rebuild-from-disk must *not* change it), a per-table dump hash of every SQLite table, and the `per_job` file inventory.

What it deliberately ignores: Laravel runtime tables (`cache`, `sessions`, `jobs`, …), because the app writes to them and the import re-migrates them; and the `per_job` html count, which moves whenever files are quarantined.

## quarantine.sh

Moves raw per-job HTML in and out of `research/filtered_crawl/_html_quarantine/` using `mv` within one filesystem — instant, no extra disk, exactly reversible. Nothing deletes except `purge`, which asks for confirmation.

```bash
bin/verify-refresh/quarantine.sh status
bin/verify-refresh/quarantine.sh restore-all   # the rollback
bin/verify-refresh/quarantine.sh purge         # irreversible
```

> **Load-bearing warning.** While HTML is quarantined, only a JSON-keyed crawler is safe. An older `research/filtered_per_job.py` (the `html_path.exists() and json_path.exists()` predicate) treats every live target as a cache miss and re-downloads the whole corpus — roughly 20,000 requests. Check `grep 'if json_path.exists()' research/filtered_per_job.py` before any `--full-recrawl`.

## Two traps these scripts were built around

Both nearly produced wrong conclusions during the original experiment, and both are cheap to repeat.

**Silent skips look like passes.** A fixture query using `HAVING COUNT(*) >= ?` returns nothing, because PDO binds the parameter as TEXT and SQLite orders every INTEGER below every TEXT value. Three tests became permanent skips while the suite still reported green. Always check the skip count, not just the failure count.

**Disjoint inputs do not imply disjoint effects.** The experiment drew disjoint id samples so a crawler test couldn't perturb the pipeline baseline. The id *sets* were disjoint; the *mechanism* was not — quarantining a live job's HTML makes it re-fetchable, so the crawler test rewrote 45 of the other sample's JSON files with fresh content. The next comparison showed 19 differing artifacts, which looks exactly like "the change broke the pipeline" and was nothing of the sort. When a test mutates shared state, trace what else that mutation can reach.
