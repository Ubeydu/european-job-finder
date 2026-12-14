<?php

use App\Imagine\Search\EmptyStateTips;
use App\Imagine\Search\FilterState;
use App\Imagine\Search\FilterStateCodec;

/**
 * Live-corpus tests for the smart empty-state tip computation
 * (#94 / #104). Reads the worktree's SQLite file directly — no Laravel
 * container needed.
 *
 * The tip-computation logic depends on (a) tech_terms.canonical_name to
 * detect known tech-term matches and (b) listings_fts to check chunk
 * existence. Pinning numbers loosely with ranges because the corpus
 * shifts on each `bin/refresh.sh`; the structural assertions (which
 * KINDS of tips fire) are tight, the COUNT assertions are loose.
 *
 * Skipped automatically if the DB file isn't present (CI without
 * corpus).
 */
beforeEach(function () {
    $this->dbPath = __DIR__.'/../../../database/database.sqlite';
    if (! is_file($this->dbPath)) {
        $this->markTestSkipped('SQLite corpus not present at '.$this->dbPath);
    }
    $this->pdo = new PDO('sqlite:'.$this->dbPath);
    $this->pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $this->tips = EmptyStateTips::fromPdo($this->pdo);
});

// ---------------------------------------------------------------------------
// Empty / trivial cases.
// ---------------------------------------------------------------------------

it('returns no tips when query is null', function () {
    $state = new FilterState(query: null);
    expect($this->tips->compute($state))->toBe([]);
});

it('returns no tips when query is empty whitespace', function () {
    $state = new FilterState(query: '   ');
    expect($this->tips->compute($state))->toBe([]);
});

// ---------------------------------------------------------------------------
// Tech-filter suggestion (the #104 fix — the headline tip).
// ---------------------------------------------------------------------------

it('detects Laravel as a tech term and emits tech_filter_suggestion', function () {
    // The #104 example. Phrase mode would return 0 (no job has
    // 'laravel' near 'developer'), but Tech: Laravel filter has 4-5
    // jobs in the active corpus.
    $state = new FilterState(query: 'laravel developer', languages: []);
    $tips = $this->tips->compute($state);

    $techTips = array_values(array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TECH_FILTER_SUGGESTION));
    expect($techTips)->toHaveCount(1);
    expect($techTips[0]['term'])->toBe('Laravel');
    expect($techTips[0]['count'])->toBeGreaterThanOrEqual(1);
    expect($techTips[0]['suggested_url'])->toStartWith('/?');
    expect($techTips[0]['suggested_url'])->toContain('filter=');
});

it('does not emit tech_filter_suggestion when no token matches a tech term', function () {
    // None of "lead", "manager", "developer" are tech terms.
    $state = new FilterState(query: 'lead manager developer', languages: []);
    $tips = $this->tips->compute($state);

    $techTips = array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TECH_FILTER_SUGGESTION);
    expect($techTips)->toBeEmpty();
});

it('handles a single-word tech-term query (no mode tip)', function () {
    // Single-word query → no try_keyword_mode, no chunk_not_found,
    // only the tech-filter tip if applicable.
    $state = new FilterState(query: 'laravel', languages: []);
    $tips = $this->tips->compute($state);

    $kinds = array_map(fn ($t) => $t['kind'], $tips);
    expect($kinds)->toContain(EmptyStateTips::KIND_TECH_FILTER_SUGGESTION);
    expect($kinds)->not->toContain(EmptyStateTips::KIND_TRY_KEYWORD_MODE);
    expect($kinds)->not->toContain(EmptyStateTips::KIND_CHUNK_NOT_FOUND);
});

// ---------------------------------------------------------------------------
// Phrase mode → try_keyword_mode tip.
// ---------------------------------------------------------------------------

it('emits try_keyword_mode for a multi-word phrase-mode query', function () {
    $state = new FilterState(query: 'xyzabc qwerty asdf', languages: []);
    $tips = $this->tips->compute($state);

    $modeTips = array_values(array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TRY_KEYWORD_MODE));
    expect($modeTips)->toHaveCount(1);
    expect($modeTips[0]['suggested_query'])->toBe('xyzabc, qwerty, asdf');
    expect($modeTips[0]['suggested_url'])->toContain('q=');
});

it('does not emit try_keyword_mode in keyword mode (candidate already there)', function () {
    $state = new FilterState(query: 'react, lead, ai native', languages: []);
    $tips = $this->tips->compute($state);

    $modeTips = array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TRY_KEYWORD_MODE);
    expect($modeTips)->toBeEmpty();
});

