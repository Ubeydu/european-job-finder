<?php

namespace App\Imagine\Search;

use PDO;

/**
 * End-to-end search orchestration — the single entry point FE-3's
 * controllers call. Wraps the SmartDefaultsResolver → QueryBuilder →
 * CompositeScorer → HintsEngine pipeline + pagination.
 *
 * Per v1-frontend-plan.md Layer 2, this is the data-layer surface that
 * every page above consumes. The shape returned here is the
 * Inertia/controller-side payload (minus the Vue rendering): a list of
 * scored+sorted result rows for the requested page, total count, hints,
 * + the resolved filter state for debugging / repaint.
 *
 * Lifecycle: one instance per request. The recency anchor is computed at
 * construction (`fromPdo`) so it's stable across multiple search() calls
 * within the same request — though the typical pattern is one search()
 * per request.
 *
 * Memory profile: V1 fetches ALL filter-matching rows in PHP and scores
 * them before paginating. With the deduplicated active corpus at ~13k
 * records and typical filters narrowing to a few hundred, this is fine
 * (under 100ms on a worktree-typical machine). A worst-case unfiltered
 * search materializes the full ~13k rows (~40MB) for one scorer pass —
 * acceptable for V1 but worth revisiting if memory becomes a concern.
 * Out of scope for #59; can be addressed by deferring the scorer to a
 * windowed pass over Layer 1's IDs in a future cleanup.
 */
final class SearchService
{
    private const DEFAULT_PER_PAGE = 20;

    private const MAX_PER_PAGE = 100;

    public function __construct(
        private readonly QueryBuilder $queryBuilder,
        private readonly SmartDefaultsResolver $resolver,
        private readonly CompositeScorer $scorer,
        private readonly HintsEngine $hintsEngine,
        private readonly EmptyStateTips $emptyStateTips,
        private readonly PDO $pdo,
        private readonly int $recencyAnchor = 0,
    ) {}

    /**
     * Standard production wiring — pulls config defaults, computes the
     * recency anchor + window, builds the five collaborators.
     */
    public static function fromPdo(PDO $pdo): self
    {
        $percentile = (int) (config('imagine_defaults.recency_window_percentile') ?? 50);
        ['anchor' => $anchor, 'window_seconds' => $windowSeconds] = self::computeRecencyParams($pdo, $percentile);

        return new self(
            queryBuilder: new QueryBuilder,
            resolver: SmartDefaultsResolver::fromConfig(),
            scorer: CompositeScorer::fromConfig($anchor, $windowSeconds),
            hintsEngine: HintsEngine::fromPdo($pdo),
            emptyStateTips: EmptyStateTips::fromPdo($pdo),
            pdo: $pdo,
            recencyAnchor: $anchor,
        );
    }

