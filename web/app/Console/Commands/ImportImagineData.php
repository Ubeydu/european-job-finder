<?php

namespace App\Console\Commands;

use App\Imagine\DeletedIdSet;
use App\Imagine\Description\ChromeStripper;
use App\Imagine\Tier4Filter;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Str;

/**
 * The analysis-to-app bridge command (issue #42).
 *
 * Reads the frozen Imagine corpus snapshot — listing-page JSONs +
 * per-job JSONs + 5 phase JSONLs + 2 reference JSON seeds — and
 * populates the SQLite database the V1 app reads from.
 *
 * Wipe-and-replace contract: drops every table, re-runs all migrations,
 * re-imports from the source files. Two runs against identical sources
 * produce byte-identical databases.
 *
 * Refresh model + scope are documented in `web/config/imagine_import.php`.
 *
 * Build status (incremental, per #42 plan):
 *   Increment 4: skeleton — validate paths, wipe, seed tech_terms only.
 *   Increment 5: organizations + organization_topics +
 *                organization_industry_tags (with alias map from
 *                research/industry_tag_canonicalization).
 *   Increment 6: listings — main fact table.
 *   Increment 7: locations — Tier-4 filter (#39) + T18 is_searchable rule.
 *   Increment 8: listing_languages + listing_tech_stack join tables.
 *   Increment 9: listings_fts — trigram-tokenized FTS5 index.
 *   Increment 10 (this commit): sanity-check report (DB size, percent
 *                populated, dedup view, FTS probes).
 *   Increment 11+: refresh chain (audit + bin/refresh.sh + refresh doc).
 */
class ImportImagineData extends Command
{
    /**
     * Listing-side `organization.topics` flat values → filter-API category
     * (per findings.md §2.5). The 3 corpus values are exhaustive; defensive
     * `unknown` fallback is logged but not blocking.
     */
    private const TOPIC_CATEGORY_MAP = [
        'Corporate' => 'company_type',
        'Start & Scale-Ups' => 'company_type',
        'Imagine Top Choice' => 'imagine_top_choice',
    ];

    /**
     * FTS5 virtual tables maintained by `rebuildFts()` keyed by table name,
     * value = display label (the SQLite tokenizer choice baked into the
     * table's CREATE VIRTUAL TABLE statement). The order also drives the
     * column order in the dual-tokenizer probe block in `printSanityReport()`
     * — trigram first, unicode61 second. Adding a future tokenizer (e.g. an
     * accent-stripped ascii index) is a one-line edit here plus a sibling
     * migration; `rebuildFts()` and the sanity probes pick it up
     * automatically.
     */
    private const FTS_TABLES = [
        'listings_fts' => 'trigram',
        'listings_fts_word' => 'unicode61',
    ];

    protected $signature = 'imagine:import
        {--dry-run : Validate inputs and print plan; do not modify the database}';

    protected $description = 'Import the Imagine corpus snapshot into SQLite (analysis-to-app bridge, #42).';

    public function handle(): int
    {
        $start = microtime(true);

        // Reading 23k slim listing records + 22k slim phase records into
        // memory comfortably exceeds PHP's default 128 MB. 512 MB is well
        // within the budget of an M2 Pro and any modern dev box.
        ini_set('memory_limit', '512M');

        $this->info('=== imagine:import ===');

        if (! $this->validateSources()) {
            return self::FAILURE;
        }

        if ($this->option('dry-run')) {
            $this->warn('--dry-run set; stopping before any DB changes.');

            return self::SUCCESS;
        }

        $this->wipeAndMigrate();
        $techCount = $this->seedTechTerms();
        $orgCounts = $this->seedOrganizations();
        $listingCounts = $this->seedListings();
        $tombstoneCounts = $this->seedDeletedListings();
        $locCounts = $this->seedLocations();
        $langJoinCount = $this->seedListingLanguages();
        $techJoinCount = $this->seedListingTechStack();
        $ftsCounts = $this->rebuildFts();

        // Refresh SQLite optimizer statistics. Without this, filter-axis
        // counts that join through EXISTS subqueries can hit pathological
        // plans (e.g. picking the country index over listing_id), which
        // pushes the FE-5 sidebar count refresh from ~70 ms to 5+ s per
        // axis. ANALYZE is fast (< 1 s on the V1 corpus) and persists in
        // the DB file, so we run it once at the end of every import.
        $this->info('  → running ANALYZE to refresh query-planner statistics');
        DB::statement('ANALYZE');

        $elapsed = round(microtime(true) - $start, 1);
        $this->newLine();
        $this->info("✓ Done in {$elapsed}s.");
        $this->info("  tech_terms: {$techCount} rows");
        $this->info("  organizations: {$orgCounts['orgs']} rows");
        $this->info("  organization_topics: {$orgCounts['topics']} rows");
        $this->info("  organization_industry_tags: {$orgCounts['tags']} rows");
        $deletedSuffix = $tombstoneCounts['deletions_known']
            ? ", {$tombstoneCounts['inserted']} tombstones (is_deleted=true) from deleted_ids sidecar"
            : ' (no deletion sidecar — run `bin/refresh.sh --full-recrawl` to detect)';
        $this->info("  listings: {$listingCounts['rows']} rows ({$listingCounts['polluted']} polluted){$deletedSuffix}");
        if ($tombstoneCounts['orphan_orgs_added'] > 0) {
            $this->info("  → {$tombstoneCounts['orphan_orgs_added']} orphan organizations recovered from deleted-IDs' per-job JSONs");
        }
        if ($tombstoneCounts['skipped_no_per_job'] > 0) {
            $this->warn("  ! {$tombstoneCounts['skipped_no_per_job']} deleted IDs had no per-job JSON (true ghosts; not tombstoned)");
        }
        if ($tombstoneCounts['skipped_malformed'] > 0) {
            $this->warn("  ! {$tombstoneCounts['skipped_malformed']} deleted IDs had unreadable per-job JSON (not tombstoned)");
        }
        if ($tombstoneCounts['skipped_active'] > 0) {
            $this->warn("  ! {$tombstoneCounts['skipped_active']} deleted IDs were re-listed (live in fresh crawl); kept active, not tombstoned");
        }
        $this->info("  locations: {$locCounts['rows']} rows ({$locCounts['dropped']} non-Tier-4 entries dropped)");
        $this->info("  listing_languages: {$langJoinCount['rows']} rows");
        $this->info("  listing_tech_stack: {$techJoinCount['rows']} rows ({$techJoinCount['unknown']} unknown terms skipped)");
        foreach (self::FTS_TABLES as $table => $tokenizer) {
            $this->info("  {$table}: {$ftsCounts[$table]} rows indexed ({$tokenizer} tokenizer)");
        }

        $this->printSanityReport();

        return self::SUCCESS;
    }

    /**
     * Verify every source path in config('imagine_import.sources') exists
     * on disk. Bail fast with a per-key report if any are missing.
     */
    protected function validateSources(): bool
    {
        $sources = config('imagine_import.sources');
        $missing = [];

        foreach ($sources as $key => $path) {
            if (! file_exists($path)) {
                $missing[$key] = $path;
            }
        }

        if (! empty($missing)) {
            $this->error('Missing source paths (cannot proceed):');
            foreach ($missing as $key => $path) {
                $this->error("  ✗ {$key}: {$path}");
            }

            return false;
        }

        $this->info('  ✓ all '.count($sources).' source paths exist');

        return true;
    }

    /**
     * Wipe and recreate the schema via `migrate:fresh`. This drops
     * every table including the inherited Laravel starter tables
     * (users, sessions, cache, etc.); V1 is stateless per
     * `docs/findings.md` §18, so nothing of value is lost.
     */
    protected function wipeAndMigrate(): void
    {
        $this->info('Wiping and re-running migrations...');
        Artisan::call('migrate:fresh', ['--force' => true], $this->getOutput());
    }

