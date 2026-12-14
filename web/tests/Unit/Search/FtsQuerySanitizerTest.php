<?php

use App\Imagine\Search\FtsQuerySanitizer;
use App\Imagine\Search\FtsTokenizer;

beforeEach(function () {
    $this->sanitizer = new FtsQuerySanitizer;
});

// ---------------------------------------------------------------------------
// Single-word path — unchanged from pre-#94 behavior.
// ---------------------------------------------------------------------------

test('a single word becomes a single quoted literal', function () {
    expect($this->sanitizer->toMatchExpression('python'))->toBe('"python"');
});

// ---------------------------------------------------------------------------
// Phrase mode — #94 default behavior for 2+ words without comma.
// ---------------------------------------------------------------------------

test('plain words become a phrase + NEAR OR-expression (#94 phrase mode)', function () {
    expect($this->sanitizer->toMatchExpression('senior full stack'))
        ->toBe('"senior full stack" OR NEAR("senior" "full" "stack", 100)');
});

test('a two-word query uses phrase mode', function () {
    expect($this->sanitizer->toMatchExpression('Strategic Technology Lead'))
        ->toBe('"Strategic Technology Lead" OR NEAR("Strategic" "Technology" "Lead", 100)');
});

test('a pasted URL is reduced to its word tokens in phrase mode', function () {
    // Issue 1 (#63): `http:` was parsed as the FTS5 `column:term` form.
    // Post-#94: 8 tokens, no comma → phrase mode. The phrase will never
    // match anything in the corpus (URL fragments aren't role titles),
    // which is fine — the empty state surfaces with the keyword-tip.
    expect($this->sanitizer->toMatchExpression('http://127.0.0.1:8000/?filter=abc'))
        ->toBe('"http 127 0 0 1 8000 filter abc" OR NEAR("http" "127" "0" "0" "1" "8000" "filter" "abc", 100)');
});

test('a title with parentheses, slashes and dashes uses phrase mode', function () {
    // Issue 2 (#63): `( ) / -` threw `fts5: syntax error near "/"`.
    // Post-#94: 8 tokens, no comma → phrase mode.
    expect($this->sanitizer->toMatchExpression('Senior Full Stack Engineer (f/m/d) - Node'))
        ->toBe('"Senior Full Stack Engineer f m d Node" OR NEAR("Senior" "Full" "Stack" "Engineer" "f" "m" "d" "Node", 100)');
});

test('unicode word characters survive (German, Greek) in phrase mode', function () {
    expect($this->sanitizer->toMatchExpression('Softwareentwickler (m/w/d) Bürokauffrau'))
        ->toBe('"Softwareentwickler m w d Bürokauffrau" OR NEAR("Softwareentwickler" "m" "w" "d" "Bürokauffrau", 100)');

    expect($this->sanitizer->toMatchExpression('μηχανικός λογισμικού'))
        ->toBe('"μηχανικός λογισμικού" OR NEAR("μηχανικός" "λογισμικού", 100)');
});

test('quotes/asterisks/colons in input cannot inject operators (phrase mode)', function () {
    expect($this->sanitizer->toMatchExpression('"drop" OR title:foo*'))
        ->toBe('"drop OR title foo" OR NEAR("drop" "OR" "title" "foo", 100)');
});

// ---------------------------------------------------------------------------
// Keyword mode — #94 explicit scattered-keyword intent via comma.
// ---------------------------------------------------------------------------

test('keyword mode: each comma-separated chunk becomes its own phrase', function () {
    // Chunked semantic (refinement after #94 Increment 2): the user's
    // intuition is that spaces within a chunk mean "treat together."
    // Three chunks here: "react", "lead", "ai native" → last becomes
    // a phrase literal.
    expect($this->sanitizer->toMatchExpression('react, lead, ai native'))
        ->toBe('"react" "lead" "ai native"');
});

test('keyword mode: all-single-word chunks reduce to flat word-bag', function () {
    // When every chunk happens to be a single word, the result is
    // identical to today's pre-#94 flat AND'd word-bag. This preserves
    // back-compat for the common `python, berlin` shape.
    expect($this->sanitizer->toMatchExpression('python, berlin'))
        ->toBe('"python" "berlin"');
});

test('keyword mode: multi-word chunks become phrase literals', function () {
    // Real candidate use case: searching for tech with multi-word
    // names. "machine learning" must match as a phrase, not as the
    // separate words "machine" and "learning" scattered apart.
    expect($this->sanitizer->toMatchExpression('react, lead, machine learning'))
        ->toBe('"react" "lead" "machine learning"');
});

test('keyword mode: chunks tokenize internally so non-word punctuation is stripped', function () {
    // Within a chunk, "Vue.js" tokenizes to ["Vue", "js"] → becomes
    // phrase literal "Vue js". The comma is the only chunk delimiter.
    expect($this->sanitizer->toMatchExpression('Laravel , Vue.js , Berlin'))
        ->toBe('"Laravel" "Vue js" "Berlin"');
});

test('keyword mode: empty chunks from duplicated/leading/trailing commas are dropped', function () {
    expect($this->sanitizer->toMatchExpression('react,,lead'))->toBe('"react" "lead"');
    expect($this->sanitizer->toMatchExpression(',react, lead,'))->toBe('"react" "lead"');
});

