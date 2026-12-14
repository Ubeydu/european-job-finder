<?php

use App\Imagine\Search\CompositeScorer;
use App\Imagine\Search\EmptyStateTips;
use App\Imagine\Search\FilterState;
use App\Imagine\Search\HintsEngine;
use App\Imagine\Search\QueryBuilder;
use App\Imagine\Search\SearchService;
use App\Imagine\Search\SmartDefaultsResolver;
use App\Imagine\Search\TechMatchLoader;
use App\Imagine\Search\TechRelationships;

/**
 * End-to-end SearchService tests against the worktree corpus.
 *
 * SearchService::fromPdo() reads Laravel config (via SmartDefaultsResolver
 * and CompositeScorer factories), so these tests build the service via
 * the manual constructor instead — same wiring, no Laravel container
 * dependency. Production controllers will use ::fromPdo() once they're
 * in scope (FE-3).
 */
beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    // Anchor + window: mirrors SearchService::fromPdo() — DLU-based anchor
    // + percentile-derived window per findings.md §21.
    $params = SearchService::computeRecencyParams($this->pdo, 50);
    $anchor = $params['anchor'];
    $windowSeconds = $params['window_seconds'];

    $this->refWeights = [
        'freetext' => 0.5,
        'recency' => 0.4,
        'description_quality' => 0.3,
        'cluster_canonical_bonus' => 0.1,
        'role_match' => 0.3,
        'language_match' => 0.2,
        'tech_stack_match' => 0.2,
        'sponsorship_signal' => 0.2,
    ];

    $this->service = new SearchService(
        queryBuilder: new QueryBuilder,
        resolver: new SmartDefaultsResolver(['languages' => ['en']]),
        scorer: new CompositeScorer($this->refWeights, $anchor, $windowSeconds),
        hintsEngine: HintsEngine::fromPdo($this->pdo),
        emptyStateTips: EmptyStateTips::fromPdo($this->pdo),
        pdo: $this->pdo,
    );
});

it('returns a well-shaped payload with no URL filters', function () {
    $result = $this->service->search([]);

    expect($result)->toHaveKeys([
        'rows', 'total', 'page', 'per_page', 'total_pages', 'hints',
        'empty_state_tips', 'filter_state',
    ]);
    expect($result['page'])->toBe(1)
        ->and($result['per_page'])->toBe(20)
        ->and($result['total'])->toBeGreaterThan(0)
        ->and(count($result['rows']))->toBeLessThanOrEqual(20)
        ->and($result['total_pages'])->toBeGreaterThan(0)
        ->and($result['hints'])->toBe([])  // no URL filters → no axes to probe
        ->and($result['empty_state_tips'])->toBe([]);  // total > 0 → no tips computed
});

it('populates empty_state_tips when total = 0 (smart empty state, #94/#104)', function () {
    // 'laravel developer' phrase mode finds zero (verified by #94 spike)
    // BUT Laravel is a known tech term that the Phase 4 extractor has
    // tagged on real jobs — so the tech_filter_suggestion tip must fire.
    $result = $this->service->search(['query' => 'laravel developer', 'languages' => []]);

    expect($result['total'])->toBe(0);
    expect($result['empty_state_tips'])->not->toBeEmpty();

    $kinds = array_map(fn ($t) => $t['kind'], $result['empty_state_tips']);
    expect($kinds)->toContain('tech_filter_suggestion');
});

it('result rows carry score + score_breakdown', function () {
    $result = $this->service->search(['countries' => ['Germany']], perPage: 5);

    foreach ($result['rows'] as $row) {
        expect($row)->toHaveKey('score')
            ->and($row)->toHaveKey('score_breakdown')
            ->and($row['score'])->toBeGreaterThan(0.0);
    }
});

it('rows are sorted by score desc within a page', function () {
    $result = $this->service->search(['countries' => ['Germany']], perPage: 10);

    $scores = array_column($result['rows'], 'score');
    $sorted = $scores;
    rsort($sorted);
    expect($scores)->toBe($sorted);
});

