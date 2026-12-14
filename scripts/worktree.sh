#!/bin/bash
set -euo pipefail

# =============================================================================
# Parallel Worktree Session Manager for imaginejobs
#
# Creates git worktrees with symlinked gitignored dirs (data, vendor,
# node_modules, SQLite DB) and isolated PHP+Vite servers on unique ports,
# so you can run multiple Claude/Codex sessions on different branches without
# colliding.
#
# Usage:
#   ./scripts/worktree.sh create <branch-name> <issue-number>
#   ./scripts/worktree.sh destroy <branch-name>
#   ./scripts/worktree.sh list
#   ./scripts/worktree.sh status            (run from inside a worktree)
#
# Main repo stays on defaults (PHP 8000, Vite 5173).
# Parallel sessions use offset ports (PHP 8001, Vite 5174, etc.).
#
# Prerequisites: tmux, gh CLI, code (VS Code launcher, optional).
# macOS only (uses sed -i '' syntax).
#
# SEE docs/git-discipline.md FOR CRITICAL WARNINGS about the symlink approach.
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PARENT_DIR="$(dirname "$PROJECT_DIR")"
PROJECT_NAME="imaginejobs"

# Default ports for main checkout
BASE_PHP_PORT=8000
BASE_VITE_PORT=5173

# --- Helpers -----------------------------------------------------------------

usage() {
    cat <<EOF
Parallel Worktree Manager for imaginejobs

Usage: $0 {create|destroy|list|status} [branch-name] [issue-number]

Commands:
  create <branch> <issue>            Create a worktree on <branch> for issue <issue>
  destroy <branch> [--force-data-loss]
                                     Stop servers, remove worktree, sync main, delete branch.
                                     If untracked files exist under pipeline/data/, prompts
                                     before deleting (or copies them to main on [c]).
                                     --force-data-loss bypasses the prompt — files lost.
  list                               Show active worktree sessions with ports + HTTP status
  status                             Print the current worktree's metadata (run from inside)

Examples:
  $0 create feature/backend-query-layer-59 59
  $0 destroy feature/backend-query-layer-59
  $0 destroy feature/scratch-test --force-data-loss
  $0 list
  $0 status

Prerequisites:
  tmux        (brew install tmux)
  gh          (GitHub CLI)
  code        (VS Code, optional)

⚠ Symlink footgun: worktrees share the SQLite DB and pipeline data dirs with
main. Migrations, seeds, refresh.sh, and pipeline-script writes affect every
worktree. See docs/git-discipline.md "Worktrees" section for full guidance.
EOF
    exit 1
}

slug_from_branch() {
    local branch="$1"
    local slug="${branch#feature/}"
    slug="${slug#fix/}"
    slug="${slug#chore/}"
    slug="${slug#docs/}"
    slug="${slug#hotfix/}"
    echo "$slug"
}

worktree_path() {
    local branch="$1"
    local slug; slug=$(slug_from_branch "$branch")
    echo "${PARENT_DIR}/${PROJECT_NAME}-wt-${slug}"
}

tmux_session_name() {
    local branch="$1"
    local slug; slug=$(slug_from_branch "$branch")
    echo "${PROJECT_NAME}-wt-${slug}"
}

# Allocate the lowest unused port offset (1, 2, 3, ...) by scanning existing
# .parallel-meta files for taken PHP ports. Echoes the offset.
allocate_offset() {
    local used_php_ports=()
    if compgen -G "${PARENT_DIR}/${PROJECT_NAME}-wt-*/.parallel-meta" >/dev/null 2>&1; then
        for meta in "${PARENT_DIR}/${PROJECT_NAME}-wt-"*/.parallel-meta; do
            [[ -f "$meta" ]] || continue
            local p
            p=$(grep "^PHP_PORT=" "$meta" 2>/dev/null | cut -d= -f2 || true)
            [[ -n "$p" ]] && used_php_ports+=("$p")
        done
    fi

    local offset=1
    while true; do
        local candidate=$((BASE_PHP_PORT + offset))
        local taken=false
        for u in "${used_php_ports[@]:-}"; do
            if [[ "$u" == "$candidate" ]]; then
                taken=true
                break
            fi
        done
        if [[ "$taken" == false ]]; then
            echo "$offset"
            return
        fi
        offset=$((offset + 1))
        if [[ $offset -gt 50 ]]; then
            echo "Error: could not find a free port offset (1-50 all taken)." >&2
            exit 1
        fi
    done
}

