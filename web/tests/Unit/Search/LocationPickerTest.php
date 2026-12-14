<?php

use App\Imagine\Search\LocationPicker;

test('empty input returns null primary + zero count', function () {
    expect(LocationPicker::pick([]))->toBe([
        'primary_location' => null,
        'searchable_country_count' => 0,
        'searchable_countries' => null,
    ]);
});

test('single locality row is picked', function () {
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => 'Berlin, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
    ]);

    expect($result['primary_location'])->toBe('Berlin, Germany');
    expect($result['searchable_country_count'])->toBe(1);
    expect($result['searchable_countries'])->toBe('Germany');
});

test('T18 priority picks locality over country-level entry', function () {
    $result = LocationPicker::pick([
        ['id' => 9, 'name' => 'Germany', 'country' => 'Germany', 'area_type' => 'country'],
        ['id' => 10, 'name' => 'Berlin, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
    ]);

    expect($result['primary_location'])->toBe('Berlin, Germany');
});

test('T18 priority picks postal_town over admin_2', function () {
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => 'Oxfordshire, UK', 'country' => 'United Kingdom', 'area_type' => 'administrative_area_level_2'],
        ['id' => 2, 'name' => 'Oxford, UK', 'country' => 'United Kingdom', 'area_type' => 'postal_town'],
    ]);

    expect($result['primary_location'])->toBe('Oxford, UK');
});

test('tie-break by lowest id when priorities match', function () {
    $result = LocationPicker::pick([
        ['id' => 50, 'name' => 'Munich, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
        ['id' => 7, 'name' => 'Berlin, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
    ]);

    expect($result['primary_location'])->toBe('Berlin, Germany');
});

test('unknown area_type sorts last', function () {
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => 'Whatever', 'country' => 'France', 'area_type' => 'made_up_type'],
        ['id' => 2, 'name' => 'Paris, France', 'country' => 'France', 'area_type' => 'locality'],
    ]);

    expect($result['primary_location'])->toBe('Paris, France');
});

test('multi-country distinct count + comma-joined list (alphabetical)', function () {
    // Lampertheim cross-border collision (findings.md §9): DE Hesse job mistakenly
    // tagged with FR Lampertheim too.
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => 'Lampertheim, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
        ['id' => 2, 'name' => 'Lampertheim, France', 'country' => 'France', 'area_type' => 'locality'],
        ['id' => 3, 'name' => 'Germany', 'country' => 'Germany', 'area_type' => 'country'],
    ]);

    expect($result['searchable_country_count'])->toBe(2);
    expect($result['searchable_countries'])->toBe('France,Germany');
});

test('null / empty country values are excluded from the count', function () {
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => 'Anywhere', 'country' => null, 'area_type' => 'global'],
        ['id' => 2, 'name' => 'Remote', 'country' => '', 'area_type' => 'global'],
        ['id' => 3, 'name' => 'Berlin, Germany', 'country' => 'Germany', 'area_type' => 'locality'],
    ]);

    expect($result['searchable_country_count'])->toBe(1);
    expect($result['searchable_countries'])->toBe('Germany');
});

test('empty string primary name returns null primary_location', function () {
    $result = LocationPicker::pick([
        ['id' => 1, 'name' => '', 'country' => 'Germany', 'area_type' => 'locality'],
    ]);

    expect($result['primary_location'])->toBeNull();
});
