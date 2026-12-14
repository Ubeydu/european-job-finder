<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     *
     * Adds the four Phase 9 candidate-utility columns to listings:
     *
     *   - apply_gate          string, nullable. Enum-style values:
     *                         'none_stated' | 'required_country_residency'
     *                         | 'required_eu_residency' | 'open_to_anywhere'.
     *
     *   - sponsorship         string, nullable. Enum-style values:
     *                         'none_stated' | 'sponsoring_stated'
     *                         | 'no_sponsorship_stated'.
     *
     *   - relocation          string, nullable. Enum-style values:
     *                         'none_stated' | 'provided' | 'not_provided'.
     *
     *   - ats_gate_suspected  boolean, nullable. Derived from url_host_class
     *                         per phase9_recon.md §7.
     *
     * Per #FE-1 Layer 1 + v1-frontend-plan.md decision C (empty-state-graceful):
     * all four start NULL on every existing row. Issue #57 (Phase 9 full-corpus
     * extractor) will populate them as a separate parallel work stream. V1 UI
     * conditionally renders T19 affordances only when the underlying column is
     * non-null, so the frontend ships with zero coupling to #57's schedule —
     * features come alive automatically once the data lands.
     *
     * Conventions matched against existing schema:
     *   - String for enum-style fields (same pattern as `seniority`,
     *     `work_mode`, `role_confidence` in create_listings_schema.php).
     *     No DB-level CHECK constraint; the extractor (#57) is the only
     *     writer and validates at write time.
     *   - Column placement via ->after('is_deleted'), continuing the
     *     post-Phase-5 tail of the listings table (mirrors the is_deleted
     *     migration's ->after('is_polluted') convention).
     *   - No indexes. All four columns are 100% NULL until #57 populates
     *     them; indexing now would waste bytes. #57 will add indexes once
     *     the distribution is known and the candidate-facing query patterns
     *     are calibrated.
     *
     * Reverse drops all four columns in the reverse order.
     */
    public function up(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->string('apply_gate')->nullable()->after('is_deleted');
            $table->string('sponsorship')->nullable()->after('apply_gate');
            $table->string('relocation')->nullable()->after('sponsorship');
            $table->boolean('ats_gate_suspected')->nullable()->after('relocation');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->dropColumn([
                'ats_gate_suspected',
                'relocation',
                'sponsorship',
                'apply_gate',
            ]);
        });
    }
};
