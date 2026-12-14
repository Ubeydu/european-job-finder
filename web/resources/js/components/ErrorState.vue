<script setup lang="ts">
/**
 * ErrorState — surfaced when the search service didn't return in time
 * or the response was malformed. Emits `retry` when the retry stamp
 * is clicked; parent (FE-6 results page) decides whether that triggers
 * a router reload, a manual fetch, or something else.
 *
 * The eyebrow / heading / body / retry-label are all overridable so
 * the same component can render unrelated error cases (job-detail page,
 * dropdown failure, etc.) without forking.
 *
 * Visual reference: web/public/atelier.html § 05 ErrorState.
 */
withDefaults(
    defineProps<{
        eyebrow?: string;
        heading?: string;
        body?: string;
        retryLabel?: string;
        showRetry?: boolean;
    }>(),
    {
        eyebrow: 'Error · request failed',
        heading: "Couldn't load results.",
        body: "The search didn't return in time. Refresh to try again — this is usually temporary.",
        retryLabel: 'Retry',
        showRetry: true,
    },
);

const emit = defineEmits<{
    retry: [];
}>();
</script>

<template>
    <div class="border-rule bg-white border px-8 py-10 text-center" role="alert">
        <div class="font-mono sc text-oxblood mb-3 text-[10px] tracking-widest">{{ eyebrow }}</div>
        <div class="font-display text-[22px] tracking-tight">{{ heading }}</div>
        <p class="font-display text-ink-muted mx-auto mt-2 max-w-[44ch] text-[14px] italic">
            {{ body }}
        </p>
        <button
            v-if="showRetry"
            type="button"
            class="stamp sc mt-5 inline-flex items-center gap-2 px-5 py-2 text-[13px] font-medium"
            @click="emit('retry')"
        >
            {{ retryLabel }}<span class="font-mono">↻</span>
        </button>
    </div>
</template>
