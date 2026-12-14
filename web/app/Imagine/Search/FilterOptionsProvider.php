<?php

namespace App\Imagine\Search;

use Illuminate\Support\Facades\Cache;
use PDO;

/**
 * Per-request options bundle for the FE-5 filter UI. Returns the visible
 * options for every multi-select / typeahead-seeded axis in one struct
 * the controller folds into Inertia props.
 *
 * Two kinds of options:
 *
 *   STATIC — defined in code: seniority enum, work_mode buckets, role
 *   top-levels with names (per docs/reference/job-taxonomy.md), the
 *   default-visible 19 languages (per docs/reference/languages.md).
 *   These are stable across crawls; embedding them avoids a DB hit.
 *
 *   DYNAMIC — fetched from the active canonical corpus (`is_canonical=1
 *   AND is_polluted=0 AND is_deleted=0`): industries top N, countries
 *   top N. These reflect the current snapshot's distribution and update
 *   when bin/refresh.sh runs.
 *
 * No filtering by the candidate's current filter state is performed
 * here — the option list is corpus-wide so candidates see the full
 * universe of valid picks at every interaction.
 */
final class FilterOptionsProvider
{
    /**
     * Seniority enum values from the listings API. Order is the
     * candidate-natural progression intern → cxo.
     *
     * @var list<array{value: string, label: string}>
     */
    public const SENIORITY = [
        ['value' => 'internship', 'label' => 'Internship'],
        ['value' => 'entry_level', 'label' => 'Entry level'],
        ['value' => 'associate', 'label' => 'Associate'],
        ['value' => 'mid_senior', 'label' => 'Mid-senior'],
        ['value' => 'senior', 'label' => 'Senior'],
        ['value' => 'director', 'label' => 'Director'],
        ['value' => 'vice_president', 'label' => 'Vice president'],
        ['value' => 'cxo', 'label' => 'C-level'],
    ];

    /**
     * Work-mode 2-bucket overlay per T15. The portal's three-value enum
     * (`on_site`/`remote`/`hybrid`) collapses to two user-facing buckets
     * — `on_site` matches on_site∪hybrid, `remote` matches remote∪hybrid.
     *
     * @var list<array{value: string, label: string}>
     */
    public const WORK_MODE_BUCKETS = [
        ['value' => 'on_site', 'label' => 'On-site (incl. hybrid)'],
        ['value' => 'remote', 'label' => 'Remote (may incl. hybrid)'],
    ];

    /**
     * 22 top-level role categories from docs/reference/job-taxonomy.md.
     * Numeric ids match the `role_top_level` column.
     *
     * @var list<array{value: int, label: string}>
     */
    public const ROLE_TOP_LEVELS = [
        ['value' => 1, 'label' => 'Software & Data Engineering'],
        ['value' => 2, 'label' => 'Data & Analytics'],
        ['value' => 3, 'label' => 'Industrial / Manufacturing Engineering'],
        ['value' => 4, 'label' => 'Sales / Account Management'],
        ['value' => 5, 'label' => 'Customer Service & Support'],
        ['value' => 6, 'label' => 'Marketing & Product Management'],
        ['value' => 7, 'label' => 'General / Cross-Functional Management'],
        ['value' => 8, 'label' => 'Insurance & Compliance'],
        ['value' => 9, 'label' => 'Category Management / Buying'],
        ['value' => 10, 'label' => 'Retail Sales (in-store)'],
        ['value' => 11, 'label' => 'Retail Management (store/branch)'],
        ['value' => 12, 'label' => 'Postal Delivery'],
        ['value' => 13, 'label' => 'Driver / Heavy Goods / Logistics Field'],
        ['value' => 14, 'label' => 'Warehouse & Inventory Operations'],
        ['value' => 15, 'label' => 'Automotive Service / Vehicle Repair'],
        ['value' => 16, 'label' => 'Healthcare'],
        ['value' => 17, 'label' => 'Project Management'],
        ['value' => 18, 'label' => 'Consulting'],
        ['value' => 19, 'label' => 'Finance & Accounting / Controlling'],
        ['value' => 20, 'label' => 'Creative / Media / Content'],
        ['value' => 21, 'label' => 'Facilities & Security'],
        ['value' => 22, 'label' => 'HR / People Operations'],
    ];

