<script setup lang="ts">
/**
 * SearchTips — smart empty-state recovery (#94 / #104).
 *
 * Renders the EmptyStateTips PHP class output. Three tip kinds, each
 * with its own copy + clickable Inertia Link to a pre-built URL the
 * backend composed via FilterStateCodec:
 *
 *   - tech_filter_suggestion: "Try the Tech: Laravel filter — 4 jobs"
 *     (highest signal — concept-aware via Phase 4 extractor)
 *   - try_keyword_mode:       "Or try comma syntax: laravel, developer"
 *     (phrase mode returned 0 → suggest scattered-keyword mode)
 *   - chunk_not_found:        "The chunk \"ai native\" doesn't exist
 *     as a phrase. Try react, lead, ai, native instead."
 *     (keyword mode returned 0 because a multi-word chunk has no
 *     corpus presence; suggest splitting that chunk)
 *
 * Visual register (newspaper-of-record per v1-frontend-aesthetic.md):
 * font-mono, small body, oxblood-on-hover for the clickable suggestion.
 * Matches the CounterfactualHints style — same recovery ladder spot.
 *
 * Sibling components in the empty-state recovery block:
 *   - EmptyState (the "no results" frame + counterfactual hints slot)
 *   - SearchTips (this — query-side suggestions)
 *   - "Reset all filters" button (nuclear option)
 *
 * Honest-by-design: never shown when the page has results. Per
 * design-principles.md §3 + §11 — surface only when there's an actual
 * empty state to recover from.
 */
import { Link } from '@inertiajs/vue3';

export type SearchTip =
    | {
          kind: 'tech_filter_suggestion';
          term: string;
          count: number;
          suggested_url: string;
      }
    | {
          kind: 'try_keyword_mode';
          suggested_query: string;
          suggested_url: string;
      }
    | {
          kind: 'chunk_not_found';
          chunk: string;
          suggested_query: string;
          suggested_url: string;
      };

defineProps<{
    tips: SearchTip[];
}>();

// Tailwind class shared by every clickable suggestion. Matches
// CounterfactualHints (text-ink-soft default → text-oxblood hover,
// rule-color underline).
const linkClass =
    'text-ink-soft hover:text-oxblood decoration-rule underline underline-offset-4 transition-colors';
</script>

<template>
    <div class="font-mono">
        <div class="sc text-ink-faint mb-2 text-[9.5px] tracking-widest">
            Search tips
        </div>
        <ul class="text-ink-soft space-y-1.5 text-[12.5px] leading-snug">
            <li v-for="(tip, idx) in tips" :key="idx">
                <template v-if="tip.kind === 'tech_filter_suggestion'">
                    Try the
                    <Link :href="tip.suggested_url" :class="linkClass">
                        <span class="sc">Tech: {{ tip.term }}</span>
                    </Link>
                    filter —
                    <span class="text-ink tnum">{{ tip.count.toLocaleString('en-US') }}</span>
                    {{ tip.count === 1 ? 'job' : 'jobs' }}.
                </template>

                <template v-else-if="tip.kind === 'try_keyword_mode'">
                    Or try comma syntax:
                    <Link :href="tip.suggested_url" :class="linkClass">
                        <span class="tnum">{{ tip.suggested_query }}</span>
                    </Link>
                </template>

                <template v-else-if="tip.kind === 'chunk_not_found'">
                    The chunk
                    <span class="text-ink tnum">&ldquo;{{ tip.chunk }}&rdquo;</span>
                    isn't a phrase anywhere in the listings. Try
                    <Link :href="tip.suggested_url" :class="linkClass">
                        <span class="tnum">{{ tip.suggested_query }}</span>
                    </Link>
                    instead.
                </template>
            </li>
        </ul>
    </div>
</template>
