<script setup lang="ts">
/**
 * EmptyState — "No results match your filters." with an optional
 * counterfactual hint slot. FE-6 wraps this with HintsEngine output
 * (e.g. "Removing French would unlock 1,233 jobs in Belgium").
 *
 * Props let the parent override heading + body for related empty states
 * (e.g. "No jobs in this country yet" for a country-scoped view). Hint
 * slot is optional; if no slot content provided, the hint block is omitted.
 *
 * Visual reference: web/public/atelier.html § 05 EmptyState.
 */
withDefaults(
    defineProps<{
        heading?: string;
        body?: string;
    }>(),
    {
        heading: 'No results match your filters.',
        body: 'Filters compose narrowly. Try lifting one to widen the field, or look at the counterfactual hint below.',
    },
);
</script>

<template>
    <div class="border-rule bg-white border px-8 py-14 text-center" role="status">
        <div class="font-display text-[28px] tracking-tight">{{ heading }}</div>
        <p class="font-display text-ink-muted mx-auto mt-3 max-w-[52ch] text-[14.5px] italic">
            {{ body }}
        </p>

        <!-- counterfactual hint slot — FE-6 wraps this with HintsEngine output -->
        <div v-if="$slots.hint" class="border-oxblood mt-7 inline-block border-l-2 py-1 pl-4 text-left">
            <div class="font-mono sc text-ink-faint mb-0.5 text-[9.5px] tracking-widest">
                Counterfactual hint
            </div>
            <div class="font-display text-ink text-[14.5px]">
                <slot name="hint"></slot>
            </div>
        </div>
    </div>
</template>
