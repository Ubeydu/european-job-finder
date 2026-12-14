<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     *
     * Adds an index on listings.description_last_updated_at. The composite
     * scorer's recency component now keys off DLU (issue #85, findings.md
     * §21) and computes the corpus-wide percentile of (anchor - dlu) on
     * every request to derive the recency decay window. The percentile
     * query window-functions over the active corpus; the index lets SQLite
     * avoid a full-table scan on the sort-by-dlu step.
     */
    public function up(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->index('description_last_updated_at', 'listings_description_last_updated_at_index');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::table('listings', function (Blueprint $table) {
            $table->dropIndex('listings_description_last_updated_at_index');
        });
    }
};