    /**
     * Seed the 389-entry `tech_terms` reference table from the JSON
     * seed produced by `pipeline/tech_phase4_export_seed.py`.
     */
    protected function seedTechTerms(): int
    {
        $path = config('imagine_import.sources.tech_terms_seed');
        $rows = json_decode(file_get_contents($path), true);

        if (! is_array($rows) || empty($rows)) {
            $this->error("tech_terms_seed.json is empty or malformed: {$path}");

            return 0;
        }

        // 389 rows; one INSERT is fine. Larger join tables will chunk later.
        DB::table('tech_terms')->insert($rows);

        return count($rows);
    }

    /**
     * Build the organizations + organization_topics +
     * organization_industry_tags tables from the listing-page JSONs.
     *
     * Two-pass strategy:
     *
     *   1. Walk every listing page; for each unique `organization.id`,
     *      capture name/logo/headcount/stage/topics/industry_tags from
     *      the listing-side block (canonical for topics + industry_tags).
     *      Also remember every job_id per org for slug lookup in pass 2.
     *
     *   2. For each org, find the first per-job JSON whose `id` belongs
     *      to that org and pull the slug from its `organization.slug`
     *      field. The listing-side block carries no slug; per-job is the
     *      only source.
     *
     * Then canonicalize industry tags through the alias map produced by
     * `research/industry_tag_canonicalization/scan.py` (collapses
     * "Travel and Tourism" → "Travel & Tourism" and 29 other variants
     * per docs/investigation/industry_tag_canonicalization.md), dedupe,
     * and insert.
     *
     * @return array{orgs: int, topics: int, tags: int}
     */
    protected function seedOrganizations(): array
    {
        $this->info('Importing organizations (this is the first listing-page scan)...');

        // ─── Pass 1: scan listing pages ──────────────────────────────────
        $listingPagesDir = config('imagine_import.sources.listing_pages_dir');
        $files = glob($listingPagesDir.'/page-*.json');

        if (empty($files)) {
            $this->error("No listing pages found in {$listingPagesDir}");

            return ['orgs' => 0, 'topics' => 0, 'tags' => 0];
        }

        $orgs = [];          // org_id => associative metadata
        $orgJobIds = [];     // org_id => list<int> (for slug lookup pass)

        foreach ($files as $file) {
            $data = json_decode(file_get_contents($file), true);
            $jobs = $data['results']['jobs'] ?? [];

            foreach ($jobs as $job) {
                $orgBlock = $job['organization'] ?? null;
                if (! $orgBlock || ! isset($orgBlock['id'])) {
                    continue;
                }
                $orgId = (int) $orgBlock['id'];
                $jobId = $job['id'] ?? null;
                if ($jobId !== null) {
                    $orgJobIds[$orgId][] = (int) $jobId;
                }

                if (! isset($orgs[$orgId])) {
                    $orgs[$orgId] = [
                        'id' => $orgId,
                        'name' => $orgBlock['name'] ?? null,
                        'logo_url' => $orgBlock['logo_url'] ?? null,
                        'head_count' => $orgBlock['head_count'] ?? null,
                        'stage' => $orgBlock['stage'] ?? null,
                        'topics' => $orgBlock['topics'] ?? [],
                        'industry_tags' => $orgBlock['industry_tags'] ?? [],
                    ];
                }
            }
        }

        $this->info('  → '.count($orgs).' distinct orgs across '.count($files).' listing pages');

        // ─── Pass 2: fetch slugs from per-job JSONs ──────────────────────
        // Most orgs have ≥1 has_description=True job, so a per-job JSON
        // exists with the canonical Getro slug in `organization.slug`. Orgs
        // with ZERO has_description=True jobs (Omio, Scout24, ImmoScout24,
        // Forto in this corpus — 4 of ~98) were never per-job-crawled, so
        // we fall back to `Str::slug($name)`. The fallback is deterministic
        // and url-safe; a post-hoc duplicate check guards against collisions
        // with real Getro slugs.
        $perJobDir = config('imagine_import.sources.per_job_dir');
        $fallbackSlugged = [];
        foreach ($orgs as $orgId => &$org) {
            $org['slug'] = null;
            foreach ($orgJobIds[$orgId] ?? [] as $jobId) {
                $perJobPath = "{$perJobDir}/{$jobId}.json";
                if (! file_exists($perJobPath)) {
                    continue;
                }
                $perJob = json_decode(file_get_contents($perJobPath), true);
                $slug = $perJob['organization']['slug'] ?? null;
                if (is_string($slug) && $slug !== '') {
                    $org['slug'] = $slug;
                    break;
                }
            }
            if ($org['slug'] === null) {
                $org['slug'] = Str::slug($org['name'] ?? "org-{$orgId}");
                $fallbackSlugged[$orgId] = ['name' => $org['name'], 'slug' => $org['slug']];
            }
        }
        unset($org);

        if (! empty($fallbackSlugged)) {
            $this->warn('  ! '.count($fallbackSlugged).' orgs had no per-job JSON (zero has_description=True jobs); slug derived from name:');
            foreach ($fallbackSlugged as $orgId => $info) {
                $this->warn("      {$orgId}  '{$info['name']}'  →  '{$info['slug']}'");
            }
        }

        // Slug-uniqueness sanity check (Getro slug + name-derived fallback
        // should not collide; constraint would fire at insert otherwise).
        $slugCounts = array_count_values(array_column($orgs, 'slug'));
        $duplicateSlugs = array_filter($slugCounts, fn ($n) => $n > 1);
        if (! empty($duplicateSlugs)) {
            $this->error('  ✗ duplicate slugs detected across orgs (would fail UNIQUE constraint): '.json_encode($duplicateSlugs));
            throw new \RuntimeException('Duplicate org slug(s): '.implode(', ', array_keys($duplicateSlugs)));
        }

        // ─── Industry-tag alias map ──────────────────────────────────────
        $aliasMapPath = config('imagine_import.sources.industry_tag_alias_map');
        $aliasMap = json_decode(file_get_contents($aliasMapPath), true) ?: [];

        // ─── Build insert payloads ───────────────────────────────────────
        $orgRows = [];
        $topicRows = [];
        $tagRows = [];
        $unknownTopics = [];
        $tagsCollapsed = 0;

        foreach ($orgs as $org) {
            $orgRows[] = [
                'id' => $org['id'],
                'slug' => $org['slug'],
                'name' => $org['name'],
                'logo_url' => $org['logo_url'],
                'head_count' => $org['head_count'],
                'stage' => $org['stage'],
            ];

            // Topics: 3-value enum per findings.md §2.5; map to category.
            foreach (array_unique($org['topics']) as $topic) {
                $category = self::TOPIC_CATEGORY_MAP[$topic] ?? 'unknown';
                if ($category === 'unknown') {
                    $unknownTopics[$topic] = true;
                }
                $topicRows[] = [
                    'organization_id' => $org['id'],
                    'topic' => $topic,
                    'category' => $category,
                ];
            }

            // Industry tags: canonicalize through alias map; dedupe; insert.
            $rawCount = count($org['industry_tags']);
            $canonical = [];
            foreach ($org['industry_tags'] as $tag) {
                $canon = $aliasMap[$tag] ?? $tag;
                $canonical[$canon] = true;
            }
            $tagsCollapsed += $rawCount - count($canonical);

            foreach (array_keys($canonical) as $tag) {
                $tagRows[] = [
                    'organization_id' => $org['id'],
                    'tag' => $tag,
                ];
            }
        }

        if (! empty($unknownTopics)) {
            $this->warn('  ! unknown topic values (mapped to category=unknown): '
                .implode(', ', array_keys($unknownTopics)));
        }

        // ─── Insert ──────────────────────────────────────────────────────
        DB::table('organizations')->insert($orgRows);
        if (! empty($topicRows)) {
            DB::table('organization_topics')->insertOrIgnore($topicRows);
        }
        if (! empty($tagRows)) {
            DB::table('organization_industry_tags')->insertOrIgnore($tagRows);
        }

        $this->info("  → alias map collapsed {$tagsCollapsed} duplicate-variant tags into canonicals");

        return [
            'orgs' => count($orgRows),
            'topics' => count($topicRows),
            'tags' => count($tagRows),
        ];
    }

