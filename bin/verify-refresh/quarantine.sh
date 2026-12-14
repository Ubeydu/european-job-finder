#!/usr/bin/env bash
# Move raw per-job HTML in and out of quarantine WITHOUT deleting it.
#
#   bin/verify-refresh/quarantine.sh status
#   bin/verify-refresh/quarantine.sh hold-all
#   bin/verify-refresh/quarantine.sh restore-all      # <- the rollback
#   bin/verify-refresh/quarantine.sh hold    <id-file>
#   bin/verify-refresh/quarantine.sh restore <id-file>
#   bin/verify-refresh/quarantine.sh purge            # IRREVERSIBLE
#
# Quarantine is `mv` within the same filesystem, so it is instant, needs no
# extra disk, and reverses exactly. Nothing here deletes anything except
# `purge`, which asks first.
#
# Context: the raw .html archive was retired on 2026-08-03 (findings.md §25).
# It was 49,915 files / 7.07 GB and nothing ever read its contents — its only
# live function was being half the crawler's cache-hit predicate, which now
# keys on the .json alone. The files sit in quarantine until a full
# --full-recrawl has proven the crawler behaves at scale, then `purge`.
#
# ⚠ The crawler in THIS branch/commit must be the JSON-keyed one. Running an
# older bin/refresh.sh --full-recrawl while HTML is quarantined makes every
# live target look like a cache miss and re-downloads the entire corpus.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PERJOB="${ROOT}/research/filtered_crawl/per_job"
QUAR="${ROOT}/research/filtered_crawl/_html_quarantine"
MODE="${1:?usage: quarantine.sh status|hold-all|restore-all|hold <file>|restore <file>|purge}"

mkdir -p "$QUAR"

move_all() { # $1=src $2=dst
  python3 - "$1" "$2" <<'PY'
import os, sys, time
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
names = [e.name for e in os.scandir(src) if e.name.endswith('.html')]
t0 = time.time()
for n in names:
    os.rename(os.path.join(src, n), os.path.join(dst, n))
print(f"  moved {len(names):,} html files in {time.time()-t0:.1f}s")
PY
}

move_listed() { # $1=id-file $2=src $3=dst
  local moved=0 missing=0
  while read -r id; do
    [[ -z "$id" ]] && continue
    if [[ -f "$2/${id}.html" ]]; then mv "$2/${id}.html" "$3/${id}.html"; moved=$((moved+1))
    else missing=$((missing+1)); fi
  done < "$1"
  echo "  moved ${moved} (${missing} not present)"
}

case "$MODE" in
  status)
    echo "per_job    html: $(ls "$PERJOB" | grep -c '\.html$' || true)"
    echo "per_job    json: $(ls "$PERJOB" | grep -c '\.json$' || true)"
    echo "quarantine html: $(ls "$QUAR" 2>/dev/null | grep -c '\.html$' || true)"
    echo "quarantine path: ${QUAR}"
    ;;
  hold-all)    move_all "$PERJOB" "$QUAR" ;;
  restore-all) move_all "$QUAR" "$PERJOB" ;;
  hold)        move_listed "${2:?need an id file}" "$PERJOB" "$QUAR" ;;
  restore)     move_listed "${2:?need an id file}" "$QUAR" "$PERJOB" ;;
  purge)
    n=$(ls "$QUAR" 2>/dev/null | grep -c '\.html$' || true)
    echo "About to PERMANENTLY delete ${n} quarantined html files from:"
    echo "  ${QUAR}"
    echo
    echo "This is irreversible. For jobs no longer on the board these are the"
    echo "only copies. Do this only after a --full-recrawl has passed."
    read -r -p "Type DELETE to confirm: " ans
    [[ "$ans" == "DELETE" ]] || { echo "aborted"; exit 1; }
    rm -rf "$QUAR"
    echo "purged."
    ;;
  *) echo "unknown mode: $MODE" >&2; exit 2 ;;
esac
