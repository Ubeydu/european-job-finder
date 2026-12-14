<?php

namespace App\Imagine\Search;

/**
 * Pure function: URL partial filter state → fully-resolved FilterState.
 *
 * Per v1-frontend-plan.md Note 2 — URL state is source of truth. The
 * resolver fills missing axes from `config/imagine_defaults.php` defaults,
 * but URL values always win. No I/O, no per-user state.
 *
 * Naming convention: the resolver only honors config keys that match
 * FilterState axis names exactly. Several historical config keys use
 * singular/short names (e.g. `industry`, `years_experience`, `salary`) but
 * all of them are NULL by default — they survive as documentation surfaces.
 * If a deployment ever sets them to non-null, the resolver silently
 * ignores them (no-op rather than crash). The matching keys today are:
 * `languages`, `countries`, `seniority`, `company_types`,
 * `imagine_top_choice_only`, `equity_only`, `posted_after_unix_ts`,
 * plus FilterState's constructor-level fallbacks.
 *
 * URL partial shape: flat associative array with axis names matching
 * FilterState's property names. FE-3 (the controller layer) is
 * responsible for decoding the `?filter=` base64 blob and `?q=` query
 * string into this flat shape before calling resolve().
 */
final class SmartDefaultsResolver
{
    /**
     * The exhaustive set of axis names the resolver knows about. Must stay
     * in sync with FilterState's constructor properties. Lives here (not on
     * FilterState) because resolver is the only consumer that needs the
     * inverse "is this key valid" check.
     *
     * @var list<string>
     */
    private const AXIS_NAMES = [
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
     * @param  array<string, mixed>  $defaults  Typically `config('imagine_defaults.default_filters')`. Keys not in AXIS_NAMES are ignored.
     */
    public function __construct(
        private readonly array $defaults,
    ) {
    }

    /**
     * Construct from Laravel config. Convenience for controllers.
     */
    public static function fromConfig(): self
    {
        $defaults = config('imagine_defaults.default_filters', []);

        return new self(is_array($defaults) ? $defaults : []);
    }

    /**
     * Apply URL partial on top of config defaults; return resolved state.
     *
     * Rules:
     *   - Keys in $urlPartial not in AXIS_NAMES are silently dropped.
     *   - Keys in defaults not in AXIS_NAMES are silently dropped.
     *   - URL value overrides config default for any matching axis.
     *   - The `explicit` map records which axes came from the URL (used by
     *     HintsEngine to decide which axes to probe for counterfactuals —
     *     defaults don't get hint coverage).
     *
     * @param  array<string, mixed>  $urlPartial
     */
    public function resolve(array $urlPartial): FilterState
    {
        $args = [];
        $explicit = [];

        // 1. Apply config defaults (only known axes; skip nulls).
        foreach ($this->defaults as $key => $value) {
            if (! is_string($key)) {
                continue;
            }
            if (! in_array($key, self::AXIS_NAMES, true)) {
                continue;
            }
            if ($value === null) {
                continue;
            }
            $args[$key] = $value;
        }

        // 2. Apply URL overrides on top; track explicit-set.
        foreach ($urlPartial as $key => $value) {
            if (! is_string($key)) {
                continue;
            }
            if (! in_array($key, self::AXIS_NAMES, true)) {
                continue;
            }
            $args[$key] = $value;
            $explicit[$key] = true;
        }

        $args['explicit'] = $explicit;

        return new FilterState(...$args);
    }
}