    /**
     * Build the `listings` fact table — 22,503 rows joined by job-id from:
     *
     *   1. listing-page JSONs (canonical for title, organization_id,
     *      work_mode, seniority, comp_*, has_description, url, created_at,
     *      skills)
     *   2. per-job JSONs (description HTML+text, posted_at, expires_at,
     *      closed_at, description_last_updated_at as ISO→unix,
     *      jobFunctions)
     *   3. lang_phase1 JSONL — primary_language, is_polluted
     *   4. years_phase2 JSONL — extracted_years_min/max/role_specific
     *   5. role_phase3 (heuristic_classifications) — role_top_level/
     *      leaf/path/confidence ('high' for ~43% match, NULL otherwise)
     *   6. phase5 dedup_final — dedup_canonical_id, cluster_strategy,
     *      cluster_size, is_canonical
     *   7. phase9 (per_record_phase9.jsonl, #57) — apply_gate, sponsorship,
     *      relocation, ats_gate_suspected. The extractor only emits rows
     *      for canonicals + singletons + skipped (dedup_canonical_id IS
     *      NULL). Cluster members inherit their canonical's row via the
     *      propagation step inside the row loop:
     *
     *          $phase9Key = $dedup_canonical_id ?? $id;
     *          $phase9Row = $phase9ById[$phase9Key] ?? null;
     *
     *      NULL handling: when the extractor hasn't reached an id yet,
     *      or the canonical's LLM call deferred, all four phase9 columns
     *      land NULL. Per FE-1 / v1-frontend-plan.md decision C, the V1 UI
     *      ships empty-state-graceful and renders T19 affordances only
     *      when the columns are non-null, so a partial extraction still
     *      yields a coherent UI.
     *
     * Driver: lang_phase1 ids (the 22,503 has_description=True records the
     * phases ran on). The 1,153 Tier-4 records with has_description=False
     * are deliberately excluded — no per-job JSON, no phase outputs.
     *
     * Insert: 500-row chunks inside one transaction. ~30 sec wall on M2.
     *
     * Polluted records (~295 per findings.md §11) are kept with
     * is_polluted=true; their description-derived columns are NULL by
     * construction (the phases skipped them).
     *
     * @return array{rows: int, polluted: int}
     */
    protected function seedListings(): array
    {
        $this->info('Importing listings (joining 6 sources by job-id)...');

        $listingByJobId = $this->indexListingPages();
        $perJobDir = config('imagine_import.sources.per_job_dir');
        $yearsById = $this->indexJsonlSlim(
            config('imagine_import.sources.years_phase2'),
            ['min', 'max', 'role_specific'],
        );
        $rolesById = $this->indexJsonlSlim(
            config('imagine_import.sources.role_phase3'),
            ['role_category', 'category_path'],
        );
        $dedupById = $this->indexJsonlSlim(
            config('imagine_import.sources.dedup_phase5'),
            ['dedup_canonical_id', 'cluster_size', 'is_canonical', 'cluster_strategy'],
        );

        // Phase 9 (#57). The extractor only emits rows for canonicals +
        // singletons + skipped; cluster members are NOT in this map and
        // pick up their canonical's row at compose-time in buildListingRow().
        // Lives under `optional_sources` because `bin/refresh.sh` supports
        // the skip-on-missing-OLLAMA_API_KEY path; `indexJsonlSlim()`
        // returns an empty map if the file is absent, in which case the
        // four phase9 columns land NULL across the board (the V1 UI's
        // empty-state-graceful T19 rendering handles that case).
        $phase9ById = $this->indexJsonlSlim(
            config('imagine_import.optional_sources.phase9'),
            ['apply_gate', 'sponsorship', 'relocation', 'ats_gate_suspected'],
        );

        // Tombstones for IDs in the deleted_ids.json sidecar are inserted
        // by a separate pass (`seedDeletedListings()`); the active-listings
        // path here only sees IDs present in the regenerated phase outputs,
        // none of which contain deleted IDs by construction (#48).
        //
        // The deleted-id set (if the sidecar exists) lets us split the
        // skip-warning into "will be tombstoned upstream" vs "pre-baseline
        // -snapshot orphan with no referent anywhere"; see #49 +
        // docs/investigation/orphan_per_job_jsons.md.
        $deletedIdSet = DeletedIdSet::fromConfig();
        $rowsBuffer = [];
        $totalInserted = 0;
        $polluted = 0;
        $skipped = 0;
        $skippedTombstoned = 0;
        $skippedTrueOrphan = 0;
        $missingListing = 0;
        $missingPerJob = 0;

        $langPath = config('imagine_import.sources.lang_phase1');
        $fp = fopen($langPath, 'r');
        if ($fp === false) {
            throw new \RuntimeException("Could not open {$langPath}");
        }

        DB::transaction(function () use ($fp, $listingByJobId, $perJobDir, $yearsById, $rolesById, $dedupById, $phase9ById, $deletedIdSet, &$rowsBuffer, &$totalInserted, &$polluted, &$skipped, &$skippedTombstoned, &$skippedTrueOrphan, &$missingListing, &$missingPerJob) {
            while (($line = fgets($fp)) !== false) {
                $lang = json_decode(trim($line), true);
                if (! is_array($lang) || ! isset($lang['id'])) {
                    continue;
                }
                $id = (int) $lang['id'];

                $listing = $listingByJobId[$id] ?? null;
                if ($listing === null) {
                    $missingListing++;
                    $skipped++;
                    if (isset($deletedIdSet[$id])) {
                        $skippedTombstoned++;
                    } else {
                        $skippedTrueOrphan++;
                    }

                    continue;
                }

                // Stream per-job JSON on demand to keep memory bounded
                // (pre-loading all 22,503 exceeds PHP's default 128 MB).
                $perJobPath = "{$perJobDir}/{$id}.json";
                $perJob = null;
                if (file_exists($perJobPath)) {
                    $perJobRaw = file_get_contents($perJobPath);
                    $perJob = $perJobRaw !== false ? json_decode($perJobRaw, true) : null;
                }
                if ($perJob === null && ! ($lang['polluted'] ?? false)) {
                    $missingPerJob++;
                }

                $isPolluted = (bool) ($lang['polluted'] ?? false);
                if ($isPolluted) {
                    $polluted++;
                }

                // Phase 9 propagation rule: cluster members inherit their
                // canonical's row (the extractor only emits canonicals);
                // canonicals / singletons / skipped use their own row.
                $dedupRow = $dedupById[$id] ?? null;
                $canonicalId = $dedupRow['dedup_canonical_id'] ?? null;
                $phase9Key = $canonicalId !== null ? (int) $canonicalId : $id;
                $phase9Row = $phase9ById[$phase9Key] ?? null;

                $rowsBuffer[] = $this->buildListingRow(
                    $id,
                    $listing,
                    $perJob,
                    $lang,
                    $yearsById[$id] ?? null,
                    $rolesById[$id] ?? null,
                    $dedupRow,
                    $phase9Row,
                    false,
                );

                if (count($rowsBuffer) >= 500) {
                    DB::table('listings')->insert($rowsBuffer);
                    $totalInserted += count($rowsBuffer);
                    $rowsBuffer = [];
                }
            }

            if (! empty($rowsBuffer)) {
                DB::table('listings')->insert($rowsBuffer);
                $totalInserted += count($rowsBuffer);
                $rowsBuffer = [];
            }
        });

        fclose($fp);

        if ($skipped > 0) {
            if (! empty($deletedIdSet)) {
                // #49: split skipped count into "will be tombstoned upstream"
                // vs "pre-baseline-snapshot orphan" so the warning isn't
                // misleading post-#48 (when seedDeletedListings() handles
                // the deleted-from-source slice via the sidecar).
                $this->warn("  ! {$skipped} lang_phase1 ids had no current listing-page record:");
                $this->warn("      → {$skippedTombstoned} will be tombstoned in seedDeletedListings() (deleted-from-source IDs)");
                $this->warn("      → {$skippedTrueOrphan} are pre-baseline-snapshot orphans (see docs/investigation/orphan_per_job_jsons.md)");
            } else {
                $this->warn("  ! {$skipped} lang_phase1 ids had no matching listing-page record (skipped)");
            }
        }
        if ($missingPerJob > 0) {
            $this->warn("  ! {$missingPerJob} non-polluted records had no per-job JSON (description fields = NULL)");
        }

        return [
            'rows' => $totalInserted,
            'polluted' => $polluted,
        ];
    }