    /**
     * Default-visible 19 languages per docs/reference/languages.md +
     * pipeline/lang_phase1_filter_list.py calibration. Ordered by
     * records-as-required descending.
     *
     * @var list<array{value: string, label: string}>
     */
    public const LANGUAGES_DEFAULT_VISIBLE = [
        ['value' => 'de', 'label' => 'German'],
        ['value' => 'en', 'label' => 'English'],
        ['value' => 'fr', 'label' => 'French'],
        ['value' => 'es', 'label' => 'Spanish'],
        ['value' => 'nl', 'label' => 'Dutch'],
        ['value' => 'it', 'label' => 'Italian'],
        ['value' => 'pl', 'label' => 'Polish'],
        ['value' => 'hu', 'label' => 'Hungarian'],
        ['value' => 'cs', 'label' => 'Czech'],
        ['value' => 'ro', 'label' => 'Romanian'],
        ['value' => 'pt', 'label' => 'Portuguese'],
        ['value' => 'fi', 'label' => 'Finnish'],
        ['value' => 'sv', 'label' => 'Swedish'],
        ['value' => 'el', 'label' => 'Greek'],
        ['value' => 'sk', 'label' => 'Slovak'],
        ['value' => 'da', 'label' => 'Danish'],
        ['value' => 'no', 'label' => 'Norwegian'],
        ['value' => 'bg', 'label' => 'Bulgarian'],
        ['value' => 'hr', 'label' => 'Croatian'],
    ];

    /** Memoized per-instance to avoid re-running `SELECT MAX(created_at)` for every cache key. */
    private ?int $cachedAnchor = null;

    public function __construct(
        private readonly PDO $pdo,
        private readonly QueryBuilder $queryBuilder = new QueryBuilder,
    ) {}

    /**
     * @param  FilterState|null  $state  The current candidate filter state.
     *                                   When provided, axis-option counts
     *                                   reflect "how many results if you
     *                                   also picked this option" given
     *                                   the rest of the filter set. When
     *                                   null, returns the static option
     *                                   lists with no counts (used in
     *                                   tests).
     * @param  int|null  $totalForState  The current result count under
     *                                   $state. Used to fill the count
     *                                   for currently-checked language
     *                                   options — they show the live
     *                                   result count so the displayed
     *                                   number matches what the candidate
     *                                   sees. When null, checked options
     *                                   show 0.
     * @return array{
     *   seniority: list<array{value: string, label: string, count?: int}>,
     *   work_mode_buckets: list<array{value: string, label: string}>,
     *   roles_top_level: list<array{value: int, label: string, count?: int}>,
     *   languages: list<array{value: string, label: string, count?: int, count_kind?: string}>,
     *   industries: list<array{value: string, count: int}>,
     *   countries: list<array{value: string, count: int}>,
     *   cities: list<array{value: string, lat: float, lng: float, country: string, area_type: string}>,
     *   tech_terms: list<array{value: string, category: string}>,
     *   tech_relationships: array<string, list<string>>,
     *   t19_available: bool
     * }
     */
    public function options(?FilterState $state = null, ?int $totalForState = null): array
    {
        return [
            'seniority' => $this->withListingColumnCounts(self::SENIORITY, 'seniority', 'l.seniority', $state),
            'work_mode_buckets' => self::WORK_MODE_BUCKETS,
            'roles_top_level' => $this->withListingColumnCounts(self::ROLE_TOP_LEVELS, 'roles_top_level', 'l.role_top_level', $state),
            'languages' => $this->withLanguageCounts(self::LANGUAGES_DEFAULT_VISIBLE, $state, $totalForState),
            'industries' => $this->topIndustries($state),
            'countries' => $this->topCountries($state),
            'cities' => $this->topCities(),
            'tech_terms' => $this->techTerms(),
            // Static parent→sister map (#113). Drives the candidate-facing
            // "Excluding Java also hides …" hint client-side; same source of
            // truth the QueryBuilder expansion uses.
            'tech_relationships' => TechRelationships::map(),
            't19_available' => $this->t19Available(),
        ];
    }

