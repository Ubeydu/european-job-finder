<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\QueryBuilder;

/**
 * Live-corpus sanity tests for QueryBuilder. These run real SQL against
 * the worktree's SQLite file (symlinked to main's per WORKTREE_README.md).
 *
 * Read-only — no writes.
 *
 * NOTE: these assert CONTRACTS, not snapshots. An earlier revision pinned
 * hardcoded count ranges taken from a particular day's corpus ("> 12,000
 * active listings"); the 2026-08-01 refresh broke four of them at once when
 * the board recycled ~half its inventory in 33 days and the active set fell
 * to 10.5k. Worse, a loose floor is a weak test: `> 12,000` would still pass
 * if QueryBuilder silently dropped its `is_deleted = 0` clause. So the count
 * tests now re-derive the expected number with independently-written SQL and
 * assert exact agreement, and the row-level tests pick their fixture listing
 * at runtime by SHAPE rather than naming an id that a refresh can delete.
 *
 * Skipped automatically if the DB file isn't present (CI without corpus).
 */
beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
});

function runCount(PDO $pdo, array $built): int
{
    $stmt = $pdo->prepare($built['sql']);
    $stmt->execute($built['bindings']);
    /** @var array{total: int}|false $row */
    $row = $stmt->fetch(PDO::FETCH_ASSOC);

    return (int) ($row['total'] ?? 0);
}

/**
 * Hand-written mirror of QueryBuilder's always-on baseline predicate
 * (`is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0`, QueryBuilder
 * lines ~358-360). Deliberately duplicated rather than imported: the point
 * of the count tests is that TWO independent expressions of the predicate
 * agree, so sharing one would defeat them.
 */
function rawActiveCount(PDO $pdo, string $extraWhere = ''): int
{
    $sql = 'SELECT COUNT(*) FROM listings l '
        .'WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0'
        .($extraWhere === '' ? '' : ' AND '.$extraWhere);

    return (int) $pdo->query($sql)->fetchColumn();
}

it('matches the active-corpus baseline with no filters', function () {
    // Exact agreement with independently-written SQL, not a magic range —
    // a range still passes if the baseline predicate loses a clause.
    $state = new FilterState(languages: []);  // empty languages = no filter
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    expect($count)->toBe(rawActiveCount($this->pdo))
        ->and($count)->toBeGreaterThan(0);
});

it('applies the default language filter (en-only subset)', function () {
    // FilterState default languages=['en']: jobs that require ONLY english
    // (set-subset). Per docs/findings.md §13: 6,410 records primary-detected
    // as 'en'; the en-required count is broader (10,393). Our set-subset
    // semantics counts jobs whose ALL requires_languages are in {'en'} —
    // monolingual-EN jobs.
    $state = new FilterState;  // default languages=['en']
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    // A meaningful STRICT subset of the active corpus, expressed relative to
    // the live baseline so it survives refreshes.
    expect($count)->toBeGreaterThan(0)
        ->and($count)->toBeLessThan(rawActiveCount($this->pdo));
});

it('country=Germany returns a meaningful subset of active corpus', function () {
    $state = new FilterState(countries: ['Germany'], languages: []);
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    // Germany is the corpus's largest country slice (findings.md §10) but must
    // still be a strict subset. Relative to the live baseline, not a 2026-05 number.
    expect($count)->toBe(rawActiveCount(
        $this->pdo,
        "EXISTS (SELECT 1 FROM locations loc WHERE loc.listing_id = l.id AND loc.is_searchable = 1 AND loc.country = 'Germany')"
    ))
        ->and($count)->toBeGreaterThan(0)
        ->and($count)->toBeLessThan(rawActiveCount($this->pdo));
});

it('imagine_top_choice_only narrows to the Imagine-curated subset', function () {
    $state = new FilterState(imagine_top_choice_only: true, languages: []);
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    expect($count)->toBe(rawActiveCount(
        $this->pdo,
        "EXISTS (SELECT 1 FROM organization_topics ot WHERE ot.organization_id = l.organization_id AND ot.category = 'imagine_top_choice')"
    ))
        ->and($count)->toBeGreaterThan(0)
        ->and($count)->toBeLessThan(rawActiveCount($this->pdo));
});

it('company_types=Corporate matches expected fraction of active corpus', function () {
    $state = new FilterState(company_types: ['Corporate'], languages: []);
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    expect($count)->toBe(rawActiveCount(
        $this->pdo,
        "EXISTS (SELECT 1 FROM organization_topics ot WHERE ot.organization_id = l.organization_id AND ot.category = 'company_type' AND ot.topic = 'Corporate')"
    ))
        ->and($count)->toBeGreaterThan(0)
        ->and($count)->toBeLessThan(rawActiveCount($this->pdo));
});

