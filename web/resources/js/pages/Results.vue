<script setup lang="ts">
/**
 * Results page — the home route (/). Hosts the FE-5 filter UI and renders
 * the result column. Receives all props from ResultsController.
 *
 * Layout shape (FE-5 lock-in 2026-05-13):
 *   ┌── search box ─────────────────────────────────────────┐
 *   ├── active filter chips ────────────────────────────────┤
 *   ├── filter sidebar ──┬── result column ─────────────────┤
 *   │  primary tier      │                                   │
 *   │  ▸ secondary tier  │                                   │
 *   └────────────────────┴───────────────────────────────────┘
 *
 * URL is the source of truth (v1-frontend-plan.md Note 2). No session,
 * cookie, or localStorage for filter state.
 *
 * This file is the SKELETON shipped in FE-5 Increment 1 — page chrome,
 * column shell, and prop wiring only. The filter controls themselves
 * land in subsequent increments.
 */
import { Head } from '@inertiajs/vue3';
import { computed } from 'vue';
import ActiveFilterChips from '@/components/ActiveFilterChips.vue';
import ClusterCard from '@/components/ClusterCard.vue';
import type { ClusterMember } from '@/components/ClusterCard.vue';
import CounterfactualHints from '@/components/CounterfactualHints.vue';
import type { CounterfactualHint } from '@/components/CounterfactualHints.vue';
import EmptyState from '@/components/EmptyState.vue';
import FilterSidebar from '@/components/FilterSidebar.vue';
import ResultCard from '@/components/ResultCard.vue';
import type { TechTerm } from '@/components/ResultCard.vue';
import SearchBox from '@/components/SearchBox.vue';
import SearchTips from '@/components/SearchTips.vue';
import type { SearchTip } from '@/components/SearchTips.vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

defineOptions({ name: 'Results' });

type SnapshotMeta = {
    anchor_unix_ts: number | null;
};

type Pagination = {
    page: number;
    per_page: number;
    total_pages: number;
};

// CounterfactualHint shape comes from HintsEngine (FE-2). The earlier
// inline `{axis,label,unlocked}` type here was dead + wrong (the engine
// emits with_count/without_count/unlock_fraction, no `label`); the real
// shape now lives with the component that renders it.

type AxisOptions = {
    seniority: Array<{ value: string; label: string; count?: number }>;
    work_mode_buckets: Array<{ value: string; label: string }>;
    roles_top_level: Array<{ value: number; label: string; count?: number }>;
    languages: Array<{ value: string; label: string; count?: number }>;
    industries: Array<{ value: string; count: number }>;
    countries: Array<{ value: string; count: number }>;
    cities: Array<{ value: string; lat: number; lng: number; country: string; area_type: string }>;
    tech_terms: Array<{ value: string; category: string }>;
    t19_available: boolean;
};

type ResultRow = {
    id: number;
    title: string;
    url: string;
    organization_name?: string;
    seniority?: string | null;
    work_mode?: string | null;
    primary_language?: string | null;
    role_path?: string | null;
    role_confidence?: 'high' | 'low' | null;
    description_preview?: string | null;
    primary_location?: string | null;
    // Issue #79 multi-country hint. Placeholder-free columns from
    // QueryBuilder::buildSelect; the chip (primary_location) is unchanged.
    searchable_country_count?: number | null;
    searchable_countries?: string | null;
    comp_min_cents?: number | null;
    comp_max_cents?: number | null;
    comp_currency?: string | null;
    comp_period?: string | null;
    sponsorship?: string | null;
    relocation?: string | null;
    // #121 hybrid tech chips — the job's FULL extracted stack (required +
    // nice_to_have), matched include-terms first. Attached post-pagination by
    // TechMatchLoader::attachChips on every results page, filter or not, so
    // it is present on every row but optional here for rows built in tests.
    tech_chips?: TechTerm[] | null;
    // Phase 5 dedup. Every result row is a canonical (baseline WHERE
    // hard-filters is_canonical=1); cluster_size > 1 means it heads a
    // cluster → render ClusterCard. `cluster` is attached by
    // ClusterMemberLoader only for those heads.
    cluster_size?: number | null;
    cluster?: {
        members: ClusterMember[];
        vary_description: string;
        total_member_count: number;
    } | null;
};

