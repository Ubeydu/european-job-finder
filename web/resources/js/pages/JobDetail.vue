<script setup lang="ts">
/**
 * Job detail page — GET /jobs/{id}. The last frontend layer (FE-7).
 *
 * Layout follows the Results page's editorial register (warm paper,
 * Newsreader display, Geist Mono labels, hairline rules, single oxblood
 * accent, no shadows) — see docs/v1-frontend-aesthetic.md.
 *
 * Decision-C empty-state-graceful: the T19 affordances (ATS heads-up,
 * sponsorship / relocation badges, phrasings) are wired now and render
 * only when the Phase 9 columns are non-null. Today every record has
 * apply_gate / sponsorship / relocation / ats_gate_suspected = NULL and
 * no badge appears; the day #57 lands the extractor, ~3-8% of pages
 * start showing badges and ~45% the heads-up — zero frontend changes.
 */
import { Head, Link, router } from '@inertiajs/vue3';
import { computed } from 'vue';
import ApplyToggle from '@/components/ApplyToggle.vue';
import Badge from '@/components/Badge.vue';
import CountryHint from '@/components/CountryHint.vue';
import TechHint from '@/components/TechHint.vue';
import { home } from '@/routes';

defineOptions({ name: 'JobDetail' });

type Job = {
    id: number;
    title: string;
    url: string;
    organization_id: number;
    description_text: string | null;
    description_html: string | null;
    seniority: string | null;
    work_mode: string | null;
    primary_language: string | null;
    role_path: string | null;
    role_confidence: 'high' | 'low' | null;
    comp_min_cents: number | null;
    comp_max_cents: number | null;
    comp_currency: string | null;
    comp_period: string | null;
    posted_at: number | null;
    created_at: number;
    requires_languages: string | null;
    skills: string[] | null;
    job_functions: Array<{ id?: number; name?: string }> | null;
    extracted_years_min: number | null;
    extracted_years_max: number | null;
    apply_gate: string | null;
    sponsorship: string | null;
    relocation: string | null;
    ats_gate_suspected: boolean | null;
    /**
     * Per-axis literal phrasings captured by the Phase 9 extractor (#57).
     * Today every record's `phrasings` is undefined (the column doesn't yet
     * exist on the schema); the page renders nothing. The day #57 lands the
     * extractor + adds the column, JobController will surface it as an array
     * here and the § 03 "What this JD says" section comes alive.
     */
    phrasings?: Array<{ axis: string; phrasing: string }> | null;
    cluster_size?: number;
    is_canonical?: number;
};

type Organization = {
    id: number;
    slug: string;
    name: string;
    logo_url: string | null;
    head_count: number | null;
    stage: string | null;
    industry_tags: string[] | null;
    topics: string[] | null;
} | null;

type SnapshotMeta = {
    anchor_unix_ts: number | null;
};

const props = defineProps<{
    job: Job;
    organization: Organization;
    primaryLocation: string | null;
    searchableCountryCount: number;
    searchableCountries: string | null;
    /**
     * Phase-4 extracted tech terms (#121) — required first, then
     * nice-to-have, alphabetical within (TechMatchLoader ordering, same as
     * the results-page cards). Empty for the ~60% of jobs with no
     * extracted tech.
     */
    techStack: Array<{ name: string; modality?: string }>;
    bodyHtml: string;
    backUrl: string | null;
    snapshotMeta: SnapshotMeta;
}>();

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

const seniorityLabel = computed(() =>
    props.job.seniority ? (SENIORITY_LABELS[props.job.seniority] ?? props.job.seniority) : null,
);

const workModeLabel = computed(() =>
    props.job.work_mode ? (WORK_MODE_LABELS[props.job.work_mode] ?? props.job.work_mode) : null,
);

const languageLabel = computed(() =>
    props.job.primary_language ? props.job.primary_language.toUpperCase() : null,
);

function formatDate(unixTs: number | null): string | null {
    if (unixTs === null) {
        return null;
    }

    const d = new Date(unixTs * 1000);
    const month = d.toLocaleString('en-US', { month: 'short', timeZone: 'UTC' });
    const day = d.getUTCDate();
    const year = d.getUTCFullYear();

    return `${day} ${month} ${year}`;
}

