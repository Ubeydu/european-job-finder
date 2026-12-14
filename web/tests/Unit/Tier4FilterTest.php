<?php

use App\Imagine\Tier4Filter;

/**
 * Tests for App\Imagine\Tier4Filter — the per-entry contamination filter
 * applied to `location_details[]` at import time (issue #42, #39).
 *
 * The filter is unit-tested with a small representative Tier-4 subset
 * (NOT the full 32-country production list) — the test coverage is about
 * the filter's BEHAVIOUR (alias rescue, postal-prefix stripping,
 * case-folding, area_type rules), not about whether the production country
 * list is correct. The production list lives in
 * `web/config/imagine_import.php` and is verified separately by the
 * import command's startup sanity-check.
 *
 * Test data sources:
 *   - Self-test cases ported from `research/tier4_contamination_scan/scan.py`
 *     `_run_self_tests()`.
 *   - Bucket A/B/C fixtures matching the buckets defined in
 *     `docs/investigation/tier4_contamination.md` (Bucket A = clean,
 *     Bucket B = mixed, Bucket C = all bad — empty in this corpus).
 */
function makeFilter(): Tier4Filter
{
    return new Tier4Filter(
        tier4Countries: ['Austria', 'Czechia', 'France', 'Germany', 'Hungary', 'Ireland', 'United Kingdom'],
        tier4Aliases: [
            'uk' => 'United Kingdom',
            'u.k.' => 'United Kingdom',
            'great britain' => 'United Kingdom',
            'czech republic' => 'Czechia',
            'republic of ireland' => 'Ireland',
        ],
    );
}

// ─── normalizeCountry ────────────────────────────────────────────────────

it('normalizes basic Tier-4 country names', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('Germany'))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
    expect($filter->normalizeCountry('Czechia'))->toEqual(['canonical' => 'Czechia', 'is_tier4' => true]);
    expect($filter->normalizeCountry('Hungary'))->toEqual(['canonical' => 'Hungary', 'is_tier4' => true]);
});

it('matches Tier-4 names case-insensitively', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('germany'))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
    expect($filter->normalizeCountry('GERMANY'))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
    expect($filter->normalizeCountry('GeRmAnY'))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
});

it('trims and collapses whitespace before matching', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('  Germany  '))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
    expect($filter->normalizeCountry("Germany\t"))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
    expect($filter->normalizeCountry("United  Kingdom"))->toEqual(['canonical' => 'United Kingdom', 'is_tier4' => true]);
});

it('rescues UK aliases', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('uk'))->toEqual(['canonical' => 'United Kingdom', 'is_tier4' => true]);
    expect($filter->normalizeCountry('UK'))->toEqual(['canonical' => 'United Kingdom', 'is_tier4' => true]);
    expect($filter->normalizeCountry('U.K.'))->toEqual(['canonical' => 'United Kingdom', 'is_tier4' => true]);
    expect($filter->normalizeCountry('Great Britain'))->toEqual(['canonical' => 'United Kingdom', 'is_tier4' => true]);
});

it('rescues Czech Republic alias', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('Czech Republic'))->toEqual(['canonical' => 'Czechia', 'is_tier4' => true]);
    expect($filter->normalizeCountry('czech republic'))->toEqual(['canonical' => 'Czechia', 'is_tier4' => true]);
});

it('strips leading postal-code prefixes', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('2220 Hungary'))->toEqual(['canonical' => 'Hungary', 'is_tier4' => true]);
    expect($filter->normalizeCountry('3000 Hungary'))->toEqual(['canonical' => 'Hungary', 'is_tier4' => true]);
    expect($filter->normalizeCountry('80539 Germany'))->toEqual(['canonical' => 'Germany', 'is_tier4' => true]);
});

it('flags non-Tier-4 countries as not Tier-4', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry('USA'))->toEqual(['canonical' => 'USA', 'is_tier4' => false]);
    expect($filter->normalizeCountry('United States'))->toEqual(['canonical' => 'United States', 'is_tier4' => false]);
    expect($filter->normalizeCountry('Brazil'))->toEqual(['canonical' => 'Brazil', 'is_tier4' => false]);
    expect($filter->normalizeCountry('Canada'))->toEqual(['canonical' => 'Canada', 'is_tier4' => false]);
});

it('returns null canonical for empty / null / whitespace-only inputs', function () {
    $filter = makeFilter();
    expect($filter->normalizeCountry(null))->toEqual(['canonical' => null, 'is_tier4' => false]);
    expect($filter->normalizeCountry(''))->toEqual(['canonical' => null, 'is_tier4' => false]);
    expect($filter->normalizeCountry('   '))->toEqual(['canonical' => null, 'is_tier4' => false]);
});

// ─── extractCountrySegment ───────────────────────────────────────────────

