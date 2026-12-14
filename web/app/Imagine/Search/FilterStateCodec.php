<?php

namespace App\Imagine\Search;

/**
 * Pure encoder/decoder between URL query params and the flat URL-partial
 * shape that {@see SmartDefaultsResolver} accepts.
 *
 * URL contract per imagine-portal-anatomy.md §2.1 (we mirror Imagine's
 * portal):
 *
 *   ?filter=<base64-encoded JSON object>   — multi-axis filter state
 *   ?q=<raw text>                          — free-text search query (separate)
 *
 * The decoder is permissive by design (design-principles.md §4 "don't be
 * stricter than the source" applied to URL input): malformed `?filter=`
 * blobs, unknown axis keys, and type-mismatched values are silently dropped
 * so that defaults take over and the page still renders. Bookmarks survive
 * schema changes between releases.
 *
 * No I/O. No state. Pure functions per v1-frontend-plan.md Note 2.
 */
final class FilterStateCodec
{
    /**
     * Allowed axes the codec will preserve through encode/decode. MUST stay
     * in sync with {@see SmartDefaultsResolver}'s AXIS_NAMES and with the
     * constructor properties of {@see FilterState}. The codec is the URL
     * boundary; SmartDefaultsResolver is the config boundary; both share
     * this list by mirroring (not by import, to keep each class
     * independently auditable).
     *
     * @var list<string>
     */
    public const AXIS_NAMES = [
        'query',
        'countries',
        'country_radius',
        'languages',
        'years_max',
        'roles_top_level',
        'tech_include',
        'tech_exclude',
        'seniority',
        'work_mode_buckets',
        'salary_min_cents',
        'salary_currency',
        'salary_period',
        'include_without_salary_data',
        'equity_only',
        'industries',
        'companies',
        'company_types',
        'imagine_top_choice_only',
        'posted_after_unix_ts',
        't19_apply_gate_open_only',
        't19_sponsoring_only',
        't19_relocation_provided_only',
    ];

    /**
     * Per-axis expected primitive shape. Values that don't match are dropped
     * at decode time. Shapes:
     *
     *   'string'      — non-empty string
     *   'int'         — integer (or numeric string that casts cleanly)
     *   'bool'        — boolean
     *   'list_string' — non-empty list of strings
     *   'list_int'    — non-empty list of integers
     *   'country_radius' — special: {lat: float, lng: float, km: int}
     *
     * @var array<string, string>
     */
    private const AXIS_SHAPES = [
        'query' => 'string',
        'countries' => 'list_string',
        'country_radius' => 'country_radius',
        'languages' => 'list_string',
        'years_max' => 'int',
        'roles_top_level' => 'list_int',
        'tech_include' => 'list_string',
        'tech_exclude' => 'list_string',
        'seniority' => 'list_string',
        'work_mode_buckets' => 'list_string',
        'salary_min_cents' => 'int',
        'salary_currency' => 'string',
        'salary_period' => 'string',
        'include_without_salary_data' => 'bool',
        'equity_only' => 'bool',
        'industries' => 'list_string',
        'companies' => 'list_int',
        'company_types' => 'list_string',
        'imagine_top_choice_only' => 'bool',
        'posted_after_unix_ts' => 'int',
        't19_apply_gate_open_only' => 'bool',
        't19_sponsoring_only' => 'bool',
        't19_relocation_provided_only' => 'bool',
    ];

    /**
     * Decode URL query params into a flat URL-partial.
     *
     * - `$filter` is the raw value of `?filter=`. Expected: base64-encoded
     *   JSON object. Missing / empty / malformed / non-object → ignored.
     * - `$q` is the raw value of `?q=`. Non-empty trimmed string becomes
     *   the `query` axis; anything else is ignored. A `query` key inside
     *   `$filter` is OVERRIDDEN by `$q` when `$q` is present (the dedicated
     *   `?q=` param wins per portal-anatomy §2.6).
     *
     * Unknown axis keys, and values whose primitive shape doesn't match
     * AXIS_SHAPES, are silently dropped.
     *
     * @return array<string, mixed>
     */
    public function decode(?string $filter, ?string $q): array
    {
        $partial = [];

        if (is_string($filter) && $filter !== '') {
            $decoded = $this->base64JsonDecode($filter);
            if (is_array($decoded)) {
                foreach ($decoded as $key => $value) {
                    if (! is_string($key)) {
                        continue;
                    }
                    if (! in_array($key, self::AXIS_NAMES, true)) {
                        continue;
                    }
                    $coerced = $this->coerce($key, $value);
                    if ($coerced !== null) {
                        $partial[$key] = $coerced;
                    }
                }
            }
        }

        if (is_string($q)) {
            $trimmed = trim($q);
            if ($trimmed !== '') {
                $partial['query'] = $trimmed;
            }
        }

        return $partial;
    }