const postedDateLabel = computed(() => formatDate(props.job.posted_at ?? props.job.created_at));

// T17 snapshot ribbon uses ISO date — matches Results.vue so the same field
// reads identically on both pages.
const snapshotDate = computed<string | null>(() => {
    if (props.snapshotMeta.anchor_unix_ts === null) {
        return null;
    }

    return new Date(props.snapshotMeta.anchor_unix_ts * 1000).toISOString().slice(0, 10);
});

const backHref = computed(() => props.backUrl ?? home.url());
const backLabel = computed(() => (props.backUrl !== null ? '← Back to results' : '← Back to all jobs'));

/**
 * Back-link click (#139). When the candidate arrived from a same-origin
 * Results page IN THIS TAB, replay the history entry like the browser Back
 * button so Inertia restores the exact results scroll position (the job they
 * clicked stays under the cursor — see findings.md §21.4). Otherwise fall back
 * to a normal Inertia visit (today's behaviour: top of the list).
 *
 * - `props.backUrl !== null` ⇒ the Referer was a same-origin `/` URL (JobController@show).
 * - `window.history.length > 1` ⇒ a real prior entry exists in THIS tab. This is
 *   false for the "Read more" new-tab path (target="_blank" → fresh tab, length 1),
 *   where there is nothing to go back to, so we visit instead.
 *
 * The element stays a real `<a :href>`, so modified/middle clicks (handled below
 * by early-return) and right-click "open in new tab" keep working.
 */
function onBackClick(e: MouseEvent): void {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) {
        return;
    }

    e.preventDefault();

    if (props.backUrl !== null && window.history.length > 1) {
        window.history.back();
    } else {
        router.visit(backHref.value);
    }
}

// T19 badge row visibility — same isSilent check as ResultCard. The two Badge
// instances handle their own "no DOM" branch (decision-C empty-state-graceful);
// this flag just gates the wrapping row so we don't render an empty flex box.
function isSilent(v: string | null | undefined): boolean {
    return v === null || v === undefined || v === '' || v === 'none_stated';
}
const hasBadgeRow = computed(() => !isSilent(props.job.sponsorship) || !isSilent(props.job.relocation));

// T19 Tier 3 ATS heads-up. Per v1-design-log T19, the badge appears only when
// ats_gate_suspected is strictly true (NOT when null / false). The copy below
// is verbatim from the issue body (#64) / T19 sub-section "Tier 3".
const showAtsHeadsUp = computed(() => props.job.ats_gate_suspected === true);

// Per-axis phrasings (#57). Group by axis so the page can render one block
// per axis with a list of phrasings underneath. Returns [] today.
const phrasingsByAxis = computed<Array<{ axis: string; items: string[] }>>(() => {
    const raw = props.job.phrasings;

    if (!Array.isArray(raw) || raw.length === 0) {
        return [];
    }

    const grouped = new Map<string, string[]>();

    for (const entry of raw) {
        if (typeof entry?.axis !== 'string' || typeof entry?.phrasing !== 'string') {
            continue;
        }

        if (!grouped.has(entry.axis)) {
            grouped.set(entry.axis, []);
        }

        grouped.get(entry.axis)!.push(entry.phrasing);
    }

    return Array.from(grouped.entries()).map(([axis, items]) => ({ axis, items }));
});
const hasPhrasings = computed(() => phrasingsByAxis.value.length > 0);

// Human label for each phrasings axis. Soft-evidence doctrine: "What this JD
// says about ..." — describes what the JD said, not the candidate's outcome
// (design-principles §3, findings.md §19).
const PHRASING_AXIS_LABELS: Record<string, string> = {
    sponsorship: 'visa sponsorship',
    relocation: 'relocation support',
    apply_gate: 'who can apply',
};
function phrasingAxisLabel(axis: string): string {
    return PHRASING_AXIS_LABELS[axis] ?? axis;
}