    /**
     * Annotate a static option list (e.g. SENIORITY, ROLE_TOP_LEVELS)
     * with dynamic counts that reflect the candidate's active filter
     * state. Each option's count = "how many results if I picked just
     * this single value" — same semantic as country/industry counts.
     *
     * No-ops when $state is null (test / tooling path).
     *
     * @param  list<array{value: int|string, label: string}>  $staticOptions
     * @return list<array{value: int|string, label: string, count?: int}>
     */
    private function withListingColumnCounts(array $staticOptions, string $axis, string $columnExpr, ?FilterState $state): array
    {
        if ($state === null) {
            return $staticOptions;
        }

        $fw = $this->queryBuilder->buildFromAndWhere($state, excludeAxis: $axis);
        $sql = 'SELECT '.$columnExpr.' AS value, COUNT(DISTINCT l.id) AS count '
            .$fw['from'].' '
            .'WHERE '.$fw['where'].' '
            .'  AND '.$columnExpr.' IS NOT NULL '
            .'GROUP BY '.$columnExpr;

        $counts = [];
        $stmt = $this->pdo->prepare($sql);
        $stmt->execute($fw['bindings']);
        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
        if (is_array($rows)) {
            foreach ($rows as $row) {
                $value = $row['value'] ?? null;
                $count = $row['count'] ?? null;
                if ($value !== null && is_numeric($count)) {
                    $counts[(string) $value] = (int) $count;
                }
            }
        }

        $out = [];
        foreach ($staticOptions as $opt) {
            $opt['count'] = $counts[(string) $opt['value']] ?? 0;
            $out[] = $opt;
        }

        return $out;
    }

    /**
     * Annotate the static languages list with counts under "Path 1"
     * semantic — the count visible next to each language reads:
     *
     *   - CHECKED option Y: current result count (= what §03 Results
     *     shows). Eliminates the "checked English shows 13,281 while
     *     §03 shows 3,609" mismatch that surfaced when single-language
     *     selection collapsed to opt-out under click-aligned semantics.
     *   - UNCHECKED option X: result count if X is added to the
     *     candidate's set. Click-aligned for the common path.
     *
     * Why this asymmetry: language uses set-subset semantics
     * (`requires ⊆ speaks`) plus the explicit `[]` opt-out sentinel.
     * Pure click-aligned reads work fine for unchecked options but
     * produce a counter-intuitive number for the singly-checked case
     * because removing the last language jumps into opt-out (~13k).
     * The other axes don't need this special-casing because they have
     * no opt-out sentinel.
     *
     * Implementation: one SQL pass over per-listing required-languages
     * (filtered by every axis except languages) feeds a single PHP
     * loop. Per listing, the delta D = required \ current dictates
     * which unchecked option(s) the listing passes when added:
     *   - |D| = 0 → passes for every unchecked X.
     *   - |D| = 1, D = {Z} → passes only for X = Z.
     *   - |D| ≥ 2 → no single add covers the gap.
     * Checked options skip the per-listing loop — their count is filled
     * directly from $totalForState (already computed by SearchService).
     *
     * Cache: per (snapshot + non-language state hash + sorted current
     * language set + option list). Total result count is NOT in the
     * cache key — it's consumed only at fill-in time.
     *
     * @param  list<array{value: string, label: string}>  $staticOptions
     * @return list<array{value: string, label: string, count?: int}>
     */
    private function withLanguageCounts(array $staticOptions, ?FilterState $state, ?int $totalForState): array
    {
        if ($state === null) {
            return $staticOptions;
        }

        $current = $state->languages ?? [];
        sort($current);
        $currentSet = array_fill_keys($current, true);

        $anchor = $this->snapshotAnchorTs() ?? 0;
        $stateKey = md5($this->stateSignatureWithoutLanguages($state));
        $optsKey = md5(implode('|', array_map(fn ($o) => (string) $o['value'], $staticOptions)));
        $cacheKey = sprintf(
            'filter_options:lang_uncheckedaddcounts:v2:%d:%s:%s:%s',
            $anchor,
            $stateKey,
            implode(',', $current),
            $optsKey,
        );

        $uncheckedAddCounts = Cache::remember($cacheKey, self::CITIES_CACHE_TTL_SECONDS, function () use ($state, $staticOptions, $current) {
            return $this->computeUncheckedLanguageAddCounts($state, $staticOptions, $current);
        });

        $optOut = $current === [];
        $total = $totalForState ?? 0;

        $out = [];
        foreach ($staticOptions as $opt) {
            $value = (string) $opt['value'];
            if (isset($currentSet[$value])) {
                // CHECKED: show current result count — matches §03.
                $opt['count'] = $total;
                $opt['count_kind'] = 'absolute';
            } else {
                $addCount = $uncheckedAddCounts[$value] ?? 0;
                if ($optOut) {
                    // From opt-out, clicking an unchecked option NARROWS
                    // (set goes [] → {X}). Show the absolute count the
                    // candidate would land on — a delta would read as
                    // negative and be misleading.
                    $opt['count'] = $addCount;
                    $opt['count_kind'] = 'absolute';
                } else {
                    // From any non-empty state, adding X BROADENS. Show
                    // the delta (extra unlocked) so the candidate can see
                    // which language is the strongest lever.
                    $opt['count'] = $addCount - $total;
                    $opt['count_kind'] = 'delta';
                }
            }
            $out[] = $opt;
        }

        return $out;
    }

