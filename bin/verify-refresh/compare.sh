#!/usr/bin/env bash
# Compare two snapshots and apply the determinism pass criteria.
#
#   bin/verify-refresh/compare.sh <labelA> <labelB>
#
# Exits 0 when every corpus-bearing artifact is byte-identical, 1 otherwise.
#
# Runtime tables (cache/sessions/jobs) and the per_job html count are EXPECTED
# to move — the app writes to cache, the import re-migrates those tables, and
# the html count changes whenever files are quarantined. They're reported but
# never fail the run. Everything else must match exactly.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DIR="${SNAPSHOT_DIR:-${ROOT}/research/filtered_crawl/_snapshots}"
A="${DIR}/snap-${1:?usage: compare.sh <labelA> <labelB>}.txt"
B="${DIR}/snap-${2:?usage: compare.sh <labelA> <labelB>}.txt"

for f in "$A" "$B"; do
  [[ -f "$f" ]] || { echo "missing snapshot: $f" >&2; exit 2; }
done

IGNORE='^(cache|cache_locks|sessions|jobs|job_batches|failed_jobs|migrations|users|password_reset_tokens)$|^html files$'

python3 - "$A" "$B" "$IGNORE" <<'PY'
import re, sys
a_path, b_path, ignore_re = sys.argv[1], sys.argv[2], sys.argv[3]
ignore = re.compile(ignore_re)

def parse(p):
    rows = {}
    for line in open(p):
        line = line.rstrip("\n")
        if not line or line.startswith('#'):
            continue
        # Inventory lines are "<name> files: <count>" — key on the NAME.
        # An earlier version keyed on the last whitespace-separated field,
        # which made the COUNT the key, so a changed count looked like two
        # unrelated artifacts appearing and disappearing.
        if ': ' in line:
            k, v = line.rsplit(': ', 1)
            rows[k.strip()] = (v.strip(), '')
            continue
        parts = line.split()
        if len(parts) >= 3:
            rows[parts[-1]] = (parts[0], parts[1])
    return rows

A, B = parse(a_path), parse(b_path)
keys = sorted(set(A) | set(B))
hard, soft = [], []
for k in keys:
    if A.get(k) == B.get(k):
        continue
    (soft if ignore.match(k) else hard).append((k, A.get(k), B.get(k)))

print(f"compared {len(keys)} artifacts")
if soft:
    print("\n-- expected-to-differ (ignored) --")
    for k, va, vb in soft:
        print(f"   {k}: {va} -> {vb}")
if hard:
    print(f"\n!! {len(hard)} MISMATCH(ES) — investigate before proceeding")
    for k, va, vb in hard:
        print(f"   {k}\n       A: {va}\n       B: {vb}")
    sys.exit(1)
print("\nPASS: every corpus-bearing artifact is byte-identical")
PY
