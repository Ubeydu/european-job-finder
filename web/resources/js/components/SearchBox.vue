<script setup lang="ts">
/**
 * Free-text search box, FE-5 § 01. Wired to ?q= via useFilterUrlState.
 * 250 ms debounce per v1-frontend-plan.md Note 4 (Imagine's portal fires
 * an XHR per keystroke; we do better).
 *
 * Initial value comes from the URL on page load. The local `model` ref
 * drives the URL after that — we don't overwrite it from `q` while the
 * input has focus, since that would clobber what the user is typing
 * across the debounced Inertia visit.
 *
 * Pressing Enter flushes the debounce immediately; the × clear-button
 * resets both the input and the URL synchronously.
 */
import { ref, watch } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

const { q, setQuery, setQueryDebounced } = useFilterUrlState();

const model = ref<string>(q.value);
const inputEl = ref<HTMLInputElement | null>(null);

watch(q, (incoming) => {
    // Re-sync from URL only when the user isn't actively editing.
    if (document.activeElement !== inputEl.value) {
        model.value = incoming;
    }
});

function onInput(): void {
    setQueryDebounced(model.value);
}

function onSubmit(event: Event): void {
    event.preventDefault();
    setQuery(model.value);
    inputEl.value?.blur();
}

function clear(): void {
    model.value = '';
    setQuery('');
    inputEl.value?.focus();
}
</script>

<template>
    <div>
        <form
            class="border-rule bg-white flex items-center gap-2 border px-4 py-3"
            @submit="onSubmit"
        >
            <span class="font-mono sc text-ink-faint shrink-0 text-[10px]">?q=</span>

            <input
                ref="inputEl"
                v-model="model"
                type="search"
                inputmode="search"
                autocomplete="off"
                spellcheck="false"
                placeholder="search jobs by title or description…"
                class="text-ink placeholder:text-ink-faint flex-1 bg-transparent font-sans text-[15px] leading-none outline-none"
                @input="onInput"
            />

            <button
                v-if="model !== ''"
                type="button"
                class="font-mono sc text-ink-muted hover:text-oxblood shrink-0 text-[11px] tracking-widest"
                aria-label="Clear search"
                @click="clear"
            >
                clear ×
            </button>
        </form>
        <!-- Proactive mode-discovery hint (#94 follow-up): teaches the
             benefit of commas before the candidate has to discover it
             via the empty-state tips. -->
        <p class="font-display text-ink-muted mt-2 text-[12.5px] italic">
            Use commas to search for multiple keywords: <span class="font-mono not-italic text-ink-muted">react, lead, ai</span>.
        </p>
    </div>
</template>
