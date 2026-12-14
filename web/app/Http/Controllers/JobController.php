<?php

namespace App\Http\Controllers;

use App\Imagine\Description\HtmlSanitizer;
use App\Imagine\Search\FilterState;
use App\Imagine\Search\LocationPicker;
use App\Imagine\Search\TechMatchLoader;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Inertia\Inertia;
use Inertia\Response;
use Symfony\Component\HttpKernel\Exception\NotFoundHttpException;

/**
 * Job detail page — `GET /jobs/{id}`.
 *
 * Tombstoned records (`is_deleted = 1`) 404 — they're kept for
 * historical-record lookups but the candidate-facing detail page does
 * not surface them. See data-fields.md `is_deleted` row.
 */
final class JobController extends Controller
{
    public function __construct(private readonly HtmlSanitizer $sanitizer = new HtmlSanitizer) {}

    public function show(int $id, Request $request): Response
    {
        $listing = DB::selectOne(
            'SELECT * FROM listings WHERE id = ? AND is_deleted = 0',
            [$id]
        );

        if ($listing === null) {
            throw new NotFoundHttpException;
        }

        $organization = DB::selectOne(
            'SELECT * FROM organizations WHERE id = ?',
            [$listing->organization_id]
        );

        $location = LocationPicker::pick(
            $this->loadSearchableLocations($id)
        );

        // #121: tech-stack chips — same loader + ordering as the results-page
        // cards (required first, then nice_to_have, alphabetical within;
        // `mentioned` never chips). Empty FilterState: the detail page has no
        // include-filter context to match against, so no matched-first tier.
        $techStack = (new TechMatchLoader(DB::connection()->getPdo()))
            ->chipsFor((int) $listing->id, new FilterState);

        return Inertia::render('JobDetail', [
            'job' => $this->shapeJob($listing),
            'techStack' => $techStack,
            'organization' => $organization !== null
                ? $this->shapeOrganization($organization)
                : null,
            'primaryLocation' => $location['primary_location'],
            'searchableCountryCount' => $location['searchable_country_count'],
            'searchableCountries' => $location['searchable_countries'],
            'bodyHtml' => $this->buildBodyHtml(
                $listing->description_html ?? null,
                $listing->description_text ?? null
            ),
            'backUrl' => $this->resolveBackUrl($request),
            'snapshotMeta' => [
                'anchor_unix_ts' => $this->computeSnapshotAnchor(),
            ],
        ]);
    }

    /**
     * Build the safe HTML for JD body rendering.
     *
     * Prefers `description_html` (sanitized via the allow-list HtmlSanitizer).
     * Falls back to `description_text` rendered as escaped paragraphs (split
     * on blank lines), so a listing with only the plain-text column still
     * renders readable content. Returns '' for both-null inputs — the Vue
     * page branches on bodyHtml === '' to show a "no description provided"
     * line instead of a blank well.
     */
    private function buildBodyHtml(?string $html, ?string $text): string
    {
        $sanitized = $this->sanitizer->sanitize($html);
        if ($sanitized !== '') {
            return $sanitized;
        }

        if ($text === null || trim($text) === '') {
            return '';
        }

        // Plain-text fallback: split on blank lines, escape HTML, wrap in <p>.
        // No sanitizer needed (input is plain text), but htmlspecialchars is
        // load-bearing — never trust user-shaped text in v-html unescaped.
        $paragraphs = preg_split('/\R{2,}/u', trim($text)) ?: [];
        $out = '';
        foreach ($paragraphs as $paragraph) {
            $trimmed = trim($paragraph);
            if ($trimmed === '') {
                continue;
            }
            // Single newlines inside a paragraph become <br/> so list-shaped
            // bullet text stays readable even without <ul>.
            $escaped = htmlspecialchars($trimmed, ENT_QUOTES | ENT_HTML5, 'UTF-8');
            $withBreaks = nl2br($escaped, false);
            $out .= '<p>'.$withBreaks.'</p>';
        }

        return $out;
    }

