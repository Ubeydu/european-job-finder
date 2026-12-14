<?php

use App\Imagine\Search\TechRelationships;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

/*
|--------------------------------------------------------------------------
| Test Case
|--------------------------------------------------------------------------
|
| The closure you provide to your test functions is always bound to a specific PHPUnit test
| case class. By default, that class is "PHPUnit\Framework\TestCase". Of course, you may
| need to change it using the "pest()" function to bind different classes or traits.
|
*/

pest()->extend(TestCase::class)
    ->use(RefreshDatabase::class)
    ->beforeEach(function () {
        // Feature tests don't need Vite asset resolution; the Vue page
        // components are built in later FE layers, not in every test.
        $this->withoutVite();
    })
    ->in('Feature');

/*
|--------------------------------------------------------------------------
| Expectations
|--------------------------------------------------------------------------
|
| When you're writing tests, you often need to check that values meet certain conditions. The
| "expect()" function gives you access to a set of "expectations" methods that you can use
| to assert different things. Of course, you may extend the Expectation API at any time.
|
*/

expect()->extend('toBeOne', function () {
    return $this->toBe(1);
});

/*
|--------------------------------------------------------------------------
| Functions
|--------------------------------------------------------------------------
|
| While Pest is very powerful out-of-the-box, you may have some testing code specific to your
| project that you don't want to repeat in every file. Here you can also expose helpers as
| global functions to help you to reduce the number of lines of code in your test files.
|
*/

function something()
{
    // ..
}

/*
|--------------------------------------------------------------------------
| Live-corpus fixture derivation (#105 label rot)
|--------------------------------------------------------------------------
|
| The board recycles roughly half its inventory a month, so any test naming a
| listing id is a snapshot of one refresh. The 2026-08-22 --full-recrawl
| retired 74688061 and four ecosystem-matching tests silently self-skipped
| behind a green suite. These helpers pick an equivalent listing out of the
| corpus at run time instead, mirroring findChipFixture()'s shape-based policy
| in TechMatchLoaderLiveCorpusTest.
|
| They live here rather than in either test file because both files need the
| same derivation, and a copy in each is the silent-drift hazard findings.md
| §20.9 warns about. The Java sister list is read from TechRelationships, so
| the fixtures track the map instead of a copy of it.
|
| Each returns null only when the corpus genuinely holds no qualifying
| listing. That is a real signal worth skipping on, not a stale pointer.
*/

/**
 * An active listing carrying a Java-ecosystem sister and NO bare "Java" term.
 *
 * With $niceOnly the sister must sit at nice_to_have AND no sister may sit at
 * required, so the row grades as sister_nice and survives a direct,
 * required-only exclude of the sister itself.
 *
 * @return array{id: int, sister: string, modality: string}|null
 */
function javaEcosystemRepro(PDO $pdo, bool $niceOnly = false): ?array
{
    $sisters = TechRelationships::map()['Java'];
    $in = implode(',', array_fill(0, count($sisters), '?'));

    $sql = 'SELECT l.id, t.canonical_name AS sister, ts.modality
            FROM listings l
            JOIN listing_tech_stack ts ON ts.listing_id = l.id
            JOIN tech_terms t ON t.id = ts.tech_term_id
            WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0
              AND t.canonical_name IN ('.$in.')
              AND l.id NOT IN (
                  SELECT ts2.listing_id FROM listing_tech_stack ts2
                  JOIN tech_terms t2 ON t2.id = ts2.tech_term_id
                  WHERE t2.canonical_name = ?
              )';
    $params = [...$sisters, 'Java'];

    if ($niceOnly) {
        $sql .= ' AND ts.modality = ?
                  AND l.id NOT IN (
                      SELECT ts3.listing_id FROM listing_tech_stack ts3
                      JOIN tech_terms t3 ON t3.id = ts3.tech_term_id
                      WHERE t3.canonical_name IN ('.$in.') AND ts3.modality = ?
                  )';
        $params = [...$params, 'nice_to_have', ...$sisters, 'required'];
    }

    $sql .= ' ORDER BY l.id, t.canonical_name LIMIT 1';

    $stmt = $pdo->prepare($sql);
    $stmt->execute($params);
    $row = $stmt->fetch(PDO::FETCH_ASSOC);

    return $row === false ? null : [
        'id' => (int) $row['id'],
        'sister' => (string) $row['sister'],
        'modality' => (string) $row['modality'],
    ];
}

/**
 * An active listing carrying "Java" itself at required.
 */
function javaRequiredRepro(PDO $pdo): ?int
{
    $stmt = $pdo->prepare(
        'SELECT l.id FROM listings l
         JOIN listing_tech_stack ts ON ts.listing_id = l.id
         JOIN tech_terms t ON t.id = ts.tech_term_id
         WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0
           AND t.canonical_name = ? AND ts.modality = ?
         ORDER BY l.id LIMIT 1'
    );
    $stmt->execute(['Java', 'required']);
    $id = $stmt->fetchColumn();

    return $id === false ? null : (int) $id;
}
