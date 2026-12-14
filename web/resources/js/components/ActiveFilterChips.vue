<script setup lang="ts">
/**
 * Active-filter chip row, FE-5 § 02. Renders one FilterChip per axis
 * that's currently narrowing the result set; click × removes that
 * narrowing.
 *
 * Source-of-truth choice per axis:
 *   - `languages` reads from RESOLVED state (filterState) — defaults
 *     ARE narrowing, so they appear as chips. The "default" concept is
 *     invisible to the candidate: EN-on-first-paint and EN-via-checkbox
 *     render identically. × on the Language chip writes `[]` (the
 *     opt-out sentinel that suppresses the EN default) regardless of
 *     where EN came from.
 *   - Every other axis reads from URL-EXPLICIT state (rawState) because
 *     its default is null (no narrowing → no chip).
 *
 * The atomic FilterChip is purely presentational — pre-formatted string
 * in, remove event out.
 *
 * Role / company chips currently show counts ("2 selected") because the
 * taxonomy + organization lookup tables aren't sent to the frontend yet.
 * Will swap to name-resolution when role / company filters land.
 */
import { computed } from 'vue';
import FilterChip from '@/components/FilterChip.vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

type ChipDef = {
    axis: string; // 'query' is the synthetic key for ?q=
    label: string;
    value: string;
    monoValue: boolean;
};

const { filterState, rawState, q, setAxis, removeAxis, setQuery, clearAll } = useFilterUrlState();

const chips = computed<ChipDef[]>(() => {
    const out: ChipDef[] = [];

    if (q.value.trim() !== '') {
        out.push({ axis: 'query', label: 'Search', value: q.value, monoValue: false });
    }

    const raw = rawState.value;

    if (Array.isArray(raw.countries) && raw.countries.length > 0) {
        out.push({ axis: 'countries', label: 'Country', value: joinList(raw.countries), monoValue: false });
    }

    const cr = raw.country_radius as { km?: number } | undefined;

    if (cr && typeof cr.km === 'number') {
        out.push({ axis: 'country_radius', label: 'Radius', value: `${cr.km} km`, monoValue: true });
    }

    // Languages chip reflects what's actively filtering — read from the
    // RESOLVED state so the EN default appears as a chip too. Empty
    // resolved-state means "no language narrowing" → no chip.
    const resolvedLanguages = filterState.value.languages;

    if (Array.isArray(resolvedLanguages) && resolvedLanguages.length > 0) {
        const langs = resolvedLanguages.filter((x): x is string => typeof x === 'string');

        if (langs.length > 0) {
            out.push({ axis: 'languages', label: 'Language', value: joinList(langs.map(upper)), monoValue: false });
        }
    }

    if (Array.isArray(raw.roles_top_level) && raw.roles_top_level.length > 0) {
        const count = raw.roles_top_level.length;
        out.push({ axis: 'roles_top_level', label: 'Role', value: count === 1 ? '1 selected' : `${count} selected`, monoValue: false });
    }

    if (typeof raw.years_max === 'number') {
        out.push({ axis: 'years_max', label: 'Years', value: `≤ ${raw.years_max}`, monoValue: true });
    }

    if (Array.isArray(raw.tech_include) && raw.tech_include.length > 0) {
        out.push({ axis: 'tech_include', label: 'Tech', value: joinList(raw.tech_include), monoValue: false });
    }

    if (Array.isArray(raw.tech_exclude) && raw.tech_exclude.length > 0) {
        out.push({ axis: 'tech_exclude', label: 'Exclude', value: joinList(raw.tech_exclude), monoValue: false });
    }

    if (Array.isArray(raw.seniority) && raw.seniority.length > 0) {
        out.push({ axis: 'seniority', label: 'Seniority', value: joinList(raw.seniority.map(humanizeSeniority)), monoValue: false });
    }

    if (Array.isArray(raw.work_mode_buckets) && raw.work_mode_buckets.length > 0) {
        out.push({ axis: 'work_mode_buckets', label: 'Work mode', value: joinList(raw.work_mode_buckets.map(humanizeWorkMode)), monoValue: false });
    }

    if (typeof raw.salary_min_cents === 'number') {
        const cur = (typeof raw.salary_currency === 'string' ? raw.salary_currency : 'USD');
        out.push({ axis: 'salary_min_cents', label: 'Salary', value: `${formatMoney(raw.salary_min_cents, cur)}+`, monoValue: true });
    }

    if (raw.equity_only === true) {
        out.push({ axis: 'equity_only', label: 'Equity', value: 'offered', monoValue: false });
    }

    if (Array.isArray(raw.industries) && raw.industries.length > 0) {
        out.push({ axis: 'industries', label: 'Industry', value: joinList(raw.industries), monoValue: false });
    }

    if (Array.isArray(raw.companies) && raw.companies.length > 0) {
        const count = raw.companies.length;
        out.push({ axis: 'companies', label: 'Company', value: count === 1 ? '1 selected' : `${count} selected`, monoValue: false });
    }

    if (Array.isArray(raw.company_types) && raw.company_types.length > 0) {
        out.push({ axis: 'company_types', label: 'Type', value: joinList(raw.company_types), monoValue: false });
    }

    if (raw.imagine_top_choice_only === true) {
        out.push({ axis: 'imagine_top_choice_only', label: 'Curation', value: 'Imagine Top Choice', monoValue: false });
    }

    if (typeof raw.posted_after_unix_ts === 'number') {
        const iso = new Date(raw.posted_after_unix_ts * 1000).toISOString().slice(0, 10);
        out.push({ axis: 'posted_after_unix_ts', label: 'Posted', value: `≥ ${iso}`, monoValue: true });
    }

    if (raw.t19_apply_gate_open_only === true) {
        out.push({ axis: 't19_apply_gate_open_only', label: 'Apply gate', value: 'open only', monoValue: false });
    }

    if (raw.t19_sponsoring_only === true) {
        out.push({ axis: 't19_sponsoring_only', label: 'Sponsorship', value: 'mentioned', monoValue: false });
    }

    if (raw.t19_relocation_provided_only === true) {
        out.push({ axis: 't19_relocation_provided_only', label: 'Relocation', value: 'mentioned', monoValue: false });
    }

    return out;
});

