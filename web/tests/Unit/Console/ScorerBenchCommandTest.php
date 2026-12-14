<?php

use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;
use Tests\TestCase;

/**
 * Tests for the imagine:scorer-bench artisan command.
 *
 * Live-corpus integration: the command reads the actual listings DB. We
 * write tiny synthetic query inputs to a temp file, invoke the command via
 * Artisan, and assert the output JSONL shape + ordering invariants.
 *
 * Extends Tests\TestCase to get the Laravel container bootstrapped (the
 * default Unit suite skips it, but `Artisan::call()` and `DB::connection()`
 * both need it). Read-only — does not use RefreshDatabase; we read the
 * live corpus directly.
 */
uses(TestCase::class);

beforeEach(function () {
    $this->dbPath = realpath(__DIR__.'/../../../database/database.sqlite');
    if ($this->dbPath === false || ! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present.');
    }

    // phpunit.xml overrides DB_DATABASE to :memory: for unit-test isolation.
    // The bench command uses DB::connection()->getPdo() — we need it pointing
    // at the real corpus, not at an empty in-memory DB. Reconfigure the
    // sqlite connection for this test only; Laravel re-resolves on next use.
    config(['database.connections.sqlite.database' => $this->dbPath]);
    DB::purge('sqlite');

    $this->inputPath = tempnam(sys_get_temp_dir(), 'scorer-bench-in-').'.jsonl';
    $this->outputPath = tempnam(sys_get_temp_dir(), 'scorer-bench-out-').'.jsonl';
});

afterEach(function () {
    foreach ([$this->inputPath ?? null, $this->outputPath ?? null] as $path) {
        if ($path !== null && is_file($path)) {
            @unlink($path);
        }
    }
});

function writeQueriesJsonl(string $path, array $queries): void
{
    $lines = array_map(fn ($q) => json_encode($q, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), $queries);
    file_put_contents($path, implode("\n", $lines)."\n");
}

function readResultsJsonl(string $path): array
{
    $raw = file_get_contents($path);
    if ($raw === false) {
        return [];
    }
    $out = [];
    foreach (explode("\n", trim($raw)) as $line) {
        if ($line === '') {
            continue;
        }
        $out[] = json_decode($line, true);
    }

    return $out;
}

it('writes top-N rows per query with the documented schema', function () {
    writeQueriesJsonl($this->inputPath, [
        ['id' => 'q01', 'query' => 'Strategic Technology Lead'],
        ['id' => 'q02', 'query' => 'python', 'countries' => ['Germany']],
    ]);

    $exit = Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $this->outputPath,
        '--top' => 5,
    ]);

    expect($exit)->toBe(0);
    expect(is_file($this->outputPath))->toBeTrue();

    $rows = readResultsJsonl($this->outputPath);
    expect(count($rows))->toBe(10);  // 2 queries × top-5

    foreach ($rows as $row) {
        expect($row)->toHaveKeys(['query_id', 'query_text', 'filters', 'rank', 'id', 'title', 'score', 'breakdown']);
        expect($row['rank'])->toBeGreaterThanOrEqual(1)->toBeLessThanOrEqual(5);
        expect(is_finite((float) $row['score']))->toBeTrue();
    }

    $q01 = array_values(array_filter($rows, fn ($r) => $r['query_id'] === 'q01'));
    $q02 = array_values(array_filter($rows, fn ($r) => $r['query_id'] === 'q02'));
    expect(count($q01))->toBe(5);
    expect(count($q02))->toBe(5);
});

it('scores within a single query are descending by rank', function () {
    writeQueriesJsonl($this->inputPath, [
        ['id' => 'q01', 'query' => 'python', 'countries' => ['Germany']],
    ]);

    Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $this->outputPath,
        '--top' => 10,
    ]);

    $rows = readResultsJsonl($this->outputPath);
    usort($rows, fn ($a, $b) => $a['rank'] <=> $b['rank']);

    $scores = array_column($rows, 'score');
    $sorted = $scores;
    rsort($sorted);
    expect($scores)->toBe($sorted);
});

it('falls back to line number when no query id is provided', function () {
    writeQueriesJsonl($this->inputPath, [
        ['query' => 'python'],
        ['query' => 'manager'],
    ]);

    Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $this->outputPath,
        '--top' => 3,
    ]);

    $rows = readResultsJsonl($this->outputPath);
    $ids = array_unique(array_column($rows, 'query_id'));
    sort($ids);
    expect($ids)->toBe(['1', '2']);
});

it('skips comment lines and blank lines in the input', function () {
    file_put_contents($this->inputPath, <<<'JSONL'
# header comment, should be skipped
{"id":"q01","query":"python"}

# another comment
{"id":"q02","query":"manager"}
JSONL);

    Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $this->outputPath,
        '--top' => 2,
    ]);

    $rows = readResultsJsonl($this->outputPath);
    $ids = array_unique(array_column($rows, 'query_id'));
    sort($ids);
    expect($ids)->toBe(['q01', 'q02']);
});

it('errors out with a missing input file', function () {
    $exit = Artisan::call('imagine:scorer-bench', [
        'input' => '/tmp/this-path-does-not-exist-'.uniqid().'.jsonl',
        'output' => $this->outputPath,
    ]);

    expect($exit)->toBe(1);
});

it('respects --percentile override', function () {
    writeQueriesJsonl($this->inputPath, [
        ['id' => 'q01', 'query' => 'python'],
    ]);

    // Aggressive percentile = 10 should produce a smaller window than 90 →
    // different recency values for the same rows.
    $out10 = tempnam(sys_get_temp_dir(), 'p10-').'.jsonl';
    $out90 = tempnam(sys_get_temp_dir(), 'p90-').'.jsonl';

    Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $out10,
        '--top' => 3,
        '--percentile' => 10,
    ]);
    Artisan::call('imagine:scorer-bench', [
        'input' => $this->inputPath,
        'output' => $out90,
        '--top' => 3,
        '--percentile' => 90,
    ]);

    $r10 = readResultsJsonl($out10);
    $r90 = readResultsJsonl($out90);

    // Find the same listing id in both runs (top-3 should overlap heavily
    // since they share input + filters; only recency values differ).
    $byId10 = [];
    foreach ($r10 as $row) {
        $byId10[$row['id']] = (float) $row['breakdown']['recency']['raw'];
    }
    $foundDifferingPair = false;
    foreach ($r90 as $row) {
        if (isset($byId10[$row['id']])) {
            $r90Recency = (float) $row['breakdown']['recency']['raw'];
            // p90 → larger window → slower decay → recency_raw >= the
            // p10 recency_raw for the same row. Allow exact equality only
            // when both are at the anchor (raw == 1.0).
            if (abs($r90Recency - $byId10[$row['id']]) > 1e-9) {
                expect($r90Recency)->toBeGreaterThan($byId10[$row['id']]);
                $foundDifferingPair = true;
                break;
            }
        }
    }
    expect($foundDifferingPair)->toBeTrue();

    @unlink($out10);
    @unlink($out90);
});
