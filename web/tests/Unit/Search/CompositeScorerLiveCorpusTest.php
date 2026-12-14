<?php

use App\Imagine\Search\CompositeScorer;
use App\Imagine\Search\FilterState;
use App\Imagine\Search\QueryBuilder;
use App\Imagine\Search\SearchService;

/**
 * End-to-end integration: QueryBuilder produces real rows from the
 * worktree DB; CompositeScorer annotates them; we assert sane scoring
 * shape across a representative slice.
 */
beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    // Compute the corpus-wide recency anchor + window — mirrors what
    // SearchService::fromPdo() does at request start. DLU-based anchor +
    // percentile-derived window per findings.md §21.
    $params = SearchService::computeRecencyParams($this->pdo, 50);
    $this->anchor = $params['anchor'];
    $this->windowSeconds = $params['window_seconds'];
});

function liveScorer(int $anchor, int $windowSeconds): CompositeScorer
{
    return new CompositeScorer(
        weights: [
            'freetext' => 0.5,
            'recency' => 0.4,
            'description_quality' => 0.3,
            'cluster_canonical_bonus' => 0.1,
            'role_match' => 0.3,
            'language_match' => 0.2,
            'tech_stack_match' => 0.2,
            'sponsorship_signal' => 0.2,
        ],
        recencyAnchorUnixTs: $anchor,
        recencyWindowSeconds: $windowSeconds,
    );
}

function fetchRows(PDO $pdo, FilterState $state, int $limit): array
{
    $built = (new QueryBuilder)->buildSelect($state);
    $stmt = $pdo->prepare($built['sql'].' LIMIT '.$limit);
    $stmt->execute($built['bindings']);

    return $stmt->fetchAll(PDO::FETCH_ASSOC);
}

it('scores a real result page with all 8 components present (with query)', function () {
    $state = new FilterState(query: 'python', languages: []);
    $rows = fetchRows($this->pdo, $state, 20);
    expect(count($rows))->toBeGreaterThan(0);

    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);
    foreach ($scored as $row) {
        expect($row)->toHaveKey('score');
        expect($row)->toHaveKey('score_breakdown');
        expect($row['score_breakdown'])->toHaveKeys([
            'freetext',
            'recency',
            'description_quality',
            'cluster_canonical_bonus',
            'role_match',
            'language_match',
            'tech_stack_match',
            'sponsorship_signal',
        ]);
        // Each breakdown entry has weighted/raw/note.
        foreach ($row['score_breakdown'] as $entry) {
            expect($entry)->toHaveKeys(['weighted', 'raw', 'note']);
        }
    }
});

it('omits freetext breakdown entry when no query is set', function () {
    $state = new FilterState(languages: []);  // no query
    $rows = fetchRows($this->pdo, $state, 5);

    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);
    foreach ($scored as $row) {
        expect($row['score_breakdown'])->not->toHaveKey('freetext');
    }
});

it('FTS5 BM25 component is greater for stronger matches (when ordered by raw freetext)', function () {
    $state = new FilterState(query: 'postbote', languages: []);
    $rows = fetchRows($this->pdo, $state, 30);
    expect(count($rows))->toBeGreaterThan(0);

    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);
    // Sort by raw freetext (higher = stronger match)
    usort($scored, fn ($a, $b) => $b['score_breakdown']['freetext']['raw'] <=> $a['score_breakdown']['freetext']['raw']);

    // The top match should have a meaningfully higher BM25-normalized score
    // than the bottom match.
    expect($scored[0]['score_breakdown']['freetext']['raw'])
        ->toBeGreaterThan($scored[count($scored) - 1]['score_breakdown']['freetext']['raw']);
});

it('recency component is higher for newer rows', function () {
    $state = new FilterState(languages: []);
    $rows = fetchRows($this->pdo, $state, 50);
    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);

    // Find the newest and oldest row in this slice (by DLU, matching the
    // scorer's recency input — see findings.md §21).
    usort($scored, fn ($a, $b) => $b['description_last_updated_at'] <=> $a['description_last_updated_at']);
    $newest = $scored[0];
    $oldest = $scored[count($scored) - 1];

    expect($newest['score_breakdown']['recency']['raw'])
        ->toBeGreaterThanOrEqual($oldest['score_breakdown']['recency']['raw']);
});

it('final score is positive and finite across a real slice', function () {
    $state = new FilterState(countries: ['Germany'], languages: []);
    $rows = fetchRows($this->pdo, $state, 50);

    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);
    foreach ($scored as $row) {
        expect($row['score'])->toBeGreaterThan(0.0);
        expect(is_finite($row['score']))->toBeTrue();
    }
});

it('with a role filter, high-confidence rows score role_match=1.0 and low-confidence score 0.6', function () {
    $state = new FilterState(roles_top_level: [1], languages: []);  // top-level=1
    $rows = fetchRows($this->pdo, $state, 30);

    $scored = liveScorer($this->anchor, $this->windowSeconds)->score($rows, $state);
    foreach ($scored as $row) {
        $confidence = $row['role_confidence'] ?? null;
        $rawScore = $row['score_breakdown']['role_match']['raw'];

        match ($confidence) {
            'high' => expect($rawScore)->toBe(1.0),
            'low' => expect($rawScore)->toBe(0.6),
            default => expect($rawScore)->toBe(0.3),
        };
    }
});
