<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\QueryBuilder;
use App\Imagine\Search\TechRelationships;

/**
 * Pure-unit tests for QueryBuilder SQL composition. No DB — asserts
 * substring presence + binding count/order. Live-DB sanity tests live
 * separately in QueryBuilderLiveCorpusTest (Unit, but reads the worktree's
 * SQLite file directly so no Laravel container needed).
 *
 * Substring-based assertions are deliberate: we don't want to lock down
 * exact SQL prettyprinting (whitespace shifts shouldn't break tests), but
 * we DO want to assert presence of the load-bearing clauses (baseline
 * filter, EXISTS subqueries, BM25 weights, etc.).
 */
function builder(): QueryBuilder
{
    return new QueryBuilder;
}

it('builds the minimal SELECT with baseline corpus filter', function () {
    $state = new FilterState(languages: []);  // clear default ['en'] for binding-count purity
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('l.id')
        ->toContain('SUBSTR(l.description_text, 1, 500) AS description_preview')
        ->toContain('LENGTH(l.description_text) AS description_text_len')
        ->not->toContain('SELECT l.*') // narrow column list — body never bulk-loaded
        ->toContain('FROM listings l JOIN organizations o ON o.id = l.organization_id')
        ->toContain('l.is_canonical = 1')
        ->toContain('l.is_polluted = 0')
        ->toContain('l.is_deleted = 0')
        ->not->toContain('listings_fts')  // no query → no FTS5 join
        // Result-set sorting still happens in PHP (composite scorer);
        // the inner ORDER BY here is inside the primary_location
        // subquery, picking the most specific area_type for display.
        ->toContain('primary_location')
        // The outer query has no LIMIT (pagination happens in PHP). The
        // `LIMIT 1` inside the primary_location subquery isn't an outer-
        // query limiter — it just picks the most-specific location row
        // per listing — so an exact substring check is replaced by a
        // structural check.
        ->toContain('LIMIT 1) AS primary_location');

    expect($result['bindings'])->toBe([]);  // no filter, no bindings
});

it('emits the FTS5 rank-blended join when query is set', function () {
    $state = new FilterState(query: 'postgres backend', languages: []);
    $result = builder()->buildSelect($state);

    // Two-tier UNION ALL — unicode61 word-bounded matches (tier 1)
    // stacked above trigram substring-bridge matches (tier 2), with
    // tier 2 deduped against tier 1 via NOT IN (#116, follow-up to #107).
    expect($result['sql'])
        ->toContain('bm25(listings_fts_word, ?, ?, ?)')
        ->toContain('bm25(listings_fts, ?, ?, ?)')
        ->toContain('listings_fts_word MATCH ?')
        ->toContain('listings_fts MATCH ?')
        ->toContain('UNION ALL')
        ->toContain('1 AS fts_tier')
        ->toContain('2 AS fts_tier')
        ->toContain('rowid NOT IN (SELECT rowid FROM listings_fts_word WHERE listings_fts_word MATCH ?)')
        ->toContain('fts.fts_score')                   // selected
        ->toContain('fts.fts_tier')                    // selected — feeds tier-1 bonus
        ->toContain('ON fts.rowid = l.id');

    // 9 FTS bindings before any WHERE bindings: 3 bm25 weights + the
    // unicode61 MATCH (tier-1 SELECT), 3 bm25 weights + the trigram
    // MATCH (tier-2 SELECT), then the unicode61 MATCH again (tier-2's
    // NOT IN dedup). Multi-word PHRASE-mode input gets per-tokenizer
    // NEAR distance: trigram NEAR(100) ≈ unicode61 NEAR(25) (#107 §6 /
    // FtsQuerySanitizer). Single-word input produces identical
    // expressions across tokenizers (NEAR isn't used).
    expect($result['bindings'])->toBe([
        20.0, 1.0, 5.0,
        '"postgres backend" OR NEAR("postgres" "backend", 25)',
        20.0, 1.0, 5.0,
        '"postgres backend" OR NEAR("postgres" "backend", 100)',
        '"postgres backend" OR NEAR("postgres" "backend", 25)',
    ]);
});

it('drops the FTS5 join for empty or whitespace-only query', function () {
    $state = new FilterState(query: '   ');
    $result = builder()->buildSelect($state);

    expect($result['sql'])->not->toContain('listings_fts');
});