it('AND-composes filters (Germany + mid_senior strictly narrows further)', function () {
    $base = new FilterState(countries: ['Germany'], languages: []);
    $narrower = new FilterState(countries: ['Germany'], seniority: ['mid_senior'], languages: []);

    $baseCount = runCount($this->pdo, (new QueryBuilder)->buildCount($base));
    $narrowerCount = runCount($this->pdo, (new QueryBuilder)->buildCount($narrower));

    expect($narrowerCount)->toBeLessThan($baseCount)
        ->and($narrowerCount)->toBeGreaterThan(0);
});

it('buildCountWithoutAxis returns the broader count', function () {
    $state = new FilterState(countries: ['Germany'], seniority: ['mid_senior'], languages: []);
    $qb = new QueryBuilder;

    $withCountry = runCount($this->pdo, $qb->buildCount($state));
    $withoutCountry = runCount($this->pdo, $qb->buildCountWithoutAxis($state, 'countries'));

    expect($withoutCountry)->toBeGreaterThan($withCountry);
});

it('FTS5 free-text query returns rows AND drops bm25 score onto each', function () {
    $state = new FilterState(query: 'python', languages: []);
    $qb = new QueryBuilder;
    $built = $qb->buildSelect($state);

    $stmt = $this->pdo->prepare($built['sql']);
    $stmt->execute($built['bindings']);
    $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);

    expect(count($rows))->toBeGreaterThan(0);
    // Every row carries the FTS bm25 score column.
    foreach (array_slice($rows, 0, 10) as $row) {
        expect($row)->toHaveKey('fts_score');
        // BM25 scores from SQLite FTS5 are negative (lower = better).
        expect((float) $row['fts_score'])->toBeLessThan(0.0);
    }
});

it('FTS5 substring tokenizer catches "bote" → Postbote (German compound)', function () {
    // Per docs/findings.md §13: Deutsche Post Postbote jobs are titled
    // "Postbote für Pakete und Briefe (m/w/d)". The trigram tokenizer
    // catches substring "bote" inside "Postbote". See
    // docs/investigation/fts_spike.md.
    $state = new FilterState(query: 'bote', languages: []);
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    expect($count)->toBeGreaterThan(50);  // Postbote template family is large
});

it('roles_top_level filter returns only the requested top-level slice', function () {
    $state = new FilterState(roles_top_level: [1], languages: []);  // top-level=1 (Software & Data Engineering)
    $count = runCount($this->pdo, (new QueryBuilder)->buildCount($state));

    expect($count)->toBeGreaterThan(0)
        ->and($count)->toBeLessThan(rawActiveCount($this->pdo));

    // Sanity: pulling actual rows, every row.role_top_level should equal 1
    $built = (new QueryBuilder)->buildSelect($state);
    $stmt = $this->pdo->prepare($built['sql']);
    $stmt->execute($built['bindings']);
    $rows = $stmt->fetchAll(PDO::FETCH_ASSOC);

    foreach (array_slice($rows, 0, 20) as $row) {
        expect((int) $row['role_top_level'])->toBe(1);
    }
});

it('exposes the multi-country hint columns WITHOUT changing the T18 chip (#79)', function () {
    // #79's contract: for a listing tagged in several Tier-4 countries we add
    // a country count + list, and we deliberately DO NOT make the
    // primary_location chip filter-aware (findings.md §20.10 — the chip stays
    // the T18 most-specific pick even when it names a country the candidate
    // didn't filter).
    //
    // The original test named job 77693833 ("Strategic Technology Lead"),
    // which the 2026-08-01 refresh removed from the board. Pick any
    // multi-country listing at runtime instead, and pin filter-unawareness
    // the sharper way: query the SAME listing under two DIFFERENT country
    // filters and require the chip to be byte-identical. A filter-aware chip
    // would necessarily differ between the two.
    $fixture = $this->pdo->query(
        'SELECT l.id, COUNT(DISTINCT loc.country) AS country_count '
        .'FROM listings l '
        .'JOIN locations loc ON loc.listing_id = l.id AND loc.is_searchable = 1 '
        .'WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0 '
        .'GROUP BY l.id HAVING country_count >= 2 '
        .'ORDER BY country_count DESC, l.id LIMIT 1'
    )->fetch(PDO::FETCH_ASSOC);

    if ($fixture === false) {
        $this->markTestSkipped('No multi-country active listing in this corpus.');
    }

    $reproId = (int) $fixture['id'];

    $stmt = $this->pdo->prepare(
        'SELECT DISTINCT country FROM locations '
        .'WHERE listing_id = ? AND is_searchable = 1 AND country IS NOT NULL ORDER BY country'
    );
    $stmt->execute([$reproId]);
    $reproCountries = $stmt->fetchAll(PDO::FETCH_COLUMN);

    $fetchRepro = function (string $country) use ($reproId): ?array {
        $built = (new QueryBuilder)->buildSelect(
            new FilterState(countries: [$country], languages: [])
        );
        $stmt = $this->pdo->prepare($built['sql']);
        $stmt->execute($built['bindings']);
        foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $row) {
            if ((int) $row['id'] === $reproId) {
                return $row;
            }
        }

        return null;
    };

    $viaFirst = $fetchRepro($reproCountries[0]);
    $viaSecond = $fetchRepro($reproCountries[1]);

    // It must be reachable through EITHER of its countries.
    expect($viaFirst)->not->toBeNull("listing {$reproId} must match its {$reproCountries[0]} tag")
        ->and($viaSecond)->not->toBeNull("listing {$reproId} must match its {$reproCountries[1]} tag");

    // The hint columns are present and report the genuine multi-country span.
    foreach ([$viaFirst, $viaSecond] as $row) {
        expect($row)->toHaveKey('searchable_country_count')
            ->and($row)->toHaveKey('searchable_countries');
        expect((int) $row['searchable_country_count'])->toBe(count($reproCountries));
        expect(explode(',', (string) $row['searchable_countries']))
            ->toContain($reproCountries[0])
            ->toContain($reproCountries[1]);
    }

    // The chip is filter-UNAWARE: identical under both country filters. If
    // this ever differs, primary_location became filter-aware — exactly the
    // blast radius the hint-only fix was chosen to avoid.
    expect($viaSecond['primary_location'])->toBe(
        $viaFirst['primary_location'],
        'primary_location must not change with the active country filter (#79 hint-only)'
    );
});