    /**
     * Bug-fix for #48: insert tombstone rows for IDs in
     * `research/filtered_crawl/deleted_ids.json` that have a preserved
     * `per_job/{id}.json` on disk.
     *
     * Why a separate pass: `seedListings()` is driven by `lang_phase1.jsonl`,
     * which is regenerated from current listing pages each refresh. Deleted
     * IDs (by definition) are no longer in current listing pages, so they
     * are absent from every phase JSONL — meaning `seedListings()` never
     * sees them, and the previous in-loop `is_deleted=true` branch was
     * unreachable. Doing this in a second pass driven by the sidecar itself
     * is the structurally clean fix.
     *
     * What gets populated for a tombstone:
     *   - From per-job JSON: id, title, url, description (HTML + rendered),
     *     posted_at, expires_at, closed_at, description_last_updated_at,
     *     job_functions, organization_id.
     *   - Listing-side enums (seniority, work_mode, comp_*, skills): NULL,
     *     because their canonical source (the listing page) no longer has
     *     this record.
     *   - Derived signals (primary_language, extracted_years_*, role_*,
     *     dedup_*): NULL, because the pipeline never ran on these IDs.
     *   - is_deleted=true, is_polluted=false, is_canonical=true,
     *     cluster_size=1 (each tombstone is its own cluster).
     *
     * Org-orphan recovery: if a deleted ID's org is not in the
     * `organizations` table (because all of its current jobs were also
     * removed in this refresh), we insert a bare org row from the per-job
     * `organization` block before inserting the listing — otherwise the
     * organization_id FK would reject the tombstone.
     *
     * IDs with no per-job JSON on disk (~4% in today's snapshot) are true
     * ghosts (never crawled or pruned long ago) and are silently counted +
     * skipped — there is nothing to tombstone.
     *
     * @return array{inserted: int, orphan_orgs_added: int, skipped_no_per_job: int, skipped_malformed: int, skipped_active: int, deletions_known: bool}
     */
    protected function seedDeletedListings(): array
    {
        $deletedIdSet = DeletedIdSet::fromConfig();
        if (empty($deletedIdSet)) {
            return [
                'inserted' => 0,
                'orphan_orgs_added' => 0,
                'skipped_no_per_job' => 0,
                'skipped_malformed' => 0,
                'skipped_active' => 0,
                'deletions_known' => false,
            ];
        }

        $this->info('Importing tombstones for deleted IDs (sidecar found: '.count($deletedIdSet).' IDs)...');

        $perJobDir = config('imagine_import.sources.per_job_dir');
        $existingOrgIds = array_flip(DB::table('organizations')->pluck('id')->all());
        // IDs already inserted as ACTIVE listings by seedListings(). A job can
        // appear in deleted_ids.json AND remain live in the fresh crawl (it was
        // re-listed); the fresh crawl is authoritative, so it must NOT be
        // tombstoned — its PK already exists, which would raise a UNIQUE
        // constraint violation. Surfaced by the #134 recrawl (803 overlaps).
        $existingListingIds = array_flip(DB::table('listings')->pluck('id')->all());

        $listingsBuffer = [];
        $orphanOrgsBuffer = [];
        $orphanOrgIdsSeen = [];
        $inserted = 0;
        $orphansAdded = 0;
        $skippedNoPerJob = 0;
        $skippedMalformed = 0;
        $skippedActive = 0;

        DB::transaction(function () use ($deletedIdSet, $perJobDir, $existingOrgIds, $existingListingIds, &$listingsBuffer, &$orphanOrgsBuffer, &$orphanOrgIdsSeen, &$inserted, &$orphansAdded, &$skippedNoPerJob, &$skippedMalformed, &$skippedActive) {
            foreach (array_keys($deletedIdSet) as $id) {
                // Re-listed: present in the fresh crawl as an active listing.
                // Keep it active; tombstoning would collide on listings.id.
                if (isset($existingListingIds[$id])) {
                    $skippedActive++;

                    continue;
                }

                $perJobPath = "{$perJobDir}/{$id}.json";
                if (! file_exists($perJobPath)) {
                    $skippedNoPerJob++;

                    continue;
                }

                $raw = file_get_contents($perJobPath);
                $perJob = $raw !== false ? json_decode($raw, true) : null;
                if (! is_array($perJob) || ! isset($perJob['organization']['id'])) {
                    $skippedMalformed++;

                    continue;
                }

                $orgId = (int) $perJob['organization']['id'];

                // Recover orphan org if needed (FK-safe: insert before the
                // listing references it). Buffered + de-duped within the
                // pass so an org orphaned by N deleted IDs gets one row.
                if (! isset($existingOrgIds[$orgId]) && ! isset($orphanOrgIdsSeen[$orgId])) {
                    $orphanOrgsBuffer[] = $this->buildOrphanOrgRow($perJob['organization']);
                    $orphanOrgIdsSeen[$orgId] = true;
                    $orphansAdded++;

                    if (count($orphanOrgsBuffer) >= 200) {
                        DB::table('organizations')->insertOrIgnore($orphanOrgsBuffer);
                        $orphanOrgsBuffer = [];
                    }
                }

                $listingsBuffer[] = $this->buildTombstoneRow($id, $perJob);

                if (count($listingsBuffer) >= 500) {
                    if (! empty($orphanOrgsBuffer)) {
                        DB::table('organizations')->insertOrIgnore($orphanOrgsBuffer);
                        $orphanOrgsBuffer = [];
                    }
                    DB::table('listings')->insert($listingsBuffer);
                    $inserted += count($listingsBuffer);
                    $listingsBuffer = [];
                }
            }

            if (! empty($orphanOrgsBuffer)) {
                DB::table('organizations')->insertOrIgnore($orphanOrgsBuffer);
                $orphanOrgsBuffer = [];
            }
            if (! empty($listingsBuffer)) {
                DB::table('listings')->insert($listingsBuffer);
                $inserted += count($listingsBuffer);
                $listingsBuffer = [];
            }
        });

        return [
            'inserted' => $inserted,
            'orphan_orgs_added' => $orphansAdded,
            'skipped_no_per_job' => $skippedNoPerJob,
            'skipped_malformed' => $skippedMalformed,
            'skipped_active' => $skippedActive,
            'deletions_known' => true,
        ];
    }

