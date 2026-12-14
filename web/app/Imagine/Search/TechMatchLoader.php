<?php

namespace App\Imagine\Search;

use PDO;

/**
 * Annotates result rows with the candidate's tech-INCLUDE match data (#121).
 *
 * Full-generous include (QueryBuilder::clauseTechInclude) surfaces every job
 * where an included term OR an ecosystem sister appears at required OR
 * nice_to_have — so weak matches (a sister, nice-to-have) sit in the same set
 * as strong ones (the directly-typed term, required). This loader reads back
 * WHICH term matched and at what modality, so the result set can be both
 * ORDERED and EXPLAINED:
 *
 *   - `tech_match_strength` (string|null) — the row's STRONGEST tier
 *     (direct_required > direct_nice > sister_required > sister_nice).
 *     CompositeScorer::componentTechStackMatch maps it to a graded score so
 *     strong matches rank above weak ones.
 *   - `matched_tech` (list<array{name,modality}>) — the matched terms,
 *     strongest-first (introspection + the future explainer UI; the
 *     candidate-facing chips come from attachChips below).
 *
 * annotate() runs INSIDE SearchService before scoring, over ALL matching rows
 * (ordering needs every row scored, not just the visible page) — a separate
 * grouped query, NOT a bound subquery woven into QueryBuilder::buildSelect,
 * so the positional-binding hazard the hot SELECT is deliberately kept free
 * of (findings.md §20.10 / #79) is never reintroduced. Gated on a non-empty
 * tech_include: with no include filter the rows are returned untouched and the
 * scorer falls back to its uniform 1.0. Bounded: one grouped query over the
 * tech-filtered matching set (e.g. include-Java ≈ 278 rows), restricted to
 * directs ∪ sisters — membership was already decided by clauseTechInclude;
 * this only reads back the detail.
 *
 * attachChips() is the second, display-side concern (#121 hybrid-chips
 * decision): the job's FULL extracted stack (required + nice_to_have) as
 * `tech_chips` for the ResultCard, matched include-terms first. Runs
 * POST-pagination over the ≤per_page visible rows and is NOT gated on
 * tech_include — chips render on every results page, filter or not.
 */
final class TechMatchLoader
{
    /**
     * Tier vocabulary, public because the contract crosses a class boundary:
     * CompositeScorer::componentTechStackMatch grades rows by these exact
     * strings — referencing the constants (not literals) keeps a tier
     * rename/addition from silently landing in the scorer's weakest-default
     * arm (the FtsTokenizer-enum lesson, findings.md §22.7.1).
     */
    public const TIER_DIRECT_REQUIRED = 'direct_required';

    public const TIER_DIRECT_NICE = 'direct_nice';

    public const TIER_SISTER_REQUIRED = 'sister_required';

    public const TIER_SISTER_NICE = 'sister_nice';

    /**
     * Numeric rank per tier (higher = stronger), for the per-row max and the
     * strongest-first ordering of `matched_tech`.
     */
    private const TIER_RANK = [
        self::TIER_DIRECT_REQUIRED => 4,
        self::TIER_DIRECT_NICE => 3,
        self::TIER_SISTER_REQUIRED => 2,
        self::TIER_SISTER_NICE => 1,
    ];

    /**
     * Display-chip sort buckets for attachChips (lower = earlier). Matched
     * include-terms occupy buckets 0–3, derived from TIER_RANK as
     * `count(TIER_RANK) − rank` so the chip order can never drift from the
     * strength order; unmatched terms follow — required before nice_to_have,
     * alphabetical within every bucket.
     */
    private const CHIP_BUCKET_UNMATCHED_REQUIRED = 4;

    private const CHIP_BUCKET_UNMATCHED_NICE = 5;

    public function __construct(private readonly PDO $pdo) {}

    /**
     * Attach `tech_match_strength` + `matched_tech` to every row. When no
     * tech_include filter is active (or there are no rows), the rows are
     * returned unchanged — the scorer then falls back to its uniform 1.0.
     *
     * @param  list<array<string, mixed>>  $rows
     * @return list<array<string, mixed>>
     */
    public function annotate(array $rows, FilterState $state): array
    {
        // tech_include is null when the axis is absent, [] when explicitly
        // cleared — both mean "no include filter", so bail before array_values.
        if (empty($state->tech_include) || $rows === []) {
            return $rows;
        }
        $directs = array_values($state->tech_include);

        $directSet = array_fill_keys($directs, true);
        // Same expression QueryBuilder::clauseTechInclude binds into its
        // IN-list — single definition, so SQL membership and this whitelist
        // cannot drift (#121).
        $terms = TechRelationships::withSisters($directs);

        $ids = array_map(static fn (array $r): int => (int) $r['id'], $rows);
        $matchedById = $this->fetchTermRows($ids, $terms);

        return array_map(function (array $row) use ($matchedById, $directSet): array {
            $annotated = [];
            foreach ($matchedById[(int) $row['id']] ?? [] as $match) {
                $direct = isset($directSet[$match['canonical_name']]);
                $required = $match['modality'] === 'required';
                $tier = $this->tierFor($direct, $required);
                $annotated[] = [
                    'name' => $match['canonical_name'],
                    'modality' => $match['modality'],
                    'rank' => self::TIER_RANK[$tier],
                    'tier' => $tier,
                ];
            }

            // Strongest first — drives both the row's strength and chip order.
            usort($annotated, static fn (array $a, array $b): int => $b['rank'] <=> $a['rank']);

            $row['tech_match_strength'] = $annotated === [] ? null : $annotated[0]['tier'];
            $row['matched_tech'] = array_map(static fn (array $a): array => [
                'name' => $a['name'],
                'modality' => $a['modality'],
            ], $annotated);

            return $row;
        }, $rows);
    }

