<?php

namespace App\Imagine\Search;

use PDO;

/**
 * Computes structured "tips" for a zero-result search page (#94 / #104).
 *
 * The candidate-facing search box is token-based (FTS5 word matching)
 * but the sidebar filters are concept-based (Phase 4 tech extractor,
 * Phase 3 role classifier, etc.). When a free-text query returns
 * zero results, there's often a structured filter that WOULD match
 * — e.g. "laravel developer" finds zero rows in FTS5 (no job title
 * says exactly that), but `Tech: Laravel` matches 4 jobs the Phase 4
 * LLM tagged for the Laravel framework. This class detects those
 * cases and proposes them explicitly (per design-principles.md
 * §3 + §11 — surface honestly over engagement-driven noise).
 *
 * The structured-tip API accommodates additional kinds in future
 * tickets (role-keyword detection, synonym expansion, fuzzy typo
 * correction) without breaking existing consumers — Vue reads the
 * `kind` discriminator and renders per-kind.
 *
 * Lifecycle: lightweight per-request collaborator. SearchService
 * invokes compute() only when total === 0; the tip-detection queries
 * are sub-10ms apiece on the V1 corpus.
 */
final class EmptyStateTips
{
    public const KIND_TECH_FILTER_SUGGESTION = 'tech_filter_suggestion';

    public const KIND_TRY_KEYWORD_MODE = 'try_keyword_mode';

    public const KIND_CHUNK_NOT_FOUND = 'chunk_not_found';

    public function __construct(
        private readonly PDO $pdo,
        private readonly FilterStateCodec $codec,
        private readonly FtsQuerySanitizer $sanitizer,
        private readonly QueryBuilder $queryBuilder,
    ) {}

    public static function fromPdo(PDO $pdo): self
    {
        return new self(
            pdo: $pdo,
            codec: new FilterStateCodec,
            sanitizer: new FtsQuerySanitizer,
            queryBuilder: new QueryBuilder,
        );
    }

    /**
     * Compute structured tips for the given (zero-result) search state.
     * Returns [] when there is no free-text query — without typed text
     * there's nothing to suggest beyond "Reset all filters" (which the
     * page renders unconditionally).
     *
     * @return list<array<string, mixed>>
     */
    public function compute(FilterState $state): array
    {
        $query = (string) ($state->query ?? '');
        if (trim($query) === '') {
            return [];
        }

        $tips = [];

        foreach ($this->detectTechTerms($query) as $term) {
            $count = $this->countWithTechFilter($state, $term);
            if ($count < 1) {
                continue;
            }
            $newState = $this->stateWithTechFilter($state, $term);
            $tips[] = [
                'kind' => self::KIND_TECH_FILTER_SUGGESTION,
                'term' => $term,
                'count' => $count,
                'suggested_url' => $this->buildUrl($newState),
            ];
        }

        if ($this->sanitizer->wasPhraseModeUsed($query)) {
            $suggestedQuery = implode(', ', $this->sanitizer->tokenize($query));
            $tips[] = [
                'kind' => self::KIND_TRY_KEYWORD_MODE,
                'suggested_query' => $suggestedQuery,
                'suggested_url' => $this->buildUrl($state->with(['query' => $suggestedQuery])),
            ];
        } elseif (str_contains($query, ',')) {
            foreach ($this->detectFailingChunks($query) as $failure) {
                $tips[] = [
                    'kind' => self::KIND_CHUNK_NOT_FOUND,
                    'chunk' => $failure['chunk'],
                    'suggested_query' => $failure['suggested_query'],
                    'suggested_url' => $this->buildUrl($state->with(['query' => $failure['suggested_query']])),
                ];
            }
        }

        return $tips;
    }

    /**
     * Case-insensitive exact match against tech_terms.canonical_name.
     * No fuzzy / prefix / substring — false-positive rate at this
     * taxonomy size (389 terms) would be unacceptable. Returns
     * canonical-cased names so the UI renders consistent capitalization.
     *
     * @return list<string>
     */
    private function detectTechTerms(string $query): array
    {
        $tokens = $this->sanitizer->tokenize($query);
        if ($tokens === []) {
            return [];
        }
        $lowered = array_values(array_unique(array_map('strtolower', $tokens)));

        $placeholders = implode(',', array_fill(0, count($lowered), '?'));
        $stmt = $this->pdo->prepare(
            "SELECT canonical_name FROM tech_terms WHERE LOWER(canonical_name) IN ({$placeholders})"
        );
        $stmt->execute($lowered);

        return array_values(array_map(
            static fn (array $row): string => (string) $row['canonical_name'],
            $stmt->fetchAll(PDO::FETCH_ASSOC),
        ));
    }

    private function countWithTechFilter(FilterState $state, string $term): int
    {
        $newState = $this->stateWithTechFilter($state, $term);
        $built = $this->queryBuilder->buildCount($newState);
        $stmt = $this->pdo->prepare($built['sql']);
        $stmt->execute($built['bindings']);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return (int) ($row['total'] ?? 0);
    }

    /**
     * Find multi-word chunks in a keyword-mode query whose phrase
     * doesn't exist anywhere in the corpus. The suggestion expands
     * the failing chunk into comma-separated words. Single-word
     * chunks aren't tested — they can't be the offender.
     *
     * @return list<array{chunk: string, suggested_query: string}>
     */
    private function detectFailingChunks(string $query): array
    {
        $failures = [];
        $rawChunks = explode(',', $query);

        foreach ($rawChunks as $idx => $rawChunk) {
            $chunkTokens = $this->sanitizer->tokenize($rawChunk);
            if (count($chunkTokens) < 2) {
                continue;
            }
            $phrase = implode(' ', $chunkTokens);
            if ($this->phraseExistsAnywhere($phrase)) {
                continue;
            }

            $rebuilt = [];
            foreach ($rawChunks as $j => $other) {
                $otherTokens = $this->sanitizer->tokenize($other);
                if ($otherTokens === []) {
                    continue;
                }
                if ($j === $idx) {
                    $rebuilt = array_merge($rebuilt, $otherTokens);
                } else {
                    $rebuilt[] = implode(' ', $otherTokens);
                }
            }
            $failures[] = [
                'chunk' => $phrase,
                'suggested_query' => implode(', ', $rebuilt),
            ];
        }

        return $failures;
    }

    private function phraseExistsAnywhere(string $phrase): bool
    {
        $stmt = $this->pdo->prepare(
            'SELECT 1 FROM listings_fts WHERE listings_fts MATCH ? LIMIT 1'
        );
        $stmt->execute(['"'.$phrase.'"']);

        return $stmt->fetchColumn() !== false;
    }

    private function stateWithTechFilter(FilterState $state, string $term): FilterState
    {
        $tech = array_values(array_unique([...((array) $state->tech_include), $term]));

        return $state->with([
            'query' => null,
            'tech_include' => $tech,
        ]);
    }

    /**
     * Compose a root-relative URL ("/" or "/?…") from a FilterState
     * via the codec's encode() shape.
     */
    private function buildUrl(FilterState $state): string
    {
        $params = $this->codec->encode($state->toArray(), $state->query);
        $qs = http_build_query($params);

        return '/'.($qs === '' ? '' : '?'.$qs);
    }
}
