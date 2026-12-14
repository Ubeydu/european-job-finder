import { computed,   toValue } from 'vue';
import type {ComputedRef, MaybeRefOrGetter} from 'vue';

/**
 * Multi-country location hint (issue #79).
 *
 * The result/cluster card location chip (`primary_location`) is
 * deliberately filter-UNAWARE (v1-design-log T18 chip-priority): for the
 * ~0.9% of listings tagged across 2+ Tier-4 countries it can show a
 * country the candidate didn't filter on (e.g. filter Finland → chip
 * "Paris, France"), which reads as a broken filter. Rather than make the
 * SQL pick filter-aware (positional-binding blast radius across the hot
 * query — findings.md §20), we keep the chip as-is and render a soft,
 * understated "+N countries" annotation beside it, surfacing the
 * candidate's filtered country client-side so the card reads as a
 * legitimate multi-site role, not a mis-filtered result.
 *
 * Single source of truth shared by ResultCard + ClusterCard so the two
 * surfaces cannot silently diverge (the consistency requirement #79
 * itself raises).
 *
 * Source columns (QueryBuilder::buildSelect, placeholder-free):
 *   - `searchable_countries`       — GROUP_CONCAT(DISTINCT country), ','-joined
 *   - `searchable_country_count`   — COUNT(DISTINCT country) (not needed here;
 *     the list length is authoritative so label ↔ tooltip never disagree)
 *
 * `filteredCountries` is the candidate's resolved country filter
 * (Results.vue derives it from the resolved filterState). Empty when no
 * country axis is active — the hint then just states the job's true span
 * (design-principles §12: surface variation honestly, filter or not).
 */
export function useCountryHint(
    countries: MaybeRefOrGetter<string | null | undefined>,
    filteredCountries: MaybeRefOrGetter<string[] | undefined>,
): {
    showCountryHint: ComputedRef<boolean>;
    countryHintLabel: ComputedRef<string>;
    countryHintTitle: ComputedRef<string>;
} {
    // GROUP_CONCAT order is unspecified in SQLite — dedupe + sort so the
    // label and tooltip are deterministic across renders.
    const countryList = computed<string[]>(() => {
        const raw = toValue(countries);

        if (typeof raw !== 'string' || raw === '') {
            return [];
        }

        return [
            ...new Set(
                raw
                    .split(',')
                    .map((c) => c.trim())
                    .filter((c) => c !== ''),
            ),
        ].sort((a, b) => a.localeCompare(b));
    });

    const showCountryHint = computed(() => countryList.value.length >= 2);

    const matched = computed<string[]>(() => {
        const filtered = toValue(filteredCountries) ?? [];

        if (filtered.length === 0) {
            return [];
        }

        const lower = new Set(filtered.map((c) => c.toLowerCase()));

        return countryList.value.filter((c) => lower.has(c.toLowerCase()));
    });

    const countryHintLabel = computed(() => {
        const base = `${countryList.value.length} countries`;

        return matched.value.length > 0 ? `${base} · incl. ${matched.value.join('/')}` : base;
    });

    const countryHintTitle = computed(() => `Tagged in ${countryList.value.join(', ')}`);

    return { showCountryHint, countryHintLabel, countryHintTitle };
}
