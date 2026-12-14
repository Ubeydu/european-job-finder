<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     *
     * Adds the `is_deleted` flag to listings — set to TRUE by the import
     * command when a job's ID is found in `research/filtered_crawl/
     * deleted_ids.json`, the sidecar produced by
     * `research/filtered_crawl.py --full` after walking all 1,183 pages
     * of the Imagine listing API.
     *
     * Per #42 Increment 14 (ghost-job detection):
     *
     *   - Default is FALSE — every newly-imported row is assumed active.
     *   - The import command sets it TRUE for any listing whose ID
     *     appears in the deleted_ids.json file (if present; tolerated
     *     missing).
     *   - Indexed for cheap `WHERE is_deleted = 0` filtering on the
     *     candidate-facing query path (most queries should hide
     *     deleted listings by default).
     *
     * Why a column rather than physical deletion: preserves the
     * historical record (when did this job disappear?) and keeps any
     * future "recently-removed" UI affordances cheap. V1 UI hides
     * deleted rows by default; V2 may want to surface them in a
     * "deleted X days ago" sidebar.
     *
     * The `is_deleted` flag only updates when the user runs
     * `bin/refresh.sh --full-recrawl`, which forces a full Layer 1
     * walk to detect missing IDs. Default refresh runs do NOT update
     * deletion state (because the incremental Layer 1 walk doesn't
     * see far enough into the corpus to detect deletions).
     */
    public function up(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->boolean('is_deleted')->default(false)->after('is_polluted');
            $table->index('is_deleted');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->dropIndex(['is_deleted']);
            $table->dropColumn('is_deleted');
        });
    }
};
