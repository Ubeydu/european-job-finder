<?php

namespace App\Imagine\Search;

use InvalidArgumentException;

/**
 * Immutable resolved filter state for one search request.
 *
 * Receives a partial URL state from FE-3 (the controller layer that decodes
 * the ?filter= base64 + ?q= params), merges it with config defaults via
 * SmartDefaultsResolver, and presents a single typed shape that downstream
 * components (QueryBuilder, CompositeScorer, HintsEngine) consume.
 *
 * Architectural commitments:
 *   - Pure data, no I/O. Per v1-frontend-plan.md Note 2.
 *   - Immutable. Constructor builds; no setters.
 *   - The $explicit map records which axes were set by URL (vs filled by
 *     defaults). HintsEngine probes only explicit axes per #59's decision
 *     "All active structured filters" — counterfactual hints don't probe
 *     axes that came from defaults.
 *
 * Axes match docs/v1-frontend-plan.md Layer 5 + the two #59 brainstorm
 * additions (imagine_top_choice / company_types / equity_only / posted_after).
 *
 * Field-to-source-table cheatsheet (for QueryBuilder):
 *   query                          → FTS5 MATCH on listings_fts
 *   countries / country_radius     → locations join
 *   languages                      → listing_languages join (set-subset)
 *   years_max                      → listings.extracted_years_min
 *   roles_top_level                → listings.role_top_level
 *   tech_include / tech_exclude    → listing_tech_stack + tech_terms join
 *   seniority                      → listings.seniority
 *   work_mode_buckets              → listings.work_mode (2-bucket T15 overlay)
 *   salary_*                       → listings.comp_*
 *   include_without_salary_data    → controls "OR comp_min_cents IS NULL"
 *   equity_only                    → listings.comp_offers_equity
 *   industries                     → organization_industry_tags join
 *   companies                      → listings.organization_id IN (...)
 *   company_types                  → organization_topics join (category=company_type)
 *   imagine_top_choice_only        → organization_topics join (category=imagine_top_choice)
 *   posted_after_unix_ts           → listings.posted_at
 *   t19_*                          → listings.apply_gate / sponsorship / relocation
 */
final class FilterState
{
    /**
     * @param  array<string, bool>  $explicit  Which axes were set by the URL (vs filled by defaults). Keys are axis names; values are always true. Use `isExplicit()` for lookup.
     */
    public function __construct(
        public readonly ?string $query = null,

        /** @var list<string>|null */
        public readonly ?array $countries = null,

        /** @var array{lat: float, lng: float, km: int}|null */
        public readonly ?array $country_radius = null,

        /** @var list<string> */
        public readonly array $languages = ['en'],

        public readonly ?int $years_max = null,

        /** @var list<int>|null */
        public readonly ?array $roles_top_level = null,

        /** @var list<string>|null */
        public readonly ?array $tech_include = null,

        /** @var list<string>|null */
        public readonly ?array $tech_exclude = null,

        /** @var list<string>|null */
        public readonly ?array $seniority = null,

        /** @var list<string>|null Values: 'on_site', 'remote'. T15 2-bucket overlay. */
        public readonly ?array $work_mode_buckets = null,

        public readonly ?int $salary_min_cents = null,
        public readonly ?string $salary_currency = null,
        public readonly ?string $salary_period = null,

        /** T16: when salary_min_cents is set, also include rows with NULL comp_min_cents. Default ON per design-principles §4. */
        public readonly bool $include_without_salary_data = true,

        /** Imagine equity-checkbox toggle. Default off; data is sparse (~1.3%). */
        public readonly bool $equity_only = false,

        /** @var list<string>|null */
        public readonly ?array $industries = null,

        /** @var list<int>|null Organization IDs. */
        public readonly ?array $companies = null,

        /** @var list<string>|null Values: 'Corporate', 'Start & Scale-Ups'. */
        public readonly ?array $company_types = null,

        /** Imagine Top Choice editorial-curation toggle. */
        public readonly bool $imagine_top_choice_only = false,

        /** Unix timestamp; rows with posted_at >= this are kept. */
        public readonly ?int $posted_after_unix_ts = null,

        /** T19 Tier 1 — hide rows whose apply_gate is a hard refusal. */
        public readonly bool $t19_apply_gate_open_only = false,

        /** T19 Tier 1 — show only rows with sponsorship='sponsoring_stated'. */
        public readonly bool $t19_sponsoring_only = false,

        /** T19 Tier 1 — show only rows with relocation='provided'. */
        public readonly bool $t19_relocation_provided_only = false,

        /** @var array<string, bool> */
        public readonly array $explicit = [],
    ) {}

