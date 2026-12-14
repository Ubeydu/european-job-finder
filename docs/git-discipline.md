# Git discipline — operational, speed-first

Personal project. Local-only. No production risk. **Speed > ceremony.** Agents make sensible branch/push/worktree decisions without pausing for approval on every move; the user still gates commits and merges (that's a quality gate, not bureaucracy). This doc captures the conventions both Claude and Codex sessions are expected to follow.

---

## Philosophy

- The bottleneck is the user's attention. Don't spend it on ceremony.
- Read-only operations: just do them. Don't announce that you're running `git status`.
- State-modifying operations: most are sensible defaults the agent can do without asking (branch creation, switching, push, PR open, branch deletion after merge, worktree create/destroy). Commits and merges still gate on user.
- When in doubt about a tree-sensitive operation (especially with parallel sessions): **`git status` first, then ask the user** if anything looks unexpected.

---

## Branch naming

- **Issue-driven work**: `feature/<num>-<short-slug>` or `fix/<num>-<short-slug>`. Slug from the issue title, lowercase, hyphens, ≤50 chars total.
- **Non-issue work**: `chore/<short-slug>` or `docs/<short-slug>`.
- **One branch per PR.** No stacking unless explicitly approved (see CLAUDE.md/AGENTS.md "Stacked PRs — warn before opening" — that warning still applies).

---

## When to branch

- **Issue-driven work**: per the `/gh-issue` Step 7 pattern — after plan approval, before any tree-mutating work. The agent proposes the branch creation as part of "step 7"; the user's "go" covers it.
- **Non-issue tree-mutating work**: just create a branch. Don't accumulate uncommitted work on `main` "to see how it goes."
- **Trivial doc edits on `main`**: OK with explicit user approval per commit (the `AGENTS.md` / `git-discipline.md` precedents are typical). Code-changing edits → always a branch.

---

## Things agents do WITHOUT asking

These are all just sensible-defaults; the agent runs them as part of normal flow:

- `git status`, `git log`, `git diff`, `git branch`, `git show`, `git fetch` — read-only, always fine
- Create a feature/fix branch when starting issue work
- `git switch` to that branch
- `git pull` on `main` before branching
- `git rebase main` on a feature branch when bringing it up to date pre-PR
- `git push -u origin <branch>` after commits land
- `gh pr create` after the branch is pushed (with "Closes #N" footer if issue-driven)
- `gh issue comment` for closing summaries
- `git branch -d <merged-branch>` to delete local copies after PR merges
- `git push origin --delete <merged-branch>` for the remote counterpart (or via GitHub UI's button)
- `git remote prune origin` periodically to clean stale tracking refs
- `git worktree add` / `git worktree remove` for parallel-session setups

---

## Things that STILL gate on user

These keep the existing CLAUDE.md / AGENTS.md discipline. Don't run without explicit approval:

- `git commit` — always proposed first, executed on user's "go" / "green light" / "yes." (This is the discussion gate; speed-mode doesn't remove it.)
- `git merge` of a PR — user merges via GitHub UI; agent doesn't run merge commands
- `git push --force` / `git push --force-with-lease` — only with explicit reason and approval
- `git reset --hard`, `git checkout .`, `git restore .`, `git clean -f` — destructive; investigate first, ask before running
- `git commit --amend` — never amend per CLAUDE.md; always a new commit on top
- `git push --no-verify` / `git commit --no-verify` — never skip hooks; fix the underlying issue
- Direct-to-main pushes for code changes — never (only trivial docs the user has cleared per commit, e.g. AGENTS.md drop, contents.md index, this doc itself)
- `gh issue close` without user approval

---

## Parallel sessions on a shared working tree

**This is the load-bearing section.** Multiple agent sessions (Claude + Codex; two Claudes; etc.) running in the same `/path/to/repo` share one `.git/HEAD`. Untracked files and unstaged changes follow whoever switches branches first. The result: one agent's WIP can silently land in another agent's view, branch changes ripple across sessions, and the unwary commit ends up on the wrong branch.

The #51 incident (2026-05-11) lost ~30 minutes recovering from exactly this: one agent created a briefing file on `feature/51-phase9-recon` while the other was on `fix/49-...`, and the file followed across when branches switched.

### Discipline

**Before any branch-changing operation** (switch, checkout, pull, rebase, worktree-add):

1. `git status` — read it carefully.
2. If you see modifications or untracked files you don't recognize: **STOP. Tell the user.** Another session is mid-work. Don't switch.
3. If the tree is clean (your view of your work only): proceed normally.

**Don't `git switch` casually** if you suspect another session is active. The check is cheap; the recovery isn't.

**Don't `git commit` files you didn't create.** If `git status` shows an untracked file you don't recognize, that's the other session's work. Stage only your own files explicitly.

**If both sessions need to be active simultaneously on different branches**: use worktrees (next section). Don't try to manage two branches in one working tree by switching back-and-forth.

### The cross-branch recovery maneuver (advanced)

If files have ended up on the wrong branch (e.g. your briefing is sitting untracked on the other session's branch), the recovery sequence is:

```
git switch <target-branch>       # untracked files follow you across
git add <only-your-files>        # stage selectively
git commit -m "..."              # commit on the right branch
git switch <other-branch>        # back to where the other session was
```

This works because branch switching carries uncommitted work across when there's no conflict. **Risk**: if the other session is concurrently editing during your 3-second dance, you might step on their work. Use only when:
- The other session is paused (waiting for user input)
- You've explicitly told the user what you're about to do
- `git status` on the target branch confirms a clean post-switch state

The recovery is documented here as a known technique, not an everyday tool. The proper prevention is worktrees.

---

## Worktrees for parallel sessions

`git worktree add ../<dir> <branch>` creates a second physical directory at `../<dir>` that shares the same `.git/` repo but has its own working tree and its own HEAD. Two agent sessions can then work on different branches in different directories without colliding.

### Use the tooling: `/worktree-imaginejobs` (or `scripts/worktree.sh` directly)

The canonical way to create a worktree for this project is the `/worktree-imaginejobs` slash command (backed by `scripts/worktree.sh`). It handles in ~10-15 seconds:

- `git worktree add` at `../imaginejobs-wt-<slug>/` on a feature branch derived from the issue
- **Symlinking gitignored dirs from main** (`pipeline/data/`, `research/filtered_crawl/`, `pipeline/venv/`, `web/vendor/`, `web/node_modules/`, `web/database/database.sqlite`) so the worktree has immediate access to corpus + deps + DB without re-downloading
- Sequential port allocation (PHP 8001/8002/..., Vite 5174/5175/...) by scanning existing `.parallel-meta` files for taken slots
- `.env` adjustment (`APP_URL=http://localhost:<php_port>`)
- Starting `php artisan serve` + `npm run dev` in a named tmux session (`imaginejobs-wt-<slug>`)
- Auto-opening VS Code on the worktree
- Writing `WORKTREE_README.md` at the worktree root with the symlink warnings repeated verbatim
- Writing `.parallel-meta` for later `destroy` / `list` / `status` lookups

Modes:

| Command | What it does |
|---|---|
| `/worktree-imaginejobs <N>` | Create worktree from issue #N |
| `/worktree-imaginejobs destroy <N>` | Kill tmux + remove worktree + sync main + delete branch |
| `/worktree-imaginejobs list` | Table of active sessions with HTTP responsiveness check (running / partial / stopped / orphan) |
| `/worktree-imaginejobs status` | Print current worktree's metadata (run from inside) |

Agents can invoke these without asking. Branch creation, port allocation, symlink setup, and tmux teardown all happen mechanically.

### 🚨 The symlink footgun — critical for agents

The tooling solves the empty-data-dirs problem from the #51 incident by **symlinking** gitignored dirs from main. The trade-off: **mutations through symlinks affect EVERY worktree AND main simultaneously.**

Before an agent runs ANY of the following from inside a worktree, it should pause and confirm the user understands the cross-worktree effect:

#### SQLite DB writes propagate (`web/database/database.sqlite` is symlinked)

- `php artisan migrate` — schema change is applied to the shared DB; every worktree sees the new columns
- `php artisan db:seed` — seed data is shared
- `php artisan tinker` with DB writes — shared
- `bin/refresh.sh` — **never run from a worktree.** Rebuilds the entire shared DB; if main's app is using it, the rebuild causes errors there too

**Practical rule**: migrations happen in main during FE-1 (issue #58); after that, the schema is stable for FE-2 through FE-7. Don't `bin/refresh.sh` from anywhere except main.

**Escape hatch** when a worktree needs an isolated DB (e.g. testing a competing migration):

```bash
cd <worktree-path>/web/database
rm database.sqlite                                                 # remove symlink
cp <main-path>/web/database/database.sqlite ./database.sqlite      # copy main's
```

Now the worktree has its own DB. Mutations stay local. (Reverse: `rm database.sqlite && ln -sf <main-path>/web/database/database.sqlite ./` to re-link.)

#### Pipeline data writes propagate (`pipeline/data/`, `research/filtered_crawl/`, etc. are symlinked)

Pipeline scripts that WRITE to these dirs affect every worktree and main:

- `python3 pipeline/phase9_sample.py` writes to `pipeline/data/phase9/sample.jsonl`
- `python3 pipeline/phase9_extract_corpus.py` (when issue #57 ships it) would write to `pipeline/data/phase9/per_record_phase9.jsonl`
- Any new Phase 10+ work that produces derived JSONLs

**Practical rule**: pipeline scripts should run from main, not worktrees. Worktrees are for code work (frontend, backend, doc work, review). If you genuinely need a worktree to write pipeline data without affecting main, unlink the relevant dir and either copy main's contents or accept an empty starting state.

#### Composer vendor is per-worktree, NOT shared (`web/vendor/`) — resolved by [#90](https://github.com/Ubeydu/imaginejobs/issues/90)

`scripts/worktree.sh` real-copies `web/vendor` into every new worktree at create-time (~85 MB, via `cp -RL` which dereferences the symlink) and runs `composer dump-autoload` from inside the worktree afterwards. Worktrees made by the script have their own isolated `vendor/`; `composer dump-autoload` inside a worktree is locally safe and no longer corrupts main or sibling worktrees.

**Background — what we used to get burned by.** Composer's autoloader bakes paths into five generated files (`vendor/composer/autoload_psr4.php`, `autoload_classmap.php`, `autoload_files.php`, `autoload_namespaces.php`, `autoload_static.php`). When `vendor/` was shared via symlink, any `composer dump-autoload` invocation — by any worktree, including transitive ones triggered by `composer install`/`require` or by Laravel's `post-autoload-dump` script — rewrote those files in place with the invoking checkout's absolute path. Every other worktree's `App\…` class lookups then silently resolved to the writer's `app/` directory. Tests passed against the wrong code with no error. This bit during #85; #90 fixed it structurally by switching from symlink to real-copy. The previously-documented "Pest Feature tests don't bind in a worktree" symptom (`pest()->extend()->…->in('Feature')` silently failing) had the same root cause and is also resolved — the full Unit + Feature suite now runs green from any script-created worktree.

The PreToolUse hook still blocks `composer install / update / require / remove` inside worktrees because dependency *changes* should happen in main (then re-create the worktree to pick them up). The hook also blocks `composer dump-autoload | dump | du` when `web/vendor` is still a symlink — defense in depth for manual `git worktree add` users (next paragraph).

**Manual `git worktree add` (without the script)**: vendor isn't auto-real-copied. Symlinking it manually + running `composer dump-autoload` reintroduces the #90 footgun, which the hook now catches. To get the same fix manually:

```bash
cd <worktree>/web
unlink vendor                                                  # NOT `rm -rf vendor/` — would delete main's!
cp -RL /Users/<you>/…/imaginejobs/web/vendor ./vendor          # real local copy
composer dump-autoload                                          # safe now; updates local copy only
```

#### npm packages ARE shared with main (`web/node_modules/` is symlinked)

- `npm install` or `npm install <pkg>` with a different version affects main's `node_modules/`
- Node resolves `require()` paths at runtime, so there's no baked-path footgun analogous to the Composer one — but version drift still propagates through the shared tree

**Practical rule**: change npm dependencies in main only. If a worktree genuinely needs different deps:

```bash
cd <worktree>/web
rm node_modules    # remove symlink
npm install        # fresh install in the worktree (now isolated)
```

#### Untracked data in `pipeline/data/` is at destroy-risk — resolved by [#109](https://github.com/Ubeydu/imaginejobs/issues/109)

The other gitignored data dirs (`research/raw/`, `research/tactical_sample/`, `research/relevance_probe/`, `research/filtered_crawl/`, `pipeline/venv/`) are **bare directory symlinks** — anything written into them from a worktree flows straight back to main. They have no destroy-loss risk.

`pipeline/data/` is different. `scripts/worktree.sh` uses **per-file symlinks** there (the loop at create-time walks main's `pipeline/data/` and creates a per-file symlink in the worktree). The reason is correct (each phase subdir has a tracked `.gitignore` that must remain intact in the worktree), but it has a destroy-time consequence: **files that existed in main at worktree-create time** are symlinks (safe to remove on destroy — only the symlink dies), but **files created in the worktree after setup** are real files that exist ONLY in the worktree's filesystem. `git worktree remove --force` deletes them permanently with no warning.

This bit during the [#109](https://github.com/Ubeydu/imaginejobs/issues/109) incident — a ~14-hour Ollama Pro extraction output (`per_record_phase9.jsonl`) was lost on `/worktree-imaginejobs destroy 57` because the existing pre-flight checks (`git status` + `git log origin/main..HEAD`) saw clean git state and didn't notice the gitignored real file.

**Since #109 shipped**, `scripts/worktree.sh destroy` walks `<worktree>/pipeline/data/` recursively before deletion. If it finds real files (not symlinks) that don't exist at the same relative path in main, it pauses and offers three choices:

```
⚠ This worktree has N untracked file(s) under pipeline/data/ that don't exist on main:
  pipeline/data/phase9/per_record_phase9.jsonl    97MB    2026-05-21 14:32

If you destroy now, these files are permanently lost.

What would you like to do?
  [c] Copy these files into main, then destroy (recommended)
  [d] Destroy anyway — I don't want these files
  [x] Cancel — let me think
```

`[c]` is the obvious right thing for most cases — atomic copy of the orphans into main's matching paths (via `cp -p`, preserving mtime + mode), then the destroy proceeds. A pre-check refuses the copy if a file already exists at the same path in main (defense against a race condition; you'd otherwise overwrite). `[d]` proceeds with the destroy at the cost of the orphans. `[x]` exits non-zero so you can inspect.

**Non-TTY behavior** (agents, CI, piped invocations): the script detects `! -t 0` and refuses to prompt. It prints the orphan list to stderr, suggests `--force-data-loss`, and exits non-zero. This means an agent calling `./scripts/worktree.sh destroy <branch>` from a pipe will hit a clean error rather than silently choosing a default — same fail-safe philosophy as the existing hook in `.claude/hooks/guard-worktree-shared-writes.py`. To bypass the check entirely (when you genuinely want to nuke the orphans): `./scripts/worktree.sh destroy <branch> --force-data-loss`. Pre-#109 behavior is the `--force-data-loss` path.

**Manual `git worktree add` users get no protection.** This safety net lives in `scripts/worktree.sh destroy`. If you use `git worktree remove --force` directly (or any other tool that deletes the worktree dir), you bypass the check and any orphan files are silently lost. Per [design-principles.md §13](design-principles.md#13-empirical-human-validated-calibration), the tooling-blessed path gets the safety net; ad-hoc deletion is your responsibility.

### Commands that should make agents pause and warn

When operating inside a worktree, an agent should surface a warning to the user BEFORE running:

- `php artisan migrate` (any variant)
- `php artisan db:seed`
- `php artisan tinker` (if planning DB writes)
- `bin/refresh.sh`
- `composer install`, `composer require <pkg>`, `composer update`
- `npm install`, `npm install <pkg>`, `npm update`
- Pipeline scripts that write to `pipeline/data/` or `research/` (Phase 9 extractor, samplers, etc.)

For everything else (running `php artisan serve`, `npm run dev`, browsing the app, editing code, running Pest tests, querying the DB read-only), no warning needed — the worktree behaves like a normal checkout. (Historical caveat about `php artisan test` / `pint` silently running main's PHP is no longer relevant for worktrees created by `scripts/worktree.sh` — see the [#90](https://github.com/Ubeydu/imaginejobs/issues/90) note above; manual `git worktree add` users still need to apply the de-symlink steps themselves.)

### Automated guard (the hard backstop)

The warn-and-pause expectation above used to be purely awareness-based — it relied on the agent having read `CLAUDE.md`/`WORKTREE_README.md` and choosing to obey. There is now a deterministic backstop: a **`PreToolUse` / `Bash` hook** registered in the tracked `.claude/settings.json`, implemented by `.claude/hooks/guard-worktree-shared-writes.py`. The Claude Code harness runs it before every Bash call — it is not subject to the model's judgment.

When the Bash tool runs **inside a linked git worktree** of this repo, the hook hard-blocks (deny + reason fed back to the agent) commands matching the shared-symlink mutators: `php artisan migrate`/`migrate:*`/`db:seed`/`db:wipe`, `bin/refresh.sh`, `composer install|update|require|remove`, `npm install|ci|update`. From the main checkout it is a silent no-op (those commands are fine there).

Properties worth knowing:

- **Worktree detection is canonical git** (`--absolute-git-dir` ≠ `--git-common-dir`), not a directory-name guess — works for `scripts/worktree.sh` worktrees and manual `git worktree add` ones alike.
- **Tracked, so it travels.** Because it lives in committed `.claude/*` (not the gitignored `settings.local.json`), every worktree forked from a `main` that includes it inherits the guard automatically. A worktree forked from an older `main` predating the hook is **not** retroactively protected — the awareness layer still applies there.
- **Fail-open by design.** Any parse/subprocess error → allow. A guard that fail-closed on a glitch would block every Bash call everywhere; that is a worse failure than the narrow risk it mitigates.
- **`migrate:status` is allowed** (read-only). Heuristic match catches the obvious command shapes, not deliberately obfuscated invocations — threat model is "agent runs the obvious command without thinking", not an adversary.
- **Pipeline data-dir writes are NOT auto-blocked** (too diffuse to regex any `python3 *.py` that might write `pipeline/data/`). The hard block covers the unambiguous DB/dep/refresh mutators only; the pipeline-write caution above stays awareness-based.

If the guard ever blocks something you genuinely intend as a shared write, the resolution is the same as it always was: run it from the main checkout, or use the per-DB escape hatch above.

### Standalone use without the tooling

If you prefer manual `git worktree add` for a one-off (e.g. peeking at a PR branch quickly), that's fine — but you'll need to manually symlink whatever your work needs. The tooling exists to make this automatic; only skip it if you have a specific reason.

### Worktree lifecycle (manual)

```bash
git worktree add ../imaginejobs-<suffix> <branch>   # create
# ...work in ../imaginejobs-<suffix>/ ...
git worktree remove ../imaginejobs-<suffix>         # cleanup after merge
```

The branch the worktree pointed at stays in the repo (worktree removal doesn't delete branches). Agent can create/remove manual worktrees without asking.

---

## Branch hygiene

- After a PR merges: delete local branch (`git branch -d <name>`); delete remote (GitHub UI button OR `git push origin --delete <name>`).
- `git remote prune origin` periodically to clean stale tracking refs (this happens automatically as part of `git fetch --prune` if configured).
- Don't accumulate stale local branches "in case I need to revisit them." Git history preserves the work; the branch ref is disposable.

---

## What's NOT in scope of this doc

- Commit message conventions (`docs:` / `feat:` / etc.) — covered in CLAUDE.md and AGENTS.md "Workflow conventions."
- Stacked-PR warning — covered in CLAUDE.md and AGENTS.md (the PR #22 → #23 incident).
- Pre-commit hook discipline — `pre-commit run --all-files` is up to the user's tooling; agents don't add `--no-verify`.
- Git tutorial material — agents know git; this doc is project-specific operational discipline only.

---

## Quick reference card

The 30-second version:

| Situation | What to do |
|---|---|
| Starting issue work | Create branch, switch, work |
| Made commits, ready for PR | Push branch, open PR with `Closes #N` |
| User approved a commit | Run `git commit`, push if branch already pushed |
| User merged a PR | Switch to main, pull, delete local + remote branch, prune |
| `git status` shows files I don't recognize | STOP. Another session is active. Tell the user. |
| Need to work on a different branch while another session is mid-work | Use a worktree, IF the work doesn't need gitignored data dirs |
| Worktree work depends on `pipeline/data/` | Don't use a worktree; serialize across sessions |
| Trivial doc change | OK direct to main with user approval per commit |
| Anything code-changing | Always a branch + PR |
| Force / amend / hard-reset / no-verify | Never without explicit user approval |
