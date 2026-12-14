<?php

use Illuminate\Support\Facades\DB;
use Inertia\Testing\AssertableInertia;

beforeEach(function () {
    DB::table('organizations')->insert([
        'id' => 1001,
        'slug' => 'acme',
        'name' => 'Acme GmbH',
        'logo_url' => null,
        'head_count' => 250,
        'stage' => 'other',
    ]);
});

function seedListing(array $overrides = []): int
{
    $defaults = [
        'id' => 5000001,
        'organization_id' => 1001,
        'title' => 'Senior Backend Engineer',
        'description_text' => 'Lorem ipsum',
        'description_html' => '<p>Lorem ipsum</p>',
        'url' => 'https://example.com/apply/1',
        'created_at' => 1714521600,
        'has_description' => 1,
        'seniority' => 'senior',
        'work_mode' => 'on_site',
        'skills' => json_encode(['Python', 'AWS']),
        'job_functions' => json_encode([['id' => 1, 'name' => 'Software Engineering']]),
        'is_canonical' => 1,
        'cluster_size' => 1,
        'is_polluted' => 0,
        'is_deleted' => 0,
    ];
    $row = array_merge($defaults, $overrides);
    DB::table('listings')->insert($row);

    return (int) $row['id'];
}

test('GET /jobs/{id} returns the JobDetail page with listing + organization', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertOk();
    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->component('JobDetail', false)
        ->where('job.id', $id)
        ->where('job.title', 'Senior Backend Engineer')
        ->where('job.seniority', 'senior')
        // Phase 9 axes are null today (empty-state-graceful per decision C).
        ->where('job.apply_gate', null)
        ->where('job.sponsorship', null)
        ->where('job.relocation', null)
        ->where('job.ats_gate_suspected', null)
        ->where('organization.id', 1001)
        ->where('organization.name', 'Acme GmbH')
    );
});

test('Phase 9 columns reach the Vue page with the correct types (issue #110)', function () {
    // SQLite stores booleans as INTEGER 0/1; PHP reads them as int; without
    // explicit coercion in shapeJob() they would reach Vue as JS numbers and
    // the template's `ats_gate_suspected === true` strict check (JobDetail.vue)
    // would silently fail. The string-typed axes pass through unchanged, but
    // are asserted here too so the empty-state-graceful contract from FE-1
    // (decision C) stays pinned end-to-end.
    $id = seedListing([
        'id' => 5000099,
        'apply_gate' => 'none_stated',
        'sponsorship' => 'sponsoring_stated',
        'relocation' => 'provided',
        'ats_gate_suspected' => 1, // SQLite storage shape
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('job.apply_gate', 'none_stated')
        ->where('job.sponsorship', 'sponsoring_stated')
        ->where('job.relocation', 'provided')
        // Strict identity check: must be PHP bool, NOT int 1. The Vue gate
        // `ats_gate_suspected === true` depends on this exact shape.
        ->where('job.ats_gate_suspected', true)
    );
});

test('JSON columns on the listing are decoded server-side', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('job.skills', ['Python', 'AWS'])
        ->where('job.job_functions', [['id' => 1, 'name' => 'Software Engineering']])
    );
});

test('GET /jobs/{id} 404s for unknown ids', function () {
    $this->get('/jobs/9999999')->assertNotFound();
});

test('GET /jobs/{id} 404s for tombstoned (is_deleted=1) listings', function () {
    $id = seedListing(['id' => 5000002, 'is_deleted' => 1]);

    $this->get("/jobs/{$id}")->assertNotFound();
});

test('non-numeric ids 404 via the route constraint', function () {
    $this->get('/jobs/not-a-number')->assertNotFound();
});