    /**
     * Execute a search.
     *
     * @param  array<string, mixed>  $urlPartial  URL-decoded filter shape from FE-3.
     * @param  int  $page  1-indexed.
     * @param  int  $perPage  Clamped to [1, MAX_PER_PAGE]; default 20.
     * @return array{
     *   rows: list<array<string, mixed>>,
     *   total: int,
     *   page: int,
     *   per_page: int,
     *   total_pages: int,
     *   hints: list<array<string, mixed>>,
     *   empty_state_tips: list<array<string, mixed>>,
     *   filter_state: array<string, mixed>,
     *   snapshot_anchor_unix_ts: int,
     * }
     */
    public function search(array $urlPartial, int $page = 1, int $perPage = self::DEFAULT_PER_PAGE): array
    {
        $page = max(1, $page);
        $perPage = max(1, min(self::MAX_PER_PAGE, $perPage));

        $state = $this->resolver->resolve($urlPartial);

        // Layer 1+2 fetch + Layer-2-aware count (no separate FROM logic
        // needed — QueryBuilder includes the FTS5 join in both shapes
        // when query is set).
        $rows = $this->fetchSelect($state);
        // #121: annotate each row with its tech-include match strength.
        // No-op when no tech_include filter is set. Must precede scoring —
        // strength drives the ordering.
        $techLoader = new TechMatchLoader($this->pdo);
        $rows = $techLoader->annotate($rows, $state);
        $total = $this->fetchCount($state);

        // Score every matching row, then sort + paginate in PHP.
        $scored = $this->scorer->score($rows, $state);
        usort($scored, fn ($a, $b) => $b['score'] <=> $a['score']);

        $offset = ($page - 1) * $perPage;
        $pageRows = array_slice($scored, $offset, $perPage);
        // #121 hybrid chips: the visible rows get the job's FULL extracted
        // stack (matched include-terms first) for the ResultCard chips.
        // Post-pagination by design — bounded to ≤per_page rows on every
        // results page, tech filter or not.
        $pageRows = $techLoader->attachChips($pageRows, $state);
        $totalPages = $total > 0 ? (int) ceil($total / $perPage) : 0;

        $hints = $this->hintsEngine->compute($state);

        // Tip-detection adds a handful of SQL round-trips; gate on
        // total === 0 so it only runs when there's nothing to recover from.
        $emptyStateTips = $total === 0 ? $this->emptyStateTips->compute($state) : [];

        return [
            'rows' => $pageRows,
            'total' => $total,
            'page' => $page,
            'per_page' => $perPage,
            'total_pages' => $totalPages,
            'hints' => $hints,
            'empty_state_tips' => $emptyStateTips,
            'filter_state' => $state->toArray(),
            'snapshot_anchor_unix_ts' => $this->recencyAnchor,
        ];
    }

    /**
     * @return list<array<string, mixed>>
     */
    private function fetchSelect(FilterState $state): array
    {
        $built = $this->queryBuilder->buildSelect($state);
        $stmt = $this->pdo->prepare($built['sql']);
        $stmt->execute($built['bindings']);

        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);

        return is_array($rows) ? array_values($rows) : [];
    }

    private function fetchCount(FilterState $state): int
    {
        $built = $this->queryBuilder->buildCount($state);
        $stmt = $this->pdo->prepare($built['sql']);
        $stmt->execute($built['bindings']);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return (int) ($row['total'] ?? 0);
    }

    /**
     * Compute the recency anchor + window in one round-trip against the
     * active corpus.
     *
     * - Anchor = max(description_last_updated_at) — the corpus's "now."
     * - Window = age at the Nth percentile of (anchor - dlu) across the
     *   active corpus. A median-age (N=50) job's age equals the window,
     *   so its decay = exp(-1) ≈ 0.37. The window is percentile-derived
     *   rather than a hardcoded seconds value so it self-heals across
     *   future refreshes — see findings.md §22 and the
     *   `recency_window_percentile` block in config/imagine_defaults.php.
     *
     * Implementation: one SQL with a window-function pass over the active
     * corpus (~13k rows; <200ms cold, sub-100ms with the
     * description_last_updated_at index from migration
     * 2026_05_20_131241).
     *
     * @return array{anchor: int, window_seconds: int}
     */
    public static function computeRecencyParams(PDO $pdo, int $percentile): array
    {
        $percentile = max(1, min(99, $percentile));
        $sql = 'WITH active AS (
                  SELECT description_last_updated_at AS dlu FROM listings
                  WHERE is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0
                ),
                anchor AS (SELECT MAX(dlu) AS a FROM active),
                ages AS (
                  SELECT (anchor.a - active.dlu) AS age_seconds,
                         ROW_NUMBER() OVER (ORDER BY anchor.a - active.dlu) AS rn,
                         COUNT(*) OVER () AS total
                  FROM active, anchor
                )
                SELECT
                  (SELECT a FROM anchor) AS anchor,
                  MAX(CASE WHEN rn = MAX(1, CAST(total * ? / 100.0 AS INT)) THEN age_seconds END) AS window_seconds
                FROM ages';
        $stmt = $pdo->prepare($sql);
        $stmt->execute([$percentile]);
        $row = $stmt->fetch(PDO::FETCH_ASSOC) ?: [];

        return [
            'anchor' => (int) ($row['anchor'] ?? 0),
            'window_seconds' => max(1, (int) ($row['window_seconds'] ?? 30 * 86_400)),
        ];
    }
}
