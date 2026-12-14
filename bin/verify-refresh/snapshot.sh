#!/usr/bin/env bash
# Fingerprint every pipeline-derived artifact so two refreshes can be compared
# byte-for-byte.
#
#   bin/verify-refresh/snapshot.sh <label>
#
# Writes research/filtered_crawl/_snapshots/snap-<label>.txt (gitignored).
#
# Why this exists: bin/refresh.sh is deterministic — two runs over identical
# source data produce identical derived JSONLs and an identical DB. That was a
# documented claim for months but had never been tested; it was first verified
# on 2026-08-03 (findings.md §25). Once you can PROVE determinism, any diff
# after a change becomes attributable to that change instead of to noise, which
# is what makes a controlled experiment on the pipeline possible at all.
#
# Typical use:
#   snapshot.sh before      # capture
#   ...make a change...
#   bin/refresh.sh
#   snapshot.sh after
#   compare.sh before after
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUTDIR="${SNAPSHOT_DIR:-${ROOT}/research/filtered_crawl/_snapshots}"
DB="${ROOT}/web/database/database.sqlite"
LABEL="${1:?usage: snapshot.sh <label>}"

mkdir -p "$OUTDIR"
OUT="${OUTDIR}/snap-${LABEL}.txt"

# The 11 files Step 0 of bin/refresh.sh wipes + regenerates, plus the
# PRESERVED Phase 9 JSONL — included as a tripwire, because a rebuild-from-disk
# must NOT change it (#123 preservation).
DERIVED=(
  "pipeline/data/lang_phase1/per_record_lang.jsonl"
  "pipeline/data/lang_phase1/per_record_requires_languages.jsonl"
  "pipeline/data/years_phase2/per_record_years.jsonl"
  "pipeline/data/role_phase3/per_record_titles.jsonl"
  "pipeline/data/role_phase3/heuristic_classifications.jsonl"
  "pipeline/data/tech_phase4/per_record_tech.jsonl"
  "pipeline/data/phase5/per_record_dedup.jsonl"
  "pipeline/data/phase5/clusters_s1.jsonl"
  "pipeline/data/phase5/clusters_s2_t085.jsonl"
  "pipeline/data/phase5/per_record_dedup_final.jsonl"
  "pipeline/data/tech_phase4/tech_terms_seed.json"
  "pipeline/data/phase9/per_record_phase9.jsonl"
)

{
  echo "# snapshot: ${LABEL}"
  echo
  echo "## derived artifacts (sha256  lines  path)"
  for rel in "${DERIVED[@]}"; do
    f="${ROOT}/${rel}"
    if [[ -f "$f" ]]; then
      printf '%s  %8d  %s\n' \
        "$(shasum -a 256 "$f" | cut -d' ' -f1)" \
        "$(wc -l < "$f" | tr -d ' ')" \
        "$rel"
    else
      printf '%-64s  %8s  %s\n' "MISSING" "-" "$rel"
    fi
  done

  echo
  echo "## sqlite per-table dump hashes"
  for t in $(sqlite3 "$DB" "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"); do
    # FTS5 shadow tables are rebuilt wholesale and their internal page layout
    # is not byte-stable across rebuilds; hash their row COUNT instead.
    case "$t" in
      *_data|*_idx|*_docsize|*_config)
        printf '%-64s  %8s  %s\n' "(count-only)" "$(sqlite3 "$DB" "SELECT COUNT(*) FROM \"$t\";")" "$t"
        ;;
      *)
        printf '%s  %8s  %s\n' \
          "$(sqlite3 "$DB" ".dump \"$t\"" | shasum -a 256 | cut -d' ' -f1)" \
          "$(sqlite3 "$DB" "SELECT COUNT(*) FROM \"$t\";")" \
          "$t"
        ;;
    esac
  done

  echo
  echo "## per_job inventory"
  printf 'json files: %s\n' "$(ls "${ROOT}/research/filtered_crawl/per_job" | grep -c '\.json$' || true)"
  printf 'html files: %s\n' "$(ls "${ROOT}/research/filtered_crawl/per_job" | grep -c '\.html$' || true)"
} > "$OUT"

echo "wrote ${OUT}"