# Detect real files under <worktree>/pipeline/data/ that don't exist at the
# same relative path in main. These are "orphans-to-main" — files that were
# created in the worktree post-setup and exist ONLY in the worktree, because
# scripts/worktree.sh symlinks pipeline/data/ per-file (not whole-dir) at
# create-time. `git worktree remove --force` would permanently delete them.
# See #109 for the incident this guards against.
#
# Args: $1 = absolute worktree directory path
# Output: one orphan-file path per line, RELATIVE to worktree root (so callers
#         can join with $PROJECT_DIR to get the matching main path, or with
#         the worktree path to get the source file).
#         Empty output ⇒ no orphans (safe to destroy).
#
# Notes:
#   - `find -type f` does NOT follow symlinks by default, so the per-file
#     symlinks created by Step 2 of cmd_create are skipped automatically.
#   - Broken symlinks (target file deleted) also fail `-type f`, so they're
#     skipped — they couldn't be recovered anyway.
find_pipeline_data_orphans() {
    local worktree="$1"
    local data_dir="${worktree}/pipeline/data"
    [[ -d "$data_dir" ]] || return 0

    while IFS= read -r f; do
        local rel="${f#"${worktree}"/}"
        local main_path="${PROJECT_DIR}/${rel}"
        if [[ ! -e "$main_path" ]]; then
            echo "$rel"
        fi
    done < <(find "$data_dir" -type f 2>/dev/null)
}

# Bytes → human-readable size string (B / KB / MB / GB). Integer math only;
# good enough for the orphan-display use case (no need for 1.4 MB precision).
format_size() {
    local b=$1
    if   (( b < 1024 ));       then echo "${b}B"
    elif (( b < 1048576 ));    then echo "$((b / 1024))KB"
    elif (( b < 1073741824 )); then echo "$((b / 1048576))MB"
    else                            echo "$((b / 1073741824))GB"
    fi
}

# Render a list of orphan rel-paths with size + mtime, sorted newest-first.
# Used by cmd_destroy when find_pipeline_data_orphans returns ≥1 entry.
#
# Args: $1 = absolute worktree directory path (orphan paths are relative to it)
#       remaining args = orphan rel-paths (typically from find_pipeline_data_orphans)
# Output: indented lines, one per orphan, with mtime-descending order.
#
# Why mtime-descending: in the precipitating incident (#109), the freshly-
# extracted JSONL was the file the user cared about, and it was also the
# newest. Listing newest first surfaces "the thing you just made" at the top.
display_pipeline_data_orphans() {
    local worktree="$1"
    shift
    local rel
    {
        for rel in "$@"; do
            local f="${worktree}/${rel}"
            [[ -f "$f" ]] || continue
            # macOS stat: %m = mtime epoch, %z = size in bytes
            local mtime_epoch size_bytes
            mtime_epoch=$(stat -f '%m' "$f" 2>/dev/null || echo 0)
            size_bytes=$(stat -f '%z' "$f" 2>/dev/null || echo 0)
            # Emit "<epoch> <TAB> <formatted-line>" so we can sort numerically
            # on the first field, then strip it.
            printf '%s\t  %s    %s    %s\n' \
                "$mtime_epoch" \
                "$rel" \
                "$(format_size "$size_bytes")" \
                "$(date -r "$mtime_epoch" '+%Y-%m-%d %H:%M' 2>/dev/null || echo '?')"
        done
    } | sort -nr | cut -f2-
}

# --- Pre-flight checks -------------------------------------------------------

check_not_in_worktree() {
    if [[ "$PROJECT_DIR" =~ ${PROJECT_NAME}-wt- ]]; then
        echo "Error: this script must be run from the main repo, not from a worktree." >&2
        echo "       Current location: $PROJECT_DIR" >&2
        exit 1
    fi
}

check_prereqs() {
    command -v tmux >/dev/null 2>&1     || { echo "Error: tmux is required. Install with: brew install tmux"; exit 1; }
    command -v gh >/dev/null 2>&1       || { echo "Error: gh CLI is required."; exit 1; }
    command -v git >/dev/null 2>&1      || { echo "Error: git is required."; exit 1; }
    command -v composer >/dev/null 2>&1 || { echo "Error: composer is required (issue #90: vendor/ is real-copied per worktree to avoid autoloader corruption)."; exit 1; }
}

