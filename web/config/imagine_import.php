<?php

/*
|--------------------------------------------------------------------------
| Imagine import — refresh model + input paths
|--------------------------------------------------------------------------
|
| Drives `php artisan imagine:import` (the analysis-to-app bridge command,
| issue #42). The command is **wipe-and-replace**: drops every business
| table, re-creates them, re-imports from the JSON / JSONL files listed
| under `sources` below. Two runs against identical sources produce
| byte-identical databases.
|
| ─── Refresh model ─────────────────────────────────────────────────────
|
| Use `bin/refresh.sh` to run the full chain end-to-end (issue #42
| Increment 12). The script chains the 13 steps below in dependency
| order, with `set -euo pipefail` so a partial-output crash halts the
| chain instead of poisoning downstream phases. By default it deletes
| derived JSONLs first to guarantee a clean rebuild — this is required
| for the rare case where pipeline code (e.g. tech_vocabulary.py) changed
| and you want every record re-classified, since `tech_phase4_extract`
| has a resume-by-id mechanism that would otherwise skip already-seen ids.
|
| If you ever need to run the chain by hand (debugging, partial reruns):
|
|   ──── Crawler (resume-aware per CLAUDE.md):
|     caffeinate -i python3 -u research/filtered_per_job.py \
|       2>&1 | tee -a research/filtered_crawl/run.log
|
|   ──── Phase 1 — language detection:
|     python3 pipeline/lang_phase1_scan.py
|       → pipeline/data/lang_phase1/per_record_lang.jsonl
|     python3 pipeline/lang_phase1_apply.py
|       → pipeline/data/lang_phase1/per_record_requires_languages.jsonl
|
|   ──── Phase 2 — years extraction:
|     python3 pipeline/years_phase2_scan.py
|       → pipeline/data/years_phase2/per_record_years.jsonl
|
|   ──── Phase 3 — role classification:
|     python3 pipeline/role_phase3_strip.py
|       → pipeline/data/role_phase3/per_record_titles.jsonl
|     python3 pipeline/role_phase3_classify_heuristic.py
|       → pipeline/data/role_phase3/heuristic_classifications.jsonl
|
|   ──── Phase 4 — tech-stack extraction:
|     python3 pipeline/tech_phase4_extract_corpus.py
|       → pipeline/data/tech_phase4/per_record_tech.jsonl
|     (NB: this script is append-mode + resume-by-id. Delete the output
|     file first if you want a fresh re-classification.)
|
|   ──── Phase 5 — dedup (four steps in order):
|     python3 pipeline/dedup_phase5_hash.py
|       → pipeline/data/phase5/per_record_dedup.jsonl
|     python3 pipeline/dedup_phase5_cluster.py
|       → pipeline/data/phase5/clusters_s1.jsonl
|     python3 pipeline/dedup_phase5_minhash.py
|       → pipeline/data/phase5/clusters_s2_t085.jsonl
|     python3 pipeline/dedup_phase5_finalize.py
|       → pipeline/data/phase5/per_record_dedup_final.jsonl
|
|   ──── Reference seeds (only re-run if upstream Python changed):
|     python3 pipeline/tech_phase4_export_seed.py
|       → pipeline/data/tech_phase4/tech_terms_seed.json
|     (industry_tag alias map at research/industry_tag_canonicalization/
|     data/proposed_alias_map.json is hand-curated; regenerated only when
|     re-running research/industry_tag_canonicalization/scan.py.)
|
|   ──── Import:
|     cd web && php artisan imagine:import
|
| Total wall-clock for a full refresh is ~15–20 min on M2 Pro,
| dominated by Phase 5 (~9 min) and the per-job crawl (variable).
|
| ─── Deliberately NOT supported ────────────────────────────────────────
|
|   - Incremental / row-level updates. The wipe-and-replace strategy is
|     simpler, deterministic, and adequate at V1 scale (~22.5k records,
|     ~2 min import). Incremental update logic adds significant complexity
|     for marginal benefit.
|
|   - Live / scheduled automatic crawls. V1 is snapshot-based per
|     `docs/findings.md` and `CLAUDE.md`. Scheduled crawls would need
|     job queues, monitoring, error handling, and per-record provenance
|     tracking — a separate V2 effort.
|
|   - User-state preservation across imports. V1 ships stateless (no
|     saved jobs, no apply-tracker, no accounts) per `findings.md` §18.
|     The day user-state lands, this command's wipe-and-replace contract
|     will need to learn to PRESERVE specific user-state tables.
|
*/

$projectRoot = env('IMAGINE_PROJECT_ROOT') ?: dirname(base_path());

