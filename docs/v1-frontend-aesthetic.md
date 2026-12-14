# V1 frontend aesthetic — the newspaper-of-record design system

The locked-in visual design system for the V1 frontend. Read this BEFORE proposing any visual direction on FE-5/FE-6/FE-7 or any subsequent frontend work. The aesthetic shipped via [FE-4 (#61)](https://github.com/Ubeydu/imaginejobs/issues/61) / [PR #72](https://github.com/Ubeydu/imaginejobs/pull/72), 2026-05-13; subsequent frontend layers extend it, they don't redesign it.

## Overview

What we're going for: a serious, restrained, editorial frontend that treats the candidate as a decision-maker under time pressure. **Newspaper-of-record, not SaaS dashboard**. Information-dense like a classifieds back-page; scannable, calibrated, soft-evidence throughout. Anchored to [design-principles.md §8](design-principles.md#8-solution-oriented-not-exploration-oriented) (solution-oriented, not exploration-oriented) and §3 (trust the candidate's judgment).

The visual reference lives at two artifacts kept in sync:

- **`web/public/atelier.html`** — static HTML demo using Tailwind via CDN. The original design draft, frozen at the moment FE-4 shipped.
- **`/atelier-preview`** — live Inertia page (`web/resources/js/pages/Atelier.vue`) mounting the actual Vue components. Future component variants (FE-5 filter controls, FE-6 results, FE-7 detail) get added here first as they're built.

Both visually identical; the live one consumes the same CSS tokens and utilities the production pages use.

## Typography

Three-font system, each with a job:

| Font | Source | Use |
|---|---|---|
| **Newsreader** | Google Fonts | Editorial display serif. Job titles, page headings, italic captions, body of EmptyState/ErrorState. |
| **Geist** | Google Fonts | Body sans. Descriptions, paragraph body, UI labels. Replaces the boost-default Instrument Sans for the whole app. |
| **Geist Mono** | Google Fonts | Metadata mono. `.sc` small-caps tracked labels (org names, country tags, axis labels), IDs, comp numbers, tech chips, section markers (§ 01). |

Tailwind utilities exposed via `@theme` in `web/resources/css/app.css`:

- `font-display` → Newsreader
- `font-sans` → Geist (project default — applies to body)
- `font-mono` → Geist Mono

**Legibility lesson from the FE-4 build**: `font-variant: all-small-caps` was originally used for tracked-out labels, but Geist Mono lacks true OpenType `smcp` glyphs — the browser was downscaling uppercase forms into anemic strokes at 10-11px. The `.sc` utility (defined in app.css) now uses `text-transform: uppercase` + `letter-spacing: 0.10em` instead. Real uppercase glyphs render at their designed weight at any size.

## Color palette

Warm paper, not slate. CSS variables defined in `web/resources/css/app.css` under `@theme` and exposed as Tailwind utilities (`bg-paper`, `text-ink-soft`, `border-rule`, `text-oxblood`, etc.):

| Token | Value | Use |
|---|---|---|
| `--color-paper` | `#FAF7F1` | Page bg (warm cream) |
| `--color-paper-deep` | `#F1EBDE` | Tech chip bg, muted accents |
| `--color-ink` | `#1A1817` | Primary text (warm near-black) |
| `--color-ink-soft` | `#3D3633` | Secondary text |
| `--color-ink-muted` | `#6E635D` | Tertiary text |
| `--color-ink-faint` | `#A29A93` | Quaternary / labels |
| `--color-rule` | `#E5DDD0` | Borders, hairlines |
| `--color-rule-soft` | `#EEE7D8` | Subtle dividers |
| `--color-oxblood` | `#6E1F2B` | **The single accent.** Title-link underline hover, Apply/Read-more button hover, × button hover, ErrorState eyebrow, negative T19 badge. |
| `--color-oxblood-soft` | `#9B4A55` | Reserved (not currently used) |
| `--color-oxblood-tint` | `#F5E8EA` | Negative T19 badge bg |
| `--color-positive` | `#3D5A3D` | Forest ink — role-confidence dot, positive T19 badges (sponsorship/relocation present) |
| `--color-positive-tint` | `#E8EFE3` | Positive badge bg |
| `--color-warning` | `#8B6B2C` | Mustard ink — ambiguous T19 badges |
| `--color-warning-tint` | `#F4ECDA` | Ambiguous badge bg |

**Card surfaces use `bg-white` (literal), NOT `bg-card`.** The shadcn `--card` token flips to near-black under `.dark`; we never want that. The shadcn `@theme` block is left intact so shadcn-vue primitives (`Card.vue`, `Alert.vue`, etc.) keep working as their library intends — but our own newspaper-card surfaces sidestep the adaptive token entirely.

## Dark mode

**Disabled in V1.** The shadcn-vue starter ships dark-mode infrastructure (`.dark` class on `<html>`, `useAppearance` composable that reads `prefers-color-scheme`). Two layers of mitigation are active:

1. `web/resources/js/app.ts` calls `updateTheme('light')` on every page load (replaces the original `initializeTheme()` which auto-detected system preference). Forces `.dark` off regardless of the user's OS theme.
2. Our card surfaces use literal `bg-white` so even if dark mode were re-enabled the cards stay correct.

The `.dark { ... }` block in `web/resources/css/app.css` is left intact (so shadcn primitives can adapt if dark mode is ever revived post-V1).

## Layout

- **Max content width**: `max-w-[1100px] mx-auto px-6` on every page section
- **No drop shadows** on card surfaces. Depth comes from 1px hairline rules (`border-rule`) and intentional negative space.
- **Section dividers**: small-caps mono "§ N" prefix + long thin hairline + small mono caption (like chapter rules in a printed journal). Pattern shown in `/atelier-preview` for every section.
- **Cards**: single `border-rule` border, `card-hover` for the 2px lift transition. No rounded corners on cards (they're rectangles; cards in shadcn-vue primitives still round).
- **Page background grain**: near-invisible SVG noise overlay via `body::before` at 4% opacity. Gives warmth without busy-ness.

## Custom utility classes

Defined in `web/resources/css/app.css`. Used across all FE-4 components:

| Class | Behavior |
|---|---|
| `.sc` | `text-transform: uppercase` + `letter-spacing: 0.10em`. Replaces synthesized small-caps. |
| `.tnum` | `font-variant-numeric: tabular-nums` — for compensation numbers, IDs, counts |
| `.card-hover` | 2px `translate-y` + border-color shift to `--color-ink-faint` on hover. No shadow elevation. |
| `.cluster-stack` | Paper-edge `box-shadow` underneath the card (hints "there's more here"). Removed by `.cluster-stack.expanded`. |
| `.cluster-chev` | Chevron rotation 180° via `.cluster-stack.expanded .cluster-chev` |
| `.cluster-members` | `max-height` 0 → 800px transition for expand/collapse |
| `.stamp` | Press-stamp Apply/Read-more button — ink bg, paper text, oxblood on hover, 0.16em letter-spacing |
| `.chip` / `.chip-x` | Active-filter pill with hover affordance on the × button (deepens to oxblood-on-tint) |
| `.shimmer` | Slow paper-damp gradient animation for skeleton loading rows (2.6s ease, intentionally not a GPU-rave) |
| `.rise` | Page-load stagger reveal (newspaper "ink settling" — opacity + 4px translate-y over 0.55s) |
| `a.title-link` | Job-title link; oxblood underline decoration on hover (1px thickness, 5px offset) |
| `.tag-chip` | Mono lozenge with paper-deep bg for tech chips |
| `.jd-prose` | Typography container for the FE-7 detail page's sanitized JD body. Styles the `HtmlSanitizer` allow-list subset (`p`, `h1–h4`, `ul`/`ol`/`li`, `blockquote`, `strong`/`em`/`b`/`i`, `a`) with Newsreader headers, faint list-marker color, oxblood-on-hover links. Used only on `JobDetail.vue` `§ 02 Description`. |

Plus a global rule: `button:not(:disabled) { cursor: pointer; }` so every `<button>` advertises itself as clickable (without this, browsers default `<button>` to `cursor: default`).

## Principles to preserve

Aesthetic rules that should NOT drift in FE-5+ work:

1. **Restraint > ornament.** The candidate is under time pressure; the UI respects that. No glossy SaaS aesthetics, no gradient meshes, no decorative animations. (design-principles §8)
2. **Soft-evidence doctrine.** Every conditional surface (badges, confidence dots, cluster counts, counterfactual hints) leans understated. Copy reads "Mentions visa sponsorship", not "Offers sponsorship". The candidate decides; we surface. (design-principles §3, §13)
3. **Authorship beats analysis.** UI never says "Job A = Job B", "duplicate", or "we're 95% confident". It says "+263 similar" and surfaces "what differs across them". (design-principles §11)
4. **Empty-state-graceful (decision C).** Conditional UI (T19 badges, T19 filter toggles) renders nothing — DOM is omitted, not hidden — when underlying data is null. Parents don't gate. (v1-frontend-plan.md decision C)
5. **URL state is the source of truth.** No session, no cookies, no localStorage for filter/view state. Only ephemeral UI state (`expanded` ref on ClusterCard) lives in component memory. (Note 2)
6. **No auth scaffolding.** v1 has no users; no `useUser()` or auth-aware composables anywhere. (Note 1)
7. **Single accent.** Oxblood (`#6E1F2B`) is the only chromatic accent. Don't introduce a second accent color for new components. Use the semantic positive/warning tokens for evidence states.
8. **`bg-white` not `bg-card` on our own card surfaces.** Defense-in-depth against any future dark-mode revival.

## Component inventory (FE-4 shipped)

Under `web/resources/js/components/`:

| Component | Role |
|---|---|
| `ResultCard.vue` | Single canonical job. Header strip + title + description preview + tech chips + optional T19 badge row + comp footer + Read-more stamp. |
| `ClusterCard.vue` | Collapsed/expanded cluster group. Reuses header+title pattern from ResultCard. Surfaces "what varies across members" honestly. `cluster_strategy` intentionally NOT a prop. |
| `FilterChip.vue` | Active filter pill. Two-segment (`[label \| value] [×]`). Emits `remove`. **Reused heavily in FE-5.** |
| `Badge.vue` | T19 evidence badge. Soft-evidence copy. Returns no DOM for `none_stated`/null values. |
| `LoadingState.vue` | N skeleton card-shaped rows with `.shimmer`. |
| `EmptyState.vue` | "No results" + `<slot name="hint">` for counterfactual hints. |
| `ErrorState.vue` | "Couldn't load" + retry stamp button. |

Pages:

- `Pages/Atelier.vue` — the live showcase at `/atelier-preview`. New variants from FE-5/6/7 land here first.
- `Pages/Results.vue` — the home / search-results page (FE-5 + FE-6 composition). `§ 01 Search` · `§ 02 Active filters` · `§ 03 Results` (sidebar + result column).
- `Pages/JobDetail.vue` — the detail page (FE-7, [#64](https://github.com/Ubeydu/imaginejobs/issues/64)). Section sequence: `§ 01 Job` (org eyebrow, title, chips, Apply CTA right, conditional T19 badges + ATS heads-up) → `§ 02 Description` (sanitized JD body in `.jd-prose`) → conditional `What this JD says` (per-axis phrasings, decision-C empty-state-graceful — invisible until [#57](https://github.com/Ubeydu/imaginejobs/issues/57) lands) → `§ 03 About the company` (topics + industry-tag chips) → `§ 04 Apply` (footer Apply CTA). Dynamic `§ N` numbering via a computed map so the conditional phrasings section slots in cleanly when its data exists.

## Where to look first when extending the system

For a fresh Claude session picking up frontend work:

1. **Read this doc** (you're here)
2. **Open `/atelier-preview`** in a browser (`php artisan serve` + `npm run dev` if not already up)
3. **Read `web/public/atelier.html`** for the static reference
4. **Read `web/resources/css/app.css`** for the canonical token + utility list
5. **Read any FE-4 components** you'll be extending or reusing
6. **Reference the T-threads in [v1-design-log.md](v1-design-log.md)** for axis-specific design decisions (T07-T19)

**Don't propose new ASCII mockups or visual direction unless the existing aesthetic is being explicitly revised by the user.** Investigate `/atelier-preview` and the FE-4 components first — most "how should this look?" questions are already answered by the existing system.

## Open questions deferred to FE-5+

These were deliberately out of scope for FE-4 and remain open:

- **Filter UI layout** (FE-5): sidebar vs top bar vs collapsible panel for the per-axis controls. Not decided. The active-filters chip row sits above results (`/atelier-preview` § 03) but the dropdown/typeahead container placement is open.
- **Mobile filter UX**: full-screen sheet vs bottom-sheet vs inline accordion. Open.
- **Detail-page hero** (FE-7): how the job title + comp + Apply button compose on the detail page. Open.
- **Search-input affordance**: the free-text search box's visual placement vs the filter controls. Open.
- **Dark mode revival** (post-V1): out of scope for V1. Reviving would require auditing every component for `bg-white` literals + re-enabling `updateTheme('system')` in `app.ts`.

## How this doc evolves

When future frontend work introduces a new color token, a new utility class, or a new component, add it to the relevant table in this doc. When existing decisions are deliberately revised, mark the old decision deprecated with a date + reasoning rather than silently editing — this doc is a living record of *why* the visual system looks the way it does.

Sister docs:

- [design-principles.md](design-principles.md) — load-bearing principles (§3, §8, §11, §13 are the most aesthetic-relevant)
- [v1-frontend-plan.md](v1-frontend-plan.md) — the layer-by-layer build plan
- [v1-design-log.md](v1-design-log.md) — per-feature design decisions (T01-T19)
