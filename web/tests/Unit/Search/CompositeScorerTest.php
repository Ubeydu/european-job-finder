<?php

use App\Imagine\Search\CompositeScorer;
use App\Imagine\Search\FilterState;

/**
 * Pure-unit tests for CompositeScorer. Synthetic rows; no DB.
 *
 * Reference weight set used across most tests (mirrors what
 * config/imagine_defaults.php ships with). Real config is exercised by
 * the live-corpus integration in Inc 5.
 */
function refWeights(): array
{
    return [
        'freetext' => 0.5,
        'recency' => 0.4,
        'description_quality' => 0.3,
        'cluster_canonical_bonus' => 0.1,
        'role_match' => 0.3,
        'language_match' => 0.2,
        'tech_stack_match' => 0.2,
        'sponsorship_signal' => 0.2,
    ];
}

function refAnchor(): int
{
    return 1_700_000_000;
}

function refScorer(): CompositeScorer
{
    return new CompositeScorer(weights: refWeights(), recencyAnchorUnixTs: refAnchor());
}

function synthRow(array $overrides = []): array
{
    return array_merge([
        'id' => 1,
        'title' => 'Backend Engineer',
        'description_last_updated_at' => refAnchor(),  // brand-new at anchor → recency raw=1.0
        'description_text' => str_repeat('x', 600),  // length 600 → quality=1.0
        'is_canonical' => 1,
        'is_polluted' => 0,
        'is_deleted' => 0,
        'role_top_level' => 1,
        'role_confidence' => 'high',
        'sponsorship' => null,
    ], $overrides);
}

it('omits freetext component when no query is set', function () {
    $state = new FilterState;  // no query
    $scored = refScorer()->scoreRow(synthRow(), $state);

    expect($scored['score_breakdown'])->not->toHaveKey('freetext');
});

it('includes freetext component when query is set, normalized to [0,1)', function () {
    $state = new FilterState(query: 'postgres');
    // SQLite FTS5 BM25 is negative; -10 maps to 1 - 1/(1+10) = 10/11 ≈ 0.909
    // (more-negative raw = stronger match = higher normalized).
    $row = synthRow(['fts_score' => -10.0]);
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown'])->toHaveKey('freetext');
    expect($scored['score_breakdown']['freetext']['raw'])
        ->toEqualWithDelta(1.0 - 1.0 / 11.0, 0.0001);
    expect($scored['score_breakdown']['freetext']['weighted'])
        ->toEqualWithDelta(0.5 * (1.0 - 1.0 / 11.0), 0.0001);
});

it('freetext: stronger BM25 (more-negative raw) produces a higher normalized score', function () {
    $state = new FilterState(query: 'postgres');

    $strong = refScorer()->scoreRow(synthRow(['fts_score' => -15.0]), $state)['score_breakdown']['freetext']['raw'];
    $weak = refScorer()->scoreRow(synthRow(['fts_score' => -2.0]), $state)['score_breakdown']['freetext']['raw'];

    expect($strong)->toBeGreaterThan($weak);
});

// ---------------------------------------------------------------------------
// Tier-1 bonus (#116) — unicode61 (word-bounded) hits ALWAYS outrank
// trigram-only (substring-bridge) hits, regardless of bm25 strength.
// Bonus is large enough (1000.0) to swamp every other weighted component
// (all bounded in [0,1] with weights ≤ 3.0), so the existing
// usort-by-composite-score in SearchService::search() produces strict
// tier ordering without changing the sort code path.
// ---------------------------------------------------------------------------

it('freetext: tier-1 (unicode61, word-bounded) gets a large bonus on top of normalized BM25', function () {
    $state = new FilterState(query: 'rust');
    $row = synthRow(['fts_score' => -10.0, 'fts_tier' => 1]);
    $scored = refScorer()->scoreRow($row, $state);

    // Tier-2 baseline for the same BM25 is 1 - 1/11 ≈ 0.909.
    // Tier-1 adds the +1000.0 bonus on top, so raw ≈ 1000.909.
    expect($scored['score_breakdown']['freetext']['raw'])
        ->toBeGreaterThan(1000.0)
        ->toEqualWithDelta(1000.0 + (1.0 - 1.0 / 11.0), 0.0001);
});

it('freetext: tier-2 (trigram-only) gets no bonus', function () {
    $state = new FilterState(query: 'rust');
    $row = synthRow(['fts_score' => -10.0, 'fts_tier' => 2]);
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['freetext']['raw'])
        ->toEqualWithDelta(1.0 - 1.0 / 11.0, 0.0001);
});

it('freetext: absent fts_tier defaults to tier-2 (no bonus) for test-built rows', function () {
    // Backward-compat: pre-#116 tests build rows without fts_tier. They
    // should keep their normalized-BM25-only behavior, not silently get
    // the tier-1 bonus.
    $state = new FilterState(query: 'rust');
    $row = synthRow(['fts_score' => -10.0]);  // no fts_tier key
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['freetext']['raw'])
        ->toBeLessThan(1.0);
});