/**
 * Helper: does a built SELECT return a given listing id?
 */
function selectHasId(PDO $pdo, array $built, int $id): bool
{
    $stmt = $pdo->prepare($built['sql']);
    $stmt->execute($built['bindings']);
    foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $row) {
        if ((int) $row['id'] === $id) {
            return true;
        }
    }

    return false;
}

it('excludes a Java-ecosystem job that never spells out "Java" (#113)', function () {
    // A listing carrying a Java-ecosystem sister (Spring Boot, Hibernate, …)
    // and NO "Java" term. Pre-#113 the literal required-only exclude missed
    // it; the ecosystem expansion must now hide it. Derived at run time: the
    // original repro (74688061) left the corpus in the 2026-08-22 refresh and
    // this test self-skipped behind a green suite (#105).
    $found = javaEcosystemRepro($this->pdo);

    if ($found === null) {
        $this->markTestSkipped('No active Java-ecosystem listing without a bare "Java" term in this corpus.');
    }

    $repro = $found['id'];

    // Control: without the exclude it IS reachable (sanity that the row exists
    // in the active corpus and our predicate isn't filtering it for another
    // reason). languages=[] to avoid the default en-only narrowing.
    $present = new FilterState(languages: []);
    expect(selectHasId($this->pdo, (new QueryBuilder)->buildSelect($present), $repro))
        ->toBeTrue("repro {$repro} must be reachable with no tech filter");

    // Excluding Java must now hide it via the sister expansion.
    $excluded = new FilterState(tech_exclude: ['Java'], languages: []);
    expect(selectHasId($this->pdo, (new QueryBuilder)->buildSelect($excluded), $repro))
        ->toBeFalse("repro {$repro} must be hidden when Java is excluded (#113)");
});

it('surfaces a Java-ecosystem job that never spells out "Java" when Java is INCLUDED (#121)', function () {
    // Symmetric counterpart to the #113 exclude repro above: a listing with a
    // Java-ecosystem sister and NO "Java" term. Full-generous include (#121)
    // must SURFACE it via the sister expansion; pre-#121 the literal
    // required-only include missed it. Fixture derived at run time (#105).
    $found = javaEcosystemRepro($this->pdo);

    if ($found === null) {
        $this->markTestSkipped('No active Java-ecosystem listing without a bare "Java" term in this corpus.');
    }

    $repro = $found['id'];

    // Control: reachable with no tech filter (the row is active).
    $present = new FilterState(languages: []);
    expect(selectHasId($this->pdo, (new QueryBuilder)->buildSelect($present), $repro))
        ->toBeTrue("repro {$repro} must be reachable with no tech filter");

    // Including Java must now surface it via the sister expansion.
    $included = new FilterState(tech_include: ['Java'], languages: []);
    expect(selectHasId($this->pdo, (new QueryBuilder)->buildSelect($included), $repro))
        ->toBeTrue("repro {$repro} must be surfaced when Java is included (#121)");
});

it('does not expand a directly-excluded child term beyond itself (#113 directed)', function () {
    // Excluding a child term directly is required-only and hides only genuine
    // REQUIRED jobs for it — it must NOT start hiding every Java job, and
    // (being a child, not a parent) pulls in no sisters. So a listing holding
    // that sister at nice_to_have stays visible. Needs the strict shape, so
    // the fixture is derived with $niceOnly (#105).
    $found = javaEcosystemRepro($this->pdo, niceOnly: true);

    if ($found === null) {
        $this->markTestSkipped('No active listing holds a Java sister at nice_to_have with no sister at required.');
    }

    $state = new FilterState(tech_exclude: [$found['sister']], languages: []);
    expect(selectHasId($this->pdo, (new QueryBuilder)->buildSelect($state), $found['id']))
        ->toBeTrue('direct child exclude is required-only; nice_to_have repro stays visible');
});
