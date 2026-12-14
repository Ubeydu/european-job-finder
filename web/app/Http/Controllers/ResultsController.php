<?php

namespace App\Http\Controllers;

use App\Imagine\Search\ClusterMemberLoader;
use App\Imagine\Search\FilterOptionsProvider;
use App\Imagine\Search\FilterStateCodec;
use App\Imagine\Search\SearchService;
use App\Imagine\Search\SmartDefaultsResolver;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Inertia\Inertia;
use Inertia\Response;

/**
 * Results listing page — the home route. Decodes `?filter=` base64-JSON
 * + `?q=` per imagine-portal-anatomy.md §2.1, calls SearchService, returns
 * Inertia props. URL is the sole source of truth (v1-frontend-plan.md
 * Note 2) — no session, cookie, or per-user state.
 */
final class ResultsController extends Controller
{
    public function __invoke(Request $request, FilterStateCodec $codec): Response
    {
        // The composite scorer materializes every matching row's
        // score_breakdown in PHP before sorting (FE-2 architecture,
        // search-architecture.md §5). Full-corpus queries — e.g. the
        // user explicitly opted out of the EN language default — push
        // past PHP's 128 MB default at ~22 k rows. Band-aid until
        // FE-2's scorer is batched. V1 is local-only per CLAUDE.md.
        ini_set('memory_limit', '512M');

        $urlPartial = $codec->decode(
            filter: $request->query('filter') !== null ? (string) $request->query('filter') : null,
            q: $request->query('q') !== null ? (string) $request->query('q') : null,
        );

        $page = max(1, (int) $request->query('page', 1));
        $perPage = (int) $request->query('per_page', 20);

        // Cache the scored page in production only. The corpus is read-only
        // between refreshes — a refresh ships a new image + a fresh machine
        // with an empty cache — so a cached page can never be stale and needs
        // no invalidation. Dev/test stay uncached so results are always fresh.
        // Keeps the scorer-heavy page cheap to re-serve on shared-cpu-1x (#137).
        $props = app()->isProduction()
            ? Cache::remember(
                self::cacheKey($urlPartial, $page, $perPage),
                now()->addDay(),
                fn (): array => $this->buildProps($urlPartial, $page, $perPage),
            )
            : $this->buildProps($urlPartial, $page, $perPage);

        return Inertia::render('Results', $props);
    }

    /**
     * Deterministic cache key for a results-page request. Public so the cache
     * behaviour can be asserted in tests.
     *
     * @param  array<string, mixed>  $urlPartial
     */
    public static function cacheKey(array $urlPartial, int $page, int $perPage): string
    {
        return 'results:'.hash('sha1', (string) json_encode([$urlPartial, $page, $perPage]));
    }

    /**
     * Build the full Inertia prop payload — the expensive work (search +
     * composite scorer + cluster members + filter options).
     *
     * @param  array<string, mixed>  $urlPartial
     * @return array<string, mixed>
     */
    private function buildProps(array $urlPartial, int $page, int $perPage): array
    {
        $pdo = DB::connection()->getPdo();
        $service = SearchService::fromPdo($pdo);
        $result = $service->search($urlPartial, $page, $perPage);

        // Attach Phase 5 cluster members to the page's cluster-head rows
        // (cluster_size > 1) so the Vue ClusterCard can collapse the ~41%
        // redundant slice. Bounded: one grouped query for ≤per_page heads.
        $result['rows'] = (new ClusterMemberLoader($pdo))->attach($result['rows']);

        $optionsProvider = new FilterOptionsProvider($pdo);
        $resolvedState = SmartDefaultsResolver::fromConfig()->resolve($urlPartial);
        // Pass the current-state total so language sidebar counts can show
        // it next to checked options (matches §03 Results — no mismatch).
        $axisOptions = $optionsProvider->options($resolvedState, (int) $result['total']);

        return [
            'filterState' => $result['filter_state'],
            'filterStateRaw' => $urlPartial,
            'q' => $urlPartial['query'] ?? null,
            'results' => $result['rows'],
            'total' => $result['total'],
            'pagination' => [
                'page' => $result['page'],
                'per_page' => $result['per_page'],
                'total_pages' => $result['total_pages'],
            ],
            'counterfactualHints' => $result['hints'],
            'searchTips' => $result['empty_state_tips'],
            'snapshotMeta' => [
                'anchor_unix_ts' => $result['snapshot_anchor_unix_ts'],
            ],
            'axisOptions' => $axisOptions,
        ];
    }
}