it('freetext: tier-1 always outranks tier-2 even with much weaker BM25', function () {
    // Strict tier ordering invariant — a tier-1 row with a tiny BM25
    // signal (|bm25|=0.1, normalized ≈ 0.091) still beats a tier-2 row
    // with a huge BM25 (|bm25|=100, normalized ≈ 0.990) at the composite
    // score level. This is what makes the existing usort produce strict
    // tier ordering without any sort-code changes.
    $state = new FilterState(query: 'rust');
    $tier1Weak = refScorer()->scoreRow(synthRow(['fts_score' => -0.1, 'fts_tier' => 1]), $state)['score'];
    $tier2Strong = refScorer()->scoreRow(synthRow(['fts_score' => -100.0, 'fts_tier' => 2]), $state)['score'];

    expect($tier1Weak)->toBeGreaterThan($tier2Strong);
});

it('recency raw = 1.0 when row is at anchor', function () {
    $state = new FilterState;
    $scored = refScorer()->scoreRow(synthRow(['description_last_updated_at' => refAnchor()]), $state);

    expect($scored['score_breakdown']['recency']['raw'])->toEqualWithDelta(1.0, 0.0001);
});

it('recency decays exponentially', function () {
    $state = new FilterState;
    $oneWindow = refAnchor() - (30 * 86_400);
    $twoWindows = refAnchor() - (60 * 86_400);

    $oneWindowScore = refScorer()->scoreRow(synthRow(['description_last_updated_at' => $oneWindow]), $state)['score_breakdown']['recency']['raw'];
    $twoWindowScore = refScorer()->scoreRow(synthRow(['description_last_updated_at' => $twoWindows]), $state)['score_breakdown']['recency']['raw'];

    expect($oneWindowScore)->toEqualWithDelta(exp(-1.0), 0.0001);   // 1 window → e^-1 ≈ 0.368
    expect($twoWindowScore)->toEqualWithDelta(exp(-2.0), 0.0001);   // 2 windows → e^-2 ≈ 0.135
});

it('recency falls back to created_at when description_last_updated_at is missing', function () {
    $state = new FilterState;
    $row = synthRow();
    unset($row['description_last_updated_at']);
    $row['created_at'] = refAnchor();

    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['recency']['raw'])->toEqualWithDelta(1.0, 0.0001);
});

it('description_quality = 1.0 for >=500 chars', function () {
    $state = new FilterState;
    $row = synthRow(['description_text' => str_repeat('a', 500)]);
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['description_quality']['raw'])->toBe(1.0);
});

it('description_quality = 0.0 for thin descriptions', function () {
    $state = new FilterState;
    $row = synthRow(['description_text' => 'too short']);
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['description_quality']['raw'])->toBe(0.0);
    expect($scored['score_breakdown']['description_quality']['note'])->toContain('thin description');
});

it('description_quality = 0.0 for empty rendered text (the 39-record edge case)', function () {
    $state = new FilterState;
    // has_description=True records that render to 0 chars — per
    // findings.md §3 + data_claims_audit check 7.
    $row = synthRow(['description_text' => '']);
    $scored = refScorer()->scoreRow($row, $state);

    expect($scored['score_breakdown']['description_quality']['raw'])->toBe(0.0);
});

it('cluster_canonical_bonus = 1.0 when row is canonical', function () {
    $state = new FilterState;
    $scored = refScorer()->scoreRow(synthRow(['is_canonical' => 1]), $state);

    expect($scored['score_breakdown']['cluster_canonical_bonus']['raw'])->toBe(1.0);
});

it('role_match returns uniform 1.0 when no role filter is set (locked Q1)', function () {
    $state = new FilterState;  // no roles_top_level
    $highConf = refScorer()->scoreRow(synthRow(['role_confidence' => 'high']), $state);
    $lowConf = refScorer()->scoreRow(synthRow(['role_confidence' => 'low']), $state);
    $noConf = refScorer()->scoreRow(synthRow(['role_confidence' => null]), $state);

    expect($highConf['score_breakdown']['role_match']['raw'])->toBe(1.0);
    expect($lowConf['score_breakdown']['role_match']['raw'])->toBe(1.0);
    expect($noConf['score_breakdown']['role_match']['raw'])->toBe(1.0);
});

it('role_match grades by confidence when role filter is set', function () {
    $state = new FilterState(roles_top_level: [1, 2]);

    $highConf = refScorer()->scoreRow(synthRow(['role_confidence' => 'high']), $state);
    $lowConf = refScorer()->scoreRow(synthRow(['role_confidence' => 'low']), $state);
    $noConf = refScorer()->scoreRow(synthRow(['role_confidence' => null]), $state);

    expect($highConf['score_breakdown']['role_match']['raw'])->toBe(1.0);
    expect($lowConf['score_breakdown']['role_match']['raw'])->toBe(0.6);
    expect($noConf['score_breakdown']['role_match']['raw'])->toBe(0.3);
});