    /**
     * For every UNCHECKED option X, compute: how many listings would
     * pass the language filter if X were added to the candidate's
     * current language set. Checked options are skipped — their counts
     * come from the controller-provided total in withLanguageCounts.
     *
     * @param  list<array{value: string, label: string}>  $staticOptions
     * @param  list<string>  $current  Currently-checked languages.
     * @return array<string, int> language code → count after adding it
     */
    private function computeUncheckedLanguageAddCounts(FilterState $state, array $staticOptions, array $current): array
    {
        $fw = $this->queryBuilder->buildFromAndWhere($state, excludeAxis: 'languages');
        $sql = 'WITH base AS (SELECT l.id AS lid '.$fw['from'].' WHERE '.$fw['where'].') '
            ."SELECT base.lid, GROUP_CONCAT(ll.language, ',') AS req_csv "
            .'FROM base LEFT JOIN listing_languages ll ON ll.listing_id = base.lid '
            .'GROUP BY base.lid';

        $stmt = $this->pdo->prepare($sql);
        $stmt->execute($fw['bindings']);

        $currentSet = array_fill_keys($current, true);
        $optionValues = array_map(fn ($o) => (string) $o['value'], $staticOptions);
        $uncheckedOptions = array_values(array_filter($optionValues, fn ($v) => ! isset($currentSet[$v])));
        $counts = array_fill_keys($uncheckedOptions, 0);

        while (($row = $stmt->fetch(PDO::FETCH_ASSOC)) !== false) {
            $reqCsv = $row['req_csv'] ?? null;
            $req = ($reqCsv === null || $reqCsv === '')
                ? []
                : explode(',', (string) $reqCsv);

            // delta = required \ current
            $delta = [];
            foreach ($req as $lang) {
                if (! isset($currentSet[$lang])) {
                    $delta[$lang] = true;
                }
            }
            $deltaSize = count($delta);

            if ($deltaSize === 0) {
                // Already passes (req ⊆ current). Adding any unchecked X
                // keeps it passing (req ⊆ current ⊆ current ∪ {X}).
                foreach ($uncheckedOptions as $X) {
                    $counts[$X]++;
                }
            } elseif ($deltaSize === 1) {
                $X = array_key_first($delta);
                if (isset($counts[$X])) {
                    $counts[$X]++;
                }
            }
            // deltaSize >= 2: no single unchecked add covers the gap.
        }

        return $counts;
    }

    /**
     * Serialize the filter state minus the languages axis for cache-key
     * derivation. Two FilterStates that differ only in languages share
     * the same per-listing CSV computation, but get different cache
     * entries via the sorted-current-languages suffix.
     */
    private function stateSignatureWithoutLanguages(FilterState $state): string
    {
        $arr = $state->toArray();
        unset($arr['languages']);

        return serialize($arr);
    }

