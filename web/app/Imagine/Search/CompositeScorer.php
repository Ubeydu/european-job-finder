<?php

namespace App\Imagine\Search;

/**
 * Composite scorer per docs/search-architecture.md §5 and the explainer
 * mode payload per §6.
 *
 * The scorer is a pure function over (rows, FilterState, weights, anchor):
 * given the QueryBuilder's row payload (each row has all `listings.*` +
 * selected `organizations.*` columns + optional `fts_score`), it annotates
 * each row with:
 *
 *   - score: float          The final weighted-sum score (higher = better).
 *   - score_breakdown: array<string, {weighted, raw, note}>
 *                           Per-component contributions, used by the
 *                           explainer-mode UI to render "why this rank?"
 *
 * Eight components, each normalized to [0, 1]:
 *
 *   1. freetext              — SQLite FTS5 BM25 (negative; more-negative is
 *                              stronger match). Normalized via
 *                              1 - 1/(1+|raw|) so |bm25|=0 → 0 (no match)
 *                              and stronger matches asymptote to 1. Skipped
 *                              (omitted from breakdown) when no query was
 *                              typed.
 *   2. recency               — exp(-(anchor - row.description_last_updated_at) / window).
 *                              Anchor = max(description_last_updated_at)
 *                              across the loaded corpus (NOT "now"; V1 is
 *                              a snapshot product per defaults-rationale.md
 *                              `recency` block). DLU captures both employer
 *                              edits and Getro pipeline touches — a fresher
 *                              signal than `created_at` for evergreen
 *                              listings. Falls back to `created_at` only if
 *                              DLU is missing (synthetic test rows).
 *   3. description_quality   — 1.0 if length(description_text) >= 500;
 *                              else 0.0. Polluted rows are excluded by
 *                              QueryBuilder's baseline, so this collapses
 *                              to a length-only check at scoring time
 *                              (catches the 39 zero-text-but-not-polluted
 *                              records from data_claims_audit check 7).
 *   4. cluster_canonical_bonus — 1.0 if is_canonical (always true today
 *                              since Layer 1 filters non-canonicals; kept
 *                              as a slot per search-architecture §5).
 *   5. role_match            — Locked Q1 (#59): when no role filter is
 *                              set, returns 1.0 for ALL rows (matches
 *                              design-principles §4). When a role filter
 *                              IS set, Layer 1 already filtered to
 *                              matching rows — so we GRADE BY CONFIDENCE
 *                              within the surviving set:
 *                                role_confidence='high' → 1.0
 *                                role_confidence='low'  → 0.6
 *                                NULL                   → 0.3
 *                              (per findings.md §16 — heuristic-tagged
 *                              roles rank above LLM-tagged).
 *   6. language_match        — Layer 1's set-subset filter already does
 *                              the work. V1 returns 1.0 for all surviving
 *                              rows; a graded "fewer requirements = easier"
 *                              variant is V2 candy (see search-architecture
 *                              §7 V2 candidates).
 *   7. tech_stack_match      — Same as language_match: Layer 1 already
 *                              filters. V1 returns 1.0 uniformly.
 *   8. sponsorship_signal    — Phase 9 T19 axis. Empty-state-graceful per
 *                              decision C: NULL gets a neutral 0.5; values
 *                              map sponsoring=1.0 / none_stated=0.5 /
 *                              no_sponsorship=0.0.
 *
 * Weights live in config('imagine_defaults.sort_weights') — see
 * defaults-rationale.md for per-weight reasoning. Per decision D-3, V1
 * ships with placeholder values; empirical calibration is a post-#30
 * follow-up issue.
 */
final class CompositeScorer
{
    /**
     * Tier-1 bonus added to the freetext component's normalized output
     * when a row matched via the unicode61 (word-bounded) index rather
     * than via trigram substring-bridging. Chosen well above the bounded
     * range of every other weighted component so strict tier ordering
     * falls out of usort-by-composite-score. See #116 / findings.md §22.7.
     */
    private const TIER_1_BONUS = 1000.0;

    /** @var array<string, float> */
    private array $weights;

    /**
     * @param  array<string, float>  $weights  Keyed by component name. Missing keys default to 0.
     * @param  int  $recencyAnchorUnixTs  Corpus-wide max(created_at). Used by `recency` component.
     * @param  int  $recencyWindowSeconds  Time constant for the exponential decay. Default 30 days.
     */
    public function __construct(
        array $weights,
        private readonly int $recencyAnchorUnixTs,
        private readonly int $recencyWindowSeconds = 30 * 86_400,
    ) {
        $this->weights = $weights;
    }