// Dynamic § numbering — only counts sections actually rendered. Today
// `phrasings` is omitted (no #57 data), so the numbering goes 01 → 02 →
// 03 (About). When #57 lands, phrasings becomes § 03 and About auto-bumps
// to § 04 with zero template changes.
const sectionNumbers = computed<Record<string, string>>(() => {
    const order = [
        { key: 'job', visible: true },
        { key: 'description', visible: true },
        { key: 'phrasings', visible: hasPhrasings.value },
        { key: 'about', visible: props.organization !== null },
        { key: 'apply', visible: true },
    ];

    const map: Record<string, string> = {};
    let n = 1;

    for (const { key, visible } of order) {
        if (visible) {
            map[key] = `§ ${String(n).padStart(2, '0')}`;
            n++;
        }
    }

    return map;
});

// Organization context (§ 03 today). Helpers fold null / "other" / empty-list
// branches so the template stays declarative.
//
// `head_count` is intentionally NOT exposed as a helper here. The column is a
// Crunchbase-style bucket index (1–6), NOT a literal employee count — see
// findings.md §5 and data-fields.md "organization.head_count". Rendering it
// as a number ("6 PEOPLE" for Delivery Hero) would mislead the candidate.
// Revisit once Imagine's bucket-to-range mapping is verified.

const STAGE_LABELS: Record<string, string> = {
    seed: 'Seed',
    pre_seed: 'Pre-seed',
    series_c_plus: 'Series C+',
    ipo: 'Public (IPO)',
};
// findings.md §5: stage is "other" for 93.5% of orgs — useless noise; hide it.
const stageLabel = computed<string | null>(() => {
    const stage = props.organization?.stage;

    if (!stage || stage === 'other') {
        return null;
    }

    return STAGE_LABELS[stage] ?? stage;
});

const industryTags = computed<string[]>(() => {
    const tags = props.organization?.industry_tags;

    return Array.isArray(tags) ? tags.filter((t): t is string => typeof t === 'string' && t !== '') : [];
});

const topics = computed<string[]>(() => {
    const t = props.organization?.topics;

    return Array.isArray(t) ? t.filter((s): s is string => typeof s === 'string' && s !== '') : [];
});
</script>

