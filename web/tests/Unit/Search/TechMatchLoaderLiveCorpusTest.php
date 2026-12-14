<?php

use App\Imagine\Search\FilterState;
use App\Imagine\Search\TechMatchLoader;
use App\Imagine\Search\TechRelationships;

/**
 * TechMatchLoader against the live corpus (#121). Asserts the per-row
 * tech-include match tiers + the matched_tech chip payload. No Laravel
 * container — opens the real sqlite directly, per the *LiveCorpusTest layering
 * in codebase-notes/search-test-layering.md.
 *
 * Fixture policy: the chip-ORDERING tests pick their listing at runtime by
 * SHAPE (findChipFixture below), because a named id is a snapshot of one
 * refresh — the 2026-08-01 run deleted all three ids the ordering tests used
 * to name (76792224 / 77865691 / 69676453) and they failed as if the loader
 * had regressed. The tech-TIER tests below used to name their repro on
 * purpose (the "Java job that never says Java" case) and guard on presence;
 * the 2026-08-22 refresh then deleted that id (74688061) and they self-
 * skipped behind a green suite. They now derive by shape too, via
 * javaEcosystemRepro() / javaRequiredRepro() in tests/Pest.php.
 */
beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $this->loader = new TechMatchLoader($this->pdo);
});

/**
 * Find an ACTIVE listing whose tech stack has a given shape.
 *
 * @param  string  $term  the term under test (matched by the include filter)
 * @param  string  $termModality  'required' | 'nice_to_have' — the modality $term must carry
 * @param  string  $otherModality  modality the other terms must carry
 * @param  int  $minOthers  how many OTHER terms are required
 * @param  list<string>  $forbidden  terms that must NOT appear (used to exclude ecosystem
 *                                   sisters, which would also land in a matched chip bucket
 *                                   and complicate the ordering assertion)
 */
function findChipFixture(
    PDO $pdo,
    string $term,
    string $termModality,
    string $otherModality,
    int $minOthers,
    array $forbidden = [],
): ?int {
    $forbiddenSql = '';
    $bindings = [$termModality, $term, $otherModality, $term, $minOthers];

    if ($forbidden !== []) {
        $placeholders = implode(', ', array_fill(0, count($forbidden), '?'));
        $forbiddenSql = 'AND NOT EXISTS (SELECT 1 FROM listing_tech_stack bad '
            .'JOIN tech_terms badt ON badt.id = bad.tech_term_id '
            ."WHERE bad.listing_id = l.id AND badt.canonical_name IN ({$placeholders})) ";
        $bindings = [$termModality, $term, $otherModality, ...array_values($forbidden), $term, $minOthers];
    }

    $sql = 'SELECT lts.listing_id FROM listing_tech_stack lts '
        .'JOIN tech_terms tt ON tt.id = lts.tech_term_id '
        .'JOIN listings l ON l.id = lts.listing_id '
        .'WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0 '
        .'AND EXISTS (SELECT 1 FROM listing_tech_stack hit '
        .'JOIN tech_terms hitt ON hitt.id = hit.tech_term_id '
        .'WHERE hit.listing_id = l.id AND hit.modality = ? AND hitt.canonical_name = ?) '
        .'AND lts.modality = ? '
        .$forbiddenSql
        .'AND tt.canonical_name != ? '
        // CAST is load-bearing: PDO binds this as TEXT, and SQLite's type
        // ordering puts every INTEGER below every TEXT value, so a bare
        // `COUNT(*) >= ?` is ALWAYS false and the fixture query silently
        // returns nothing — turning these tests into permanent skips.
        .'GROUP BY lts.listing_id HAVING COUNT(*) >= CAST(? AS INTEGER) '
        .'ORDER BY lts.listing_id LIMIT 1';

    $stmt = $pdo->prepare($sql);
    $stmt->execute($bindings);
    $id = $stmt->fetchColumn();

    return $id === false ? null : (int) $id;
}

/**
 * Assert the unmatched tail of a chip list obeys the documented order:
 * required before nice_to_have, alphabetical within each group.
 *
 * @param  list<array{name: string, modality: string}>  $tail
 */
function expectUnmatchedTailOrdered(array $tail): void
{
    $required = array_values(array_filter($tail, static fn (array $c): bool => $c['modality'] === 'required'));
    $nice = array_values(array_filter($tail, static fn (array $c): bool => $c['modality'] === 'nice_to_have'));

    // All required chips precede all nice_to_have chips.
    expect(array_merge($required, $nice))->toBe($tail, 'required chips must precede nice_to_have chips');

    foreach ([$required, $nice] as $group) {
        $names = array_column($group, 'name');
        $sorted = $names;
        sort($sorted, SORT_STRING);
        expect($names)->toBe($sorted, 'chips must be alphabetical within their bucket');
    }
}

it('returns rows untouched when no tech_include filter is set', function () {
    $rows = [['id' => 74688061], ['id' => 41526870]];
    $out = $this->loader->annotate($rows, new FilterState);

    expect($out)->toBe($rows);
    expect($out[0])->not->toHaveKey('tech_match_strength');
});

