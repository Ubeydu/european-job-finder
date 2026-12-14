/**
 * FE-5 URL-state bridge. The single hook every filter component uses to
 * (a) read the current resolved filter state from page props and
 * (b) write changes back into the URL via Inertia router.get().
 *
 * URL is the source of truth (v1-frontend-plan.md Note 2). Filter writes
 * use Inertia's GET round-trip (Note 4 — no XHR/fetch plumbing, no
 * client-side state store) with:
 *   - preserveScroll: true   (filter clicks don't jump the result list)
 *   - replace: true          (rapid-fire clicks don't fill history)
 *   - preserveState: true    (cluster expand-state etc. survive)
 *
 * Encoding mirrors App\Imagine\Search\FilterStateCodec:
 *   - 'query' is split into the ?q= param (never bundled into ?filter=)
 *   - Other axes go into a JSON object → URL-safe base64 → ?filter=
 *   - Null / undefined values cause the axis to be omitted from the URL
 *     (defaults take over at the controller boundary)
 *
 * The PHP codec is permissive on the decode side — unknown keys, wrong
 * shapes silently dropped — so this hook can stay simple: just serialize
 * what the caller passes, let the server clean it up.
 */
import { router, usePage } from '@inertiajs/vue3';
import { computed  } from 'vue';
import type {ComputedRef} from 'vue';
import { home } from '@/routes';

type FilterValue = unknown;
type RawState = Record<string, FilterValue>;

type ResultsPageProps = {
    filterState: Record<string, unknown>;
    filterStateRaw: RawState | unknown[];
    q: string | null;
};

type RouterVisitOptions = {
    preserveScroll: boolean;
    preserveState: boolean;
    replace: boolean;
};

const VISIT_OPTIONS: RouterVisitOptions = {
    preserveScroll: true,
    preserveState: true,
    replace: true,
};

export type FilterUrlState = {
    /** Resolved state (URL ∪ smart defaults). What controls SHOW. */
    filterState: ComputedRef<Record<string, unknown>>;
    /** URL-explicit partial only. What chip-row reads to know what's active. */
    rawState: ComputedRef<RawState>;
    /** Current ?q= text, '' when unset. */
    q: ComputedRef<string>;
    /** Set a single axis. Pass null to remove it from the URL. */
    setAxis: (axis: string, value: FilterValue) => void;
    /** Alias for setAxis(axis, null). What chip × buttons call. */
    removeAxis: (axis: string) => void;
    /** Multi-axis atomic update — one router.get() instead of N. */
    bulkUpdate: (updates: Record<string, FilterValue>) => void;
    /** Set ?q= immediately. */
    setQuery: (text: string) => void;
    /** Set ?q= after `ms` of inactivity. Per Note 4 default 250 ms. */
    setQueryDebounced: (text: string, ms?: number) => void;
    /** Strip every axis + ?q=. The "Clear all" affordance. */
    clearAll: () => void;
    /**
     * Navigate to a result page, preserving the full ?filter= + ?q=
     * state. Page 1 is written as a clean URL (no ?page=). Any filter /
     * query write goes through pushUrl which never carries ?page=, so
     * changing a filter naturally resets to page 1.
     */
    setPage: (page: number) => void;
};

export function useFilterUrlState(): FilterUrlState {
    const page = usePage<ResultsPageProps>();

    const filterState = computed(() => page.props.filterState);
    const rawState = computed<RawState>(() => normalizeRaw(page.props.filterStateRaw));
    const q = computed(() => page.props.q ?? '');

    let debounceTimer: ReturnType<typeof setTimeout> | null = null;

    function pushUrl(stateUpdates: Record<string, FilterValue>, qOverride: string | null): void {
        const merged: RawState = { ...rawState.value };

        for (const [key, value] of Object.entries(stateUpdates)) {
            if (value === null || value === undefined) {
                delete merged[key];
            } else {
                merged[key] = value;
            }
        }

        // 'query' lives in ?q=, never inside ?filter=. Belt-and-braces.
        delete merged.query;

        const params: Record<string, string> = {};

        if (Object.keys(merged).length > 0) {
            params.filter = base64UrlEncode(JSON.stringify(merged));
        }

        const qResolved = qOverride !== null ? qOverride : q.value;
        const qTrimmed = qResolved.trim();

        if (qTrimmed !== '') {
            params.q = qTrimmed;
        }

        router.get(home.url(), params, VISIT_OPTIONS);
    }

    function setAxis(axis: string, value: FilterValue): void {
        pushUrl({ [axis]: value }, null);
    }

    function removeAxis(axis: string): void {
        pushUrl({ [axis]: null }, null);
    }

    function bulkUpdate(updates: Record<string, FilterValue>): void {
        pushUrl(updates, null);
    }

    function setQuery(text: string): void {
        cancelDebounce();
        pushUrl({}, text);
    }

    function setQueryDebounced(text: string, ms = 250): void {
        cancelDebounce();
        debounceTimer = setTimeout(() => {
            debounceTimer = null;
            pushUrl({}, text);
        }, ms);
    }

    function cancelDebounce(): void {
        if (debounceTimer !== null) {
            clearTimeout(debounceTimer);
            debounceTimer = null;
        }
    }

    function clearAll(): void {
        cancelDebounce();
        // "Clear all" is an explicit candidate action that supersedes
        // smart defaults. Today only `languages` has a non-null default
        // (['en']). Writing `languages: []` is the explicit opt-out
        // sentinel that suppresses the default — same mechanic the
        // Language checkbox uses when emptied.
        // If a future axis gains a non-null default, add its opt-out
        // value here.
        const clearedPayload = { languages: [] as string[] };
        const params: Record<string, string> = {
            filter: base64UrlEncode(JSON.stringify(clearedPayload)),
        };
        router.get(home.url(), params, VISIT_OPTIONS);
    }

    function setPage(page: number): void {
        cancelDebounce();

        const merged: RawState = { ...rawState.value };

        delete merged.query;

        const params: Record<string, string> = {};

        if (Object.keys(merged).length > 0) {
            params.filter = base64UrlEncode(JSON.stringify(merged));
        }

        const qTrimmed = q.value.trim();

        if (qTrimmed !== '') {
            params.q = qTrimmed;
        }

        if (page > 1) {
            params.page = String(page);
        }

        // Unlike filter writes, a page change SHOULD jump back to the top
        // — keeping scroll position mid-list across a page swap feels
        // broken. Everything else mirrors VISIT_OPTIONS.
        router.get(home.url(), params, { ...VISIT_OPTIONS, preserveScroll: false });
    }

    return {
        filterState,
        rawState,
        q,
        setAxis,
        removeAxis,
        bulkUpdate,
        setQuery,
        setQueryDebounced,
        clearAll,
        setPage,
    };
}

/**
 * The controller passes `filterStateRaw` as the PHP `$urlPartial` array.
 * Empty PHP arrays serialize as `[]` (list) rather than `{}` (object) in
 * JSON. Normalize so callers always see a Record.
 */
function normalizeRaw(value: RawState | unknown[]): RawState {
    if (Array.isArray(value)) {
        return {};
    }

    return value ?? {};
}

/**
 * URL-safe base64 (RFC 4648 §5) matching FilterStateCodec::base64UrlEncode.
 * Unicode-safe: encodes UTF-8 bytes first since btoa rejects non-Latin-1.
 */
function base64UrlEncode(input: string): string {
    const bytes = new TextEncoder().encode(input);
    let binary = '';

    for (let i = 0; i < bytes.length; i++) {
        binary += String.fromCharCode(bytes[i]);
    }

    return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
