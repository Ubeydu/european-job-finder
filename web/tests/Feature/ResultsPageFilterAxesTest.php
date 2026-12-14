<?php

use Inertia\Testing\AssertableInertia;

/*
 * FE-5 acceptance-criterion coverage: "Pest Feature tests cover at least
 * one axis-per-shape (single-value, multi-value, numeric, range, typeahead,
 * free-text)". For each shape we build a `?filter=<base64>` URL (matching
 * App\Imagine\Search\FilterStateCodec), hit `/`, and assert the value
 * round-trips into both `filterStateRaw` (the URL-explicit partial the
 * sidebar reads) and `filterState` (the resolved state the controls show).
 *
 * The codec's permissive contract (silently drop unknown axes / wrong
 * shapes) is already covered in FilterStateCodecTest. This file checks
 * the Inertia render pipeline + Vue prop pass-through.
 */

function encodeFilter(array $payload): string
{
    $json = (string) json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

    return rtrim(strtr(base64_encode($json), '+/', '-_'), '=');
}

test('axisOptions are sent on every render', function () {
    $this->get('/')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->has('axisOptions.seniority', 8) // 8 seniority levels
            ->has('axisOptions.work_mode_buckets', 2)
            ->has('axisOptions.roles_top_level', 22)
            ->has('axisOptions.languages', 19)
            ->has('axisOptions.tech_terms') // count varies; just verify present
            ->has('axisOptions.tech_relationships.Java') // #113 ecosystem map present
            ->has('axisOptions.tech_relationships.PHP')
            ->where('axisOptions.t19_available', false) // null pre-#57
        );
});

test('multi-value list<string> shape — languages round-trips', function () {
    $filter = encodeFilter(['languages' => ['en', 'de']]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.languages', ['en', 'de'])
            ->where('filterState.languages', ['en', 'de'])
        );
});

test('multi-value list<int> shape — roles_top_level round-trips', function () {
    $filter = encodeFilter(['roles_top_level' => [1, 4]]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.roles_top_level', [1, 4])
            ->where('filterState.roles_top_level', [1, 4])
        );
});

test('numeric int shape — years_max round-trips', function () {
    $filter = encodeFilter(['years_max' => 5]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.years_max', 5)
            ->where('filterState.years_max', 5)
        );
});

test('single-value string shape — salary_currency round-trips', function () {
    $filter = encodeFilter([
        'salary_min_cents' => 5000000,
        'salary_currency' => 'EUR',
        'salary_period' => 'year',
    ]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.salary_min_cents', 5000000)
            ->where('filterStateRaw.salary_currency', 'EUR')
            ->where('filterStateRaw.salary_period', 'year')
        );
});

test('boolean shape — t19_sponsoring_only round-trips', function () {
    $filter = encodeFilter(['t19_sponsoring_only' => true]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.t19_sponsoring_only', true)
            ->where('filterState.t19_sponsoring_only', true)
        );
});

test('typeahead / nested object shape — country_radius round-trips', function () {
    $filter = encodeFilter([
        'country_radius' => ['lat' => 52.52, 'lng' => 13.405, 'km' => 50],
    ]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.country_radius.lat', 52.52)
            ->where('filterStateRaw.country_radius.lng', 13.405)
            ->where('filterStateRaw.country_radius.km', 50)
        );
});

test('free-text shape — ?q= round-trips', function () {
    $this->get('/?q=postbote')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('q', 'postbote')
            ->where('filterStateRaw.query', 'postbote')
        );
});

test('multi-axis composition — multiple shapes co-exist in one URL', function () {
    $filter = encodeFilter([
        'languages' => ['en'],
        'seniority' => ['senior'],
        'years_max' => 7,
        't19_relocation_provided_only' => true,
    ]);

    $this->get('/?filter='.$filter.'&q=engineer')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('q', 'engineer')
            ->where('filterStateRaw.languages', ['en'])
            ->where('filterStateRaw.seniority', ['senior'])
            ->where('filterStateRaw.years_max', 7)
            ->where('filterStateRaw.t19_relocation_provided_only', true)
            ->where('filterStateRaw.query', 'engineer')
        );
});

test('malformed ?filter= is silently dropped and the page still renders', function () {
    $this->get('/?filter=not-base64-at-all%21%21')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
        );
});