const props = defineProps<{
    filterState: Record<string, unknown>;
    filterStateRaw: Record<string, unknown>;
    q: string | null;
    results: ResultRow[];
    total: number;
    pagination: Pagination;
    counterfactualHints: CounterfactualHint[];
    searchTips: SearchTip[];
    snapshotMeta: SnapshotMeta;
    axisOptions: AxisOptions;
}>();

// "Reset all filters" in the empty state. clearAll() writes the
// languages:[] opt-out sentinel (widest recovery), the same gesture
// §02's "Clear all" uses — see useFilterUrlState.
const { clearAll, setPage } = useFilterUrlState();

// Issue #79: the candidate's resolved country filter, surfaced into the
// multi-country hint so a legitimate multi-site role reads as such rather
// than a mis-filtered result. Empty when no country axis is active.
const filteredCountries = computed<string[]>(() => {
    const c = props.filterState.countries;

    return Array.isArray(c) ? (c as unknown[]).filter((v): v is string => typeof v === 'string') : [];
});

const snapshotDate = computed<string | null>(() => {
    if (props.snapshotMeta.anchor_unix_ts === null) {
        return null;
    }

    return new Date(props.snapshotMeta.anchor_unix_ts * 1000).toISOString().slice(0, 10);
});

const totalFormatted = computed(() => props.total.toLocaleString('en-US'));

function descriptionPreview(text: string | null | undefined): string {
    if (!text) {
        return '';
    }

    const full = text.trim();
    const clipped = full.slice(0, 320);

    return clipped.length < full.length ? `${clipped}…` : clipped;
}
</script>

