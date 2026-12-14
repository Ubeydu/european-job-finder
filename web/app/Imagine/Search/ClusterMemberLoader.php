<?php

namespace App\Imagine\Search;

use PDO;

/**
 * Enriches a result page's cluster-head rows with the member data the
 * Vue ClusterCard needs (members list + "what varies" summary + sibling
 * count). Phase 5 dedup (findings.md §18) collapses ~41% of the corpus;
 * the SearchService SELECT already carries `cluster_size` / `is_canonical`
 * per row but NOT the member rows — this loader supplies them.
 *
 * Bounded by construction: only runs for the ≤per_page cluster heads on
 * the current page (every result row is already a canonical because the
 * baseline WHERE hard-filters `is_canonical=1`, so the head predicate is
 * purely `cluster_size > 1`). One grouped query for the whole page.
 *
 * Variation is surfaced by AXIS NAME only, never by value, per
 * v1-design-log.md T01 + design-principles.md §12 ("+86 similar — varying
 * by city, seniority", not the values). T03: when nothing varies we say so
 * honestly rather than implying a difference that isn't there.
 */
final class ClusterMemberLoader
{
    /**
     * Cap on member sub-rows returned to the UI per cluster. The full
     * member set is still used to compute variation accurately; only the
     * displayed list is truncated (ClusterCard shows "+N more" from
     * total_member_count).
     *
     * Raised 50 → 250 on 2026-08-03. At 50 the badge advertised siblings the
     * candidate had no route to at all: the largest cluster reported 192 and
     * shipped 50, leaving 142 unreachable with no pagination behind them.
     * 250 clears the largest cluster in the corpus (205 reachable) with room
     * to spare. Cost is negligible in practice — only 20 of 1,380 cluster
     * heads exceed 50 siblings, so at most a couple of pages carry the larger
     * payload, and each member row is four short fields.
     *
     * If a future refresh grows a cluster past this cap, the "+N more"
     * disclosure still fires; check it against the largest reachable cluster
     * after a big churn.
     */
    private const MAX_MEMBERS_RETURNED = 250;

    public function __construct(private readonly PDO $pdo) {}

    /**
     * Attach a `cluster` sub-object to every cluster-head row. Singletons
     * (cluster_size ≤ 1) are returned untouched.
     *
     * The attached shape:
     *   'cluster' => [
     *     'members'            => list<array{id:int,title:string,url:string,city:?string}>, // ≤ MAX_MEMBERS_RETURNED
     *     'vary_description'   => string,  // "varying by city, seniority" | "no field varies across them"
     *     'total_member_count' => int,     // siblings ACTUALLY present in the visible corpus
     *   ]
     *
     * `total_member_count` is the count of members actually loadable from
     * the active corpus, NOT Phase 5's recorded `cluster_size`. The two
     * differ when some cluster members were dropped at import (polluted /
     * empty / orphan): `cluster_size` can claim 264 while only 212 siblings
     * are reachable. The candidate must never be shown a count they can't
     * reach — ClusterCard honesty doctrine (v1-design-log.md T01 +
     * findings.md §18 + design-principles.md §3). The Vue layer derives
     * the "+N similar" badge from this honest count, not cluster_size.
     *
     * A head whose members all got dropped at import (0 loadable) is NOT
     * attached a `cluster` key — it falls back to a plain ResultCard
     * rather than rendering an empty cluster.
     *
     * @param  list<array<string, mixed>>  $rows
     * @return list<array<string, mixed>>
     */
    public function attach(array $rows): array
    {
        $headIds = [];
        foreach ($rows as $row) {
            if ((int) ($row['cluster_size'] ?? 1) > 1) {
                $headIds[] = (int) $row['id'];
            }
        }

        if ($headIds === []) {
            return $rows;
        }

        $membersByCanonical = $this->fetchMembers($headIds);

        return array_map(function (array $row) use ($membersByCanonical): array {
            if ((int) ($row['cluster_size'] ?? 1) <= 1) {
                return $row;
            }

            $members = $membersByCanonical[(int) $row['id']] ?? [];
            if ($members === []) {
                // Every sibling was dropped at import — render as a
                // standalone canonical, not an empty cluster.
                return $row;
            }

            $row['cluster'] = [
                'members' => array_slice(
                    array_map(static fn (array $m): array => [
                        'id' => (int) $m['id'],
                        'title' => (string) $m['title'],
                        'url' => (string) $m['url'],
                        'city' => isset($m['city']) && $m['city'] !== null ? (string) $m['city'] : null,
                    ], $members),
                    0,
                    self::MAX_MEMBERS_RETURNED,
                ),
                'vary_description' => $this->varyDescription($row, $members),
                'total_member_count' => count($members),
            ];

            return $row;
        }, $rows);
    }

