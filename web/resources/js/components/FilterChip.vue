<script setup lang="ts">
/**
 * FilterChip — active filter pill rendered in the results page's
 * active-filters row. Two segments: label+value on the left, × button
 * on the right divided by a vertical rule. Click × emits `remove` —
 * the parent (FE-5 filter UI) decides which axis to drop from URL state.
 *
 * Display formatting (uppercasing language codes, joining multi-value
 * arrays into "EN, DE", composing "≤ 4" / "€60k+") is parent-owned.
 * The chip accepts a pre-formatted string and only chooses font:
 * `monoValue` toggles `font-mono tnum` rendering for numerics / amounts;
 * default is the body sans for textual axis values.
 *
 * Visual reference: web/public/atelier.html § 03.
 */

defineProps<{
    label: string;        // axis name e.g. "Country", "Language", "Years"
    value: string;        // pre-formatted display value e.g. "Germany", "EN, DE", "≤ 4"
    monoValue?: boolean;  // render value in font-mono tnum (for numerics / currency)
}>();

const emit = defineEmits<{
    remove: [];
}>();
</script>

<template>
    <span class="chip border-rule bg-white inline-flex items-stretch border text-[12px]">
        <span class="flex items-center gap-1.5 px-2.5 py-1">
            <span class="font-mono sc text-ink-faint text-[10px] tracking-widest">{{ label }}</span>
            <span :class="monoValue ? 'font-mono tnum text-ink' : 'text-ink'">{{ value }}</span>
        </span>
        <button
            type="button"
            aria-label="remove filter"
            class="chip-x border-rule text-ink-muted font-mono border-l px-2 py-1"
            @click="emit('remove')"
        >×</button>
    </span>
</template>