it('extracts the last comma segment', function () {
    $filter = makeFilter();
    expect($filter->extractCountrySegment('Berlin, Germany'))->toBe('Germany');
    expect($filter->extractCountrySegment('Republic, PA, USA'))->toBe('USA');
    expect($filter->extractCountrySegment('  Berlin  ,  Germany  '))->toBe('Germany');
    expect($filter->extractCountrySegment('Germany'))->toBe('Germany');
    expect($filter->extractCountrySegment(''))->toBeNull();
    expect($filter->extractCountrySegment(null))->toBeNull();
});

// ─── shouldKeep — Bucket A (all clean) ────────────────────────────────────

it('keeps every entry in a Bucket A record (all Tier-4)', function () {
    $filter = makeFilter();
    $entries = [
        ['name' => 'Berlin, Germany', 'area_type' => 'locality'],
        ['name' => 'Bavaria, Germany', 'area_type' => 'administrative_area_level_1'],
        ['name' => 'Germany', 'area_type' => 'country'],
        ['name' => 'Europe', 'area_type' => 'continent'],
    ];
    foreach ($entries as $entry) {
        expect($filter->shouldKeep($entry))->toBeTrue();
    }
});

// ─── shouldKeep — Bucket B (mixed: some Tier-4, some leaked) ──────────────

it('drops only the contaminated entries in a Bucket B record', function () {
    $filter = makeFilter();

    $kept = [
        ['name' => 'Berlin, Germany', 'area_type' => 'locality'],
        ['name' => 'Czechia', 'area_type' => 'country'],
        ['name' => 'Worldwide', 'area_type' => 'global'],
    ];
    foreach ($kept as $entry) {
        expect($filter->shouldKeep($entry))->toBeTrue();
    }

    $dropped = [
        ['name' => 'Republic, PA, USA', 'area_type' => 'locality'],
        ['name' => 'Texas, USA', 'area_type' => 'administrative_area_level_1'],
        ['name' => 'USA', 'area_type' => 'country'],
    ];
    foreach ($dropped as $entry) {
        expect($filter->shouldKeep($entry))->toBeFalse();
    }
});

// ─── shouldKeep — Bucket C (all bad; empty in this corpus, but tested) ────

it('drops every entry in a Bucket C record (all non-Tier-4)', function () {
    $filter = makeFilter();
    $entries = [
        ['name' => 'Austin, TX, USA', 'area_type' => 'locality'],
        ['name' => 'USA', 'area_type' => 'country'],
        ['name' => 'São Paulo, Brazil', 'area_type' => 'locality'],
    ];
    foreach ($entries as $entry) {
        expect($filter->shouldKeep($entry))->toBeFalse();
    }
});

// ─── shouldKeep — meta types pass through ─────────────────────────────────

it('always keeps meta-type entries (continent / global / political)', function () {
    $filter = makeFilter();
    expect($filter->shouldKeep(['name' => 'Europe', 'area_type' => 'continent']))->toBeTrue();
    expect($filter->shouldKeep(['name' => 'Worldwide', 'area_type' => 'global']))->toBeTrue();
    expect($filter->shouldKeep(['name' => 'Anywhere', 'area_type' => 'political']))->toBeTrue();
    // Even a non-Tier-4-shaped name in a meta entry is kept (meta is opaque).
    expect($filter->shouldKeep(['name' => 'North America', 'area_type' => 'continent']))->toBeTrue();
});

// ─── shouldKeep — alias rescues at the entry level ────────────────────────

it('keeps entries whose country is reached via an alias', function () {
    $filter = makeFilter();
    expect($filter->shouldKeep(['name' => 'London, UK', 'area_type' => 'locality']))->toBeTrue();
    expect($filter->shouldKeep(['name' => 'Prague, Czech Republic', 'area_type' => 'locality']))->toBeTrue();
    expect($filter->shouldKeep(['name' => '2220 Hungary', 'area_type' => 'country']))->toBeTrue();
});

// ─── shouldKeep — defensive paths ─────────────────────────────────────────

it('conservatively keeps entries with unknown area_type', function () {
    $filter = makeFilter();
    expect($filter->shouldKeep(['name' => 'foo', 'area_type' => 'something_unknown']))->toBeTrue();
    expect($filter->shouldKeep(['name' => 'Berlin', 'area_type' => null]))->toBeTrue();
});

it('conservatively keeps entries with no resolvable country segment', function () {
    $filter = makeFilter();
    // Empty / whitespace-only names with a city-shaped area_type.
    expect($filter->shouldKeep(['name' => '', 'area_type' => 'locality']))->toBeTrue();
    expect($filter->shouldKeep(['name' => '   ', 'area_type' => 'locality']))->toBeTrue();
    expect($filter->shouldKeep(['name' => null, 'area_type' => 'locality']))->toBeTrue();
});