it('grades a directly-typed required match as direct_required (#121)', function () {
    // Any active listing carrying Java itself at required.
    $id = javaRequiredRepro($this->pdo);

    if ($id === null) {
        $this->markTestSkipped('No active listing carries Java at required in this corpus.');
    }

    $out = $this->loader->annotate([['id' => $id]], new FilterState(tech_include: ['Java']));

    expect($out[0]['tech_match_strength'])->toBe('direct_required');
    expect(array_column($out[0]['matched_tech'], 'name'))->toContain('Java');
});

it('grades a sister nice-to-have match as sister_nice (#121)', function () {
    // A listing holding a Java sister at nice_to_have, no sister at required,
    // and NO Java token — the canonical "Java ecosystem job that never says
    // Java" (issue example). Derived by shape, not by id (#105).
    $found = javaEcosystemRepro($this->pdo, niceOnly: true);

    if ($found === null) {
        $this->markTestSkipped('No active listing holds a Java sister at nice_to_have with no sister at required.');
    }

    $out = $this->loader->annotate([['id' => $found['id']]], new FilterState(tech_include: ['Java']));

    expect($out[0]['tech_match_strength'])->toBe('sister_nice');

    $sister = array_values(array_filter(
        $out[0]['matched_tech'],
        static fn (array $t): bool => $t['name'] === $found['sister'],
    ));
    expect($sister)->not->toBeEmpty();
    expect($sister[0]['modality'])->toBe('nice_to_have');
});

it('orders matched_tech strongest-first', function () {
    // The Java-required job's strongest tier (direct_required) sorts to [0].
    $id = javaRequiredRepro($this->pdo);

    if ($id === null) {
        $this->markTestSkipped('No active listing carries Java at required in this corpus.');
    }

    $out = $this->loader->annotate([['id' => $id]], new FilterState(tech_include: ['Java']));

    expect($out[0]['matched_tech'][0]['name'])->toBe('Java');
    expect($out[0]['matched_tech'][0]['modality'])->toBe('required');
});

it('attachChips returns the full stack with the matched term first (#121 hybrid chips)', function () {
    // Shape: Python REQUIRED plus >=2 other required terms, and none of
    // Python's ecosystem sisters (a sister would also be "matched" and share
    // the leading buckets, which is a different case than the one under test).
    $sisters = TechRelationships::expand(['Python']);
    $id = findChipFixture($this->pdo, 'Python', 'required', 'required', 2, $sisters);

    if ($id === null) {
        $this->markTestSkipped('No active listing with Python-required + 2 other required terms and no sisters.');
    }

    $chips = $this->loader->attachChips([['id' => $id]], new FilterState(tech_include: ['Python']))[0]['tech_chips'];

    // The matched term leads, whatever else the listing carries.
    expect($chips[0])->toBe(['name' => 'Python', 'modality' => 'required']);
    expectUnmatchedTailOrdered(array_slice($chips, 1));
});

it('attachChips works with no tech filter — required chips before nice_to_have', function () {
    // Shape: at least one required AND at least one nice_to_have term, so the
    // bucket boundary is actually exercised. No filter → required-first,
    // alphabetical within each bucket.
    $id = findChipFixture($this->pdo, 'Python', 'nice_to_have', 'required', 1);

    if ($id === null) {
        $this->markTestSkipped('No active listing carrying both required and nice_to_have tech terms.');
    }

    $chips = $this->loader->attachChips([['id' => $id]], new FilterState)[0]['tech_chips'];

    // With no include filter every chip is unmatched, so the whole list is
    // the "tail" and must obey required-then-nice, alphabetical within.
    expect(count($chips))->toBeGreaterThan(1);
    expect(array_column($chips, 'modality'))->toContain('required')->toContain('nice_to_have');
    expectUnmatchedTailOrdered($chips);
});

it('attachChips puts a matched nice-to-have ahead of unmatched required terms', function () {
    // Shape: Python is NICE_TO_HAVE while >=1 other term is REQUIRED —
    // matched-first must beat required-first, or the "why is this in my
    // filter" signal gets pushed past the 5-chip display cap.
    $sisters = TechRelationships::expand(['Python']);
    $id = findChipFixture($this->pdo, 'Python', 'nice_to_have', 'required', 1, $sisters);

    if ($id === null) {
        $this->markTestSkipped('No active listing with Python nice_to_have alongside a required term.');
    }

    $chips = $this->loader->attachChips([['id' => $id]], new FilterState(tech_include: ['Python']))[0]['tech_chips'];

    expect($chips[0])->toBe(['name' => 'Python', 'modality' => 'nice_to_have']);
    // And the thing it jumped ahead of really is a required term.
    expect(array_column(array_slice($chips, 1), 'modality'))->toContain('required');
});

it('attachChips attaches an empty list for rows with no extracted tech', function () {
    // Tech-less rows (retail/logistics — ~60% of the corpus) must still get
    // the key so the Vue side can rely on its presence.
    $id = (int) $this->pdo->query(
        'SELECT l.id FROM listings l WHERE l.is_canonical = 1 AND l.is_polluted = 0 AND l.is_deleted = 0 '
        .'AND NOT EXISTS (SELECT 1 FROM listing_tech_stack lts WHERE lts.listing_id = l.id) LIMIT 1'
    )->fetchColumn();

    $out = $this->loader->attachChips([['id' => $id]], new FilterState);

    expect($out[0]['tech_chips'])->toBe([]);
});
