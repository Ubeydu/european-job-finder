<?php

use App\Imagine\Search\ClusterMemberLoader;

/**
 * ClusterMemberLoader against the worktree corpus. Verifies the FE-6
 * member-loading + variation-summary logic (not the Phase 5 dedup
 * assignment, which is upstream and trusted — findings.md §18).
 */

/**
 * Read MAX_MEMBERS_RETURNED off the loader rather than repeating the literal,
 * so raising the cap can't leave a test asserting a number nobody uses.
 */
function memberCap(): int
{
    return (int) (new ReflectionClass(ClusterMemberLoader::class))
        ->getReflectionConstant('MAX_MEMBERS_RETURNED')
        ->getValue();
}

beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $this->loader = new ClusterMemberLoader($this->pdo);

    // Largest visible cluster head — deterministic pick.
    $row = $this->pdo->query(
        'SELECT id, cluster_size, title, seniority, work_mode, primary_language '
        .'FROM listings WHERE is_canonical=1 AND is_polluted=0 AND is_deleted=0 '
        .'AND cluster_size > 1 ORDER BY cluster_size DESC, id ASC LIMIT 1'
    )->fetch(PDO::FETCH_ASSOC);
    $this->head = $row;

    $stmt = $this->pdo->prepare(
        'SELECT COUNT(*) AS c FROM listings WHERE dedup_canonical_id = ? AND is_deleted = 0'
    );
    $stmt->execute([(int) $row['id']]);
    $this->expectedSiblings = (int) $stmt->fetch(PDO::FETCH_ASSOC)['c'];
});

test('a cluster head gets an honest member payload', function () {
    $rows = [[
        'id' => (int) $this->head['id'],
        'cluster_size' => (int) $this->head['cluster_size'],
        'title' => $this->head['title'],
        'seniority' => $this->head['seniority'],
        'work_mode' => $this->head['work_mode'],
        'primary_language' => $this->head['primary_language'],
        'primary_location' => 'Somewhere, Germany',
    ]];

    $out = $this->loader->attach($rows);
    $cluster = $out[0]['cluster'];

    // total_member_count is the ACTUAL loaded sibling count, not Phase 5's
    // pre-import cluster_size (the honesty fix — findings.md §18 / T01).
    expect($cluster['total_member_count'])->toBe($this->expectedSiblings);
    expect(count($cluster['members']))->toBe(min($this->expectedSiblings, memberCap()));
    // Import only ever DROPS members, so honest siblings ≤ cluster_size-1.
    expect($cluster['total_member_count'])->toBeLessThanOrEqual((int) $this->head['cluster_size'] - 1);

    foreach ($cluster['members'] as $m) {
        expect($m)->toHaveKeys(['id', 'title', 'url', 'city']);
        expect($m['id'])->toBeInt();
    }

    expect($cluster['vary_description'])->toBeString()->not->toBe('');
    expect(
        str_starts_with($cluster['vary_description'], 'varying by ')
        || $cluster['vary_description'] === 'no field varies across them'
    )->toBeTrue();
});

test('the largest cluster ships every sibling it advertises, up to the cap', function () {
    // The cap was 50 until 2026-08-03, which meant the badge could advertise
    // 192 siblings while the payload carried 50 and the other 142 had no route
    // at all. It is now 250, above the largest cluster in the corpus, so the
    // expected outcome here is FULL coverage — members == total_member_count.
    //
    // Read the cap by reflection rather than repeating the literal: a test
    // that hardcodes it silently stops testing anything the day it changes.
    $cap = memberCap();

    $rows = [[
        'id' => (int) $this->head['id'],
        'cluster_size' => (int) $this->head['cluster_size'],
        'title' => $this->head['title'],
        'seniority' => $this->head['seniority'],
        'work_mode' => $this->head['work_mode'],
        'primary_language' => $this->head['primary_language'],
        'primary_location' => null,
    ]];

    $cluster = $this->loader->attach($rows)[0]['cluster'];

    expect(count($cluster['members']))->toBeLessThanOrEqual($cap);

    if ($this->expectedSiblings <= $cap) {
        // Every advertised sibling is reachable — no silent tail.
        expect(count($cluster['members']))->toBe($cluster['total_member_count']);
    } else {
        // A cluster outgrew the cap. Truncation must be exact, and the
        // "+N more" disclosure must have something to report.
        expect(count($cluster['members']))->toBe($cap);
        expect($cluster['total_member_count'])->toBeGreaterThan($cap);
    }
});

test('no cluster in the corpus advertises more siblings than it ships', function () {
    // Corpus-wide guard on the honesty contract: if any cluster head's
    // reachable sibling count exceeds the cap, candidates see a "+N more"
    // tail they cannot open. Fails loudly after a churn that grows a cluster
    // past the cap, instead of degrading quietly in the UI.
    $cap = memberCap();

    $worst = (int) $this->pdo->query(
        'SELECT COALESCE(MAX(reachable), 0) FROM ('
        .'  SELECT (SELECT COUNT(*) FROM listings m '
        .'          WHERE m.dedup_canonical_id = c.id AND m.is_deleted = 0) AS reachable '
        .'  FROM listings c '
        .'  WHERE c.is_canonical = 1 AND c.is_polluted = 0 AND c.is_deleted = 0 AND c.cluster_size > 1'
        .')'
    )->fetchColumn();

    expect($worst)->toBeLessThanOrEqual(
        $cap,
        "largest reachable cluster is {$worst} but MAX_MEMBERS_RETURNED is {$cap} — raise the cap or give the tail a route",
    );
});

test('a singleton row passes through untouched', function () {
    $rows = [['id' => 1, 'cluster_size' => 1, 'title' => 'x', 'primary_location' => null]];

    $out = $this->loader->attach($rows);

    expect($out[0])->not->toHaveKey('cluster');
});

test('a head whose members were all dropped falls back to no cluster', function () {
    // A genuine singleton id, but we LIE that cluster_size is 9 — the
    // member fetch finds 0 rows → no cluster attached (ResultCard, not
    // an empty ClusterCard).
    $singletonId = (int) $this->pdo->query(
        'SELECT id FROM listings WHERE is_canonical=1 AND is_polluted=0 '
        .'AND is_deleted=0 AND cluster_size=1 LIMIT 1'
    )->fetch(PDO::FETCH_ASSOC)['id'];

    $rows = [[
        'id' => $singletonId,
        'cluster_size' => 9,
        'title' => 'x',
        'primary_location' => null,
    ]];

    expect($this->loader->attach($rows)[0])->not->toHaveKey('cluster');
});