<template>
    <Head :title="`${job.title} · European Job Finder`" />

    <main class="text-ink bg-paper min-h-dvh font-sans">
        <!-- Top breadcrumb row: discreet back link aligned left, page id mono right. -->
        <div class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6">
            <div class="flex items-baseline justify-between gap-4">
                <a
                    :href="backHref"
                    class="font-mono sc text-ink-muted hover:text-oxblood decoration-rule text-[11px] tracking-widest underline-offset-4 hover:underline"
                    @click="onBackClick"
                >{{ backLabel }}</a>
                <span class="font-mono sc text-ink-faint tnum text-[10px]">id {{ job.id }}</span>
            </div>
        </div>

        <!-- Brand strip — same chrome as Results so the candidate sees one
             coherent product, not two pages stitched together. -->
        <header class="border-rule relative z-10 mx-auto mt-3 max-w-[1100px] border-b px-6 pt-2 pb-5">
            <div class="flex items-baseline justify-between gap-4">
                <h1 class="font-display text-[26px] leading-none">
                    <Link :href="home.url()" class="title-link">European Job Finder</Link>
                </h1>
                <div class="font-mono sc text-ink-faint text-[10px]">EU · EEA · Switzerland · UK</div>
            </div>
            <!-- T17 snapshot-honesty ribbon (same wording as Results). -->
            <p class="font-display text-ink-soft mt-2 text-[12px] italic" role="note">
                <template v-if="snapshotDate">
                    Snapshot of Imagine's board from
                    <span class="tnum text-ink-muted not-italic">{{ snapshotDate }}</span>.
                </template>
                <template v-else>Snapshot of Imagine's board from an earlier date.</template>
                This listing may already be filled — apply via the listing's link to confirm availability.
            </p>
        </header>

        <!-- § 01 — Job header. Title + chips left; Apply CTA right. -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-8 pb-6">
            <div class="mb-4 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">{{ sectionNumbers.job }}</span>
                <h2 class="font-display text-[18px]">Job</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">external apply link</span>
            </div>

            <!-- Org name eyebrow — matches ResultCard's header strip register. -->
            <div v-if="organization" class="font-mono sc text-ink-soft mb-2 text-[12px] tracking-[0.14em]">
                {{ organization.name }}
            </div>

            <!-- Title + Apply CTA in one flex row so the press-stamp button
                 lives next to the title (Imagine reference + our editorial
                 register). On narrow viewports the stamp drops below the title. -->
            <div class="flex flex-col items-start justify-between gap-5 sm:flex-row sm:items-start">
                <h1 class="font-display max-w-[34ch] text-[32px] leading-[1.1] tracking-[-0.005em] sm:text-[36px]">
                    {{ job.title }}
                </h1>

                <!-- External apply: opens the listing's ATS link in a new tab.
                     `url` is the external destination (Workday / SmartRecruiters /
                     LinkedIn / direct company careers / etc.) per data-fields.md
                     `url` row — never synthesized or rewritten. We keep
                     `rel="noopener noreferrer"` here (external link): we DON'T
                     want to leak our filter state to LinkedIn / Workday / etc.
                     via Referer.
                     ApplyToggle is the client-only "I applied" marker (#88),
                     keyed on this exact job id. Stacks below the Apply Now
                     stamp so the press-stamp stays the visual peak. -->
                <div class="flex shrink-0 flex-col items-end gap-2">
                    <a
                        :href="job.url"
                        target="_blank"
                        rel="noopener noreferrer"
                        class="stamp sc inline-flex items-center gap-2 px-6 py-3 text-[13px] font-medium"
                    >
                        Apply Now
                        <span class="font-mono inline-block text-[1.4em] leading-none -translate-y-[2px]">↗</span>
                    </a>
                    <ApplyToggle :id="job.id" />
                </div>
            </div>

            <!-- Role path + confidence dot (matches ResultCard pattern). -->
            <div
                v-if="job.role_path"
                class="text-ink-muted mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12px]"
            >
                <span>{{ job.role_path }}</span>
                <span
                    v-if="job.role_confidence"
                    class="ml-1 inline-block h-1.5 w-1.5 rounded-full"
                    :class="job.role_confidence === 'high' ? 'bg-positive' : 'bg-warning'"
                    :title="job.role_confidence === 'high'
                        ? 'role match · high confidence (heuristic)'
                        : 'role match · low confidence (LLM-assigned)'"
                ></span>
            </div>

            <!-- Chip row: location · seniority · work_mode · primary language · posted date.
                 Each chip is a mono hairline-bordered pill, same shape as ResultCard's
                 chip row so the visual register carries across pages. -->
            <div class="mt-5 flex flex-wrap items-center gap-1.5">
                <span
                    v-if="primaryLocation"
                    class="font-mono sc text-ink border-rule border px-1.5 py-0.5 text-[11.5px]"
                    :title="primaryLocation"
                >{{ primaryLocation }}</span>
                <!-- #79 multi-country hint. Detail page has no filter context,
                     so filtered-countries is always empty; CountryHint renders
                     `N COUNTRIES` + a click popover. -->
                <CountryHint
                    :countries="searchableCountries"
                    :filtered-countries="[]"
                />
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
                <span
                    v-if="postedDateLabel"
                    class="font-mono sc text-ink-faint border-rule border px-1.5 py-0.5 text-[11.5px]"
                    :title="`posted ${postedDateLabel}`"
                >Posted {{ postedDateLabel }}</span>
            </div>

            <!-- T19 sponsorship / relocation badges. Same Badge.vue, same
                 soft-evidence copy ("Mentions visa sponsorship") that
                 ResultCard uses, so the two surfaces don't diverge.
                 Renders nothing today (every record's sponsorship +
                 relocation columns are NULL until #57). -->
            <div v-if="hasBadgeRow" class="mt-5 flex flex-wrap gap-2">
                <Badge kind="sponsorship" :value="job.sponsorship" />
                <Badge kind="relocation" :value="job.relocation" />
            </div>

            <!-- T19 Tier 3 — ATS heads-up. Appears only when ats_gate_suspected
                 is strictly true. Decision-C empty-state-graceful: today every
                 record's column is NULL, so this block is omitted. Copy from
                 v1-design-log T19 sub-section "Tier 3" / issue #64 §B. -->
            <aside
                v-if="showAtsHeadsUp"
                class="border-warning/30 bg-warning-tint mt-5 max-w-[78ch] border px-4 py-3"
                role="note"
            >
                <div class="font-mono sc text-warning mb-1 text-[10.5px] tracking-widest">
                    Heads-up · apply step
                </div>
                <p class="text-ink-soft text-[13px] leading-[1.55]">
                    The apply form may ask about work authorization. This listing's
                    apply link goes to a standard ATS (Workday, SmartRecruiters, Greenhouse, …)
                    whose intake forms typically include a
                    <em>“Are you authorized to work in [country]?”</em>
                    question. The job description itself doesn't address this —
                    you'll find out at the apply step.
                </p>
            </aside>
        </section>

        <!-- § 02 — Description. Sanitized JD body. The `bodyHtml` prop is
             either sanitized description_html (HtmlSanitizer allow-list) or
             escaped description_text wrapped in <p>. Never raw scrape. -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6 pb-6">
            <!-- Tech stack — Phase 4 extracted terms (#121). Same labelled
                 chip-group idiom as § 03's Industries block (mono label +
                 `.tag-chip` row); no new styling. Hidden when the job has
                 no extracted tech (~60% of corpus — retail/logistics). -->
            <div v-if="techStack.length" class="mb-5">
                <!-- #138: ⓘ sits OUTSIDE the .sc span — uppercase inheritance
                     would corrupt U+24D8 ⓘ → U+24B8 Ⓘ (the CountryHint glyph lesson). -->
                <div class="font-mono text-ink-faint mb-1.5 flex items-center gap-1 text-[10.5px] tracking-widest">
                    <span class="sc">Tech stack</span>
                    <TechHint />
                </div>
                <div class="flex flex-wrap gap-1.5">
                    <span
                        v-for="tech in techStack"
                        :key="tech.name"
                        class="tag-chip font-mono px-2 py-0.5 text-[11px] tracking-wide"
                    >{{ tech.name }}</span>
                </div>
            </div>

            <div class="mb-4 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">{{ sectionNumbers.description }}</span>
                <h2 class="font-display text-[18px]">Description</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">as written by the employer</span>
            </div>

            <div v-if="bodyHtml" class="jd-prose text-ink-soft max-w-[78ch]" v-html="bodyHtml"></div>
            <p v-else class="text-ink-muted max-w-[78ch] text-[13px] italic">
                No description text captured for this listing.
            </p>
        </section>

        <!-- "What this JD says" — per-axis phrasings (#57). Decision-C
             empty-state-graceful: section header gated on hasPhrasings, so
             today the section is omitted entirely. § number is dynamic. -->
        <section
            v-if="hasPhrasings"
            class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6 pb-6"
        >
            <div class="mb-4 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">{{ sectionNumbers.phrasings }}</span>
                <h2 class="font-display text-[18px]">What this job description says</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">soft language · hard evidence</span>
            </div>

            <div class="max-w-[78ch] space-y-4">
                <div
                    v-for="group in phrasingsByAxis"
                    :key="group.axis"
                    class="border-rule bg-white border px-4 py-3"
                >
                    <div class="font-mono sc text-ink-muted mb-2 text-[11px] tracking-widest">
                        On {{ phrasingAxisLabel(group.axis) }}
                    </div>
                    <ul class="space-y-1.5">
                        <li
                            v-for="(phrasing, idx) in group.items"
                            :key="idx"
                            class="text-ink-soft text-[13px] leading-[1.55] italic before:content-['“'] after:content-['”']"
                        >{{ phrasing }}</li>
                    </ul>
                </div>
            </div>
        </section>

        <!-- "About the company" — organization context block. Gated on
             `organization !== null` (sectionNumbers map already accounts for
             this), so a missing org row drops the whole section silently. -->
        <section
            v-if="organization"
            class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6 pb-6"
        >
            <div class="mb-4 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">{{ sectionNumbers.about }}</span>
                <h2 class="font-display text-[18px]">About the company</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">from imagine's network metadata</span>
            </div>

            <div class="max-w-[78ch]">
                <!-- Org name + size + stage on one editorial line. Anchor uses
                     the same `.title-link` style as the main brand mark. -->
                <h3 class="font-display text-ink text-[22px] leading-tight">{{ organization.name }}</h3>

                <!-- `organization.head_count` is a Crunchbase-style bucket
                     index (1–6 in our corpus, NOT a literal employee count
                     per findings.md §5). Rendering it as a number would
                     mislead — "6 PEOPLE" for Delivery Hero is wrong. Hidden
                     until we verify Imagine's actual bucket boundaries. -->
                <div
                    v-if="stageLabel"
                    class="text-ink-muted mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1 text-[13px]"
                >
                    <span class="font-mono sc text-[11px]">{{ stageLabel }}</span>
                </div>

                <!-- Topics — limited set (Corporate / Start & Scale-Ups /
                     Imagine Top Choice per findings.md §2.5). Useful affiliation
                     signal; rendered as mono pills. -->
                <div v-if="topics.length" class="mt-4 flex flex-wrap gap-1.5">
                    <span
                        v-for="topic in topics"
                        :key="topic"
                        class="font-mono sc text-ink-soft border-rule border px-1.5 py-0.5 text-[11.5px]"
                    >{{ topic }}</span>
                </div>

                <!-- Industry tags — strings curated via the alias map in
                     research/industry_tag_canonicalization. Rendered as the
                     same `.tag-chip` style ResultCard uses for tech chips. -->
                <div v-if="industryTags.length" class="mt-3">
                    <div class="font-mono sc text-ink-faint mb-1.5 text-[10.5px] tracking-widest">
                        Industries
                    </div>
                    <div class="flex flex-wrap gap-1.5">
                        <span
                            v-for="tag in industryTags"
                            :key="tag"
                            class="tag-chip font-mono px-2 py-0.5 text-[11px] tracking-wide"
                        >{{ tag }}</span>
                    </div>
                </div>
            </div>
        </section>

        <!-- Footer Apply — the closing decision moment. Same external `url`
             as the § 01 stamp; intentionally NO T17-ribbon-style staleness
             copy here (the candidate already saw that at the top). Keeping
             `rel="noopener noreferrer"` for external links — don't leak the
             candidate's filter state to LinkedIn / Workday / etc. -->
        <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6 pb-12">
            <div class="mb-5 flex items-baseline gap-4">
                <span class="font-mono sc text-ink-faint tnum text-[11px]">{{ sectionNumbers.apply }}</span>
                <h2 class="font-display text-[18px]">Apply</h2>
                <div class="border-rule flex-1 border-t"></div>
                <span class="font-mono sc text-ink-faint text-[10px]">external apply link</span>
            </div>

            <div class="flex flex-col items-start gap-3">
                <a
                    :href="job.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="stamp sc inline-flex items-center gap-2 px-8 py-3.5 text-[14px] font-medium"
                >
                    Apply Now
                    <span class="font-mono inline-block text-[1.4em] leading-none -translate-y-[2px]">↗</span>
                </a>
                <p
                    v-if="organization"
                    class="font-display text-ink-muted text-[12px] italic"
                >
                    Opens {{ organization.name }}'s external listing in a new tab.
                </p>
                <p v-else class="font-display text-ink-muted text-[12px] italic">
                    Opens the listing's external link in a new tab.
                </p>
            </div>
        </section>

        <!-- Colophon. -->
        <footer class="border-ink relative z-10 mx-auto mt-4 max-w-[1100px] border-t px-6 pt-4 pb-10">
            <div class="font-mono sc text-ink-muted flex flex-wrap items-baseline justify-between gap-4 text-[10px]">
                <span>European Job Finder</span>
                <span class="text-ink-faint">Built with Laravel · Vue · Inertia · SQLite</span>
            </div>
        </footer>
    </main>
</template>
