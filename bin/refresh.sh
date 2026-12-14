#!/usr/bin/env bash
# bin/refresh.sh — one-command refresh of the entire imagine-jobs data layer.
#
# Big-picture: when source data changes (you re-crawled) OR pipeline code
# changes (you tweaked tech_vocabulary.py, fixed a bug in years_extract.py,
# etc.), the SQLite DB the V1 app reads is stale. This script re-runs the
# full analysis-to-app chain in dependency order so the DB is fresh.
#
# Per the design locked in for issue #42 increment 12:
#
#   - set -euo pipefail: a crash in any step halts the chain (rather than
#     poisoning downstream phases with a partial-output JSONL).
#
#   - Clean refresh: deletes derived JSONL outputs at the start so code
#     changes always take effect (notably for tech_phase4_extract_corpus.py,
#     which has a resume-by-id mechanism that would otherwise skip already-
#     seen ids and silently produce stale output).
#
#   - Crawler is opt-in: `--with-crawler` runs the per-job HTML fetcher.
#     Default skips it (most refreshes are re-processing existing source
#     data after a code change, not pulling new listings).
#
#   - Ghost-job detection (#42 Increment 14) is opt-in: `--full-recrawl`
#     runs the full Layer 1 walk to detect jobs removed from the source
#     since the last full walk, producing `deleted_ids.json` that the
#     import command consumes to flag `is_deleted=true`. Implies
#     `--with-crawler` automatically (typically you want fresh per-job
#     HTML for any newly-discovered IDs).
#
# Usage:
#   bin/refresh.sh                  # ~20 min; uses existing per-job data, no deletion detection
#   bin/refresh.sh --with-crawler   # adds incremental Layer 2 fetch (seconds-to-hours)
#   bin/refresh.sh --full-recrawl   # adds full Layer 1 walk + ghost-job detection (~25-30 min)
#   bin/refresh.sh --backup-only    # runs the backup safety net + exits; no chain. Test mode.
#   bin/refresh.sh --restore        # restore raw data + DB from most recent backup + exit.
#   bin/refresh.sh --help           # this message
#
# Exit codes:
#   0  success
#   1  any chain step failed (specific error printed by failing step)
#   2  invalid arguments

set -euo pipefail

# ─── Resolve project root (script lives at <root>/bin/refresh.sh) ────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

# ─── Parse args ──────────────────────────────────────────────────────────
WITH_CRAWLER=false
FULL_RECRAWL=false
BACKUP_ONLY=false
RESTORE=false
for arg in "$@"; do
    case "$arg" in
        --with-crawler)
            WITH_CRAWLER=true
            ;;
        --full-recrawl)
            FULL_RECRAWL=true
            WITH_CRAWLER=true   # --full-recrawl implies --with-crawler
            ;;
        --backup-only)
            BACKUP_ONLY=true
            ;;
        --restore)
            RESTORE=true
            ;;
        -h|--help)
            sed -n '2,40p' "${BASH_SOURCE[0]}" | sed 's/^# *//;s/^!.*$//'
            exit 0
            ;;
        *)
            echo "ERROR: unknown argument: ${arg}" >&2
            echo "Run with --help for usage." >&2
            exit 2
            ;;
    esac
done

# ─── Pre-flight checks ───────────────────────────────────────────────────
PIPELINE_PY="${ROOT}/pipeline/venv/bin/python3"

if [[ ! -x "${PIPELINE_PY}" ]]; then
    echo "ERROR: pipeline venv not found at ${PIPELINE_PY}" >&2
    echo "  Set it up: cd pipeline && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt" >&2
    exit 1
fi

if [[ ! -f "${ROOT}/web/artisan" ]]; then
    echo "ERROR: Laravel app not found at ${ROOT}/web/" >&2
    exit 1
fi

# ─── Read prior refresh state (for run-over-run DB delta) ───────────────
# State file is gitignored under pipeline/data/. Absent on the first ever
# refresh; populated thereafter. Drives the "DB row count change vs last
# refresh" block at the end.
STATE_FILE="${ROOT}/pipeline/data/refresh_state.json"
DB_FILE="${ROOT}/web/database/database.sqlite"

