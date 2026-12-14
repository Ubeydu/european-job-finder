<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    /**
     * Add a secondary FTS5 virtual table `listings_fts_word` that mirrors
     * `listings_fts`'s column list but uses the `unicode61` tokenizer
     * instead of `trigram`. Per issue #116 (follow-up to #107), query-time
     * rank-blending of the two indexes lifts top-5 quality on short
     * tech-term and common-English queries (`Git`, `lab`, `scala`, `iOS`,
     * `rust`, `react`) from 0-3 real-of-5 to 3-5 real-of-5, while
     * preserving #29's compound-substring wins (`bote`, `kube`, `gres`)
     * byte-identical via tier-2 fallthrough.
     *
     * Approach is rank-blending, NOT zero-hit routing — see #107 §6 and
     * findings.md §22.7 closing paragraph: routing would silently drop
     * legitimate trigram-only matches like `postgres → PostgreSQL`
     * substring-bridging (84 matches at #107 measurement time).
     *
     * Populated by ImportImagineData::rebuildFts() in the same pass as
     * `listings_fts`. Both indexes are self-contained (not external-
     * content), so `rowid` is set explicitly to the listing's id at
     * INSERT time (matches the existing trigram index convention).
     */
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE VIRTUAL TABLE listings_fts_word USING fts5(
                title,
                description_text,
                indexed_org_name,
                tokenize = 'unicode61'
            )
        SQL);
    }

    public function down(): void
    {
        DB::statement('DROP TABLE IF EXISTS listings_fts_word');
    }
};