    /**
     * Whether any T19 column carries data on the active canonical corpus.
     * Drives the empty-state-graceful hint per v1-frontend-plan.md
     * decision C — toggles render either way, but the "(data lands when
     * #57 ships)" caption only appears when this is false.
     */
    private function t19Available(): bool
    {
        $anchor = $this->snapshotAnchorTs() ?? 0;
        $key = "filter_options:t19_available:v1:{$anchor}";

        return (bool) Cache::remember($key, self::CITIES_CACHE_TTL_SECONDS, function (): bool {
            $sql = <<<'SQL'
                SELECT EXISTS(
                    SELECT 1 FROM listings
                    WHERE is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0
                      AND (apply_gate IS NOT NULL OR sponsorship IS NOT NULL OR relocation IS NOT NULL)
                    LIMIT 1
                ) AS available
            SQL;

            $stmt = $this->pdo->query($sql);
            if ($stmt === false) {
                return false;
            }
            $row = $stmt->fetch(PDO::FETCH_ASSOC);

            return is_array($row) && (int) ($row['available'] ?? 0) === 1;
        });
    }

    /**
     * Top 30 industry tags. Counts respect the candidate's active filter
     * state except for the `industries` axis itself (so each row reads
     * as "if I also pick this industry, how many results would I see?").
     *
     * @return list<array{value: string, count: int}>
     */
    private function topIndustries(?FilterState $state): array
    {
        if ($state === null) {
            // Fallback: corpus-wide absolute counts. Used by tests and
            // tooling that have no candidate context.
            $sql = 'SELECT oit.tag AS value, COUNT(DISTINCT l.id) AS count '
                .'FROM organization_industry_tags oit '
                .'JOIN listings l ON l.organization_id = oit.organization_id '
                .'WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0 '
                .'GROUP BY oit.tag ORDER BY count DESC, value ASC LIMIT 30';

            return $this->fetchValueCount($sql, []);
        }

        $fw = $this->queryBuilder->buildFromAndWhere($state, excludeAxis: 'industries');
        $sql = 'SELECT oit.tag AS value, COUNT(DISTINCT l.id) AS count '
            .$fw['from'].' '
            .'JOIN organization_industry_tags oit ON oit.organization_id = l.organization_id '
            .'WHERE '.$fw['where'].' '
            .'GROUP BY oit.tag '
            .'ORDER BY count DESC, value ASC '
            .'LIMIT 30';

        return $this->fetchValueCount($sql, $fw['bindings']);
    }

    /**
     * Top 25 country tags. Counts respect the candidate's active filter
     * state except for `countries` and `country_radius` (since both
     * axes target the same geographic concern — excluding only one
     * would constrain the other axis's choices misleadingly).
     *
     * @return list<array{value: string, count: int}>
     */
    private function topCountries(?FilterState $state): array
    {
        if ($state === null) {
            $sql = 'SELECT loc.country AS value, COUNT(DISTINCT l.id) AS count '
                .'FROM locations loc '
                .'JOIN listings l ON l.id = loc.listing_id '
                .'WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0 '
                ."  AND loc.country IS NOT NULL AND loc.country != '' "
                .'GROUP BY loc.country ORDER BY count DESC, value ASC LIMIT 25';

            return $this->fetchValueCount($sql, []);
        }

        // Clear country_radius so the geographic-sibling axis doesn't
        // narrow the per-country counts. (`excludeAxis` only handles
        // one axis at a time.)
        $stateForCountries = $this->withCountryRadiusCleared($state);
        $fw = $this->queryBuilder->buildFromAndWhere($stateForCountries, excludeAxis: 'countries');

        // Mirror clauseCountries: only count is_searchable locations,
        // so this number matches what the candidate sees after click.
        $sql = 'SELECT loc.country AS value, COUNT(DISTINCT l.id) AS count '
            .$fw['from'].' '
            .'JOIN locations loc ON loc.listing_id = l.id '
            .'WHERE '.$fw['where'].' '
            .'  AND loc.is_searchable = 1 '
            ."  AND loc.country IS NOT NULL AND loc.country != '' "
            .'GROUP BY loc.country '
            .'ORDER BY count DESC, value ASC '
            .'LIMIT 25';

        return $this->fetchValueCount($sql, $fw['bindings']);
    }