    /**
     * Build an `organizations`-table row for an orphan org recovered from
     * a deleted ID's per-job JSON. Fields available from per-job camelCase
     * are slimmer than the listing-side block — no `topics`, no flat
     * industry_tags string list — so those columns stay NULL.
     */
    protected function buildOrphanOrgRow(array $orgBlock): array
    {
        $orgId = (int) $orgBlock['id'];
        $name = $orgBlock['name'] ?? "org-{$orgId}";
        // Use the canonical Getro slug from per-job; fall back to a
        // name-derived slug. UNIQUE constraint will throw on collision —
        // acceptable, as it would surface a real data-shape surprise.
        $slug = $orgBlock['slug'] ?? null;
        if (! is_string($slug) || $slug === '') {
            $slug = Str::slug($name) ?: "org-{$orgId}";
        }

        return [
            'id' => $orgId,
            'slug' => $slug,
            'name' => $name,
            'logo_url' => $orgBlock['logoUrl'] ?? null,
            'head_count' => isset($orgBlock['approxEmployees']) ? (int) $orgBlock['approxEmployees'] : null,
            'stage' => $orgBlock['stage'] ?? null,
        ];
    }

    /**
     * Compose one tombstone listings-table row from a deleted ID's
     * per-job JSON. Listing-side and derived columns are NULL by
     * construction; see `seedDeletedListings()` doc-block for the
     * full nullability contract.
     */
    protected function buildTombstoneRow(int $id, array $perJob): array
    {
        $rawDescriptionHtml = $perJob['description'] ?? null;
        // #89: strip iCIMS ATS template chrome before storing + rendering, so
        // description_html (display) and description_text (FTS) land clean.
        $descriptionHtml = $rawDescriptionHtml !== null
            ? (new ChromeStripper)->strip($rawDescriptionHtml)
            : null;
        $descriptionText = $descriptionHtml !== null
            ? $this->renderHtmlText($descriptionHtml)
            : null;

        $postedAt = $this->isoToUnix($perJob['postedAt'] ?? null);
        // `created_at` is NOT NULL in the schema. Per-job's `createdAt`
        // is usually missing; fall back to `postedAt`, then to 0.
        $createdAt = $perJob['createdAt'] ?? null;
        $createdAtUnix = is_int($createdAt) ? $createdAt : ($postedAt ?? 0);

        return [
            'id' => $id,
            'organization_id' => (int) $perJob['organization']['id'],
            'title' => $perJob['title'] ?? "deleted-{$id}",
            'description_html' => $descriptionHtml,
            'description_text' => $descriptionText,
            'url' => $perJob['url'] ?? '',
            'created_at' => $createdAtUnix,
            'has_description' => is_string($descriptionText) && $descriptionText !== '',
            'seniority' => null,
            'work_mode' => null,

            'comp_min_cents' => null,
            'comp_max_cents' => null,
            'comp_currency' => null,
            'comp_period' => null,
            'comp_offers_equity' => null,

            'posted_at' => $postedAt,
            'expires_at' => $this->isoToUnix($perJob['expiresAt'] ?? null),
            'closed_at' => $this->isoToUnix($perJob['closedAt'] ?? null),
            'description_last_updated_at' => $this->isoToUnix($perJob['descriptionLastUpdatedAt'] ?? null),

            'skills' => null,
            'job_functions' => isset($perJob['jobFunctions']) ? json_encode($perJob['jobFunctions'], JSON_UNESCAPED_UNICODE) : null,

            'primary_language' => null,
            'extracted_years_min' => null,
            'extracted_years_max' => null,
            'extracted_years_role_specific' => null,

            'role_top_level' => null,
            'role_leaf' => null,
            'role_path' => null,
            'role_confidence' => null,

            'dedup_canonical_id' => null,
            'cluster_size' => 1,
            'is_canonical' => true,
            'cluster_strategy' => null,

            // Phase 9 (#57): tombstones have no extractor data; the
            // listings vanished before the extractor saw them.
            'apply_gate' => null,
            'sponsorship' => null,
            'relocation' => null,
            'ats_gate_suspected' => null,

            'is_polluted' => false,
            'is_deleted' => true,
        ];
    }

    /**
     * Walk all listing pages once; build an id→slim-listing map containing
     * ONLY the fields needed by `seedListings()`. The full record shape is
     * too heavy to hold for all 23k jobs at once (PHP-array overhead pushes
     * us past the 128 MB limit). Locations data (`location_details`) lives
     * on the same pages but is fetched in a separate pass by Increment 7.
     */
    protected function indexListingPages(): array
    {
        $files = glob(config('imagine_import.sources.listing_pages_dir').'/page-*.json');
        $byId = [];
        foreach ($files as $file) {
            $data = json_decode(file_get_contents($file), true);
            foreach ($data['results']['jobs'] ?? [] as $job) {
                if (! isset($job['id'])) {
                    continue;
                }
                $byId[(int) $job['id']] = [
                    'organization_id' => isset($job['organization']['id']) ? (int) $job['organization']['id'] : null,
                    'title' => $job['title'] ?? null,
                    'has_description' => (bool) ($job['has_description'] ?? false),
                    'url' => $job['url'] ?? '',
                    'created_at' => (int) ($job['created_at'] ?? 0),
                    'seniority' => $job['seniority'] ?? null,
                    'work_mode' => $job['work_mode'] ?? null,
                    'comp_min_cents' => $job['compensation_amount_min_cents'] ?? null,
                    'comp_max_cents' => $job['compensation_amount_max_cents'] ?? null,
                    'comp_currency' => $job['compensation_currency'] ?? null,
                    'comp_period' => $job['compensation_period'] ?? null,
                    'comp_offers_equity' => $job['compensation_offers_equity'] ?? null,
                    'skills' => $job['skills'] ?? null,
                ];
            }
        }

        return $byId;
    }

    /**
     * Stream a JSONL file → id→slim-record map. Only the listed keys are
     * kept; everything else is dropped to keep memory bounded across the
     * 22–23k records each phase emits.
     *
     * @param  list<string>  $keys  Field names to project from each record.
     */
    protected function indexJsonlSlim(string $path, array $keys): array
    {
        $byId = [];
        $fp = fopen($path, 'r');
        if ($fp === false) {
            return $byId;
        }
        while (($line = fgets($fp)) !== false) {
            $r = json_decode(trim($line), true);
            if (! is_array($r) || ! isset($r['id'])) {
                continue;
            }
            $slim = [];
            foreach ($keys as $k) {
                $slim[$k] = $r[$k] ?? null;
            }
            $byId[(int) $r['id']] = $slim;
        }
        fclose($fp);

        return $byId;
    }

