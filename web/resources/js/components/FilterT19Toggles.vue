<script setup lang="ts">
/**
 * T19 supplementary tier — three Tier-1 opt-in toggles per
 * [v1-design-log T19](docs/v1-design-log.md#t19--residency--workauth--sponsorship-ui-affordances).
 * Each maps to a boolean axis in FilterState:
 *
 *   t19_apply_gate_open_only       — hide hard residency refusals
 *   t19_sponsoring_only            — show only JDs mentioning visa support
 *   t19_relocation_provided_only   — show only JDs offering relocation
 *
 * Empty-state-graceful per [decision C](docs/v1-frontend-plan.md#c--phase-9-extractor-empty-state-graceful-path-2-locked):
 * the toggles remain visible even when the columns are 100% null
 * (pre-[#57](https://github.com/Ubeydu/imaginejobs/issues/57)) — toggling them on simply produces zero results.
 * The dormant-data caption only renders when `available=false`.
 */
import { computed } from 'vue';
import { useFilterUrlState } from '@/composables/useFilterUrlState';

defineProps<{
    available: boolean;
}>();

const { filterState, setAxis } = useFilterUrlState();

const applyGateOpen = computed<boolean>(() => filterState.value.t19_apply_gate_open_only === true);
const sponsoringOnly = computed<boolean>(() => filterState.value.t19_sponsoring_only === true);
const relocationOnly = computed<boolean>(() => filterState.value.t19_relocation_provided_only === true);

function toggle(axis: string, current: boolean): void {
    setAxis(axis, current ? null : true);
}
</script>

<template>
    <div class="space-y-2">
        <p v-if="!available" class="font-display text-ink-faint border-rule bg-paper border-l-2 py-1 pl-2 text-[11.5px] italic leading-snug">
            No visa or relocation signal is available for the current listings yet — these
            toggles stay visible so saved links keep working.
        </p>

        <label class="text-ink-soft hover:text-ink flex cursor-pointer items-start gap-2 text-[12.5px]">
            <input
                type="checkbox"
                class="border-rule accent-oxblood mt-0.5 size-3.5 shrink-0 cursor-pointer border"
                :checked="applyGateOpen"
                @change="toggle('t19_apply_gate_open_only', applyGateOpen)"
            />
            <span>
                Skip jobs with hard residency gates
                <span class="text-ink-faint italic">(e.g. "EU citizens only")</span>
            </span>
        </label>

        <label class="text-ink-soft hover:text-ink flex cursor-pointer items-start gap-2 text-[12.5px]">
            <input
                type="checkbox"
                class="border-rule accent-oxblood mt-0.5 size-3.5 shrink-0 cursor-pointer border"
                :checked="sponsoringOnly"
                @change="toggle('t19_sponsoring_only', sponsoringOnly)"
            />
            <span>Mentions visa sponsorship</span>
        </label>

        <label class="text-ink-soft hover:text-ink flex cursor-pointer items-start gap-2 text-[12.5px]">
            <input
                type="checkbox"
                class="border-rule accent-oxblood mt-0.5 size-3.5 shrink-0 cursor-pointer border"
                :checked="relocationOnly"
                @change="toggle('t19_relocation_provided_only', relocationOnly)"
            />
            <span>Mentions relocation support</span>
        </label>
    </div>
</template>