PREV_TOTAL=""
PREV_ACTIVE=""
PREV_DELETED=""
PREV_TIMESTAMP=""
if [[ -f "${STATE_FILE}" ]]; then
    # Tolerated malformed: empty strings → "no prior state" branch in summary.
    PREV_TOTAL=$(python3 -c "import json; print(json.load(open('${STATE_FILE}')).get('total', ''))" 2>/dev/null || true)
    PREV_ACTIVE=$(python3 -c "import json; print(json.load(open('${STATE_FILE}')).get('active', ''))" 2>/dev/null || true)
    PREV_DELETED=$(python3 -c "import json; print(json.load(open('${STATE_FILE}')).get('deleted', ''))" 2>/dev/null || true)
    PREV_TIMESTAMP=$(python3 -c "import json; print(json.load(open('${STATE_FILE}')).get('timestamp', ''))" 2>/dev/null || true)
fi

# Total step count differs based on which optional steps run.
#   13 base chain steps (analysis pipeline incl. Phase 9 LLM extraction + import)
#   +1 if --with-crawler (Layer 2 incremental per-job fetch)
#   +1 if --full-recrawl  (Layer 1 full walk for deletion detection)
TOTAL_STEPS=13
if $WITH_CRAWLER; then
    TOTAL_STEPS=$((TOTAL_STEPS + 1))
fi
if $FULL_RECRAWL; then
    TOTAL_STEPS=$((TOTAL_STEPS + 1))
fi

START_TS=$(date +%s)
STEP=0

# ─── Keep the machine awake for the WHOLE run ────────────────────────────
# `-w $$` holds the assertion until this script's PID exits, so it covers
# every step AND the gaps between them, and releases itself on any exit
# (success, a set -e abort, or Ctrl-C). No trap, no orphan process.
#
# Why this exists: the four per-step `caffeinate` wrappers further down
# protect only those steps. On 2026-08-03 two rebuild-from-disk runs over
# identical data took 53m and 5h44m — throughput was the same (71 vs 69
# rec/s), but `pmset -g log` showed the laptop idle-sleeping four times on
# battery during the unprotected phase steps. Nothing broke and the output
# was byte-identical; the run just stopped for hours. On a ~21h
# --full-recrawl that difference matters.
#
# -i prevents idle sleep; -s additionally prevents system sleep (which only
# takes effect on AC power, and is a harmless no-op on battery).
#
# LIMIT, deliberately not papered over: closing the lid is a hard sleep that
# overrides every caffeinate assertion. Leave the lid open for long runs.
# Guarded so the script still runs on non-macOS hosts.
if command -v caffeinate >/dev/null 2>&1; then
    caffeinate -i -s -w $$ &
fi

banner() {
    STEP=$((STEP + 1))
    echo
    echo "── Step ${STEP}/${TOTAL_STEPS}: $1 ──"
}

run_phase() {
    # $1 = script filename inside pipeline/
    local script="$1"
    cd "${ROOT}/pipeline"
    "${PIPELINE_PY}" "${script}"
}