function onRemove(axis: string): void {
    if (axis === 'query') {
        setQuery('');

        return;
    }

    if (axis === 'languages') {
        // Write the explicit opt-out sentinel so the EN default doesn't
        // refill on next render. Same gesture as unchecking everything
        // in the sidebar.
        setAxis('languages', []);

        return;
    }

    removeAxis(axis);
}

function joinList(items: unknown[]): string {
    return items.filter((x): x is string => typeof x === 'string').join(', ');
}

function upper(s: string): string {
    return s.toUpperCase();
}

// Match the canonical labels used by ResultCard / ClusterCard so the
// chip row and the result-card chips agree on capitalization (avoids
// "Mid senior" in the chip row vs "Mid-Senior" on the card).
const SENIORITY_LABELS: Record<string, string> = {
    entry_level: 'Entry',
    internship: 'Internship',
    associate: 'Associate',
    mid_senior: 'Mid-Senior',
    senior: 'Senior',
    director: 'Director',
    vice_president: 'VP',
    cxo: 'CXO',
};
const WORK_MODE_LABELS: Record<string, string> = {
    on_site: 'On-site',
    remote: 'Remote',
    hybrid: 'Hybrid',
};
function humanizeSeniority(s: string): string {
    return SENIORITY_LABELS[s] ?? s;
}
function humanizeWorkMode(s: string): string {
    return WORK_MODE_LABELS[s] ?? s;
}

function formatMoney(cents: number, currency: string): string {
    const units = cents / 100;
    const symbol = currency === 'EUR' ? '€' : currency === 'GBP' ? '£' : '$';

    if (units >= 1000) {
        return `${symbol}${(units / 1000).toFixed(0)}k`;
    }

    return `${symbol}${units.toFixed(0)}`;
}
</script>

<template>
    <div class="border-rule bg-white border px-4 py-3">
        <div v-if="chips.length === 0" class="font-display text-ink-faint text-[13px] italic">
            No active filters. All European listings are visible.
            Add filters from the sidebar to narrow.
        </div>

        <div v-else class="flex flex-wrap items-center gap-2">
            <FilterChip
                v-for="chip in chips"
                :key="chip.axis"
                :label="chip.label"
                :value="chip.value"
                :mono-value="chip.monoValue"
                @remove="onRemove(chip.axis)"
            />

            <button
                type="button"
                class="font-mono sc text-ink-muted hover:text-oxblood decoration-rule ml-1 text-[11px] tracking-widest underline underline-offset-4"
                @click="clearAll"
            >Clear all</button>
        </div>
    </div>
</template>
