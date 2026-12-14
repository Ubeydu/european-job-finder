<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     *
     * Q1 robust-architecture follow-up to the V1 schema (#28). Replaces
     * 4 JSON columns with proper relational tables for cleaner filter SQL,
     * indexable lookups, and analytics-friendly group-by queries.
     *
     * Per v1-design-log Q1 discussion (post-#28):
     *
     *   listings.requires_languages JSON   →   listing_languages (junction)
     *
     *   listings.detected_tech_stack JSON  →   tech_terms (reference, 389 rows)
     *                                        + listing_tech_stack (junction)
     *
     *   organizations.topics JSON          →   organization_topics
     *
     *   organizations.industry_tags JSON   →   organization_industry_tags
     *
     * Two JSON columns deliberately STAY as JSON (per v1-design-log Q3 +
     * the jobFunctions investigation in PR #35):
     *
     *   listings.skills          → V1 storage-only; not a primary filter
     *   listings.job_functions   → same; investigation confirmed
     *                              jobFunctions is not a load-bearing
     *                              signal for V1 role classification
     *
     * No data migration is needed because no import has run yet — the
     * database is empty of business data; we're redesigning the empty box.
     *
     * The import script (#30) will need updates to populate the new
     * tables; that's #30's work, not this migration's.
     */
    public function up(): void
    {
        // 1. Reference table for the 389 canonical Phase 4 tech terms.
        //    Seeded by the import script from pipeline/tech_vocabulary.py's
        //    TECH_TERMS list. Categories: 'language', 'framework', 'library',
        //    'database', 'cloud_platform', 'cloud_service', 'devops_tool',
        //    'data_tool', 'enterprise_software', 'operating_system',
        //    'compliance', 'other' (12 categories per findings.md §17).
        Schema::create('tech_terms', function (Blueprint $table) {
            $table->id();
            $table->string('canonical_name')->unique();
            $table->string('category');
            $table->index('category');
        });

        // 2. Replaces listings.requires_languages JSON.
        //    Each row: this listing requires this language.
        //    ~35-45k rows expected (avg ~1.3 languages per listing).
        Schema::create('listing_languages', function (Blueprint $table) {
            $table->unsignedBigInteger('listing_id');
            $table->string('language'); // ISO 639-1 (e.g., 'en', 'de', 'uncertain')
            $table->primary(['listing_id', 'language']);
            $table->foreign('listing_id')->references('id')->on('listings')->onDelete('cascade');
            $table->index('language'); // for "find all records requiring `de`"
        });

        // 3. Replaces listings.detected_tech_stack JSON.
        //    Each row: this listing references this tech term at this modality.
        //    ~45k rows expected (~9k records have ≥1 tech term, avg ~5 each).
        Schema::create('listing_tech_stack', function (Blueprint $table) {
            $table->unsignedBigInteger('listing_id');
            $table->unsignedBigInteger('tech_term_id');
            // 4-tier modality from findings.md §17.
            $table->string('modality'); // 'required_high'|'required_medium'|'nice_to_have'|'mentioned_only'
            $table->primary(['listing_id', 'tech_term_id']);
            $table->foreign('listing_id')->references('id')->on('listings')->onDelete('cascade');
            // No cascade on tech_term_id; a tech_term should never be deleted
            // in V1 (the 389 reference list is curated, not user-managed).
            $table->foreign('tech_term_id')->references('id')->on('tech_terms');
            $table->index(['tech_term_id', 'modality']); // for "find all records requiring Laravel"
        });

        // 4. Replaces organizations.topics JSON.
        //    Each row: this organization is tagged with this topic in this
        //    category. Per findings.md §2.5, the dual-shape distinguishes:
        //      'company_type'        : "Corporate", "Start & Scale-Ups"
        //      'imagine_top_choice'  : "Imagine Top Choice"
        Schema::create('organization_topics', function (Blueprint $table) {
            $table->unsignedBigInteger('organization_id');
            $table->string('topic');
            $table->string('category');
            $table->primary(['organization_id', 'topic']);
            $table->foreign('organization_id')->references('id')->on('organizations')->onDelete('cascade');
            $table->index('topic');
        });

        // 5. Replaces organizations.industry_tags JSON.
        //    Each row: this organization is tagged with this industry.
        //    Per v1-design-log T14, the import script normalizes dup variants
        //    (Travel / Travel and Tourism / Travel & Tourism → canonical) before
        //    inserting, so the rows stored here are already canonical.
        Schema::create('organization_industry_tags', function (Blueprint $table) {
            $table->unsignedBigInteger('organization_id');
            $table->string('tag');
            $table->primary(['organization_id', 'tag']);
            $table->foreign('organization_id')->references('id')->on('organizations')->onDelete('cascade');
            $table->index('tag');
        });

        // 6. Drop the 4 JSON columns these tables replace. SQLite ≥3.35.0
        //    supports ALTER TABLE DROP COLUMN natively; Laravel 13 uses
        //    that path without doctrine/dbal.
        Schema::table('listings', function (Blueprint $table) {
            $table->dropColumn(['requires_languages', 'detected_tech_stack']);
        });

        Schema::table('organizations', function (Blueprint $table) {
            $table->dropColumn(['topics', 'industry_tags']);
        });
    }

    /**
     * Reverse the migrations.
     *
     * Re-adds the 4 JSON columns (will be appended at the end of each
     * table; SQLite doesn't preserve original column position on
     * re-add, but column ordering doesn't affect application code).
     * Drops the 5 new tables in reverse FK order: children (junctions)
     * first, parent (tech_terms) last.
     */
    public function down(): void
    {
        // Re-add the JSON columns first so any code reading the schema
        // doesn't break between table-drop and column-add.
        Schema::table('listings', function (Blueprint $table) {
            $table->json('requires_languages')->nullable();
            $table->json('detected_tech_stack')->nullable();
        });

        Schema::table('organizations', function (Blueprint $table) {
            $table->json('topics')->nullable();
            $table->json('industry_tags')->nullable();
        });

        // Drop in reverse FK order.
        Schema::dropIfExists('organization_industry_tags');
        Schema::dropIfExists('organization_topics');
        Schema::dropIfExists('listing_tech_stack');
        Schema::dropIfExists('listing_languages');
        Schema::dropIfExists('tech_terms');
    }
};
