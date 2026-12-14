<script setup lang="ts">
/**
 * Salary filter, T16. Composite of four URL axes:
 *
 *   salary_min_cents (int)        — minimum salary in cents
 *   salary_currency (string)      — 'USD' | 'EUR' | 'GBP'
 *   salary_period (string)        — 'year' | 'month' | 'hour'
 *   include_without_salary_data   — bool, default ON
 *
 * Per T16: salary coverage is 27.2% corpus-wide; the "include unstated"
 * toggle defaulted ON means setting a minimum doesn't drop the 73% of
 * jobs without salary info. Per design-principles §4 "don't be stricter
 * than the source".
 *
 * Local-buffer pattern: amount input is buffered through a ref + watcher
 * so each keystroke doesn't fire a URL push. Form-blur or Enter flushes;
 * the dropdowns + checkbox fire immediately.
 */
import { computed, ref, watch } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

const { filterState, setAxis, bulkUpdate } = useFilterUrlState();

const CURRENCIES = ['EUR', 'USD', 'GBP'] as const;
const PERIODS = ['year', 'month', 'hour'] as const;

const minCents = computed<number | null>(() => {
    const v = filterState.value.salary_min_cents;

    return typeof v === 'number' ? v : null;
});
const currency = computed<string>(() => {
    const v = filterState.value.salary_currency;

    return typeof v === 'string' ? v : 'EUR';
});
const period = computed<string>(() => {
    const v = filterState.value.salary_period;

    return typeof v === 'string' ? v : 'year';
});
const includeUnstated = computed<boolean>(() => {
    const v = filterState.value.include_without_salary_data;

    return v !== false; // default ON
});

const amountBuffer = ref<string>(centsToInput(minCents.value));

watch(minCents, (incoming) => {
    amountBuffer.value = centsToInput(incoming);
});

function centsToInput(cents: number | null): string {
    if (cents === null) {
        return '';
    }

    return String(Math.round(cents / 100));
}

function commitAmount(): void {
    const trimmed = amountBuffer.value.trim();

    if (trimmed === '') {
        // Removing the minimum strips the whole salary group from the URL.
        bulkUpdate({
            salary_min_cents: null,
            salary_currency: null,
            salary_period: null,
        });

        return;
    }

    const units = Number(trimmed);

    if (!Number.isFinite(units) || units < 0) {
        return;
    }

    bulkUpdate({
        salary_min_cents: Math.round(units * 100),
        salary_currency: currency.value,
        salary_period: period.value,
    });
}

function setCurrency(event: Event): void {
    const next = (event.target as HTMLSelectElement).value;
    setAxis('salary_currency', next);
}

function setPeriod(event: Event): void {
    const next = (event.target as HTMLSelectElement).value;
    setAxis('salary_period', next);
}

function toggleIncludeUnstated(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    setAxis('include_without_salary_data', checked);
}
</script>

<template>
    <div class="space-y-2">
        <div class="flex items-center gap-1">
            <span class="font-mono sc text-ink-faint text-[10px]">min</span>
            <input
                v-model="amountBuffer"
                type="number"
                inputmode="numeric"
                min="0"
                step="1000"
                placeholder="0"
                class="border-rule text-ink placeholder:text-ink-faint w-20 border bg-white px-2 py-1 text-right font-mono tnum text-[13px] outline-none focus:border-ink-faint"
                @change="commitAmount"
                @blur="commitAmount"
                @keydown.enter.prevent="commitAmount"
            />
            <select
                class="border-rule text-ink border bg-white px-1 py-1 font-mono text-[11px] outline-none"
                :value="currency"
                @change="setCurrency"
            >
                <option v-for="c in CURRENCIES" :key="c" :value="c">{{ c }}</option>
            </select>
            <span class="font-mono text-ink-faint text-[10px]">/</span>
            <select
                class="border-rule text-ink border bg-white px-1 py-1 font-mono text-[11px] outline-none"
                :value="period"
                @change="setPeriod"
            >
                <option v-for="p in PERIODS" :key="p" :value="p">{{ p }}</option>
            </select>
        </div>

        <label class="text-ink-soft flex items-start gap-2 text-[12px]">
            <input
                type="checkbox"
                class="border-rule accent-oxblood mt-0.5 size-3.5 shrink-0 cursor-pointer border"
                :checked="includeUnstated"
                @change="toggleIncludeUnstated"
            />
            <span>
                Include jobs without stated salary
                <span class="text-ink-faint italic">(73% of jobs)</span>
            </span>
        </label>
    </div>
</template>
