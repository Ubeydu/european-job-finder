<?php

use App\Imagine\DeletedIdSet;

/**
 * Tests for App\Imagine\DeletedIdSet — the loader for the optional
 * ghost-job sidecar produced by `research/filtered_crawl.py --full`
 * (per #42 Increment 14).
 *
 * Contract:
 *   - Missing file → empty set (the common case; no sidecar yet).
 *   - Empty array → empty set.
 *   - Array of integer IDs → set with those keys.
 *   - Array of digit-string IDs → set with int-cast keys.
 *   - Malformed JSON / wrong shape → empty set, no exception.
 *   - Mixed valid + invalid entries → only the valid ones make it.
 */

beforeEach(function () {
    $this->tempPath = tempnam(sys_get_temp_dir(), 'deleted_ids_test_');
});

afterEach(function () {
    if (isset($this->tempPath) && file_exists($this->tempPath)) {
        unlink($this->tempPath);
    }
});

it('returns an empty set when the file does not exist', function () {
    expect(DeletedIdSet::fromPath('/no/such/path/deleted_ids.json'))->toBe([]);
});

it('returns an empty set for an empty JSON array', function () {
    file_put_contents($this->tempPath, '[]');
    expect(DeletedIdSet::fromPath($this->tempPath))->toBe([]);
});

it('parses an array of integer IDs into a set', function () {
    file_put_contents($this->tempPath, json_encode([12345, 67890, 555]));
    $set = DeletedIdSet::fromPath($this->tempPath);
    expect($set)->toBe([12345 => true, 67890 => true, 555 => true]);
});

it('parses digit-string IDs as ints (handles JSON encoders that emit strings)', function () {
    file_put_contents($this->tempPath, json_encode(['12345', '67890']));
    $set = DeletedIdSet::fromPath($this->tempPath);
    expect($set)->toBe([12345 => true, 67890 => true]);
});

it('returns an empty set for malformed JSON', function () {
    file_put_contents($this->tempPath, 'not valid json {{{');
    expect(DeletedIdSet::fromPath($this->tempPath))->toBe([]);
});

it('returns an empty set when the JSON is the wrong shape', function () {
    file_put_contents($this->tempPath, '{"unexpected": "object"}');
    expect(DeletedIdSet::fromPath($this->tempPath))->toBe([]);

    file_put_contents($this->tempPath, '"a string"');
    expect(DeletedIdSet::fromPath($this->tempPath))->toBe([]);

    file_put_contents($this->tempPath, '42');
    expect(DeletedIdSet::fromPath($this->tempPath))->toBe([]);
});

it('skips invalid entries within an otherwise-valid array', function () {
    file_put_contents($this->tempPath, json_encode([
        12345,           // valid int
        'abc',           // string with non-digit chars — skipped
        '67890',         // digit-string — included
        3.14,            // float — skipped
        ['nested'],      // array — skipped
        null,            // null — skipped
        555,             // valid int
    ]));
    $set = DeletedIdSet::fromPath($this->tempPath);
    expect($set)->toBe([12345 => true, 67890 => true, 555 => true]);
});

it('produces O(1) isset() lookup keys (set shape, not list)', function () {
    file_put_contents($this->tempPath, json_encode([12345, 67890]));
    $set = DeletedIdSet::fromPath($this->tempPath);
    // Hot-path import code does isset($set[$id]); these must be array keys.
    expect(isset($set[12345]))->toBeTrue();
    expect(isset($set[67890]))->toBeTrue();
    expect(isset($set[99999]))->toBeFalse();
});
