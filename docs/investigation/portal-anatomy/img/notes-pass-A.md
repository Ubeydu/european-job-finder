# Pass A live capture notes — desktop landing & filter interactions

Live observations from interacting with `https://jobs.joinimagine.com/jobs` in a 1440x900 desktop viewport. Snapshot date: 2026-05-07.

## Page shell (Imagine Foundation host)

- Site is the **Imagine Foundation** marketing site with the job board mounted as one of three tabs:
  - `Search jobs` (default) | `Explore companies` | `Join talent network`
- Foundation top nav: Mission / Programs / Stories / Testimonials / Partner with us / Volunteer / Donate / **Apply** (CTA)
- The Foundation header is **NOT sticky** — disappears on scroll.

## Hero

- Copy: **"Jobs for Talents without Borders"** / **"English-1st. Relocation-friendly. Curated daily by Imagine."**
- Counter: **"46,510 Jobs at 98 Companies"** (counter renders in hero, distinct from filter result count)
- Background: dark map graphic
- Top-right secondary CTA: **"My job alerts"**

## Filter bar (the load-bearing UI)

Two-row inline filter bar below the hero. **No sidebar.**

**Row 1 (always-visible, primary):**
- Search input: placeholder `Job title, company or keyword`
- Work-mode dropdown: default label `On-site & Remote` (excludes Hybrid? — TBD)
- Location dropdown: placeholder `Location`

**Row 2 (always-visible, secondary):**
- Seniority ⌄
- Salary ⌄
- Industry ⌄
- Imagine Top Choice ⌄
- Company Type ⌄
- Company ⌄
- Pink **"Create job alert"** CTA at far right

**Below the bar:**
- "Showing **N** jobs" counter (left)
- "Powered by Getro" (right, small)

## URL state (BIG finding — contradicts earlier headless hypothesis)

Filter state is encoded as **base64-JSON** in a single `?filter=` query param:

```
?filter=eyJzZWFyY2hhYmxlX2xvY2F0aW9ucyI6WyJCZXJsaW4sIEdlcm1hbnkiXX0%3D
            ↓ base64 decode
{"searchable_locations":["Berlin, Germany"]}
```

- Single param, opaque to users but stable.
- **Bookmark-friendly**: the URL captures full filter state.
- Multi-value: `{"searchable_locations":["Berlin, Germany","Germany"],"seniority":["senior"]}` etc.
- The UI rewrites the URL on every filter change (no debouncing observed — but this needs network confirmation).
- Our headless URL probes failed because we were trying `?seniority=senior` directly; the live UI would never produce that — it always uses `?filter=<base64>`.

## Per-filter UX notes

### Location filter (Row 1)
- Click opens a "Type to search" input + a default suggestion list.
- **Empty-state suggestions** = continents + top countries: `Europe`, `Germany`, `North America`, `United States`, `Asia`. NOT cities.
- Typing "Berl" reveals: `Berlin, Germany`, `Berlin, PA, USA`, `Berlin, MD, USA`, `3, Berlin, MD, USA`, `Lichtenberg, Berlin, Germany`.
- **City-level + sub-city** granularity (district "Lichtenberg, Berlin, Germany").
- **No counts** shown next to suggestions.
- Typeahead is **global**, not Europe-only — surfaces US Berlins.
- Weird leak: `3, Berlin, MD, USA` looks like a numbered-result-fragment artifact.
- **Multi-select** via clicking multiple suggestions; selected values appear as inline chips (e.g. `Berlin, Germany ×` `Germany ×`) inside the dropdown control itself.
- Selecting `Berlin, Germany`: count 46,455 → **1,243 jobs**.
- Adding `Germany`: count 1,243 → **13,843 jobs** (OR semantics).

### Seniority filter (Row 2)
- Click opens "Type to search" + 1 default visible (`Internship`). Typing "Senior" reveals `Mid-Senior Level` + `Senior`.
- **User-facing labels** (not the API enum codes):
  - `internship` → `Internship`
  - `mid_senior` → `Mid-Senior Level`
  - `senior` → `Senior`
  - (the others — `entry_level`, `associate`, `director`, `vice_president`, `cxo` — would surface with appropriate typing)
- **Filter-chip count badge**: chip turns into `Seniority [1]` (red 1-badge) when one value is selected.

### Industry filter (Row 2)
- Default (empty input) shows **1 top suggestion** (`Transportation` for Berlin+Senior context).
- Typing "S" reveals **fuzzy substring** matches: `Transportation`, `Commerce and Shopping`, `Logistics`, `Administrative Services`, `Consumer Goods`, `Logistics and Supply Chain`, `Transportation, Logistics, Supply Chain an...`, `Shipping`, `Freight and Package Transportation`, `Law Govt And Politics`, `Business And Industrial`...
- Match is **substring**, not prefix-only — "S" matches Tran**s**portation.
- Industry tags are **not deduplicated** in the source data (per cards: `Travel`, `Travel and Tourism`, `Travel & Tourism` all on FlixBus card simultaneously).

### Applied-filter chip strip (asymmetric!)
- A horizontal strip below the filter bar shows applied filters as **removable chips** (e.g. `Senior ×`) plus a `Clear all` link.
- **Asymmetric behavior**: only Row-2 filters (seniority/salary/industry/etc.) populate this strip. Row-1 filters (location/work_mode) display their chips **inside their own dropdown control**, not in the strip.
- This is a real UX inconsistency worth flagging.

## Result list (cards)

Each card:
- Logo (left, square ~80x80)
- Job title (top, bold)
- Company name (line below title)
- Pin icon + city/country (line below company)
- Calendar icon + relative date pill: `Today`, `1 day`, `2 days`, etc.
- **Below**: industry-tag chips wrap across 1–3 lines. Many duplicates per card (e.g. `Travel`, `Travel and Tourism`, `Travel & Tourism`).
- Right side: `Read more →` CTA in pink.

**Date format is RELATIVE only** (`Today` / `1 day` / `N days`). No absolute date shown on the card. Detail page may show absolute timestamp.

**Default sort**: visible result list is sorted newest-first (consistent with `createdAt desc` headless finding).

## No Sort UI surfaced

- I did NOT find a sort dropdown anywhere on the page.
- Sort order is hardcoded; the candidate cannot choose "by salary", "by relevance", or "oldest-first".

## Click behavior — opens detail page in a new tab

- Clicking a result-card body (anywhere except a nested chip) opens the detail page in a **new tab** with `#content` hash anchor.
- Detail-page URL pattern: `/companies/{org_slug}/jobs/{numeric_id}-{slug}#content`.
- The hash anchor is new vs my headless capture which had no `#content` fragment.

## TODO observations not yet captured

- Salary filter UI (slider? input?)
- Salary XHR sequence (4 fires per `1000` typed?)
- Work mode dropdown contents
- Company Type dropdown contents
- Company filter (autocomplete companies?)
- Imagine Top Choice dropdown
- Search bar: tokenization, autocomplete, debouncing
- Empty-state full screenshot (already curl'd headlessly but capture in-browser)
- Job-alerts modal interaction (CTA click → modal → submit with contact@example.com → confirmation state)
- First-paint XHR set (Network panel)
- Pass B detail page (FlixBus tab opened by accident)
- Pass C per-company page
- Pass D mobile breakpoint
