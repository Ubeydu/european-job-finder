<script setup lang="ts">
/**
 * Atelier preview — mounts every FE-4 atomic component in every variant
 * shown in the static reference at web/public/atelier.html. Visual parity
 * check for the live Vue + Tailwind build vs the CDN-Tailwind static demo.
 *
 * Beyond FE-4, this page survives as the canonical component showcase
 * for FE-5/6/7 work — new variants land here first.
 *
 * Mock data is drawn from real corpus records:
 *   ResultCard  — id 77928624 (Vinted Senior Backend Engineer)
 *   ClusterCard — id 74510676 (Deutsche Post Postbote, 264-cluster)
 *                  id 55831034 (Sonova Audiologist EPINAL, 15-cluster)
 */
import { Head } from '@inertiajs/vue3';
import Badge from '@/components/Badge.vue';
import ClusterCard from '@/components/ClusterCard.vue';
import type {ClusterMember} from '@/components/ClusterCard.vue';
import EmptyState from '@/components/EmptyState.vue';
import ErrorState from '@/components/ErrorState.vue';
import FilterChip from '@/components/FilterChip.vue';
import LoadingState from '@/components/LoadingState.vue';
import ResultCard from '@/components/ResultCard.vue';
import type {TechTerm} from '@/components/ResultCard.vue';

// ── ResultCard mock — Vinted Senior Backend Engineer (id 77928624) ──────────
const vintedTech: TechTerm[] = [
    { name: 'Go', modality: 'required' },
    { name: 'Ruby', modality: 'required' },
    { name: 'MySQL', modality: 'required' },
    { name: 'Redis', modality: 'required' },
    { name: 'Temporal', modality: 'required' },
    { name: 'Grafana', modality: 'required' },
    { name: 'Prometheus', modality: 'required' },
    { name: 'GitHub', modality: 'required' },
    { name: 'Excel', modality: 'required' },
    { name: 'Claude', modality: 'required' },
    { name: 'Claude Code', modality: 'required' },
    { name: 'Copilot', modality: 'required' },
    { name: 'Cursor', modality: 'required' },
    { name: 'GitHub Copilot', modality: 'required' },
];

const vintedBase = {
    id: 77928624,
    title: 'Senior Backend Engineer, Order',
    url: 'https://www.vinted.com/jobs',
    organization: 'Vinted',
    location: 'Vilnius, Lithuania',
    seniority: 'senior',
    workMode: 'on_site',
    primaryLanguage: 'en',
    rolePath: 'Software & Data Engineering > Backend Engineering',
    roleConfidence: 'high' as const,
    descriptionPreview:
        "Brief info about Vinted. Our mission is to make second-hand the first choice, and we're looking for people who want to help us get there. Every day, we work together to help our members buy and sell pre-loved clothing and lifestyle items, giving each piece a second life…",
    techStack: vintedTech,
    compMinCents: 6542000,
    compMaxCents: 8842000,
    compCurrency: 'EUR',
    compPeriod: 'year',
};

// ── ClusterCard mock A — Deutsche Post Postbote (id 74510676, cluster_size 264) ──
const postboteMembers: ClusterMember[] = [
    { id: 74510682, title: 'Postbote für Pakete und Briefe in Grevesmühlen (m/w/d)', city: 'Grevesmühlen', url: '#' },
    { id: 74510723, title: 'Postbote für Pakete und Briefe (m/w/d)', city: 'Laufenburg', url: '#' },
    { id: 74510742, title: 'Postbote für Pakete und Briefe (m/w/d) in Bochum-Altenbochum', city: 'Bochum-Altenbochum', url: '#' },
    { id: 74510758, title: 'Postbote für Pakete und Briefe (m/w/d) in Dortmund-Lütgendortmund', city: 'Dortmund-Lütgendortmund', url: '#' },
];

const postboteCluster = {
    id: 74510676,
    title: 'Postbote für Pakete und Briefe (m/w/d)',
    organization: 'Deutsche Post',
    location: 'Bonn, Germany',
    seniority: 'entry_level',
    workMode: 'on_site',
    primaryLanguage: 'de',
    rolePath: 'Postal Delivery > Postal Carrier',
    roleConfidence: 'high' as const,
    varyDescription: 'across 71 cities in Germany',
    members: postboteMembers,
    totalMemberCount: 263,
};

// ── ClusterCard mock B — Sonova Audiologist EPINAL (id 55831034, cluster_size 15) ──
const sonovaMembers: ClusterMember[] = [
    { id: 60375938, title: 'Audioprothésiste H/F CDI STRASBOURG (67)', city: null, url: '#' },
    { id: 61454551, title: 'Audioprothésiste CDD H/F PARIS 20', city: null, url: '#' },
    { id: 61454554, title: 'Audioprothésiste H/F YVETOT (76)', city: null, url: '#' },
    { id: 65884287, title: "Audioprothésiste H/F PONT L'ABBE (29)", city: null, url: '#' },
];

