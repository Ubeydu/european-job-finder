<script setup lang="ts">
/**
 * Filter sidebar, FE-5 § 03 left column. Composes the per-axis controls:
 *
 *   PRIMARY tier (always expanded)
 *     · Country (T11 + T18, increment 8)
 *     · Role (T08)
 *     · Language (T07)
 *     · Years (T09, increment 6)
 *     · Seniority
 *
 *   SECONDARY tier (▸ collapsed accordion)
 *     · Tech stack, Work mode, Salary, Industry, Visa/Relocation
 *
 * Axis options arrive from the controller via the `axisOptions` page
 * prop. Current values come from useFilterUrlState().filterState (the
 * RESOLVED state — defaults appear pre-checked).
 */
import { usePage } from '@inertiajs/vue3';
import { computed, ref } from 'vue';
import FilterCountry from '@/components/FilterCountry.vue';
import FilterGroup from '@/components/FilterGroup.vue';
import FilterMultiSelect from '@/components/FilterMultiSelect.vue';
import FilterSalary from '@/components/FilterSalary.vue';
import FilterT19Toggles from '@/components/FilterT19Toggles.vue';
import FilterTechTypeahead from '@/components/FilterTechTypeahead.vue';
import FilterYearsMax from '@/components/FilterYearsMax.vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

type StringOption = { value: string; label: string; count?: number };
type IntOption = { value: number; label: string; count?: number };
type AxisOptions = {
    seniority: StringOption[];
    work_mode_buckets: StringOption[];
    roles_top_level: IntOption[];
    languages: StringOption[];
    industries: Array<{ value: string; count: number }>;
    countries: Array<{ value: string; count: number }>;
    cities: Array<{ value: string; lat: number; lng: number; country: string; area_type: string }>;
    tech_terms: Array<{ value: string; category: string }>;
    tech_relationships: Record<string, string[]>;
    t19_available: boolean;
};
// (`StringOption` and `IntOption` already declare `count?: number`, so the
//  optional counts now coming from the backend for seniority/role/languages
//  flow through to FilterMultiSelect without changes.)

type ResultsPageProps = {
    axisOptions: AxisOptions;
};

const page = usePage<ResultsPageProps>();
const axisOptions = computed(() => page.props.axisOptions);

const { filterState } = useFilterUrlState();

// Resolved-state accessors. Defaults appear here.
const senioritySelected = computed<string[] | null>(
    () => (filterState.value.seniority as string[] | null) ?? null,
);
const languagesSelected = computed<string[] | null>(
    () => (filterState.value.languages as string[] | null) ?? null,
);
const rolesSelected = computed<number[] | null>(
    () => (filterState.value.roles_top_level as number[] | null) ?? null,
);
const industriesSelected = computed<string[] | null>(
    () => (filterState.value.industries as string[] | null) ?? null,
);
const countriesSelected = computed<string[] | null>(
    () => (filterState.value.countries as string[] | null) ?? null,
);
const workModeSelected = computed<string[] | null>(
    () => (filterState.value.work_mode_buckets as string[] | null) ?? null,
);
const techIncludeCount = computed(() => {
    const v = filterState.value.tech_include;

    return Array.isArray(v) ? v.length : 0;
});
const techExcludeCount = computed(() => {
    const v = filterState.value.tech_exclude;

    return Array.isArray(v) ? v.length : 0;
});

// Industry options as plain {value, label, count}.
const industryOptions = computed<StringOption[]>(() =>
    axisOptions.value.industries.map((row) => ({ value: row.value, label: row.value, count: row.count })),
);

// Secondary-tier expand state. Persists across re-renders via component
// memory (acceptable per Note 4 — this is ephemeral UI state, not
// filter state).
const secondaryOpen = ref<Record<string, boolean>>({
    tech: false,
    work_mode: false,
    salary: false,
    industry: false,
    visa: false,
});

function toggleSection(key: string): void {
    secondaryOpen.value[key] = !secondaryOpen.value[key];
}
</script>

