<?php

use App\Console\Commands\ImportImagineData;

/**
 * Unit tests for ImportImagineData::buildListingRow()'s Phase 9 column
 * emission (issue #57, FE-1 schema columns from #58).
 *
 * Scope: verifies the four new columns (`apply_gate`, `sponsorship`,
 * `relocation`, `ats_gate_suspected`) are emitted with the correct values
 * and types when given a phase9 row, and land NULL when given null.
 *
 * NOT in scope here: the canonical → cluster-member propagation logic that
 * lives in `seedListings()` (which computes the right `$phase9Key` from the
 * dedup row before calling `buildListingRow()`). That lookup is mechanically
 * simple (one ternary) and self-evident in the source; an end-to-end test
 * with full lang_phase1 / per_job / dedup / phase9 fixtures would be its
 * own feature test, not in scope for issue #57's polish round.
 */

/**
 * Invoke the protected ImportImagineData::buildListingRow() method.
 */
function invokeBuildListingRow(
    int $id,
    array $listing,
    ?array $perJob,
    array $lang,
    ?array $years,
    ?array $role,
    ?array $dedup,
    ?array $phase9,
    bool $isDeleted = false,
): array {
    $cmd = app(ImportImagineData::class);
    $ref = new ReflectionMethod($cmd, 'buildListingRow');
    $ref->setAccessible(true);

    /** @var array */
    return $ref->invoke($cmd, $id, $listing, $perJob, $lang, $years, $role, $dedup, $phase9, $isDeleted);
}

/**
 * Minimal valid listing-side fixture (the indexJsonlSlim() output shape).
 */
function makePhase9ListingFixture(int $id, int $orgId): array
{
    return [
        'organization_id' => $orgId,
        'title' => "Test Job {$id}",
        'has_description' => true,
        'url' => "https://example.test/jobs/{$id}",
        'created_at' => 1700000000,
        'seniority' => 'mid_senior',
        'work_mode' => 'on_site',
        'comp_min_cents' => null,
        'comp_max_cents' => null,
        'comp_currency' => null,
        'comp_period' => null,
        'comp_offers_equity' => null,
        'skills' => null,
    ];
}

/**
 * Minimal valid lang_phase1 fixture.
 */
function makePhase9LangFixture(int $id, string $lang = 'en'): array
{
    return ['id' => $id, 'primary_lang' => $lang, 'polluted' => false];
}

it('emits null for all four Phase 9 columns when phase9 row is null', function () {
    $row = invokeBuildListingRow(
        id: 100,
        listing: makePhase9ListingFixture(100, 1),
        perJob: null,
        lang: makePhase9LangFixture(100),
        years: null,
        role: null,
        dedup: null,
        phase9: null,
    );

    expect($row)->toHaveKey('apply_gate')
        ->and($row['apply_gate'])->toBeNull()
        ->and($row['sponsorship'])->toBeNull()
        ->and($row['relocation'])->toBeNull()
        ->and($row['ats_gate_suspected'])->toBeNull();
});

it('emits Phase 9 column values verbatim when phase9 row carries data', function () {
    $phase9 = [
        'apply_gate' => 'required_country_residency',
        'sponsorship' => 'sponsoring_stated',
        'relocation' => 'provided',
        'ats_gate_suspected' => true,
    ];
    $row = invokeBuildListingRow(
        id: 200,
        listing: makePhase9ListingFixture(200, 1),
        perJob: null,
        lang: makePhase9LangFixture(200),
        years: null,
        role: null,
        dedup: null,
        phase9: $phase9,
    );

    expect($row['apply_gate'])->toBe('required_country_residency')
        ->and($row['sponsorship'])->toBe('sponsoring_stated')
        ->and($row['relocation'])->toBe('provided');
});

it('coerces ats_gate_suspected to a true boolean (not an int 1)', function () {
    $phase9 = [
        'apply_gate' => 'none_stated',
        'sponsorship' => 'none_stated',
        'relocation' => 'none_stated',
        'ats_gate_suspected' => true,
    ];
    $row = invokeBuildListingRow(
        id: 300,
        listing: makePhase9ListingFixture(300, 1),
        perJob: null,
        lang: makePhase9LangFixture(300),
        years: null,
        role: null,
        dedup: null,
        phase9: $phase9,
    );

    expect($row['ats_gate_suspected'])->toBeTrue();
});

it('coerces ats_gate_suspected to a false boolean (not int 0)', function () {
    $phase9 = [
        'apply_gate' => 'none_stated',
        'sponsorship' => 'none_stated',
        'relocation' => 'none_stated',
        'ats_gate_suspected' => false,
    ];
    $row = invokeBuildListingRow(
        id: 400,
        listing: makePhase9ListingFixture(400, 1),
        perJob: null,
        lang: makePhase9LangFixture(400),
        years: null,
        role: null,
        dedup: null,
        phase9: $phase9,
    );

    expect($row['ats_gate_suspected'])->toBeFalse();
});

it('keeps Phase 9 columns null when phase9 row lacks them (partial-fixture defense)', function () {
    // Defensive: if the extractor emits an unexpectedly partial row (e.g.
    // missing ats_gate_suspected), buildListingRow() should land null
    // rather than throwing or coercing a missing key to a default-truthy
    // value.
    $phase9 = [
        'apply_gate' => 'open_to_anywhere',
        // sponsorship + relocation + ats_gate_suspected intentionally absent
    ];
    $row = invokeBuildListingRow(
        id: 500,
        listing: makePhase9ListingFixture(500, 1),
        perJob: null,
        lang: makePhase9LangFixture(500),
        years: null,
        role: null,
        dedup: null,
        phase9: $phase9,
    );

    expect($row['apply_gate'])->toBe('open_to_anywhere')
        ->and($row['sponsorship'])->toBeNull()
        ->and($row['relocation'])->toBeNull()
        ->and($row['ats_gate_suspected'])->toBeNull();
});

it('emits null Phase 9 columns on tombstone rows (buildTombstoneRow)', function () {
    // Tombstones never carry Phase 9 data — confirmed by checking the
    // tombstone-row builder directly.
    $cmd = app(ImportImagineData::class);
    $ref = new ReflectionMethod($cmd, 'buildTombstoneRow');
    $ref->setAccessible(true);

    $perJob = [
        'id' => 999,
        'title' => 'Deleted job',
        'url' => 'https://example.test/jobs/999',
        'description' => '<p>Body.</p>',
        'postedAt' => '2026-01-01T00:00:00.000Z',
        'organization' => ['id' => 1, 'name' => 'Org', 'slug' => 'org'],
    ];
    $row = $ref->invoke($cmd, 999, $perJob);

    expect($row['apply_gate'])->toBeNull()
        ->and($row['sponsorship'])->toBeNull()
        ->and($row['relocation'])->toBeNull()
        ->and($row['ats_gate_suspected'])->toBeNull();
});