it('does not emit try_keyword_mode for a single-word query', function () {
    $state = new FilterState(query: 'python', languages: []);
    $tips = $this->tips->compute($state);

    $modeTips = array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TRY_KEYWORD_MODE);
    expect($modeTips)->toBeEmpty();
});

// ---------------------------------------------------------------------------
// Keyword mode → chunk_not_found tip.
// ---------------------------------------------------------------------------

it('detects a multi-word chunk that has no phrase match anywhere', function () {
    // The chunk must be a phrase that genuinely does NOT occur in the corpus.
    // This test used to use 'ai native', absent at #94 calibration time — by
    // the 2026-08-01 refresh the board had caught up with the buzzword (1
    // trigram hit) and the tip stopped firing. Use a synthetic phrase no job
    // ad can contain, and assert that premise explicitly so a future failure
    // reads as "the premise broke", not "the tip logic broke".
    $absent = 'zxqvwk plmtrj';

    $stmt = $this->pdo->prepare('SELECT COUNT(*) FROM listings_fts WHERE listings_fts MATCH ?');
    $stmt->execute(['"'.$absent.'"']);
    expect((int) $stmt->fetchColumn())->toBe(0, "premise: '{$absent}' must not occur in the corpus");

    // 'react' and 'lead' are single-word chunks — they can't be the offender.
    $state = new FilterState(query: "react, lead, {$absent}", languages: []);
    $tips = $this->tips->compute($state);

    $chunkTips = array_values(array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_CHUNK_NOT_FOUND));
    expect($chunkTips)->toHaveCount(1);
    expect($chunkTips[0]['chunk'])->toBe($absent);
    expect($chunkTips[0]['suggested_query'])->toBe('react, lead, zxqvwk, plmtrj');
    expect($chunkTips[0]['suggested_url'])->toContain('q=');
});

it('does not emit chunk_not_found when every multi-word chunk exists as a phrase', function () {
    // "data scientist" exists as a phrase (163 matches in corpus).
    // Even if the full query returns 0, no chunk is the offender.
    $state = new FilterState(query: 'java, data scientist', languages: []);
    $tips = $this->tips->compute($state);

    $chunkTips = array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_CHUNK_NOT_FOUND);
    expect($chunkTips)->toBeEmpty();
});

it('emits chunk_not_found per failing chunk when multiple chunks fail', function () {
    // Both 'angular vue' and 'foobar qwerty' fail (neither exists as
    // contiguous phrase). React on its own is a single-word chunk so
    // it can't be flagged.
    $state = new FilterState(query: 'angular vue, foobar qwerty, react', languages: []);
    $tips = $this->tips->compute($state);

    $chunkTips = array_values(array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_CHUNK_NOT_FOUND));
    expect($chunkTips)->toHaveCount(2);

    $chunks = array_map(fn ($t) => $t['chunk'], $chunkTips);
    expect($chunks)->toContain('angular vue');
    expect($chunks)->toContain('foobar qwerty');
});

// ---------------------------------------------------------------------------
// Tip-ordering: tech_filter_suggestion always before mode tips.
// ---------------------------------------------------------------------------

it('orders tech_filter_suggestion before mode tips', function () {
    // 'laravel' matches a tech term AND the phrase 'laravel developer'
    // returns 0 → both tip kinds fire. The tech tip should come first.
    $state = new FilterState(query: 'laravel developer', languages: []);
    $tips = $this->tips->compute($state);

    $kinds = array_map(fn ($t) => $t['kind'], $tips);
    expect($kinds[0])->toBe(EmptyStateTips::KIND_TECH_FILTER_SUGGESTION);
});

// ---------------------------------------------------------------------------
// Suggested-URL shape: round-trips through the codec.
// ---------------------------------------------------------------------------

it('builds a suggested_url that round-trips through FilterStateCodec', function () {
    $state = new FilterState(query: 'laravel developer', languages: []);
    $tips = $this->tips->compute($state);

    $techTip = array_values(array_filter($tips, fn ($t) => $t['kind'] === EmptyStateTips::KIND_TECH_FILTER_SUGGESTION))[0];
    $url = $techTip['suggested_url'];

    // Parse the URL back and confirm the codec decodes it cleanly.
    expect($url)->toStartWith('/?');
    parse_str(parse_url($url, PHP_URL_QUERY) ?? '', $params);
    expect($params)->toHaveKey('filter');
    expect($params)->not->toHaveKey('q'); // tech-filter tip drops the query

    $codec = new FilterStateCodec;
    $decoded = $codec->decode($params['filter'] ?? null, $params['q'] ?? null);
    expect($decoded['tech_include'] ?? [])->toContain('Laravel');
});