    /**
     * Build a scorer with weights from Laravel config + a corpus-wide
     * recency anchor and window that the caller has already computed.
     * Both are derived from the active corpus's
     * description_last_updated_at distribution — see
     * SearchService::computeRecencyParams() for the canonical computation.
     */
    public static function fromConfig(int $recencyAnchorUnixTs, int $recencyWindowSeconds): self
    {
        $weights = config('imagine_defaults.sort_weights', []);

        return new self(
            weights: is_array($weights) ? $weights : [],
            recencyAnchorUnixTs: $recencyAnchorUnixTs,
            recencyWindowSeconds: $recencyWindowSeconds,
        );
    }

    /**
     * Annotate each row with score + score_breakdown. Returns a NEW array
     * (rows themselves are not mutated when arrays; behaves immutably).
     *
     * @param  list<array<string, mixed>>  $rows  Output from QueryBuilder::buildSelect().
     * @return list<array<string, mixed>> Same rows + 'score' (float) + 'score_breakdown' (array).
     */
    public function score(array $rows, FilterState $state): array
    {
        $out = [];
        foreach ($rows as $row) {
            $scored = $this->scoreRow($row, $state);
            $out[] = $scored;
        }

        return $out;
    }

    /**
     * Score a single row. Internal worker; exposed mainly for testing.
     *
     * @param  array<string, mixed>  $row
     * @return array<string, mixed> Row + 'score' + 'score_breakdown'.
     */
    public function scoreRow(array $row, FilterState $state): array
    {
        $breakdown = [];
        $total = 0.0;

        // Components are computed independently. Order is the order they
        // appear in score_breakdown — kept stable for UI rendering.
        $components = [
            'freetext' => $this->componentFreetext($row, $state),
            'recency' => $this->componentRecency($row),
            'description_quality' => $this->componentDescriptionQuality($row),
            'cluster_canonical_bonus' => $this->componentClusterCanonical($row),
            'role_match' => $this->componentRoleMatch($row, $state),
            'language_match' => $this->componentLanguageMatch(),
            'tech_stack_match' => $this->componentTechStackMatch($row, $state),
            'sponsorship_signal' => $this->componentSponsorship($row),
        ];

        foreach ($components as $name => $entry) {
            if ($entry === null) {
                continue;  // skipped (e.g., freetext when no query)
            }
            $weight = (float) ($this->weights[$name] ?? 0.0);
            $raw = $entry['raw'];
            $weighted = $weight * $raw;
            $breakdown[$name] = [
                'weighted' => $weighted,
                'raw' => $raw,
                'note' => $entry['note'],
            ];
            $total += $weighted;
        }

        $row['score'] = $total;
        $row['score_breakdown'] = $breakdown;

        return $row;
    }

    /**
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}|null
     */
    private function componentFreetext(array $row, FilterState $state): ?array
    {
        $hasQuery = $state->query !== null && trim($state->query) !== '';
        if (! $hasQuery) {
            return null;
        }
        // FTS5 BM25 in SQLite returns negative scores (more negative = stronger
        // match). Map (-∞, 0] → [0, 1) via 1 - 1/(1+|raw|) so stronger matches
        // score higher: |bm25|=0 → 0 (no match); |bm25|=10 → 0.909; |bm25|=15
        // → 0.938 (asymptotes to 1). The curve shape itself is a calibration
        // question — Phase 6 (issue #85) picks the final curve against a
        // labeled set; this is the minimum-change un-inverter.
        $raw = (float) ($row['fts_score'] ?? 0.0);
        $normalized = 1.0 - 1.0 / (1.0 + abs($raw));

        // Strict tier ordering (#116, follow-up to #107): every tier-1
        // (unicode61, word-bounded) match must rank above every tier-2
        // (trigram-only, substring-bridge) match, regardless of bm25.
        // Within a tier, bm25 ordering is preserved. Bonus magnitude is
        // chosen to dominate every other composite component's weight ×
        // raw range (all others are bounded in [0,1] with weights ≤ 3.0),
        // so the existing usort-by-composite-score in SearchService
        // naturally produces strict tier ordering. fts_tier defaults to 2
        // when absent so callers that hand-build rows for tests keep
        // their pre-#116 behavior.
        $tier = (int) ($row['fts_tier'] ?? 2);
        $tierBonus = $tier === 1 ? self::TIER_1_BONUS : 0.0;

        return ['raw' => $normalized + $tierBonus, 'note' => null];
    }

