<script setup lang="ts">
/**
 * ApplyToggle — client-only "Mark applied" toggle for issue #88.
 *
 * A small secondary button rendered beside primary Apply / Read more
 * affordances on ResultCard, ClusterCard (per-member), and JobDetail.
 * Reads + writes the visitor's localStorage applied-set via
 * useAppliedJobs. Keyed on the EXACT listing id — never the cluster
 * canonical (findings.md §18 pt 3).
 *
 * Three visible states:
 *   - unmarked:        [ Mark applied ]    (hairline border, ink-soft)
 *   - marked (rest):   [ ✓ Applied ]       (oxblood tint, oxblood ink)
 *   - marked (hover):  [ ✕ Un-mark ]       (same tone, swap copy)
 *
 * The hover swap is the un-toggle affordance — without it the marked
 * state reads as a status badge rather than a toggle. Matches the
 * editorial register established by .stamp / Badge.vue but lighter
 * (this is secondary to Read more / Apply Now, never primary).
 *
 * `@click.stop` prevents the click bubbling up through ClusterCard's
 * card-level expand/collapse handler.
 */
import { computed, ref } from 'vue';
import { useAppliedJobs } from '@/composables/useAppliedJobs';

const props = withDefaults(
    defineProps<{
        id: number;
        /**
         * `default` — peers with ResultCard's footer Read more (px-5 py-2).
         * `compact` — peers with ClusterCard's per-member Read more (text-[10px]).
         */
        size?: 'default' | 'compact';
    }>(),
    {
        size: 'default',
    },
);

const { isApplied, toggleApplied } = useAppliedJobs();

const sizeClasses = computed(() =>
    props.size === 'compact'
        ? 'gap-1 px-2 py-0.5 text-[10px]'
        : 'gap-1.5 px-5 py-2 text-[13px] font-medium',
);

const hovered = ref(false);

const applied = computed(() => isApplied(props.id));

const label = computed(() => {
    if (!applied.value) {
        return 'Mark applied';
    }

    return hovered.value ? '✕ Un-mark' : '✓ Applied';
});

const ariaLabel = computed(() =>
    applied.value
        ? `Mark this job as not applied (id ${props.id})`
        : `Mark this job as applied (id ${props.id})`,
);

function onClick(event: MouseEvent): void {
    event.stopPropagation();
    toggleApplied(props.id);
}
</script>

<template>
    <button
        type="button"
        :aria-label="ariaLabel"
        :aria-pressed="applied"
        class="apply-toggle font-mono sc inline-flex items-center border tracking-widest transition-colors"
        :class="[
            sizeClasses,
            applied
                ? 'border-oxblood/40 bg-oxblood-tint text-oxblood hover:border-oxblood'
                : 'border-rule text-ink-muted hover:border-oxblood hover:text-oxblood',
        ]"
        @click="onClick"
        @mouseenter="hovered = true"
        @mouseleave="hovered = false"
    >
        {{ label }}
    </button>
</template>
