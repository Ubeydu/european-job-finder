<script setup lang="ts">
/**
 * Badge — T19 evidence badge for sponsorship / relocation signals.
 *
 * Soft-evidence doctrine (design-principles §3 + findings.md §19): the badge
 * surfaces *that the JD mentioned something*, not what the candidate's
 * outcome will be. Copy reads "Mentions visa sponsorship", not "Offers
 * sponsorship". The candidate decides; we surface.
 *
 * Decision C (v1-frontend-plan.md, empty-state-graceful): when the
 * underlying data is null or carries the `none_stated` sentinel, this
 * component returns no DOM at all — the parent doesn't need to gate it.
 *
 * Three visual tones:
 *   ✓ positive  (sponsoring_stated, provided)                  forest ink
 *   ? ambiguous (genuinely_ambiguous, sponsorship_genuinely_ambiguous)  mustard
 *   ✗ negative  (no_sponsorship_stated, not_provided)         oxblood
 *
 * Visual reference: web/public/atelier.html § 04.
 */
import { computed } from 'vue';

type Kind = 'sponsorship' | 'relocation';
type Tone = 'positive' | 'warning' | 'negative';

interface Variant {
    tone: Tone;
    symbol: string;
    label: string;
}

const props = defineProps<{
    kind: Kind;
    value: string | null | undefined;
}>();

/**
 * Maps a (kind, value) pair to its visual variant.
 * Returns null when the value is silent (none_stated / empty) — the badge
 * should not render in that case per decision C.
 */
function resolveVariant(kind: Kind, value: string | null | undefined): Variant | null {
    if (value === null || value === undefined || value === '' || value === 'none_stated') {
        return null;
    }

    if (kind === 'sponsorship') {
        switch (value) {
            case 'sponsoring_stated':
                return { tone: 'positive', symbol: '✓', label: 'Mentions visa sponsorship' };
            case 'no_sponsorship_stated':
                return { tone: 'negative', symbol: '✗', label: 'No sponsorship mentioned' };
            case 'genuinely_ambiguous':
            case 'sponsorship_genuinely_ambiguous':
                return { tone: 'warning', symbol: '?', label: 'Sponsorship language unclear' };
            default:
                return null;
        }
    }

    if (kind === 'relocation') {
        switch (value) {
            case 'provided':
                return { tone: 'positive', symbol: '✓', label: 'Mentions relocation package' };
            case 'not_provided':
                return { tone: 'negative', symbol: '✗', label: 'No relocation mentioned' };
            case 'genuinely_ambiguous':
                return { tone: 'warning', symbol: '?', label: 'Relocation language unclear' };
            default:
                return null;
        }
    }

    return null;
}

const variant = computed(() => resolveVariant(props.kind, props.value));

const toneClasses = computed(() => {
    if (!variant.value) {
return '';
}

    switch (variant.value.tone) {
        case 'positive':
            return 'text-positive bg-positive-tint border-positive/30';
        case 'warning':
            return 'text-warning bg-warning-tint border-warning/30';
        case 'negative':
            return 'text-oxblood bg-oxblood-tint border-oxblood/30';
    }

    return '';
});
</script>

<template>
    <span
        v-if="variant"
        class="inline-flex items-center gap-1.5 border px-2 py-0.5 text-[11px]"
        :class="toneClasses"
    >
        <span class="font-mono text-[10px]" :class="{ italic: variant.tone === 'warning' }">{{ variant.symbol }}</span>
        <span class="sc tracking-wider">{{ variant.label }}</span>
    </span>
</template>
