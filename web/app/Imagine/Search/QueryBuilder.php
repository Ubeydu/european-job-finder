<?php

namespace App\Imagine\Search;

/**
 * Translates FilterState into parameterized SQLite queries against the V1
 * substrate (`listings` + `organizations` + side tables) with optional FTS5
 * trigram-tokenized free-text search.
 *
 * Per docs/search-architecture.md, the hybrid model has two layers:
 *
 *   Layer 1 (SQL) — structured filters narrow the corpus.
 *   Layer 2 (FTS5) — free-text MATCH against TWO indexes, rank-blended:
 *     - listings_fts_word (unicode61, word-bounded) — tier 1
 *     - listings_fts      (trigram, substring-bridging) — tier 2
 *     Each listing appears in exactly one tier (tier-1 wins ties). Both
 *     tiers use column-weighted bm25(20, 1, 5) (title/description/org).
 *     Strict tier ordering — every tier-1 hit ranks above every tier-2
 *     hit — falls out of `CompositeScorer`'s freetext component adding
 *     a large fixed bonus to tier-1 (#116, follow-up to #107).
 *
 * Layer 1 always runs; Layer 2 runs only when `query` is non-empty. Both
 * layers compose via a derived-table join on rowid.
 *
 * Architectural notes:
 *   - All filter axes use EXISTS-subquery composition rather than direct
 *     joins. This keeps WHERE-clause composition order-independent and
 *     avoids row multiplication from one-to-many joins (a job has many
 *     locations, many languages, many tech terms).
 *   - Baseline corpus filter (`is_canonical=1 AND is_polluted=0 AND
 *     is_deleted=0`) is always applied. It's not a candidate-facing
 *     filter; it's the substrate's "what's visible" gate.
 *   - No ORDER BY / LIMIT / OFFSET in the SELECT — the composite scorer
 *     (CompositeScorer) sorts in PHP after scoring all matching rows;
 *     paginator slices the sorted list. This keeps the substrate
 *     decoupled from ranking choices.
 *   - HintsEngine asks for COUNT(*) with one axis removed
 *     (`buildCountWithoutAxis`) — same WHERE composition with the named
 *     axis skipped.
 *
 * BM25 column weights are: title=20.0, description_text=1.0,
 * indexed_org_name=5.0 (per search-architecture.md §3 — title-heavy to
 * keep description-only matches honest but not dominant).
 *
 * Country radius: SQLite math functions ARE available on the deployment
 * (verified 2026-05-12 via `acos(0.5)` returning π/3). Haversine is
 * computed inline using Earth radius 6371 km.
 */
final class QueryBuilder
{
    private const EARTH_RADIUS_KM = 6371.0;

    /**
     * BM25 column weights for `bm25(listings_fts_*, ?, ?, ?)`. Positional;
     * applied identically to both the unicode61 and trigram indexes.
     */
    private const BM25_WEIGHTS = [20.0, 1.0, 5.0];

    /**
     * Axes the QueryBuilder knows how to translate to SQL. Order doesn't
     * matter (each is an independent EXISTS / column-compare). Used by
     * `buildCountWithoutAxis` to validate the excluded-axis name.
     *
     * @var list<string>
     */
    private const KNOWN_FILTER_AXES = [
        'countries', 'country_radius', 'languages',
        'years_max', 'roles_top_level',
        'tech_include', 'tech_exclude',
        'seniority', 'work_mode_buckets',
        'salary_min_cents', 'equity_only',
        'industries', 'companies',
        'company_types', 'imagine_top_choice_only',
        'posted_after_unix_ts',
        't19_apply_gate_open_only', 't19_sponsoring_only', 't19_relocation_provided_only',
    ];

    /**
     * Public accessor for the filter-axis whitelist. Used by HintsEngine
     * to intersect with `FilterState::explicitAxes()` — only axes that
     * QueryBuilder knows how to selectively drop can be probed for
     * counterfactual hints.
     *
     * @return list<string>
     */
    public static function knownAxes(): array
    {
        return self::KNOWN_FILTER_AXES;
    }