    /**
     * Compose one listings-table row from the 7 join sources + ghost-job
     * status (Increment 14).
     *
     * `$phase9` carries the Phase 9 columns (apply_gate / sponsorship /
     * relocation / ats_gate_suspected) for THIS listing. For cluster
     * members it is the canonical's row, propagated by the caller per the
     * rule documented in `seedListings()`. NULL when (a) the extractor
     * hasn't reached this id (resumable runs in progress), (b) the
     * canonical's LLM call deferred and was never written, or (c) the
     * extractor JSONL is missing entirely.
     */
    protected function buildListingRow(int $id, array $listing, ?array $perJob, array $lang, ?array $years, ?array $role, ?array $dedup, ?array $phase9, bool $isDeleted = false): array
    {
        $rawDescriptionHtml = $perJob['description'] ?? null;
        // #89: strip iCIMS ATS template chrome before storing + rendering, so
        // description_html (display) and description_text (FTS) land clean.
        $descriptionHtml = $rawDescriptionHtml !== null
            ? (new ChromeStripper)->strip($rawDescriptionHtml)
            : null;
        $descriptionText = $descriptionHtml !== null
            ? $this->renderHtmlText($descriptionHtml)
            : null;

        $roleCategory = $role['role_category'] ?? null;
        $hasRole = is_array($roleCategory) && count($roleCategory) === 2;

        return [
            'id' => $id,
            'organization_id' => $listing['organization_id'],
            'title' => $listing['title'],
            'description_html' => $descriptionHtml,
            'description_text' => $descriptionText,
            'url' => $listing['url'],
            'created_at' => $listing['created_at'],
            'has_description' => $listing['has_description'],
            'seniority' => $listing['seniority'],
            'work_mode' => $listing['work_mode'],

            'comp_min_cents' => $listing['comp_min_cents'],
            'comp_max_cents' => $listing['comp_max_cents'],
            'comp_currency' => $listing['comp_currency'],
            'comp_period' => $listing['comp_period'],
            'comp_offers_equity' => $listing['comp_offers_equity'],

            'posted_at' => $this->isoToUnix($perJob['postedAt'] ?? null),
            'expires_at' => $this->isoToUnix($perJob['expiresAt'] ?? null),
            'closed_at' => $this->isoToUnix($perJob['closedAt'] ?? null),
            'description_last_updated_at' => $this->isoToUnix($perJob['descriptionLastUpdatedAt'] ?? null),

            'skills' => $listing['skills'] !== null ? json_encode($listing['skills'], JSON_UNESCAPED_UNICODE) : null,
            'job_functions' => isset($perJob['jobFunctions']) ? json_encode($perJob['jobFunctions'], JSON_UNESCAPED_UNICODE) : null,

            'primary_language' => $lang['primary_lang'] ?? null,
            'extracted_years_min' => $years['min'] ?? null,
            'extracted_years_max' => $years['max'] ?? null,
            'extracted_years_role_specific' => isset($years['role_specific']) ? (bool) $years['role_specific'] : null,

            'role_top_level' => $hasRole ? (int) $roleCategory[0] : null,
            'role_leaf' => $hasRole ? (int) $roleCategory[1] : null,
            'role_path' => $role['category_path'] ?? null,
            'role_confidence' => $hasRole ? 'high' : null,

            'dedup_canonical_id' => $dedup['dedup_canonical_id'] ?? null,
            'cluster_size' => $dedup['cluster_size'] ?? 1,
            'is_canonical' => isset($dedup['is_canonical']) ? (bool) $dedup['is_canonical'] : true,
            'cluster_strategy' => $dedup['cluster_strategy'] ?? null,

            'apply_gate' => $phase9['apply_gate'] ?? null,
            'sponsorship' => $phase9['sponsorship'] ?? null,
            'relocation' => $phase9['relocation'] ?? null,
            'ats_gate_suspected' => isset($phase9['ats_gate_suspected']) ? (bool) $phase9['ats_gate_suspected'] : null,

            'is_polluted' => (bool) ($lang['polluted'] ?? false),
            'is_deleted' => $isDeleted,
        ];
    }

    /**
     * Strip HTML to plain text; decode entities; collapse whitespace.
     */
    protected function renderHtmlText(string $html): string
    {
        $text = strip_tags($html);
        $text = html_entity_decode($text, ENT_QUOTES | ENT_HTML5, 'UTF-8');
        $text = preg_replace('/\s+/u', ' ', $text) ?? $text;

        return trim($text);
    }

    /**
     * Convert ISO-8601 timestamp string → unix int. Null safe.
     */
    protected function isoToUnix(?string $iso): ?int
    {
        if ($iso === null || $iso === '') {
            return null;
        }
        $ts = strtotime($iso);

        return $ts === false ? null : $ts;
    }

    /**
     * area_types whose first comma-segment is the city name.
     * Mirrors `Tier4Filter::CITY_SHAPED_TYPES` minus admin levels.
     * Per T18 ([docs/v1-design-log.md] T18, [docs/investigation/area_type_design_pass.md])
     * these are also the ONLY area_types that get is_searchable=true.
     */
    private const CITY_AREA_TYPES = [
        'locality',
        'postal_town',
        'sublocality_level_1',
        'sublocality_level_2',
        'neighborhood',
    ];

    /**
     * area_types whose first comma-segment is the region name (NOT a city).
     * Get is_searchable=false per T18 (regions surface in a separate
     * "Regions" tab, never in the city-typeahead).
     */
    private const ADMIN_AREA_TYPES = [
        'administrative_area_level_1',
        'administrative_area_level_2',
        'administrative_area_level_3',
    ];

    /**
     * Build the `locations` table from the listing-page `location_details[]`
     * arrays.
     *
     *  - Drops non-Tier-4 entries via `Tier4Filter` (#39 contamination filter).
     *  - Applies the T18 `is_searchable` rule: only city-shaped area_types
     *    surface in the city typeahead; admin-areas, country, continent,
     *    global, political get is_searchable=false.
     *  - Parses comma-separated `name` into city/region/country based on
     *    area_type. The `country` column holds the alias-rescued canonical
     *    Tier-4 name (e.g. "Czech Republic" → "Czechia").
     *  - Parses `point` ("POINT (lon lat)" WKT) into lat + lon doubles.
     *
     * Walks the listing pages a third time. Each walk is ~2 sec; OS file
     * cache makes repeat walks fast.
     *
     * Foreign key on listing_id requires the row to exist in `listings`
     * first; entries belonging to the 1,153 has_description=False
     * Tier-4 records (excluded from the listings table) are skipped.
     *
     * @return array{rows: int, dropped: int}
     */
    protected function seedLocations(): array
    {
        $this->info('Importing locations (applying Tier-4 filter + is_searchable rule)...');

        // The set of listing ids we have in the DB; drives FK-safe insert.
        $listingIdSet = array_flip(DB::table('listings')->pluck('id')->all());

        $filter = Tier4Filter::fromConfig();

        $files = glob(config('imagine_import.sources.listing_pages_dir').'/page-*.json');

        $rowsBuffer = [];
        $totalInserted = 0;
        $totalDropped = 0;

        DB::transaction(function () use ($files, $listingIdSet, $filter, &$rowsBuffer, &$totalInserted, &$totalDropped) {
            foreach ($files as $file) {
                $data = json_decode(file_get_contents($file), true);
                foreach ($data['results']['jobs'] ?? [] as $job) {
                    $jobId = isset($job['id']) ? (int) $job['id'] : null;
                    if ($jobId === null || ! isset($listingIdSet[$jobId])) {
                        continue;
                    }

                    foreach ($job['location_details'] ?? [] as $entry) {
                        if (! $filter->shouldKeep($entry)) {
                            $totalDropped++;

                            continue;
                        }

                        $rowsBuffer[] = $this->buildLocationRow($jobId, $entry, $filter);

                        if (count($rowsBuffer) >= 1000) {
                            DB::table('locations')->insert($rowsBuffer);
                            $totalInserted += count($rowsBuffer);
                            $rowsBuffer = [];
                        }
                    }
                }
            }

            if (! empty($rowsBuffer)) {
                DB::table('locations')->insert($rowsBuffer);
                $totalInserted += count($rowsBuffer);
                $rowsBuffer = [];
            }
        });

        return ['rows' => $totalInserted, 'dropped' => $totalDropped];
    }

    /**
     * Compose one locations-table row from one `location_details[]` entry.
     */
    protected function buildLocationRow(int $listingId, array $entry, Tier4Filter $filter): array
    {
        $name = $entry['name'] ?? null;
        $areaType = $entry['area_type'] ?? null;
        [$lat, $lon] = $this->parsePoint($entry['point'] ?? null);
        [$city, $region, $country] = $this->parseLocationName($name, $areaType, $filter);

        return [
            'listing_id' => $listingId,
            'name' => $name,
            'city' => $city,
            'region' => $region,
            'country' => $country,
            'lat' => $lat,
            'lon' => $lon,
            'area_type' => $areaType,
            'is_searchable' => in_array($areaType, self::CITY_AREA_TYPES, true),
        ];
    }