return [

    // Absolute filesystem path to the imaginejobs/ repo root. Resolved
    // from Laravel's base_path() (which points at web/) by default;
    // override via the IMAGINE_PROJECT_ROOT env var if you ever move the
    // Laravel app to a different location relative to the data.
    'project_root' => $projectRoot,

    /*
    |--------------------------------------------------------------------------
    | Input data sources
    |--------------------------------------------------------------------------
    |
    | The 9 inputs the import command joins by job-id. Each path is
    | absolute (computed from project_root above). All paths must exist
    | at command start; the command bails fast if any are missing.
    */
    'sources' => [
        // Raw crawler output (snake_case listing API + camelCase per-job HTML).
        'listing_pages_dir' => $projectRoot.'/research/filtered_crawl/listing_pages',
        'per_job_dir' => $projectRoot.'/research/filtered_crawl/per_job',

        // Phase 1 — language detection (findings.md §13). The
        // requires_languages variant is the canonical filter signal;
        // primary_lang is included on the same lines.
        'lang_phase1' => $projectRoot.'/pipeline/data/lang_phase1/per_record_requires_languages.jsonl',

        // Phase 2 — years extraction (findings.md §15).
        'years_phase2' => $projectRoot.'/pipeline/data/years_phase2/per_record_years.jsonl',

        // Phase 3 — role taxonomy (findings.md §16). Heuristic classifier
        // output: per-record `role_category: [top_level, leaf]` +
        // `category_path` for the ~43% of records the keyword regex matches
        // at high confidence. The 57% with role_category=null fall back to
        // NULL until the deferred full-corpus LLM run lands. NB: the sibling
        // `per_record_titles.jsonl` is the strip-pipeline output (titles
        // only, no classification) and is NOT what we want here.
        'role_phase3' => $projectRoot.'/pipeline/data/role_phase3/heuristic_classifications.jsonl',

        // Phase 4 — tech stack (findings.md §17, post-Phase 4d).
        'tech_phase4' => $projectRoot.'/pipeline/data/tech_phase4/per_record_tech.jsonl',

        // Phase 5 — content-hash dedup (findings.md §18). Final dedup
        // verdict per record; co-records (cluster_strategy, cluster_size,
        // is_canonical) live on the same lines.
        'dedup_phase5' => $projectRoot.'/pipeline/data/phase5/per_record_dedup_final.jsonl',

        // Reference seeds.
        'tech_terms_seed' => $projectRoot.'/pipeline/data/tech_phase4/tech_terms_seed.json',
        'industry_tag_alias_map' => $projectRoot.'/research/industry_tag_canonicalization/data/proposed_alias_map.json',
    ],

    /*
    |--------------------------------------------------------------------------
    | Optional inputs (tolerated missing)
    |--------------------------------------------------------------------------
    |
    | Files that are only present after specific user actions; the import
    | command treats their absence as the no-op default. NOT validated by
    | the startup path-check (sources above); checked individually as needed.
    */
    'optional_sources' => [
        // Ghost-job sidecar — only produced when the user has run
        // `research/filtered_crawl.py --full` (or `bin/refresh.sh
        // --full-recrawl`). Absence means "no deletions known"; default
        // behavior treats every listing as not-deleted.
        'deleted_ids' => $projectRoot.'/research/filtered_crawl/deleted_ids.json',

        // Phase 9 — apply_gate / sponsorship / relocation / ats_gate
        // (issue #57; FE-1 schema columns added by #58). Produced by
        // `pipeline/phase9_extract_corpus.py`. Since #146 that runs a LOCAL
        // model (gemma4:12b-it-qat, keyless) by default; cloud is an explicit
        // PHASE9_CLOUD_MODEL + OLLAMA_API_KEY opt-in. OPTIONAL because
        // `bin/refresh.sh` skips the Phase 9 step gracefully when its backend
        // isn't ready (local daemon down / model not pulled, or cloud opted-in
        // without a key). On skip the import still completes: since #123 the
        // JSONL is preserved across refreshes, so previously-classified rows
        // keep their four phase9 columns POPULATED and only never-classified
        // IDs land NULL (the V1 UI's empty-state-graceful T19 rendering handles
        // that automatically). Only contains rows for canonicals + singletons +
        // skipped (dedup_canonical_id IS NULL); cluster members inherit via
        // the propagation rule in buildListingRow().
        'phase9' => $projectRoot.'/pipeline/data/phase9/per_record_phase9.jsonl',
    ],

    /*
    |--------------------------------------------------------------------------
    | Tier-4 country list (per #39, findings.md §10.x)
    |--------------------------------------------------------------------------
    |
    | 32 countries: EU (27) + EEA non-EU (Iceland, Liechtenstein, Norway)
    | + Switzerland + United Kingdom. Drives the per-entry contamination
    | filter applied to listing-page `location_details[]` at ingest. Mirror
    | of `research/tier4_contamination_scan/scan.py`'s TIER4 set; keep in
    | sync if either changes.
    */
    'tier4_countries' => [
        'Austria', 'Belgium', 'Bulgaria', 'Croatia', 'Cyprus', 'Czechia',
        'Denmark', 'Estonia', 'Finland', 'France', 'Germany', 'Greece',
        'Hungary', 'Iceland', 'Ireland', 'Italy', 'Latvia', 'Liechtenstein',
        'Lithuania', 'Luxembourg', 'Malta', 'Netherlands', 'Norway',
        'Poland', 'Portugal', 'Romania', 'Slovakia', 'Slovenia', 'Spain',
        'Sweden', 'Switzerland', 'United Kingdom',
    ],

    /*
    |--------------------------------------------------------------------------
    | Tier-4 country aliases (per scan.py _TIER4_ALIASES)
    |--------------------------------------------------------------------------
    |
    | Lowercase keys → canonical Tier-4 name. The Tier-4 filter
    | (Increment 3) consults this map AFTER lowercasing + postal-prefix
    | stripping to rescue entries like "uk" / "Czech Republic" /
    | "Great Britain" so they are not falsely flagged as contamination.
    | Per the contamination scan, this rescued ~1,694 entries from
    | false-positive flags at corpus scale.
    */
    'tier4_aliases' => [
        'uk' => 'United Kingdom',
        'u.k.' => 'United Kingdom',
        'great britain' => 'United Kingdom',
        'czech republic' => 'Czechia',
        'republic of ireland' => 'Ireland',
    ],

];
