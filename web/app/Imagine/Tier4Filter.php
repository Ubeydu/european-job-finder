<?php

namespace App\Imagine;

use Normalizer;

/**
 * Per-entry Tier-4 contamination filter for `location_details[]` entries
 * coming from the listing-page JSONs.
 *
 * Empirical context (per docs/findings.md §10.x and #39): some Tier-4 jobs
 * carry leaked non-Tier-4 entries inside their `location_details[]` (US
 * states, Brazilian cities, etc. — bleed-through from partner companies'
 * global ATS feeds). At corpus scale, 867 records (3.68%) have at least one
 * contaminated entry; 1,441 entries total need dropping. Per #39 the import
 * script applies the filter at ingest time, dropping bad entries WITHOUT
 * dropping records (Bucket C, where all entries are bad, is empty in this
 * corpus).
 *
 * This is a port of `research/tier4_contamination_scan/scan.py`'s
 * `normalize_country` + classification logic. Keep in sync if either
 * changes.
 *
 * Filter rule per #39:
 *   - area_type ∈ {continent, global, political}: keep as-is (filter-meta).
 *   - area_type == 'country': name itself IS the country; check Tier-4.
 *   - city-shaped types: country = LAST comma-segment of name; check Tier-4.
 *   - Unknown area_type: keep (conservative — corpus has 12 known types per
 *     data-fields.md; this branch is defensive).
 *
 * Country normalization pipeline (mirrors scan.py):
 *   1. NFC unicode normalize (so accented variants compare equal).
 *   2. Collapse whitespace + trim.
 *   3. Strip leading postal-code prefix ("2220 Hungary" → "Hungary").
 *   4. Lowercase + alias-map lookup (rescues "uk", "Czech Republic",
 *      "Great Britain", etc.).
 */
class Tier4Filter
{
    /**
     * area_types that get country-checked via their last comma-segment.
     */
    private const CITY_SHAPED_TYPES = [
        'locality',
        'postal_town',
        'sublocality_level_1',
        'sublocality_level_2',
        'neighborhood',
        'administrative_area_level_1',
        'administrative_area_level_2',
        'administrative_area_level_3',
    ];

    /**
     * area_types that pass through untouched (filter-meta).
     */
    private const META_TYPES = ['continent', 'global', 'political'];

    /**
     * Lowercase alias → canonical Tier-4 country name.
     *
     * @var array<string, string>
     */
    private array $aliasToCanonical;

    /**
     * @param  list<string>  $tier4Countries  e.g. ['Austria', 'Belgium', …, 'United Kingdom']
     * @param  array<string, string>  $tier4Aliases  e.g. ['uk' => 'United Kingdom', …]
     */
    public function __construct(array $tier4Countries, array $tier4Aliases)
    {
        $this->aliasToCanonical = [];
        foreach ($tier4Countries as $name) {
            $this->aliasToCanonical[mb_strtolower($name, 'UTF-8')] = $name;
        }
        foreach ($tier4Aliases as $alias => $canonical) {
            $this->aliasToCanonical[mb_strtolower($alias, 'UTF-8')] = $canonical;
        }
    }

    /**
     * Construct from Laravel config keys. Convenience for the artisan command.
     */
    public static function fromConfig(): self
    {
        return new self(
            config('imagine_import.tier4_countries'),
            config('imagine_import.tier4_aliases'),
        );
    }

    /**
     * Returns true if this `location_details` entry should survive the filter.
     *
     * @param  array{name?: ?string, area_type?: ?string}  $entry
     */
    public function shouldKeep(array $entry): bool
    {
        $areaType = $entry['area_type'] ?? null;

        if (in_array($areaType, self::META_TYPES, true)) {
            return true;
        }

        $isCountry = $areaType === 'country';
        $isCityShaped = in_array($areaType, self::CITY_SHAPED_TYPES, true);

        if (! $isCountry && ! $isCityShaped) {
            // Unknown area_type — conservative keep.
            return true;
        }

        $name = $entry['name'] ?? null;
        $rawCountry = $isCountry
            ? trim((string) ($name ?? ''))
            : $this->extractCountrySegment($name);

        if ($rawCountry === null || $rawCountry === '') {
            // Couldn't resolve a country segment — conservative keep.
            return true;
        }

        return $this->normalizeCountry($rawCountry)['is_tier4'];
    }

    /**
     * Last comma-separated, trimmed segment of a `location_details[].name`.
     *
     * @return string|null  null if input is empty/unparseable.
     */
    public function extractCountrySegment(?string $name): ?string
    {
        if ($name === null) {
            return null;
        }
        $parts = array_values(array_filter(
            array_map('trim', explode(',', $name)),
            fn ($p) => $p !== '',
        ));

        return $parts === [] ? null : end($parts);
    }

    /**
     * Normalize a raw country string into {canonical, is_tier4}.
     *
     * For unknown values, returns the cleaned-up string with case preserved
     * and is_tier4=false. Returns ['canonical' => null, 'is_tier4' => false]
     * for null / empty / whitespace-only / digits-only input.
     *
     * @return array{canonical: ?string, is_tier4: bool}
     */
    public function normalizeCountry(?string $raw): array
    {
        if ($raw === null) {
            return ['canonical' => null, 'is_tier4' => false];
        }

        $s = $raw;

        if (class_exists(Normalizer::class)) {
            $normalized = Normalizer::normalize($s, Normalizer::FORM_C);
            if ($normalized !== false) {
                $s = $normalized;
            }
        }

        $s = preg_replace('/\s+/u', ' ', $s) ?? $s;
        $s = trim($s);

        if ($s === '') {
            return ['canonical' => null, 'is_tier4' => false];
        }

        // Strip leading postal-code prefix (e.g. "2220 Hungary" → "Hungary").
        $stripped = preg_replace('/^\d+\s+/', '', $s) ?? $s;
        if ($stripped === '') {
            return ['canonical' => null, 'is_tier4' => false];
        }

        $key = mb_strtolower($stripped, 'UTF-8');

        if (isset($this->aliasToCanonical[$key])) {
            return ['canonical' => $this->aliasToCanonical[$key], 'is_tier4' => true];
        }

        // Unknown — return cleaned-up form (case preserved).
        return ['canonical' => $stripped, 'is_tier4' => false];
    }
}