    /**
     * Parse a WKT POINT string into [lat, lon]. WKT order is (lon lat).
     */
    protected function parsePoint(?string $point): array
    {
        if ($point === null) {
            return [null, null];
        }
        if (preg_match('/^POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)/', $point, $m)) {
            return [(float) $m[2], (float) $m[1]];
        }

        return [null, null];
    }

    /**
     * Decompose a `location_details[].name` into [city, region, country]
     * based on its area_type. The `country` slot holds the canonical
     * Tier-4 name returned by `Tier4Filter::normalizeCountry()` (alias-
     * rescued: "Czech Republic"→"Czechia", "uk"→"United Kingdom",
     * "2220 Hungary"→"Hungary"). Meta types (continent/global/political)
     * leave all three slots null; the raw `name` is still preserved by
     * `buildLocationRow()`.
     */
    protected function parseLocationName(?string $name, ?string $areaType, Tier4Filter $filter): array
    {
        if ($name === null || $name === '') {
            return [null, null, null];
        }

        if ($areaType === 'country') {
            $canonical = $filter->normalizeCountry($name)['canonical'] ?? null;

            return [null, null, $canonical];
        }

        $isCity = in_array($areaType, self::CITY_AREA_TYPES, true);
        $isAdmin = in_array($areaType, self::ADMIN_AREA_TYPES, true);

        if ($isCity || $isAdmin) {
            $parts = array_values(array_filter(
                array_map('trim', explode(',', $name)),
                fn ($p) => $p !== '',
            ));
            if ($parts === []) {
                return [null, null, null];
            }

            $first = $parts[0];
            $last = end($parts);
            $canonical = $filter->normalizeCountry($last)['canonical'] ?? null;

            return $isCity
                ? [$first, null, $canonical]
                : [null, $first, $canonical];
        }

        // Meta types — keep raw `name` only; no city/region/country.
        return [null, null, null];
    }

    /**
     * Build the `listing_languages` junction table from
     * `per_record_requires_languages.jsonl`. One row per (listing_id,
     * language) pair.
     *
     * The `requires_languages` field is the candidate-utility set per
     * findings.md §13: the set of languages this job demands the
     * candidate speak. Values include ISO-639-1 codes ('en', 'de', 'fr',
     * etc.) plus the literal 'uncertain' for the ~2% of records where
     * the detector couldn't decide.
     *
     * Skips records whose id isn't in the listings table (FK constraint).
     *
     * @return array{rows: int}
     */
    protected function seedListingLanguages(): array
    {
        $this->info('Importing listing_languages...');

        $listingIdSet = array_flip(DB::table('listings')->pluck('id')->all());
        $path = config('imagine_import.sources.lang_phase1');

        $fp = fopen($path, 'r');
        if ($fp === false) {
            throw new \RuntimeException("Could not open {$path}");
        }

        $rowsBuffer = [];
        $totalInserted = 0;

        DB::transaction(function () use ($fp, $listingIdSet, &$rowsBuffer, &$totalInserted) {
            while (($line = fgets($fp)) !== false) {
                $r = json_decode(trim($line), true);
                if (! is_array($r) || ! isset($r['id'])) {
                    continue;
                }
                $id = (int) $r['id'];
                if (! isset($listingIdSet[$id])) {
                    continue;
                }
                $langs = $r['requires_languages'] ?? [];
                if (! is_array($langs)) {
                    continue;
                }
                foreach (array_unique($langs) as $lang) {
                    if (! is_string($lang) || $lang === '') {
                        continue;
                    }
                    $rowsBuffer[] = ['listing_id' => $id, 'language' => $lang];

                    if (count($rowsBuffer) >= 1000) {
                        DB::table('listing_languages')->insertOrIgnore($rowsBuffer);
                        $totalInserted += count($rowsBuffer);
                        $rowsBuffer = [];
                    }
                }
            }
            if (! empty($rowsBuffer)) {
                DB::table('listing_languages')->insertOrIgnore($rowsBuffer);
                $totalInserted += count($rowsBuffer);
                $rowsBuffer = [];
            }
        });

        fclose($fp);

        return ['rows' => $totalInserted];
    }

    /**
     * Build the `listing_tech_stack` junction table from
     * `per_record_tech.jsonl`. One row per (listing_id, tech_term_id) pair
     * with a 3-tier modality (per the Q1 settle):
     *
     *   - 'required'      — entry sat in the JSONL `required[]` bucket
     *   - 'nice_to_have'  — entry sat in `nice_to_have[]`
     *   - 'mentioned_only' — entry sat in `mentioned[]`
     *
     * The bucket name (not the per-entry `modality` string) drives the
     * value. The 4-tier _high/_medium split documented in the schema
     * comment is forward-looking; Phase 4's JSONL doesn't carry that signal.
     *
     * Resolves each entry's `name` against the in-memory
     * `tech_terms.canonical_name` → `tech_terms.id` map. Unknown names
     * (shouldn't happen — JSONL was generated from the same vocabulary)
     * are counted and surfaced.
     *
     * @return array{rows: int, unknown: int}
     */
    protected function seedListingTechStack(): array
    {
        $this->info('Importing listing_tech_stack...');

        $listingIdSet = array_flip(DB::table('listings')->pluck('id')->all());
        $techTermIdByName = DB::table('tech_terms')->pluck('id', 'canonical_name')->all();

        $path = config('imagine_import.sources.tech_phase4');
        $fp = fopen($path, 'r');
        if ($fp === false) {
            throw new \RuntimeException("Could not open {$path}");
        }

        $rowsBuffer = [];
        $totalInserted = 0;
        $unknownNames = [];

        $bucketToModality = [
            'required' => 'required',
            'nice_to_have' => 'nice_to_have',
            'mentioned' => 'mentioned_only',
        ];

        DB::transaction(function () use ($fp, $listingIdSet, $techTermIdByName, $bucketToModality, &$rowsBuffer, &$totalInserted, &$unknownNames) {
            while (($line = fgets($fp)) !== false) {
                $r = json_decode(trim($line), true);
                if (! is_array($r) || ! isset($r['id'])) {
                    continue;
                }
                $id = (int) $r['id'];
                if (! isset($listingIdSet[$id])) {
                    continue;
                }

                foreach ($bucketToModality as $bucket => $modality) {
                    foreach ($r[$bucket] ?? [] as $entry) {
                        $name = $entry['name'] ?? null;
                        if (! is_string($name) || $name === '') {
                            continue;
                        }
                        if (! isset($techTermIdByName[$name])) {
                            $unknownNames[$name] = true;

                            continue;
                        }
                        $rowsBuffer[] = [
                            'listing_id' => $id,
                            'tech_term_id' => $techTermIdByName[$name],
                            'modality' => $modality,
                        ];

                        if (count($rowsBuffer) >= 1000) {
                            // insertOrIgnore guards against the edge case where
                            // the same term appears in multiple buckets within
                            // one record (PK is (listing_id, tech_term_id);
                            // first-write wins).
                            DB::table('listing_tech_stack')->insertOrIgnore($rowsBuffer);
                            $totalInserted += count($rowsBuffer);
                            $rowsBuffer = [];
                        }
                    }
                }
            }
            if (! empty($rowsBuffer)) {
                DB::table('listing_tech_stack')->insertOrIgnore($rowsBuffer);
                $totalInserted += count($rowsBuffer);
                $rowsBuffer = [];
            }
        });

        fclose($fp);

        if (! empty($unknownNames)) {
            $sample = array_slice(array_keys($unknownNames), 0, 5);
            $this->warn('  ! '.count($unknownNames).' tech term names in JSONL not found in tech_terms (skipped): '
                .implode(', ', $sample).(count($unknownNames) > 5 ? '…' : ''));
        }

        return ['rows' => $totalInserted, 'unknown' => count($unknownNames)];
    }

