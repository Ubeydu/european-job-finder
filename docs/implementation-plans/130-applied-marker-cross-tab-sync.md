---
issue: 130
title: "Applied marker: cross-tab live sync (storage event listener)"
validated-against: a402bd3
date: 2026-06-10
status: implemented (2026-06-10)
---

# #130 — Applied marker: cross-tab live sync (storage event listener)

## Problem

The client-only "Applied" marker ([#88](https://github.com/Ubeydu/imaginejobs/issues/88)) stores marks in `localStorage` (`imaginejobs:applied:v1`) and mirrors them into a module-scoped reactive Set in `web/resources/js/composables/useAppliedJobs.ts`. That Set is hydrated from disk **exactly once, at module-import time**. Because Inertia navigations keep the JS runtime alive, a tab's in-memory copy stays frozen at whatever was on disk when the tab booted: mark a job in Tab A, and Tab B keeps showing "Mark applied" until a full page reload. The disk data is always correct — this is a cross-tab UI-sync gap, not a data-integrity bug.

It was an explicitly accepted V1 caveat, documented in-code at `useAppliedJobs.ts:112–116`. This issue lifts the caveat by wiring the browser `storage` event, which fires in *other* same-origin tabs whenever `localStorage` changes — exactly the missing case (it deliberately does NOT fire in the writing tab, where the shared in-memory Set already handles same-tab propagation).

Arc placement: V1 polish on shipped candy. Pure client-side; no server, no migration, no Inertia prop — stays inside #88's stateless-server constraint (findings.md §18 pt 6). Low urgency, zero data risk.

## Findings

All verified at `a402bd3` (2026-06-10). The issue body's analysis (filed with root cause + fix sketch) was re-validated claim by claim; **every claim holds** — nothing refuted:

- **Hydrate-once-at-import — VERIFIED.** `hydrateFromStorage()` runs at top level (`useAppliedJobs.ts:98`), deliberately module-scoped to avoid per-instance `onMounted` hooks across 20–50 `ApplyToggle`s per page (comment at lines 93–97).
- **No `storage` listener anywhere — VERIFIED.** The accepted-caveat comment sits at `useAppliedJobs.ts:112–116` inside `toggleApplied()`; no `addEventListener('storage', …)` exists in `resources/js/`.
- **Reactivity chain supports live update — VERIFIED.** `hydrateFromStorage()` replaces the Set wholesale (`appliedIds.value = next`, line 90). `ApplyToggle.vue` reads through `computed(() => isApplied(props.id))` (line 51) → shared `appliedIds` ref, so a re-hydrate triggers a re-render of every mounted toggle. No navigation or reload needed.
- **Same-tab propagation already works — VERIFIED.** All component instances share the one module-scoped Set (`useAppliedJobs.ts:35–38`).
- **In-repo idiom for a module-level listener exists.** `useAppearance.ts:83` registers a module-level `addEventListener` (media-query change). Registering the `storage` listener at module scope (next to the existing `hydrateFromStorage()` call) matches the codebase's pattern.
- **Merge-on-write stays coherent.** `toggleApplied()` already re-reads disk before writing (lines 117–129), so a listener-driven re-hydrate cannot fight the write path; the in-memory Set only gets *fresher*.
- **No JS test harness exists.** No vitest/jest in `package.json`; no `pest-plugin-browser`/Playwright in `vendor/pestphp/`; zero existing tests touch `ApplyToggle`/`useAppliedJobs` (#88 shipped on manual browser verification). This drove the Decisions section.
- **Edge case worth covering:** the `storage` event fires with `e.key === null` when `localStorage.clear()` is called (e.g. dev tools "clear site data" in another tab). Re-hydrating on `e.key === STORAGE_KEY || e.key === null` handles both.

## Decisions

- **Test strategy: manual two-tab verification; no new test infra.** (2026-06-10, user call.) The original AC "a test covers re-hydration on a storage event" is unsatisfiable without introducing a JS test harness (vitest) or Pest browser testing (Playwright) — both new dependencies, both gated on approval, both disproportionate to a ~10-line fix. The AC is relaxed to the scripted manual check in Verification below. Introducing vitest remains available as its own deliberate infra decision later; do not add it as a side effect of this issue.

## Implementation plan

One increment, one file.

1. **Add the `storage` listener in `web/resources/js/composables/useAppliedJobs.ts`**, at module scope directly after the existing `hydrateFromStorage()` call (line 98):

   ```ts
   // Cross-tab sync (#130): `storage` fires in OTHER same-origin tabs
   // whenever localStorage changes (never in the writing tab — that
   // case is covered by the shared module Set). Module-scope = one
   // listener per runtime, not one per ApplyToggle instance.
   // e.key === null means storage.clear() — re-hydrate then too.
   if (typeof window !== 'undefined') {
       window.addEventListener('storage', (e) => {
           if (e.key === STORAGE_KEY || e.key === null) {
               hydrateFromStorage();
           }
       });
   }
   ```

   - The `typeof window` guard mirrors `readStorage()`/`writeStorage()` (SSR safety — the project has a `build:ssr` script).
   - Module-scope registration = exactly one listener per tab regardless of component count (AC #4). No teardown needed: the listener lives as long as the page runtime, same lifecycle as the module state it updates.

2. **Update the now-outdated caveat comment** at `useAppliedJobs.ts:112–116` inside `toggleApplied()`: the "UI in this tab still won't reflect the other tab's marks until reload (accepted V1 caveat)" sentence is no longer true. Reword to state that the re-read merges other-tab writes and the `storage` listener keeps the in-memory Set live (cross-tab sync wired in #130).

3. **Lint/type-check**: `npm run lint` and `npm run types:check` from `web/`.

No PHP changes, no migrations, no test files (per Decisions).

## Key files

- web/resources/js/composables/useAppliedJobs.ts
- web/resources/js/components/ApplyToggle.vue

(`ApplyToggle.vue` is read-only context — listed because the plan's reactivity reasoning depends on its `computed` chain; if it changes, re-validate.)

## Verification

Manual two-tab check (requires `composer run dev` or `php artisan serve` + `npm run dev` from `web/`):

1. Open `http://localhost:8000/` in **two normal (non-incognito) tabs** of the same browser.
2. In Tab A, click "Mark applied" on any result card. Label flips to "✓ Applied".
3. Switch to Tab B **without reloading**: the same job's toggle must already read "✓ Applied" (if the job isn't visible, scroll to it — no navigation needed; if both tabs show the same page, the flip should be visible immediately on tab switch).
4. In Tab B, un-mark the job ("✕ Un-mark"). Switch to Tab A: label must revert to "Mark applied" live.
5. Cross-page variant: have Tab B sitting on that job's `/jobs/{id}` detail page while marking in Tab A — the detail-page toggle must update live.
6. `storage.clear()` variant (optional): in Tab A's dev-tools console run `localStorage.clear()`; Tab B's marked toggles must all revert without reload.
7. Regression: same-tab behavior unchanged — marking on a ResultCard updates that tab's JobDetail toggle as before.
8. SSR/console check: no console errors on page load; `npm run build:ssr` still succeeds (the `typeof window` guard keeps SSR clean).

## Risks & open questions

- **None blocking.** The change is additive and isolated; the only listener-vs-write interaction (`toggleApplied`'s merge-on-read) was checked and is coherent.
- Low-confidence note: Safari historically had quirks around `storage` event delivery timing, but delivery itself is reliable on all evergreen browsers; V1 is single-user local-only, so a browser-specific timing quirk would be cosmetic at worst.

## Out of scope

- **Server-side persistence / cross-device sync** — V2 apply-tracker candy (`v2-candy.md`); #88's stateless-server constraint stands.
- **Introducing a JS test harness (vitest) or Pest browser testing** — deliberate infra decision deferred (see Decisions); do not smuggle it in here.
- **`BroadcastChannel` alternative** — `storage` is simpler and sufficient; revisit only if a future feature needs same-tab cross-component messaging beyond what the shared Set provides.
