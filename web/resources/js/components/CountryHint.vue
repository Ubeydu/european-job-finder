<script setup lang="ts">
/**
 * CountryHint — the multi-country location annotation (issue #79).
 *
 * Single shared component used by ResultCard + ClusterCard so the
 * affordance, copy, and logic cannot silently diverge between the two
 * surfaces (the consistency requirement #79 itself raises). The
 * filter-aware emphasis + country list come from useCountryHint; this
 * component owns only the presentation + the click-to-reveal popover.
 *
 * Why a click popover, not a native `title=`: native tooltips have a
 * browser-controlled delay and no affordance. The faint label keeps the
 * `.sc` uppercase metadata register; the trailing ⓘ is a real
 * `<button>` OUTSIDE any `.sc` element (text-transform: uppercase is
 * inherited and would render U+24D8 ⓘ as U+24B8 Ⓘ), normal-case +
 * cursor-pointer, click toggles an instant inline popover. Newspaper
 * aesthetic: bg-white + hairline border, NO shadow (v1-frontend-aesthetic.md).
 *
 * Renders nothing when the listing spans < 2 Tier-4 countries
 * (decision-C empty-state-graceful — DOM omitted, parents don't gate).
 */
import { onBeforeUnmount, ref } from 'vue';
import { useCountryHint } from '@/composables/useCountryHint';

const props = withDefaults(
    defineProps<{
        countries?: string | null;
        filteredCountries?: string[];
    }>(),
    {
        countries: null,
        filteredCountries: () => [],
    },
);

const { showCountryHint, countryHintLabel, countryHintTitle } = useCountryHint(
    () => props.countries,
    () => props.filteredCountries,
);

const open = ref(false);
let detach: (() => void) | null = null;

function onDocPointer(e: MouseEvent): void {
    if (e.target instanceof Element && e.target.closest('[data-country-hint]')) {
        return;
    }

    close();
}

function onKey(e: KeyboardEvent): void {
    if (e.key === 'Escape') {
        close();
    }
}

function close(): void {
    open.value = false;

    if (detach) {
        detach();
        detach = null;
    }
}

function toggle(): void {
    if (open.value) {
        close();

        return;
    }

    open.value = true;
    // Capture phase so an outside click closes before it does anything
    // else; the in-flight opening click is already past capture on
    // document, so it won't immediately re-close.
    document.addEventListener('click', onDocPointer, true);
    document.addEventListener('keydown', onKey);
    detach = () => {
        document.removeEventListener('click', onDocPointer, true);
        document.removeEventListener('keydown', onKey);
    };
}

onBeforeUnmount(() => {
    if (detach) {
        detach();
    }
});
</script>

<template>
    <span v-if="showCountryHint" data-country-hint class="relative inline-flex items-center gap-1">
        <span class="font-mono sc text-ink-faint text-[11px]">{{ countryHintLabel }}</span>
        <button
            type="button"
            class="font-mono text-ink-faint hover:text-ink-soft cursor-pointer text-[11px] leading-none normal-case transition-colors"
            :aria-label="countryHintTitle"
            :aria-expanded="open"
            @click="toggle"
        >
            <span aria-hidden="true">ⓘ</span>
        </button>
        <span
            v-if="open"
            role="tooltip"
            class="border-rule text-ink-soft absolute top-full left-0 z-20 mt-1 border bg-white px-2 py-1 font-mono text-[11px] whitespace-nowrap normal-case"
        >{{ countryHintTitle }}</span>
    </span>
</template>