const sonovaMembersExpanded: ClusterMember[] = [
    ...sonovaMembers,
    { id: 72864984, title: 'Audioprothésiste H/F ST REMY DE PROVENCE (13)', city: null, url: '#' },
];

const sonovaCluster = {
    id: 55831034,
    title: 'Audiologist EPINAL',
    organization: 'Sonova Group',
    location: 'Épinal, France',
    seniority: 'associate',
    workMode: 'on_site',
    primaryLanguage: 'fr',
    rolePath: 'Healthcare > Audiologist',
    roleConfidence: 'high' as const,
    varyDescription: 'across 15 French sites',
    totalMemberCount: 14,
};

// ── FilterChip handlers (no-op in the preview) ────────────────────────────────
function noop(): void {}
</script>

<template>
    <Head title="Atelier · FE-4" />

    <!-- masthead -->
    <header class="relative z-10 mx-auto max-w-[1100px] px-6 pt-14 pb-7">
        <div class="border-ink flex items-end justify-between gap-6 border-b pb-4">
            <div>
                <div class="sc font-mono text-ink-muted mb-2 text-[10px]">imaginejobs · atelier</div>
                <h1 class="font-display text-[44px] leading-[0.96] tracking-tight">FE-4 · Atomic components</h1>
            </div>
            <div class="shrink-0 text-right">
                <div class="sc font-mono text-ink-muted text-[10px]">Edition V1 · live build</div>
                <div class="font-mono text-ink-faint mt-1 text-[10px]">
                    Issue #61 · ResultCard · ClusterCard · FilterChip · Badge · States
                </div>
            </div>
        </div>
        <p class="font-display text-ink-muted mt-4 max-w-[64ch] text-[15.5px] leading-snug italic">
            Live Vue + Tailwind v4 build of the five atomic components, mounted with real
            corpus data. Visual parity check against the static reference at
            <a href="/atelier.html" class="title-link">/atelier.html</a>.
        </p>
    </header>

    <!-- § 01 ResultCard -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-12 pb-14">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 01</span>
            <h2 class="font-display text-[22px]">ResultCard</h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">single canonical · cluster_size = 1</span>
        </div>

        <!-- Variant A: plain (no T19) -->
        <div class="mb-7">
            <ResultCard v-bind="vintedBase" />
        </div>

        <!-- Variant B: + relocation -->
        <div class="mb-7">
            <ResultCard v-bind="vintedBase" relocation="provided" />
        </div>

        <!-- Variant C: + sponsorship + relocation -->
        <div class="mb-2">
            <ResultCard v-bind="vintedBase" sponsorship="sponsoring_stated" relocation="provided" />
        </div>

        <p class="font-mono sc text-ink-faint mt-3 text-[10px]">
            Variant a · plain &nbsp;·&nbsp; Variant b · + relocation &nbsp;·&nbsp; Variant c · + sponsorship + relocation
        </p>
    </section>

    <!-- § 02 ClusterCard (collapsed) -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-12 pb-14">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 02</span>
            <h2 class="font-display text-[22px]">
                ClusterCard <span class="font-display text-ink-muted text-[18px] italic">— collapsed</span>
            </h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">tap card or chevron to expand</span>
        </div>

        <div class="mb-12">
            <ClusterCard v-bind="postboteCluster" />
        </div>

        <div>
            <ClusterCard v-bind="sonovaCluster" :members="sonovaMembers" />
        </div>

        <p class="font-mono sc text-ink-faint mt-3 text-[10px]">
            click either card · the chevron flips, members appear inline. authorship beats analysis: we never claim equivalence.
        </p>
    </section>

    <!-- § 02b ClusterCard (pre-expanded) -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-4 pb-14">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 02b</span>
            <h2 class="font-display text-[22px]">
                ClusterCard <span class="font-display text-ink-muted text-[18px] italic">— expanded</span>
            </h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">members surfaced inline · click any read-more</span>
        </div>

        <ClusterCard
            v-bind="sonovaCluster"
            :members="sonovaMembersExpanded"
            :initially-expanded="true"
        />
    </section>

    <!-- § 03 FilterChip -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-12 pb-14">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 03</span>
            <h2 class="font-display text-[22px]">FilterChip</h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">active filters row · × removes from URL state</span>
        </div>

        <div class="border-rule bg-white border p-5">
            <div class="font-mono sc text-ink-faint mb-3 text-[10px]">Active filters · 6</div>
            <div class="flex flex-wrap items-center gap-2">
                <FilterChip label="Country" value="Germany" @remove="noop" />
                <FilterChip label="Language" value="EN, DE" @remove="noop" />
                <FilterChip label="Seniority" value="Senior, Mid-Senior" @remove="noop" />
                <FilterChip label="Years" value="≤ 4" :mono-value="true" @remove="noop" />
                <FilterChip label="Industry" value="E-Commerce, Travel" @remove="noop" />
                <FilterChip label="Salary" value="€60k+" :mono-value="true" @remove="noop" />
                <button
                    type="button"
                    class="font-mono sc text-ink-muted hover:text-oxblood decoration-rule ml-1 text-[11px] tracking-widest underline underline-offset-4"
                    @click="noop"
                >Clear all</button>
            </div>
        </div>

        <p class="font-mono sc text-ink-faint mt-3 text-[10px]">
            hover any chip · the × highlights in oxblood. clicking × removes one axis from the URL state.
        </p>
    </section>

    <!-- § 04 Badge -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-12 pb-14">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 04</span>
            <h2 class="font-display text-[22px]">
                Badge <span class="font-display text-ink-muted text-[18px] italic">— T19 evidence</span>
            </h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">renders only when data is non-null · decision C</span>
        </div>

        <div class="border-rule bg-white border p-6">
            <div class="grid grid-cols-1 gap-x-10 gap-y-6 md:grid-cols-2">
                <div>
                    <div class="font-mono sc text-ink-faint mb-2 text-[10px]">sponsorship · sponsoring_stated</div>
                    <Badge kind="sponsorship" value="sponsoring_stated" />
                    <p class="font-display text-ink-muted mt-2 max-w-[60ch] text-[12.5px] italic">
                        "✓ Mentions" — the JD said something; we surface that it said it. Whether it actually
                        applies to this specific candidate is theirs to judge.
                    </p>
                </div>
                <div>
                    <div class="font-mono sc text-ink-faint mb-2 text-[10px]">relocation · provided</div>
                    <Badge kind="relocation" value="provided" />
                    <p class="font-display text-ink-muted mt-2 max-w-[60ch] text-[12.5px] italic">
                        Same family as sponsorship. Phase 9 emits two axes; the badge component renders
                        one chip per non-null axis.
                    </p>
                </div>
                <div>
                    <div class="font-mono sc text-ink-faint mb-2 text-[10px]">sponsorship · genuinely_ambiguous</div>
                    <Badge kind="sponsorship" value="genuinely_ambiguous" />
                    <p class="font-display text-ink-muted mt-2 max-w-[60ch] text-[12.5px] italic">
                        For records the Phase 9 extractor classifies as ambiguous (e.g. Bosch DE Pflichtpraktikum
                        "ggf. eine Arbeitserlaubnis"). The candidate must read the JD themselves.
                    </p>
                </div>
                <div>
                    <div class="font-mono sc text-ink-faint mb-2 text-[10px]">sponsorship · no_sponsorship_stated</div>
                    <Badge kind="sponsorship" value="no_sponsorship_stated" />
                    <p class="font-display text-ink-muted mt-2 max-w-[60ch] text-[12.5px] italic">
                        UK Skilled-Worker template — Bosch UK, HelloFresh UK. The JD explicitly says
                        "unable to sponsor". Useful negative signal, surfaced honestly.
                    </p>
                </div>
            </div>
        </div>

        <p class="font-mono sc text-ink-faint mt-3 text-[10px]">
            soft-evidence doctrine · ✓ positive · ? ambiguous · ✗ explicit-negative. all four lean understated.
        </p>
    </section>

    <!-- § 05 State primitives -->
    <section class="relative z-10 mx-auto max-w-[1100px] px-6 pt-12 pb-20">
        <div class="mb-7 flex items-baseline gap-4">
            <span class="font-mono sc text-ink-faint tnum text-[11px]">§ 05</span>
            <h2 class="font-display text-[22px]">State primitives</h2>
            <div class="border-rule flex-1 border-t"></div>
            <span class="font-mono sc text-ink-faint text-[10px]">loading · empty · error</span>
        </div>

        <div class="mb-10">
            <div class="font-mono sc text-ink-faint mb-3 text-[10px]">LoadingState</div>
            <LoadingState :count="3" />
        </div>

        <div class="mb-10">
            <div class="font-mono sc text-ink-faint mb-3 text-[10px]">
                EmptyState <span class="text-ink-faint">· with counterfactual hint slot</span>
            </div>
            <EmptyState>
                <template #hint>
                    Removing <span class="italic">French</span> would unlock
                    <span class="font-mono tnum">1,233</span> jobs in Belgium.
                </template>
            </EmptyState>
        </div>

        <div>
            <div class="font-mono sc text-ink-faint mb-3 text-[10px]">ErrorState</div>
            <ErrorState @retry="noop" />
        </div>
    </section>

    <!-- colophon -->
    <footer class="relative z-10 mx-auto max-w-[1100px] px-6 pt-6 pb-14">
        <div class="border-ink flex flex-wrap items-baseline justify-between gap-4 border-t pt-4">
            <div class="font-mono sc text-ink-muted text-[10px]">end of edition · FE-4 atelier · live build</div>
            <div class="font-mono text-ink-faint text-[10px]">imaginejobs · 2026-05 · vite · vue · tailwind v4</div>
        </div>
    </footer>
</template>
