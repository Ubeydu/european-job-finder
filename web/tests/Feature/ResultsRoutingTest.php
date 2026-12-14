<?php

use App\Imagine\Search\FilterStateCodec;
use Inertia\Testing\AssertableInertia;

test('GET / returns the Results page with the canonical Inertia shape', function () {
    $response = $this->get('/');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->component('Results', false)
        ->has('filterState')
        ->has('filterStateRaw')
        ->has('results')
        ->has('total')
        ->has('pagination', fn (AssertableInertia $p) => $p
            ->has('page')
            ->has('per_page')
            ->has('total_pages')
        )
        ->has('counterfactualHints')
        ->has('snapshotMeta', fn (AssertableInertia $s) => $s
            ->has('anchor_unix_ts')
        )
    );
});

test('URL → state → query → results pipeline (the acceptance round-trip)', function () {
    $codec = new FilterStateCodec;
    $partial = [
        'countries' => ['Germany'],
        'languages' => ['en', 'de'],
        'seniority' => ['senior'],
    ];
    $params = $codec->encode($partial, 'developer');

    $response = $this->get('/?'.http_build_query($params));

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->component('Results', false)
        // filterStateRaw reflects what came in from URL (pre-defaults).
        ->where('filterStateRaw.countries', ['Germany'])
        ->where('filterStateRaw.languages', ['en', 'de'])
        ->where('filterStateRaw.seniority', ['senior'])
        ->where('filterStateRaw.query', 'developer')
        // filterState is the defaults-resolved view.
        ->where('filterState.countries', ['Germany'])
        ->where('filterState.languages', ['en', 'de'])
        ->where('filterState.query', 'developer')
        // q is split out so the active-chips row can render it independently.
        ->where('q', 'developer')
    );
});

test('?q= alone (no ?filter=) still reaches the query layer as the query axis', function () {
    $response = $this->get('/?q=kubernetes');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('q', 'kubernetes')
        ->where('filterStateRaw.query', 'kubernetes')
        ->where('filterState.query', 'kubernetes')
    );
});

test('absent filter URL falls through to config defaults', function () {
    $response = $this->get('/');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('filterStateRaw', [])
        // imagine_defaults.default_filters.languages = ['en'] — defaults apply.
        ->where('filterState.languages', ['en'])
    );
});

test('malformed ?filter= does not 500 — defaults take over', function () {
    $response = $this->get('/?filter=not-base64-!!!');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('filterStateRaw', [])
        ->where('filterState.languages', ['en'])
    );
});

test('pagination params are honored', function () {
    $response = $this->get('/?page=3&per_page=5');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('pagination.page', 3)
        ->where('pagination.per_page', 5)
    );
});

test('controllers do not touch session for filter persistence', function () {
    foreach (['ResultsController', 'JobController'] as $file) {
        $src = file_get_contents(app_path("Http/Controllers/{$file}.php"));
        expect($src)
            ->not->toMatch('/session\s*\(/i')
            ->not->toContain('Session::')
            ->not->toContain('Cookie::');
    }
});
