# Imagine portal anatomy — UX layer

Hand-curated reference for what `https://jobs.joinimagine.com` actually *does* in a browser, in support of GH issue #26. Sister doc to [findings.md §2 + §2.5](../findings.md) (which captures the API mechanics underneath); this doc is the visual + interaction layer on top.

Two kinds of evidence land here, marked explicitly:

- **Headless** — anything `curl` + `__NEXT_DATA__` mining can establish.
- **Browser** — anything that needed real DOM rendering / clicks / XHR observation. Captured 2026-05-07 via a Claude-in-Chrome MCP session against the live portal.

Snapshot taken: **2026-05-07**.
Build observed: `buildId=Rfa3pZ5ziA_ySaVLGEQml` (rotated since findings.md's `IL_r1Q7BZxuFQLxV8XbEF`).
Board total during session: **46,510 → 46,503 jobs** (drifted by ~7 over the 30-minute session — board reindexes faster than findings.md's stable snapshot suggested).

---

## TL;DR — what changed vs the headless picture

1. **URL state IS bookmark-friendly** — but encoded as **base64-JSON in a single `?filter=` param**. Headless probes failed because we tried `?seniority=senior` directly; the live UI never produces that — it always produces `?filter=eyJzZW5pb3JpdHkiOlsic2VuaW9yIl19` (decodes to `{"seniority":["senior"]}`). Free-text `q` is a separate top-level param. Direct contradiction with the doc's earlier headless-only conclusion.
2. **Sort key is `createdAt` desc, not `id` desc** (findings.md §2 says id; correct claim is createdAt with arbitrary id ordering inside ties).
3. **No Sort UI exists in the portal.** Order is hardcoded — the candidate cannot pick "by salary" or "oldest first".
4. **A previously-undocumented API endpoint** powers the location typeahead: `GET /api/v2/collections/6032/search/locations?max_hits=N&query=X&origin=jobs`. **Returns counts per location** that the UI deliberately doesn't display.
5. **Empty-state UX = inline subscribe-to-alerts card**, no Reset CTA. Heading: "No jobs matching this criteria" / "Be the first to know when new jobs are available". The alert is **filter-aware** ("Get new jobs matching this search in your inbox").
6. **Job-alerts is persistent across sessions.** Returning users (via cookie/email) see "Update job alerts preferences" with a `Current` vs `New` diff before submitting. Confirmed because contact@example.com already has a saved alert from a prior session.
7. **Per-company pages have a structurally different layout** — left sidebar with company metadata (locations, industry, founded year, social links, description), narrower filter bar (drops Industry/Imagine Top Choice/Company Type/Company filters), simpler cards (no logo/industry chips/company name).
8. **Detail pages have NO breadcrumbs, NO related-jobs strip, NO share buttons.** Just title + Apply (top) + body + Apply (bottom centered) + plain "See more open positions at {Company}" link.
9. **Listing items in `__NEXT_DATA__` are camelCase**; the XHR API returns snake_case for the same fields. Consumers of both surfaces must normalize.
10. **Mobile UA returns identical SSR HTML** to desktop; layout differences are pure CSS-driven. (MCP `resize_window` couldn't trigger client-side responsive breakpoints — viewport stays at 1440px regardless of outer window size, so client-side mobile observations deferred.)

---

## 0. Methodology — how to reproduce

Raw fetches stored under `docs/investigation/portal-anatomy/raw/` (committed for snapshot pinning). Live captures performed via Claude-in-Chrome MCP against the production site.

```bash
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
mkdir -p docs/investigation/portal-anatomy/raw && cd docs/investigation/portal-anatomy/raw
curl -sS --compressed -A "$UA" -o jobs_landing.html "https://jobs.joinimagine.com/jobs"
curl -sS --compressed -A "$UA" -o detail_page.html "https://jobs.joinimagine.com/companies/<org_slug>/jobs/<job_id>-<slug>"
curl -sS --compressed -A "$UA" -o company_<slug>.html "https://jobs.joinimagine.com/companies/<slug>"
curl -sS --compressed -A "$UA" -o companies_index.html "https://jobs.joinimagine.com/companies"
```

Extract `__NEXT_DATA__` JSON:

```python
import re, json
html = open('jobs_landing.html', encoding='utf-8').read()
m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.DOTALL)
data = json.loads(m.group(1))
json.dump(data, open('jobs_landing__NEXT_DATA__.json','w'), indent=2, ensure_ascii=False)
```

For browser-time observations: open `https://jobs.joinimagine.com/jobs`, watch DevTools → Network → Fetch/XHR while applying filters. The URL bar updates with `?filter=<base64>` after every filter change.

---

## 1. Default landing (`/jobs`)

### Page shell

The portal lives inside the **Imagine Foundation** marketing site, not on a standalone job-board domain. Top-level structure:

- **Foundation top nav** (non-sticky, scrolls away): Mission, Programs, Stories, Testimonials, Partner with us, Volunteer, Donate, **Apply** (pink CTA on far right)
- **Hero** (large dark map background): heading **"Jobs for Talents without Borders"**, tagline **"English-1st. Relocation-friendly. Curated daily by Imagine."**, total counter **"46,510 Jobs at 98 Companies"**
- **Tab strip**: `Search jobs` (default active) | `Explore companies` | `Join talent network`. Top-right of the tab strip: **"My job alerts"** secondary CTA.
- **Filter bar** (two rows, no sidebar) — see §2
- **Result counter**: "Showing **N** jobs" left-aligned
- **"Powered by Getro"** small caption right-aligned (footer-style)
- **Result list** of cards stacked vertically
- **Site footer** with full Imagine Foundation sitemap (Contact, Socials, For Partners, For Talents, Legal) + "Powered by Getro / A Findem company" subfooter

### Hero copy & taglines

The portal's own positioning matters for the V1 mirror:

- **"Jobs for Talents without Borders"** — strong migration/relocation framing
- **"English-1st"** — explicitly self-aware of [findings.md §13](../findings.md#13-language-distribution-and-geo-language-regimes)'s English-as-default-survival-language pattern
- **"Relocation-friendly"** — visa-sponsorship signal
- **"Curated daily by Imagine"** — implies frequent updates

The board total ("**46,510 Jobs at 98 Companies**") is rendered in the hero. The **filter result count** (`Showing N jobs`) is rendered separately below the filter bar — these are distinct.

### Headless `__NEXT_DATA__` payload

- HTML payload: ~280 KB (gzip-compressed over the wire).
- Server: nginx + `x-powered-by: Getro`. `cache-control: public, max-age=60` — edge cache on the SSR HTML.
- `__NEXT_DATA__` size: ~72 KB. Embeds the full Redux initial state.
- Pre-rendered: **20 jobs in `jobs.found`** + **`jobs.total`** scalar. No additional pages SSR'd.
- Sort: by `createdAt` desc; id-ties exist within single timestamps.
- All 20 SSR'd items use **camelCase** field names (`createdAt`, `searchableLocations`, `compensationAmountMaxCents`, `workMode`, `hasDescription`, `locationDetails`, etc.) — not the snake_case the XHR API returns. Back-port note in §discrepancies.
- Sentry instrumentation is live (`meta name="sentry-trace"` / `meta name="baggage"` tags). Production environment, public_key visible.
- `/` (root) → 302 redirect to `/jobs`.

### Sort UI — confirmed absent

The desktop landing has **no sort dropdown anywhere**. Order is hardcoded `createdAt desc`. Candidate cannot pick "by salary", "by relevance", or "oldest first". This is a real product constraint, not just a default.

---

## 2. Filter interaction states

API mechanics for each filter live in [findings.md §2.5](../findings.md). Below is the UX layer per filter.

### 2.0 Filter bar shape

Two rows of filters above the result list. **No sidebar.** Both rows are always visible on desktop.

**Row 1** (primary, lefts to right):
- Search input (placeholder: `Job title, company or keyword`)
- Work-mode dropdown (default visible label: `On-site & Remote`)
- Location dropdown (placeholder: `Location`)

**Row 2** (secondary):
- `Seniority ⌄`
- `Salary ⌄`
- `Industry ⌄`
- `Imagine Top Choice ⌄`
- `Company Type ⌄`
- `Company ⌄`
- Pink **`Create job alert`** CTA on far right

### 2.1 URL state — base64-JSON encoding

**Major correction to the doc's earlier headless conclusion.** Filter state is encoded as base64-JSON in a single `?filter=` query param:

```
URL:    https://jobs.joinimagine.com/jobs?filter=eyJzZWFyY2hhYmxlX2xvY2F0aW9ucyI6WyJCZXJsaW4sIEdlcm1hbnkiXX0%3D
                                              ↓ base64 decode
Payload: {"searchable_locations":["Berlin, Germany"]}
```

Multi-value combinations:

```
?filter=<base64({"searchable_locations":["Berlin, Germany","Germany"],"seniority":["senior"]})>
```

Properties of this scheme:
- **Single param, opaque to users but stable** — bookmarkable, shareable.
- **No debouncing observed** in URL update — every chip click rewrites it (consistent with findings.md §2.5's no-debouncing observation on the live frontend's XHR firing).
- **Free-text search uses a SEPARATE `?q=...` top-level param**, not nested into `filter=`. So a search+filter combination becomes `?q=developer&filter=<base64>`.
- **The headless probes earlier in this doc failed** because we tried plain forms like `?seniority=senior` and `?seniority[]=senior` — the live UI never produces those. Direct cold-load of `?filter=<base64>` would work; we just didn't know that's the shape.

### 2.2 Location filter (Row 1)

UX pattern:
- Click opens a "Type to search" input + a default suggestion list.
- **Empty-state suggestions** (cold dropdown) = continents + top countries: `Europe`, `Germany`, `North America`, `United States`, `Asia`. NOT cities.
- Typing fires the **`/api/v2/collections/6032/search/locations`** endpoint (see §10 for full shape). Server-side typeahead, not client-side filter.
- Typeahead is **global**, not Europe-only — typing "Berl" surfaces `Berlin, PA, USA` and `Berlin, MD, USA` alongside `Berlin, Germany`.
- **Sub-city granularity** exists (`Lichtenberg, Berlin, Germany`, `Tempelhof, Berlin, Germany`).
- **No counts in the UI** even though the underlying API returns counts (see §10) — UX gap worth flagging.
- **Multi-select** via clicking multiple suggestions; selected values appear as inline chips inside the dropdown control (`Berlin, Germany ×` `Germany ×`).
- Selecting `Berlin, Germany` (alone): result count 46,455 → **1,243 jobs**.
- Adding `Germany` alongside: count → **13,843 jobs** (OR semantics — union of Berlin and all-Germany).
- One real geocoder oddity surfaced: `3, Berlin, MD, USA` — appears as a real location entry with count 26 (same count as `Berlin, MD, USA`); looks like a duplicate location entry rather than a numbering artifact.

### 2.3 Seniority filter (Row 2)

- Cold open shows "Type to search" + 1 default option (`Internship` in the empty-bar context observed).
- Typing reveals the matching enum-label set. **User-facing labels** (not the API enum codes themselves):
  - `internship` → `Internship`
  - `mid_senior` → `Mid-Senior Level`
  - `senior` → `Senior`
  - (other enums — `entry_level`, `associate`, `director`, `vice_president`, `cxo` — surface with appropriate typing)
- **Filter-chip count badge**: when a value is selected, the chip turns into `Seniority [1]` with a small red 1-badge.

### 2.4 Industry filter (Row 2)

- Cold open shows **only 1 top suggestion** (e.g. `Transportation` for the Berlin+Senior context).
- Typing `S` reveals **fuzzy substring matching**: `Transportation`, `Commerce and Shopping`, `Logistics`, `Administrative Services`, `Consumer Goods`, `Logistics and Supply Chain`, `Shipping`, `Freight and Package Transportation`, `Law Govt And Politics`, `Business And Industrial`, etc.
- "S" matches Tran**S**portation, Commerce and **S**hopping, Bu**s**iness — so substring, not prefix.
- Industry tags are **not deduplicated** in source data — cards routinely show variants like `Travel`, `Travel and Tourism`, `Travel & Tourism` simultaneously (FlixBus card observed). This is a data-side issue, not a UI issue.

### 2.5 Salary filter (Row 2)

Composite UI exposing all five sub-fields from [findings.md §2.5](../findings.md):

- `Minimum amount` numeric input (placeholder `0`)
- Currency dropdown (default `USD`)
- Period dropdown (default `Per year`)
- Slider (pink dot at far left = 0)
- `☐ Only jobs offering equity` checkbox

Confirms findings.md's claim that any salary input fires all five together as a composite.

### 2.6 Free-text search

- Search input has an inline **`×` clear button** (`data-testid="search-clear"`) when populated.
- **No autocomplete suggestions observed** — pure text input.
- **No debouncing observable** at the URL level (URL is rewritten as the user types, but the keypress→URL update timing wasn't precisely measured).
- Typing `developer`: total → **9,181 jobs** (close to findings.md §6's 9,433; board has shrunk).
- Top results include cross-org-tag matches (HelloFresh "React Native Developer, Growth" tops the list despite HelloFresh not being software-first — confirms findings.md §6's org-tag matching pollution).

### 2.7 Applied-filter chip strip — asymmetric

A horizontal strip below the filter bar shows applied filters as **removable chips** (e.g. `Senior ×`) plus a **`Clear all`** link.

**Asymmetry**: only Row-2 filters (Seniority/Salary/Industry/etc.) populate this strip. Row-1 filters (Location/Work mode/Search) display their selected values **inside their own dropdown control**, not in the strip. This split affordance is a real UX inconsistency worth noting if we mirror it.

### 2.8 Imagine Top Choice (Row 2)

- Cold open shows just **one option**: `Imagine Top Choice` (the value itself).
- Effectively a **boolean toggle** — there's no list of values to pick from, just on/off via clicking the single option.
- Maps to the API filter `organization.topics → imagine_top_choice` (findings.md §2.5).

### 2.9 Company Type (Row 2)

- Cold open shows two options: `Corporate` and `Start & Scale-Ups`.
- Two values total; matches findings.md §2.5's listing of `organization.topics → company_type` known values.

### 2.10 Company (Row 2)

- Click opens a `Type to search` input + alphabetical scrollable list of all 98 distinct organizations in the network.
- List starts: `Accenture` · `Adidas` · `Adjust` · `Agile Robots` · `Airbus` · `ALDI Nord` · `Allianz` · `AMBOSS` · `AUTO1 Group` · `Autodesk` · …
- Behaves like a typeahead: substring match while typing.
- This filter's values match the `organization.slug` distinct list (98 orgs in `companies.total` per findings.md §10).

### 2.11 Work Mode (Row 1) — IMPORTANT contradiction with findings.md §5

The default chip label `On-site & Remote` and the dropdown contents reveal that **the portal collapses the three API enum values (`on_site`, `remote`, `hybrid`) into TWO user-facing buckets**:

- **`On-site`** — subtext: *"On-Site and hybrid"* (so this bucket = `on_site` ∪ `hybrid`)
- **`Remote`** — subtext: *"May include hybrid"* (so this bucket = `remote` ∪ some `hybrid`)

There is **no explicit `Hybrid` filter option in the UI.** Hybrid jobs surface in BOTH buckets — the portal makes a deliberate UX choice not to expose hybrid as a third axis.

Implications:
- `Hybrid` is functionally **redundant under this UI** — a user can't pick "hybrid only".
- The default label `On-site & Remote` indicates **both buckets active = all three enum values returned** (so the default is "everything", not a filter).
- If we mirror this in V1 we'd need to decide: collapse same way (simpler UX, follows Imagine), or expose three independent options (more honest to the data, more cognitive load).
- Findings.md §5 lists three enum values from API spec; that's correct at the data level. The UI overlay is a separate fact worth back-porting.

---

## 3. Multi-filter combinations

API semantics: AND across keys, OR within array (findings.md §2.5). Confirmed at the UI level:
- `searchable_locations: ["Berlin, Germany"]` AND `seniority: ["senior"]`: total drops to **239 jobs**.
- `searchable_locations: ["Berlin, Germany", "Germany"]` (OR within key): total **13,843** = union of Berlin (1,243) and Germany-overall (~13,677 per findings.md §2.5), with implicit dedup of the ~50 dual-tagged jobs.

Order of chips in the strip: appears to be **insertion order** (first-applied first). `Clear all` removes everything in one click.

URL after combo: `?filter=eyJzZWFyY2hhYmxlX2xvY2F0aW9ucyI6WyJCZXJsaW4sIEdlcm1hbnkiXSwic2VuaW9yaXR5IjpbInNlbmlvciJdfQ==` — single base64 blob with all keys in one JSON object.

---

## 4. Empty results state

Triggered via `?q=PLEASE_NO_RESULTS_xyz12345` (unfindable nonsense token).

The body collapses to a single centered card:

```
                    No jobs matching this criteria

    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    │                                                          │
    │         Be the first to know when new jobs are available │
    │       Get new jobs matching this search in your inbox.   │
    │                                                          │
    │       [ Your email                  ] [ Get alerts ]     │
    │                                                          │
    ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

Specifics:
- Heading: **"No jobs matching this criteria"** (verbatim).
- Card heading: **"Be the first to know when new jobs are available"**.
- Card subtext: **"Get new jobs matching this search in your inbox."** — alert is **filter-aware** (auto-binds to the failing search criteria).
- Email input + pink `Get alerts` CTA. Card has a pink top-border accent.
- **No "Reset filters" or "Try a broader search" CTA.** Empty state pushes only subscription, not recovery.
- Filter bar stays visible at the top so the candidate can edit filters in place.

This matches the headless capture exactly (`data-testid="subscribe-to-jobalerts-card"`).

---

## 5. Detail page anatomy

URL pattern: `/companies/{org_slug}/jobs/{numeric_id}-{slug}` (from clicking a card body, the URL also has `#content` hash anchor — `/companies/flixbus-2/jobs/77706099-head-of-pricing-revenue-management-m-f-d#content`). Next.js dynamic route: `/companies/[companySlug]/jobs/[jobSlug]`.

### Click-to-detail behavior

Clicking a result-card body opens the detail page **in a new tab** (likely `target="_blank"` or middle-click default). The original search tab's filter state is preserved.

### Top-of-page

- Imagine Foundation header (same as listing — non-sticky)
- Whitespace
- Centered card with:
  - **Job title** (bold, large, top-left of card)
  - **Pink `Apply now` CTA**, top-right of card
  - **Company badge** below title: small org logo + company name
  - **Location**: "Berlin, Germany" (one-line)
  - **"Posted on May 7, 2026"** — **ABSOLUTE date format** on detail page (vs. relative "Today"/"1 day" on cards). New finding.

### Body

- Description renders as rich HTML (h2/h3, ul/li, p, strong). First H2 is typically the title repeated.
- Includes structured fields some recruiters add: `City: Berlin`, `Department: Pricing & Yield Management`, `Recruiter: Julian Rietig`, with inline "Apply for Job" / "Share Job" links. These are recruiter-authored content inside the description HTML, NOT separate API fields — they vary by template.

### Bottom

- Centered **second `Apply now`** CTA (pink, large, mid-card)
- Plain text link below: **"See more open positions at FlixBus"**
- That's it — **NO related-jobs cards**, **NO share buttons** (no Twitter/LinkedIn/copy-link icons), **NO breadcrumbs**, **NO jobFunctions / industryTags rendered visually** (they exist in `__NEXT_DATA__` but not on screen).

### Footer

Standard Imagine Foundation footer with two layers:
- **"Powered by Getro / A Findem company"** subfooter — confirms Getro's parent (Findem). New small finding.
- Imagine Foundation full footer (Contact / Socials / For Partners / For Talents / Legal columns), with `<email redacted>`, social links (LinkedIn / Instagram / YouTube / Newsletter), tagline "Imagine Foundation e.V. Made with 🩶 in Berlin".

---

## 6. Per-company page anatomy

URL pattern: `/companies/{org_slug}` (Next.js: `/companies/[companySlug]`). Confirmed via `/companies/airbus`.

### Structural difference from `/jobs`

This is **not** a filtered version of `/jobs`. It has a different page template entirely:

- Same Imagine Foundation hero + tab strip up top (the "Explore companies" tab is auto-active).
- Below that, a **two-column layout**:
  - **LEFT SIDEBAR** — company metadata
  - **RIGHT MAIN AREA** — filter bar + result list

### Left sidebar contents (Airbus example)

- Large square org logo (~140 px)
- Company name in large bold ("Airbus")
- Website link below (`airbus.com`)
- **`LOCATIONS:`** comma-separated list of every city the company posts in (Madrid Spain · Bengaluru Karnataka India · Herndon VA USA · Beijing China · Miami FL USA · Wichita KS USA · Hamburg Germany · …). Verbose; a candidate can scan it for cities they're interested in.
- **`INDUSTRY:`** deduplicated industry tag list (`Aviation & Aerospace · Space`) — note: deduplicated unlike result-card chips.
- **`FOUNDED IN:`** year (`2014` for Airbus — note: Airbus was actually founded 1970; the value here is likely the partner's onboarding date in Imagine's network, not the actual founding year. Worth flagging.).
- **Social icons row**: LinkedIn, Crunchbase (cb), Twitter, Facebook, Instagram.
- **Description paragraph** (free-form text).

### Right main area

- **Reduced filter bar**:
  - Row 1: Search-by-title-or-keyword (note: placeholder is `Search by title or keyword`, NOT `Job title, company or keyword` — "company" omitted because we're scoped to one) + `On-site & Remote` + `Location`
  - Row 2: only **`Seniority`** + **`Salary`** + **`Create job alert`** CTA
  - **Drops 4 filters from the landing**: `Industry`, `Imagine Top Choice`, `Company Type`, `Company`. All redundant on a per-company view (industry shown in sidebar; the others apply at the company level).
- "Showing **1,997** jobs" counter (Airbus has 1,997 jobs at session time)
- **Simpler card layout** for each job:
  - **No logo** (company logo already in sidebar)
  - **No company name** (you're scoped to one company)
  - **No industry chips** (also already in sidebar)
  - Just: title + city/country + relative date + `Read more →`
- This is a meaningfully cleaner card than the global card.

### `__NEXT_DATA__` on per-company pages

Empty/skeleton: `companyDetails: {id: null, jobs: []}`, `companies` and `allCompanies` empty. Page hydrates entirely via XHR after first paint — none of the company info is in the SSR HTML. The right-side filter bar and result list also hydrate on demand.

### 170-job cap question

The issue body asks about a "170-job cap behavior we saw" on company pages. Airbus has **1,997 jobs visible** in the result counter, which obviously exceeds 170. Whether the *visible result list* paginates / load-mores past 170 wasn't tested. Likely a "Load more" button kicks in past page 1; not blocking for V1.

---

## 7. Job alerts modal flow

Two entry points exist:
- **Inline empty-state subscribe card** (§4) — single email field + `Get alerts` CTA
- **`Create job alert` CTA** in the filter bar (and on per-company pages) — opens a modal

### "Create job alert" modal flow (returning user)

When a returning user (cookie/email-tracked from a prior session) clicks `Create job alert`, the modal title is **"Update job alerts preferences"** and the body shows a `Current` vs `New` diff:

```
┌─ Update job alerts preferences ─────────────────────────────────── × ┐
│                                                                      │
│ Do you want to update your job alerts preferences?                   │
│                                                                      │
│ Current: web developer, full-stack developer, laravel developer ·    │
│          Software Engineering · Germany · France · Imagine Top       │
│          Choice · Corporate · Start & Scale-Ups                      │
│                                                                      │
│ New:     PLEASE_NO_RESULTS_xyz12345                                  │
│                                                                      │
│ Create another alert                                                 │
│                                                                      │
│ ────────────────────────────────────                                 │
│                                                  [Cancel] [Update job alerts] │
└──────────────────────────────────────────────────────────────────────┘
```

Substantive findings from this view:
- **Job alerts are persistent across sessions**, keyed off email (and probably a cookie token).
- **Search-text field supports comma-separated multi-token input** (`web developer, full-stack developer, laravel developer` — three distinct queries in one alert). Not visible from an empty input field; only surfaces in the diff view.
- Three actions surfaced: `Cancel` / `Create another alert` link / `Update job alerts` (overwrite).
- Per-user state was visible on this account; first-time-visitor flow not captured (would surface a different modal: form fields rather than diff view).

**Risk noted in this session**: clicking `Update job alerts` on the modal-with-diff overwrites the user's existing alert with the new criteria. We were running with garbage criteria (`PLEASE_NO_RESULTS_xyz12345`) for testing the empty-state — submitting would have destroyed a real saved alert. We `Cancel`'d.

### Form & XHR shape

The submit XHR was not captured (we cancelled). Inferable from `__NEXT_DATA__.jobAlert` shape: `{create, update, unsubscribe, jobAlert}` — implies the create/update/unsubscribe endpoints exist server-side. The `Create another alert` link likely keeps the existing alert and adds a second one.

---

## 8. Mobile layout

**MCP tooling gap**: the Claude-in-Chrome `resize_window` tool changes outer browser-window dimensions but not the inner viewport — Chrome scales content to fit instead of triggering responsive CSS. So `window.innerWidth` stays at 1440px regardless of the resize, and media queries don't fire. **Proper mobile-breakpoint testing requires Chrome DevTools device emulation** (Cmd+Shift+M) which is not exposed via this MCP.

What we DO know (from headless §0):
- Mobile UA returns **byte-identical SSR HTML** (same size, same `__NEXT_DATA__`, only sentry-trace differs). No mobile-specific server variant.
- Whatever mobile differences exist are **entirely client-side CSS-driven** (Next.js + styled-components per the `class="sc-..."` patterns in the HTML).

**Browser-only TODO** (deferred — needs a separate session with DevTools device emulation):
- [ ] Mobile `/jobs` at ~375 px wide — how the filter bar collapses (drawer? bottom sheet? hidden behind a toggle?). Two rows of filters can't fit at 375px.
- [ ] Mobile detail page — does the `Apply now` CTA become sticky/pinned at the bottom?
- [ ] Mobile filter open — does it take over the viewport?
- [ ] Mobile breakpoint values — at what widths does layout reflow?

---

## 9. `__NEXT_DATA__` redux state map

The Redux initial state shipped at SSR. All paths relative to `props.pageProps.initialState.*`.

| Branch | Populated on SSR? | Notes |
| --- | --- | --- |
| `advancedDesign` | `{initialized: false, isScriptLoaded: false}` only | Theming. Hydrates client-side. |
| `allCompanies` | `{list: [], error: false, initialized: false}` | Hydrates via XHR. |
| `companyDetails` | `{id: null, jobs: []}` (even on `/companies/{slug}`) | Hydrated from XHR after page load. |
| `loading` | scalar | Top-level loading flag. |
| `api` | `{}` | Unused at SSR. |
| `companies` | `{found: [], total: 0, ...}` on `/jobs`; populated on `/companies` (12 of 98 distinct orgs) | Companies index pre-renders 12 of 98. |
| `jobs` | **`{found: [20 items], total: 46888, currentJob: null, ...}` on `/jobs`**; **`{currentJob: {...full job}}` on detail page**; empty otherwise | The load-bearing branch on `/jobs` and detail pages. |
| `layout` | `{}` | Empty SSR. |
| `router` | `{location: {pathname: "", search: "", hash: "", href: ""}}` | Empty at SSR. |
| `locationSuggestions` | `{term: "", suggestions: [], initialized: false, loading: false}` | City typeahead state. Hydrates from `/search/locations` XHR (see §10). |
| `page` | `{referrer: null, internalNav: false, history: []}` | Navigation history. Empty at SSR. |
| `customFilters` | `{filters: [], initialized: false}` | Imagine-specific custom filter config. Hydrates client-side. |
| `jobFunctions` | `null` on `/jobs` | TODO confirm where this populates. |
| `allJobFunctions` | `null` on `/jobs` | TODO confirm where this populates. |
| `jobAlert` | `{create, update, unsubscribe, jobAlert: {}}` | Form/submission state for the alerts modal. Form fields populate per-user (not in SSR). |
| `jobApplication` | `{done: {}, error: null, errorStatus: null}` | Per-job apply-tracking state (likely client-only telemetry). |
| `talentNetworkOnboarding` | `{error: false, talentOnboarding: null}` | Talent-network signup flow. Out of scope. |
| `filters` | `{industryTags: {data: [], error: false}, headCount: {...}, stage: {...}, loading: false, loaded: false}` | Hydrates from XHR — visible facet lists for industry / headcount / stage. |
| `network` | `{loading, loaded, allCompanies, scripts, hero: {loading, error, counts: {jobsCount, companiesCount}}}` | Network metadata (the foundation behind the board). Hydrates from `/networks/6032`-style XHR. |
| `companyOnboarding` | not investigated | Probably the company-side admin flow. Out of scope. |

### What we'd actually consume for the V1 mirror

- `jobs.found` (listing)
- `jobs.total` (counter)
- `jobs.currentJob` (detail)
- That's it. Everything else is either Imagine-specific (subscriptions, onboarding) or hydrates from API XHRs we already understand.

### Field-name mismatch (back-port)

`__NEXT_DATA__` listing items use **camelCase**: `createdAt`, `searchableLocations`, `compensationAmountMaxCents`, `workMode`, `hasDescription`, `locationDetails`, `compensationOffersEquity`, `compensationCurrency`, `compensationPeriod`, `compensationAmountMinCents`.

The XHR API returns the same items in **snake_case**: `created_at`, `searchable_locations`, etc. (per findings.md §3).

Any code consuming both surfaces needs to normalize.

---

## 10. Network behavior on first paint + filter-time XHRs

### Script bundles loaded by `/jobs` (first paint, in load order)

1. `polyfills-42372ed130431b0a.js` (nomodule)
2. `jquery 3.6.0` (loaded from googleapis CDN — surprising but real)
3. `webpack-1584dc8faf9ca010.js`
4. `framework-621660089e535ab2.js`
5. `main-9ebefeec1188e5ba.js`
6. `pages/_app-b0e4b6de4091d190.js`
7. ~12 anonymous chunk files (`a86620fd-...js`, `07c2d338-...js`, plus numbered `0-`, `230-`, `992-`, `637-`, `128-`, `402-`, `795-`, `945-`, `435-`, `413-...js`)
8. `pages/jobs-0a1530bc35119311.js` (the page-specific bundle)
9. `_buildManifest.js`
10. `_ssgManifest.js`

All chunks served from `https://cdn.getro.com/assets/_next/static/...`. Asset prefix is the Getro CDN, not the imagine domain. **buildId = `Rfa3pZ5ziA_ySaVLGEQml`** (every chunk URL is namespaced under that build).

### Other fingerprints

- Sentry instrumentation (production, public_key visible).
- Segment.io analytics (`window.analytics` factory in inline `<script>`).
- HTML edge-cached at 60s (`cache-control` header).

### XHR endpoints observed during filter interactions

Three endpoints fired across a session of filter clicks + search input:

#### A — Listing search (already known)

```
POST https://api.getro.com/api/v2/collections/6032/search/jobs
```

Documented in [findings.md §2 + §2.5](../findings.md). Body shape: `{hitsPerPage, page, filters, query}`. Fires on every filter change.

#### B — Location typeahead (NEW — undocumented in findings.md)

```
GET https://api.getro.com/api/v2/collections/6032/search/locations?max_hits=6&query=Germany&origin=jobs
```

Powers the location filter typeahead. **Returns counts per location** that the UI deliberately doesn't display:

```json
{
  "results": {
    "locations": [
      {"value": "Berlin, Germany", "count": 1243},
      {"value": "Berlin, PA, USA", "count": 44},
      {"value": "3, Berlin, MD, USA", "count": 26},
      {"value": "Berlin, MD, USA", "count": 26},
      {"value": "Lichtenberg, Berlin, Germany", "count": 7},
      {"value": "Tempelhof, Berlin, Germany", "count": 7}
    ]
  }
}
```

Implications:
- Confirms findings.md §14's speculation that city counts are pre-computed — they ARE, just not surfaced.
- Means a counts-aware filter UX (e.g. "Berlin, Germany — 1,243 jobs") in our V1 mirror is a **trivial UX win** with zero additional server work.
- The endpoint accepts an `origin` parameter (`origin=jobs` here) — possibly different on `/companies` page contexts.

#### C — Telemetry (likely)

```
POST https://an-api.getro.com/v1/t
```

Likely Getro's analytics endpoint. Not investigated — out of scope for the V1 mirror.

---

## Discrepancies queued for back-port to findings.md / data-fields.md

These surfaced during the headless + browser passes and need to be reflected back to canonical docs.

1. **Sort key.** findings.md §2 says "by `id` descending"; correct claim is "by `createdAt` descending; id-order within `createdAt` ties is arbitrary." `id`-monotonic descent is a side-effect of sequential ids, not the actual sort key.
2. **`buildId` rotated** from `IL_r1Q7BZxuFQLxV8XbEF` to `Rfa3pZ5ziA_ySaVLGEQml`. Not load-bearing, but worth refreshing.
3. **Sitemap shrunk** from 12 children (10 job shards) to 11 children (9 job shards) — `sitemap_jobs10.xml` retired. Tracks with the board total dropping ~340 jobs since findings.md was written.
4. **`postedAt` and `descriptionLastUpdatedAt`** are **ISO-8601 strings** in `__NEXT_DATA__` (e.g. `"2026-05-07T12:24:44.146Z"`), not unix ints. data-fields.md says `int (unix ts)`. The XHR API likely still returns ints — needs DevTools confirmation, but the SSR shape contradicts the field-type claim.
5. **Listing items in `__NEXT_DATA__` are camelCase**, not snake_case. data-fields.md describes listing fields in snake_case (correct for the XHR API). Worth a one-liner note in data-fields.md "Common pitfalls" that SSR'd state uses camelCase.
6. **Some redux branches** (`network`, `customFilters`, `companyDetails`, `jobFunctions`, etc.) are uninitialized at SSR and hydrate via XHR — not a contradiction; just material for a "Portal SSR vs XHR boundary" subsection in findings.md.
7. **URL state IS bookmark-friendly** — encoded as base64-JSON in a single `?filter=` param. The doc's earlier headless-only conclusion ("URL state is mostly client-only") was wrong; it was based on probing the wrong URL shapes. Findings.md §2 doesn't say either way — adding a positive claim is the right move.
8. **`/api/v2/collections/6032/search/locations`** is a previously-undocumented endpoint. Powers the city typeahead. **Returns counts per location** (the UI hides them). Should be added to findings.md §2.5 alongside the search/jobs endpoint.
9. **Sort UI absence** — findings.md doesn't claim a sort UI exists, but it's worth stating positively: Imagine's portal does NOT expose a sort selector; order is hardcoded.
10. **Detail page has no breadcrumbs / share / related-jobs** — cosmetic UX observations not worth adding to findings.md but worth keeping in this anatomy doc (§5).
11. **Per-company page is a different template**, not just a filtered `/jobs`. Drops Industry/Imagine Top Choice/Company Type/Company filters. Cards lose logo/industry-chips/company-name.
12. **Job-alerts persist across sessions** keyed by email (and presumably a cookie). Returning users see "Update preferences" with a Current vs New diff before submit. Not in findings.md.
13. **Hero counter reads ~340 jobs higher than `jobs.total`** — 46,510 vs 46,503 in same session. Likely the hero counter is cached separately or read from a different (slower-updating) endpoint. Cosmetic; not worth back-porting unless we use both numbers.
14. **Footer**: "Powered by Getro / A Findem company" — Getro is owned by Findem. Trivia worth knowing for context.

---

## Status

- [x] Headless capture
- [x] Doc skeleton
- [x] Browser captures (desktop) — Pass A (filter UX), Pass B (detail), Pass C (per-company), Pass E (network)
- [ ] Browser captures (mobile) — deferred; needs DevTools device emulation outside this MCP
- [ ] Findings.md back-port — next increment

Cross-references:

- API anatomy underneath this UX layer: [findings.md §2 + §2.5](../findings.md)
- Field schema: [reference/data-fields.md](../reference/data-fields.md)
- V1 build spec this informs: [plan.md "App build — V1 lock-in"](../plan.md#app-build--v1-lock-in-post-phase-5-design-conversation-2026-05-07)
- V2 candy held in reserve: [v2-candy.md](../v2-candy.md)

Live capture session notes (chronological): [portal-anatomy/img/notes-pass-A.md](portal-anatomy/img/notes-pass-A.md). Raw HTML + `__NEXT_DATA__` JSON snapshots: [portal-anatomy/raw/](portal-anatomy/raw/).
