<?php

namespace App\Imagine\Search;

use InvalidArgumentException;
use PDO;

/**
 * Counterfactual hints engine — for each filter axis the candidate has
 * URL-explicitly set, compute (count with) vs (count without) and emit
 * a hint when removing that axis would unlock ≥ a configurable fraction
 * of new results.
 *
 * Implements the T07 *"Removing French would unlock 1,233 jobs in
 * Belgium"* pattern (per v1-design-log.md T07) at the data-layer level.
 * FE-5 / FE-6 render hints into the UI (filter chips, empty-state
 * recovery, etc.). T22 (tightest-binder badge) is also powered by this
 * engine's output — the largest-unlock hint identifies the bottleneck.
 *
 * Per #59 user decision "All active structured filters (Recommended)":
 *   - Probes every axis in FilterState::explicitAxes() that's also a
 *     QueryBuilder-known filter axis.
 *   - Does NOT probe `query` (free-text is intent, not a discardable
 *     filter chip — a hint like "removing 'python' would unlock 22k
 *     jobs" is obviously useless).
 *
 * Default thresholds (both configurable):
 *   - unlock_fraction_threshold = 0.10 — surface hint only when
 *     removing the axis would unlock ≥10% relative to with-filter count.
 *   - min_unlocked_count = 10 — absolute floor; tiny unlocks aren't
 *     worth surfacing.
 *
 * Returned hints are sorted by `unlocked` desc (most-impactful first),
 * which is what FE-5 needs for the empty-state ranked relax ladder
 * (V2 candy #9) and what T22's badge picks (the top entry).
 */
final class HintsEngine
{
    /** @var callable(string, list<mixed>): int */
    private $countExecutor;

    /**
     * @param  callable(string, list<mixed>): int  $countExecutor  Executes a COUNT(*) SQL and returns the int. Use `fromPdo()` for the standard production wiring.
     * @param  float  $unlockFractionThreshold  Minimum fraction of unlocked-relative-to-with-count to surface a hint. Default 0.10 (10%).
     * @param  int  $minUnlockedCount  Absolute minimum unlocked count. Default 10.
     */
    public function __construct(
        private readonly QueryBuilder $queryBuilder,
        callable $countExecutor,
        private readonly float $unlockFractionThreshold = 0.10,
        private readonly int $minUnlockedCount = 10,
    ) {
        $this->countExecutor = $countExecutor;
    }

    /**
     * Standard production wiring: HintsEngine + new QueryBuilder + PDO-backed executor.
     *
     * @param  PDO  $pdo  Typically `DB::connection()->getPdo()`.
     */
    public static function fromPdo(
        PDO $pdo,
        float $unlockFractionThreshold = 0.10,
        int $minUnlockedCount = 10,
    ): self {
        $exec = function (string $sql, array $bindings) use ($pdo): int {
            $stmt = $pdo->prepare($sql);
            $stmt->execute($bindings);
            $row = $stmt->fetch(PDO::FETCH_ASSOC);

            return (int) ($row['total'] ?? 0);
        };

        return new self(
            queryBuilder: new QueryBuilder,
            countExecutor: $exec,
            unlockFractionThreshold: $unlockFractionThreshold,
            minUnlockedCount: $minUnlockedCount,
        );
    }

    /**
     * Compute hints for $state. Returns a list of hint records, each
     * shaped as:
     *
     *   [
     *     'axis'             => 'countries',  // FilterState axis name
     *     'with_count'       => 1234,         // result count with the filter
     *     'without_count'    => 5678,         // result count if we removed it
     *     'unlocked'         => 4444,         // without - with
     *     'unlock_fraction'  => 0.78,         // unlocked / without_count
     *   ]
     *
     * Sorted by `unlocked` desc. Returns [] when no axis is explicit or
     * none clear the threshold.
     *
     * @return list<array{axis: string, with_count: int, without_count: int, unlocked: int, unlock_fraction: float}>
     */
    public function compute(FilterState $state): array
    {
        $probeable = $this->probeableAxes($state);
        if ($probeable === []) {
            return [];
        }

        $withCount = $this->runCount($this->queryBuilder->buildCount($state));

        $hints = [];
        foreach ($probeable as $axis) {
            $withoutCount = $this->runCount($this->queryBuilder->buildCountWithoutAxis($state, $axis));
            $unlocked = $withoutCount - $withCount;
            if ($unlocked < $this->minUnlockedCount) {
                continue;
            }
            $unlockFraction = $withoutCount > 0 ? $unlocked / $withoutCount : 0.0;
            if ($unlockFraction < $this->unlockFractionThreshold) {
                continue;
            }
            $hints[] = [
                'axis' => $axis,
                'with_count' => $withCount,
                'without_count' => $withoutCount,
                'unlocked' => $unlocked,
                'unlock_fraction' => $unlockFraction,
            ];
        }

        usort($hints, fn ($a, $b) => $b['unlocked'] <=> $a['unlocked']);

        return $hints;
    }

    /**
     * The axes worth probing: URL-explicit AND known to QueryBuilder.
     * Excludes `query` automatically (it's not a QueryBuilder filter axis,
     * it's a FROM-side FTS5 join).
     *
     * @return list<string>
     */
    private function probeableAxes(FilterState $state): array
    {
        $explicit = $state->explicitAxes();
        $known = QueryBuilder::knownAxes();

        return array_values(array_intersect($explicit, $known));
    }

    /**
     * @param  array{sql: string, bindings: list<mixed>}  $built
     */
    private function runCount(array $built): int
    {
        $fn = $this->countExecutor;

        return $fn($built['sql'], $built['bindings']);
    }
}
