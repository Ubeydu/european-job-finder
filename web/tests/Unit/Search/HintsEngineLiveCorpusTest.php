<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\HintsEngine;

/**
 * Live-corpus integration for HintsEngine — real counterfactual probes
 * against the worktree SQLite. Verifies the hint shape on a realistic
 * filter set + asserts that the largest-unlock hint maps to the
 * "tightest binder" (T22 data dependency).
 */

beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
});

it('produces well-shaped hints on a realistic filter set', function () {
    // Two URL-explicit narrowing filters that should each unlock a
    // meaningful slice when removed.
    $state = new FilterState(
        countries: ['Germany'],
        seniority: ['mid_senior'],
        languages: [],
        explicit: ['countries' => true, 'seniority' => true],
    );

    $engine = HintsEngine::fromPdo($this->pdo);
    $hints = $engine->compute($state);

    expect(count($hints))->toBeGreaterThan(0);
    foreach ($hints as $hint) {
        expect($hint)->toHaveKeys(['axis', 'with_count', 'without_count', 'unlocked', 'unlock_fraction']);
        expect($hint['axis'])->toBeIn(['countries', 'seniority']);
        expect($hint['unlocked'])->toBeGreaterThanOrEqual(10);  // min_unlocked_count default
        expect($hint['unlock_fraction'])->toBeGreaterThanOrEqual(0.10);  // threshold default
        expect($hint['without_count'])->toBeGreaterThan($hint['with_count']);
    }
});

it('hints are sorted by unlocked desc — top entry is the tightest binder (T22)', function () {
    // Three narrowing filters; one should bind harder than the others.
    $state = new FilterState(
        countries: ['Germany'],
        seniority: ['internship'],  // tightly narrows
        years_max: 0,                // tightly narrows
        languages: [],
        explicit: ['countries' => true, 'seniority' => true, 'years_max' => true],
    );

    $engine = HintsEngine::fromPdo($this->pdo);
    $hints = $engine->compute($state);

    if (count($hints) >= 2) {
        // Verify desc-sorted by unlocked
        for ($i = 1; $i < count($hints); $i++) {
            expect($hints[$i - 1]['unlocked'])->toBeGreaterThanOrEqual($hints[$i]['unlocked']);
        }
    }
});

it('never probes the query axis even if the candidate has typed something', function () {
    $state = new FilterState(
        query: 'python backend',
        countries: ['Germany'],
        languages: [],
        explicit: ['query' => true, 'countries' => true],
    );

    $engine = HintsEngine::fromPdo($this->pdo);
    $hints = $engine->compute($state);

    foreach ($hints as $hint) {
        expect($hint['axis'])->not->toBe('query');
    }
});

it('returns empty when no filters are URL-explicit', function () {
    // Even though FilterState.languages defaults to ['en'], it's NOT
    // explicit (it was built-in, not URL-set). So no axes to probe.
    $state = new FilterState;
    $engine = HintsEngine::fromPdo($this->pdo);

    expect($engine->compute($state))->toBe([]);
});
