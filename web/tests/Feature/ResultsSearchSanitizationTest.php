<?php

use Inertia\Testing\AssertableInertia;

/*
 * Regression: a free-text ?q= containing FTS5 metacharacters used to
 * crash the results page with a 500 (PDOException — fts5 syntax error /
 * "no such column"). Surfaced verifying FE-6 (#63); fixed by
 * FtsQuerySanitizer. The page must now render normally.
 */

test('a pasted URL in ?q= no longer 500s (issue 1)', function () {
    $this->get('/?q='.urlencode('http://127.0.0.1:8000/?filter=eyJhIjoxfQ'))
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page->component('Results', false));
});

test('a title with parentheses/slashes/dashes in ?q= no longer 500s (issue 2)', function () {
    $this->get('/?q='.urlencode('Senior Full Stack Engineer (f/m/d) - Node'))
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('q', 'Senior Full Stack Engineer (f/m/d) - Node')
        );
});

test('a pure-punctuation ?q= renders the empty state, not a crash', function () {
    $this->get('/?q='.urlencode('////'))
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('total', 0)
        );
});
