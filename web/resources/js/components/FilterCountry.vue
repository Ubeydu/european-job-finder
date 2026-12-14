<script setup lang="ts">
/**
 * Country filter, T11 + T18. Two interlocked controls:
 *
 *   1. Multi-select over the top 25 countries (`countries` axis,
 *      list<string>).
 *   2. City typeahead + radius slider (`country_radius` axis,
 *      {lat, lng, km}). Per T18 the radius is only meaningful for
 *      city-shape area types (locality / postal_town /
 *      sublocality_* / neighborhood) — the backend list is
 *      pre-filtered to those, so any selectable suggestion is
 *      radius-eligible.
 *
 * The two axes compose: a candidate can pick "Germany" AND "within
 * 50 km of Berlin" — the QueryBuilder ANDs them. They can also be used
 * independently.
 *
 * Per-keystroke typeahead is pure client-side over the inlined 200-city
 * list (no XHR). Default radius is 50 km on first city pick; subsequent
 * city changes preserve the existing km.
 */
import { computed, ref } from 'vue';
import FilterMultiSelect from '@/components/FilterMultiSelect.vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

type CityOption = {
    value: string;
    lat: number;
    lng: number;
    country: string;
    area_type: string;
};

const props = defineProps<{
    countries: Array<{ value: string; count: number }>;
    cities: CityOption[];
}>();

const { filterState, setAxis, bulkUpdate } = useFilterUrlState();

const countriesSelected = computed<string[] | null>(
    () => (filterState.value.countries as string[] | null) ?? null,
);

const countryOptions = computed(() =>
    props.countries.map((c) => ({ value: c.value, label: c.value, count: c.count })),
);

const radius = computed<{ lat: number; lng: number; km: number } | null>(() => {
    const v = filterState.value.country_radius;

    if (v && typeof v === 'object' && 'lat' in v && 'lng' in v && 'km' in v) {
        return v as { lat: number; lng: number; km: number };
    }

    return null;
});

const activeCityLabel = computed<string>(() => {
    const r = radius.value;

    if (r === null) {
        return '';
    }

    // Find city in our list by lat/lng (within a tight tolerance).
    const match = props.cities.find(
        (c) => Math.abs(c.lat - r.lat) < 0.01 && Math.abs(c.lng - r.lng) < 0.01,
    );

    return match ? match.value : `${r.lat.toFixed(2)}, ${r.lng.toFixed(2)}`;
});

const inputBuffer = ref('');
const showSuggestions = ref(false);

const suggestions = computed<CityOption[]>(() => {
    const needle = inputBuffer.value.trim().toLowerCase();

    if (needle === '') {
        return [];
    }

    const prefix: CityOption[] = [];
    const contains: CityOption[] = [];

    for (const c of props.cities) {
        const lc = c.value.toLowerCase();

        if (lc.startsWith(needle)) {
            prefix.push(c);
        } else if (lc.includes(needle)) {
            contains.push(c);
        }

        if (prefix.length >= 8) {
            break;
        }
    }

    return [...prefix, ...contains].slice(0, 8);
});

function pickCity(city: CityOption): void {
    const km = radius.value?.km ?? 50;
    setAxis('country_radius', { lat: city.lat, lng: city.lng, km });
    inputBuffer.value = '';
    showSuggestions.value = false;
}

function clearCity(): void {
    setAxis('country_radius', null);
}

function onRadiusInput(event: Event): void {
    const r = radius.value;

    if (r === null) {
        return;
    }

    const next = Number((event.target as HTMLInputElement).value);

    if (Number.isFinite(next) && next >= 0 && next <= 150) {
        setAxis('country_radius', { lat: r.lat, lng: r.lng, km: next });
    }
}

function clearAll(): void {
    bulkUpdate({ countries: null, country_radius: null });
}

function onBlur(): void {
    window.setTimeout(() => {
        showSuggestions.value = false;
    }, 120);
}
</script>

<template>
    <div class="space-y-3">
        <FilterMultiSelect
            axis="countries"
            :options="countryOptions"
            :current-values="countriesSelected"
            :preview-count="6"
        />

        <div class="border-rule space-y-2 border-t pt-2">
            <div class="font-mono sc text-ink-faint text-[10px]">Or within radius of a city</div>

            <div v-if="radius === null" class="relative">
                <input
                    v-model="inputBuffer"
                    type="text"
                    autocomplete="off"
                    spellcheck="false"
                    placeholder="type a city name…"
                    class="border-rule text-ink placeholder:text-ink-faint w-full border bg-white px-2 py-1.5 font-sans text-[12.5px] outline-none focus:border-ink-faint"
                    @focus="showSuggestions = true"
                    @blur="onBlur"
                />
                <ul
                    v-if="showSuggestions && suggestions.length > 0"
                    class="border-rule absolute z-20 mt-1 max-h-60 w-full overflow-y-auto border bg-white"
                >
                    <li
                        v-for="c in suggestions"
                        :key="`${c.value}-${c.lat}-${c.lng}`"
                        class="hover:bg-paper-deep cursor-pointer px-2 py-1 text-[12.5px]"
                        @mousedown.prevent="pickCity(c)"
                    >
                        <div class="text-ink">{{ c.value }}</div>
                        <div class="font-mono text-ink-faint text-[9px] sc">{{ c.country }} · {{ c.area_type }}</div>
                    </li>
                </ul>
            </div>

            <div v-else class="space-y-2">
                <div class="flex items-baseline justify-between">
                    <span class="font-display text-ink-soft text-[13px]">
                        within <span class="font-mono tnum">{{ radius.km }}</span> km of <span class="italic">{{ activeCityLabel }}</span>
                    </span>
                    <button
                        type="button"
                        class="font-mono sc text-ink-muted hover:text-oxblood text-[10px] tracking-widest underline underline-offset-4"
                        @click="clearCity"
                    >clear</button>
                </div>
                <input
                    type="range"
                    min="0"
                    max="150"
                    step="5"
                    class="accent-oxblood w-full cursor-pointer"
                    :value="radius.km"
                    @input="onRadiusInput"
                />
            </div>
        </div>

        <button
            v-if="countriesSelected || radius !== null"
            type="button"
            class="font-mono sc text-ink-muted hover:text-oxblood text-[10px] tracking-widest underline underline-offset-4"
            @click="clearAll"
        >clear all country filters</button>
    </div>
</template>
