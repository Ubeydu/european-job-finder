<?php

use App\Http\Controllers\ResultsController;
use App\Imagine\Search\FilterStateCodec;
use Illuminate\Support\Facades\Cache;

/**
 * Deploy perf-caching (#137): the results page is wrapped in Cache::remember in
 * production (the corpus is read-only per deploy, so a cached page can never be
 * stale). Dev/test stay uncached so results are always fresh. Feature layer —
 * the empty RefreshDatabase DB is fine; this asserts the cache wiring + key, not
 * the data.
 */
it('caches the results-page payload in production', function () {
    $this->app['env'] = 'production';

    $partial = app(FilterStateCodec::class)->decode(filter: null, q: null);
    $key = ResultsController::cacheKey($partial, 1, 20);

    expect(Cache::has($key))->toBeFalse();

    $this->get('/')->assertOk();

    expect(Cache::has($key))->toBeTrue();
});

it('does not cache the results page outside production', function () {
    $partial = app(FilterStateCodec::class)->decode(filter: null, q: null);
    $key = ResultsController::cacheKey($partial, 1, 20);

    $this->get('/')->assertOk();

    expect(Cache::has($key))->toBeFalse();
});

it('keys distinct filter states to distinct cache entries', function () {
    $codec = app(FilterStateCodec::class);
    $a = ResultsController::cacheKey($codec->decode(filter: null, q: null), 1, 20);
    $b = ResultsController::cacheKey($codec->decode(filter: null, q: 'developer'), 1, 20);
    $c = ResultsController::cacheKey($codec->decode(filter: null, q: null), 2, 20);

    expect($a)->not->toBe($b)
        ->and($a)->not->toBe($c);
});