it('annotates tech-include rows with graded strength + matched_tech (#121)', function () {
    // Full-generous include-Java (all languages) surfaces the ecosystem.
    $result = $this->service->search(['tech_include' => ['Java'], 'languages' => []], perPage: 100);

    expect($result['total'])->toBeGreaterThan(200);  // full-generous ≈ 278

    foreach ($result['rows'] as $row) {
        expect($row)->toHaveKey('tech_match_strength')
            ->and($row['matched_tech'])->not->toBeEmpty()  // it matched → carries terms
            // tech is now graded, not the old uniform "satisfied by Layer 1" note
            ->and($row['score_breakdown']['tech_stack_match']['note'])
            ->not->toBe('tech constraints satisfied by Layer 1');
    }
});

it('scores a typed-term-required match above a sister-nice match (#121 ordering)', function () {
    // The end-to-end ordering acceptance: annotate both anchor rows via the
    // loader, then score with tech-isolated weights so the comparison is
    // purely the grading (no pagination cap, no recency noise). 41526870
    // carries Java at required (direct_required → 1.0); 74688061 carries only
    // Spring Boot at nice_to_have (sister_nice → 0.3) — the issue's "Java job
    // that never says Java".
    $state = new FilterState(tech_include: ['Java']);
    $loader = new TechMatchLoader($this->pdo);
    $rows = $loader->annotate([
        ['id' => 41526870, 'description_last_updated_at' => 0],
        ['id' => 74688061, 'description_last_updated_at' => 0],
    ], $state);

    $params = SearchService::computeRecencyParams($this->pdo, 50);
    $scorer = new CompositeScorer(['tech_stack_match' => 1.0], $params['anchor'], $params['window_seconds']);
    $scored = $scorer->score($rows, $state);

    $byId = [];
    foreach ($scored as $row) {
        $byId[(int) $row['id']] = $row;
    }

    expect($byId[41526870]['tech_match_strength'])->toBe('direct_required');
    expect($byId[74688061]['tech_match_strength'])->toBe('sister_nice');
    expect($byId[41526870]['score'])->toBeGreaterThan($byId[74688061]['score']);
});

it('page rows carry tech_chips even with no tech filter (#121 hybrid chips)', function () {
    $result = $this->service->search(['countries' => ['Germany']], perPage: 20);

    foreach ($result['rows'] as $row) {
        expect($row)->toHaveKey('tech_chips');  // always present; [] for tech-less jobs
    }
});

it('include-filtered rows lead with a matched chip (#121 hybrid chips)', function () {
    $result = $this->service->search(['tech_include' => ['Java'], 'languages' => []], perPage: 20);

    $matchable = ['Java', ...TechRelationships::expand(['Java'])];
    foreach ($result['rows'] as $row) {
        expect($row['tech_chips'])->not->toBeEmpty();  // every row matched ≥1 term
        expect($matchable)->toContain($row['tech_chips'][0]['name']);
    }
});

it('clamps per_page to [1, 100]', function () {
    $r1 = $this->service->search([], perPage: 0);
    expect($r1['per_page'])->toBe(1);

    $r2 = $this->service->search([], perPage: 9999);
    expect($r2['per_page'])->toBe(100);

    $r3 = $this->service->search([], perPage: -5);
    expect($r3['per_page'])->toBe(1);
});

it('clamps page to >= 1', function () {
    $r = $this->service->search([], page: 0);
    expect($r['page'])->toBe(1);
});

it('paginates correctly — page 2 has a different slice than page 1', function () {
    $page1 = $this->service->search(['countries' => ['Germany']], page: 1, perPage: 5);
    $page2 = $this->service->search(['countries' => ['Germany']], page: 2, perPage: 5);

    $ids1 = array_column($page1['rows'], 'id');
    $ids2 = array_column($page2['rows'], 'id');

    expect($ids1)->not->toBe($ids2)
        ->and(array_intersect($ids1, $ids2))->toBe([]);  // disjoint slices
});