    /**
     * Was this axis set by the URL (vs filled by the smart-defaults resolver)?
     *
     * HintsEngine uses this to decide which axes to probe — defaults don't
     * count as "active filters" the candidate would want unlock-hints for.
     */
    public function isExplicit(string $axis): bool
    {
        return $this->explicit[$axis] ?? false;
    }

    /**
     * The set of axes the candidate has actively touched (URL-explicit only).
     * Stable order for deterministic hint output.
     *
     * @return list<string>
     */
    public function explicitAxes(): array
    {
        $axes = array_keys(array_filter($this->explicit));
        sort($axes);

        return $axes;
    }

    /**
     * Flat associative shape for debug / serialization. NOT round-trip — the
     * URL encoding lives in FE-3.
     *
     * @return array<string, mixed>
     */
    public function toArray(): array
    {
        return [
            'query' => $this->query,
            'countries' => $this->countries,
            'country_radius' => $this->country_radius,
            'languages' => $this->languages,
            'years_max' => $this->years_max,
            'roles_top_level' => $this->roles_top_level,
            'tech_include' => $this->tech_include,
            'tech_exclude' => $this->tech_exclude,
            'seniority' => $this->seniority,
            'work_mode_buckets' => $this->work_mode_buckets,
            'salary_min_cents' => $this->salary_min_cents,
            'salary_currency' => $this->salary_currency,
            'salary_period' => $this->salary_period,
            'include_without_salary_data' => $this->include_without_salary_data,
            'equity_only' => $this->equity_only,
            'industries' => $this->industries,
            'companies' => $this->companies,
            'company_types' => $this->company_types,
            'imagine_top_choice_only' => $this->imagine_top_choice_only,
            'posted_after_unix_ts' => $this->posted_after_unix_ts,
            't19_apply_gate_open_only' => $this->t19_apply_gate_open_only,
            't19_sponsoring_only' => $this->t19_sponsoring_only,
            't19_relocation_provided_only' => $this->t19_relocation_provided_only,
        ];
    }

    /**
     * Return a copy of this state with the named axes replaced.
     *
     * Drift-safe by construction: the new instance is built from
     * {@see toArray()} — the single place that enumerates every axis —
     * rather than re-listing all 23 constructor parameters by hand. A
     * future axis added to the constructor (and therefore to toArray(),
     * which the FilterStateTest reflection drift-check enforces) flows
     * through here automatically with no edit to this method.
     *
     * The $explicit provenance map is carried over verbatim: changing an
     * axis *value* does not change *which* axes the URL set, so `with()`
     * is not the right tool to mutate provenance and deliberately can't.
     *
     * @param  array<string, mixed>  $changes  axis-name => new value. Every
     *                                         key must be a valid axis
     *                                         (a key of toArray()); passing
     *                                         an unknown key — including
     *                                         'explicit' — throws so the
     *                                         mistake is loud, not silent.
     *
     * @throws InvalidArgumentException when $changes contains a non-axis key.
     */
    public function with(array $changes): self
    {
        $args = $this->toArray();

        $unknown = array_diff(array_keys($changes), array_keys($args));
        if ($unknown !== []) {
            throw new InvalidArgumentException(
                'FilterState::with(): unknown axis '.implode(', ', array_map(
                    static fn ($k): string => "'".$k."'",
                    $unknown
                ))
            );
        }

        $args = array_merge($args, $changes);

        return new self(...$args, explicit: $this->explicit);
    }
}
