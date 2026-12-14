<?php

declare(strict_types=1);

namespace App\Imagine\Search;

/**
 * Picks the T18 display location + multi-country hint for a single listing,
 * in pure PHP from already-fetched `locations` rows. Mirrors the chip-priority
 * subquery in QueryBuilder::buildSelect (and its copy in ClusterMemberLoader),
 * intentionally without adding a third SQL copy — see findings.md §20.10 and
 * issue #86 (single-sourcing the subquery is tracked there).
 *
 * Caller responsibility:
 *  - pass `is_searchable = 1` rows only (matches QueryBuilder's WHERE),
 *  - rows must carry at least `id`, `name`, `country`, `area_type` fields.
 *
 * Returned shape mirrors the corresponding QueryBuilder SELECT columns
 * exactly so JobDetail.vue can reuse the same CountryHint.vue + chip
 * rendering that ResultCard / ClusterCard already do.
 */
final class LocationPicker
{
    /**
     * T18 chip priority. Lower number = more specific = preferred display.
     * Mirror of the CASE in QueryBuilder::buildSelect; keep them in lockstep
     * until #86 collapses the duplication.
     */
    private const AREA_TYPE_PRIORITY = [
        'locality' => 1,
        'postal_town' => 2,
        'sublocality_level_1' => 3,
        'sublocality_level_2' => 4,
        'neighborhood' => 5,
        'administrative_area_level_3' => 6,
        'administrative_area_level_2' => 7,
        'administrative_area_level_1' => 8,
        'country' => 9,
        'continent' => 10,
        'global' => 11,
        'political' => 12,
    ];

    private const UNKNOWN_AREA_TYPE_PRIORITY = 99;

    /**
     * @param  array<int, array<string, mixed>>  $searchableLocations  Rows fetched from `locations`
     *                                                                 with `is_searchable = 1`.
     *                                                                 Each row needs `id`, `name`,
     *                                                                 `country`, `area_type`.
     * @return array{
     *   primary_location: string|null,
     *   searchable_country_count: int,
     *   searchable_countries: string|null
     * }
     */
    public static function pick(array $searchableLocations): array
    {
        if ($searchableLocations === []) {
            return [
                'primary_location' => null,
                'searchable_country_count' => 0,
                'searchable_countries' => null,
            ];
        }

        $sorted = $searchableLocations;
        usort($sorted, static function (array $a, array $b): int {
            $priorityA = self::AREA_TYPE_PRIORITY[$a['area_type'] ?? ''] ?? self::UNKNOWN_AREA_TYPE_PRIORITY;
            $priorityB = self::AREA_TYPE_PRIORITY[$b['area_type'] ?? ''] ?? self::UNKNOWN_AREA_TYPE_PRIORITY;

            if ($priorityA !== $priorityB) {
                return $priorityA <=> $priorityB;
            }

            return ((int) ($a['id'] ?? 0)) <=> ((int) ($b['id'] ?? 0));
        });

        $primary = $sorted[0]['name'] ?? null;

        $countries = [];
        foreach ($searchableLocations as $row) {
            $country = $row['country'] ?? null;
            if (is_string($country) && $country !== '') {
                $countries[$country] = true;
            }
        }
        $countryList = array_keys($countries);
        sort($countryList);

        return [
            'primary_location' => is_string($primary) && $primary !== '' ? $primary : null,
            'searchable_country_count' => count($countryList),
            'searchable_countries' => $countryList === [] ? null : implode(',', $countryList),
        ];
    }
}
