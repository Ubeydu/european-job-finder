import { computed, ref } from 'vue';
import type { ComputedRef } from 'vue';

/**
 * Client-only "applied" marker (issue #88).
 *
 * Visitor-scoped state — no server, no DB, no session, no Inertia prop.
 * The set of listing ids the visitor has marked as "applied" lives in
 * localStorage at key `imaginejobs:applied:v1`. Per-browser, per-device;
 * wiped by "clear browsing data"; absent in incognito.
 *
 * Storage shape: `{ "<listing_id>": <unix_ts_marked> }` — a map rather
 * than a bare array. Same write cost, O(1) lookup, and captures a
 * timestamp for free in case a later affordance (e.g. #101's "marked
 * first" sort, or a "recently applied" view) wants it. The UI does NOT
 * surface the timestamp today; this mirrors the project's "store cheap
 * signal now, commit no UI" pattern (cf. `jobFunctions`).
 *
 * Identity rule: keyed on the EXACT listing `id`, never
 * `dedup_canonical_id`. Marking a cluster sibling does not propagate
 * the badge to the canonical (findings.md §18 pt 3: "id is source-
 * authoritative identity; dedup_canonical_id is OUR presentation
 * grouping, not an equivalence claim").
 *
 * Storage failures degrade silently: if localStorage is unavailable
 * (Safari private mode historically threw on setItem; SSR has no
 * window), reads return empty, writes no-op, the toggle becomes inert.
 * Acceptance criterion #5: "no console error, page still renders".
 */

const STORAGE_KEY = 'imaginejobs:applied:v1';

type AppliedMap = Record<string, number>;

// Module-scoped reactive Set so all component instances share one source
// of truth — toggle on a ResultCard updates an open JobDetail tab on
// re-render, same pattern as useAppearance.ts module-scoped `appearance`.
const appliedIds = ref<Set<number>>(new Set());

function readStorage(): AppliedMap {
    if (typeof window === 'undefined') {
        return {};
    }

    try {
        const raw = window.localStorage.getItem(STORAGE_KEY);

        if (raw === null) {
            return {};
        }

        const parsed = JSON.parse(raw) as unknown;

        if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
            return {};
        }

        return parsed as AppliedMap;
    } catch {
        return {};
    }
}

function writeStorage(map: AppliedMap): void {
    if (typeof window === 'undefined') {
        return;
    }

    try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(map));
    } catch {
        // localStorage unavailable (private mode, quota, disabled) —
        // the in-memory Set still reflects the toggle for this page
        // load; we simply can't persist. Per acceptance criterion #5.
    }
}

function hydrateFromStorage(): void {
    const map = readStorage();
    const next = new Set<number>();

    for (const key of Object.keys(map)) {
        const id = Number(key);

        if (Number.isInteger(id) && id > 0) {
            next.add(id);
        }
    }

    appliedIds.value = next;
}

// Hydrate once at module import — the `typeof window` guard inside
// readStorage handles SSR safely. Every ResultCard / ClusterCard member
// row / JobDetail mounts an ApplyToggle that calls useAppliedJobs(),
// so doing this here (rather than inside an onMounted per instance)
// avoids registering a hook closure per card × 20–50 cards/page.
hydrateFromStorage();

// Cross-tab live sync (#130): the `storage` event fires in OTHER
// same-origin tabs whenever localStorage changes — never in the tab
// that wrote (that case is already covered by the shared module Set).
// Module scope = exactly one listener per tab runtime, not one per
// ApplyToggle instance. No teardown needed: the listener's lifetime is
// the page runtime, same as the module state it refreshes.
// `e.key === null` means storage.clear() — re-hydrate then too.
if (typeof window !== 'undefined') {
    window.addEventListener('storage', (e) => {
        if (e.key === STORAGE_KEY || e.key === null) {
            hydrateFromStorage();
        }
    });
}

export type UseAppliedJobsReturn = {
    appliedIds: ComputedRef<ReadonlySet<number>>;
    isApplied: (id: number) => boolean;
    toggleApplied: (id: number) => void;
};

export function useAppliedJobs(): UseAppliedJobsReturn {
    function isApplied(id: number): boolean {
        return appliedIds.value.has(id);
    }

    function toggleApplied(id: number): void {
        // Re-read storage (rather than serialize from in-memory state)
        // so writes merge any marks made in other tabs since this tab
        // hydrated. Belt-and-braces alongside the module-level `storage`
        // listener (#130), which keeps the in-memory Set live on
        // other-tab writes; this re-read covers the writing moment
        // itself, so a mark can never clobber a concurrent other-tab mark.
        const map = readStorage();
        const next = new Set(appliedIds.value);

        if (next.has(id)) {
            next.delete(id);
            delete map[String(id)];
        } else {
            next.add(id);
            map[String(id)] = Math.floor(Date.now() / 1000);
        }

        appliedIds.value = next;
        writeStorage(map);
    }

    return {
        appliedIds: computed(() => appliedIds.value as ReadonlySet<number>),
        isApplied,
        toggleApplied,
    };
}