it('language_match returns uniform 1.0 in V1', function () {
    $state = new FilterState(languages: ['en', 'de'], tech_include: ['Laravel']);
    $scored = refScorer()->scoreRow(synthRow(), $state);

    expect($scored['score_breakdown']['language_match']['raw'])->toBe(1.0);
});

it('tech_stack_match returns uniform 1.0 when no include filter is set (#121)', function () {
    $state = new FilterState(languages: ['en']);  // no tech_include
    $scored = refScorer()->scoreRow(synthRow(), $state);

    expect($scored['score_breakdown']['tech_stack_match']['raw'])->toBe(1.0);
});

it('tech_stack_match grades by match strength when an include filter is set (#121)', function () {
    $state = new FilterState(tech_include: ['Java']);

    $directReq = refScorer()->scoreRow(synthRow(['tech_match_strength' => 'direct_required']), $state);
    $directNice = refScorer()->scoreRow(synthRow(['tech_match_strength' => 'direct_nice']), $state);
    $sisterReq = refScorer()->scoreRow(synthRow(['tech_match_strength' => 'sister_required']), $state);
    $sisterNice = refScorer()->scoreRow(synthRow(['tech_match_strength' => 'sister_nice']), $state);

    expect($directReq['score_breakdown']['tech_stack_match']['raw'])->toBe(1.0);
    expect($directNice['score_breakdown']['tech_stack_match']['raw'])->toBe(0.7);
    expect($sisterReq['score_breakdown']['tech_stack_match']['raw'])->toBe(0.5);
    expect($sisterNice['score_breakdown']['tech_stack_match']['raw'])->toBe(0.3);

    // Strict ordering: a typed-term-required match scores strictly above a
    // sister-nice one — the whole point of #121's grading.
    expect($directReq['score'])->toBeGreaterThan($sisterNice['score']);
});

it('sponsorship_signal maps each enum value', function () {
    $state = new FilterState;
    // Keyed pairs (value, expected) — can't use ['null' => ...] map because
    // PHP coerces null array keys to ''.
    $cases = [
        ['sponsoring_stated', 1.0],
        ['no_sponsorship_stated', 0.0],
        ['none_stated', 0.5],
        [null, 0.5],  // empty-state-graceful: NULL is neutral
    ];

    foreach ($cases as [$value, $expected]) {
        $scored = refScorer()->scoreRow(synthRow(['sponsorship' => $value]), $state);
        $valueLabel = $value ?? 'NULL';
        expect($scored['score_breakdown']['sponsorship_signal']['raw'])
            ->toBe($expected, "sponsorship={$valueLabel}");
    }
});

it('final score is the weighted sum of component contributions', function () {
    $state = new FilterState;
    // Row: fresh, full description, canonical, no role filter, no sponsorship.
    // Components without freetext: recency=1.0, dq=1.0, canonical=1.0,
    // role=1.0, language=1.0, tech=1.0, sponsorship=0.5.
    // Weights: 0.4 + 0.3 + 0.1 + 0.3 + 0.2 + 0.2 + 0.2*0.5
    //        = 0.4 + 0.3 + 0.1 + 0.3 + 0.2 + 0.2 + 0.1 = 1.6
    $scored = refScorer()->scoreRow(synthRow(), $state);

    expect($scored['score'])->toEqualWithDelta(1.6, 0.0001);
});

it('annotates a list of rows and preserves original columns', function () {
    $state = new FilterState;
    $rows = [
        synthRow(['id' => 1, 'title' => 'Job A']),
        synthRow(['id' => 2, 'title' => 'Job B', 'sponsorship' => 'sponsoring_stated']),
    ];

    $scored = refScorer()->score($rows, $state);

    expect(count($scored))->toBe(2);
    expect($scored[0]['id'])->toBe(1);
    expect($scored[0]['title'])->toBe('Job A');
    expect($scored[0])->toHaveKey('score');
    expect($scored[0])->toHaveKey('score_breakdown');
    // Row 2 has explicit sponsoring, so its sponsorship component is higher.
    expect($scored[1]['score'])->toBeGreaterThan($scored[0]['score']);
});

it('skipped components produce zero contribution (missing weight key)', function () {
    // Weights with no language_match key — component fires but weight defaults to 0
    $scorer = new CompositeScorer(
        weights: ['recency' => 1.0],
        recencyAnchorUnixTs: refAnchor(),
    );
    $state = new FilterState;
    $scored = $scorer->scoreRow(synthRow(), $state);

    // Recency alone contributes; everything else has weight 0
    expect($scored['score'])->toEqualWithDelta(1.0, 0.0001);
    expect($scored['score_breakdown']['language_match']['weighted'])->toBe(0.0);  // 1.0 raw × 0 weight
});
