<?php

namespace App\Imagine\Search;

/**
 * Curated, directed "sister technology" map for the tech-exclude filter (#113).
 *
 * Problem it solves: a candidate who excludes a language (e.g. "Java") still
 * saw jobs that never spell out that language but clearly belong to its
 * ecosystem — e.g. listing 74688061 ("developing software using a JVM
 * language and Spring Boot"), whose Phase-4 tech terms were Spring Boot /
 * Spring / Kotlin but never "Java". The literal `tech_exclude` clause matched
 * only the exact canonical name, so the job leaked through.
 *
 * This map encodes `parent language => [precise ecosystem sister terms]`.
 * `QueryBuilder::clauseTechExclude` consumes `expand()` so that excluding a
 * parent also excludes jobs carrying any of its sisters. The relationship is
 * DIRECTED and ONE-HOP:
 *
 *   - Excluding a PARENT (Java) hides jobs carrying a child (Spring Boot). ✔
 *   - Excluding a CHILD (Spring Boot) hides only that child, NOT every Java
 *     job — children are not parents here. ✔
 *   - No transitive walk: `expand(['C#'])` returns C#'s direct children only.
 *     The C# ⇄ .NET pair is made reciprocal by listing each side's children
 *     explicitly, so one hop suffices without loop risk.
 *
 * Curation rules (the data lesson from #113 / #119):
 *   - Sisters are DELIBERATELY PRECISE. Bare common-word terms are EXCLUDED
 *     because they are corpus noise, not ecosystem signal: `Spring` (the
 *     season / a company name), `iOS` (the platform word in ops/infra JDs),
 *     `React` (the English verb "react"). Including them would hide Sales /
 *     Marketing / Customer-Care / Infra roles. Those bare-term false positives
 *     are tracked separately in #119; this map routes around them by using
 *     `Spring Boot` (not `Spring`), `iOS SDK` (not `iOS`), etc.
 *   - No build tools (Composer / Gradle / Maven): weaker single-language
 *     signal and several are cross-JVM.
 *   - Every sister was corpus-collision-screened (#113): each appears only on
 *     genuine ecosystem roles in the active corpus. `Coroutines` is a
 *     cross-language concept in theory but empirically tags only Kotlin/Android
 *     jobs here; `Flask`/`Pandas` tag only software/data roles. `Combine` is a
 *     common English verb but is proximity-guarded by Phase 4d (#20), so it
 *     tags only iOS roles. `Reactor`/`RxJava`/`RxJava2` are Java-named reactive
 *     libs (Kotlin has its own Flow/Coroutines), so they map to Java even
 *     though they surface on Android roles — consistent with the Spring-Boot→Java
 *     rule above.
 *   - `Auto Layout` was DROPPED from Swift after screening: all 4 of its
 *     no-`Swift`-token listings already carry `UIKit` (zero unique leak value),
 *     and it is a UI-layout concept usable from Objective-C — weaker than the
 *     other Swift sisters. `Combine` replaces it as the conceptually-stronger
 *     Apple-ecosystem marker (post-ChatGPT-review, corpus-validated).
 *   - `Watchlist` terms to re-validate on future corpus refreshes: `Coroutines`
 *     and `Vert.x` (both JVM-wide concepts mapped to one parent by usage, not
 *     technical purity).
 *   - JavaScript/TypeScript is intentionally ABSENT — its frameworks straddle
 *     two parent languages and its flagship term (`React`) is ~22% noise.
 *     Deferred to #120 (blocked-by #119).
 *
 * Pure, stateless, no DB access. The map is the single source of truth for
 * both the SQL expansion and the candidate-facing "also excludes …" UI hint.
 */
final class TechRelationships
{
    /**
     * Directed parent → precise sister map. Keys and values are exact
     * `tech_terms.canonical_name` strings (verified present in the corpus;
     * a typo would silently no-op).
     *
     * @var array<string, list<string>>
     */
    private const MAP = [
        'Java' => [
            'Spring Boot', 'Spring Cloud', 'Spring Data', 'Hibernate',
            'Quarkus', 'Vert.x', 'jOOQ', 'Axon Framework',
            'Reactor', 'RxJava', 'RxJava2',
        ],
        'PHP' => [
            'Laravel', 'Symfony', 'CodeIgniter', 'CakePHP', 'Magento2',
            'Blade', 'Eloquent', 'Livewire', 'Sanctum',
        ],
        'Python' => [
            'Django', 'Flask', 'FastAPI', 'NumPy', 'Pandas', 'SciPy',
            'scikit-learn', 'PyTorch', 'Keras', 'TensorFlow', 'Matplotlib',
            'Seaborn', 'PySpark', 'Pydantic', 'Streamlit', 'Gradio',
        ],
        'Ruby' => [
            'Ruby on Rails',
        ],
        'C#' => [
            '.NET', 'ASP.NET Web API', 'Entity Framework Core', 'Entity Framework',
        ],
        '.NET' => [
            'C#', 'ASP.NET Web API', 'Entity Framework Core', 'Entity Framework',
        ],
        'Kotlin' => [
            'Jetpack Compose', 'Coroutines', 'Koin', 'Ktor',
        ],
        'Swift' => [
            'SwiftUI', 'UIKit', 'iOS SDK', 'ReactiveSwift', 'Combine',
        ],
    ];

    /**
     * Expand a candidate's excluded-term list into the set of sister terms
     * that should ALSO be excluded.
     *
     * One hop, deduped, and with any term already present in `$excluded`
     * removed — the directly-excluded terms keep their own (required-only)
     * handling in `QueryBuilder`; only the genuinely-additional sisters come
     * back here. Returns `[]` when no excluded term has a mapping (e.g.
     * `['SQL']`), so the caller collapses to today's exact behavior.
     *
     * @param  list<string>  $excluded  Canonical names the candidate excluded.
     * @return list<string> Additional sister canonical names to exclude.
     */
    public static function expand(array $excluded): array
    {
        $sisters = [];
        foreach ($excluded as $term) {
            foreach (self::MAP[$term] ?? [] as $sister) {
                $sisters[$sister] = true;
            }
        }

        // Sisters, minus any term the candidate already excluded directly —
        // those keep their own (required-only) handling in QueryBuilder; a
        // term must not be both "direct" and "sister".
        return array_values(array_diff(array_keys($sisters), $excluded));
    }

    /**
     * A candidate's typed terms ∪ their one-hop sisters, deduped — the
     * "ecosystem term universe" for a filter selection. The SINGLE definition
     * consumed by BOTH the SQL membership clauses (QueryBuilder's include
     * IN-list + exclude required-tier) and the strength/chip read-back
     * (TechMatchLoader::annotate), so the SQL and the annotation whitelist
     * can never drift apart (#121 — drift would surface rows that annotate
     * to null and silently mis-rank).
     *
     * @param  list<string>  $terms  Canonical names the candidate typed.
     * @return list<string>
     */
    public static function withSisters(array $terms): array
    {
        return array_values(array_unique([...$terms, ...self::expand($terms)]));
    }

    /**
     * The full directed map, for the candidate-facing UI hint
     * ("Excluding Java also excludes Spring Boot, Hibernate, …").
     *
     * @return array<string, list<string>>
     */
    public static function map(): array
    {
        return self::MAP;
    }
}