it('composes country EXISTS clause', function () {
    $state = new FilterState(countries: ['Germany', 'France'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('EXISTS (SELECT 1 FROM locations loc')
        ->toContain('loc.is_searchable = 1')
        ->toContain('loc.country IN (?, ?)');

    expect($result['bindings'])->toBe(['Germany', 'France']);
});

it('composes set-subset language NOT EXISTS', function () {
    $state = new FilterState(languages: ['en', 'de']);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('NOT EXISTS (SELECT 1 FROM listing_languages ll')
        ->toContain('ll.language NOT IN (?, ?)');

    expect($result['bindings'])->toBe(['en', 'de']);
});

it('composes years-max clause that includes nulls (no-signal jobs pass through)', function () {
    $state = new FilterState(years_max: 5, languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->toContain('(l.extracted_years_min <= ? OR l.extracted_years_min IS NULL)');
    expect($result['bindings'])->toBe([5]);
});

it('composes tech_include with EXISTS at req-or-nice, collapsing to the typed terms when they have no sisters', function () {
    // Laravel / Vue are sister VALUES, not parent KEYS, so expand() returns []
    // and the include clause is just the two typed terms — now matched at
    // required OR nice_to_have (full-generous include, #121).
    $state = new FilterState(tech_include: ['Laravel', 'Vue'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('EXISTS (SELECT 1 FROM listing_tech_stack lts')
        ->toContain("lts.modality IN ('required', 'nice_to_have')")
        ->toContain('tt.canonical_name IN (?, ?)');

    expect($result['bindings'])->toBe(['Laravel', 'Vue']);
});

it('expands tech_include to ecosystem sisters in a single req-or-nice tier (#121)', function () {
    // include Java → directs ∪ sisters, all matched at required OR nice_to_have
    // in ONE IN-list. No two-tier split — that's exclude's shape (#113).
    $state = new FilterState(tech_include: ['Java'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain("lts.modality IN ('required', 'nice_to_have')")
        ->not->toContain("lts.modality = 'required'")        // not single-modality
        ->not->toContain("lts.modality = 'nice_to_have' AND"); // not exclude's second tier

    // Java + its curated sisters, deduped, in one binding list.
    expect($result['bindings'])
        ->toContain('Java')
        ->toContain('Spring Boot')
        ->toContain('Hibernate')
        ->toContain('Reactor');
    // The invariant is "bindings = directs ∪ sisters", computed from the map
    // so curation edits to the Java ecosystem don't break a SQL-shape test.
    expect(count($result['bindings']))->toBe(count(TechRelationships::withSisters(['Java'])));
});

it('composes tech_exclude with NOT EXISTS, collapsing to required-only when the term has no sisters', function () {
    // 'SQL' has no ecosystem mapping → behaves like the pre-#113 clause.
    $state = new FilterState(tech_exclude: ['SQL'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('NOT EXISTS (SELECT 1 FROM listing_tech_stack lts')
        ->toContain("(lts.modality = 'required' AND tt.canonical_name IN (?))")
        ->not->toContain("modality = 'nice_to_have'"); // no sisters → no second tier

    expect($result['bindings'])->toBe(['SQL']);
});

it('expands tech_exclude to ecosystem sisters with a two-tier modality clause (#113)', function () {
    $state = new FilterState(tech_exclude: ['Java'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('NOT EXISTS (SELECT 1 FROM listing_tech_stack lts')
        ->toContain("lts.modality = 'required' AND tt.canonical_name IN")
        ->toContain("lts.modality = 'nice_to_have' AND tt.canonical_name IN");

    // Required tier = direct term ∪ sisters (Java first, then its sisters);
    // nice tier = sisters only. So the sister list appears twice in bindings.
    expect($result['bindings'][0])->toBe('Java');
    expect($result['bindings'])->toContain('Spring Boot')->toContain('Hibernate');

    // 'Java' appears once (required tier only); 'Spring Boot' appears twice
    // (required tier ∪ nice tier).
    $counts = array_count_values($result['bindings']);
    expect($counts['Java'])->toBe(1);
    expect($counts['Spring Boot'])->toBe(2);
});

it('expands work_mode buckets to enum values (on_site bucket = on_site + hybrid)', function () {
    $state = new FilterState(work_mode_buckets: ['on_site'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->toContain('l.work_mode IN (?, ?)');
    expect($result['bindings'])->toBe(['on_site', 'hybrid']);
});

it('drops work_mode filter when both buckets are selected (covers all three enums)', function () {
    $state = new FilterState(work_mode_buckets: ['on_site', 'remote'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->not->toContain('l.work_mode IN');
    expect($result['bindings'])->toBe([]);
});

it('composes salary with include-without-salary-data toggle ON', function () {
    $state = new FilterState(salary_min_cents: 50_000_00, include_without_salary_data: true, languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->toContain('(l.comp_min_cents >= ? OR l.comp_min_cents IS NULL)');
    expect($result['bindings'])->toBe([50_000_00]);
});

it('composes salary strictly when include-without-salary-data is OFF', function () {
    $state = new FilterState(salary_min_cents: 50_000_00, include_without_salary_data: false);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('l.comp_min_cents >= ?')
        ->not->toContain('OR l.comp_min_cents IS NULL');
});

it('composes equity-only when toggle is on', function () {
    $state = new FilterState(equity_only: true);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->toContain('l.comp_offers_equity = 1');
});

it('composes company_types via organization_topics join', function () {
    $state = new FilterState(company_types: ['Corporate'], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('EXISTS (SELECT 1 FROM organization_topics ot')
        ->toContain("ot.category = 'company_type'")
        ->toContain('ot.topic IN (?)');

    expect($result['bindings'])->toBe(['Corporate']);
});

it('composes imagine_top_choice_only via organization_topics existence', function () {
    $state = new FilterState(imagine_top_choice_only: true);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('EXISTS (SELECT 1 FROM organization_topics ot')
        ->toContain("ot.category = 'imagine_top_choice'");
});

it('composes T19 sponsorship-only as a strict-equals filter', function () {
    $state = new FilterState(t19_sponsoring_only: true);
    $result = builder()->buildSelect($state);

    expect($result['sql'])->toContain("l.sponsorship = 'sponsoring_stated'");
});

it('composes T19 apply_gate_open_only as a NULL-or-not-hard-refusal filter', function () {
    $state = new FilterState(t19_apply_gate_open_only: true);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('l.apply_gate IS NULL OR l.apply_gate NOT IN')
        ->toContain("'required_country_residency'")
        ->toContain("'required_eu_residency'");
});

it('composes country_radius with bounding-box pre-filter and Haversine', function () {
    $state = new FilterState(country_radius: ['lat' => 52.52, 'lng' => 13.40, 'km' => 50], languages: []);
    $result = builder()->buildSelect($state);

    expect($result['sql'])
        ->toContain('loc.lat BETWEEN ? AND ?')
        ->toContain('loc.lon BETWEEN ? AND ?')
        ->toContain('acos(MIN(1.0, MAX(-1.0,')
        ->toContain('cos(radians(?))')
        ->toContain('sin(radians(?))');

    // Bindings: latMin, latMax, lngMin, lngMax, earthR, lat, lng, lat, km
    expect(count($result['bindings']))->toBe(9);
    expect(end($result['bindings']))->toBe(50);
});

it('buildCount returns COUNT(*) with same WHERE shape', function () {
    $state = new FilterState(countries: ['Germany'], years_max: 5, languages: []);
    $result = builder()->buildCount($state);

    expect($result['sql'])
        ->toContain('SELECT COUNT(*) AS total')
        ->toContain('l.is_canonical = 1')
        ->toContain('EXISTS (SELECT 1 FROM locations')
        ->toContain('extracted_years_min <= ?');

    expect($result['bindings'])->toBe(['Germany', 5]);
});

it('buildCountWithoutAxis drops the named axis from WHERE', function () {
    $state = new FilterState(countries: ['Germany'], years_max: 5, languages: []);

    $withCountry = builder()->buildCount($state);
    $withoutCountry = builder()->buildCountWithoutAxis($state, 'countries');

    expect($withCountry['sql'])->toContain('locations');
    expect($withoutCountry['sql'])->not->toContain('locations');

    // Years filter still present in both
    expect($withCountry['sql'])->toContain('extracted_years_min');
    expect($withoutCountry['sql'])->toContain('extracted_years_min');

    // Bindings differ: with-country has both ['Germany', 5]; without has [5]
    expect($withCountry['bindings'])->toBe(['Germany', 5]);
    expect($withoutCountry['bindings'])->toBe([5]);
});

it('buildCountWithoutAxis throws on unknown axis', function () {
    $state = new FilterState;
    builder()->buildCountWithoutAxis($state, 'no_such_axis');
})->throws(InvalidArgumentException::class, 'Unknown filter axis');

it('composes a full multi-filter query with stable binding order', function () {
    $state = new FilterState(
        query: 'python',
        countries: ['Germany'],
        languages: ['en', 'de'],
        years_max: 5,
        roles_top_level: [1, 2],
        seniority: ['mid_senior'],
        salary_min_cents: 50_000_00,
        equity_only: true,
        industries: ['Software Development'],
        imagine_top_choice_only: true,
    );
    $result = builder()->buildSelect($state);

    // BM25 weights + FTS5-safe query come first (FROM-clause bindings).
    // Single-word "python" goes through FtsQuerySanitizer's single-token
    // branch (no NEAR), so the unicode61 and trigram expressions are
    // byte-identical — but the binding slot is still emitted three times
    // (tier-1 SELECT, tier-2 SELECT, tier-2's NOT IN dedup).
    expect(array_slice($result['bindings'], 0, 9))->toBe([
        20.0, 1.0, 5.0, '"python"',
        20.0, 1.0, 5.0, '"python"',
        '"python"',
    ]);
    // WHERE bindings follow in KNOWN_FILTER_AXES order:
    // countries, languages, years_max, roles_top_level, seniority, salary, industries
    expect(array_slice($result['bindings'], 9))->toBe([
        'Germany',                      // countries
        'en', 'de',                     // languages (NOT IN list)
        5,                              // years_max
        1, 2,                           // roles_top_level
        'mid_senior',                   // seniority
        50_000_00,                      // salary
        'Software Development',         // industries
        // equity_only and imagine_top_choice_only have no bindings (literal SQL)
    ]);
});
