<?php

use Inertia\Testing\AssertableInertia;

/*
 * FE-6 (#63) results-page render contract: snapshot prop, counterfactual
 * hints prop, pagination state preservation, and the zero-results
 * contract that drives the EmptyState branch.
 *
 * NOTE: Feature tests run under RefreshDatabase (empty corpus), so
 * data-dependent behavior (the `cluster` sub-object shape, real result
 * rows) is verified in tests/Unit/Search/ClusterMemberLoaderLiveCorpusTest
 * — which opens the real sqlite corpus directly. Visual checks belong to
 * /atelier-preview + the human eyeball pass.
 */

function fe6Filter(array $payload): string
{
    $json = (string) json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

    return rtrim(strtr(base64_encode($json), '+/', '-_'), '=');
}

test('the results page exposes the snapshot anchor for the T17 ribbon', function () {
    $this->get('/')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->has('snapshotMeta.anchor_unix_ts')
            ->has('counterfactualHints')
        );
});

test('pagination preserves the filter state across pages', function () {
    $filter = fe6Filter(['countries' => ['Germany']]);

    $this->get('/?filter='.$filter.'&page=2')
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('filterStateRaw.countries', ['Germany'])
            ->where('pagination.page', 2)
        );
});

test('an over-constrained filter yields zero results (drives the EmptyState branch)', function () {
    // Finland has no EN internships → 0 rows. counterfactualHints still
    // computed so EmptyState can surface them.
    $filter = fe6Filter(['countries' => ['Finland'], 'seniority' => ['internship']]);

    $this->get('/?filter='.$filter)
        ->assertOk()
        ->assertInertia(fn (AssertableInertia $page) => $page
            ->component('Results', false)
            ->where('total', 0)
            ->where('results', [])
            ->has('counterfactualHints')
        );
});