    /**
     * Encode a flat URL-partial back into URL query params.
     *
     * - `query` is split out into the `q` param (NOT bundled into `filter`).
     * - Empty / null axis values are omitted entirely so URLs stay clean.
     * - Unknown / malformed axis values are dropped (mirrors decode).
     * - Returns an array suitable for `http_build_query`. Either key may
     *   be absent.
     *
     * Round-trip: `decode(encode($p, $q)['filter'], encode($p, $q)['q'])`
     * yields the well-shaped subset of `$p` (plus `query` from `$q` when
     * present), losslessly.
     *
     * @param  array<string, mixed>  $partial
     * @return array{filter?: string, q?: string}
     */
    public function encode(array $partial, ?string $q = null): array
    {
        $payload = [];

        foreach ($partial as $key => $value) {
            if (! is_string($key)) {
                continue;
            }
            if (! in_array($key, self::AXIS_NAMES, true)) {
                continue;
            }
            if ($key === 'query') {
                // Pulled into ?q= below; never bundled into ?filter=.
                continue;
            }
            $coerced = $this->coerce($key, $value);
            if ($coerced === null) {
                continue;
            }
            $payload[$key] = $coerced;
        }

        $params = [];
        if ($payload !== []) {
            $json = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            if (is_string($json)) {
                $params['filter'] = $this->base64UrlEncode($json);
            }
        }

        $qResolved = $q;
        if ($qResolved === null && isset($partial['query']) && is_string($partial['query'])) {
            $qResolved = $partial['query'];
        }
        if (is_string($qResolved)) {
            $trimmed = trim($qResolved);
            if ($trimmed !== '') {
                $params['q'] = $trimmed;
            }
        }

        return $params;
    }

    /**
     * Validate + coerce a single axis value to its expected primitive shape.
     * Returns the cleaned value on success, or null when the value should
     * be dropped.
     */
    private function coerce(string $axis, mixed $value): mixed
    {
        $shape = self::AXIS_SHAPES[$axis] ?? null;
        if ($shape === null) {
            return null;
        }

        return match ($shape) {
            'string' => is_string($value) && trim($value) !== '' ? trim($value) : null,
            'int' => is_int($value)
                ? $value
                : (is_string($value) && $value !== '' && ctype_digit(ltrim($value, '-'))
                    ? (int) $value
                    : null),
            'bool' => is_bool($value) ? $value : null,
            'list_string' => $this->coerceListString($value),
            'list_int' => $this->coerceListInt($value),
            'country_radius' => $this->coerceCountryRadius($value),
            default => null,
        };
    }

    /**
     * Returns the cleaned list, or null if the input is shape-invalid.
     *
     * An EMPTY input list returns `[]` — preserved through round-trip so an
     * empty selection can signal "explicit opt-out of any default" (e.g.
     * `languages: []` means "no language filter" and overrides the default
     * `['en']` from imagine_defaults.php). Shape-invalid inputs (non-list,
     * mixed types, empty string items) still drop the axis entirely.
     *
     * @return list<string>|null
     */
    private function coerceListString(mixed $value): ?array
    {
        if (! is_array($value) || ! array_is_list($value)) {
            return null;
        }
        $out = [];
        foreach ($value as $item) {
            if (! is_string($item)) {
                return null;
            }
            $t = trim($item);
            if ($t === '') {
                return null;
            }
            $out[] = $t;
        }

        return $out;
    }

    /**
     * @return list<int>|null
     */
    private function coerceListInt(mixed $value): ?array
    {
        if (! is_array($value) || ! array_is_list($value)) {
            return null;
        }
        $out = [];
        foreach ($value as $item) {
            if (is_int($item)) {
                $out[] = $item;

                continue;
            }
            if (is_string($item) && $item !== '' && ctype_digit(ltrim($item, '-'))) {
                $out[] = (int) $item;

                continue;
            }

            return null;
        }

        return $out;
    }

    /**
     * @return array{lat: float, lng: float, km: int}|null
     */
    private function coerceCountryRadius(mixed $value): ?array
    {
        if (! is_array($value)) {
            return null;
        }
        if (! isset($value['lat'], $value['lng'], $value['km'])) {
            return null;
        }
        if (! is_numeric($value['lat']) || ! is_numeric($value['lng']) || ! is_numeric($value['km'])) {
            return null;
        }

        return [
            'lat' => (float) $value['lat'],
            'lng' => (float) $value['lng'],
            'km' => (int) $value['km'],
        ];
    }

    private function base64JsonDecode(string $value): mixed
    {
        $json = $this->base64UrlDecode($value);
        if ($json === null) {
            return null;
        }
        $decoded = json_decode($json, true);

        return is_array($decoded) ? $decoded : null;
    }

    /**
     * URL-safe base64 encode (RFC 4648 §5) — avoids percent-escaping of
     * `+`, `/`, `=` in the query string.
     */
    private function base64UrlEncode(string $bytes): string
    {
        return rtrim(strtr(base64_encode($bytes), '+/', '-_'), '=');
    }

    private function base64UrlDecode(string $value): ?string
    {
        $padded = strtr($value, '-_', '+/');
        $remainder = strlen($padded) % 4;
        if ($remainder !== 0) {
            $padded .= str_repeat('=', 4 - $remainder);
        }
        $decoded = base64_decode($padded, true);

        return $decoded === false ? null : $decoded;
    }
}
