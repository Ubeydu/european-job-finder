<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\FilterStateCodec;
use App\Imagine\Search\SmartDefaultsResolver;

beforeEach(function () {
    $this->codec = new FilterStateCodec;
});

test('encodes and decodes a multi-axis filter round-trip', function () {
    $partial = [
        'countries' => ['Germany', 'Austria'],
        'languages' => ['en', 'de'],
        'seniority' => ['senior', 'mid_senior'],
        'years_max' => 5,
        'equity_only' => true,
        'salary_min_cents' => 5000000,
        'salary_currency' => 'EUR',
        'salary_period' => 'year',
        'include_without_salary_data' => false,
        'roles_top_level' => [1, 4],
    ];

    $encoded = $this->codec->encode($partial, 'developer');

    expect($encoded)->toHaveKeys(['filter', 'q'])
        ->and($encoded['q'])->toBe('developer')
        ->and($encoded['filter'])->toBeString()
        ->and($encoded['filter'])->not->toContain('+')
        ->and($encoded['filter'])->not->toContain('/');

    $decoded = $this->codec->decode($encoded['filter'], $encoded['q']);

    expect($decoded)->toMatchArray($partial)
        ->and($decoded['query'])->toBe('developer');
});

test('?q= is split out of ?filter= and rejoined as the query axis', function () {
    $encoded = $this->codec->encode([], 'kubernetes');

    expect($encoded)->toHaveKey('q')
        ->and($encoded)->not->toHaveKey('filter');

    $decoded = $this->codec->decode(null, 'kubernetes');

    expect($decoded)->toBe(['query' => 'kubernetes']);
});

test('dedicated ?q= param overrides a query inside ?filter=', function () {
    // Hand-encode a filter blob that smuggles `query` inside.
    $blob = rtrim(strtr(base64_encode(json_encode(['query' => 'INSIDE-FILTER'])), '+/', '-_'), '=');

    $decoded = $this->codec->decode($blob, 'OUTSIDE-Q');

    expect($decoded['query'])->toBe('OUTSIDE-Q');
});

test('malformed ?filter= values fall through to an empty partial', function () {
    expect($this->codec->decode('not-base64-!!!', null))->toBe([])
        ->and($this->codec->decode('aW52YWxpZA', null))->toBe([])           // valid base64, not JSON
        ->and($this->codec->decode(base64_encode('[1, 2, 3]'), null))->toBe([])  // JSON, not object
        ->and($this->codec->decode('', null))->toBe([])
        ->and($this->codec->decode(null, null))->toBe([]);
});

test('unknown axis keys and wrong-shape values are silently dropped', function () {
    $payload = [
        'countries' => ['Germany'],     // valid
        'evil_field' => 'pwned',         // unknown key
        'languages' => 'en',             // wrong shape (string, not list)
        'seniority' => [123, 456],       // wrong shape (list of ints, not strings)
        'equity_only' => 'yes',          // wrong shape (string, not bool)
        'years_max' => 'five',           // wrong shape (non-numeric string)
    ];
    $blob = rtrim(strtr(base64_encode(json_encode($payload)), '+/', '-_'), '=');

    $decoded = $this->codec->decode($blob, null);

    expect($decoded)->toBe(['countries' => ['Germany']]);
});

test('country_radius is coerced to the expected shape', function () {
    $partial = ['country_radius' => ['lat' => 52.52, 'lng' => 13.4, 'km' => 50]];
    $encoded = $this->codec->encode($partial);
    $decoded = $this->codec->decode($encoded['filter'], null);

    expect($decoded)->toBe($partial);

    // Missing keys drops the whole axis.
    $bad = rtrim(strtr(base64_encode(json_encode(['country_radius' => ['lat' => 1]])), '+/', '-_'), '=');
    expect($this->codec->decode($bad, null))->toBe([]);
});

test('numeric-string ints are accepted (URL bookmarks may stringify)', function () {
    $payload = ['years_max' => '5', 'salary_min_cents' => '100000', 'companies' => ['12345', '67890']];
    $blob = rtrim(strtr(base64_encode(json_encode($payload)), '+/', '-_'), '=');

    $decoded = $this->codec->decode($blob, null);

    expect($decoded)->toBe([
        'years_max' => 5,
        'salary_min_cents' => 100000,
        'companies' => [12345, 67890],
    ]);
});

test('encode produces no filter param when only empty / dropped values are supplied', function () {
    expect($this->codec->encode([], null))->toBe([])
        ->and($this->codec->encode(['unknown_axis' => 'x'], null))->toBe([])
        ->and($this->codec->encode([], '  '))->toBe([]); // whitespace-only q dropped
});

test('AXIS_NAMES stays in sync with SmartDefaultsResolver and FilterState', function () {
    // SmartDefaultsResolver's AXIS_NAMES is private; reach via reflection
    // so the test fails loudly if either list drifts.
    $resolverRef = new ReflectionClassConstant(SmartDefaultsResolver::class, 'AXIS_NAMES');
    $resolverAxes = $resolverRef->getValue();

    expect(FilterStateCodec::AXIS_NAMES)->toEqualCanonicalizing($resolverAxes);

    // Every axis name must also be a FilterState constructor property.
    $filterStateProps = array_map(
        fn (ReflectionProperty $p) => $p->getName(),
        (new ReflectionClass(FilterState::class))->getProperties()
    );
    $filterStateProps = array_filter($filterStateProps, fn ($p) => $p !== 'explicit');

    foreach (FilterStateCodec::AXIS_NAMES as $axis) {
        expect($filterStateProps)->toContain($axis);
    }
});