    /**
     * Attach `tech_chips` — the job's FULL extracted stack (required +
     * nice_to_have), ordered matched-include-terms-first — to a PAGE of rows
     * (#121 hybrid-chips decision). NOT gated on tech_include: with no filter
     * the matched buckets are simply empty and the chips read required-first.
     * `mentioned`-modality terms never chip (91 corpus-wide; the include
     * filter never consumes them either).
     *
     * Call POST-pagination only: one grouped query per page, bounded to the
     * ≤per_page visible rows — running it pre-sort would fetch full stacks
     * for every matching row (13k+ on a no-filter browse) for no gain, since
     * ordering needs only annotate()'s strength tier.
     *
     * @param  list<array<string, mixed>>  $rows
     * @return list<array<string, mixed>>
     */
    public function attachChips(array $rows, FilterState $state): array
    {
        if ($rows === []) {
            return $rows;
        }

        $directs = empty($state->tech_include) ? [] : array_values($state->tech_include);
        $directSet = array_fill_keys($directs, true);
        $sisterSet = array_fill_keys(TechRelationships::expand($directs), true);

        $ids = array_map(static fn (array $r): int => (int) $r['id'], $rows);
        $termsById = $this->fetchTermRows($ids);

        return array_map(function (array $row) use ($termsById, $directSet, $sisterSet): array {
            $chips = [];
            foreach ($termsById[(int) $row['id']] ?? [] as $term) {
                $name = $term['canonical_name'];
                $required = $term['modality'] === 'required';
                $bucket = match (true) {
                    isset($directSet[$name]) || isset($sisterSet[$name]) => count(self::TIER_RANK) - self::TIER_RANK[$this->tierFor(isset($directSet[$name]), $required)],
                    $required => self::CHIP_BUCKET_UNMATCHED_REQUIRED,
                    default => self::CHIP_BUCKET_UNMATCHED_NICE,
                };
                $chips[] = ['bucket' => $bucket, 'name' => $name, 'modality' => $term['modality']];
            }

            usort($chips, static fn (array $a, array $b): int => [$a['bucket'], $a['name']] <=> [$b['bucket'], $b['name']]);

            $row['tech_chips'] = array_map(static fn (array $c): array => [
                'name' => $c['name'],
                'modality' => $c['modality'],
            ], $chips);

            return $row;
        }, $rows);
    }

    /**
     * Single-listing convenience over attachChips() — the detail page (and
     * any future one-row consumer) gets the same chip ordering without the
     * rows-array contract leaking to the call site.
     *
     * @return list<array{name: string, modality: string}>
     */
    public function chipsFor(int $listingId, FilterState $state): array
    {
        return $this->attachChips([['id' => $listingId]], $state)[0]['tech_chips'];
    }

    /**
     * Match-tier classification shared by annotate() (strength/ordering) and
     * attachChips() (chip buckets): is the term one the candidate typed, or
     * an ecosystem sister — and is it a hard requirement or a nice-to-have?
     */
    private function tierFor(bool $direct, bool $required): string
    {
        return match (true) {
            $direct && $required => self::TIER_DIRECT_REQUIRED,
            $direct => self::TIER_DIRECT_NICE,
            $required => self::TIER_SISTER_REQUIRED,
            default => self::TIER_SISTER_NICE,
        };
    }

    /**
     * One grouped fetch of the required / nice_to_have term rows the given
     * listings carry, keyed by listing id. With `$onlyTerms` the fetch is
     * restricted to that whitelist (annotate's directs ∪ sisters); without
     * it the full stack comes back (attachChips' display chips).
     *
     * @param  list<int>  $listingIds
     * @param  list<string>|null  $onlyTerms  Canonical names, or null for all.
     * @return array<int, list<array{canonical_name: string, modality: string}>>
     */
    private function fetchTermRows(array $listingIds, ?array $onlyTerms = null): array
    {
        $idPlaceholders = implode(', ', array_fill(0, count($listingIds), '?'));

        $sql = 'SELECT lts.listing_id, tt.canonical_name, lts.modality '
            .'FROM listing_tech_stack lts '
            .'JOIN tech_terms tt ON tt.id = lts.tech_term_id '
            ."WHERE lts.listing_id IN ({$idPlaceholders}) "
            ."AND lts.modality IN ('required', 'nice_to_have')";
        $bindings = array_values($listingIds);

        if ($onlyTerms !== null) {
            $termPlaceholders = implode(', ', array_fill(0, count($onlyTerms), '?'));
            $sql .= " AND tt.canonical_name IN ({$termPlaceholders})";
            $bindings = [...$bindings, ...array_values($onlyTerms)];
        }

        $stmt = $this->pdo->prepare($sql);
        $stmt->execute($bindings);

        $out = [];
        foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $match) {
            $out[(int) $match['listing_id']][] = [
                'canonical_name' => (string) $match['canonical_name'],
                'modality' => (string) $match['modality'],
            ];
        }

        return $out;
    }
}