    /**
     * One grouped fetch of every member of every cluster head on the page.
     * Members are the non-canonical rows whose `dedup_canonical_id` points
     * at the canonical (the canonical itself has dedup_canonical_id NULL,
     * per data-fields.md). Tombstones excluded; description body never
     * loaded (memory — findings.md §20.3).
     *
     * @param  list<int>  $canonicalIds
     * @return array<int, list<array<string, mixed>>> members keyed by canonical id
     */
    private function fetchMembers(array $canonicalIds): array
    {
        $placeholders = implode(', ', array_fill(0, count($canonicalIds), '?'));

        $sql = 'SELECT m.dedup_canonical_id AS cid, m.id, m.title, m.url, '
            .'m.seniority, m.work_mode, m.primary_language, '
            .$this->primaryLocationSubquery('m').' AS city '
            .'FROM listings m '
            ."WHERE m.dedup_canonical_id IN ({$placeholders}) AND m.is_deleted = 0 "
            .'ORDER BY m.dedup_canonical_id, m.id';

        $stmt = $this->pdo->prepare($sql);
        $stmt->execute(array_values($canonicalIds));

        $out = [];
        foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $member) {
            $out[(int) $member['cid']][] = $member;
        }

        return $out;
    }

    /**
     * Axis-name-only variation summary across {canonical} ∪ {members},
     * per v1-design-log.md T01. An axis "varies" when its set of distinct
     * non-empty values has size > 1. Location is labelled "city" (the
     * dominant axis per findings.md §18; the display string is
     * "City, Country", so this captures geographic variation broadly).
     *
     * @param  array<string, mixed>  $canonical
     * @param  list<array<string, mixed>>  $members
     */
    private function varyDescription(array $canonical, array $members): string
    {
        $axes = [
            'city' => [$canonical['primary_location'] ?? null],
            'title' => [$canonical['title'] ?? null],
            'seniority' => [$canonical['seniority'] ?? null],
            'work mode' => [$canonical['work_mode'] ?? null],
            'language' => [$canonical['primary_language'] ?? null],
        ];

        foreach ($members as $member) {
            $axes['city'][] = $member['city'] ?? null;
            $axes['title'][] = $member['title'] ?? null;
            $axes['seniority'][] = $member['seniority'] ?? null;
            $axes['work mode'][] = $member['work_mode'] ?? null;
            $axes['language'][] = $member['primary_language'] ?? null;
        }

        $varying = [];
        foreach ($axes as $label => $values) {
            $distinct = array_unique(array_filter(
                $values,
                static fn ($v): bool => $v !== null && $v !== '',
            ));
            if (count($distinct) > 1) {
                $varying[] = $label;
            }
        }

        if ($varying === []) {
            return 'no field varies across them';
        }

        return 'varying by '.implode(', ', $varying);
    }

    /**
     * Most-specific is_searchable location name for a listing, mirroring
     * QueryBuilder::buildSelect's `primary_location` chip-priority (T18) so
     * member cities match the canonical's chip. NULL when no searchable
     * location exists.
     */
    private function primaryLocationSubquery(string $alias): string
    {
        return "(SELECT loc.name FROM locations loc
              WHERE loc.listing_id = {$alias}.id AND loc.is_searchable = 1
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
              LIMIT 1)";
    }
}