test('primaryLocation + multi-country count come from LocationPicker (T18 priority)', function () {
    $id = seedListing();
    DB::table('locations')->insert([
        ['listing_id' => $id, 'name' => 'Germany', 'country' => 'Germany', 'area_type' => 'country', 'is_searchable' => 1],
        ['listing_id' => $id, 'name' => 'Berlin, Germany', 'country' => 'Germany', 'area_type' => 'locality', 'is_searchable' => 1],
        ['listing_id' => $id, 'name' => 'Lampertheim, France', 'country' => 'France', 'area_type' => 'locality', 'is_searchable' => 1],
        // Non-searchable rows must be ignored (mirrors the QueryBuilder WHERE clause).
        ['listing_id' => $id, 'name' => 'Europe', 'country' => null, 'area_type' => 'continent', 'is_searchable' => 0],
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('primaryLocation', 'Berlin, Germany')
        ->where('searchableCountryCount', 2)
        ->where('searchableCountries', 'France,Germany')
    );
});

test('primaryLocation is null when no searchable locations exist', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('primaryLocation', null)
        ->where('searchableCountryCount', 0)
        ->where('searchableCountries', null)
    );
});

test('backUrl preserves a same-origin / Referer including ?q= and ?filter=', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}", [
        'Referer' => 'http://localhost/?q=engineer&filter=eyJjb3VudHJpZXMiOlsiR2VybWFueSJdfQ==',
    ]);

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('backUrl', '/?q=engineer&filter=eyJjb3VudHJpZXMiOlsiR2VybWFueSJdfQ==')
    );
});

test('backUrl is null for off-host Referer (e.g. external link)', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}", [
        'Referer' => 'https://news.ycombinator.com/item?id=1234',
    ]);

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('backUrl', null)
    );
});

test('backUrl is null when Referer points at a non-root path', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}", [
        'Referer' => 'http://localhost/jobs/9999',
    ]);

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('backUrl', null)
    );
});

test('snapshotMeta.anchor_unix_ts is MAX(created_at) over canonical, non-polluted, non-deleted', function () {
    seedListing(['id' => 6000001, 'created_at' => 1700000000]);
    seedListing(['id' => 6000002, 'created_at' => 1714521600]);
    // Polluted / deleted rows must NOT shift the anchor.
    seedListing(['id' => 6000003, 'created_at' => 1900000000, 'is_polluted' => 1]);
    seedListing(['id' => 6000004, 'created_at' => 1900000001, 'is_deleted' => 1]);
    seedListing(['id' => 6000005, 'created_at' => 1900000002, 'is_canonical' => 0]);

    $response = $this->get('/jobs/6000002');

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('snapshotMeta.anchor_unix_ts', 1714521600)
    );
});

test('organization topics + industry_tags are joined from the normalized tables', function () {
    // Migration 2026_05_08_000001 moved both fields off `organizations` into
    // dedicated tables (`organization_topics`, `organization_industry_tags`).
    // The controller's shapeOrganization joins them; this test asserts that
    // the joined arrays reach the Vue page as flat string lists ordered
    // ascending (matches the controller's `orderBy('topic'/'tag')`).
    DB::table('organization_topics')->insert([
        ['organization_id' => 1001, 'topic' => 'Start & Scale-Ups', 'category' => 'company_type'],
        ['organization_id' => 1001, 'topic' => 'Imagine Top Choice', 'category' => 'imagine_top_choice'],
    ]);
    DB::table('organization_industry_tags')->insert([
        ['organization_id' => 1001, 'tag' => 'Travel'],
        ['organization_id' => 1001, 'tag' => 'E-Commerce'],
    ]);
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('organization.topics', ['Imagine Top Choice', 'Start & Scale-Ups'])
        ->where('organization.industry_tags', ['E-Commerce', 'Travel'])
    );
});

test('organization with no topics / industry_tags exposes empty arrays', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('organization.topics', [])
        ->where('organization.industry_tags', [])
    );
});