    /**
     * Return a copy of $state with `country_radius` set to null. Used by
     * `topCountries()` so per-country counts aren't constrained by a
     * sibling-axis (city-radius) narrowing.
     */
    private function withCountryRadiusCleared(FilterState $state): FilterState
    {
        return $state->with(['country_radius' => null]);
    }

    /** Default radius used to compute typeahead counts so they match the value the candidate gets on click. Mirrors FilterCountry.vue's `km ?? 50`. */
    private const TYPEAHEAD_RADIUS_KM = 50.0;

    /** Cache TTL for the typeahead city list. The snapshot-anchor part of the cache key invalidates whenever the corpus refreshes; this is just an upper bound. */
    private const CITIES_CACHE_TTL_SECONDS = 86_400;

    /**
     * Top 200 cities by 50 km radius listing count, restricted to area_types
     * where a radius slider is meaningful per [T18](docs/v1-design-log.md#t18--locationtype-design-pass)
     * — locality + postal_town + sublocality_* + neighborhood. Each row
     * carries lat/lng so the frontend can write country_radius without
     * a second round-trip.
     *
     * Counts are NOT exposed externally: making them filter-state-aware
     * (so they'd match the post-click result count) would require a
     * Haversine + filter-clause join per page load that's too expensive
     * to recompute per filter change. The internal SQL still uses radius
     * counts to order/limit the top 200, but the public shape carries
     * only name/lat/lng/country/area_type.
     *
     * Cost: ~700 ms cold (bounding-box + Haversine across the locations
     * table). Cached via Laravel's `database` store keyed on the snapshot
     * anchor so re-loads after `bin/refresh.sh` recompute exactly once.
     * The list itself is filter-state-independent — it's just the
     * "selectable city universe" — so caching on snapshot alone is sound.
     *
     * @return list<array{value: string, lat: float, lng: float, country: string, area_type: string}>
     */
    private function topCities(): array
    {
        $anchor = $this->snapshotAnchorTs() ?? 0;
        $key = "filter_options:cities:v2:{$anchor}";

        $cached = Cache::get($key);
        if (is_array($cached)) {
            return $cached;
        }

        $rows = $this->computeTopCities();
        Cache::put($key, $rows, self::CITIES_CACHE_TTL_SECONDS);

        return $rows;
    }

    /**
     * @return list<array{value: string, lat: float, lng: float, country: string, area_type: string}>
     */
    private function computeTopCities(): array
    {
        // Two CTEs:
        //   - city_seeds: the 600 most-tagged city centroids (locality-shaped
        //     area types only). Wider than the final 200 because some
        //     small-tag cities pick up many neighbors via the 50 km radius.
        //   - active_locations: every (listing_id, lat, lon) where the
        //     listing is in the active canonical corpus.
        // The outer query joins each city to the active locations with a
        // bounding-box pre-filter (±0.5° lat / ±0.8° lon ≈ ±55-90 km),
        // then an exact Haversine cap. COUNT(DISTINCT listing_id) gives
        // the same value the search-time radius filter returns.
        $sql = <<<'SQL'
            WITH city_seeds AS (
                SELECT loc.name, loc.lat, loc.lon, loc.country, loc.area_type, COUNT(DISTINCT l.id) AS exact_count
                FROM locations loc
                JOIN listings l ON l.id = loc.listing_id
                WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0
                  AND loc.area_type IN ('locality', 'postal_town', 'sublocality_level_1', 'sublocality_level_2', 'neighborhood')
                  AND loc.lat IS NOT NULL AND loc.lon IS NOT NULL
                GROUP BY loc.name, loc.lat, loc.lon, loc.country, loc.area_type
                ORDER BY exact_count DESC
                LIMIT 600
            ),
            active_locations AS (
                SELECT loc.listing_id, loc.lat, loc.lon
                FROM locations loc
                JOIN listings l ON l.id = loc.listing_id
                WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0
                  AND loc.lat IS NOT NULL AND loc.lon IS NOT NULL
            )
            SELECT c.name AS value,
                   c.lat,
                   c.lon AS lng,
                   COALESCE(c.country, '') AS country,
                   c.area_type,
                   COUNT(DISTINCT al.listing_id) AS count
            FROM city_seeds c
            LEFT JOIN active_locations al ON
                al.lat BETWEEN c.lat - 0.5 AND c.lat + 0.5
                AND al.lon BETWEEN c.lon - 0.8 AND c.lon + 0.8
                AND :earth_radius_km * acos(MIN(1.0, MAX(-1.0,
                    cos(radians(c.lat)) * cos(radians(al.lat)) *
                    cos(radians(al.lon) - radians(c.lon)) +
                    sin(radians(c.lat)) * sin(radians(al.lat))
                ))) <= :radius_km
            GROUP BY c.name, c.lat, c.lon, c.country, c.area_type
            ORDER BY count DESC, value ASC
            LIMIT 200
        SQL;

        $stmt = $this->pdo->prepare($sql);
        $stmt->execute([
            ':earth_radius_km' => 6371.0,
            ':radius_km' => self::TYPEAHEAD_RADIUS_KM,
        ]);
        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
        if (! is_array($rows)) {
            return [];
        }

        $out = [];
        foreach ($rows as $row) {
            $value = $row['value'] ?? null;
            $lat = $row['lat'] ?? null;
            $lng = $row['lng'] ?? null;
            $country = $row['country'] ?? '';
            $areaType = $row['area_type'] ?? null;
            if (is_string($value) && is_numeric($lat) && is_numeric($lng) && is_string($areaType)) {
                $out[] = [
                    'value' => $value,
                    'lat' => (float) $lat,
                    'lng' => (float) $lng,
                    'country' => is_string($country) ? $country : '',
                    'area_type' => $areaType,
                ];
            }
        }

        return $out;
    }