    /**
     * Build the result-page SELECT.
     *
     * Returns: ['sql' => string, 'bindings' => list<mixed>]
     *
     * The SELECT returns one row per matching listing with an enumerated
     * subset of `listings.*` columns + selected `organizations.*` columns
     * + (optional) bm25 score column `fts_score` when a free-text query
     * is active. Two derived columns:
     *
     *   - description_preview  — SUBSTR(description_text, 1, 500). The
     *     ResultCard preview is ~320 chars so 500 gives slack for word-
     *     boundary trim.
     *   - description_text_len — LENGTH(description_text). The composite
     *     scorer's description_quality component reads this length-only
     *     signal; the full body is never loaded in the bulk SELECT.
     *
     * Why curated columns + derived `_preview`/`_len`: at ~12k matching
     * rows × ~10 KB description_text avg the raw `l.*` payload exceeds
     * PHP's default 128 MB memory_limit. The scorer's
     * description_quality is a length-only check, so we never need the
     * body during scoring. The preview is short enough that bulk loads
     * stay well under budget.
     *
     * The composite scorer fetches related-table data (languages, tech)
     * separately if needed — for V1's scoring components, the main row
     * + FilterState are sufficient (Layer-1 filtering already enforces
     * set-subset and inclusion semantics).
     *
     * @return array{sql: string, bindings: list<mixed>}
     */
    public function buildSelect(FilterState $state): array
    {
        [$whereSql, $whereBindings] = $this->whereClauses($state);
        [$fromSql, $fromBindings, $hasFts] = $this->fromAndFts($state);

        $select = [
            'l.id',
            'l.organization_id',
            'l.title',
            'l.url',
            'l.created_at',
            'l.description_last_updated_at',
            'l.posted_at',
            'l.has_description',
            'l.seniority',
            'l.work_mode',
            'l.primary_language',
            'l.skills',
            'l.job_functions',
            'l.extracted_years_min',
            'l.extracted_years_max',
            'l.extracted_years_role_specific',
            'l.role_top_level',
            'l.role_leaf',
            'l.role_path',
            'l.role_confidence',
            'l.dedup_canonical_id',
            'l.cluster_size',
            'l.is_canonical',
            'l.cluster_strategy',
            'l.comp_min_cents',
            'l.comp_max_cents',
            'l.comp_currency',
            'l.comp_period',
            'l.comp_offers_equity',
            'l.apply_gate',
            'l.sponsorship',
            'l.relocation',
            'l.ats_gate_suspected',
            'SUBSTR(l.description_text, 1, 500) AS description_preview',
            'LENGTH(l.description_text) AS description_text_len',
            // Primary display location per docs/v1-design-log.md T18 chip-priority:
            // pick the most specific is_searchable location row for the listing.
            // Returns NULL when the listing has no searchable location entry
            // (fail-safe: ResultCard renders no chip when null).
            "(SELECT loc.name FROM locations loc
              WHERE loc.listing_id = l.id AND loc.is_searchable = 1
              ORDER BY (CASE loc.area_type
                WHEN 'locality' THEN 1
                WHEN 'postal_town' THEN 2
                WHEN 'sublocality_level_1' THEN 3
                WHEN 'sublocality_level_2' THEN 4
                WHEN 'neighborhood' THEN 5
                WHEN 'administrative_area_level_3' THEN 6
                WHEN 'administrative_area_level_2' THEN 7
                WHEN 'administrative_area_level_1' THEN 8
                WHEN 'country' THEN 9
                WHEN 'continent' THEN 10
                WHEN 'global' THEN 11
                WHEN 'political' THEN 12
                ELSE 99 END) ASC,
                loc.id ASC
              LIMIT 1) AS primary_location",
            // Multi-country hint (#79). The chip above (`primary_location`)
            // is deliberately filter-UNAWARE (T18 priority): for the ~0.9%
            // of listings tagged across 2+ Tier-4 countries it can show a
            // country the candidate didn't filter on. Rather than make the
            // pick filter-aware (positional-binding blast radius across the
            // hot query — see findings.md §20), ResultCard / ClusterCard
            // render a soft "+N countries" hint from these two columns and
            // surface the filtered country client-side. Both are
            // placeholder-free, so the bindings array below is unchanged.
            // NULL/0 when the listing has no searchable location (the chip
            // is already absent there). GROUP_CONCAT's separator is ','
            // (a custom separator is disallowed with DISTINCT in SQLite).
            '(SELECT COUNT(DISTINCT loc.country) FROM locations loc
              WHERE loc.listing_id = l.id AND loc.is_searchable = 1) AS searchable_country_count',
            '(SELECT GROUP_CONCAT(DISTINCT loc.country) FROM locations loc
              WHERE loc.listing_id = l.id AND loc.is_searchable = 1) AS searchable_countries',
            'o.name AS organization_name',
            'o.slug AS organization_slug',
            'o.logo_url AS organization_logo_url',
            'o.head_count AS organization_head_count',
            'o.stage AS organization_stage',
        ];
        if ($hasFts) {
            $select[] = 'fts.fts_score';
            $select[] = 'fts.fts_tier';
        }

        $sql = 'SELECT '.implode(', ', $select).' '.$fromSql.' WHERE '.$whereSql;

        return ['sql' => $sql, 'bindings' => [...$fromBindings, ...$whereBindings]];
    }

    /**
     * Build the COUNT(*) query for the total matching count.
     *
     * @return array{sql: string, bindings: list<mixed>}
     */
    public function buildCount(FilterState $state): array
    {
        return $this->buildCountInternal($state, excludeAxis: null);
    }

    /**
     * Build the COUNT(*) query with one filter axis removed (for
     * HintsEngine counterfactuals: "removing X would unlock Y jobs").
     *
     * @param  string  $axis  Must be in KNOWN_FILTER_AXES. Throws otherwise.
     * @return array{sql: string, bindings: list<mixed>}
     */
    public function buildCountWithoutAxis(FilterState $state, string $axis): array
    {
        if (! in_array($axis, self::KNOWN_FILTER_AXES, true)) {
            throw new \InvalidArgumentException("Unknown filter axis: {$axis}");
        }

        return $this->buildCountInternal($state, excludeAxis: $axis);
    }

    /**
     * @return array{sql: string, bindings: list<mixed>}
     */
    private function buildCountInternal(FilterState $state, ?string $excludeAxis): array
    {
        [$whereSql, $whereBindings] = $this->whereClauses($state, $excludeAxis);
        [$fromSql, $fromBindings] = $this->fromAndFts($state);

        $sql = 'SELECT COUNT(*) AS total '.$fromSql.' WHERE '.$whereSql;

        return ['sql' => $sql, 'bindings' => [...$fromBindings, ...$whereBindings]];
    }

    /**
     * Compose the FROM and WHERE fragments for the given state, optionally
     * excluding one axis from the WHERE. Intended for callers that need to
     * compose grouped-count queries on top of the FilterState's active
     * filter set — e.g. FilterOptionsProvider, which computes dynamic
     * per-option counts that respect every other active narrowing.
     *
     * The returned `from` and `where` strings can be concatenated as
     * `SELECT … {from} WHERE {where}` with the bindings in order. The
     * caller is responsible for the SELECT list, any extra JOINs, GROUP BY,
     * ORDER BY, and LIMIT.
     *
     * @param  string|null  $excludeAxis  Name of an axis to omit from the
     *                                    WHERE (per KNOWN_FILTER_AXES).
     *                                    Null = include every active axis.
     * @return array{from: string, where: string, bindings: list<mixed>}
     */
    public function buildFromAndWhere(FilterState $state, ?string $excludeAxis = null): array
    {
        [$whereSql, $whereBindings] = $this->whereClauses($state, $excludeAxis);
        [$fromSql, $fromBindings] = $this->fromAndFts($state);

        return [
            'from' => $fromSql,
            'where' => $whereSql,
            'bindings' => [...$fromBindings, ...$whereBindings],
        ];
    }

    /**
     * FROM + (optional) FTS5 join. Free-text MATCH lives in a derived-table
     * subquery so the bm25 score can be aliased and joined on rowid.
     *
     * The derived table UNIONs two FTS5 indexes:
     *   - tier 1: `listings_fts_word` (unicode61) — word-bounded matches
     *   - tier 2: `listings_fts`      (trigram)   — substring-bridge matches
     *     deduped against tier 1 via NOT IN (so each listing appears once)
     *
     * Each index gets its own sanitized MATCH expression so the per-tokenizer
     * NEAR distance is correct (trigram NEAR(100) ≈ unicode61 NEAR(25);
     * see FtsQuerySanitizer). Both expressions are produced from the same
     * candidate input via the same Unicode word-token tokenizer, so token
     * shape is identical across indexes — only NEAR differs.
     *
     * Bindings are positional. Order of `?`:
     *   [bm25_title, bm25_desc, bm25_org, match_unicode61,   ← tier-1 SELECT
     *    bm25_title, bm25_desc, bm25_org, match_trigram,     ← tier-2 SELECT
     *    match_unicode61]                                    ← tier-2 NOT IN
     *
     * @return array{0: string, 1: list<mixed>, 2: bool} [sql, bindings, hasFts]
     */
    private function fromAndFts(FilterState $state): array
    {
        $hasFts = $state->query !== null && trim($state->query) !== '';

        if (! $hasFts) {
            return ['FROM listings l JOIN organizations o ON o.id = l.organization_id', [], false];
        }

        // Raw user input cannot go straight into MATCH — FTS5 parses it
        // as its own query language (`: / ( ) -` etc. crash the page).
        // FtsQuerySanitizer makes any string a safe quoted-literal
        // expression. See #63.
        $sanitizer = new FtsQuerySanitizer;
        $matchWord = $sanitizer->toMatchExpression((string) $state->query, FtsTokenizer::Unicode61);
        $matchTrigram = $sanitizer->toMatchExpression((string) $state->query, FtsTokenizer::Trigram);

        $sql = 'FROM listings l '
            .'JOIN organizations o ON o.id = l.organization_id '
            .'JOIN ('
            .'SELECT rowid, 1 AS fts_tier, bm25(listings_fts_word, ?, ?, ?) AS fts_score '
            .'FROM listings_fts_word WHERE listings_fts_word MATCH ? '
            .'UNION ALL '
            .'SELECT rowid, 2 AS fts_tier, bm25(listings_fts, ?, ?, ?) AS fts_score '
            .'FROM listings_fts WHERE listings_fts MATCH ? '
            .'AND rowid NOT IN (SELECT rowid FROM listings_fts_word WHERE listings_fts_word MATCH ?)'
            .') fts ON fts.rowid = l.id';

        $bindings = [
            ...self::BM25_WEIGHTS,
            $matchWord,
            ...self::BM25_WEIGHTS,
            $matchTrigram,
            $matchWord,
        ];

        return [$sql, $bindings, true];
    }

    /**
     * Compose the WHERE clauses for the given state, optionally excluding
     * one axis (used by HintsEngine).
     *
     * Always includes the baseline corpus filter. Each axis builder
     * returns null when the axis is inactive (avoids appending no-op AND
     * 1=1 noise).
     *
     * @return array{0: string, 1: list<mixed>} [sql, bindings]
     */
    private function whereClauses(FilterState $state, ?string $excludeAxis = null): array
    {
        $parts = [
            'l.is_canonical = 1',
            'l.is_polluted = 0',
            'l.is_deleted = 0',
        ];
        $bindings = [];

        foreach (self::KNOWN_FILTER_AXES as $axis) {
            if ($axis === $excludeAxis) {
                continue;
            }
            $clause = $this->clauseFor($axis, $state);
            if ($clause === null) {
                continue;
            }
            $parts[] = $clause[0];
            $bindings = [...$bindings, ...$clause[1]];
        }

        return [implode(' AND ', $parts), $bindings];
    }

    /**
     * Translate one axis into a WHERE fragment + bindings, or null if
     * the axis is inactive on $state.
     *
     * @return array{0: string, 1: list<mixed>}|null
     */
    private function clauseFor(string $axis, FilterState $state): ?array
    {
        return match ($axis) {
            'countries' => $this->clauseCountries($state),
            'country_radius' => $this->clauseCountryRadius($state),
            'languages' => $this->clauseLanguages($state),
            'years_max' => $this->clauseYearsMax($state),
            'roles_top_level' => $this->clauseRolesTopLevel($state),
            'tech_include' => $this->clauseTechInclude($state),
            'tech_exclude' => $this->clauseTechExclude($state),
            'seniority' => $this->clauseSeniority($state),
            'work_mode_buckets' => $this->clauseWorkMode($state),
            'salary_min_cents' => $this->clauseSalary($state),
            'equity_only' => $this->clauseEquity($state),
            'industries' => $this->clauseIndustries($state),
            'companies' => $this->clauseCompanies($state),
            'company_types' => $this->clauseCompanyTypes($state),
            'imagine_top_choice_only' => $this->clauseImagineTopChoice($state),
            'posted_after_unix_ts' => $this->clausePostedAfter($state),
            't19_apply_gate_open_only' => $this->clauseT19ApplyGate($state),
            't19_sponsoring_only' => $this->clauseT19Sponsoring($state),
            't19_relocation_provided_only' => $this->clauseT19Relocation($state),
        };
    }

    /**
     * Country filter — at least one searchable location entry matches.
     */
    private function clauseCountries(FilterState $state): ?array
    {
        if (empty($state->countries)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->countries));
        $sql = 'EXISTS (SELECT 1 FROM locations loc WHERE loc.listing_id = l.id '
            ."AND loc.is_searchable = 1 AND loc.country IN ({$placeholders}))";

        return [$sql, array_values($state->countries)];
    }

    /**
     * Radius filter — at least one location within $km of the centroid.
     * Skipped here if country_radius isn't present; cannot OR with
     * `countries` (the design intent is that radius is the locality-level
     * refinement when present, per T18).
     */
    private function clauseCountryRadius(FilterState $state): ?array
    {
        if ($state->country_radius === null) {
            return null;
        }
        $r = $state->country_radius;
        $lat = (float) $r['lat'];
        $lng = (float) $r['lng'];
        $km = (int) $r['km'];

        // SQLite Haversine inline — math functions verified available.
        // Pre-filter by bounding box first to avoid the full trig on every row
        // (bounding box is 1° lat ≈ 111 km; widen by 10% to be safe).
        $latDelta = $km / 111.0 * 1.1;
        $lngDelta = $km / (111.0 * cos(deg2rad($lat))) * 1.1;

        $sql = 'EXISTS (SELECT 1 FROM locations loc WHERE loc.listing_id = l.id '
            .'AND loc.lat IS NOT NULL AND loc.lon IS NOT NULL '
            .'AND loc.lat BETWEEN ? AND ? AND loc.lon BETWEEN ? AND ? '
            .'AND (? * acos(MIN(1.0, MAX(-1.0, '
            .'cos(radians(?)) * cos(radians(loc.lat)) * cos(radians(loc.lon) - radians(?)) '
            .'+ sin(radians(?)) * sin(radians(loc.lat))'
            .')))) <= ?)';

        return [$sql, [
            $lat - $latDelta, $lat + $latDelta,
            $lng - $lngDelta, $lng + $lngDelta,
            self::EARTH_RADIUS_KM,
            $lat, $lng, $lat,
            $km,
        ]];
    }

    /**
     * Language filter (set-subset per T07): keep job iff every language in
     * its requires_languages is in the candidate's speaks set. Jobs with
     * NO listing_languages rows pass through (no requirement → no barrier).
     */
    private function clauseLanguages(FilterState $state): ?array
    {
        if ($state->languages === []) {
            // Explicit opt-out: candidate cleared the EN default via the
            // language filter, expressing "any language". Skip the clause.
            // (The codec preserves `[]` so this state survives URL
            // round-trip; per FilterStateCodec::coerceListString docblock.)
            return null;
        }
        $placeholders = $this->placeholders(count($state->languages));
        $sql = 'NOT EXISTS (SELECT 1 FROM listing_languages ll '
            ."WHERE ll.listing_id = l.id AND ll.language NOT IN ({$placeholders}))";

        return [$sql, array_values($state->languages)];
    }

    /**
     * Years filter (T09 heuristic-driven hard filter): include jobs whose
     * extracted_years_min is ≤ candidate's stated max, OR jobs without an
     * extracted years signal (per design-principles §4).
     */
    private function clauseYearsMax(FilterState $state): ?array
    {
        if ($state->years_max === null) {
            return null;
        }

        return [
            '(l.extracted_years_min <= ? OR l.extracted_years_min IS NULL)',
            [$state->years_max],
        ];
    }

    /**
     * Role filter (T08 top-level multi-select).
     */
    private function clauseRolesTopLevel(FilterState $state): ?array
    {
        if (empty($state->roles_top_level)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->roles_top_level));

        return [
            "l.role_top_level IN ({$placeholders})",
            array_values($state->roles_top_level),
        ];
    }

    /**
     * Tech include — ecosystem-aware + full-generous (#121). A job is surfaced
     * when the candidate's directly-typed term OR one of its curated ecosystem
     * SISTERS (per {@see TechRelationships}) appears at `required` OR
     * `nice_to_have`.
     *
     * Unlike exclude (#113, two-tier: directly-typed term required-only),
     * include is DISCOVERY: over-inclusion costs the candidate nothing ("worse
     * to hide things"), while under-exclusion is the real harm on the other
     * filter. So BOTH the directly-typed term and its sisters match at the
     * looser `required`/`nice_to_have` modality — one uniform tier, a single
     * IN-list over directs ∪ sisters. `mentioned_only` never matches. When no
     * included term has sisters the clause collapses to directs at req-or-nice.
     *
     * Result ORDERING by match strength (direct-required > direct-nice >
     * sister-required > sister-nice) is handled at the scoring layer
     * (CompositeScorer::componentTechStackMatch), not here — this clause only
     * decides membership.
     */
    private function clauseTechInclude(FilterState $state): ?array
    {
        if (empty($state->tech_include)) {
            return null;
        }

        $directs = array_values($state->tech_include);
        $terms = TechRelationships::withSisters($directs);
        $placeholders = $this->placeholders(count($terms));
        $sql = 'EXISTS (SELECT 1 FROM listing_tech_stack lts '
            .'JOIN tech_terms tt ON tt.id = lts.tech_term_id '
            ."WHERE lts.listing_id = l.id AND lts.modality IN ('required', 'nice_to_have') "
            ."AND tt.canonical_name IN ({$placeholders}))";

        return [$sql, $terms];
    }

    /**
     * Tech exclude — ecosystem-aware (#113). A job is hidden when:
     *   - a directly-typed term appears as `required`, OR
     *   - one of that term's curated ecosystem SISTERS (per
     *     {@see TechRelationships}) appears as `required` OR `nice_to_have`.
     *
     * The two-tier modality split is the #113 decision: a precise framework
     * (`Spring Boot`, `Hibernate`) signals the ecosystem even when listed as
     * nice-to-have, but a bare language listed only as nice-to-have is not a
     * requirement, so the directly-typed term stays `required`-only.
     * `mentioned_only` never excludes. When no excluded term has sisters the
     * clause collapses to the original required-only behavior.
     */
    private function clauseTechExclude(FilterState $state): ?array
    {
        if (empty($state->tech_exclude)) {
            return null;
        }

        $directs = array_values($state->tech_exclude);
        $sisters = TechRelationships::expand($directs);

        // Required tier: directly-typed terms ∪ their ecosystem sisters.
        $requiredTerms = TechRelationships::withSisters($directs);
        $reqPlaceholders = $this->placeholders(count($requiredTerms));
        $inner = "(lts.modality = 'required' AND tt.canonical_name IN ({$reqPlaceholders}))";
        $bindings = $requiredTerms;

        // Nice-to-have tier: sisters only.
        if ($sisters !== []) {
            $sisPlaceholders = $this->placeholders(count($sisters));
            $inner .= " OR (lts.modality = 'nice_to_have' AND tt.canonical_name IN ({$sisPlaceholders}))";
            $bindings = [...$bindings, ...$sisters];
        }

        $sql = 'NOT EXISTS (SELECT 1 FROM listing_tech_stack lts '
            .'JOIN tech_terms tt ON tt.id = lts.tech_term_id '
            ."WHERE lts.listing_id = l.id AND ({$inner}))";

        return [$sql, $bindings];
    }

    private function clauseSeniority(FilterState $state): ?array
    {
        if (empty($state->seniority)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->seniority));

        return ["l.seniority IN ({$placeholders})", array_values($state->seniority)];
    }

    /**
     * Work-mode (T15 2-bucket overlay):
     *   bucket 'on_site' → matches enum 'on_site' OR 'hybrid'
     *   bucket 'remote'  → matches enum 'remote'  OR 'hybrid'
     *   Both buckets selected → no filter (covers all three enum values).
     *   Neither selected → no filter (treated as "any").
     */
    private function clauseWorkMode(FilterState $state): ?array
    {
        if (empty($state->work_mode_buckets)) {
            return null;
        }
        $enums = [];
        foreach ($state->work_mode_buckets as $bucket) {
            if ($bucket === 'on_site') {
                $enums[] = 'on_site';
                $enums[] = 'hybrid';
            } elseif ($bucket === 'remote') {
                $enums[] = 'remote';
                $enums[] = 'hybrid';
            }
        }
        $enums = array_values(array_unique($enums));
        if ($enums === [] || count($enums) === 3) {
            // No valid bucket OR covers all three enum values — no filter.
            return null;
        }
        $placeholders = $this->placeholders(count($enums));

        return ["l.work_mode IN ({$placeholders})", $enums];
    }

    /**
     * Salary (T16): when min is set, filter by comp_min_cents; respect
     * include_without_salary_data (default ON → also include NULL rows).
     */
    private function clauseSalary(FilterState $state): ?array
    {
        if ($state->salary_min_cents === null) {
            return null;
        }
        $sql = $state->include_without_salary_data
            ? '(l.comp_min_cents >= ? OR l.comp_min_cents IS NULL)'
            : 'l.comp_min_cents >= ?';

        // TODO[V2]: currency / period reconciliation when present. V1 ignores
        // those sub-fields for filtering — they're stored alongside for
        // display purposes only. See defaults-rationale.md `salary` block.
        return [$sql, [$state->salary_min_cents]];
    }

    private function clauseEquity(FilterState $state): ?array
    {
        if (! $state->equity_only) {
            return null;
        }

        return ['l.comp_offers_equity = 1', []];
    }

    /**
     * Industry filter — at least one industry tag matches.
     */
    private function clauseIndustries(FilterState $state): ?array
    {
        if (empty($state->industries)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->industries));
        $sql = 'EXISTS (SELECT 1 FROM organization_industry_tags oit '
            ."WHERE oit.organization_id = l.organization_id AND oit.tag IN ({$placeholders}))";

        return [$sql, array_values($state->industries)];
    }

    private function clauseCompanies(FilterState $state): ?array
    {
        if (empty($state->companies)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->companies));

        return ["l.organization_id IN ({$placeholders})", array_values($state->companies)];
    }

    /**
     * Company type — at least one Corporate / Start & Scale-Ups topic match.
     */
    private function clauseCompanyTypes(FilterState $state): ?array
    {
        if (empty($state->company_types)) {
            return null;
        }
        $placeholders = $this->placeholders(count($state->company_types));
        $sql = 'EXISTS (SELECT 1 FROM organization_topics ot '
            .'WHERE ot.organization_id = l.organization_id '
            ."AND ot.category = 'company_type' AND ot.topic IN ({$placeholders}))";

        return [$sql, array_values($state->company_types)];
    }

    private function clauseImagineTopChoice(FilterState $state): ?array
    {
        if (! $state->imagine_top_choice_only) {
            return null;
        }
        $sql = 'EXISTS (SELECT 1 FROM organization_topics ot '
            .'WHERE ot.organization_id = l.organization_id '
            ."AND ot.category = 'imagine_top_choice')";

        return [$sql, []];
    }

    private function clausePostedAfter(FilterState $state): ?array
    {
        if ($state->posted_after_unix_ts === null) {
            return null;
        }

        return ['l.posted_at >= ?', [$state->posted_after_unix_ts]];
    }

    /**
     * T19 Tier 1 — hide rows whose apply_gate is a hard refusal.
     * Empty-state-graceful: when apply_gate is NULL on a row (Phase 9
     * extractor #57 hasn't populated it yet), the row passes through
     * (no claim either way). Active filter ONLY hides the explicit
     * refusal cases.
     */
    private function clauseT19ApplyGate(FilterState $state): ?array
    {
        if (! $state->t19_apply_gate_open_only) {
            return null;
        }

        // Hide rows whose apply_gate explicitly says "requires X residency".
        // NULL passes through (no claim); 'open_to_anywhere' / 'none_stated'
        // pass through (not hard refusals).
        return [
            "(l.apply_gate IS NULL OR l.apply_gate NOT IN ('required_country_residency', 'required_eu_residency'))",
            [],
        ];
    }

    private function clauseT19Sponsoring(FilterState $state): ?array
    {
        if (! $state->t19_sponsoring_only) {
            return null;
        }

        return ["l.sponsorship = 'sponsoring_stated'", []];
    }

    private function clauseT19Relocation(FilterState $state): ?array
    {
        if (! $state->t19_relocation_provided_only) {
            return null;
        }

        return ["l.relocation = 'provided'", []];
    }

    private function placeholders(int $n): string
    {
        return implode(', ', array_fill(0, $n, '?'));
    }
}