test('bodyHtml carries the sanitized description_html when present', function () {
    $id = seedListing([
        'description_html' => '<div class="hero">'
            .'<h2>Your role</h2>'
            .'<p>You will <strong>build</strong> things.</p>'
            .'<ul><li>One</li><li>Two</li></ul>'
            .'</div>',
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(function (AssertableInertia $page) {
        $html = $page->toArray()['props']['bodyHtml'];
        expect($html)
            ->toContain('<h2>Your role</h2>')
            ->toContain('<strong>build</strong>')
            ->toContain('<ul><li>One</li><li>Two</li></ul>')
            ->not->toContain('<div')
            ->not->toContain('class="hero"');
    });
});

test('bodyHtml strips <script> from description_html (XSS defense in depth)', function () {
    $id = seedListing([
        'description_html' => '<p>Real content</p>'
            .'<script>alert("xss")</script>'
            .'<p onclick="bad()">Another</p>'
            .'<a href="javascript:alert(1)">Click</a>',
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(function (AssertableInertia $page) {
        $html = $page->toArray()['props']['bodyHtml'];
        expect($html)
            ->toContain('<p>Real content</p>')
            ->toContain('<p>Another</p>')
            ->not->toContain('<script')
            ->not->toContain('alert("xss")')
            ->not->toContain('onclick')
            ->not->toContain('javascript:');
    });
});

test('bodyHtml falls back to escaped description_text paragraphs when description_html is null', function () {
    $id = seedListing([
        'description_html' => null,
        'description_text' => "First paragraph.\n\nSecond paragraph with <em>angle</em> brackets.",
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(function (AssertableInertia $page) {
        $html = $page->toArray()['props']['bodyHtml'];
        expect($html)
            ->toContain('<p>First paragraph.</p>')
            // HTML in plain text must be escaped, NOT rendered.
            ->toContain('&lt;em&gt;angle&lt;/em&gt;')
            ->not->toContain('<em>angle</em>');
    });
});

test('bodyHtml is empty when both description fields are null', function () {
    $id = seedListing([
        'description_html' => null,
        'description_text' => null,
        'has_description' => 0,
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('bodyHtml', '')
    );
});

test('job.url is exposed verbatim for the Apply CTA (external link is never rewritten)', function () {
    // Acceptance criterion from #64: "Apply button opens external `url` in
    // new tab; no URL synthesis or rewriting". The Vue page binds
    // `:href="job.url"` on both the § 01 and § 04 Apply CTAs — this test
    // pins the prop's identity-passthrough at the controller boundary.
    $externalAtsUrl = 'https://pepsico.icims.com/jobs/452594/apply';
    $id = seedListing(['url' => $externalAtsUrl]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('job.url', $externalAtsUrl)
    );
});

test('techStack prop carries the extracted terms, required first (#121)', function () {
    $id = seedListing();

    DB::table('tech_terms')->insert([
        ['id' => 901, 'canonical_name' => 'Python', 'category' => 'language'],
        ['id' => 902, 'canonical_name' => 'Airflow', 'category' => 'data_tool'],
        ['id' => 903, 'canonical_name' => 'AWS', 'category' => 'cloud_platform'],
    ]);
    DB::table('listing_tech_stack')->insert([
        // AWS is nice_to_have → sorts after the two required terms despite
        // alphabetical precedence (TechMatchLoader::attachChips ordering).
        ['listing_id' => $id, 'tech_term_id' => 903, 'modality' => 'nice_to_have'],
        ['listing_id' => $id, 'tech_term_id' => 901, 'modality' => 'required'],
        ['listing_id' => $id, 'tech_term_id' => 902, 'modality' => 'required'],
    ]);

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('techStack', [
            ['name' => 'Airflow', 'modality' => 'required'],
            ['name' => 'Python', 'modality' => 'required'],
            ['name' => 'AWS', 'modality' => 'nice_to_have'],
        ])
    );
});

test('techStack prop is an empty list for jobs with no extracted tech (#121)', function () {
    $id = seedListing();

    $response = $this->get("/jobs/{$id}");

    $response->assertInertia(fn (AssertableInertia $page) => $page
        ->where('techStack', [])
    );
});
