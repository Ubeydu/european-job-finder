<?php

namespace App\Imagine\Search;

/**
 * Makes arbitrary candidate free-text safe for a SQLite FTS5 MATCH
 * expression. Raw candidate input cannot go straight into MATCH —
 * FTS5 parses it as its own query language; metacharacters
 * (`: / ( ) - " * ^ AND OR NOT NEAR`) throw `fts5: syntax error` or
 * `no such column: X`, crashing the page with a 500. See #63 for the
 * original incident; #94 added the two-mode design on top.
 *
 *   - 1 word                       →  "foo"
 *   - 2+ words, no comma (PHRASE)  →  "w1 w2 …" OR NEAR("w1" "w2" …, N)
 *   - Contains comma (KEYWORD)     →  "c1" "c2" … "cN"  (chunk = phrase)
 *   - Pure punctuation / empty     →  NO_MATCH sentinel
 *
 * Phrase mode forbids matches where the typed words are scattered
 * across unrelated paragraphs; keyword mode is the explicit opt-in
 * for that behavior via comma. No silent word-bag fallback —
 * design-principles.md §3 + §11 over LinkedIn-style engagement
 * degradation. The empty-state UI shows a comma-syntax tip when
 * phrase mode returns zero (gated on `wasPhraseModeUsed()`).
 *
 * Calibration story (NEAR distance, mode boundary, related findings):
 * see findings.md §22.6.
 */
final class FtsQuerySanitizer
{
    /**
     * Syntactically-valid FTS5 expression guaranteed to match zero rows
     * (`A NOT A` is always empty). Used when the input has no searchable
     * tokens.
     */
    public const NO_MATCH = '"zzqxjkx" NOT "zzqxjkx"';

    /**
     * NEAR distance for the trigram index (`listings_fts`). Picked at 100
     * by the #94 calibration loop (Increment 5) against the Phase 6 NDCG
     * harness — N=50 over-tightened on "Maintenance Planner" labels
     * (whose "Maintenance Engineer" matches sit 50-100 trigrams apart),
     * N=200 pulled in unrelated multi-word matches, N=100 was the sweet
     * spot that also still excludes the BDR tangential up to N=1500.
     *
     * NEAR distance for the unicode61 index (`listings_fts_word`, #116).
     * Trigram NEAR counts trigrams (~25 words for N=100); unicode61
     * NEAR counts words directly, so N=25 is the word-equivalent
     * picked from #107 §6. Calibration of this value via the Phase 6
     * harness is deferred to a follow-up (see #116 plan).
     */
    private const NEAR_DISTANCE_TRIGRAM = 100;

    private const NEAR_DISTANCE_UNICODE61 = 25;

    private const KEYWORD_SEPARATOR = ',';

    /**
     * Sanitize a candidate query into a safe FTS5 MATCH expression. The
     * `$tokenizer` hint selects the NEAR distance only — token shape
     * (Unicode word tokens, double-quoted phrase literals) is identical
     * across both tokenizers, so the same expression string is safe to
     * bind against either index.
     */
    public function toMatchExpression(string $query, FtsTokenizer $tokenizer = FtsTokenizer::Trigram): string
    {
        $tokens = $this->tokenize($query);

        if ($tokens === []) {
            return self::NO_MATCH;
        }

        if (count($tokens) === 1) {
            return $this->quoted($tokens[0]);
        }

        if ($this->isKeywordMode($query)) {
            $chunkExprs = [];
            foreach (explode(self::KEYWORD_SEPARATOR, $query) as $chunk) {
                $chunkTokens = $this->tokenize($chunk);
                if ($chunkTokens === []) {
                    continue;
                }
                $chunkExprs[] = $this->quoted(implode(' ', $chunkTokens));
            }

            return implode(' ', $chunkExprs);
        }

        $phrase = implode(' ', $tokens);
        $nearTerms = implode(' ', array_map(
            fn (string $t): string => $this->quoted($t),
            $tokens,
        ));

        return sprintf(
            '%s OR NEAR(%s, %d)',
            $this->quoted($phrase),
            $nearTerms,
            $this->nearDistanceFor($tokenizer),
        );
    }

    private function nearDistanceFor(FtsTokenizer $tokenizer): int
    {
        return match ($tokenizer) {
            FtsTokenizer::Trigram => self::NEAR_DISTANCE_TRIGRAM,
            FtsTokenizer::Unicode61 => self::NEAR_DISTANCE_UNICODE61,
        };
    }

    /**
     * Whether the given input would be processed in PHRASE mode (2+
     * word tokens AND no comma). Used by the empty-state UI to gate
     * the comma-syntax tip.
     */
    public function wasPhraseModeUsed(string $query): bool
    {
        return count($this->tokenize($query)) >= 2
            && ! $this->isKeywordMode($query);
    }

    /**
     * Extract Unicode word tokens (\p{L}\p{N}) — German/Greek/etc.
     * survive, every other metacharacter is dropped.
     *
     * @return list<string>
     */
    public function tokenize(string $query): array
    {
        $tokens = preg_split('/[^\p{L}\p{N}]+/u', $query, -1, PREG_SPLIT_NO_EMPTY);

        return $tokens === false ? [] : array_values($tokens);
    }

    private function isKeywordMode(string $query): bool
    {
        return str_contains($query, self::KEYWORD_SEPARATOR);
    }

    private function quoted(string $token): string
    {
        return '"'.$token.'"';
    }
}