<template>
    <aside class="border-rule bg-white space-y-5 border p-5">
        <header class="border-rule flex items-baseline justify-between border-b pb-3">
            <h2 class="font-mono sc text-ink text-[11px] tracking-widest">filters</h2>
        </header>

        <!-- ─── primary tier ────────────────────────────────────────── -->

        <FilterGroup
            title="Country"
            :caption="countriesSelected && countriesSelected.length > 0 ? `${countriesSelected.length} active` : ''"
        >
            <FilterCountry :countries="axisOptions.countries" :cities="axisOptions.cities" />
        </FilterGroup>

        <FilterGroup title="Role" :caption="rolesSelected ? `${rolesSelected.length} active` : ''">
            <FilterMultiSelect
                axis="roles_top_level"
                :options="axisOptions.roles_top_level"
                :current-values="rolesSelected"
                :preview-count="6"
            />
        </FilterGroup>

        <FilterGroup
            title="Language"
            :caption="languagesSelected && languagesSelected.length > 0 ? `${languagesSelected.length} active` : ''"
        >
            <FilterMultiSelect
                axis="languages"
                :options="axisOptions.languages"
                :current-values="languagesSelected"
                :preview-count="6"
                :empty-value="[]"
            />
        </FilterGroup>

        <FilterGroup title="Years experience">
            <FilterYearsMax />
        </FilterGroup>

        <FilterGroup title="Seniority" :caption="senioritySelected ? `${senioritySelected.length} active` : ''">
            <FilterMultiSelect
                axis="seniority"
                :options="axisOptions.seniority"
                :current-values="senioritySelected"
                :preview-count="8"
            />
        </FilterGroup>

        <!-- ─── secondary tier (collapsed by default) ─────────────── -->

        <div class="border-rule space-y-3 border-t pt-4">
            <h3 class="font-mono sc text-ink-muted text-[10px] tracking-widest">secondary tier</h3>

            <div>
                <button
                    type="button"
                    class="font-mono text-ink-soft hover:text-oxblood flex w-full items-center gap-2 text-left text-[12px]"
                    @click="toggleSection('tech')"
                >
                    <span class="text-[9px]">{{ secondaryOpen.tech ? '▾' : '▸' }}</span>
                    <span class="sc tracking-widest">Tech stack</span>
                    <span class="text-ink-faint ml-auto text-[10px] italic">
                        <template v-if="techIncludeCount + techExcludeCount > 0">
                            +{{ techIncludeCount }} / −{{ techExcludeCount }}
                        </template>
                        <template v-else>
                            389 terms
                        </template>
                    </span>
                </button>
                <div v-if="secondaryOpen.tech" class="mt-2 space-y-3 pl-4">
                    <FilterTechTypeahead
                        axis="tech_include"
                        label="Include any of"
                        :terms="axisOptions.tech_terms"
                        :relationships="axisOptions.tech_relationships"
                    />
                    <FilterTechTypeahead
                        axis="tech_exclude"
                        label="Exclude any of"
                        :terms="axisOptions.tech_terms"
                        :relationships="axisOptions.tech_relationships"
                    />
                </div>
            </div>

            <div>
                <button
                    type="button"
                    class="font-mono text-ink-soft hover:text-oxblood flex w-full items-center gap-2 text-left text-[12px]"
                    @click="toggleSection('work_mode')"
                >
                    <span class="text-[9px]">{{ secondaryOpen.work_mode ? '▾' : '▸' }}</span>
                    <span class="sc tracking-widest">Work mode</span>
                    <span class="text-ink-faint ml-auto text-[10px] italic">{{ workModeSelected ? `${workModeSelected.length} active` : 'all' }}</span>
                </button>
                <div v-if="secondaryOpen.work_mode" class="mt-2 pl-4">
                    <FilterMultiSelect
                        axis="work_mode_buckets"
                        :options="axisOptions.work_mode_buckets"
                        :current-values="workModeSelected"
                        :preview-count="2"
                    />
                </div>
            </div>

            <div>
                <button
                    type="button"
                    class="font-mono text-ink-soft hover:text-oxblood flex w-full items-center gap-2 text-left text-[12px]"
                    @click="toggleSection('salary')"
                >
                    <span class="text-[9px]">{{ secondaryOpen.salary ? '▾' : '▸' }}</span>
                    <span class="sc tracking-widest">Salary</span>
                    <span class="text-ink-faint ml-auto text-[10px] italic">
                        {{ filterState.salary_min_cents ? 'set' : 'any' }}
                    </span>
                </button>
                <div v-if="secondaryOpen.salary" class="mt-2 pl-4">
                    <FilterSalary />
                </div>
            </div>

            <div>
                <button
                    type="button"
                    class="font-mono text-ink-soft hover:text-oxblood flex w-full items-center gap-2 text-left text-[12px]"
                    @click="toggleSection('industry')"
                >
                    <span class="text-[9px]">{{ secondaryOpen.industry ? '▾' : '▸' }}</span>
                    <span class="sc tracking-widest">Industry</span>
                    <span class="text-ink-faint ml-auto text-[10px] italic">
                        {{ industriesSelected ? `${industriesSelected.length} active` : 'top 30' }}
                    </span>
                </button>
                <div v-if="secondaryOpen.industry" class="mt-2 pl-4">
                    <FilterMultiSelect
                        axis="industries"
                        :options="industryOptions"
                        :current-values="industriesSelected"
                        :preview-count="10"
                    />
                </div>
            </div>

            <div>
                <button
                    type="button"
                    class="font-mono text-ink-soft hover:text-oxblood flex w-full items-center gap-2 text-left text-[12px]"
                    @click="toggleSection('visa')"
                >
                    <span class="text-[9px]">{{ secondaryOpen.visa ? '▾' : '▸' }}</span>
                    <span class="sc tracking-widest">Visa / Relocation</span>
                    <span class="text-ink-faint ml-auto text-[10px] italic">
                        {{ axisOptions.t19_available ? 'available' : 'unavailable' }}
                    </span>
                </button>
                <div v-if="secondaryOpen.visa" class="mt-2 pl-4">
                    <FilterT19Toggles :available="axisOptions.t19_available" />
                </div>
            </div>
        </div>
    </aside>
</template>
