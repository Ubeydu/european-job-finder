<?php

use App\Imagine\Search\FilterState;

/**
 * Tests for the FilterState value object — the typed shape that
 * SmartDefaultsResolver produces and QueryBuilder / CompositeScorer /
 * HintsEngine consume.
 *
 * Coverage:
 *   - Default construction matches the "no candidate input yet" baseline.
 *   - Constructor overrides flow through to properties.
 *   - isExplicit() / explicitAxes() correctly report which axes were
 *     URL-set (vs filled by defaults).
 *   - toArray() round-trips every axis.
 */
it('has sensible defaults when constructed with no args', function () {
    $state = new FilterState;

    expect($state->query)->toBeNull()
        ->and($state->countries)->toBeNull()
        ->and($state->country_radius)->toBeNull()
        ->and($state->languages)->toBe(['en'])  // workshop-anecdote default per T07
        ->and($state->years_max)->toBeNull()
        ->and($state->roles_top_level)->toBeNull()
        ->and($state->tech_include)->toBeNull()
        ->and($state->tech_exclude)->toBeNull()
        ->and($state->seniority)->toBeNull()
        ->and($state->work_mode_buckets)->toBeNull()
        ->and($state->salary_min_cents)->toBeNull()
        ->and($state->salary_currency)->toBeNull()
        ->and($state->salary_period)->toBeNull()
        ->and($state->include_without_salary_data)->toBeTrue()  // T16 default-on
        ->and($state->equity_only)->toBeFalse()
        ->and($state->industries)->toBeNull()
        ->and($state->companies)->toBeNull()
        ->and($state->company_types)->toBeNull()
        ->and($state->imagine_top_choice_only)->toBeFalse()
        ->and($state->posted_after_unix_ts)->toBeNull()
        ->and($state->t19_apply_gate_open_only)->toBeFalse()
        ->and($state->t19_sponsoring_only)->toBeFalse()
        ->and($state->t19_relocation_provided_only)->toBeFalse()
        ->and($state->explicit)->toBe([]);
});

it('accepts constructor overrides', function () {
    $state = new FilterState(
        query: 'postgres',
        countries: ['Germany', 'France'],
        languages: ['en', 'de'],
        years_max: 5,
        roles_top_level: [1, 2],
        salary_min_cents: 50_000_00,
        salary_currency: 'EUR',
        salary_period: 'year',
        include_without_salary_data: false,
        equity_only: true,
        t19_sponsoring_only: true,
    );

    expect($state->query)->toBe('postgres')
        ->and($state->countries)->toBe(['Germany', 'France'])
        ->and($state->languages)->toBe(['en', 'de'])
        ->and($state->years_max)->toBe(5)
        ->and($state->roles_top_level)->toBe([1, 2])
        ->and($state->salary_min_cents)->toBe(50_000_00)
        ->and($state->salary_currency)->toBe('EUR')
        ->and($state->salary_period)->toBe('year')
        ->and($state->include_without_salary_data)->toBeFalse()
        ->and($state->equity_only)->toBeTrue()
        ->and($state->t19_sponsoring_only)->toBeTrue();
});

it('reports axes as explicit when so marked', function () {
    $state = new FilterState(
        languages: ['de'],
        years_max: 3,
        explicit: ['languages' => true, 'years_max' => true],
    );

    expect($state->isExplicit('languages'))->toBeTrue()
        ->and($state->isExplicit('years_max'))->toBeTrue()
        ->and($state->isExplicit('countries'))->toBeFalse()  // not in explicit map
        ->and($state->isExplicit('unknown_axis'))->toBeFalse();  // never errors
});

it('returns explicit axes in stable sorted order', function () {
    $state = new FilterState(
        explicit: [
            'years_max' => true,
            'countries' => true,
            'languages' => true,
        ],
    );

    expect($state->explicitAxes())->toBe(['countries', 'languages', 'years_max']);
});

it('returns an empty axis list when no axes are explicit', function () {
    $state = new FilterState;

    expect($state->explicitAxes())->toBe([]);
});

