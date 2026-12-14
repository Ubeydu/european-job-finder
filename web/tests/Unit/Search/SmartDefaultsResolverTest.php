<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\SmartDefaultsResolver;

/**
 * Tests for SmartDefaultsResolver — the pure function that merges URL
 * partial state with config-level defaults into a FilterState.
 *
 * The resolver is intentionally test-friendly: defaults are passed by
 * constructor (not pulled from Laravel container), so each test
 * specifies exactly the default surface under test.
 */

it('returns built-in FilterState defaults when empty defaults + empty URL', function () {
    $resolver = new SmartDefaultsResolver([]);
    $state = $resolver->resolve([]);

    expect($state->languages)->toBe(['en'])  // FilterState constructor fallback
        ->and($state->countries)->toBeNull()
        ->and($state->explicit)->toBe([]);
});

it('applies config defaults for known axes', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en', 'de'],
        'imagine_top_choice_only' => true,
        'equity_only' => false,  // explicit false is fine
    ]);

    $state = $resolver->resolve([]);

    expect($state->languages)->toBe(['en', 'de'])
        ->and($state->imagine_top_choice_only)->toBeTrue()
        ->and($state->equity_only)->toBeFalse()
        ->and($state->explicit)->toBe([]);  // none came from URL
});

it('skips null config defaults', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en'],
        'countries' => null,  // should not override constructor default (also null)
        'years_max' => null,
    ]);

    $state = $resolver->resolve([]);

    expect($state->languages)->toBe(['en'])
        ->and($state->countries)->toBeNull()
        ->and($state->years_max)->toBeNull();
});

it('silently ignores unknown config keys', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en'],
        'tech_stack' => ['Python', 'Vue'],  // historical name — not a FilterState axis
        'industry' => 'Tech',                // historical singular name
        'salary' => 100_000_00,              // historical name
        'work_mode' => 'remote',             // historical name
    ]);

    $state = $resolver->resolve([]);

    expect($state->languages)->toBe(['en'])
        ->and($state->tech_include)->toBeNull()      // unknown key NOT mapped
        ->and($state->industries)->toBeNull()
        ->and($state->salary_min_cents)->toBeNull()
        ->and($state->work_mode_buckets)->toBeNull();
});

it('URL state overrides config defaults', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en'],  // default
    ]);

    $state = $resolver->resolve([
        'languages' => ['de'],  // URL wins
    ]);

    expect($state->languages)->toBe(['de'])
        ->and($state->isExplicit('languages'))->toBeTrue();
});

it('URL-only axes flow through and are marked explicit', function () {
    $resolver = new SmartDefaultsResolver([]);

    $state = $resolver->resolve([
        'query' => 'python',
        'countries' => ['Germany'],
        'years_max' => 5,
    ]);

    expect($state->query)->toBe('python')
        ->and($state->countries)->toBe(['Germany'])
        ->and($state->years_max)->toBe(5)
        ->and($state->isExplicit('query'))->toBeTrue()
        ->and($state->isExplicit('countries'))->toBeTrue()
        ->and($state->isExplicit('years_max'))->toBeTrue()
        ->and($state->isExplicit('languages'))->toBeFalse();  // built-in default, not URL
});

it('config-level defaults are NOT marked explicit', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en', 'de'],
        'imagine_top_choice_only' => true,
    ]);

    $state = $resolver->resolve([]);

    // Even though these axes have non-default values, they came from config,
    // not URL — so HintsEngine won't probe them.
    expect($state->isExplicit('languages'))->toBeFalse()
        ->and($state->isExplicit('imagine_top_choice_only'))->toBeFalse()
        ->and($state->explicitAxes())->toBe([]);
});

it('silently ignores unknown URL keys', function () {
    $resolver = new SmartDefaultsResolver([]);

    $state = $resolver->resolve([
        'query' => 'postgres',
        'foo' => 'bar',
        'malicious_field' => ['drop', 'tables'],
    ]);

    expect($state->query)->toBe('postgres')
        ->and($state->isExplicit('foo'))->toBeFalse()
        ->and($state->isExplicit('malicious_field'))->toBeFalse();
});

it('builds a FilterState across the full surface area', function () {
    $resolver = new SmartDefaultsResolver([
        'languages' => ['en'],
        'imagine_top_choice_only' => false,
    ]);

    $state = $resolver->resolve([
        'query' => 'python backend',
        'countries' => ['Germany'],
        'languages' => ['en', 'de'],
        'years_max' => 5,
        'roles_top_level' => [1, 2],
        'tech_include' => ['Laravel', 'Vue'],
        'tech_exclude' => ['Java'],
        'seniority' => ['mid_senior', 'senior'],
        'work_mode_buckets' => ['remote'],
        'salary_min_cents' => 50_000_00,
        'salary_currency' => 'EUR',
        'salary_period' => 'year',
        'include_without_salary_data' => true,
        'equity_only' => false,
        'industries' => ['Software Development'],
        'companies' => [123, 456],
        'company_types' => ['Start & Scale-Ups'],
        'imagine_top_choice_only' => true,
        'posted_after_unix_ts' => 1_700_000_000,
        't19_apply_gate_open_only' => true,
        't19_sponsoring_only' => true,
        't19_relocation_provided_only' => false,
    ]);

    expect($state)->toBeInstanceOf(FilterState::class)
        ->and($state->query)->toBe('python backend')
        ->and($state->countries)->toBe(['Germany'])
        ->and($state->languages)->toBe(['en', 'de'])
        ->and($state->years_max)->toBe(5)
        ->and($state->roles_top_level)->toBe([1, 2])
        ->and($state->tech_include)->toBe(['Laravel', 'Vue'])
        ->and($state->tech_exclude)->toBe(['Java'])
        ->and($state->seniority)->toBe(['mid_senior', 'senior'])
        ->and($state->work_mode_buckets)->toBe(['remote'])
        ->and($state->salary_min_cents)->toBe(50_000_00)
        ->and($state->equity_only)->toBeFalse()
        ->and($state->industries)->toBe(['Software Development'])
        ->and($state->companies)->toBe([123, 456])
        ->and($state->company_types)->toBe(['Start & Scale-Ups'])
        ->and($state->imagine_top_choice_only)->toBeTrue()
        ->and($state->posted_after_unix_ts)->toBe(1_700_000_000)
        ->and($state->t19_apply_gate_open_only)->toBeTrue()
        ->and($state->t19_sponsoring_only)->toBeTrue()
        ->and($state->t19_relocation_provided_only)->toBeFalse()
        ->and(count($state->explicitAxes()))->toBe(22);  // all URL-set axes
});
