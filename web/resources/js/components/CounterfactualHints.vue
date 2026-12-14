<script setup lang="ts">
/**
 * CounterfactualHints — the "loosen a filter to widen" affordance.
 *
 * Renders HintsEngine output (FE-2, #59): each entry is "removing this
 * whole filter axis would unlock N more jobs", already sorted by unlock
 * size desc. Implements the v1-design-log.md T07 pattern + the T05
 * empty-state recovery ladder. Used in two places (FE-6, #63):
 *   - under §02 on a non-empty page (the user-chosen "full ranked list
 *     near filters" placement; showLabel = true → own eyebrow)
 *   - inside EmptyState's #hint slot on a zero-results page
 *     (showLabel = false → the slot already carries its own label)
 *
 * Each hint is actionable per design-principles §2 (agency framing):
 * clicking loosens that axis via the same URL gesture the chip ×
 * uses — including the languages opt-out sentinel ([]), so the EN
 * default doesn't refill.
 *
 * The engine is axis-level (it probes removing a whole axis), so copy
 * is honestly axis-level ("Loosen Language → +1,170") rather than
 * value-level — we never claim a per-value number we didn't compute.
 */
import { computed } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

export type CounterfactualHint = {
    axis: string;
    with_count: number;
    without_count: number;
    unlocked: number;
    unlock_fraction: number;
};

const props = withDefaults(
    defineProps<{
        hints: CounterfactualHint[];
        showLabel?: boolean;
    }>(),
    { showLabel: true },
);

const { setAxis, removeAxis } = useFilterUrlState();

// Mirror ActiveFilterChips' axis labels so the two rows agree.
const AXIS_LABELS: Record<string, string> = {
    countries: 'Country',
    country_radius: 'Radius',
    languages: 'Language',
    years_max: 'Years',
    roles_top_level: 'Role',
    tech_include: 'Tech',
    tech_exclude: 'Excluded tech',
    seniority: 'Seniority',
    work_mode_buckets: 'Work mode',
    salary_min_cents: 'Salary',
    equity_only: 'Equity',
    industries: 'Industry',
    companies: 'Company',
    company_types: 'Company type',
    imagine_top_choice_only: 'Imagine Top Choice',
    posted_after_unix_ts: 'Posted date',
    t19_apply_gate_open_only: 'Apply gate',
    t19_sponsoring_only: 'Sponsorship',
    t19_relocation_provided_only: 'Relocation',
};

function axisLabel(axis: string): string {
    return AXIS_LABELS[axis] ?? axis.replace(/_/g, ' ');
}

const rows = computed(() =>
    props.hints.map((h) => ({
        axis: h.axis,
        label: axisLabel(h.axis),
        unlocked: h.unlocked.toLocaleString('en-US'),
    })),
);

function loosen(axis: string): void {
    if (axis === 'languages') {
        // Opt-out sentinel — same gesture as the Language chip ×, so the
        // EN smart-default doesn't refill on the next render.
        setAxis('languages', []);

        return;
    }

    removeAxis(axis);
}
</script>

<template>
    <div v-if="rows.length > 0" class="font-mono">
        <div
            v-if="showLabel"
            class="sc text-ink-faint mb-1.5 text-[9.5px] tracking-widest"
        >
            Loosen a filter to widen
        </div>
        <div class="flex flex-wrap items-baseline gap-x-1 gap-y-1.5">
            <template v-for="(row, idx) in rows" :key="row.axis">
                <span v-if="idx > 0" class="text-ink-faint mx-1 select-none">·</span>
                <button
                    type="button"
                    class="text-ink-soft hover:text-oxblood decoration-rule text-[12px] underline underline-offset-4 transition-colors"
                    @click="loosen(row.axis)"
                >
                    Loosen {{ row.label }}
                    <span class="tnum text-ink ml-0.5">→ +{{ row.unlocked }}</span>
                </button>
            </template>
        </div>
    </div>
</template>
