<?php

namespace App\Imagine\Search;

/**
 * The FTS5 tokenizers the V1 search engine maintains, as a backed string
 * enum (#116, follow-up to #107). The backing string is the canonical
 * SQLite tokenizer identifier — `tokenize = '<string>'` inside the
 * CREATE VIRTUAL TABLE statement — so callers can use the enum value
 * directly in DDL or for matching against `ImportImagineData::FTS_TABLES`
 * without a separate mapping table.
 *
 * Cases:
 *   - Trigram   — overlapping 3-character substrings, no word boundaries
 *                 (catches `bote` → Postbote, but also `Git` → digital).
 *   - Unicode61 — Unicode word tokens with default diacritic folding ON.
 *
 * Consumed by FtsQuerySanitizer to select per-tokenizer NEAR distance
 * (trigram NEAR(100) ≈ unicode61 NEAR(25)) and by QueryBuilder when
 * composing the rank-blended UNION ALL.
 */
enum FtsTokenizer: string
{
    case Trigram = 'trigram';

    case Unicode61 = 'unicode61';
}
