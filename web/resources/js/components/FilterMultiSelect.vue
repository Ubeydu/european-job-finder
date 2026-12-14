<script setup lang="ts">
/**
 * Generic multi-select checkbox list. Drives one URL axis directly via
 * useFilterUrlState — pass the axis name + option list + the resolved
 * current value (from filterState).
 *
 * Long lists collapse to the first `previewCount` entries with a
 * "show all (N)" toggle. Empty selection = axis absent from URL; passing
 * an empty array would write `[]` which the codec drops.
 *
 * Item type is generic so both string-valued axes (languages, seniority,
 * industries) and int-valued axes (roles_top_level) compose cleanly.
 */
import { computed, ref } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

type Primitive = string | number;

type Option = {
    value: Primitive;
    label: string;
    count?: number;
    /**
     * How `count` should be rendered. 'absolute' (default) → plain
     * number. 'delta' → prefixed with `+` (the count is the extra
     * results unlocked by toggling this option on, not an absolute
     * total). Used by the language axis to surface "what would adding
     * this language unlock" without forcing the candidate to subtract
     * the current total in their head.
     */
    count_kind?: 'absolute' | 'delta';
};

const props = defineProps<{
    axis: string;
    options: Option[];
    currentValues: Primitive[] | null;
    previewCount?: number;
    /**
     * What to write when the selection becomes empty. Default `null`
     * (which removes the axis from the URL — appropriate for axes whose
     * default is "no filter"). Pass `[]` for axes with a non-null
     * default (e.g. languages: emptying writes `[]` to express
     * "explicit opt-out of the EN default").
     */
    emptyValue?: Primitive[] | null;
}>();

const { setAxis } = useFilterUrlState();

const previewLimit = computed(() => props.previewCount ?? 8);
const expanded = ref(false);

const visibleOptions = computed(() =>
    expanded.value || props.options.length <= previewLimit.value
        ? props.options
        : props.options.slice(0, previewLimit.value),
);

const selectedSet = computed<Set<Primitive>>(() => {
    return new Set(props.currentValues ?? []);
});

function isChecked(value: Primitive): boolean {
    return selectedSet.value.has(value);
}

function toggle(value: Primitive): void {
    const next = new Set(selectedSet.value);

    if (next.has(value)) {
        next.delete(value);
    } else {
        next.add(value);
    }

    if (next.size === 0) {
        setAxis(props.axis, props.emptyValue ?? null);

        return;
    }

    // Preserve the option-list order so the URL is deterministic.
    const ordered = props.options.map((o) => o.value).filter((v) => next.has(v));
    setAxis(props.axis, ordered);
}

function formatCount(opt: Option): string {
    if (typeof opt.count !== 'number') {
        return '';
    }

    if (opt.count_kind === 'delta') {
        // Sign-prefixed: +6,259 (extra unlocked), +0 (no impact).
        // Negative deltas aren't expected for unchecked-add cases but
        // we render them gracefully ("−12") if they ever appear.
        const sign = opt.count < 0 ? '−' : '+';
        const magnitude = Math.abs(opt.count).toLocaleString('en-US');

        return `${sign}${magnitude}`;
    }

    return opt.count.toLocaleString('en-US');
}
</script>

<template>
    <ul class="space-y-1.5">
        <li v-for="opt in visibleOptions" :key="String(opt.value)">
            <label class="hover:text-ink text-ink-soft flex cursor-pointer items-center gap-2 text-[13px]">
                <input
                    type="checkbox"
                    class="border-rule accent-oxblood size-3.5 shrink-0 cursor-pointer border"
                    :checked="isChecked(opt.value)"
                    @change="toggle(opt.value)"
                />
                <span class="flex-1">{{ opt.label }}</span>
                <span v-if="typeof opt.count === 'number'" class="font-mono tnum text-ink-faint text-[10px]">
                    {{ formatCount(opt) }}
                </span>
            </label>
        </li>

        <li v-if="options.length > previewLimit">
            <button
                type="button"
                class="font-mono sc text-ink-muted hover:text-oxblood text-[10px] tracking-widest underline underline-offset-4"
                @click="expanded = !expanded"
            >
                {{ expanded ? 'show less' : `show all (${options.length})` }}
            </button>
        </li>
    </ul>
</template>
