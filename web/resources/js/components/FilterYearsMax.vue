<script setup lang="ts">
/**
 * Years-of-experience filter, T09. Single integer "≤ N years experience"
 * — per v1-design-log T09 "heuristic-driven hard filter". A null value
 * means no maximum (show everything).
 *
 * Career-changer helper text per T09: text-extraction recall is uneven
 * across languages (DE coverage 4.2% per findings.md §15), so candidates
 * with no upper bound shouldn't feel they've missed something — and
 * candidates with a tight upper bound see how many records lack the
 * signal at all.
 *
 * Slider for fast picks (0–15); the underlying URL value is unbounded
 * up to 25 (per FilterState's hard cap reflected in years_phase2).
 */
import { computed, ref, watch } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

const { filterState, setAxis } = useFilterUrlState();

const yearsMax = computed<number | null>(() => {
    const v = filterState.value.years_max;

    return typeof v === 'number' ? v : null;
});

// Local drag-time ref so the displayed `≤ N` tracks the thumb live
// during drag. We only commit to the URL on @change (slider release),
// avoiding a router.get() per pixel and the resulting frozen display.
const dragValue = ref<number>(yearsMax.value ?? 15);

watch(yearsMax, (incoming) => {
    if (incoming !== null) {
        dragValue.value = incoming;
    } else {
        dragValue.value = 15;
    }
});

const showsActive = computed<boolean>(() => yearsMax.value !== null);

function onSliderInput(event: Event): void {
    const next = Number((event.target as HTMLInputElement).value);

    if (Number.isFinite(next) && next >= 0 && next <= 15) {
        dragValue.value = next;
    }
}

function onSliderChange(event: Event): void {
    const next = Number((event.target as HTMLInputElement).value);

    if (Number.isFinite(next) && next >= 0 && next <= 15) {
        setAxis('years_max', next);
    }
}

function clearMax(): void {
    setAxis('years_max', null);
}
</script>

<template>
    <div class="space-y-2">
        <div class="flex items-baseline justify-between">
            <span class="font-display text-ink-soft text-[13px]">
                <template v-if="showsActive">
                    ≤ <span class="font-mono tnum">{{ dragValue }}</span> years experience
                </template>
                <template v-else>
                    <span class="text-ink-faint italic">drag to set max · <span class="font-mono tnum">{{ dragValue }}</span></span>
                </template>
            </span>
            <button
                v-if="showsActive"
                type="button"
                class="font-mono sc text-ink-muted hover:text-oxblood text-[10px] tracking-widest underline underline-offset-4"
                @click="clearMax"
            >clear</button>
        </div>

        <input
            type="range"
            min="0"
            max="15"
            step="1"
            class="accent-oxblood w-full cursor-pointer"
            :value="dragValue"
            @input="onSliderInput"
            @change="onSliderChange"
        />

        <p class="font-display text-ink-faint text-[11.5px] italic leading-snug">
            Career-changers: jobs that don't state an experience requirement always show
            through — we never hide a job just because its requirement is unclear.
        </p>
    </div>
</template>