# Per #42 Increment 15. Called only when --full-recrawl is set, BEFORE
# any destructive operation. Snapshots the irreplaceable raw data plus
# the SQLite DB to a timestamped backup directory under
# research/filtered_crawl/_backup_<ISO-timestamp>/. Keeps the most-recent
# 3 backups; prunes older ones.
#
# Why these specific files:
#   - listing_pages/        — canonical raw data; --full-recrawl OVERWRITES
#                             these in place; gitignored; not backed up
#                             elsewhere; this is the "only copy" risk.
#   - manifest.json         — tiny, but useful for forensics if a run
#                             goes wrong.
#   - deleted_ids.json      — same.
#   - database.sqlite       — cheap insurance; covers the migrate:fresh
#                             wipe in Step 14 (recoverable from disk
#                             data, but a direct DB copy is faster).
#
# NOT backed up:
#   - per_job/{id}.json     — the Layer 2 crawler is incremental and
#                             never overwrites or deletes existing JSONs.
#                             Safe under --full-recrawl.
#   - pipeline/data/*.jsonl — derived; regenerable from listing_pages
#                             + per_job/.
backup_raw_data() {
    local TS
    TS=$(date +%Y-%m-%dT%H-%M-%S)
    local BACKUP_DIR="${ROOT}/research/filtered_crawl/_backup_${TS}"

    echo
    echo "── Backup before --full-recrawl (safety net) ──"
    mkdir -p "${BACKUP_DIR}"

    if [[ -d "${ROOT}/research/filtered_crawl/listing_pages" ]]; then
        cp -R "${ROOT}/research/filtered_crawl/listing_pages" "${BACKUP_DIR}/listing_pages"
        echo "  ✓ listing_pages/ → ${BACKUP_DIR}/listing_pages/"
    fi
    if [[ -f "${ROOT}/research/filtered_crawl/manifest.json" ]]; then
        cp "${ROOT}/research/filtered_crawl/manifest.json" "${BACKUP_DIR}/manifest.json"
        echo "  ✓ manifest.json"
    fi
    if [[ -f "${ROOT}/research/filtered_crawl/deleted_ids.json" ]]; then
        cp "${ROOT}/research/filtered_crawl/deleted_ids.json" "${BACKUP_DIR}/deleted_ids.json"
        echo "  ✓ deleted_ids.json"
    fi
    if [[ -f "${DB_FILE}" ]]; then
        cp "${DB_FILE}" "${BACKUP_DIR}/database.sqlite"
        echo "  ✓ database.sqlite"
    fi

    local SIZE
    SIZE=$(du -sh "${BACKUP_DIR}" 2>/dev/null | cut -f1)
    echo "  Total backup size: ${SIZE}"

    # Prune older backups, keep the most-recent KEEP. Uses mtime via `ls -dt`
    # which sorts newest-first; tail starting at line KEEP+1 gives us the
    # ones to delete.
    local KEEP=3
    local OLDER=()
    while IFS= read -r line; do
        OLDER+=("${line%/}")
    done < <(ls -dt "${ROOT}/research/filtered_crawl/_backup_"*/ 2>/dev/null | tail -n +$((KEEP + 1)) || true)

    if [[ ${#OLDER[@]} -gt 0 ]]; then
        echo "  Pruning ${#OLDER[@]} older backup(s) (keeping last ${KEEP}):"
        for old in "${OLDER[@]}"; do
            echo "    rm -rf ${old}"
            rm -rf "${old}"
        done
    fi
}

# Per issue #123: preserve the expensive Phase 9 asset across every refresh.
# Copies pipeline/data/phase9/per_record_phase9.jsonl to a dated backup
# OUTSIDE the repo (../imaginejobs-backups/) — a location no
# refresh, `git clean`, gitignore, or `worktree.sh destroy` can reach. Runs
# on every refresh BEFORE the Step 0 wipe (and in --backup-only). Keeps the
# most-recent 5 dated copies; prunes older. No-op if the asset is absent
# (first-ever run, or it was removed by hand to force a clean re-extract).
#
# This is the belt to Change-1's braces: Step 0 no longer deletes the file,
# so this copy exists purely so even a freak mid-write corruption of the
# live JSONL has an untouchable rollback.
backup_phase9_offsite() {
    local SRC="${ROOT}/pipeline/data/phase9/per_record_phase9.jsonl"
    local BACKUP_DIR="${ROOT}/../imaginejobs-backups"

    echo
    echo "── Phase 9 asset backup (out-of-repo insurance) ──"
    if [[ ! -f "${SRC}" ]]; then
        echo "  (no per_record_phase9.jsonl on disk — nothing to back up)"
        return 0
    fi

    mkdir -p "${BACKUP_DIR}"
    local TS DEST
    TS=$(date +%Y-%m-%dT%H-%M-%S)
    DEST="${BACKUP_DIR}/per_record_phase9.${TS}.jsonl"
    cp "${SRC}" "${DEST}"
    echo "  ✓ per_record_phase9.jsonl → ${DEST}"

    # Prune older backups, keep the most-recent KEEP (newest-first via ls -t;
    # tail starting at KEEP+1 gives the ones to delete).
    local KEEP=5
    local OLDER=()
    while IFS= read -r line; do
        OLDER+=("${line}")
    done < <(ls -t "${BACKUP_DIR}/per_record_phase9."*.jsonl 2>/dev/null | tail -n +$((KEEP + 1)) || true)

    if [[ ${#OLDER[@]} -gt 0 ]]; then
        echo "  Pruning ${#OLDER[@]} older Phase 9 backup(s) (keeping last ${KEEP}):"
        for old in "${OLDER[@]}"; do
            echo "    rm -f ${old}"
            rm -f "${old}"
        done
    fi
}

# Per issue #146: preflight for the local Phase 9 path. Returns 0 iff the local
# Ollama daemon at $1 is reachable AND the model $2 is pulled — so the refresh
# can run local Phase 9, or SKIP it gracefully (never failing the chain) exactly
# like the old OLLAMA_API_KEY skip-gate did when the backend isn't there. Return
# codes: 1 = daemon unreachable, 2 = daemon up but model not pulled, 3 = no curl.
phase9_local_ready() {
    local host="$1" model="$2" tags
    command -v curl >/dev/null 2>&1 || return 3
    tags=$(curl -sf -m 5 "${host}/api/tags" 2>/dev/null) || return 1
    grep -qF "${model}" <<<"${tags}" || return 2
    return 0
}

# ─── Step 0: clean derived JSONLs (locked Option A — clean refresh) ──────
if $FULL_RECRAWL; then
    MODE_LABEL='rebuild-with-full-recrawl (full Layer 1 walk + Layer 2 incremental + deletion detection)'
elif $WITH_CRAWLER; then
    MODE_LABEL='rebuild-with-crawler (fetches new per-job pages incrementally; only the IDs not on disk)'
else
    MODE_LABEL='rebuild-from-disk (skip crawler; reuses local per-job data)'
fi
# --backup-only short-circuits everything: runs the backup function (the
# same one --full-recrawl uses) and exits. No chain steps, no cleanup, no
# network. Use to verify the backup mechanism works without committing to
# the destructive --full-recrawl path.
if $BACKUP_ONLY; then
    echo "════════════════════════════════════════════════════════════════"
    echo " imagine-jobs --backup-only ($(date '+%Y-%m-%d %H:%M'))"
    echo " Test mode: runs the backup safety net + exits. No chain runs."
    echo "════════════════════════════════════════════════════════════════"
    backup_raw_data
    backup_phase9_offsite
    echo
    echo "✓ Backup complete. Inspect with:"
    echo "    ls -lh research/filtered_crawl/_backup_*/"
    echo "    ls -lh ../imaginejobs-backups/per_record_phase9.*.jsonl"
    exit 0
fi

# --restore short-circuits the chain too: finds the most recent backup
# under research/filtered_crawl/_backup_*/ and copies its contents back
# over the current raw-data + DB locations. No chain runs. Use after a
# failed --full-recrawl to roll back to the pre-failure state.
if $RESTORE; then
    echo "════════════════════════════════════════════════════════════════"
    echo " imagine-jobs --restore ($(date '+%Y-%m-%d %H:%M'))"
    echo " Restoring raw data + DB from most recent backup."
    echo "════════════════════════════════════════════════════════════════"

    # Find most recent backup (newest mtime first; head -1 takes the top).
    LATEST_BACKUP=$(ls -dt "${ROOT}/research/filtered_crawl/_backup_"*/ 2>/dev/null | head -1 || true)
    if [[ -z "${LATEST_BACKUP}" ]]; then
        echo "ERROR: no backup found in research/filtered_crawl/_backup_*/" >&2
        echo "Backups are auto-created by --full-recrawl (or --backup-only for testing);" >&2
        echo "if there are none on disk, there is nothing to restore from." >&2
        exit 1
    fi
    LATEST_BACKUP="${LATEST_BACKUP%/}"   # strip trailing slash
    echo "  Source: ${LATEST_BACKUP}"
    echo

    if [[ -d "${LATEST_BACKUP}/listing_pages" ]]; then
        rm -rf "${ROOT}/research/filtered_crawl/listing_pages"
        cp -R "${LATEST_BACKUP}/listing_pages" "${ROOT}/research/filtered_crawl/listing_pages"
        echo "  ✓ listing_pages/ restored"
    fi
    if [[ -f "${LATEST_BACKUP}/manifest.json" ]]; then
        cp "${LATEST_BACKUP}/manifest.json" "${ROOT}/research/filtered_crawl/manifest.json"
        echo "  ✓ manifest.json restored"
    fi
    if [[ -f "${LATEST_BACKUP}/deleted_ids.json" ]]; then
        cp "${LATEST_BACKUP}/deleted_ids.json" "${ROOT}/research/filtered_crawl/deleted_ids.json"
        echo "  ✓ deleted_ids.json restored"
    fi
    if [[ -f "${LATEST_BACKUP}/database.sqlite" ]]; then
        cp "${LATEST_BACKUP}/database.sqlite" "${DB_FILE}"
        echo "  ✓ database.sqlite restored"
    fi

    echo
    echo "✓ Restore complete. Your DB is back to the pre-failed-run state;"
    echo "  the web app is fully functional from this point."
    echo
    echo "  If you also want to regenerate the derived JSONLs in pipeline/data/"
    echo "  (e.g. so a future --full-recrawl has a fresh starting point), run:"
    echo "    bin/refresh.sh"
    exit 0
fi

echo "════════════════════════════════════════════════════════════════"
echo " imagine-jobs refresh chain ($(date '+%Y-%m-%d %H:%M'))"
echo " Mode: ${MODE_LABEL}"
echo " Note: this mode WIPES and REGENERATES all derived JSONLs + the SQLite DB."
echo "════════════════════════════════════════════════════════════════"

# Backup raw data + DB before any destructive op when --full-recrawl is set.
# This must happen BEFORE the cleanup below so a backup-failure aborts before
# anything is touched.
if $FULL_RECRAWL; then
    backup_raw_data
fi

# Issue #123: copy the expensive Phase 9 asset out-of-repo on EVERY refresh,
# before the Step 0 wipe below. The wipe no longer deletes it (Change 1), so
# this is the rollback for a freak mid-write corruption, not the primary
# protection.
backup_phase9_offsite

echo
echo "── Cleaning derived JSONLs (clean refresh) ──"
rm -fv \
    "${ROOT}/pipeline/data/lang_phase1/per_record_lang.jsonl" \
    "${ROOT}/pipeline/data/lang_phase1/per_record_requires_languages.jsonl" \
    "${ROOT}/pipeline/data/years_phase2/per_record_years.jsonl" \
    "${ROOT}/pipeline/data/role_phase3/per_record_titles.jsonl" \
    "${ROOT}/pipeline/data/role_phase3/heuristic_classifications.jsonl" \
    "${ROOT}/pipeline/data/tech_phase4/per_record_tech.jsonl" \
    "${ROOT}/pipeline/data/phase5/per_record_dedup.jsonl" \
    "${ROOT}/pipeline/data/phase5/clusters_s1.jsonl" \
    "${ROOT}/pipeline/data/phase5/clusters_s2_t085.jsonl" \
    "${ROOT}/pipeline/data/phase5/per_record_dedup_final.jsonl" \
    "${ROOT}/pipeline/data/tech_phase4/tech_terms_seed.json" \
    2>/dev/null || true

# ⚠ Phase 9 (#57) is a multi-hour Ollama Cloud run (~17k LLM calls, Ollama
# Pro tier) and the single most expensive asset this project owns. Per issue
# #123 its JSONL (pipeline/data/phase9/per_record_phase9.jsonl) is
# DELIBERATELY NOT in the wipe list above: it IS the entire Phase 9 asset and
# is slow + costly to recompute. The extractor (phase9_extract_corpus.py) is
# append-only / skip-seen, so leaving the file in place lets it only ever
# grow — existing rows are never rewritten; new IDs are filled the next time
# Phase 9 runs with Pro. It is also copied out-of-repo by
# backup_phase9_offsite() before this wipe (see above), so even a freak
# mid-write corruption has a rollback.
#
# Preservation is now the DEFAULT — no manual copy-aside dance is needed.
# The one consequence: if you change the Phase 9 extractor CODE and want a
# full re-extract (not a resume), delete the JSONL by hand first —
#   rm pipeline/data/phase9/per_record_phase9.jsonl
# — then run a refresh with OLLAMA_API_KEY set and Ollama Pro active.

# Note: deleted_ids.json (the ghost-job sidecar) is NOT cleaned here. It's
# the authoritative record from the LAST --full-recrawl, and a default
# refresh shouldn't invalidate it. It's only overwritten when --full-recrawl
# runs the Layer 1 walk below.

# ─── Optional: full Layer 1 re-crawl + deletion detection ────────────────
# NOTE: since 2026-08-04 the whole script holds a `caffeinate -i -s -w $$`
# assertion (see near START_TS), which is the real sleep protection and
# covers the gaps between steps too. This per-step wrapper is now belt-and-
# braces, kept because these crawlers are also documented as standalone
# commands. Still doesn't help when the laptop lid closes — that's a hard
# sleep that overrides caffeinate — but does help when the user walks away
# with the lid open.
if $FULL_RECRAWL; then
    banner "Layer 1 full re-crawl (~5-15 min) + ghost-job detection"
    cd "${ROOT}"
    caffeinate -i python3 research/filtered_crawl.py --full
fi

# ─── Optional: per-job crawler (Layer 2, incremental) ────────────────────
if $WITH_CRAWLER; then
    banner "Per-job crawler (Layer 2, incremental — only fetches new IDs)"
    cd "${ROOT}"
    caffeinate -i python3 -u research/filtered_per_job.py 2>&1 \
        | tee -a research/filtered_crawl/run.log
fi

# ─── Phase 1: language detection ─────────────────────────────────────────
banner "Phase 1 — language scan"
run_phase lang_phase1_scan.py

banner "Phase 1 — language apply (requires_languages)"
run_phase lang_phase1_apply.py

# ─── Phase 2: years extraction ───────────────────────────────────────────
banner "Phase 2 — years scan"
run_phase years_phase2_scan.py

# ─── Phase 3: role classification ────────────────────────────────────────
banner "Phase 3 — title strip"
run_phase role_phase3_strip.py

banner "Phase 3 — heuristic classifier"
run_phase role_phase3_classify_heuristic.py

# ─── Phase 4: tech-stack extraction ──────────────────────────────────────
banner "Phase 4 — tech-stack extraction (~5 min)"
run_phase tech_phase4_extract_corpus.py

# ─── Phase 5: dedup (4 chained steps) ────────────────────────────────────
banner "Phase 5 — dedup (1/4) hash"
run_phase dedup_phase5_hash.py

banner "Phase 5 — dedup (2/4) cluster"
run_phase dedup_phase5_cluster.py

banner "Phase 5 — dedup (3/4) minhash (~9 min)"
run_phase dedup_phase5_minhash.py

banner "Phase 5 — dedup (4/4) finalize"
run_phase dedup_phase5_finalize.py

# ─── Phase 9: apply_gate / sponsorship / relocation / ATS gate ──────────
# Hybrid keyword + LLM extractor per issue #57. Resumable: a Ctrl-C / network
# hiccup / quota chunk preserves all already-written rows; re-running picks up
# where it left off.
#
# Backend selection (issue #146):
#   DEFAULT → the LOCAL, keyless model gemma4:12b-it-qat via a localhost Ollama
#     daemon, validated in #135 to match the cloud gpt-oss:120b (recall parity,
#     fewer false positives; findings.md §19.2). No OLLAMA_API_KEY needed.
#   CLOUD (opt-in) → set PHASE9_CLOUD_MODEL (e.g. gpt-oss:120b-cloud) AND export
#     OLLAMA_API_KEY. BOTH are required — a stale key alone does NOT trigger
#     cloud (Pro may be cancelled but the key can linger in the shell).
#
# Whichever backend, the step SKIPS gracefully (never fails the chain) when it
# isn't ready: local daemon down / model not pulled, or cloud opted-in without a
# key. Skip is NON-DESTRUCTIVE thanks to #123 — Step 0 preserves the JSONL and
# the import reads it, so the four phase9 columns (apply_gate / sponsorship /
# relocation / ats_gate_suspected) stay POPULATED for every previously-classified
# row; only never-classified new IDs land NULL (soft signal — the V1 T19
# affordances simply stay hidden for those rows per the empty-state-graceful
# FE-1 contract).
#
# Env overrides: PHASE9_LOCAL_MODEL, PHASE9_LOCAL_HOST, PHASE9_CLOUD_MODEL.
# (num_ctx/timeout/think come from phase9_extract_corpus.py's #135-validated
# local defaults; the local invocation only adds --no-think.)
PHASE9_LOCAL_MODEL="${PHASE9_LOCAL_MODEL:-gemma4:12b-it-qat}"
PHASE9_LOCAL_HOST="${PHASE9_LOCAL_HOST:-http://localhost:11434}"
PHASE9_CLOUD_MODEL="${PHASE9_CLOUD_MODEL:-}"
banner "Phase 9 — apply_gate / sponsorship / relocation / ATS gate (LLM run)"
if [[ -n "${PHASE9_CLOUD_MODEL}" ]]; then
    # Cloud opt-in path — requires a key.
    if [[ -z "${OLLAMA_API_KEY:-}" ]]; then
        echo "  ! PHASE9_CLOUD_MODEL=${PHASE9_CLOUD_MODEL} set but OLLAMA_API_KEY is not —"
        echo "    Ollama Cloud needs a key. SKIPPING Phase 9 (existing rows preserved;"
        echo "    new IDs stay NULL). Export OLLAMA_API_KEY (Pro tier for a full run),"
        echo "    or unset PHASE9_CLOUD_MODEL to use the local model instead."
    else
        echo "  Cloud path: ${PHASE9_CLOUD_MODEL} @ https://ollama.com (OLLAMA_API_KEY set)."
        cd "${ROOT}"
        caffeinate -i "${PIPELINE_PY}" -u pipeline/phase9_extract_corpus.py \
            --host "https://ollama.com" --model "${PHASE9_CLOUD_MODEL}"
    fi
elif phase9_local_ready "${PHASE9_LOCAL_HOST}" "${PHASE9_LOCAL_MODEL}"; then
    # Local path (default, keyless) — the #135-validated config (--no-think).
    echo "  Local path: ${PHASE9_LOCAL_MODEL} @ ${PHASE9_LOCAL_HOST} (keyless, #135-validated)."
    cd "${ROOT}"
    caffeinate -i "${PIPELINE_PY}" -u pipeline/phase9_extract_corpus.py \
        --host "${PHASE9_LOCAL_HOST}" --model "${PHASE9_LOCAL_MODEL}" --no-think
else
    # Local backend not ready → skip gracefully (preserves #123 semantics).
    echo "  ! Local Ollama not ready at ${PHASE9_LOCAL_HOST} (daemon down, or"
    echo "    ${PHASE9_LOCAL_MODEL} not pulled) — SKIPPING Phase 9 extraction."
    echo "    Existing classifications are PRESERVED (the import reads the kept"
    echo "    pipeline/data/phase9/per_record_phase9.jsonl); only never-classified"
    echo "    new IDs stay NULL."
    echo "    To classify locally: start Ollama + run 'ollama pull ${PHASE9_LOCAL_MODEL}',"
    echo "    then re-run this script. (Or set PHASE9_CLOUD_MODEL + OLLAMA_API_KEY for cloud.)"
fi

# ─── Reference seed export ───────────────────────────────────────────────
banner "Tech-terms reference seed (JSON for PHP)"
run_phase tech_phase4_export_seed.py

# ─── Import: artisan command (wipe-and-replace) ──────────────────────────
banner "Import (php artisan imagine:import)"
cd "${ROOT}/web"
php artisan imagine:import

# ─── Done ────────────────────────────────────────────────────────────────
END_TS=$(date +%s)
ELAPSED=$((END_TS - START_TS))
MM=$((ELAPSED / 60))
SS=$((ELAPSED % 60))

if $FULL_RECRAWL; then
    SUMMARY_MODE='rebuild-with-full-recrawl'
elif $WITH_CRAWLER; then
    SUMMARY_MODE='rebuild-with-crawler'
else
    SUMMARY_MODE='rebuild-from-disk'
fi

# ─── Capture new DB state for the delta block + next run ─────────────────
NEW_TOTAL=""
NEW_ACTIVE=""
NEW_DELETED=""
if command -v sqlite3 >/dev/null 2>&1 && [[ -f "${DB_FILE}" ]]; then
    NEW_TOTAL=$(sqlite3 "${DB_FILE}" "SELECT COUNT(*) FROM listings;" 2>/dev/null || true)
    NEW_ACTIVE=$(sqlite3 "${DB_FILE}" "SELECT COUNT(*) FROM listings WHERE is_deleted = 0;" 2>/dev/null || true)
    NEW_DELETED=$(sqlite3 "${DB_FILE}" "SELECT COUNT(*) FROM listings WHERE is_deleted = 1;" 2>/dev/null || true)
fi

# Persist the new state for the next run's delta computation.
if [[ -n "${NEW_TOTAL}" ]]; then
    mkdir -p "$(dirname "${STATE_FILE}")"
    python3 -c "
import datetime, json
state = {
    'timestamp': datetime.datetime.now().isoformat(timespec='seconds'),
    'mode': '${SUMMARY_MODE}',
    'total': int('${NEW_TOTAL}'),
    'active': int('${NEW_ACTIVE}'),
    'deleted': int('${NEW_DELETED}'),
}
open('${STATE_FILE}', 'w').write(json.dumps(state, indent=2))
" 2>/dev/null || true
fi

# Source-side delta (only meaningful when --full-recrawl was used).
SRC_NEW=""
SRC_DELETIONS=""
if $FULL_RECRAWL && [[ -f "${ROOT}/research/filtered_crawl/manifest.json" ]]; then
    SRC_NEW=$(python3 -c "import json; print(json.load(open('${ROOT}/research/filtered_crawl/manifest.json')).get('new_job_ids_discovered_this_run', ''))" 2>/dev/null || true)
    SRC_DELETIONS=$(python3 -c "import json; print(json.load(open('${ROOT}/research/filtered_crawl/manifest.json')).get('deletions_detected_this_run', ''))" 2>/dev/null || true)
fi

# Helper to format signed deltas: +47, -3, 0.
fmt_delta() {
    local n=$1
    if [[ $n -gt 0 ]]; then printf "+%d" "$n"
    elif [[ $n -lt 0 ]]; then printf "%d" "$n"
    else printf "0"; fi
}

echo
echo "════════════════════════════════════════════════════════════════"
printf " ✓ refresh complete in %dm%02ds (mode: %s)\n" "${MM}" "${SS}" "${SUMMARY_MODE}"

# Run-over-run DB delta — always shown if we have prior state.
if [[ -n "${PREV_TOTAL}" && -n "${NEW_TOTAL}" ]]; then
    DELTA_TOTAL=$((NEW_TOTAL - PREV_TOTAL))
    DELTA_ACTIVE=$((NEW_ACTIVE - PREV_ACTIVE))
    DELTA_DELETED=$((NEW_DELETED - PREV_DELETED))
    echo
    echo " DB row count change vs last refresh (${PREV_TIMESTAMP}):"
    printf "   listings:         %s → %s  (%s)\n" "${PREV_TOTAL}" "${NEW_TOTAL}" "$(fmt_delta "${DELTA_TOTAL}")"
    printf "   active:           %s → %s  (%s)\n" "${PREV_ACTIVE}" "${NEW_ACTIVE}" "$(fmt_delta "${DELTA_ACTIVE}")"
    printf "   is_deleted=true:  %s → %s  (%s)\n" "${PREV_DELETED}" "${NEW_DELETED}" "$(fmt_delta "${DELTA_DELETED}")"
elif [[ -n "${NEW_TOTAL}" ]]; then
    echo
    echo " (No prior refresh state on disk — this run's totals saved as baseline."
    echo "  Run-over-run delta will appear on the next refresh.)"
fi

# Source-side delta — only when --full-recrawl was used.
if $FULL_RECRAWL && [[ -n "${SRC_NEW}" ]]; then
    echo
    echo " Source-side delta (this --full-recrawl, vs last full walk):"
    printf "   + %s new jobs discovered in Layer 1 walk\n" "${SRC_NEW}"
    printf "   - %s jobs detected as removed from source (flagged is_deleted=true)\n" "${SRC_DELETIONS}"
elif ! $FULL_RECRAWL; then
    echo
    echo " (Source-side delta requires --full-recrawl. This run did not walk Layer 1."
    echo "  Run \`bin/refresh.sh --full-recrawl\` to detect new jobs + deletions.)"
fi

echo "════════════════════════════════════════════════════════════════"
