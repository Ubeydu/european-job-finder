<script setup lang="ts">
/**
 * TechHint — the "these chips aren't all hard requirements" disclaimer (issue #138).
 *
 * Single shared component used by ResultCard + JobDetail so the affordance,
 * copy, and popover behaviour cannot silently diverge between the two chip
 * surfaces (the same consistency reasoning #79 used for CountryHint).
 *
 * Why a blanket disclaimer and NOT per-chip required/nice styling: the
 * required-vs-nice split is Phase-4 *inference* (82.1% 3-bucket accuracy,
 * findings.md §17), not something HR declared. #121 built per-chip modality
 * styling and deliberately removed it (findings.md §24 "De-assertiveness
 * decision") because styling each chip would assert a confidence the data
 * can't back. One corpus-level "not all are hard requirements" line is honest
 * (design-principles §13) without claiming we know WHICH chip is which.
 *
 * Why a click popover, not a native `title=`: native tooltips have a
 * browser-controlled delay and no affordance. The trailing ⓘ is a real
 * `<button>` kept OUTSIDE any `.sc` element — `text-transform: uppercase` is
 * inherited and would render U+24D8 ⓘ as U+24B8 Ⓘ (the CountryHint glyph
 * lesson) — normal-case + cursor-pointer, click toggles an instant inline
 * popover. Newspaper aesthetic: bg-white + hairline border, NO shadow
 * (v1-frontend-aesthetic.md). Mechanics mirror CountryHint.vue.
 */
import { onBeforeUnmount, ref } from 'vue';

const COPY = 'Mentioned in the job description — not all are hard requirements.';

const open = ref(false);
let detach: (() => void) | null = null;

function onDocPointer(e: MouseEvent): void {
    if (e.target instanceof Element && e.target.closest('[data-tech-hint]')) {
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

// Hover reveal (#138). Pointer presence already implies focus, so no
// outside-click/Escape listeners are needed — mouseleave closes it.
function show(): void {
    open.value = true;
}

function toggle(): void {
    if (open.value) {
        close();

        return;
    }

    open.value = true;
    // Capture phase so an outside click closes before it does anything else;
    // the in-flight opening click is already past capture on document, so it
    // won't immediately re-close.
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
    <span data-tech-hint class="relative inline-flex items-center" @mouseenter="show" @mouseleave="close">
        <button
            type="button"
            class="font-mono text-ink-faint hover:text-ink-soft cursor-pointer text-[11px] leading-none normal-case transition-colors"
            :aria-label="COPY"
            :aria-expanded="open"
            @click="toggle"
        >
            <span aria-hidden="true">ⓘ</span>
        </button>
        <span
            v-if="open"
            role="tooltip"
            class="border-rule text-ink-soft absolute top-full left-0 z-20 mt-1 max-w-[260px] border bg-white px-2 py-1 font-mono text-[11px] leading-snug normal-case"
        >{{ COPY }}</span>
    </span>
</template>