    /**
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentRecency(array $row): array
    {
        // Prefer description_last_updated_at — captures both employer edits
        // and Getro pipeline touches, so an evergreen 4-year-old listing
        // whose JD was actually updated 3 months ago looks fresher than its
        // creation date suggests. Falls back to created_at only when DLU is
        // missing (e.g. synthetic test rows). DLU is 100% populated in the
        // production corpus.
        [$touchedAt, $sourceLabel] = match (true) {
            isset($row['description_last_updated_at']) => [(int) $row['description_last_updated_at'], 'touched'],
            isset($row['created_at']) => [(int) $row['created_at'], 'created'],
            default => [0, 'touched'],
        };
        $delta = max(0, $this->recencyAnchorUnixTs - $touchedAt);
        $decay = exp(-$delta / max(1, $this->recencyWindowSeconds));
        $days = (int) round($delta / 86_400);

        return ['raw' => $decay, 'note' => "{$sourceLabel} {$days} day(s) before snapshot anchor"];
    }

    /**
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentDescriptionQuality(array $row): array
    {
        // QueryBuilder ships `description_text_len` (a SQL LENGTH() of
        // the full body) so the bulk SELECT can omit the raw body — see
        // QueryBuilder::buildSelect docblock for the memory-budget reasoning.
        // Fall back to `description_text` for tests that hand-build rows.
        $len = match (true) {
            isset($row['description_text_len']) => (int) $row['description_text_len'],
            isset($row['description_text']) => mb_strlen((string) $row['description_text']),
            default => 0,
        };
        $good = $len >= 500;

        return [
            'raw' => $good ? 1.0 : 0.0,
            'note' => $good ? null : "thin description ({$len} chars)",
        ];
    }

    /**
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentClusterCanonical(array $row): array
    {
        $canonical = ! empty($row['is_canonical']);

        return ['raw' => $canonical ? 1.0 : 0.0, 'note' => null];
    }

    /**
     * Per locked Q1: 1.0 for all when no role filter is set; graded by
     * role_confidence when a role filter IS set.
     *
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentRoleMatch(array $row, FilterState $state): array
    {
        if (empty($state->roles_top_level)) {
            return ['raw' => 1.0, 'note' => 'no role filter set'];
        }

        // Layer 1 already filtered to matching rows; grade by confidence
        // per findings.md §16.
        $confidence = $row['role_confidence'] ?? null;

        return match ($confidence) {
            'high' => ['raw' => 1.0, 'note' => 'heuristic-tagged role'],
            'low' => ['raw' => 0.6, 'note' => 'LLM-tagged role (lower confidence)'],
            default => ['raw' => 0.3, 'note' => 'no role-classification signal'],
        };
    }

    /**
     * V1: surviving Layer-1 rows have all-subset language match by
     * construction. Returns 1.0 uniformly. V2 candy: grade by overlap
     * (per search-architecture §7).
     *
     * @return array{raw: float, note: ?string}
     */
    private function componentLanguageMatch(): array
    {
        return ['raw' => 1.0, 'note' => 'languages within candidate set (V1 uniform)'];
    }

    /**
     * Tech-include strength grading (#121). Same shape as componentRoleMatch:
     * uniform 1.0 when no include filter is set (Layer 1 already satisfies
     * exclude / the empty case — design-principles §4); graded by the row's
     * strongest match tier when an include filter IS set.
     *
     * Full-generous include (QueryBuilder::clauseTechInclude) surfaces every
     * job carrying an included term OR an ecosystem sister at required OR
     * nice_to_have. Without grading, a recent sister-nice match would outrank
     * an older typed-term-required match (recency-driven). TechMatchLoader
     * annotates `tech_match_strength`; this turns it into a score so strong
     * matches float to the top while weak ones still surface (lower).
     *
     * `tech_exclude` is NOT graded — it's avoidance, fully resolved by Layer 1.
     *
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentTechStackMatch(array $row, FilterState $state): array
    {
        if (empty($state->tech_include)) {
            return ['raw' => 1.0, 'note' => 'no tech-include filter (uniform)'];
        }

        return match ($row['tech_match_strength'] ?? null) {
            TechMatchLoader::TIER_DIRECT_REQUIRED => ['raw' => 1.0, 'note' => 'typed term, required'],
            TechMatchLoader::TIER_DIRECT_NICE => ['raw' => 0.7, 'note' => 'typed term, nice-to-have'],
            TechMatchLoader::TIER_SISTER_REQUIRED => ['raw' => 0.5, 'note' => 'ecosystem sister, required'],
            TechMatchLoader::TIER_SISTER_NICE => ['raw' => 0.3, 'note' => 'ecosystem sister, nice-to-have'],
            default => ['raw' => 0.3, 'note' => 'tech match strength unavailable'],
        };
    }

    /**
     * Phase 9 sponsorship signal. Empty-state-graceful: NULL gets 0.5
     * (neutral). Per decision C in v1-frontend-plan.md.
     *
     * @param  array<string, mixed>  $row
     * @return array{raw: float, note: ?string}
     */
    private function componentSponsorship(array $row): array
    {
        $value = $row['sponsorship'] ?? null;

        return match ($value) {
            'sponsoring_stated' => ['raw' => 1.0, 'note' => 'explicit sponsorship offered'],
            'no_sponsorship_stated' => ['raw' => 0.0, 'note' => 'explicit no-sponsorship'],
            'none_stated' => ['raw' => 0.5, 'note' => 'no sponsorship signal'],
            default => ['raw' => 0.5, 'note' => 'sponsorship column not yet populated'],
        };
    }
}