# Idempotently append worktree-related patterns to main's .git/info/exclude.
# Per-worktree info/exclude files at .git/worktrees/<wt>/info/exclude are NOT
# honored by git; only the shared <main>/.git/info/exclude is.
# These patterns hide cosmetic noise from `git status` in worktrees:
#   - worktree metadata files (.parallel-meta, WORKTREE_README.md)
#   - symlinks to gitignored dirs (.gitignore uses trailing-slash form which
#     only matches directories, not symlinks-to-directories — so the symlinks
#     created by this script need the no-trailing-slash form to be hidden)
# Effect on main: no-op (no symlinks at these paths in main; real dirs are
# already matched by the project .gitignore's trailing-slash patterns).
ensure_main_exclude_patterns() {
    local exclude_file="${PROJECT_DIR}/.git/info/exclude"
    local marker="# --- Added by scripts/worktree.sh ---"
    if [[ -f "$exclude_file" ]] && grep -qF "$marker" "$exclude_file"; then
        return 0
    fi
    mkdir -p "$(dirname "$exclude_file")"
    cat >> "$exclude_file" <<'EXCLUDE'

# --- Added by scripts/worktree.sh ---
# Hide cosmetic noise from worktree creation. Main has real directories at these
# paths (matched by project .gitignore with trailing-slash patterns). The
# no-trailing-slash variants below also match SYMLINK FILES at these paths,
# which is what worktrees create. Effect: main is unchanged (already matched);
# worktree symlinks stop appearing as untracked.
.parallel-meta
WORKTREE_README.md
pipeline/venv
research/filtered_crawl
research/raw
research/relevance_probe
research/tactical_sample
web/vendor
web/node_modules
web/database/database.sqlite
EXCLUDE
    echo "  appended worktree-related patterns to ${exclude_file}"
}

# --- Mode: create ------------------------------------------------------------

