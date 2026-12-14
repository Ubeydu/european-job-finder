<script setup lang="ts">
/**
 * ResultCard — single canonical job (cluster_size = 1).
 *
 * Renders one result row on the search page. Dumb-as-possible: all data
 * arrives via props, no auth-aware composables, no persistence
 * (v1-frontend-plan.md Note 1 + Note 2). Only internal state is the
 * ephemeral chip-overflow toggle (mirrors ClusterCard's expand/collapse).
 *
 * Visual reference: web/public/atelier.html § 01.
 * Issue: #61. T19 badges are NOT integrated yet — they land in the next
 * increment (Badge.vue + conditional row).
 */
import { Link } from '@inertiajs/vue3';
import { computed, ref } from 'vue';
import ApplyToggle from '@/components/ApplyToggle.vue';
import Badge from '@/components/Badge.vue';
import CountryHint from '@/components/CountryHint.vue';
import TechHint from '@/components/TechHint.vue';
import { show as jobShow } from '@/routes/jobs';

export interface TechTerm {
    name: string;
    modality?: 'required' | 'nice_to_have' | 'mentioned';
    category?: string;
}

const props = withDefaults(
    defineProps<{
        id: number;
        title: string;
        url: string;
        organization: string;
        /**
         * Display location (most specific available: "City, Country" or
         * "Region, Country" or "Country"). Null when no searchable
         * location entry exists; chip is omitted. Per v1-design-log T18.
         */
        location?: string | null;
        /**
         * Issue #79 multi-country hint. `countries` is GROUP_CONCAT of the
         * listing's distinct is_searchable Tier-4 countries;
         * `filteredCountries` is the candidate's resolved country filter
         * (surfaced client-side so a legitimate multi-site role doesn't
         * read as a mis-filtered result). See useCountryHint.
         */
        countries?: string | null;
        filteredCountries?: string[];
        seniority?: string | null;
        workMode?: string | null;
        primaryLanguage?: string | null;
        rolePath?: string | null;
        roleConfidence?: 'high' | 'low' | null;
        descriptionPreview?: string | null;
        techStack?: TechTerm[];
        compMinCents?: number | null;
        compMaxCents?: number | null;
        compCurrency?: string | null;
        compPeriod?: string | null;
        sponsorship?: string | null;
        relocation?: string | null;
        maxVisibleTech?: number;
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
        descriptionPreview: null,
        techStack: () => [],
        compMinCents: null,
        compMaxCents: null,
        compCurrency: null,
        compPeriod: null,
        sponsorship: null,
        relocation: null,
        maxVisibleTech: 5,
    },
);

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

const CURRENCY_SYMBOLS: Record<string, string> = {
    EUR: '€',
    GBP: '£',
    USD: '$',
};