    /**
     * Corpus-wide `MAX(created_at)` over the active set. Used as a cache-
     * key fragment so any DB refresh (which lifts the anchor) invalidates
     * the cached city list automatically.
     */
    private function snapshotAnchorTs(): ?int
    {
        if ($this->cachedAnchor !== null) {
            return $this->cachedAnchor;
        }
        $stmt = $this->pdo->query(
            'SELECT MAX(created_at) AS anchor FROM listings '
            .'WHERE is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0'
        );
        if ($stmt === false) {
            return null;
        }
        $row = $stmt->fetch(PDO::FETCH_ASSOC);
        if (is_array($row) && isset($row['anchor'])) {
            $this->cachedAnchor = (int) $row['anchor'];

            return $this->cachedAnchor;
        }

        return null;
    }

    /**
     * Full canonical tech term vocabulary (389 entries). Sent verbatim
     * so the per-session typeahead can match without per-keystroke XHR.
     * Each entry carries its category for grouped suggestion rendering.
     *
     * @return list<array{value: string, category: string}>
     */
    private function techTerms(): array
    {
        $anchor = $this->snapshotAnchorTs() ?? 0;
        $key = "filter_options:tech_terms:v1:{$anchor}";

        $cached = Cache::get($key);
        if (is_array($cached)) {
            return $cached;
        }

        $stmt = $this->pdo->query('SELECT canonical_name AS value, category FROM tech_terms ORDER BY canonical_name ASC');
        if ($stmt === false) {
            return [];
        }
        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
        if (! is_array($rows)) {
            return [];
        }

        $out = [];
        foreach ($rows as $row) {
            $value = $row['value'] ?? null;
            $category = $row['category'] ?? null;
            if (is_string($value) && is_string($category)) {
                $out[] = ['value' => $value, 'category' => $category];
            }
        }

        Cache::put($key, $out, self::CITIES_CACHE_TTL_SECONDS);

        return $out;
    }

    /**
     * @param  list<mixed>  $bindings
     * @return list<array{value: string, count: int}>
     */
    private function fetchValueCount(string $sql, array $bindings): array
    {
        $stmt = $this->pdo->prepare($sql);
        if ($stmt === false) {
            return [];
        }
        $stmt->execute($bindings);
        $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
        if (! is_array($rows)) {
            return [];
        }

        $out = [];
        foreach ($rows as $row) {
            $value = $row['value'] ?? null;
            $count = $row['count'] ?? null;
            if (is_string($value) && is_numeric($count) && (int) $count > 0) {
                $out[] = ['value' => $value, 'count' => (int) $count];
            }
        }

        return $out;
    }
}
