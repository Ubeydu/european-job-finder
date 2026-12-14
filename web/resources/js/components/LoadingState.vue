<script setup lang="ts">
/**
 * LoadingState — N skeleton card-shaped placeholders shown while results
 * fetch in flight. Mirrors the ResultCard structure (header strip with
 * chips, title, meta, description lines) so the layout doesn't reflow
 * when real cards arrive.
 *
 * The `.shimmer` class (app.css) animates a slow paper-damp gradient —
 * intentional 2.6s ease loop, not a GPU-rave shimmer.
 *
 * Visual reference: web/public/atelier.html § 05 LoadingState.
 */
withDefaults(
    defineProps<{
        count?: number;
    }>(),
    {
        count: 3,
    },
);
</script>

<template>
    <div class="space-y-4" role="status" aria-live="polite" aria-label="loading results">
        <div
            v-for="i in count"
            :key="i"
            class="border-rule bg-white border p-6"
        >
            <div class="mb-4 flex items-center justify-between">
                <div class="shimmer h-3 w-32"></div>
                <div class="flex gap-1.5">
                    <div class="shimmer h-4 w-12"></div>
                    <div class="shimmer h-4 w-14"></div>
                    <div class="shimmer h-4 w-9"></div>
                </div>
            </div>
            <div class="shimmer mb-2 h-6 w-2/3"></div>
            <div class="shimmer mb-4 h-3 w-1/3"></div>
            <div class="shimmer mb-1.5 h-3 w-full"></div>
            <div class="shimmer mb-1.5 h-3 w-5/6"></div>
            <div class="shimmer h-3 w-3/4"></div>
        </div>
    </div>
</template>