const PERIOD_LABELS: Record<string, string> = {
    year: 'annual',
    month: 'monthly',
    week: 'weekly',
    hour: 'hourly',
    day: 'daily',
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

// Chip-overflow expand (#121): ephemeral per-card UI state, mirroring
// ClusterCard's expand/collapse — no persistence, resets on navigation.
const showAllTech = ref(false);
const visibleTech = computed(() => (showAllTech.value ? props.techStack : props.techStack.slice(0, props.maxVisibleTech)));
const hiddenTechCount = computed(() => Math.max(0, props.techStack.length - props.maxVisibleTech));

function formatAmount(cents: number, currency: string): string {
    const amount = Math.round(cents / 100);
    const symbol = CURRENCY_SYMBOLS[currency.toUpperCase()] ?? `${currency.toUpperCase()} `;

    return `${symbol}${amount.toLocaleString('en-US')}`;
}

const compFormatted = computed(() => {
    const min = props.compMinCents;
    const max = props.compMaxCents;
    const currency = props.compCurrency;

    if (min === null || min === undefined || !currency) {
        return null;
    }

    if (max !== null && max !== undefined && max > min) {
        return `${formatAmount(min, currency)} – ${formatAmount(max, currency)}`;
    }

    return formatAmount(min, currency);
});

const compPeriodLabel = computed(() => {
    if (!props.compPeriod || props.compPeriod === 'period_not_defined') {
        return null;
    }

    return PERIOD_LABELS[props.compPeriod] ?? props.compPeriod;
});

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

function isSilent(v: string | null | undefined): boolean {
    return v === null || v === undefined || v === '' || v === 'none_stated';
}

const hasBadgeRow = computed(() => !isSilent(props.sponsorship) || !isSilent(props.relocation));
</script>

<template>
    <article class="card-hover border-rule bg-white border">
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

        <!-- title block -->
        <div class="px-6 pt-5 pb-3">
            <h3 class="font-display text-[25px] leading-[1.15] tracking-[-0.005em]">
                <Link :href="jobShow.url(id)" class="title-link">{{ title }}</Link>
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

        <!-- description preview -->
        <p
            v-if="descriptionPreview"
            class="text-ink-soft mb-4 max-w-[78ch] px-6 text-[13.5px] leading-[1.6]"
        >
            {{ descriptionPreview }}
        </p>

        <!-- tech chips -->
        <div
            v-if="visibleTech.length"
            class="flex flex-wrap gap-1.5 px-6"
            :class="hasBadgeRow ? 'pb-3' : 'pb-5'"
        >
            <span
                v-for="tech in visibleTech"
                :key="tech.name"
                class="tag-chip font-mono px-2 py-0.5 text-[11px] tracking-wide"
            >{{ tech.name }}</span>
            <button
                v-if="hiddenTechCount > 0"
                type="button"
                class="font-mono text-ink-faint hover:text-ink-soft cursor-pointer px-2 py-0.5 text-[11px] tracking-wide transition-colors"
                @click.stop="showAllTech = !showAllTech"
            >{{ showAllTech ? 'show less' : '+' + hiddenTechCount + ' more' }}</button>
            <!-- #138: blanket "not all hard requirements" disclaimer, trailing the row. -->
            <TechHint />
        </div>

        <!-- T19 badge row (decision C: rendered only when underlying data is non-silent) -->
        <div v-if="hasBadgeRow" class="flex flex-wrap gap-2 px-6 pb-5">
            <Badge kind="sponsorship" :value="sponsorship" />
            <Badge kind="relocation" :value="relocation" />
        </div>

        <!-- footer: comp + Apply -->
        <div
            class="border-rule-soft flex flex-col justify-between gap-3 border-t px-6 py-4 sm:flex-row sm:items-center"
        >
            <div v-if="compFormatted">
                <div class="font-mono sc text-ink-faint text-[11px]">
                    Compensation<span v-if="compPeriodLabel"> · {{ compPeriodLabel }}</span>
                </div>
                <div class="font-mono tnum mt-0.5 text-[15px]">{{ compFormatted }}</div>
            </div>
            <div v-else></div>
            <!-- "Read more" navigates to the job detail page in a new tab; the
                 actual external Apply lives on that detail page (FE-7). Lets
                 candidates compare several JDs without losing their search context.
                 `rel="noopener"` (NOT noopener noreferrer): we drop `noreferrer`
                 because the same-origin Referer is what JobController@show reads
                 to wire the detail page's "← Back to results" link back to the
                 filtered URL. `noopener` alone still blocks window.opener
                 tab-nabbing. -->
            <div class="flex flex-wrap items-center gap-3 self-start sm:self-auto">
                <ApplyToggle :id="id" />
                <a
                    :href="jobShow.url(id)"
                    target="_blank"
                    rel="noopener"
                    class="stamp sc inline-flex items-center gap-2 px-5 py-2 text-[13px] font-medium"
                >
                    Read more<span class="font-mono inline-block text-[1.4em] leading-none -translate-y-[2px]">↗</span>
                </a>
            </div>
        </div>
    </article>
</template>
