<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Imagine smart-defaults engine
    |--------------------------------------------------------------------------
    |
    | Every default that affects what a candidate sees on first page load lives
    | here. One-line-editable. Per-deployment without touching application code.
    |
    | The companion doc — docs/defaults-rationale.md — is the transparent
    | assumption map. For every value below, that doc records WHY this value,
    | WHERE it came from (data finding / anecdote / convention), WHEN to
    | revisit, WHAT it changes, and HOW to falsify. If you change a value here,
    | update the corresponding rationale block there.
    |
    | Architectural lineage:
    |   - Replaces the "hardcoded profile in a config file" framing in the
    |     plan.md "App build — V1 lock-in" spec.
    |   - Implements design-principles.md §7 (persona-agnostic design): the
    |     defaults serve a generic candidate, NOT a specific persona.
    |   - Future-stateful: in V2, learned per-user weights override these
    |     defaults (defaults become the prior).
    |
    | Consumed by application code via:
    |   config('imagine_defaults.default_filters.languages')
    |   config('imagine_defaults.filter_prominence.language')
    |   config('imagine_defaults.sort_weights.recency')
    |   etc.
    |
    */

    /*
    |--------------------------------------------------------------------------
    | Default filter state on first page load
    |--------------------------------------------------------------------------
    |
    | null  = "no default applied" — the candidate sees ALL values open and
    |         must explicitly pick something (or leave the filter off).
    | array = pre-selected values; the candidate sees results pre-filtered
    |         and must consciously remove the default to see more.
    |
    | Default-on filters narrow the corpus on first paint; default-off filters
    | leave the candidate with the full result set. Use default-on sparingly:
    | every default-on filter is an assumption the candidate must "undo" to
    | see beyond it.
    |
    */

    'default_filters' => [

        // Pre-selected: ['en'] only. Single-language default per
        // v1-design-log.md T07. Anchored in the workshop anecdote: workshop
        // participants reliably speak English; German fluency is aspirational
        // (some study it, fluency is uncommon). Defaulting to ['en','de']
        // would silently include jobs requiring fluent German that the
        // candidate may not realistically be able to do — that's stricter
        // than the candidate's actual capability. Adding 'de' is one click.
        'languages' => ['en'],

        // Country filter is the strongest narrowing axis but candidates
        // self-select; defaulting biases the experience toward our sample.
        'countries' => null,

        'seniority' => null,
        'work_mode' => null,
        'tech_stack' => null,

        // Years-of-experience filter is opt-in. ~80% of corpus has no
        // extractable years signal (per findings.md §15); defaulting to a
        // value would silently exclude all of those records.
        'years_experience' => null,

        'role_category' => null,
        'salary' => null,
        'industry' => null,
        'company' => null,

        // Per #59 brainstorm 2026-05-12 — Imagine-curated topic axes.
        // company_types: 2-bucket on organizations.topics → company_type
        // (86.1% coverage on active corpus); imagine_top_choice_only:
        // single-state toggle for the Imagine editorial curation tag
        // (25.0% coverage on deduplicated active corpus).
        'company_types' => null,
        'imagine_top_choice_only' => false,

        // Per #59 brainstorm 2026-05-12 — sub-toggle inside the salary
        // composite, mirroring Imagine's portal §2.5 affordance. Only
        // 1.3% of active records carry comp_offers_equity=TRUE; filter
        // is opt-in.
        'equity_only' => false,

        // Per #59 brainstorm 2026-05-12 — optional recency hard filter
        // ("posted in last N days"). Snapshot-product caveat applies:
        // posted_at is anchored to the snapshot, NOT live time. UI
        // should render relative to the snapshot date (see T17).
        'posted_after_unix_ts' => null,

    ],

    /*
    |--------------------------------------------------------------------------
    | Filter visibility tier
    |--------------------------------------------------------------------------
    |
    | Drives the search-page UI layout.
    |
    |   primary   : always visible above the fold
    |   secondary : in an expandable "more filters" affordance
    |   tertiary  : in an "advanced" panel further hidden
    |
    | Data-first choice (issue #27): we surface what our derived signals
    | filter best, NOT what Imagine surfaces. Imagine's portal puts
    | location/work-mode/search above the fold; we elevate language and
    | years-experience because those are our differentiators.
    |
    */

    'filter_prominence' => [

        // Primary — biggest narrowing axes the candidate cares about first.
        'language' => 'primary',  // our biggest differentiator vs Imagine
        'country' => 'primary',  // strongest single narrowing axis

        // Secondary — derived signals with sparser coverage; useful but not
        // load-bearing on every search.
        'years_experience' => 'secondary', // demoted from primary per v1-design-log T09 — only ~20% of corpus has signal; filter is candidate-typed, not pre-defaulted
        'role_category' => 'secondary',
        'tech_stack' => 'secondary',

        // Tertiary — Imagine has these too; we keep them but don't lead.
        'seniority' => 'tertiary',
        'work_mode' => 'tertiary',
        'salary' => 'tertiary',
        'industry' => 'tertiary',
        'company' => 'tertiary',

    ],

    /*
    |--------------------------------------------------------------------------
    | Composite ranking weights for the default sort
    |--------------------------------------------------------------------------
    |
    | Higher weight = surfaces higher in the result list. Weights are summed
    | per-record after each component is normalized to [0, 1]; tunable
    | per-deployment without touching application code.
    |
    | The SHAPE here is final; the VALUES are placeholders pending the
    | post-#30 calibration pass. Issue #29 picked the substrate (SQLite FTS5
    | with tokenize='trigram' + composite scorer in PHP — see
    | docs/search-architecture.md), but the actual weight values get
    | calibrated against real corpus output once #30 ships the data. The
    | numbers below are reasonable starting points (recency-leaning) but
    | expect them to move during calibration.
    |
    | Substrate-agnostic note: every component below is computable from
    | per-record fields we already have (createdAt, has_description,
    | dedup_canonical_id, organization metadata, requires_languages,
    | role_category, detected_tech_stack). The composite scorer in PHP is
    | where these get blended; the SQL/FTS5 layers feed it.
    |
    */

    'sort_weights' => [

        // FTS5 BM25 score for the candidate's free-text query, normalized
        // to [0, 1] in PHP via 1 - 1/(1+|raw|) (post-#85 un-inverter).
        // Skipped (treated as 0) when no query was typed.
        // FTS5 column-weights are set separately at query time per
        // docs/search-architecture.md §3 (title 20×, description 1×, org 5×).
        // Calibrated to 3.0 via Phase 6 (issue #85): NDCG@10 on the
        // 10-query calibration set improved from 0.690 (freetext=0.5) to
        // 0.848 (freetext=3.0). The 6× boost reflects that, with the
        // inversion fix in place, FTS BM25 is now a clean signal and
        // deserves to dominate ranking when present.
        'freetext' => 3.0,

        // Newer postings rank higher. Decay is anchored on
        // max(description_last_updated_at) across the loaded corpus, NOT
        // on "now" — V1 is a snapshot product; a "now"-anchored decay
        // would flatten everything once the snapshot is more than a few
        // weeks old. DLU (not created_at) captures both employer edits and
        // Getro pipeline touches; see findings.md §22 (composite scorer
        // calibration) and audit check 6 which confirmed
        // expiresAt/closedAt are 0% populated.
        // The decay WINDOW is no longer hardcoded — it's derived per-request
        // from the corpus age distribution at the percentile configured in
        // `recency_window_percentile` below. This self-heals across future
        // re-crawls without manual recalibration.
        // Calibrated to 0.1 via Phase 6 (issue #85). Recency is meaningful
        // but small — it serves as a tiebreaker among freetext-comparable
        // listings rather than a primary signal. Dropping recency to 0
        // entirely regressed NDCG (0.848 → 0.721 in iter 7), so the small
        // positive weight is load-bearing.
        'recency' => 0.1,

        // Records with non-degenerate description text (per findings.md §11
        // pollution + §9 Bertelsmann-stub patterns) rank higher than
        // content-empty records. Component is roughly:
        //   1.0 if rendered_text length ≥ 500 chars and not flagged polluted
        //   0.0 otherwise
        // TODO[calibrate]: confirm threshold against substrate-side
        // text-length stats.
        'description_quality' => 0.3,

        // Match strength between candidate's preferred role (top_level / leaf)
        // and the listing's role_category (per findings.md §16). Soft signal —
        // role_confidence='low' classifications contribute less than 'high'.
        // TODO[calibrate]: scoring shape (binary top-level match vs leaf-match
        // vs graded-by-confidence) decided post-#30.
        'role_match' => 0.3,

        // Canonical cluster members (per Phase 5 dedup, findings.md §18)
        // rank higher than redundant cluster members. The collapse is
        // already happening via dedup_canonical_id IS NULL filter, but a
        // small bonus reinforces "the canonical IS the one we surface."
        // TODO[calibrate]: small value; may be removable if dedup
        // filter alone suffices.
        'cluster_canonical_bonus' => 0.1,

        // Whether the candidate's languages cover the listing's
        // requires_languages set (subset check, per findings.md §13). Listings
        // requiring fewer foreign languages rank higher for monolingual
        // candidates; bilingual candidates see the full corpus equally.
        // TODO[calibrate]: subset-match formula (binary all-covered vs
        // graded-by-overlap) decided post-#30.
        'language_match' => 0.2,

        // Tech-stack include/exclude signal (per findings.md §17). Match
        // against candidate's stack preferences from the smart-defaults
        // engine. Acts as both a positive (have it) and negative (excluded)
        // component depending on the listing's detected_tech_stack overlap
        // with the candidate's profile.
        // TODO[calibrate]: include vs exclude weighting balance decided
        // post-#30; per design-principles §4 we lean inclusive (don't
        // be stricter than the source).
        'tech_stack_match' => 0.2,

        // Reserved placeholder. Sponsorship signal is not derivable from
        // current corpus fields — would require either an org-tagging pass
        // or partnership data from Imagine. Set to 0 in V1 (no signal); the
        // weight slot exists so future contributions don't reshape the
        // structure.
        // TODO[calibrate]: keep at 0 until a real signal lands.
        'sponsorship_signal' => 0.2,

    ],

    /*
    |--------------------------------------------------------------------------
    | Recency decay window — dynamic, percentile-derived
    |--------------------------------------------------------------------------
    |
    | The scorer's recency component uses an exponential-decay shape:
    |
    |     decay = exp(-(anchor - dlu) / window_seconds)
    |
    | The anchor is corpus-wide max(description_last_updated_at). The
    | window_seconds is NOT a hardcoded constant — it's computed per-request
    | from the active corpus's age distribution:
    |
    |     window_seconds = age_at(percentile_N)
    |
    | where N is the value below. Default: 50 (median-age decay — a job
    | aged at the median gets decay ≈ exp(-1) ≈ 0.37).
    |
    | Why dynamic: V1 is a snapshot product but the snapshot is refreshed
    | periodically (`bin/refresh.sh`). After each refresh the corpus age
    | distribution shifts; a hardcoded seconds value would silently drift.
    | The percentile choice is the candidate-meaningful knob: "how
    | aggressively does freshness decay" expressed as a fraction of the
    | corpus rather than a number of days.
    |
    | TODO[calibrate]: percentile tuned in Phase 6 against the labeled
    | query set (issue #85).
    |
    */

    'recency_window_percentile' => 50,

    /*
    |--------------------------------------------------------------------------
    | Snapshot-staleness honesty (T17)
    |--------------------------------------------------------------------------
    |
    | V1 is a STATIC snapshot product — there is no re-crawl pipeline (see
    | CLAUDE.md "Snapshot-based v1" + v2-candy.md). The header ribbon on the
    | results page tells the candidate the corpus is a point-in-time snapshot
    | and they should confirm availability via the company link (per
    | v1-design-log.md T17, settled 2026-05-08).
    |
    | refresh_window_days: the cadence a future V2 re-crawl pipeline would
    | run at. NULL in V1 (no pipeline → no honest cadence to promise; the
    | V1 ribbon copy deliberately makes no refresh claim). The key exists so
    | the V2 re-crawl work has a calibrated home rather than reshaping config.
    |
    | TODO[calibrate]: set once a V2 re-crawl pipeline lands and its real
    | cadence is measured (v2-candy.md "Infrastructure caveat").
    |
    */

    'snapshot' => [
        'refresh_window_days' => null, // TODO[calibrate] — V2 re-crawl cadence; NULL in V1 (static snapshot)
    ],

];