it('total_pages = ceil(total / per_page)', function () {
    $result = $this->service->search(['countries' => ['Germany']], perPage: 20);

    expect($result['total_pages'])->toBe((int) ceil($result['total'] / 20));
});

it('total_pages = 0 when no results match', function () {
    // Filter that no record satisfies.
    $result = $this->service->search([
        'countries' => ['ZZ_Made_Up_Country'],
    ]);

    expect($result['total'])->toBe(0)
        ->and($result['total_pages'])->toBe(0)
        ->and($result['rows'])->toBe([]);
});

it('FTS5 free-text query narrows results', function () {
    $broad = $this->service->search(['countries' => ['Germany']]);
    $narrow = $this->service->search([
        'countries' => ['Germany'],
        'query' => 'python',
    ]);

    expect($narrow['total'])->toBeLessThan($broad['total']);

    // FTS-scored rows should carry the freetext breakdown entry.
    foreach ($narrow['rows'] as $row) {
        expect($row['score_breakdown'])->toHaveKey('freetext');
    }
});

it('emits hints for URL-explicit narrowing filters', function () {
    $result = $this->service->search([
        'countries' => ['Germany'],
        'seniority' => ['mid_senior'],
    ]);

    if (count($result['hints']) > 0) {
        foreach ($result['hints'] as $hint) {
            expect($hint['axis'])->toBeIn(['countries', 'seniority'])
                ->and($hint['unlocked'])->toBeGreaterThanOrEqual(10)
                ->and($hint['unlock_fraction'])->toBeGreaterThanOrEqual(0.10);
        }
    }
});

it('filter_state in the payload reflects URL + defaults merged', function () {
    $result = $this->service->search([
        'countries' => ['Germany'],
        'years_max' => 5,
    ]);

    expect($result['filter_state']['countries'])->toBe(['Germany'])
        ->and($result['filter_state']['years_max'])->toBe(5)
        ->and($result['filter_state']['languages'])->toBe(['en']);  // from defaults
});

// ---------------------------------------------------------------------------
// #116 — FTS rank-blending acceptance.
//
// These tests pin the live-corpus shape of the fix: unicode61 (word-bounded)
// hits stack above trigram-only (substring-bridge) hits via the tier-1
// bonus, while #29's compound-substring wins survive via tier-2 fallthrough.
// Numbers below are the post-fix snapshot from this PR; they don't shift
// across refreshes by more than a handful of records — meaningful drift
// means something's wrong upstream of these tests.
//
// Methodology lifted from findings.md §22.7 and the acceptance criterion
// in issue #116. Catastrophic-class probes (`git`, `lab`, `rust`) had ≥90%
// substring-bridge noise pre-fix; the test asserts the top result for each
// is now reached via tier 1, not tier 2.
// ---------------------------------------------------------------------------

it('#116: catastrophic-class query — top result is tier-1 (word-bounded)', function () {
    foreach (['Git', 'lab', 'scala', 'iOS'] as $q) {
        $result = $this->service->search(['query' => $q, 'languages' => []]);

        expect($result['total'])->toBeGreaterThan(0);
        expect($result['rows'][0])->toHaveKey('fts_tier');
        expect((int) $result['rows'][0]['fts_tier'])->toBe(1);
    }
});