<template>
    <Head title="European Job Finder" />

    <main class="text-ink bg-paper min-h-dvh font-sans">
        <!-- Header strip + persistent snapshot-staleness ribbon (T17). -->
        <header class="border-rule relative z-10 mx-auto max-w-[1100px] border-b px-6 pt-8 pb-5">
            <div class="flex items-baseline justify-between gap-4">
                <h1 class="font-display text-[26px] leading-none">
                    European Job Finder
                </h1>
                <div class="font-mono sc text-ink-faint text-[10px]">EU · EEA · Switzerland · UK</div>
            </div>
            <!-- T17 snapshot-honesty ribbon: V1 is a static snapshot, not live.
                 Copy is the settled T17 wording (no false refresh promise; V1
                 has no re-crawl pipeline). design-principles §3 + §13. -->
            <p class="font-display text-ink-soft mt-2 text-[12px] italic" role="note">
                <template v-if="snapshotDate">
                    Snapshot of Imagine's board from
                    <span class="tnum text-ink-muted not-italic">{{ snapshotDate }}</span>.
                </template>
                <template v-else>Snapshot of Imagine's board from an earlier date.</template>
                Some listings may already be filled — apply via the listing's link to confirm availability.
            </p>
        </header>

        <!-- § 01 — Search -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-8 pb-2">
            <div class="mb-4 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 01</span>
                <h2 class="font-display text-[18px]">Search</h2>
                <div class="border-rule flex-1 border-t"></div>
            </div>

            <SearchBox />
        </section>

        <!-- § 02 — Active filters -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-4 pb-2">
            <div class="mb-3 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 02</span>
                <h2 class="font-display text-[18px]">Active filters</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">click × to remove</span>
            </div>

            <ActiveFilterChips />

            <!-- Counterfactual "loosen to widen" hints (T07). Shown near
                 the filters on a non-empty page per the chosen placement;
                 the zero-results case surfaces them inside EmptyState. -->
            <div
                v-if="results.length > 0 && counterfactualHints.length > 0"
                class="border-rule bg-white mt-2 border px-4 py-3"
            >
                <CounterfactualHints :hints="counterfactualHints" />
            </div>
        </section>

        <!-- § 03 — Filters + Results (two columns) -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-4 pb-12">
            <div class="mb-3 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 03</span>
                <h2 class="font-display text-[18px]">
                    Results
                    <span class="font-display text-ink-muted ml-2 text-[15px] italic">
                        — {{ totalFormatted }} jobs
                    </span>
                </h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">page {{ pagination.page }} of {{ pagination.total_pages }}</span>
            </div>

            <div class="grid grid-cols-1 gap-6 md:grid-cols-[260px_1fr]">
                <FilterSidebar />

                <!-- Result column -->
                <div class="space-y-3">
                    <!-- Empty-state recovery (T05 / §D). No subscribe form —
                         V1 has no users (Note 1). Counterfactual hints reuse
                         the same component as §02; show-label off because the
                         slot carries its own "Counterfactual hint" eyebrow. -->
                    <div v-if="results.length === 0" class="space-y-4">
                        <EmptyState>
                            <template v-if="counterfactualHints.length > 0" #hint>
                                <CounterfactualHints
                                    :hints="counterfactualHints"
                                    :show-label="false"
                                />
                            </template>
                        </EmptyState>
                        <SearchTips v-if="searchTips.length > 0" :tips="searchTips" />
                        <div class="text-center">
                            <button
                                type="button"
                                class="font-mono sc text-ink-muted hover:text-oxblood decoration-rule text-[11px] tracking-widest underline underline-offset-4"
                                @click="clearAll"
                            >Reset all filters</button>
                        </div>
                    </div>

                    <template v-for="row in results" :key="row.id">
                        <!-- Cluster head (Phase 5): collapse the redundant
                             slice into one ClusterCard with a count badge.
                             total-member-count is the HONEST loaded sibling
                             count, NOT Phase 5's pre-import cluster_size —
                             the candidate must never see siblings they can't
                             reach (T01 honesty doctrine). -->
                        <ClusterCard
                            v-if="row.cluster"
                            :id="row.id"
                            :title="row.title"
                            :organization="row.organization_name ?? '—'"
                            :location="row.primary_location"
                            :countries="row.searchable_countries"
                            :filtered-countries="filteredCountries"
                            :seniority="row.seniority"
                            :work-mode="row.work_mode"
                            :primary-language="row.primary_language"
                            :role-path="row.role_path"
                            :role-confidence="row.role_confidence"
                            :vary-description="row.cluster.vary_description"
                            :members="row.cluster.members"
                            :total-member-count="row.cluster.total_member_count"
                        />
                        <!-- Standalone canonical / singleton. -->
                        <ResultCard
                            v-else
                            :id="row.id"
                            :title="row.title"
                            :url="row.url"
                            :organization="row.organization_name ?? '—'"
                            :location="row.primary_location"
                            :countries="row.searchable_countries"
                            :filtered-countries="filteredCountries"
                            :seniority="row.seniority"
                            :work-mode="row.work_mode"
                            :primary-language="row.primary_language"
                            :role-path="row.role_path"
                            :role-confidence="row.role_confidence"
                            :description-preview="descriptionPreview(row.description_preview)"
                            :comp-min-cents="row.comp_min_cents"
                            :comp-max-cents="row.comp_max_cents"
                            :comp-currency="row.comp_currency"
                            :comp-period="row.comp_period"
                            :sponsorship="row.sponsorship"
                            :relocation="row.relocation"
                            :tech-stack="row.tech_chips ?? []"
                        />
                    </template>

                    <!-- Pagination. setPage preserves the full ?filter= +
                         ?q= state; any filter write resets to page 1
                         (pushUrl never carries ?page=). -->
                    <nav
                        v-if="pagination.total_pages > 1 && results.length > 0"
                        class="border-rule mt-2 flex items-center justify-between border-t pt-4"
                        aria-label="Result pages"
                    >
                        <button
                            type="button"
                            class="font-mono sc text-[11px] tracking-widest transition-colors"
                            :class="pagination.page <= 1
                                ? 'text-ink-faint cursor-not-allowed'
                                : 'text-ink-muted hover:text-oxblood'"
                            :disabled="pagination.page <= 1"
                            @click="setPage(pagination.page - 1)"
                        >← Prev</button>
                        <span class="font-mono sc text-ink-faint tnum text-[10px]">
                            page {{ pagination.page }} of {{ pagination.total_pages }}
                        </span>
                        <button
                            type="button"
                            class="font-mono sc text-[11px] tracking-widest transition-colors"
                            :class="pagination.page >= pagination.total_pages
                                ? 'text-ink-faint cursor-not-allowed'
                                : 'text-ink-muted hover:text-oxblood'"
                            :disabled="pagination.page >= pagination.total_pages"
                            @click="setPage(pagination.page + 1)"
                        >Next →</button>
                    </nav>
                </div>
            </div>
        </section>

        <!-- Colophon -->
        <footer class="border-ink relative z-10 mx-auto mt-4 max-w-[1100px] border-t px-6 pt-4 pb-10">
            <div class="font-mono sc text-ink-muted flex flex-wrap items-baseline justify-between gap-4 text-[10px]">
                <span>European Job Finder</span>
                <span class="text-ink-faint">Built with Laravel · Vue · Inertia · SQLite</span>
            </div>
        </footer>
    </main>
</template>