    /**
     * Populate the FTS5 virtual tables enumerated in `self::FTS_TABLES` by
     * SELECT-INSERT from `listings JOIN organizations`. Both tables were
     * created empty by their schema migrations; we fill each from the same
     * row set in turn. Tombstones (is_deleted=true) are excluded so deleted
     * jobs can never surface in candidate-facing search.
     *
     * Why two indexes (per issue #116, follow-up to #107):
     *   - trigram catches partial-word substring matches that unicode61
     *     misses entirely — `bote` → 477 Postbote, `kube` → Kubernetes,
     *     `gres` → PostgreSQL. Load-bearing for German-compound queries
     *     and for synonym-bridging across tech families. Locked in #29.
     *   - But trigram has no word boundaries, so `Git` matches inside
     *     `digital`, `lab` inside `Labour`, `rust` inside `trust`.
     *     #107's measurement: 23 tech terms catastrophically noisy
     *     (≥90% substring-bridge), top-of-page damaged.
     *   - QueryBuilder rank-blends both indexes at query time: unicode61
     *     hits get tier=1 (word-bounded match), trigram-only hits get
     *     tier=2 (substring bridge). Strict tier ordering, then bm25
     *     within tier. Preserves #29's wins as a fallthrough tier.
     *
     * Three columns indexed in both:
     *   - title (BM25-boosted at query time)
     *   - description_text (rendered plain text from per-job HTML)
     *   - indexed_org_name (lets a candidate search by company without
     *     a separate org filter)
     *
     * @return array<string, int> Map from FTS table name → row count.
     */
    protected function rebuildFts(): array
    {
        $counts = [];
        foreach (self::FTS_TABLES as $table => $tokenizer) {
            $this->info("Rebuilding {$table} ({$tokenizer} tokenizer)...");

            // Table names come from the FTS_TABLES compile-time constant —
            // not user input — so interpolating them into the DDL is safe.
            DB::statement(<<<SQL
                INSERT INTO {$table} (rowid, title, description_text, indexed_org_name)
                SELECT l.id, l.title, l.description_text, o.name
                FROM listings l
                JOIN organizations o ON l.organization_id = o.id
                WHERE l.is_deleted = 0
            SQL);

            $counts[$table] = (int) DB::table($table)->count();
        }

        return $counts;
    }

    /**
     * Print a sanity-check report after the import: DB file size, percent
     * populated per derived signal, dedup view breakdown, locations and
     * join-table coverage, FTS5 probes. Eyeball-friendly for cross-checking
     * against `docs/findings.md`. All cheap aggregates, no extra walks.
     */
    protected function printSanityReport(): void
    {
        $this->newLine();
        $this->info('=== Sanity report ===');

        $dbPath = config('database.connections.sqlite.database');
        if (is_string($dbPath) && file_exists($dbPath)) {
            $sizeMb = round(filesize($dbPath) / 1024 / 1024, 1);
            $this->info("  DB file: {$dbPath}  ({$sizeMb} MB)");
        }

        $totalAll = (int) DB::table('listings')->count();
        if ($totalAll === 0) {
            return;
        }
        $tombstones = (int) DB::table('listings')->where('is_deleted', true)->count();
        // Active-only baseline: tombstones contribute NULL for every
        // derived signal by construction, so including them would
        // mechanically dilute every populated-rate percentage.
        $total = $totalAll - $tombstones;

        $this->newLine();
        $this->info("  Listings populated rates ({$total} active; {$tombstones} tombstones excluded):");
        foreach ([
            'primary_language',
            'seniority',
            'work_mode',
            'comp_min_cents',
            'extracted_years_min',
            'role_top_level',
        ] as $col) {
            $n = (int) DB::table('listings')->where('is_deleted', false)->whereNotNull($col)->count();
            $pct = $total > 0 ? number_format(100 * $n / $total, 1) : '0.0';
            $this->info('    '.str_pad($col, 24).str_pad("{$n} / {$total}", 18)."({$pct}%)");
        }
        $nNonEmptyDesc = (int) DB::table('listings')->where('is_deleted', false)->whereNotNull('description_text')->where('description_text', '!=', '')->count();
        $pctDesc = $total > 0 ? number_format(100 * $nNonEmptyDesc / $total, 1) : '0.0';
        $this->info('    '.str_pad('description_text non-empty', 24).str_pad("{$nNonEmptyDesc} / {$total}", 18)."({$pctDesc}%)");

        $this->newLine();
        $this->info('  Dedup view (per findings.md §18; active listings only):');
        $clusterMembers = (int) DB::table('listings')->where('is_deleted', false)->whereNotNull('dedup_canonical_id')->count();
        $deduped = (int) DB::table('listings')->where('is_deleted', false)->whereNull('dedup_canonical_id')->count();
        $canonicals = (int) DB::table('listings')->where('is_deleted', false)->whereNull('dedup_canonical_id')->where('cluster_size', '>', 1)->count();
        $singletons = (int) DB::table('listings')->where('is_deleted', false)->whereNull('dedup_canonical_id')->where('cluster_size', 1)->count();
        $redundancyPct = $total > 0 ? number_format(100 * $clusterMembers / $total, 1) : '0.0';
        $this->info("    Cluster members (collapsed):    {$clusterMembers}  ({$redundancyPct}% redundancy)");
        $this->info("    Canonicals (cluster heads):     {$canonicals}");
        $this->info("    Singletons:                     {$singletons}");
        $this->info("    Deduped view (canonical IS NULL): {$deduped}");

        $this->newLine();
        $this->info('  Join tables:');
        $langRows = (int) DB::table('listing_languages')->count();
        $distinctLangs = (int) DB::table('listing_languages')->distinct()->count('language');
        $listingsWithTech = (int) DB::table('listing_tech_stack')->distinct()->count('listing_id');
        $techPct = number_format(100 * $listingsWithTech / $total, 1);
        $this->info("    listing_languages:              {$langRows} rows ({$distinctLangs} distinct languages)");
        $this->info("    listing_tech_stack listings:    {$listingsWithTech} / {$total}  ({$techPct}% have ≥1 tech term)");

        $this->newLine();
        $this->info('  Locations:');
        $locTotal = (int) DB::table('locations')->count();
        $locSearchable = (int) DB::table('locations')->where('is_searchable', true)->count();
        $locSearchablePct = number_format(100 * $locSearchable / max(1, $locTotal), 1);
        $nonT4 = (int) DB::table('locations')->whereNotNull('country')
            ->whereNotIn('country', config('imagine_import.tier4_countries'))->count();
        $this->info("    Total entries:                  {$locTotal}");
        $this->info("    is_searchable=true:             {$locSearchable}  ({$locSearchablePct}%)");
        $this->info("    Non-Tier-4 country leakage:     {$nonT4}  (must be 0)");

        $this->newLine();
        $tokenizerLabels = implode(' | ', self::FTS_TABLES);
        $this->info("  FTS5 probes ({$tokenizerLabels}):");
        // Includes #29 compound-substring queries (`kube`, `bote`) which
        // should hit non-zero on trigram and zero on unicode61 — that
        // asymmetry IS the rank-blending design (#116 / #107). Also
        // includes #107 catastrophic-class probes (`git`, `lab`, `rust`)
        // which should drop sharply on unicode61 relative to trigram.
        foreach (['python', 'kube', 'bote', 'laravel', 'git', 'lab', 'rust'] as $q) {
            $cells = [];
            foreach (array_keys(self::FTS_TABLES) as $table) {
                // Table names from the FTS_TABLES compile-time constant — safe to interpolate.
                $n = (int) DB::select("SELECT COUNT(*) as n FROM {$table} WHERE {$table} MATCH ?", [$q])[0]->n;
                $cells[] = str_pad("{$n} hits", 14);
            }
            $this->info('    '.str_pad("MATCH '{$q}'", 24).implode('', $cells));
        }
    }
}
