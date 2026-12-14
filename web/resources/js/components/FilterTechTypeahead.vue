<script setup lang="ts">
/**
 * Tech-stack typeahead, used for both tech_include and tech_exclude per
 * T10. Pure client-side filter over the 389 canonical terms sent in
 * axisOptions — no XHR per keystroke.
 *
 * Pattern:
 *   1. Input + suggestion list (top 8 matches, fuzzy contains).
 *   2. Click suggestion → add to URL array.
 *   3. Selected terms render as chips below with × to remove.
 *
 * Substring match on lowercased term; ranks exact-prefix > contains.
 * Selected terms hidden from suggestions.
 */
import { computed, ref } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

type TechTerm = { value: string; category: string };

const props = defineProps<{
    axis: 'tech_include' | 'tech_exclude';
    label: string;
    terms: TechTerm[];
    // Parent → ecosystem-sister map (#113). Only consumed on the
    // tech_exclude axis to surface the "also hides …" transparency hint.
    relationships?: Record<string, string[]>;
}>();

const { filterState, setAxis } = useFilterUrlState();

const selected = computed<string[]>(() => {
    const v = filterState.value[props.axis];

    return Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string') : [];
});

const inputBuffer = ref('');
const showSuggestions = ref(false);

const suggestions = computed<TechTerm[]>(() => {
    const needle = inputBuffer.value.trim().toLowerCase();

    if (needle === '') {
        return [];
    }

    const sel = new Set(selected.value.map((s) => s.toLowerCase()));
    const prefix: TechTerm[] = [];
    const contains: TechTerm[] = [];

    for (const t of props.terms) {
        const lc = t.value.toLowerCase();

        if (sel.has(lc)) {
            continue;
        }

        if (lc.startsWith(needle)) {
            prefix.push(t);
        } else if (lc.includes(needle)) {
            contains.push(t);
        }

        if (prefix.length >= 8) {
            break;
        }
    }

    return [...prefix, ...contains].slice(0, 8);
});

function add(term: string): void {
    const next = [...selected.value, term];
    setAxis(props.axis, next);
    inputBuffer.value = '';
    showSuggestions.value = false;
}

function remove(term: string): void {
    const next = selected.value.filter((s) => s !== term);
    setAxis(props.axis, next.length === 0 ? null : next);
}

function onBlur(): void {
    // Delay so a mousedown on a suggestion fires before the dropdown closes.
    window.setTimeout(() => {
        showSuggestions.value = false;
    }, 120);
}

// Transparency hint (#113 exclude / #121 include): when a selected term is a
// parent language in the relationship map, surface the ecosystem sisters the
// expansion also pulls in. Mirrors the QueryBuilder expansion that runs
// server-side. Shown on BOTH axes — the verb differs (exclude "also hides",
// include "also includes"); see hintVerb.
const expansionHints = computed<{ parent: string; sisters: string[] }[]>(() => {
    if (!props.relationships) {
        return [];
    }

    const map = props.relationships;
    const out: { parent: string; sisters: string[] }[] = [];

    for (const term of selected.value) {
        const sisters = map[term];

        if (sisters?.length) {
            out.push({ parent: term, sisters });
        }
    }

    return out;
});

// Hint verb per axis: exclude "also hides" the ecosystem, include "also
// includes" it (#121). Both consume the same TechRelationships map.
const hintVerb = computed(() => (props.axis === 'tech_exclude' ? 'hides' : 'includes'));
</script>

<template>
    <div class="space-y-2">
        <div class="font-mono sc text-ink-faint text-[10px]">{{ label }}</div>

        <div class="relative">
            <input
                v-model="inputBuffer"
                type="text"
                autocomplete="off"
                spellcheck="false"
                placeholder="type to find a tech term…"
                class="border-rule text-ink placeholder:text-ink-faint w-full border bg-white px-2 py-1.5 font-sans text-[12.5px] outline-none focus:border-ink-faint"
                @focus="showSuggestions = true"
                @input="showSuggestions = true"
                @blur="onBlur"
            />

            <ul
                v-if="showSuggestions && suggestions.length > 0"
                class="border-rule absolute z-20 mt-1 max-h-60 w-full overflow-y-auto border bg-white"
            >
                <li
                    v-for="t in suggestions"
                    :key="t.value"
                    class="hover:bg-paper-deep flex cursor-pointer items-baseline justify-between px-2 py-1 text-[12.5px]"
                    @mousedown.prevent="add(t.value)"
                >
                    <span class="text-ink">{{ t.value }}</span>
                    <span class="font-mono text-ink-faint text-[9px] sc">{{ t.category }}</span>
                </li>
            </ul>
        </div>

        <div v-if="selected.length > 0" class="flex flex-wrap gap-1.5">
            <span
                v-for="term in selected"
                :key="term"
                class="border-rule text-ink-soft inline-flex items-stretch border bg-white font-mono text-[11px]"
            >
                <span class="px-1.5 py-0.5">{{ term }}</span>
                <button
                    type="button"
                    aria-label="remove"
                    class="border-rule text-ink-muted hover:text-oxblood border-l px-1.5 py-0.5"
                    @click="remove(term)"
                >×</button>
            </span>
        </div>

        <div v-if="expansionHints.length > 0" class="space-y-1">
            <p
                v-for="hint in expansionHints"
                :key="hint.parent"
                class="text-ink-faint font-mono text-[10px] leading-snug italic"
            >
                Also {{ hintVerb }} the <span class="text-ink-muted not-italic">{{ hint.parent }}</span> ecosystem:
                {{ hint.sisters.join(', ') }}.
            </p>
        </div>
    </div>
</template>
