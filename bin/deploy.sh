#!/usr/bin/env bash
# bin/deploy.sh — one-command deploy of the imagine-jobs web app to Fly.io.
#
# Ships the working tree (code + the baked web/database/database.sqlite) to the
# Fly app `european-job-finder` (https://jobs.ubeyd.dev) via `fly deploy`, then
# re-warms the results cache. Mirrors bin/refresh.sh's one-command style.
#
# By default it runs `npm run build` first, so the deployed front-end always
# matches your working tree (WYSIWYG) and you can't forget it. --no-build skips
# the build (data-only deploy, or when the front-end is unchanged).
#
# `fly deploy` ships the WORKING TREE, not git — committing/merging is separate
# repo hygiene, independent of what gets deployed.
#
# Usage:
#   bin/deploy.sh                 # full deploy: npm run build + fly deploy + re-warm
#   bin/deploy.sh --no-build      # skip the front-end build (data-only / FE unchanged)
#   bin/deploy.sh --attempts=3    # retry the deploy up to N times (default 2)
#   bin/deploy.sh --no-warm       # skip the post-deploy re-warm curl
#   bin/deploy.sh --help
#
# Exit codes: 0 success · 1 deploy failed · 2 invalid args / preflight failure.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
WEB="${ROOT}/web"
DB_FILE="${WEB}/database/database.sqlite"
APP="european-job-finder"
WARM_URL="https://jobs.ubeyd.dev/"

DO_BUILD=true
DO_WARM=true
ATTEMPTS=2

for arg in "$@"; do
    case "$arg" in
        --no-build)   DO_BUILD=false ;;
        --no-warm)    DO_WARM=false ;;
        --attempts=*) ATTEMPTS="${arg#*=}" ;;
        -h|--help)    sed -n '2,21p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "ERROR: unknown argument: ${arg} (see --help)" >&2; exit 2 ;;
    esac
done

# ─── Preflight ──────────────────────────────────────────────────────────
if ! command -v fly >/dev/null 2>&1; then
    echo "ERROR: flyctl not found on PATH. Install: https://fly.io/docs/flyctl/install/" >&2
    exit 2
fi
if [[ ! -f "${WEB}/fly.toml" ]]; then
    echo "ERROR: ${WEB}/fly.toml not found — run from the imaginejobs repo." >&2
    exit 2
fi
if [[ ! -f "${DB_FILE}" ]]; then
    echo "ERROR: ${DB_FILE} not found. Run bin/refresh.sh first to build the DB." >&2
    exit 2
fi

# Show exactly what we're about to ship (no surprises).
DB_SIZE="$(du -h "${DB_FILE}" 2>/dev/null | cut -f1)"
DB_ACTIVE=""
if command -v sqlite3 >/dev/null 2>&1; then
    DB_ACTIVE="$(sqlite3 "${DB_FILE}" "SELECT COUNT(*) FROM listings WHERE is_deleted = 0;" 2>/dev/null || true)"
fi
echo "════════════════════════════════════════════════════════════════"
echo " imagine-jobs deploy → Fly app '${APP}'"
echo " Shipping DB: ${DB_SIZE}${DB_ACTIVE:+, ${DB_ACTIVE} active listings}"
echo " Front-end build: $($DO_BUILD && echo 'yes (npm run build)' || echo 'skipped (--no-build)')"
echo "════════════════════════════════════════════════════════════════"

# ─── Front-end build (default ON; WYSIWYG, so stale assets can't ship) ───
if $DO_BUILD; then
    echo
    echo "── npm run build ──"
    (cd "${WEB}" && npm run build)
fi

# ─── Deploy (with transient-failure retry) ──────────────────────────────
echo
echo "── fly deploy (up to ${ATTEMPTS} attempt(s)) ──"
n=1
until (cd "${WEB}" && fly deploy); do
    if [[ "${n}" -ge "${ATTEMPTS}" ]]; then
        echo "✗ fly deploy failed after ${ATTEMPTS} attempt(s)." >&2
        echo "  Production is unchanged (a failed build is never released)." >&2
        exit 1
    fi
    n=$((n + 1))
    echo "  Deploy failed; retrying (attempt ${n}/${ATTEMPTS}) in 10s..." >&2
    sleep 10
done

# ─── Re-warm the results cache ──────────────────────────────────────────
# A fresh image ships an empty results cache; the first hit re-runs the scorer
# once (won't 504 — prod timeouts are 300s), subsequent hits are instant.
# See deployment-directions.md §12.1.
if $DO_WARM; then
    echo
    echo "── Re-warming ${WARM_URL} ──"
    CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 300 "${WARM_URL}" || echo 000)"
    echo "  HTTP ${CODE}"
    if [[ "${CODE}" != "200" ]]; then
        echo "  ⚠ expected HTTP 200 — check the app at ${WARM_URL}" >&2
    fi
fi

echo
echo "✓ deploy complete. Live: ${WARM_URL}"
