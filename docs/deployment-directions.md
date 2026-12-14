# Deployment directions for V1 — SQLite-as-is vs a PostgreSQL migration

Decision doc closing [#136](https://github.com/Ubeydu/imaginejobs/issues/136). Answers: **can we deploy V1 on the existing SQLite file, or does it force a PostgreSQL migration?** Sister to [search-architecture.md](search-architecture.md) (which locked the SQLite-FTS5 search engine in [#29](https://github.com/Ubeydu/imaginejobs/issues/29)) — this doc is the deployment-layer consequence of that engine choice.

This is an **investigation deliverable**, not an implementation. No app code changed. The follow-up implementation issue is sketched at the end. (Implemented in [#137](https://github.com/Ubeydu/imaginejobs/issues/137) 2026-06-21; the as-built record + the refresh→deploy loop are in [§12](#12-as-deployed-137).)

**Purpose of the deployment (this scopes everything below).** This is **not** a public job board launch. The deployment serves three narrow goals:

1. **An easy Imagine demo** — a live link to show during the pitch conversation.
2. **Ease of use for the solo dev** — reach the app from anywhere, not just `localhost`.
3. **A portfolio link** — drop a working URL in the CV.

So the realistic traffic is **single-digit users, usually one** (you, the occasional recruiter clicking the CV link, the Imagine folks during a demo). This collapses the earlier "two tiers" framing: there is effectively **one tier — tiny** — which (a) drops the legal/ToS concern from "blocker" to "add a disclaimer line," and (b) drops the RAM requirement back down (the "need 4 GB for tens of concurrent searches" worry doesn't apply at 1–3 users). The cheapest, lowest-ops option that runs the app at all is the right one.

---

## TL;DR — recommendation

**Ship V1 on SQLite as-is. Do NOT migrate to PostgreSQL.** The workload is SQLite's textbook ideal case — strictly read-only at runtime, a single batch writer (`bin/refresh.sh`), a corpus that is fully regenerable from the pipeline. Every property that makes SQLite dangerous in production (concurrent writers, the `database is locked` class, multi-region writes) is **structurally absent** here.

The case against Postgres is two-fold and both halves are large:

1. **It is a search-layer rewrite, not a driver swap.** Seven PHP files are coupled to SQLite FTS5 syntax (`MATCH` / `bm25()` / `NEAR()`) and the [#116](https://github.com/Ubeydu/imaginejobs/issues/116) trigram+unicode61 rank-blend. Postgres has no drop-in equivalent — `pg_trgm` gives substring similarity but **no BM25/term-frequency ranking** on its own; matching FTS5's behavior means re-engineering the whole two-tier retrieval + scorer contract.
2. **It costs 5–10× more.** Managed Postgres floors at **$38/mo** (Fly Managed Postgres, Basic) or **$25/mo** (Supabase Pro) — *before* compute. A ~$6–12/mo app instance or small VPS runs the entire app *and* serves the 985 MB SQLite file.

**Recommended deployment shape (for the demo/portfolio purpose above):** the lowest-ops path that fits goal #2 — **Fly.io with the database baked into the deploy image** (`fly deploy` ships code + the `.sqlite` file together; a refresh = redeploy; no server to babysit, no file-swap script). Close runners-up: a git-push PaaS with a persistent disk (**Railway / Render**), or a **budget non-Hetzner VPS + [Coolify](https://coolify.io)** (cheapest, slightly more ops). The full menu — and why **Hetzner and Laravel Cloud are both ruled out here** (Hetzner: account-blocked for this user; Laravel Cloud: no SQLite product) — is in [§6](#6-hosting-options-no-hetzner-no-laravel-cloud). The DB engine is not the deployment problem — the only two things that need real attention are the **refresh transport** (moving a ~1 GB file per refresh) and **per-request memory** (124 MB/request — which is why a 2 GB instance beats a 1 GB one), and at this traffic level both are trivial.

**Flip-points (when this recommendation changes):** see [§9](#9-flip-points--when-the-recommendation-changes). They are **feature-driven, not traffic-tier-driven** — adding server-side user accounts / saved-jobs / apply-tracking (today's V2 candy) is what eventually justifies a real database server, not "more visitors."

---

## 1. Why this is SQLite's ideal case (the workload shape)

The single fact that governs everything: **the app never writes to the corpus at runtime.** Confirmed in the architecture (findings.md §18 pt 6, §21.6) and re-verified for this doc:

- **Zero server-side user state.** No auth, no accounts, no saved jobs, no apply-tracking on the server. The "Applied" marker is client-only `localStorage` ([#88](https://github.com/Ubeydu/imaginejobs/issues/88)/[#130](https://github.com/Ubeydu/imaginejobs/issues/130)). Every HTTP request is a pure read.
- **One writer, and it's a batch job.** The DB changes only when `bin/refresh.sh` runs (~20 min, offline). This is not a runtime event — it's a deploy-class event.
- **The corpus is regenerable.** The `.sqlite` file is an artifact of the pipeline + the on-disk per-job JSON; it is not the system of record. Losing it = re-run the pipeline. (Backups are therefore a convenience, not a survival requirement — see [§5](#5-the-refresh-transport-story).)

SQLite's famous production failure modes all require concurrent writers:

> SQLite locks the entire database file per write, whereas MySQL/Postgres-class servers lock individual rows.
> — [laravel-news.com/using-sqlite-in-production-with-laravel](https://laravel-news.com/using-sqlite-in-production-with-laravel) *(research: sourced, verification abstained on quota — but this is uncontroversial, well-established SQLite behavior)*

With **zero concurrent writers**, the file-level write lock is irrelevant. The only contention we could ever hit is reader-vs-reader, which SQLite handles natively (multiple readers never block each other, in any journal mode). This is why "is SQLite production-ready?" is the wrong question for us — the question that kills most SQLite-in-prod stories (write concurrency) doesn't apply.

SQLite's own site has long endorsed exactly this shape ("appropriate uses": low-to-medium-traffic websites, read-heavy, especially where the DB ships with the app). Fly.io's canonical Datasette pattern — publish a read-only SQLite file to the public web by baking it into the container image — is the same idea (see [§3](#3-deployment-patterns-the-four-directions)).

---

## 2. What's actually in the 985 MB file (and the easy diet)

Measured for this doc via `dbstat` on the live file (2026-06-10):

| Object | Size (MB) | What it is |
| --- | ---: | --- |
| `listings_fts_data` | 327.9 | trigram FTS5 index (the #29 substring index) |
| `listings` | 323.2 | the actual corpus rows (incl. `description_text`) |
| `listings_fts_word_content` | 132.4 | **stored content copy** for the unicode61 FTS5 table ([#116](https://github.com/Ubeydu/imaginejobs/issues/116)) |
| `listings_fts_content` | 132.4 | **stored content copy** for the trigram FTS5 table |
| `listings_fts_word_data` | 55.7 | unicode61 FTS5 index |
| everything else (tables + indexes) | ~13 | locations, tech_stack, languages, all b-tree indexes |
| **Total** | **~985** | |

**~649 MB (66%) is FTS5.** The two `*_content` tables (264.8 MB combined) are FTS5's internal copies of the indexed text — and we already store that same text in `listings.description_text` + `indexed_org_name`. Converting both FTS5 tables to **external-content** (`content='listings'`) would drop those two tables to near-zero, **shaving ~265 MB → a ~720 MB file**. That's the "FTS diet" the issue flagged.

**Decision: do NOT pursue the diet for V1.** It's a real ~27% size win but it complicates the rebuild (external-content FTS5 needs the content table populated first and `'rebuild'` ordering is fussier), and at 985 MB the file already fits trivially in every hosting option below with RAM to spare. File the diet as a *nice-to-have* only if the file grows past a few GB or upload time becomes annoying. Noted, not scheduled.

A second cheap shave: tombstones. The file holds **26,666** total `listings` rows but only **13,281** are active (`is_canonical=1 AND is_deleted=0 AND is_polluted=0`). Tombstones (`is_deleted=1`) are kept for historical lookups but are excluded from FTS. They are not a deployment problem (they're small relative to FTS), just noted for completeness.

---

## 3. Deployment patterns (the four directions)

How the read-only file reaches production. Mechanics, cost, failure modes per pattern.

### Direction A — bake the DB into the deploy artifact (Datasette pattern) ⭐ recommended for the demo/portfolio purpose

Ship the `.sqlite` file *inside* the container image / deploy bundle. A data refresh = a redeploy.

- **Mechanics:** `COPY database.sqlite` into the image at build time; deploying a new build = new data. This is Fly.io's own canonical read-only-SQLite pattern.

  > The canonical Datasette-on-Fly deployment bakes the SQLite database file directly into the container image — the DB ships as part of the deploy artifact rather than living on an attached volume.
  > — [fly.io/blog/making-datasets-fly-with-datasette-and-fly](https://fly.io/blog/making-datasets-fly-with-datasette-and-fly/) *(research: sourced, verification abstained on quota; the pattern is well-documented Fly canon)*

- **Cost:** the 985 MB file becomes part of every image — image registry storage + slower deploys + more bandwidth per deploy. Tolerable at 985 MB; only annoying if the file grows or you deploy constantly.
- **Failure modes:** couples "deploy code" and "deploy data" into one step (can't refresh data without a full redeploy; can't hot-patch code without re-shipping 985 MB).
- **Verdict: the right fit here.** Elegant and immutable — **no swap gotcha at all** (every deploy is a fresh rootfs, so §4's WAL-sidecar problem simply can't occur), and **no server to manage** (`fly deploy` is the whole operation). The data/code coupling is a non-issue when you refresh rarely, which is exactly the demo/portfolio case. This is the lowest-ops option and directly serves goal #2.

### Direction B — VPS, file lives on the box

The app and the `.sqlite` file sit on the same VPS disk. Refresh = upload a fresh file and atomically swap it in.

- **Mechanics:** `rsync`/`scp` the new file to a staging path on the server, then `mv` it over the live file (atomic on the same filesystem). See [§4](#4-the-atomic-swap-the-one-real-gotcha) for the WAL gotcha.
- **Cost:** lowest absolute cost — one VPS runs everything, ~$5–12/mo at a non-Hetzner budget host (see §6).
- **Failure modes:** the swap-under-live-readers detail (handled in §4). Disk must hold 2× the file briefly during swap (~2 GB headroom — trivial; even the cheapest box has 40 GB). You own a Linux box (mitigated by Coolify's git-push deploys).
- **Verdict:** cheapest and most control; pick this if you'd rather own a box than use a PaaS, or want incremental `rsync` refreshes instead of full redeploys.

### Direction C — PaaS with an attached persistent disk/volume (Railway / Render / Fly+Volume)

The file lives on a persistent disk that survives deploys; git-push (or `fly deploy`) builds the app.

- **Mechanics:** on Railway/Render you attach a persistent disk and point `DB_DATABASE` at it; on Fly a Volume is mandatory because the rootfs is wiped on deploy —

  > To make this work, you will need to place your databases on persistent Volumes as your deployment image will get overwritten the next time you deploy.
  > — [fly.io/docs/rails/advanced-guides/sqlite3](https://fly.io/docs/rails/advanced-guides/sqlite3/) *(3-0 confirmed)*

- **Cost:** the disk itself is cheap (Fly Volume **$0.15/GB/mo** *(verified today, fly.io/docs/about/pricing)* → ~$0.15 for a 1 GB file; Render/Railway disks similar). Compute is the real cost (see §6).
- **Failure modes:** **myth busted** — the research initially asserted "Fly Volumes are pinned to one host so you can't multi-region." That claim was **refuted 0-3** in verification; single-volume apps run fine. The downside vs Direction A: getting the refreshed file *onto* the disk needs an extra step (`fly sftp`, a Railway/Render shell, or a one-off uploader) rather than a clean `fly deploy`.
- **Verdict:** the git-push-PaaS middle ground — lower ops than a raw VPS, but you re-introduce a file-upload step that the bake-into-image Direction A avoids entirely. Good if you want a persistent disk and dislike re-shipping the image on every refresh.

### Direction D — Litestream / LiteFS replication

Continuous streaming replication of the SQLite file to object storage / replicas.

- **Verdict: not needed, explicitly.** Litestream/LiteFS solve *durability of writes* and *read replicas* for SQLite apps that take live writes. We have **no live writes** and a **regenerable corpus**. There is nothing to stream and nothing whose loss matters (re-run the pipeline). Adding it would be pure complexity for zero benefit. Mentioned only to close the option explicitly.

---

## 4. The atomic swap (the one real gotcha)

The single genuinely-tricky mechanic, and it's well-bounded. Two confirmed constraints from SQLite's own docs:

1. **Never separate a WAL-mode file from its `-wal` sidecar during a copy/move:**

   > If a database file is separated from its WAL file, then transactions that were previously committed to the database might be lost, or the database file might become corrupted.
   > — [sqlite.org/wal.html](https://sqlite.org/wal.html) *(3-0 confirmed)*

2. **Read-only access to a WAL-mode file needs the `immutable` URI param (or readable `-shm`/`-wal`, or write perms on the directory):**

   > The opening process must have write privileges for '-shm' wal-index shared memory file.
   > — [sqlite.org/wal.html](https://sqlite.org/wal.html) *(3-0 confirmed)*

**What this means for our swap.** The clean recipe:

- **Ship the file in DELETE/rollback mode, not WAL.** Run `PRAGMA wal_checkpoint(TRUNCATE); PRAGMA journal_mode=DELETE;` on the file *before* uploading, so it's a single self-contained file with no `-wal` sidecar to lose in transit. (The research *refuted* — 0-3 — the stronger claim that read-only media *requires* DELETE mode; it doesn't strictly require it, but shipping a single self-contained file is simplest and sidesteps constraint #2 entirely.)
- **Atomic swap on the server:** upload to `database.sqlite.new` on the same filesystem, then `mv database.sqlite.new database.sqlite`. `mv` (rename) is atomic on POSIX same-filesystem — in-flight readers keep their open file handle to the old inode and finish cleanly; new requests open the new file. No torn reads.
- **At runtime on the server, the app can re-enable WAL** for reader concurrency (or leave it in DELETE — with zero writers, WAL's reader/writer-concurrency benefit is moot; multiple readers never block in either mode). See [§4.1](#41-live-correction--the-wal-claim-is-stale).

### 4.1 Live correction — the WAL claim is stale

findings.md §20.2 and the #136 issue body both state WAL mode "is already enabled" and "persists in the DB file header." **Re-checked for this doc — the live file is in `delete` mode** (`PRAGMA journal_mode` → `delete`, 2026-06-10). The likely cause: `php artisan imagine:import` drops and recreates the DB on every refresh and does **not** re-apply the WAL pragma, so whatever one-off `PRAGMA journal_mode=WAL` was run during the FE-5 sanity pass (§20.2) was wiped by a subsequent refresh.

**Consequence for deployment:** none harmful, but it means the WAL-survival claim shouldn't be relied on. For production we should either (a) set the journal mode deliberately in `config/database.php` connection options so it's applied on every connection (the [swiss-devjoy/laravel-optimize-sqlite](https://github.com/swiss-devjoy/laravel-optimize-sqlite) package does exactly this — *3-0 confirmed* it applies WAL+`busy_timeout=5000`+`synchronous=NORMAL` on every connection), or (b) consciously decide DELETE mode is fine (it is, given zero writers). This is a small config decision for the implementation issue, not a blocker. findings.md §20.2 should be footnoted as stale (proposed in the doc-housekeeping increment).

---

## 5. The refresh-transport story

The issue correctly intuited that the *refresh*, not the DB engine, is the deployment-shaped problem. Two shapes:

### Shape 1 — refresh stays local, ship the file ⭐ recommended

Run `bin/refresh.sh` on the Mac (where the pipeline venv, the multi-GB per-job JSON corpus, and the local Ollama daemon for the Phase 9 step already live), then upload the finished file.

- **Transport cost:** one ~985 MB upload per refresh (or ~720 MB post-diet). On a typical home connection that's single-digit minutes; `rsync` only ships changed blocks if you keep the prior file around (could cut it to tens of MB for incremental refreshes). Refreshes are infrequent (per [maintenance.md](maintenance.md), Tier-1 source-sync is the only routinely-recurring one).
- **Server footprint:** the server needs **none** of the pipeline. No Python, no venv, no per-job JSON, no Ollama daemon. It's a dumb read-only host. This is the cleanest possible production surface.
- **Verdict:** the right shape. Keeps the heavy, secret-bearing, several-GB pipeline entirely off the public box.

### Shape 2 — run the pipeline server-side

Drag the pipeline onto the server and refresh in place.

- **Cost:** materially worse. The server now needs the Python venv, the **several-GB per-job JSON corpus** on disk (much bigger than the DB itself), a local Ollama daemon (or the cloud `OLLAMA_API_KEY` opt-in), and enough CPU/RAM to run embeddings/classification + a local LLM. That pushes you from a ~$6/mo box to something meaningfully larger, and puts your raw corpus + LLM runtime on a public-facing host.
- **Verdict:** only worth it if you ever want *scheduled* server-side refreshes with no Mac in the loop. For V1 (manual, infrequent refreshes), Shape 1 wins decisively. Re-evaluate only if refresh cadence becomes automatic.

---

## 6. Hosting options (no Hetzner, no Laravel Cloud)

Two hosts are ruled out before the menu starts:

- **Hetzner** — the user's account was blocked on a prior project (likely email-blacklisted). Off the table regardless of merit. *(Its CX22 at €3.79/mo would otherwise have been the value pick; noted only so a future reader knows why it's absent.)*
- **Laravel Cloud** — *3-0 confirmed* it offers only MySQL / Serverless Postgres (Neon) / RDS; **SQLite is not a database product** on it. Choosing it *is* choosing the Postgres migration. Disqualified for the SQLite path.

Pricing for Fly.io verified directly 2026-06-10; the VPS/PaaS prices below are from general knowledge — **verify at signup**. At single-digit traffic, a **1–2 GB instance is plenty** (the "need 4 GB" line was tier-2-public sizing; see §6.1), so the cheapest tier of each host qualifies.

| Option | Spec | Price | Ops | Notes |
| --- | --- | --- | --- | --- |
| **Fly.io, DB baked into image** ⭐ | shared-cpu-1x / 2 GB | **$11.11/mo** ✓ | lowest | `fly deploy` ships code + file together. No volume, no swap script, no server. 1 GB tier ($5.92) likely fine solo but tight (§6.1). Direction A. |
| **Railway** | usage-based, +persistent volume | ~**$5/mo + usage** *(approx)* | low | Git-push deploy; SQLite on an attached volume. Direction C. |
| **Render** | web service + persistent disk | ~**$7/mo** service + disk *(approx)* | low | Git-push; persistent disk needs a paid tier. Direction C. |
| **Contabo / Netcup VPS + Coolify** | cheap-RAM (4–8 GB for ~€5–8) | ~**€5–8/mo** *(approx)* | medium | Budget-RAM kings now that Hetzner's out. Coolify gives git-push deploys on your own box. Direction B. |
| **DigitalOcean / Vultr / Linode + Coolify** | $6 = 1 GB, $12 = 2 GB | **$6–12/mo** *(approx)* | medium | Rock-solid DX, pricier per GB of RAM. $12/2 GB tier is the comfortable pick. Direction B. |
| **OVHcloud VPS + Coolify** | ~2–4 GB entry | ~**$6–7/mo** *(approx)* | medium | European budget VPS alternative. Direction B. |

**Hosting verdict:** **Fly.io with the DB baked into the image** is the recommended pick — it's the lowest-ops option (no server, no file-swap, `fly deploy` is the whole story), which is exactly what the demo/portfolio purpose wants, at ~$11/mo. If you'd rather own a box for less money, **Contabo/Netcup + Coolify** is the cheap-RAM value play; **DigitalOcean/Vultr/Linode + Coolify** is the same idea with better DX at a higher per-GB price. Railway/Render sit in between (git-push PaaS, persistent disk).

### 6.1 The concurrency reality check (relaxed by the tiny-traffic purpose)

The scorer iterates every matching row in PHP; full-corpus queries hit **~124 MB**, and `memory_limit` is raised to **512M** in two places (`ResultsController`, `ImportImagineData`). With PHP-FPM, peak memory ≈ `max_children × per-request memory`. At this deployment's **1–3 concurrent users**:

- A **1 GB** box: 2–3 FPM children × 124 MB ≈ 250–375 MB + OS/Nginx/PHP base (~500 MB total) — **workable** for solo/demo use, with thin margin for the OS page-cache that keeps the file warm.
- A **2 GB** box: comfortable margin — a few worst-case scorer requests plus ample page cache. **The recommended floor.** It's the reason to take Fly's 2 GB ($11.11) over its 1 GB ($5.92), or a $12/2 GB droplet over a $6/1 GB one.
- **4 GB** is only needed for the abandoned "tens of concurrent public users" tier — not this deployment.

So **RAM, not the DB engine, is the sizing axis**, but the bar is modest here: aim for 2 GB. The §20.3 "real fix" (scorer not materializing every row in PHP) would let even the 1 GB tier breathe, but it is **not a deploy blocker** at 2 GB — defer it.

### 6.2 Cache / queue / session placement (config-only, do before prod)

Today `CACHE_STORE=database` and `QUEUE_CONNECTION=database` write into the **same corpus SQLite file**; `SESSION_DRIVER=file`. To make the corpus file cleanly read-only in production (so the atomic swap is never racing a cache write), move these off it:

- `CACHE_STORE=file` (or `array` — there's little to cache server-side for a read-only corpus; the filter-options cache is the main user).
- `QUEUE_CONNECTION=sync` (there are no real background jobs in V1; sync removes the `jobs` table writes entirely).
- `SESSION_DRIVER` stays `file` (already off the corpus file; or `cookie` since there's no real session state).

These are **`.env`/config changes, not refactors** — a few lines. Confirms the issue's hypothesis. With them applied, the corpus `.sqlite` is genuinely write-free at runtime and the swap is bulletproof.

---

## 7. Production prep checklist (what you do to the app, regardless of host)

This is the work that turns the local dev app into something deployable. None of it is hard — it's the standard "make a Laravel app production-ready" list plus two SQLite-specific steps (5 + the read-only half of 4). Most managed hosts (Fly/Railway/Render) and Coolify automate steps 6–7 for you.

1. **Build the front-end.** `cd web && npm run build` — Vite compiles Vue/Inertia into `web/public/build`.
2. **Install prod dependencies.** `composer install --no-dev --optimize-autoloader`.
3. **Cache Laravel config/routes/views.** `php artisan config:cache route:cache view:cache` for first-request speed. (Re-run on every deploy; the §20.6 cold-start cost is exactly this compilation.)
4. **Production `.env`.** `APP_ENV=production`, `APP_DEBUG=false`, a real `APP_KEY` (`php artisan key:generate`), `DB_CONNECTION=sqlite`, `DB_DATABASE=<abs path to the file>`. Plus the §6.2 read-only hardening: `CACHE_STORE=file`, `QUEUE_CONNECTION=sync`, `SESSION_DRIVER=cookie`.
5. **Prep the SQLite file for transit.** `PRAGMA wal_checkpoint(TRUNCATE); PRAGMA journal_mode=DELETE;` so it ships as a single self-contained file with no `-wal` sidecar to lose (§4). Decide journal mode for runtime per §4.1 (DELETE is fine given zero writers).
6. **Web server → PHP-FPM.** Nginx or Caddy with docroot = `web/public`, PHP 8.5 FPM behind it. Size FPM `pm.max_children` against box RAM per §6.1 (2 GB → a handful of children is plenty). Ensure the FPM pool allows the 512M `memory_limit` the code sets.
7. **TLS + the link.** A free certificate (the platform's built-in, or Cloudflare in front) so the CV link is `https://`. Optionally a custom domain.
8. **Wire the refresh path** (§5): the bake-into-image redeploy (Direction A) or a one-line `bin/ship-db.sh` atomic-swap script (Direction B/C). Heavy pipeline + local Ollama stay on the Mac.

The SQLite-specific surface is just step 5 and the read-only half of step 4. Everything else is generic Laravel deployment.

---

## 8. The PostgreSQL baseline (the honest comparison)

What migrating would actually cost, on both axes.

### 8.1 It's a search rewrite, not a driver swap

Seven PHP files are coupled to SQLite FTS5: `QueryBuilder.php`, `FtsQuerySanitizer.php`, `CompositeScorer.php`, `TechMatchLoader.php`, `FilterState.php`, `EmptyStateTips.php`, `ImportImagineData.php`. They encode FTS5 `MATCH`, `bm25()`, `NEAR()`, and the [#116](https://github.com/Ubeydu/imaginejobs/issues/116) **two-tier trigram+unicode61 rank-blend**. Postgres has no equivalent that preserves that behavior:

- **`pg_trgm`** gives trigram *similarity* (substring matching — it *can* index-accelerate `ILIKE '%bote%'` for the German-compound case, so the #29 `bote`→`Postbote` win is *reproducible*). But:
- **`pg_trgm` has no BM25 / term-frequency ranking.** The research *refuted/abstained* the over-strong phrasings here, but the well-established fact stands: pg_trgm orders by trigram-overlap similarity (0–1), not relevance. Replicating FTS5's `bm25()` rank-blend means combining `tsvector`+`ts_rank` (word-level, *loses* substring matching) **with** `pg_trgm` (substring, *loses* BM25) and hand-rolling the blend — or pulling in a third-party extension like `pg_textsearch`/ParadeDB for true BM25. Either way it's a **from-scratch re-derivation** of the search contract that #29/#94/#107/#116 spent four issues calibrating, plus a re-run of the Phase-6 NDCG harness to re-validate.

That's the expensive, risk-laden part — not the schema migration.

### 8.2 It costs 5–10× more

| Postgres option | Price | Notes |
| --- | ---: | --- |
| Fly Managed Postgres (Basic) | **$38/mo** ✓ | shared-2x / 1 GB / $0.28 per provisioned GB. *(verified 2026-06-10)* Even higher than research's abstained $33.90. |
| Supabase Pro | **$25/mo** | 8 GB disk; Free tier is only 500 MB → too small for our corpus. *(research: sourced, verification abstained)* |
| Self-host Postgres on the same VPS | €0 extra | possible, but now you own Postgres ops (tuning, backups, upgrades, the `shared_buffers`/`work_mem` sizing) on a box that was doing *nothing* for SQLite. |

Against **~$6–12/mo all-in** for SQLite-on-a-VPS-or-PaaS (the §6 menu), every managed-Postgres path is a 3–6× cost jump on top of compute, and the self-host path trades SQLite's zero-ops for real database administration on a box that was doing nothing for SQLite.

---

## 9. Flip-points — when the recommendation changes

The SQLite recommendation is **robust even far beyond this demo's traffic**. It flips on **features**, not visitors:

| Trigger | Why it flips | What to do |
| --- | --- | --- |
| **Server-side user accounts / saved jobs / apply-tracking with cross-device sync** (today's [v2-candy.md](v2-candy.md)) | Introduces *concurrent writes from many users* — the exact thing SQLite's file-level write lock handles poorly. This is the real "graduate to a database server" trigger. | Migrate the *user-state* tables to Postgres/MySQL; **keep the read-only corpus in SQLite** (hybrid: corpus stays FTS5, user data goes to a server DB). You do NOT have to move the search layer. |
| **Live/streaming corpus updates** (abandon snapshot-refresh for real-time sync) | Reintroduces a live writer competing with readers. | WAL + `busy_timeout` buys headroom; past a threshold, a server DB or Litestream-class replication. |
| **Horizontal scale-out across regions with a shared writable DB** | SQLite isn't a network database. | A server DB. (Read-only multi-region *is* fine with SQLite — replicate the file per region.) |
| **The corpus grows to many GB** *and* upload time hurts | Not a correctness flip — an ergonomics one. | Do the §2 FTS diet first; consider Direction C (Volume) or incremental `rsync` before considering Postgres. |

The load-bearing insight: **"more public users reading" never flips it.** Reads scale fine on SQLite (limited only by RAM/CPU of the box, addressed in §6.1). It's **writes** — i.e., adding stateful features — that eventually justify a server DB, and even then only for the *user-state* slice, never the search corpus.

---

## 10. Open questions / flags (deliberately not resolved here)

- **Legal/ToS — worth a sentence, not a blocker (given the purpose).** The live link republishes a snapshot of Imagine's Getro-sourced job corpus. For a *commercial public job board* this would be a real gate; for a **portfolio/demo link shown to recruiters and to Imagine themselves**, the risk posture is mild. Reasonable hygiene: a visible disclaimer ("demo using a snapshot of public Imagine listings; not a live job board"), `noindex` so search engines don't index it as a competing board, and — since you're demoing *to Imagine* — it's their data shown back to them, which is about as friendly a context as exists. Not the gate the first draft made it sound like.
- **Rate-limiting / abuse** — at single-digit traffic this is near-moot, but Laravel throttle middleware + Cloudflare in front is cheap insurance against a stray bot. Decide at implementation time.
- **`robots.txt` / `noindex`** — likely *do* want `noindex` here (a portfolio demo, not a board you want ranking in Google).
- **Backup story** — answer is essentially "the file is regenerable from the pipeline + the out-of-repo Phase-9 backups per [#123](https://github.com/Ubeydu/imaginejobs/issues/123)"; a periodic copy of the live `.sqlite` is a convenience, not a survival need.

---

## 11. The follow-up implementation issue (shape only)

When this is picked up, the implementation issue is **small** (the verdict avoided the large path):

1. **Prep the app** (§7): prod build, `composer install --no-dev`, config cache, production `.env` with the §6.2 read-only hardening (cache→file, queue→sync, session→cookie).
2. **Pick the host + deploy path:** recommended **Fly.io with the DB baked into the image** (Direction A) — write a `Dockerfile` that `COPY`s the prepped `.sqlite` in, then `fly deploy`. (Alternative: a budget VPS + Coolify with a one-line `bin/ship-db.sh` atomic-swap script per §4/§5.)
3. **Prep the file** (§7 step 5): `wal_checkpoint(TRUNCATE)` + `journal_mode=DELETE` so it ships clean.
4. **TLS + `noindex` + a disclaimer line** (§10); optional custom domain for the CV.

Explicitly **out of scope** unless a flip-point in §9 is hit: any Postgres work, the FTS diet (§2), the scorer-memory refactor (§6.1).

→ **Implemented in [#137](https://github.com/Ubeydu/imaginejobs/issues/137)** (2026-06-21). See [§12](#12-as-deployed-137) for the as-built record + the refresh→deploy loop.

---

## 12. As deployed (#137)

[#136](https://github.com/Ubeydu/imaginejobs/issues/136) (this doc) was the investigation; [#137](https://github.com/Ubeydu/imaginejobs/issues/137) executed it on **Direction A** (DB baked into the image). The live deployment, for the record:

**Live URLs.** Primary: **<https://jobs.ubeyd.dev>** (the CV/pitch link). Also reachable on the free **<https://european-job-finder.fly.dev>**.

**Host shape.** Fly.io app `european-job-finder`, region `lhr` (London), org `personal`. **One** always-warm machine — `shared-cpu-1x` / **1 GB** RAM, `min_machines_running = 1` (no scale-to-zero), count pinned to 1 via `fly scale count 1` (the HA standby Fly auto-creates was destroyed; per Fly's docs `scale count`/`machine destroy` results are preserved across future `fly deploy`s). **~$6/mo** all-in: 1 GB compute $5.92/mo; shared IPv4 free, dedicated IPv6 free, bandwidth pennies at single-user. 1 GB is *below* §6.1's 2 GB "floor" but was validated under real scorer load — fine at single-user **because the results page is cached** (below), so almost every hit is a cheap cache-read, not a scorer run. (Cost knob is `fly.toml`: `min_machines_running = 0` would enable scale-to-zero — ~$1–2/mo but a slow first click after idle; we chose warm. `fly scale memory <MB>` / `fly scale count <n>` resize live and persist across deploys.)

**Image build.** `web/Dockerfile` on the fly-apps `dockerfile-laravel` scaffold: Ubuntu 22.04 + **PHP 8.4**-fpm (Symfony 8 requires ≥8.4; set via `fly.toml` `[build.args] PHP_VERSION = '8.4'`) + nginx + supervisor; `composer install --no-dev --optimize-autoloader` in the build. **Front-end assets are built on the host (`npm run build`) and baked via `COPY` — NOT in a Node build stage**: the Laravel **Wayfinder** Vite plugin shells out to `php artisan wayfinder:generate`, and a Node-only stage has no PHP (the launch-generated Node stage failed with `php: not found` until removed). The `.sqlite` is carried in by the same `COPY . /var/www/html` (`.dockerignore` deliberately does **not** exclude it). The ~1.2 GB DB makes the build-context upload the slow part of each deploy.

**Runtime config** (`fly.toml [env]` — the §6.2 + §7 hardening): `APP_ENV=production`, `APP_DEBUG=false`, `APP_URL=https://jobs.ubeyd.dev`, `DB_CONNECTION=sqlite` at `/var/www/html/database/database.sqlite`, `CACHE_STORE=file`, `QUEUE_CONNECTION=sync`, `SESSION_DRIVER=cookie` + `SESSION_SECURE_COOKIE=true`. Journal mode ships as `delete` (per §4.1 — fine, zero writers). **SSR disabled** (`config/inertia.php` default flipped to `false` — no SSR/Node server in the container). **`trustProxies(at: '*')`** in `web/bootstrap/app.php` so the HTTPS scheme + client IP read correctly behind Fly's edge proxy.

**The cold-start fix (the one real surprise).** The results page is CPU-bound — the composite scorer materializes every matching row in PHP (§20.3 / §6.1), so a cold full-corpus query runs **~3 min** on `shared-cpu-1x`, and scale-to-zero made *every* idle visit pay it → 504s at nginx's 60 s default. Three mitigations shipped together: **(1)** the **always-warm machine** (`min=1`) keeps opcache + the cache hot; **(2)** the **results page is cached in production** — `ResultsController` wraps its props in `Cache::remember` (file store, 1-day TTL, key = `sha1` of filter-state + page). The corpus is read-only per image, so a cached page can never be stale, and a refresh ships a new image with a fresh empty cache → **no invalidation logic needed**; **(3)** **raised timeouts** (nginx `fastcgi_read_timeout 300s`, PHP `max_execution_time 300`) so the one-time cold compute *completes* instead of 504-ing. Net: first hit per distinct view is slow once, every subsequent hit is instant.

**Domain + TLS.** `jobs.ubeyd.dev` — registrar **Porkbun**, DNS on Porkbun's nameservers (their backend is "powered by Cloudflare" but it's **plain authoritative DNS, no Cloudflare proxy** — there is no orange/grey-cloud toggle to set). Two records on the `jobs` subdomain: `A → 66.241.124.213` (Fly shared v4), `AAAA → 2a09:8280:1::12f:94a:0` (Fly dedicated v6). Cert via `fly certs add jobs.ubeyd.dev` → Let's Encrypt (rsa+ecdsa), auto-renews; validates automatically once the records resolve (took a few minutes). The Hashnode blog at the apex `ubeyd.dev` is untouched — `jobs` is an independent subdomain.

**Public hygiene (§10).** `noindex` (meta-robots + `robots.txt Disallow: /`) + a visible disclaimer line naming **Imagine Foundation e.V.** + force-HTTPS. No throttle middleware (near-moot at single-user; revisit if a bot shows up).

### 12.1 The refresh → deploy loop

Shape 1 from §5 — the pipeline stays entirely local. To publish fresh data:

1. **On the Mac:** `bin/refresh.sh` rebuilds `web/database/database.sqlite`. The heavy pipeline (Python venv, multi-GB per-job JSON, the local Ollama Phase-9 model) and any `OLLAMA_API_KEY` **stay on the Mac** — the Fly box never sees them.
2. **Only if front-end code changed:** `cd web && npm run build`. A pure *data* refresh skips this — the already-built `public/build` is reused (and re-baked).
3. **Ship it:** `cd web && fly deploy`. Builds a new image with the fresh `.sqlite` baked in and rolls the warm machine. `fly deploy` ships the **working tree**, not git — so committing/merging is repo hygiene, independent of deploying.
4. **Re-warm:** the new image has an empty results-cache, so load **<https://jobs.ubeyd.dev>** once after deploy (first hit re-runs the scorer ~once and repopulates; won't 504 thanks to the 300 s timeouts). Every subsequent hit is instant.

### 12.2 Paused since 2026-09-02

The deployment is paused to save cost. The machine still exists, with the image and the baked database intact, but it is stopped and nothing wakes it, so **<https://jobs.ubeyd.dev>** returns a 503 from Fly Proxy for as long as the pause lasts. The "always-warm" host shape described above is therefore not the live state; this subsection is.

**What changed.** Two lines in `web/fly.toml`, with a comment above the `[http_service]` block carrying the same recipe: `auto_start_machines = false` (was `true`) and `min_machines_running = 0` (was `1`). `auto_stop_machines = 'stop'` is unchanged. The first line is the one that holds the pause; a plain `fly machine stop` on the old config would have been undone by the next HTTP request, because Fly's docs define `auto_start_machines` as "Whether Fly Proxy should automatically start Machines based on requests and capacity." The second line lets the proxy switch the machine off by itself, which is what happened: the config deploy started the machine at 10:31 UTC and the proxy stopped it at 10:37 UTC with no manual stop at all. Fly's docs describe exactly this combination: "if `auto_start_machines = false` and `auto_stop_machines = "stop"`, then Fly Proxy automatically stops your Machines when there's low traffic but doesn't start them again."

**What it costs now.** Compute billing stops with the machine. Per Fly's pricing page, "For stopped Machines we charge only for the root file system (rootfs) needed for each Machine," and "Each 1GB of rootfs for a Machine stopped for 30 days is $0.15," prorated per second per the billing page. The app has no volumes, and its shared IPv4 plus dedicated IPv6 are free, so rootfs is the only line. The image is 0.67 GB compressed and carries the 1.10 GB database, so the billed rootfs is probably about 2 GB, or roughly $0.30 per month; the exact figure is on the machine page in the dashboard under "RootFS size" (it read "Pending Sync" while the machine was running) and on <https://fly.io/dashboard/personal/usage/stopped-machine> once the stopped time accrues.

**How the config was applied without a rebuild.** `fly deploy -i registry.fly.io/european-job-finder:deployment-01M0SNMHK98E6ANE1NMA628998` pushes a new fly.toml against the image already in Fly's registry, so a config-only change skips the Docker build and the ~1.2 GB context upload. Worth remembering for any future service-config tweak.

**To unpause.** Restore the two values in `web/fly.toml` (`auto_start_machines = true`, `min_machines_running = 1`), delete the pause comment, and run `cd web && fly deploy`. Use the plain form, not `-i`, whenever the database or code has moved on since the pause, because the paused image is frozen at the 2026-08-24 corpus. Then re-warm per step 4 of §12.1. Confirm with `fly machine list`, which should show the machine `started`, and with `fly machine status <id> --display-config`, which should report `autostart: true`.

---

## Sources

Verification status from the [#136](https://github.com/Ubeydu/imaginejobs/issues/136) deep-research pass (23 sources / 113 claims; the verification phase was partially truncated by a session-quota wall, so some claims are *sourced + quoted but not adversarially verified* — marked inline). Pricing re-verified by direct fetch 2026-06-10.

- [sqlite.org/wal.html](https://sqlite.org/wal.html) — WAL file-swap + read-only constraints *(3-0 confirmed)*
- [fly.io/docs/about/pricing](https://fly.io/docs/about/pricing/) — Fly compute + volume pricing *(direct-verified 2026-06-10)*
- [fly.io/docs/mpg](https://fly.io/docs/mpg/) — Fly Managed Postgres $38/mo floor *(direct-verified 2026-06-10)*
- [fly.io/docs/rails/advanced-guides/sqlite3](https://fly.io/docs/rails/advanced-guides/sqlite3/) — Fly needs Volume (rootfs overwritten) *(3-0 confirmed)*; Volumes-single-region claim *(refuted 0-3)*
- [fly.io/blog/making-datasets-fly-with-datasette-and-fly](https://fly.io/blog/making-datasets-fly-with-datasette-and-fly/) — bake-into-image pattern *(sourced, verification abstained)*
- [github.com/nunomaduro/laravel-optimize-database](https://github.com/nunomaduro/laravel-optimize-database) — WAL+busy_timeout+synchronous=NORMAL baseline *(3-0 confirmed)*
- [github.com/swiss-devjoy/laravel-optimize-sqlite](https://github.com/swiss-devjoy/laravel-optimize-sqlite) — applies prod PRAGMAs per-connection *(3-0 confirmed)*
- [cloud.laravel.com/docs/pricing](https://cloud.laravel.com/docs/pricing) — Starter $5/mo+usage; **no SQLite product** *(3-0 confirmed)*
- [hetzner.com/cloud](https://www.hetzner.com/cloud) — CX22 €3.79/mo (2 vCPU/4 GB/40 GB); CPX11/21 specs *(search-verified 2026-06-10; price adjustment in force since 2026-04-01)*
- [supabase.com/pricing](https://supabase.com/pricing) — Free 500 MB / Pro $25/mo *(sourced, verification abstained)*
- [postgresql.org/docs/current/pgtrgm.html](https://www.postgresql.org/docs/current/pgtrgm.html) — pg_trgm similarity, no BM25 *(sourced, verification abstained — but well-established)*
- [laravel-news.com/using-sqlite-in-production-with-laravel](https://laravel-news.com/using-sqlite-in-production-with-laravel) — SQLite write-lock flip-point *(sourced, verification abstained)*

---

*Investigation completed 2026-06-10 against `c169b28` on `main`. DB composition + WAL-state facts measured on the live `web/database/database.sqlite`. Pricing valid as of the fetch date; re-verify at purchase time.*