    /**
     * Decode the two surviving JSON columns on listings so the Vue page
     * gets typed arrays instead of raw strings.
     *
     * @return array<string, mixed>
     */
    private function shapeJob(object $row): array
    {
        $arr = (array) $row;

        foreach (['skills', 'job_functions'] as $jsonCol) {
            if (isset($arr[$jsonCol]) && is_string($arr[$jsonCol])) {
                $decoded = json_decode($arr[$jsonCol], true);
                $arr[$jsonCol] = is_array($decoded) ? $decoded : null;
            }
        }

        // SQLite stores booleans as 0/1 INTEGER; PHP reads them as int; Inertia
        // serializes ints as JSON numbers. The JobDetail.vue prop is typed
        // `boolean | null` and gated via strict `=== true`, which fails on
        // numeric `1`. Coerce so the Vue contract holds across the boundary.
        if (isset($arr['ats_gate_suspected'])) {
            $arr['ats_gate_suspected'] = (bool) $arr['ats_gate_suspected'];
        }

        return $arr;
    }

    /**
     * Pull topics + industry_tags from the normalized side-tables added in
     * migration `2026_05_08_000001_normalize_json_columns` (which dropped
     * the matching JSON columns from `organizations`). Return shape mirrors
     * the prior JSON layout so the Vue page consumes them as arrays.
     *
     * @return array<string, mixed>
     */
    private function shapeOrganization(object $row): array
    {
        $arr = (array) $row;
        $orgId = (int) ($row->id ?? 0);

        $arr['topics'] = DB::table('organization_topics')
            ->where('organization_id', $orgId)
            ->orderBy('topic')
            ->pluck('topic')
            ->all();

        $arr['industry_tags'] = DB::table('organization_industry_tags')
            ->where('organization_id', $orgId)
            ->orderBy('tag')
            ->pluck('tag')
            ->all();

        return $arr;
    }

    /**
     * Fetch the listing's searchable location rows. `is_searchable = 1`
     * mirrors the QueryBuilder WHERE clause for the chip-priority subquery
     * (see findings.md §20.4 / §20.10).
     *
     * @return array<int, array<string, mixed>>
     */
    private function loadSearchableLocations(int $listingId): array
    {
        $rows = DB::select(
            'SELECT id, name, country, area_type FROM locations '
            .'WHERE listing_id = ? AND is_searchable = 1',
            [$listingId]
        );

        return array_map(static fn (object $row): array => (array) $row, $rows);
    }

    /**
     * Same-origin Referer → relative back URL preserving the candidate's
     * filtered results state (?q= + ?filter=). Returns null when the
     * referer is missing, off-host, or doesn't point at `/`. The page
     * falls back to a plain `/` link in that case.
     */
    private function resolveBackUrl(Request $request): ?string
    {
        $referer = $request->header('Referer');
        if (! is_string($referer) || $referer === '') {
            return null;
        }

        $parts = parse_url($referer);
        if (! is_array($parts) || ($parts['path'] ?? '/') !== '/') {
            return null;
        }

        $refererHost = $parts['host'] ?? '';
        $refererScheme = $parts['scheme'] ?? '';
        if ($refererHost !== $request->getHost() || $refererScheme !== $request->getScheme()) {
            return null;
        }

        $query = $parts['query'] ?? '';

        return $query === '' ? '/' : '/?'.$query;
    }

    /**
     * Mirrors SearchService::computeRecencyAnchor (intentionally not extracted
     * — single-line query, kept inline to avoid widening the search-stack API
     * surface). Same WHERE clause so T17's snapshot date is consistent
     * between Results and JobDetail.
     */
    private function computeSnapshotAnchor(): ?int
    {
        $row = DB::selectOne(
            'SELECT MAX(created_at) AS anchor FROM listings '
            .'WHERE is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0'
        );

        if ($row === null || $row->anchor === null) {
            return null;
        }

        return (int) $row->anchor;
    }
}