it('toArray includes every axis', function () {
    $state = new FilterState(
        query: 'python',
        languages: ['en'],
        years_max: 5,
        explicit: ['query' => true],
    );

    $arr = $state->toArray();

    // Spot-check structure, then assert axis cardinality.
    expect($arr)->toHaveKeys([
        'query', 'countries', 'country_radius', 'languages',
        'years_max', 'roles_top_level', 'tech_include', 'tech_exclude',
        'seniority', 'work_mode_buckets', 'salary_min_cents',
        'salary_currency', 'salary_period', 'include_without_salary_data',
        'equity_only', 'industries', 'companies', 'company_types',
        'imagine_top_choice_only', 'posted_after_unix_ts',
        't19_apply_gate_open_only', 't19_sponsoring_only',
        't19_relocation_provided_only',
    ])
        ->and($arr['query'])->toBe('python')
        ->and($arr['languages'])->toBe(['en'])
        ->and($arr['years_max'])->toBe(5)
        ->and(count($arr))->toBe(23);  // 23 axes locked in #59
});

it('with() replaces one axis and preserves every other axis + explicit map', function () {
    $original = new FilterState(
        query: 'python',
        countries: ['Germany', 'France'],
        country_radius: ['lat' => 52.52, 'lng' => 13.4, 'km' => 50],
        languages: ['en', 'de'],
        years_max: 5,
        equity_only: true,
        explicit: ['countries' => true, 'country_radius' => true],
    );

    $cleared = $original->with(['country_radius' => null]);

    // Changed axis.
    expect($cleared->country_radius)->toBeNull()
        // Every other axis untouched.
        ->and($cleared->query)->toBe('python')
        ->and($cleared->countries)->toBe(['Germany', 'France'])
        ->and($cleared->languages)->toBe(['en', 'de'])
        ->and($cleared->years_max)->toBe(5)
        ->and($cleared->equity_only)->toBeTrue()
        // Provenance carried over verbatim.
        ->and($cleared->explicit)->toBe(['countries' => true, 'country_radius' => true])
        // Original instance is unmutated (immutability).
        ->and($original->country_radius)->toBe(['lat' => 52.52, 'lng' => 13.4, 'km' => 50]);
});

it('with() replaces multiple axes at once', function () {
    $state = (new FilterState(languages: ['en']))->with([
        'languages' => ['fr', 'nl'],
        'years_max' => 3,
        'equity_only' => true,
    ]);

    expect($state->languages)->toBe(['fr', 'nl'])
        ->and($state->years_max)->toBe(3)
        ->and($state->equity_only)->toBeTrue();
});

it('with() can set an axis back to null', function () {
    $state = (new FilterState(years_max: 5))->with(['years_max' => null]);

    expect($state->years_max)->toBeNull();
});

it('with() and no changes returns an equivalent state', function () {
    $original = new FilterState(query: 'rust', countries: ['Spain'], explicit: ['query' => true]);
    $copy = $original->with([]);

    expect($copy->toArray())->toBe($original->toArray())
        ->and($copy->explicit)->toBe($original->explicit);
});

it('with() throws on an unknown axis key', function () {
    (new FilterState)->with(['not_an_axis' => 'x']);
})->throws(InvalidArgumentException::class, "unknown axis 'not_an_axis'");

it('with() rejects the explicit provenance key (not a value axis)', function () {
    (new FilterState)->with(['explicit' => ['query' => true]]);
})->throws(InvalidArgumentException::class, "unknown axis 'explicit'");

test('toArray() stays in sync with the FilterState constructor (with() drift-check)', function () {
    // with() builds the new instance from toArray(); if a new constructor
    // axis is added without a matching toArray() key, with() would silently
    // drop it. Mirror FilterStateCodec's AXIS_NAMES reflection drift-check
    // so that mistake fails loudly here instead of as wrong sidebar counts.
    $constructorProps = array_map(
        fn (ReflectionProperty $p) => $p->getName(),
        (new ReflectionClass(FilterState::class))->getProperties()
    );
    // `explicit` is provenance metadata, not a value axis — toArray() omits
    // it by design and with() preserves it separately.
    $axisProps = array_values(array_filter($constructorProps, fn ($p) => $p !== 'explicit'));

    expect(array_keys((new FilterState)->toArray()))->toEqualCanonicalizing($axisProps);
});
