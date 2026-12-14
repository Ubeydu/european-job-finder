<script setup lang="ts">
/**
 * FilterGroup — visual container for one axis in the filter sidebar.
 * Small-caps mono title, optional caption (e.g. count of active picks),
 * hairline divider above. Children slot in below the title.
 *
 * Used by FilterMultiSelect, FilterRangeInput, etc. — keeps the sidebar
 * register uniform.
 */
defineProps<{
    title: string;
    caption?: string;
}>();
</script>

<template>
    <section class="space-y-2">
        <header class="border-rule flex items-baseline gap-2 border-t pt-3">
            <h3 class="font-mono sc text-ink text-[11px] tracking-widest">{{ title }}</h3>
            <span v-if="caption" class="font-mono text-ink-faint text-[10px]">{{ caption }}</span>
        </header>
        <div>
            <slot />
        </div>
    </section>
</template>
