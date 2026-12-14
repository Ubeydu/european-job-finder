<script setup lang="ts">
/**
 * ClusterCard — collapsed cluster group (cluster_size > 1).
 *
 * Renders one cluster of similar postings (Phase 5 dedup output). The
 * canonical's metadata fills the header/title; the banner surfaces honestly
 * "what varies across members" per design-principles §12. Click anywhere
 * on the card or the chevron to expand inline; expanded members render as
 * compact rows with their own per-member Apply links.
 *
 * Hard rule (design-principles §3 + §11, locked-in via v1-design-log T01–T03):
 * the UI NEVER claims equivalence between members. No "duplicate", no
 * "95% confident". The copy says "+N similar" and "what differs across them".
 * Authorship beats analysis.
 *
 * UI state only: the expanded/collapsed flag is local `ref`. NOT persisted
 * to URL (Note 2 — URL state is for filters, not view state).
 *
 * cluster_strategy is intentionally NOT a prop. The UI must never tier
 * confidence on which pipeline-strategy (s1 vs s2_t085) caught the cluster —
 * see findings.md §18 "Implications for filter UX" item 4.
 *
 * Visual reference: web/public/atelier.html § 02 + § 02b.
 */
import { Link } from '@inertiajs/vue3';
import { computed, ref } from 'vue';
import ApplyToggle from '@/components/ApplyToggle.vue';
import CountryHint from '@/components/CountryHint.vue';
import { show as jobShow } from '@/routes/jobs';

export interface ClusterMember {
    id: number;
    title: string;
    url: string;
    city?: string | null;
}

const props = withDefaults(
    defineProps<{
        // canonical's metadata — fills header strip + title block
        id: number;
        title: string;
        organization: string;
        location?: string | null;
        // Issue #79 multi-country hint (see useCountryHint). The cluster
        // head is itself a canonical listing, so it carries the same
        // searchable-countries signal as a standalone ResultCard.
        countries?: string | null;
        filteredCountries?: string[];
        seniority?: string | null;
        workMode?: string | null;
        primaryLanguage?: string | null;
        rolePath?: string | null;
        roleConfidence?: 'high' | 'low' | null;

        // cluster-specific
        varyDescription: string;          // e.g. "across 71 cities in Germany"
        members: ClusterMember[];          // sub-rows for expanded view
        totalMemberCount: number;          // total loaded siblings (canonical not included)
        initiallyExpanded?: boolean;
    }>(),
    {
        location: null,
        countries: null,
        filteredCountries: () => [],
        seniority: null,
        workMode: null,
        primaryLanguage: null,
        rolePath: null,
        roleConfidence: null,
        initiallyExpanded: false,
    },
);

const expanded = ref(props.initiallyExpanded);

function toggle(): void {
    expanded.value = !expanded.value;
}

const SENIORITY_LABELS: Record<string, string> = {
    entry_level: 'Entry',
    internship: 'Internship',
    associate: 'Associate',
    mid_senior: 'Mid-Senior',
    senior: 'Senior',
    director: 'Director',
    vice_president: 'VP',
    cxo: 'CXO',
};

const WORK_MODE_LABELS: Record<string, string> = {
    on_site: 'On-site',
    remote: 'Remote',
    hybrid: 'Hybrid',
};

const seniorityLabel = computed(() => (props.seniority ? (SENIORITY_LABELS[props.seniority] ?? props.seniority) : null));
const workModeLabel = computed(() => (props.workMode ? (WORK_MODE_LABELS[props.workMode] ?? props.workMode) : null));
const languageLabel = computed(() => (props.primaryLanguage ? props.primaryLanguage.toUpperCase() : null));
const hasChipsRow = computed(() =>
    seniorityLabel.value !== null
    || workModeLabel.value !== null
    || languageLabel.value !== null
    || (typeof props.location === 'string' && props.location !== ''),
);

const similarCount = computed(() => Math.max(0, props.totalMemberCount));

const moreCount = computed(() => Math.max(0, props.totalMemberCount - props.members.length));

const confidenceDotClass = computed(() => {
    if (props.roleConfidence === 'high') {
return 'bg-positive';
}

    if (props.roleConfidence === 'low') {
return 'bg-warning';
}

    return 'bg-ink-faint';
});

const confidenceTitle = computed(() => {
    if (props.roleConfidence === 'high') {
return 'role match · high confidence (heuristic)';
}

    if (props.roleConfidence === 'low') {
return 'role match · low confidence (LLM-assigned)';
}

    return null;
});

const ariaLabel = computed(() => (expanded.value ? 'collapse cluster' : 'expand cluster'));
</script>

