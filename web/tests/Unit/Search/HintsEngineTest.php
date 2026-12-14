<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\HintsEngine;
use App\Imagine\Search\QueryBuilder;

/**
 * Pure-unit tests for HintsEngine using a stub count-executor closure.
 * Verifies the threshold + sort + axis-filtering logic independent of
 * QueryBuilder/SQL/DB. Live-DB end-to-end is in HintsEngineLiveCorpusTest.
 */

/**
 * Build a stub executor that maps "SQL+bindings-fingerprint" → count.
 * The fingerprint is the SQL prefix (or a key the caller injects via the
 * $sqlToCount map). Since QueryBuilder's SQL composition is order-stable,
 * we can key the map on what's UNIQUE about each variant (e.g., presence
 * of "EXISTS (SELECT 1 FROM locations").
 *
 * Returns [executor, calls] — `calls` is mutated to record each invocation.
 */
function stubExecutor(array $sqlSubstringToCount, array &$calls): callable
{
    return function (string $sql, array $bindings) use ($sqlSubstringToCount, &$calls): int {
        $calls[] = ['sql' => $sql, 'bindings' => $bindings];
        foreach ($sqlSubstringToCount as $needle => $count) {
            if (str_contains($sql, $needle)) {
                return $count;
            }
        }

        return 0;
    };
}

it('returns empty when no axis is explicit', function () {
    $state = new FilterState;  // no URL-explicit axes
    $calls = [];
    $engine = new HintsEngine(
        new QueryBuilder,
        stubExecutor([], $calls),
    );

    expect($engine->compute($state))->toBe([])
        ->and($calls)->toBe([]);  // never even called the executor
});

it('emits a hint when removing an axis would unlock ≥10% AND ≥10 jobs', function () {
    // Two URL-explicit axes; the stub returns different counts depending
    // on which axis-clause the SQL contains.
    $state = new FilterState(
        countries: ['Germany'],
        seniority: ['mid_senior'],
        languages: [],
        explicit: ['countries' => true, 'seniority' => true],
    );

    $calls = [];
    // Default count (both filters): 100.
    // Without "countries" (locations EXISTS gone): 200 — unlocks +100, 50% fraction.
    // Without "seniority" (no "l.seniority IN"): 120 — unlocks +20, ~17%.
    $exec = function (string $sql, array $bindings) use (&$calls): int {
        $calls[] = $sql;
        $hasCountry = str_contains($sql, 'FROM locations loc');
        $hasSeniority = str_contains($sql, 'l.seniority IN');
        if ($hasCountry && $hasSeniority) {
            return 100;
        }
        if (! $hasCountry && $hasSeniority) {
            return 200;  // countries removed
        }
        if ($hasCountry && ! $hasSeniority) {
            return 120;  // seniority removed
        }

        return 0;
    };

    $engine = new HintsEngine(new QueryBuilder, $exec);
    $hints = $engine->compute($state);

    expect(count($hints))->toBe(2);
    // Sorted desc by unlocked: countries removal (+100) first, seniority (+20) second.
    expect($hints[0]['axis'])->toBe('countries')
        ->and($hints[0]['with_count'])->toBe(100)
        ->and($hints[0]['without_count'])->toBe(200)
        ->and($hints[0]['unlocked'])->toBe(100)
        ->and($hints[0]['unlock_fraction'])->toEqualWithDelta(0.5, 0.0001);
    expect($hints[1]['axis'])->toBe('seniority')
        ->and($hints[1]['unlocked'])->toBe(20);
});

it('drops hints below the unlock-fraction threshold (default 10%)', function () {
    $state = new FilterState(
        countries: ['Germany'],
        languages: [],
        explicit: ['countries' => true],
    );

    // With filter: 1000; without: 1050 — unlocks +50 = 4.76% < 10% threshold.
    $calls = [];
    $exec = function (string $sql) use (&$calls): int {
        $calls[] = $sql;

        return str_contains($sql, 'FROM locations loc') ? 1000 : 1050;
    };
    $engine = new HintsEngine(new QueryBuilder, $exec);

    expect($engine->compute($state))->toBe([]);
});

it('drops hints below the min-unlocked-count threshold (default 10)', function () {
    $state = new FilterState(
        countries: ['Germany'],
        languages: [],
        explicit: ['countries' => true],
    );

    // With filter: 5; without: 12 — unlocks +7 < min_unlocked=10, even
    // though fraction is 7/12 = 58%.
    $exec = fn (string $sql) => str_contains($sql, 'FROM locations loc') ? 5 : 12;
    $engine = new HintsEngine(new QueryBuilder, $exec);

    expect($engine->compute($state))->toBe([]);
});

it('honors custom thresholds', function () {
    $state = new FilterState(
        countries: ['Germany'],
        languages: [],
        explicit: ['countries' => true],
    );

    // With: 50, without: 55 — 5 unlocked, ~9% fraction. Default thresholds drop it.
    $exec = fn (string $sql) => str_contains($sql, 'FROM locations loc') ? 50 : 55;

    $strict = new HintsEngine(new QueryBuilder, $exec);
    expect($strict->compute($state))->toBe([]);

    $lenient = new HintsEngine(
        new QueryBuilder,
        $exec,
        unlockFractionThreshold: 0.05,
        minUnlockedCount: 1,
    );
    $hints = $lenient->compute($state);
    expect(count($hints))->toBe(1);
    expect($hints[0]['unlocked'])->toBe(5);
});

it('does not probe non-QueryBuilder axes (e.g., salary_currency, query)', function () {
    // FilterState can carry explicit axes like 'query' or 'salary_currency'
    // that aren't in QueryBuilder::knownAxes() — HintsEngine must silently
    // skip them.
    $state = new FilterState(
        query: 'python',
        salary_currency: 'EUR',
        languages: [],
        explicit: [
            'query' => true,
            'salary_currency' => true,
        ],
    );

    $calls = [];
    $engine = new HintsEngine(new QueryBuilder, stubExecutor([], $calls));

    expect($engine->compute($state))->toBe([])
        ->and($calls)->toBe([]);  // no axes to probe → no SQL executed
});

it('produces hints in unlocked-desc order', function () {
    $state = new FilterState(
        countries: ['Germany'],
        seniority: ['mid_senior'],
        years_max: 5,
        languages: [],
        explicit: [
            'countries' => true,
            'seniority' => true,
            'years_max' => true,
        ],
    );

    $exec = function (string $sql): int {
        $hasCountry = str_contains($sql, 'FROM locations loc');
        $hasSeniority = str_contains($sql, 'l.seniority IN');
        $hasYears = str_contains($sql, 'extracted_years_min <= ?');
        $active = ($hasCountry ? 1 : 0) + ($hasSeniority ? 1 : 0) + ($hasYears ? 1 : 0);
        if ($active === 3) {
            return 100;
        }
        // Each filter independently unlocks:
        if (! $hasCountry) {
            return 1000;
        }  // countries gone → +900 (biggest)
        if (! $hasSeniority) {
            return 300;
        }  // seniority gone → +200
        if (! $hasYears) {
            return 600;
        }  // years gone → +500 (middle)

        return 0;
    };
    $engine = new HintsEngine(new QueryBuilder, $exec);
    $hints = $engine->compute($state);

    // Expected order: countries (+900), years (+500), seniority (+200)
    expect(count($hints))->toBe(3);
    expect(array_column($hints, 'axis'))->toBe(['countries', 'years_max', 'seniority']);
});