cmd_create() {
    local branch="${1:?branch name required}"
    local issue="${2:?issue number required}"

    check_not_in_worktree
    check_prereqs

    local worktree; worktree=$(worktree_path "$branch")
    local session; session=$(tmux_session_name "$branch")
    local slug; slug=$(slug_from_branch "$branch")

    if [[ -d "$worktree" ]]; then
        echo "Error: worktree directory already exists: $worktree" >&2
        echo "       Run: $0 destroy $branch  (then retry)" >&2
        exit 1
    fi

    local offset; offset=$(allocate_offset)
    local php_port=$((BASE_PHP_PORT + offset))
    local vite_port=$((BASE_VITE_PORT + offset))

    echo "Creating worktree for issue #${issue}..."
    echo "  Branch:         ${branch}"
    echo "  Directory:      ${worktree}"
    echo "  PHP port:       ${php_port}"
    echo "  Vite port:      ${vite_port}"
    echo "  tmux session:   ${session}"
    echo ""

    # Step 0: Ensure main's .git/info/exclude has the worktree noise patterns
    # (idempotent — only writes if marker comment is absent)
    ensure_main_exclude_patterns

    # Step 1: git worktree add (branch from latest origin/main, not stale local main)
    echo "[1/9] git worktree add ${worktree} -b ${branch} (from latest origin/main)"
    git fetch origin main
    git branch --no-track "$branch" origin/main
    git worktree add "$worktree" "$branch"

    # Step 2: Symlink gitignored data + research dirs from main
    # IMPORTANT: pipeline/data exists in the worktree as a real tracked
    # directory (because each phase subdir has a tracked .gitignore file).
    # A bare `ln -sf <main>/pipeline/data <worktree>/pipeline/data` would
    # create a wrong NESTED symlink at <worktree>/pipeline/data/data instead
    # of replacing the dir. So pipeline/data needs per-file symlinking; the
    # other dirs (which are wholly gitignored in main) can use bare dir-level
    # symlinks because they don't exist in the worktree's checkout.
    echo "[2/9] Symlinking gitignored data from main..."

    # Per-file symlinks for pipeline/data (handles the tracked-.gitignore
    # subdirs without disturbing them)
    local data_count=0
    while IFS= read -r f; do
        local rel="${f#${PROJECT_DIR}/}"
        local target="${worktree}/${rel}"
        if [[ ! -e "$target" ]]; then
            mkdir -p "$(dirname "$target")"
            ln -sf "$f" "$target"
            data_count=$((data_count + 1))
        fi
    done < <(find "${PROJECT_DIR}/pipeline/data" -type f 2>/dev/null)
    echo "  pipeline/data: ${data_count} files symlinked"

    # Bare dir symlinks for wholly-gitignored dirs
    ln -sf "${PROJECT_DIR}/pipeline/venv" "${worktree}/pipeline/venv"
    ln -sf "${PROJECT_DIR}/research/filtered_crawl" "${worktree}/research/filtered_crawl"
    [[ -d "${PROJECT_DIR}/research/raw" ]] && ln -sf "${PROJECT_DIR}/research/raw" "${worktree}/research/raw" || true
    [[ -d "${PROJECT_DIR}/research/tactical_sample" ]] && ln -sf "${PROJECT_DIR}/research/tactical_sample" "${worktree}/research/tactical_sample" || true
    [[ -d "${PROJECT_DIR}/research/relevance_probe" ]] && ln -sf "${PROJECT_DIR}/research/relevance_probe" "${worktree}/research/relevance_probe" || true

    # Step 3: Real-copy web/vendor (NOT symlink — see #90) + symlink node_modules.
    # web/vendor MUST be a real per-worktree directory because Composer's autoloader
    # files (vendor/composer/autoload_*.php) get rewritten in place when ANY worktree
    # runs `composer dump-autoload`. If vendor is shared via symlink, that rewrite
    # repoints main + every sibling worktree's `App\…` lookups at whichever worktree
    # ran composer last (silent cross-worktree class-loading; no error). node_modules
    # is safe to share because Node resolves require() paths at runtime, no bake-in.
    echo "[3/9] Real-copying web/vendor from main (~85 MB; per-worktree copy avoids #90 footgun)..."
    if [[ -d "${PROJECT_DIR}/web/vendor" ]]; then
        cp -RL "${PROJECT_DIR}/web/vendor" "${worktree}/web/vendor"
    else
        echo "  warn: ${PROJECT_DIR}/web/vendor doesn't exist (run 'composer install' in main first)"
    fi
    echo "  Symlinking web/node_modules from main..."
    if [[ -d "${PROJECT_DIR}/web/node_modules" ]]; then
        ln -sf "${PROJECT_DIR}/web/node_modules" "${worktree}/web/node_modules"
    else
        echo "  warn: ${PROJECT_DIR}/web/node_modules doesn't exist (run 'npm install' in main first)"
    fi

    # Step 4: Symlink SQLite DB
    echo "[4/9] Symlinking SQLite DB from main..."
    if [[ -f "${PROJECT_DIR}/web/database/database.sqlite" ]]; then
        ln -sf "${PROJECT_DIR}/web/database/database.sqlite" "${worktree}/web/database/database.sqlite"
    else
        echo "  warn: ${PROJECT_DIR}/web/database/database.sqlite doesn't exist"
        echo "  warn: run bin/refresh.sh in main first to build the DB"
    fi

    # Step 5: Copy .env and adjust APP_URL
    echo "[5/9] Copying .env and adjusting APP_URL for port ${php_port}..."
    if [[ -f "${PROJECT_DIR}/web/.env" ]]; then
        cp "${PROJECT_DIR}/web/.env" "${worktree}/web/.env"
        # macOS sed; replace any APP_URL line with port-specific one
        sed -i '' "s|^APP_URL=.*|APP_URL=http://localhost:${php_port}|" "${worktree}/web/.env"
    else
        echo "  warn: ${PROJECT_DIR}/web/.env doesn't exist; copying .env.example instead"
        cp "${PROJECT_DIR}/web/.env.example" "${worktree}/web/.env"
        sed -i '' "s|^APP_URL=.*|APP_URL=http://localhost:${php_port}|" "${worktree}/web/.env"
    fi

    # Step 6: Regenerate Composer autoloader inside the worktree.
    # Belt-and-suspenders: the cp -RL above already gives us correct relative-path
    # autoload files (composer generates self-relative paths when run from a real
    # vendor location). This re-dump catches any edge case where main's vendor was
    # in a corrupted state (e.g. baked absolute paths from a prior worktree bug).
    # Runs AFTER .env exists because post-autoload-dump triggers package:discover
    # (Artisan), which needs a bootable Laravel env. Ignored if vendor is missing.
    if [[ -d "${worktree}/web/vendor" ]] && [[ ! -L "${worktree}/web/vendor" ]]; then
        echo "[6/9] Regenerating Composer autoloader inside the worktree..."
        ( cd "${worktree}/web" && composer dump-autoload --no-interaction --quiet )
    else
        echo "[6/9] Skipping composer dump-autoload (web/vendor missing or still a symlink)."
    fi

    # Step 7: Write .parallel-meta
    echo "[7/9] Writing .parallel-meta..."
    cat > "${worktree}/.parallel-meta" <<META
ISSUE_NUMBER=${issue}
BRANCH=${branch}
SLUG=${slug}
PHP_PORT=${php_port}
VITE_PORT=${vite_port}
TMUX_SESSION=${session}
MAIN_REPO=${PROJECT_DIR}
CREATED_AT=$(date -u +%Y-%m-%dT%H:%M:%SZ)
META

    # Step 8: Write WORKTREE_README.md with critical warnings
    echo "[8/9] Writing WORKTREE_README.md with critical warnings..."
    write_worktree_readme "$worktree" "$issue" "$branch" "$php_port" "$vite_port" "$session"

    # Step 9: Start tmux session with PHP + Vite servers
    echo "[9/9] Starting tmux session ${session}..."
    tmux new-session -d -s "$session" -c "${worktree}/web" -n "server"
    tmux send-keys -t "${session}:server" "php artisan serve --port=${php_port}" C-m
    tmux new-window -t "$session" -c "${worktree}/web" -n "vite"
    tmux send-keys -t "${session}:vite" "npm run dev -- --port=${vite_port}" C-m

    # Open VS Code if available
    if command -v code >/dev/null 2>&1; then
        echo ""
        echo "Opening VS Code..."
        code "$worktree" || true
    fi

    cat <<EOF

✓ Worktree session ready for issue #${issue}

  Directory:    ${worktree}
  App:          http://localhost:${php_port}
  Vite (HMR):   http://localhost:${vite_port}
  Tmux:         tmux attach -t ${session}
  Branch:       ${branch}

⚠ READ ${worktree}/WORKTREE_README.md before running any DB/pipeline commands.
   The SQLite DB, pipeline data dirs, and web/node_modules are SYMLINKED to main —
   writes through them affect every worktree. web/vendor is a per-worktree real
   copy (issue #90) so composer dump-autoload is safe here.

EOF
}

# Helper to write the in-worktree README with the symlink warnings
write_worktree_readme() {
    local worktree="$1"
    local issue="$2"
    local branch="$3"
    local php_port="$4"
    local vite_port="$5"
    local session="$6"

    cat > "${worktree}/WORKTREE_README.md" <<README
# Worktree: issue #${issue} (\`${branch}\`)

You are inside a parallel git worktree for the imaginejobs project. The main checkout is at \`${PROJECT_DIR}\`.

**Several directories in this worktree are SYMLINKS to main's copies.** Read the critical warnings below before running any command that writes.

## Critical warnings — symlinked resources

### 🚨 The SQLite DB is shared with main

\`web/database/database.sqlite\` is symlinked to main's DB. Any of the following affect EVERY worktree AND main simultaneously:

- \`php artisan migrate\` — schema change applies to the shared DB
- \`php artisan db:seed\` — seed data affects the shared DB
- \`php artisan tinker\` with DB writes
- \`bin/refresh.sh\` — rebuilds the entire DB; **never run this from a worktree**

**Practical rule**: migrations happen in main during FE-1; after that, the schema is stable. Don't \`bin/refresh.sh\` from here.

**Escape hatch** when you need an isolated DB (e.g. testing a competing migration):

\`\`\`bash
rm web/database/database.sqlite
cp ${PROJECT_DIR}/web/database/database.sqlite ./web/database/database.sqlite
\`\`\`

### 🚨 Pipeline + research data dirs are shared with main

These are symlinks. Pipeline scripts that WRITE to these dirs affect every worktree + main:

- \`pipeline/data/\` — derived JSONLs from Phase 1-9 work (note: **per-file** symlinks, see destroy-time caveat below)
- \`research/filtered_crawl/\` — corpus per-job HTML+JSON (~3.6 GB)
- \`research/raw/\`, \`research/tactical_sample/\`, \`research/relevance_probe/\` — raw crawl data
- \`pipeline/venv/\` — shared Python venv (changing pip-installed packages affects main)

**Practical rule**: pipeline scripts (Phase 9 extractor, sampler, etc.) should run from main, not from worktrees. Worktrees are for code work (frontend, backend, doc work, review).

**Destroy-time caveat for \`pipeline/data/\` (issue #109)**: it's per-file-symlinked, not whole-directory-symlinked. Files that existed in main at create-time are symlinks (safe). Files YOU create here from this worktree (e.g. a fresh extractor output) are real files that exist only here. If you destroy this worktree without first copying them to main, they're permanently lost. Since #109, \`scripts/worktree.sh destroy\` detects these orphans before deletion and prompts: \`[c]\` to copy them into main + destroy, \`[d]\` to destroy anyway, \`[x]\` to cancel. Agents calling destroy from a pipe (non-TTY) hit a fail-safe and must pass \`--force-data-loss\` to bypass.

### ℹ️ Composer vendor is a per-worktree real copy (not shared)

\`web/vendor/\` is a real local directory (~85 MB), NOT a symlink to main. This is deliberate (issue #90): Composer's autoloader files bake an absolute filesystem path into \`vendor/composer/autoload_*.php\` whenever \`composer dump-autoload\` runs. If \`vendor/\` were shared, one worktree's composer invocation would silently repoint every other worktree's \`App\\…\` class lookups at itself. Per-worktree copies isolate the autoloader.

You can safely run \`composer dump-autoload\` here without affecting main or sibling worktrees. The PreToolUse hook still blocks \`composer install / update / require / remove\` because dependency *changes* should happen in main (then re-create this worktree to pick them up).

### 🚨 npm packages ARE shared with main (still symlinked)

\`web/node_modules/\` is symlinked to main. Node resolves \`require()\` paths at runtime so there's no baked-path footgun, but \`npm install <pkg>\` would still mutate main's tree.

- \`npm install\` or \`npm install <pkg>\` with a different version affects main

**Practical rule**: change npm dependencies in main only. If this worktree needs different deps:

\`\`\`bash
rm web/node_modules    # remove symlink
npm install            # install fresh in worktree
\`\`\`

## Quick reference

| | |
|---|---|
| Issue | #${issue} |
| Branch | \`${branch}\` |
| App | http://localhost:${php_port} |
| Vite (HMR) | http://localhost:${vite_port} |
| Tmux session | \`${session}\` (attach: \`tmux attach -t ${session}\`) |
| Main repo | \`${PROJECT_DIR}\` |
| Metadata | \`./.parallel-meta\` |

## How to destroy this worktree

From the main checkout (\`${PROJECT_DIR}\`):

\`\`\`bash
./scripts/worktree.sh destroy ${branch}
\`\`\`

Or via Claude:

\`\`\`
/worktree-imaginejobs destroy ${issue}
\`\`\`

## See also

- \`${PROJECT_DIR}/docs/git-discipline.md\` — full git + worktree discipline
- \`${PROJECT_DIR}/CLAUDE.md\` / \`${PROJECT_DIR}/AGENTS.md\` — agent onboarding docs
README
}

# --- Mode: destroy -----------------------------------------------------------

cmd_destroy() {
    # Parse flags (currently just --force-data-loss); accept them in any
    # position relative to the branch name.
    local force_data_loss=false
    local positional=()
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --force-data-loss)
                force_data_loss=true
                shift
                ;;
            *)
                positional+=("$1")
                shift
                ;;
        esac
    done
    set -- "${positional[@]}"

    local branch="${1:?branch name required}"

    check_not_in_worktree

    local worktree; worktree=$(worktree_path "$branch")
    if [[ ! -d "$worktree" ]]; then
        echo "Error: worktree directory not found: $worktree" >&2
        echo "       Run: $0 list  (to see active sessions)" >&2
        exit 1
    fi

    local meta="${worktree}/.parallel-meta"
    local session=""
    local issue=""
    if [[ -f "$meta" ]]; then
        session=$(grep "^TMUX_SESSION=" "$meta" | cut -d= -f2 || true)
        issue=$(grep "^ISSUE_NUMBER=" "$meta" | cut -d= -f2 || true)
    fi

    # Warn if uncommitted changes
    if [[ -n "$(cd "$worktree" && git status --porcelain 2>/dev/null)" ]]; then
        echo "⚠ Worktree has uncommitted changes:"
        (cd "$worktree" && git status --short)
        echo ""
        read -r -p "Destroy anyway? Uncommitted changes will be LOST. (yes/no): " confirm
        if [[ "$confirm" != "yes" ]]; then
            echo "Cancelled."
            exit 1
        fi
    fi

    # Warn if pipeline/data/ orphans exist (#109 — silent data-loss guard).
    # Files created in the worktree's pipeline/data/ post-setup don't exist on
    # main (per-file symlinks); `git worktree remove --force` deletes them.
    local orphan_list orphan_count
    orphan_list=$(find_pipeline_data_orphans "$worktree")
    if [[ -z "$orphan_list" ]]; then
        orphan_count=0
    else
        orphan_count=$(printf '%s\n' "$orphan_list" | wc -l | tr -d ' ')
    fi
    if [[ "$orphan_count" -gt 0 ]]; then
        if [[ "$force_data_loss" == true ]]; then
            # Explicit opt-out — user knows the files will be lost.
            echo ""
            echo "⚠ --force-data-loss: bypassing pipeline/data/ orphan check."
            echo "  ${orphan_count} untracked file(s) will be permanently deleted:"
            # shellcheck disable=SC2086
            display_pipeline_data_orphans "$worktree" $orphan_list
            echo ""
            # fall through to destroy logic below
        elif [[ ! -t 0 ]]; then
            # Non-TTY fail-safe: no human to answer the prompt, so refuse
            # rather than silently default. Agents / CI / piped invocations
            # must either pre-resolve the orphans or pass --force-data-loss.
            echo "" >&2
            echo "ERROR: ${orphan_count} pipeline/data/ orphan file(s) detected but stdin is not a TTY:" >&2
            # shellcheck disable=SC2086
            display_pipeline_data_orphans "$worktree" $orphan_list >&2
            echo "" >&2
            echo "Refusing to destroy — silently losing these files would be the #109 incident again." >&2
            echo "Either run interactively, or pass --force-data-loss to confirm you want to delete them:" >&2
            echo "  $0 destroy ${branch} --force-data-loss" >&2
            exit 1
        else
            echo ""
            echo "⚠ This worktree has ${orphan_count} untracked file(s) under pipeline/data/ that don't exist on main:"
            # shellcheck disable=SC2086
            display_pipeline_data_orphans "$worktree" $orphan_list
            echo ""
            echo "If you destroy now, these files are permanently lost."
            echo ""
            echo "What would you like to do?"
            echo "  [c] Copy these files into main, then destroy (recommended)"
            echo "  [d] Destroy anyway — I don't want these files"
            echo "  [x] Cancel — let me think"
            read -r -p "Choice [c/d/x]: " orphan_choice
        case "$orphan_choice" in
            c|C)
                # Copy orphans into main, then fall through to destroy.
                # Two-phase for atomicity: pre-check for conflicts (any file
                # already at the same path in main), then do the copies. If
                # any conflict is found, abort BEFORE touching main — no
                # partial state. If a copy fails mid-phase, abort + leave
                # the worktree intact so the user can resolve manually.
                local conflicts=""
                local conflict_count=0
                while IFS= read -r rel; do
                    [[ -n "$rel" ]] || continue
                    if [[ -e "${PROJECT_DIR}/${rel}" ]]; then
                        conflicts="${conflicts}  ${rel}"$'\n'
                        conflict_count=$((conflict_count + 1))
                    fi
                done <<< "$orphan_list"

                if [[ "$conflict_count" -gt 0 ]]; then
                    echo ""
                    echo "✗ Cannot copy: ${conflict_count} file(s) already exist at the same path(s) in main:"
                    printf '%s' "$conflicts"
                    echo ""
                    echo "Refusing to overwrite. Resolve manually (delete the main copies, or"
                    echo "use different paths), then re-run the destroy."
                    echo "Worktree preserved."
                    exit 1
                fi

                # No conflicts — perform the copies.
                local copied=0
                while IFS= read -r rel; do
                    [[ -n "$rel" ]] || continue
                    local src="${worktree}/${rel}"
                    local dst="${PROJECT_DIR}/${rel}"
                    mkdir -p "$(dirname "$dst")" || {
                        echo "✗ mkdir failed for: $(dirname "$dst")"
                        echo "Copied ${copied} file(s) before failure. Worktree NOT destroyed —"
                        echo "resolve manually (check disk space + permissions), then re-run."
                        exit 1
                    }
                    if cp -p "$src" "$dst"; then
                        copied=$((copied + 1))
                    else
                        echo "✗ cp failed for: $rel"
                        echo "Copied ${copied} file(s) before failure. Worktree NOT destroyed —"
                        echo "resolve manually (check disk space + permissions), then re-run."
                        exit 1
                    fi
                done <<< "$orphan_list"

                echo "✓ Copied ${copied} orphan file(s) into main. Proceeding with destroy."
                # fall through to destroy logic below
                ;;
            d|D)
                echo "[d] Proceeding with destroy — orphan files will be lost."
                # fall through to destroy logic below
                ;;
            x|X|"")
                echo "[x] Cancelled — worktree preserved. Investigate the orphan files above."
                exit 1
                ;;
            *)
                echo "Unknown choice: '$orphan_choice'. Cancelling for safety."
                exit 1
                ;;
        esac
        fi
    fi

    # Kill tmux session (suppress error if already dead)
    if [[ -n "$session" ]]; then
        echo "Killing tmux session: $session"
        tmux kill-session -t "$session" 2>/dev/null || true
    fi

    # Remove worktree (--force needed because of symlinks)
    echo "Removing worktree: $worktree"
    git worktree remove --force "$worktree"

    # Sync main + delete branch
    echo "Syncing main..."
    git switch main 2>/dev/null || true
    git pull origin main 2>/dev/null || true

    echo "Deleting local branch: $branch"
    if ! git branch -d "$branch" 2>/dev/null; then
        echo "⚠ Branch '$branch' has unmerged commits."
        read -r -p "Force-delete anyway? (Safe if the PR is merged on GitHub.) (yes/no): " confirm
        if [[ "$confirm" == "yes" ]]; then
            git branch -D "$branch"
        else
            echo "Skipped branch deletion. Run manually: git branch -D $branch"
        fi
    fi

    echo ""
    echo "✓ Session for issue #${issue:-?} destroyed."
}

# --- Mode: list --------------------------------------------------------------

cmd_list() {
    check_not_in_worktree

    local found=0
    printf "%-6s  %-50s  %-6s  %-6s  %-10s  %s\n" "ISSUE" "BRANCH" "PHP" "VITE" "STATUS" "TMUX"
    printf "%-6s  %-50s  %-6s  %-6s  %-10s  %s\n" "------" "--------------------------------------------------" "------" "------" "----------" "----------------------"

    if compgen -G "${PARENT_DIR}/${PROJECT_NAME}-wt-*/.parallel-meta" >/dev/null 2>&1; then
        for meta in "${PARENT_DIR}/${PROJECT_NAME}-wt-"*/.parallel-meta; do
            [[ -f "$meta" ]] || continue
            found=1
            local issue branch php_port vite_port session
            issue=$(grep "^ISSUE_NUMBER=" "$meta" | cut -d= -f2 || echo "?")
            branch=$(grep "^BRANCH=" "$meta" | cut -d= -f2 || echo "?")
            php_port=$(grep "^PHP_PORT=" "$meta" | cut -d= -f2 || echo "?")
            vite_port=$(grep "^VITE_PORT=" "$meta" | cut -d= -f2 || echo "?")
            session=$(grep "^TMUX_SESSION=" "$meta" | cut -d= -f2 || echo "?")

            # Check status
            local tmux_alive=false
            tmux has-session -t "$session" 2>/dev/null && tmux_alive=true

            local php_alive=false
            curl -s -f -o /dev/null -m 1 "http://localhost:${php_port}/" 2>/dev/null && php_alive=true || true

            local vite_alive=false
            curl -s -f -o /dev/null -m 1 "http://localhost:${vite_port}/" 2>/dev/null && vite_alive=true || true

            # Also check if the worktree dir still exists
            local wt; wt=$(worktree_path "$branch")
            local status
            if [[ ! -d "$wt" ]]; then
                status="orphan"
            elif [[ "$tmux_alive" == true ]] && [[ "$php_alive" == true ]] && [[ "$vite_alive" == true ]]; then
                status="running"
            elif [[ "$tmux_alive" == true ]]; then
                status="partial"
            else
                status="stopped"
            fi

            printf "%-6s  %-50s  %-6s  %-6s  %-10s  %s\n" "#${issue}" "$branch" "$php_port" "$vite_port" "$status" "$session"
        done
    fi

    if [[ $found -eq 0 ]]; then
        echo "(no active worktree sessions found)"
        echo ""
        echo "Create one: $0 create <branch> <issue>"
    fi
}

# --- Mode: status ------------------------------------------------------------

cmd_status() {
    # Look for .parallel-meta in pwd or walk up
    local dir; dir="$(pwd)"
    while [[ "$dir" != "/" ]]; do
        if [[ -f "${dir}/.parallel-meta" ]]; then
            echo "Worktree session metadata (${dir}/.parallel-meta):"
            echo ""
            sed 's/^/  /' "${dir}/.parallel-meta"
            echo ""
            echo "Critical warnings: see ${dir}/WORKTREE_READme.md"
            return 0
        fi
        dir="$(dirname "$dir")"
    done

    echo "Not inside a worktree session (no .parallel-meta found in pwd or parent dirs)."
    echo "Run from inside a worktree directory, or use: $0 list"
    exit 1
}

# --- Dispatch ----------------------------------------------------------------

case "${1:-}" in
    create)
        shift
        cmd_create "$@"
        ;;
    destroy)
        shift
        cmd_destroy "$@"
        ;;
    list)
        cmd_list
        ;;
    status)
        cmd_status
        ;;
    -h|--help|help|"")
        usage
        ;;
    *)
        echo "Unknown command: $1" >&2
        usage
        ;;
esac