<template>
    <article
        class="card-hover cluster-stack border-rule bg-white cursor-pointer border select-none"
        :class="{ expanded }"
        @click="toggle"
    >
        <!-- header strip: org left, location + chips right -->
        <div class="border-rule-soft flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b px-6 py-3">
            <div class="flex min-w-0 items-baseline gap-3">
                <span class="font-mono sc text-ink-soft text-[12px] tracking-[0.14em]">{{ organization }}</span>
            </div>
            <div v-if="hasChipsRow" class="flex flex-wrap items-center gap-1.5">
                <span
                    v-if="location"
                    class="font-mono sc text-ink border-rule border px-1.5 py-0.5 text-[11.5px]"
                    :title="location"
                >{{ location }}</span>
                <!-- #79 multi-country hint (shared component; renders nothing
                     for single-country listings). -->
                <CountryHint :countries="countries" :filtered-countries="filteredCountries" />
                <span
                    v-if="seniorityLabel"
                    class="font-mono sc text-ink-soft border-rule border px-1.5 py-0.5 text-[11.5px]"
                >{{ seniorityLabel }}</span>
                <span
                    v-if="workModeLabel"
                    class="font-mono sc text-ink-soft border-rule border px-1.5 py-0.5 text-[11.5px]"
                >{{ workModeLabel }}</span>
                <span
                    v-if="languageLabel"
                    class="font-mono sc text-ink-soft border-rule border px-1.5 py-0.5 text-[11.5px]"
                >{{ languageLabel }}</span>
            </div>
        </div>

        <!-- title block — canonical's title links to /jobs/{id} -->
        <div class="px-6 pt-5 pb-3">
            <h3 class="font-display text-[25px] leading-[1.15] tracking-[-0.005em]">
                <Link :href="jobShow.url(id)" class="title-link" @click.stop>{{ title }}</Link>
            </h3>
            <div class="text-ink-muted mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px]">
                <span class="font-mono text-[11px]">id {{ id }}</span>
                <template v-if="rolePath">
                    <span class="text-ink-faint">·</span>
                    <span>{{ rolePath }}</span>
                </template>
                <span
                    v-if="roleConfidence"
                    class="ml-1 inline-block h-1.5 w-1.5 rounded-full"
                    :class="confidenceDotClass"
                    :title="confidenceTitle ?? undefined"
                ></span>
            </div>
        </div>

        <!-- cluster banner: count + variation prose + chevron -->
        <div
            class="border-rule bg-paper mx-6 mb-4 flex items-center justify-between gap-4 border-y px-6 py-3"
        >
            <div class="flex min-w-0 items-baseline gap-3">
                <span class="font-mono tnum text-ink text-[15px]">+{{ similarCount }}</span>
                <span class="font-display text-ink-soft text-[14px] italic">
                    similar &mdash; {{ varyDescription }}
                </span>
            </div>
            <button
                type="button"
                :aria-label="ariaLabel"
                class="cluster-chev text-ink-muted hover:text-oxblood shrink-0 transition-colors"
                @click.stop="toggle"
            >
                <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                    <path
                        d="M5 8l5 5 5-5"
                        stroke="currentColor"
                        stroke-width="1.5"
                        stroke-linecap="round"
                        stroke-linejoin="round"
                    />
                </svg>
            </button>
        </div>

        <!-- Expanded member rows. Height/scroll live in CSS (.cluster-members
             + .cluster-stack.expanded): capped at 800px and scrollable, with a
             visible hairline scrollbar as the "there's more" cue.
             `@click.stop` is load-bearing now that the region scrolls — the
             card root carries `@click="toggle"`, so without it a click on the
             scrollbar (or on blank space between rows) bubbles up and
             collapses the very list the candidate is reading. -->
        <div class="cluster-members px-6" @click.stop>
            <ul class="border-rule-soft -mt-1 mb-4 border-t">
                <li
                    v-for="(member, idx) in members"
                    :key="member.id"
                    class="border-rule-soft flex items-center justify-between gap-4 py-2.5"
                    :class="{ 'border-b': idx < members.length - 1 || moreCount > 0 }"
                >
                    <div class="min-w-0">
                        <div class="font-display truncate text-[14.5px]">{{ member.title }}</div>
                        <div
                            v-if="member.city"
                            class="font-mono sc text-ink-faint mt-0.5 text-[10.5px]"
                        >id {{ member.id }} · {{ member.city }}</div>
                        <div
                            v-else
                            class="font-mono sc text-ink-faint mt-0.5 text-[10.5px]"
                        >id {{ member.id }}</div>
                    </div>
                    <!-- per-member "Read more" navigates to that member's detail page
                         in a new tab. Apply happens on the detail page itself (FE-7).
                         `rel="noopener"` only (NOT noopener noreferrer): the same-origin
                         Referer feeds JobController@show's backUrl so the detail page
                         can wire "← Back to results" back to the filtered URL.
                         The ApplyToggle is keyed on this exact member id — marking a
                         sibling never propagates to the canonical (findings.md §18 pt 3). -->
                    <div class="flex shrink-0 items-center gap-3">
                        <ApplyToggle :id="member.id" size="compact" />
                        <a
                            :href="jobShow.url(member.id)"
                            target="_blank"
                            rel="noopener"
                            class="font-mono sc text-ink-soft hover:text-oxblood text-[10px] tracking-widest"
                            @click.stop
                        >Read more <span class="inline-block text-[1.4em] leading-none -translate-y-[2px]">&nearr;</span></a>
                    </div>
                </li>
                <li v-if="moreCount > 0" class="flex items-center justify-between gap-4 py-2.5">
                    <div class="min-w-0">
                        <div class="font-display text-ink-muted truncate text-[13px] italic">
                            + {{ moreCount }} more in this cluster
                        </div>
                    </div>
                </li>
            </ul>
        </div>
    </article>
</template>