it('#116: #29 compound-substring wins survive via tier-2 fallthrough', function () {
    // `bote` and `kube` are the #29 German-compound wins: the trigram index
    // finds them INSIDE Postbote / Kubernetes, the word-bounded unicode61
    // index does not. The invariant under test is that the trigram-only slice
    // SURVIVES the rank-blend (the whole point of blending over routing,
    // #107 §6) — not that unicode61 returns exactly zero.
    //
    // An earlier revision hardcoded "unicode61 returns zero for these". That
    // held until the 2026-08-01 refresh, when `kube` picked up its first
    // word-bounded hit and the test failed on a corpus fact rather than on a
    // behaviour change. Derive the count instead.
    foreach (['bote', 'kube'] as $q) {
        $stmt = $this->pdo->prepare(
            'SELECT COUNT(*) FROM listings_fts_word WHERE listings_fts_word MATCH ?'
        );
        $stmt->execute(['"'.$q.'"']);
        $wordHits = (int) $stmt->fetchColumn();

        $result = $this->service->search(['query' => $q, 'languages' => []]);
        expect($result['total'])->toBeGreaterThan(0, "'{$q}' must return results");

        $tiers = array_map(
            static fn (array $row): int => (int) $row['fts_tier'],
            array_slice($result['rows'], 0, 20),
        );

        if ($wordHits === 0) {
            // No word-bounded match exists at all, so every row must be the
            // trigram fallthrough.
            expect(array_values(array_unique($tiers)))->toBe(
                [2],
                "'{$q}' has no unicode61 hits, so every row must be tier-2",
            );
        } else {
            // Some word-bounded matches exist; the substring slice must still
            // be reachable rather than being routed away. (toContain takes
            // extra args as further NEEDLES, not as a message — so assert the
            // count instead, which carries the same guarantee.)
            expect(count(array_filter($tiers, static fn (int $t): bool => $t === 2)))
                ->toBeGreaterThan(
                    0,
                    "'{$q}' must still surface its trigram-only slice alongside {$wordHits} unicode61 hit(s)",
                );
        }
    }
});

it('#116: synonym-bridging (postgres → PostgreSQL) survives via tier-2 fallthrough', function () {
    // The load-bearing case for "rank-blend, not routing" (#107 §6):
    // unicode61 finds literal word-bounded `postgres`/`Postgres` matches,
    // trigram additionally substring-bridges to `PostgreSQL`. Both must
    // surface; tier-1 fronts the literal matches, tier-2 carries the
    // PostgreSQL slice. A routing-only approach would drop the PostgreSQL
    // slice entirely whenever tier-1 has any hit at all.
    //
    // Page-1 with perPage:20 is correctly all-tier-1 (strict ordering),
    // so we ask for a larger slice to capture the tier-2 tail.
    $result = $this->service->search(['query' => 'postgres', 'languages' => []], perPage: 100);

    expect($result['total'])->toBeGreaterThan(0);
    $tiers = array_map(fn ($r) => (int) $r['fts_tier'], $result['rows']);
    expect(in_array(1, $tiers, true))->toBeTrue();  // at least one tier-1
    expect(in_array(2, $tiers, true))->toBeTrue();  // at least one tier-2
});

it('#116: strict tier ordering — no tier-2 row sits above a tier-1 row in any results page', function () {
    // The composite-scorer's TIER_1_BONUS (1000.0) is well above the
    // bounded composite ceiling (every other component is in [0,1] with
    // weights ≤ 3.0), so SearchService's existing usort produces strict
    // tier ordering for free. This test pins that invariant against the
    // worktree corpus — a regression would surface here.
    $result = $this->service->search(['query' => 'rust', 'languages' => []], perPage: 50);

    $seenTier2 = false;
    foreach ($result['rows'] as $row) {
        $tier = (int) $row['fts_tier'];
        if ($tier === 2) {
            $seenTier2 = true;
        } elseif ($tier === 1) {
            // tier-1 must NOT appear after any tier-2 has been seen
            expect($seenTier2)->toBeFalse();
        }
    }
});

it('returns empty rows page beyond total_pages', function () {
    $first = $this->service->search(['countries' => ['Germany']], perPage: 5);
    $beyond = $this->service->search([
        'countries' => ['Germany'],
    ], page: $first['total_pages'] + 10, perPage: 5);

    expect($beyond['rows'])->toBe([])
        ->and($beyond['total'])->toBe($first['total']);  // total is unchanged
});