test('keyword mode: chunk with only punctuation is dropped, others survive', function () {
    // Middle chunk tokenizes to [] and is dropped — does NOT cause
    // the whole expression to collapse.
    expect($this->sanitizer->toMatchExpression('react, !!!, lead'))
        ->toBe('"react" "lead"');
});

// ---------------------------------------------------------------------------
// Edge cases at the mode boundary.
// ---------------------------------------------------------------------------

test('trailing comma with only one resulting word falls through to single-word path', function () {
    // A single token can't really be a phrase OR a keyword list; the
    // 1-token branch is hit before the keyword-mode branch. Result is
    // identical to typing the bare word.
    expect($this->sanitizer->toMatchExpression('react,'))->toBe('"react"');
});

test('a pure-punctuation query yields the zero-match sentinel', function () {
    expect($this->sanitizer->toMatchExpression('////'))->toBe(FtsQuerySanitizer::NO_MATCH);
    expect($this->sanitizer->toMatchExpression('()-:'))->toBe(FtsQuerySanitizer::NO_MATCH);
    expect($this->sanitizer->toMatchExpression(''))->toBe(FtsQuerySanitizer::NO_MATCH);
});

test('only-commas input yields the zero-match sentinel', function () {
    expect($this->sanitizer->toMatchExpression(',,,'))->toBe(FtsQuerySanitizer::NO_MATCH);
});

// ---------------------------------------------------------------------------
// wasPhraseModeUsed() — used by the empty-state UI to show the
// comma-syntax tip only when phrase mode was actually used.
// ---------------------------------------------------------------------------

test('wasPhraseModeUsed is true for multi-word input without comma', function () {
    expect($this->sanitizer->wasPhraseModeUsed('Strategic Technology Lead'))->toBeTrue();
    expect($this->sanitizer->wasPhraseModeUsed('python berlin'))->toBeTrue();
});

test('wasPhraseModeUsed is false for single-word input', function () {
    expect($this->sanitizer->wasPhraseModeUsed('python'))->toBeFalse();
});

test('wasPhraseModeUsed is false when input contains a comma (keyword mode)', function () {
    expect($this->sanitizer->wasPhraseModeUsed('react, lead, ai native'))->toBeFalse();
    expect($this->sanitizer->wasPhraseModeUsed('python, berlin'))->toBeFalse();
});

test('wasPhraseModeUsed is false for input with no word tokens (NO_MATCH path)', function () {
    expect($this->sanitizer->wasPhraseModeUsed(''))->toBeFalse();
    expect($this->sanitizer->wasPhraseModeUsed('////'))->toBeFalse();
    expect($this->sanitizer->wasPhraseModeUsed(',,,'))->toBeFalse();
});

test('wasPhraseModeUsed is false when comma trims input to a single token', function () {
    // "react," → 1 token → single-word path, not phrase mode.
    expect($this->sanitizer->wasPhraseModeUsed('react,'))->toBeFalse();
});

// ---------------------------------------------------------------------------
// Per-tokenizer NEAR distance (#116) — unicode61 uses NEAR(25); trigram
// keeps NEAR(100) from #94's calibration. Token shape is otherwise
// identical across tokenizers (same Unicode word-token split, same
// phrase/keyword/single-word branches), so the same sanitized expression
// is safe to bind against either index — only the NEAR distance differs.
// ---------------------------------------------------------------------------

test('phrase mode defaults to NEAR(100) for trigram', function () {
    expect($this->sanitizer->toMatchExpression('postgres backend'))
        ->toBe('"postgres backend" OR NEAR("postgres" "backend", 100)');
});

test('phrase mode emits NEAR(100) when trigram is explicit', function () {
    expect($this->sanitizer->toMatchExpression('postgres backend', FtsTokenizer::Trigram))
        ->toBe('"postgres backend" OR NEAR("postgres" "backend", 100)');
});

test('phrase mode emits NEAR(25) when unicode61 is specified', function () {
    expect($this->sanitizer->toMatchExpression('postgres backend', FtsTokenizer::Unicode61))
        ->toBe('"postgres backend" OR NEAR("postgres" "backend", 25)');
});

test('single-word path emits identical expression across tokenizers (no NEAR)', function () {
    expect($this->sanitizer->toMatchExpression('python', FtsTokenizer::Trigram))
        ->toBe('"python"');
    expect($this->sanitizer->toMatchExpression('python', FtsTokenizer::Unicode61))
        ->toBe('"python"');
});

test('keyword mode emits identical expression across tokenizers (no NEAR)', function () {
    // Keyword mode (comma) joins each chunk as its own phrase literal —
    // no NEAR operator anywhere, so the unicode61/trigram choice is moot.
    expect($this->sanitizer->toMatchExpression('react, lead, ai native', FtsTokenizer::Trigram))
        ->toBe('"react" "lead" "ai native"');
    expect($this->sanitizer->toMatchExpression('react, lead, ai native', FtsTokenizer::Unicode61))
        ->toBe('"react" "lead" "ai native"');
});

test('NO_MATCH sentinel is tokenizer-independent', function () {
    expect($this->sanitizer->toMatchExpression('', FtsTokenizer::Trigram))
        ->toBe(FtsQuerySanitizer::NO_MATCH);
    expect($this->sanitizer->toMatchExpression('', FtsTokenizer::Unicode61))
        ->toBe(FtsQuerySanitizer::NO_MATCH);
});
