<?php

use Inertia\Testing\AssertableInertia;

/*
 * Smoke tests for the FE-5 Results page. Guards against the / route
 * losing its Inertia binding or the Results page disappearing during
 * future refactors. Visual checks belong to /atelier-preview and the
 * human-eyeball pass against web/public/atelier.html.
 */

test('GET / returns the Results Inertia page', function () {
    $response = $this->get('/');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->component('Results', false)
        ->has('filterState')
        ->has('results')
        ->has('total')
        ->has('pagination.page')
        ->has('snapshotMeta')
    );
});

test('the route is reachable by name home', function () {
    $this->get(route('home'))->assertOk();
});

test('GET / decodes a ?q= param into the q prop', function () {
    $response = $this->get('/?q=postbote');

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->component('Results', false)
        ->where('q', 'postbote')
    );
});
