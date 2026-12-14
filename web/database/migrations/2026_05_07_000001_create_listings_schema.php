<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     *
     * V1 schema for the Imagine corpus. Three tables + one FTS5 virtual table:
     *
     *   organizations       — Pillar 2 (the 98 distinct orgs in the network)
     *   listings            — Pillars 1, 4, 5, 6, 7 (the main records, ~22.5k)
     *   locations           — Pillar 3 (one-to-many; median 4-5 entries per listing)
     *   listings_fts        — FTS5 virtual table for free-text search
     *
     * Per the four resolved questions in issue #28:
     *
     *   Q1 — JSON columns (not separate tables) for requires_languages,
     *        detected_tech_stack, skills, job_functions, topics, industry_tags.
     *        SQLite JSON1 supports json_each / json_extract for filter queries.
     *
     *   Q2 — Locations are a separate table (one-to-many; median 4-5 per listing
     *        per findings.md §13). Cascade-delete on listing removal.
     *
     *   Q3 — skills + job_functions stored as JSON; not exposed as primary
     *        filters in V1, but cheap to keep for display + future filtering.
     *
     *   Q4 — FTS5 tokenize='trigram'. Picked in issue #29 over the FTS5
     *        default (unicode61) because:
     *          1. trigram catches partial-word substring matches that
     *             unicode61 misses entirely. The load-bearing case is German
     *             compounds: query "bote" returns 477 Postbote results under
     *             trigram, 0 under unicode61. English equivalent: "kube"
     *             returns 29 kubernetes-related results under trigram, 0
     *             under unicode61. (See docs/investigation/fts_spike.md.)
     *          2. The cost is a 2.35x larger index — at full corpus scale
     *             ~280 MiB instead of ~120 MiB. Negligible at 22.5k records.
     *          3. English ranking quality is essentially unchanged vs
     *             unicode61 across all probe queries; trigram doesn't produce
     *             "word salad" results.
     *        Per design-principle §4 ("don't be stricter than the source"),
     *        the broader-recall tokenizer + heavy title-boost ranking is the
     *        V1 default. Tokenizer can still be retuned later without a
     *        schema migration.
     *
     * Other notes:
     *
     *   - listings.id is the Imagine API's stable job_id (NOT auto-increment).
     *     Import script must always insert with explicit id.
     *
     *   - dedup_canonical_id has NO foreign-key constraint (would require
     *     insert-order coupling: canonicals before non-canonicals at import
     *     time). The import script is the only writer in V1; we trust it.
     *
     *   - All timestamps are unix ints. The XHR API returns ints natively;
     *     __NEXT_DATA__ SSR returns ISO strings — the import script normalizes.
     *
     *   - is_polluted (per findings.md §11) is queryable; sort_weights logic
     *     in config/imagine_defaults.php uses it to push polluted records down.
     *
     *   - listings.created_at SHADOWS Laravel's conventional Eloquent timestamp.
     *     Models on this table must set $timestamps = false (or use a different
     *     CREATED_AT constant) to avoid Eloquent auto-write conflicts.
     *
     *   - listings_fts is a self-contained (non-external-content) FTS5 table.
     *     The import script populates it via:
     *       INSERT INTO listings_fts (rowid, title, description_text, indexed_org_name)
     *       SELECT id, title, description_text, <org.name> FROM listings JOIN organizations ...
     */
    public function up(): void
    {
        Schema::create('organizations', function (Blueprint $table) {
            // Real ID from Imagine API, NOT auto-increment.
            $table->unsignedBigInteger('id')->primary();

            $table->string('slug')->unique();
            $table->string('name');
            $table->text('logo_url')->nullable();
            $table->unsignedInteger('head_count')->nullable();

            // Enum: 'other' | 'ipo' | 'seed' | 'series_c_plus' | 'pre_seed'.
            $table->string('stage')->nullable();

            // JSON: ["Corporate", "Start & Scale-Ups", "Imagine Top Choice"].
            $table->json('topics')->nullable();

            // JSON: ["Travel", "E-Commerce"].
            $table->json('industry_tags')->nullable();
        });

        Schema::create('listings', function (Blueprint $table) {
            // Real ID from Imagine API, NOT auto-increment.
            $table->unsignedBigInteger('id')->primary();
            $table->unsignedBigInteger('organization_id');
            $table->foreign('organization_id')->references('id')->on('organizations');

            // ─────────────── Pillar 1 — listing core ───────────────
            $table->string('title');
            $table->text('description_text')->nullable(); // rendered, for FTS + display
            $table->text('description_html')->nullable(); // raw HTML, for detail page
            $table->text('url'); // external apply destination
            // unix ts (SHADOWS Laravel's auto Eloquent timestamp; see class doc).
            $table->unsignedInteger('created_at');
            $table->boolean('has_description');
            $table->string('seniority')->nullable();   // enum from findings.md §5
            $table->string('work_mode')->nullable();   // 'on_site' | 'remote' | 'hybrid'

            // ─────────────── Pillar 4 — compensation ───────────────
            // Note: the API expects/returns these as cents (per data-fields.md
            // "Common pitfalls"). Our import script preserves cents.
            $table->bigInteger('comp_min_cents')->nullable();
            $table->bigInteger('comp_max_cents')->nullable();
            $table->string('comp_currency')->nullable();
            $table->string('comp_period')->nullable();
            $table->boolean('comp_offers_equity')->nullable();

            // ─────────────── Pillar 5 — lifecycle ───────────────
            $table->unsignedInteger('posted_at')->nullable();
            $table->unsignedInteger('expires_at')->nullable();
            $table->unsignedInteger('closed_at')->nullable();
            $table->unsignedInteger('description_last_updated_at')->nullable();

            // ─────────────── Pillar 6 — richer taxonomy ───────────────
            // Stored, not exposed as primary V1 filters (Q3 resolution).
            $table->json('skills')->nullable();         // ["Python", "AWS"]
            $table->json('job_functions')->nullable();  // [{id, name}, ...]

            // ─────────────── Pillar 7 — derived (Phase 1-5) ───────────────

            // Phase 1 — language detection (findings.md §13).
            $table->string('primary_language')->nullable();    // ISO 639-1
            $table->json('requires_languages')->nullable();    // ["en", "de"]

            // Phase 2 — years extraction (findings.md §15).
            $table->unsignedSmallInteger('extracted_years_min')->nullable();
            $table->unsignedSmallInteger('extracted_years_max')->nullable();
            $table->boolean('extracted_years_role_specific')->nullable();

            // Phase 3 — role taxonomy (findings.md §16). Soft signal.
            $table->unsignedSmallInteger('role_top_level')->nullable();  // 1-22
            $table->unsignedSmallInteger('role_leaf')->nullable();        // 1-83
            $table->string('role_path')->nullable();
            $table->string('role_confidence')->nullable();                // 'high'|'low'

            // Phase 4 — tech stack (findings.md §17).
            $table->json('detected_tech_stack')->nullable();

            // Phase 5 — content-hash dedup (findings.md §18).
            // No FK constraint; see class doc.
            $table->unsignedBigInteger('dedup_canonical_id')->nullable();
            $table->unsignedInteger('cluster_size')->default(1);
            $table->boolean('is_canonical')->default(true);
            $table->string('cluster_strategy')->nullable(); // 's1'|'s2_t085'|null

            // findings.md §11 pollution flag.
            $table->boolean('is_polluted')->default(false);

            // Indexes for primary filter columns + sort.
            $table->index('organization_id');
            $table->index('primary_language');
            $table->index('seniority');
            $table->index('work_mode');
            $table->index('dedup_canonical_id');
            $table->index('is_canonical');
            $table->index(['role_top_level', 'role_leaf']);
            $table->index('created_at'); // sort by createdAt desc (per findings.md §2)
            $table->index('is_polluted');
        });

        Schema::create('locations', function (Blueprint $table) {
            $table->id(); // Auto-increment helper PK; rows are anonymous-many.
            $table->unsignedBigInteger('listing_id');
            $table->foreign('listing_id')->references('id')->on('listings')->onDelete('cascade');

            $table->string('name');     // raw "City, Country" or "City, Region, Country"
            $table->string('city')->nullable();
            $table->string('region')->nullable();
            $table->string('country')->nullable();
            $table->double('lat')->nullable();
            $table->double('lon')->nullable();

            // 'locality' | 'regional' | etc. — drives city-vs-region disambiguation
            // in the typeahead UI (per portal-anatomy.md §2.2).
            $table->string('area_type')->nullable();

            // True for the per-listing entries that should populate the location
            // typeahead (excludes "Europe" meta-tag, US-state tags on Tier-4
            // records, etc.). Set by the import script.
            $table->boolean('is_searchable')->default(true);

            $table->index('listing_id');
            $table->index('country');
            $table->index('city');
        });

        // FTS5 virtual table — self-contained (not external-content).
        // Tokenizer = 'trigram' per issue #29 (see class doc Q4).
        // Per docs/investigation/search_term_distribution.md, the V1 search
        // path queries all three columns and ranks via column-weighted bm25
        // — the title-only "Path B" alternative was rejected.
        DB::statement(<<<'SQL'
            CREATE VIRTUAL TABLE listings_fts USING fts5(
                title,
                description_text,
                indexed_org_name,
                tokenize = 'trigram'
            )
        SQL);
    }

    /**
     * Reverse the migrations.
     *
     * Drop in reverse order: FTS table first (depends on listings semantically
     * even though there's no FK), then locations + listings (FK), then
     * organizations.
     */
    public function down(): void
    {
        DB::statement('DROP TABLE IF EXISTS listings_fts');
        Schema::dropIfExists('locations');
        Schema::dropIfExists('listings');
        Schema::dropIfExists('organizations');
    }
};
