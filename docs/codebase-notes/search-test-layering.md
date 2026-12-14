# Search / results-page test layering

## What This Covers

How tests for the `/` search+results stack are split across three Pest layers — **Feature** tests (empty DB), **Unit `*LiveCorpusTest`** tests (real corpus, no container), and **Unit Artisan-command tests** (container + real corpus) — and why a corpus-data assertion in the wrong layer silently "passes" or fails confusingly.

## Key Findings

### Feature tests run against an EMPTY database

`web/tests/Pest.php` applies `->use(RefreshDatabase::class)->in('Feature')`. Every Feature test gets a freshly migrated, **empty** SQLite DB — the ~836 MB live corpus at `web/database/database.sqlite` is NOT visible to them. Consequence: a Feature test that asserts real result rows (e.g. "a cluster head appears", "Germany returns ≥N jobs") will fail with confusing emptiness, OR pass for the wrong reason (`total === 0` is trivially true on an empty DB — that's exactly why the FE-6 `ResultsPageFe6Test` "over-constrained → 0 results" case passes; it's a render-contract assertion, not a data assertion).

- Feature tests here may only assert the **render contract**: Inertia component, prop presence/shape, URL round-trip (`filterStateRaw`/`filterState`), pagination/page numbers, codec behavior. Not corpus data.
- Examples: `tests/Feature/ResultsPageRoutingTest.php`, `ResultsPageFilterAxesTest.php`, `ResultsPageFe6Test.php`, `ResultsSearchSanitizationTest.php`.

### Corpus-data assertions live in Unit `*LiveCorpusTest` files

The convention is a `beforeEach` that opens the real sqlite file directly (`new PDO('sqlite:'.__DIR__.'/../../../database/database.sqlite')`) and `markTestSkipped` if absent — bypassing `RefreshDatabase` entirely. These build the collaborator with its manual constructor (not `::fromPdo`, which needs the Laravel container) and assert against actual corpus rows.

- Examples: `SearchServiceLiveCorpusTest`, `QueryBuilderLiveCorpusTest`, `HintsEngineLiveCorpusTest`, `CompositeScorerLiveCorpusTest`, and `ClusterMemberLoaderLiveCorpusTest` (FE-6 — verifies member loading, honest count, variation, cap, 0-member fallback).
- When adding behavior that depends on real data, the test goes here, NOT in Feature.

### Unit tests of Artisan commands — needs container + real-DB override

A third layer surfaced during #85: testing `php artisan imagine:scorer-bench` end-to-end via `Artisan::call(...)` requires the Laravel container (otherwise the facade throws `"A facade root has not been set"`) AND a real corpus (otherwise `DB::connection()->getPdo()` returns the empty `:memory:` DB that `phpunit.xml` overrides). Two-step recipe in the test file:

1. **`uses(Tests\TestCase::class);` at the top of the file** — bootstraps the container so `Artisan::call(...)` and the `config()` helper work. The default Unit suite does NOT extend `TestCase`, which is what causes the "facade root not set" error.
2. **In `beforeEach`, point `database.connections.sqlite` at the real corpus then purge the connection** — otherwise the artisan command's `DB::connection()->getPdo()` resolves to `:memory:` (from `phpunit.xml`'s `<env name="DB_DATABASE" value=":memory:"/>`) and the test fails with `"no such table: listings"`:

    ```php
    config(['database.connections.sqlite.database' => $this->dbPath]);
    \Illuminate\Support\Facades\DB::purge('sqlite');
    ```

- Example: `web/tests/Unit/Console/ScorerBenchCommandTest.php`. Read-only — no `RefreshDatabase` (would mutate the shared corpus AND defeat the whole point).
- Use `Artisan::call('<command>', [...])` rather than `$this->artisan(...)` — the latter is a Feature-test helper that doesn't exist on the Unit `TestCase`.
- Why not just make it a Feature test? Per the worktree-binding caveat below, Feature tests don't bind `RefreshDatabase` correctly in a worktree; Unit-with-`TestCase`-override works in both checkouts.

### Gotchas

- **Don't "fix" a data-dependent Feature test by seeding** — match the existing layering instead (move the data assertion to a `*LiveCorpusTest`). This bit FE-6: a Finanzcheck cluster assertion was written as a Feature test, failed on the empty DB, and was correctly relocated.
- **Worktree caveat (separate issue):** per the root `CLAUDE.md`, Pest Feature tests silently fail to bind `RefreshDatabase` when run from a non-main checkout (worktree) — symptoms like `"Target class [config] does not exist."`. That's infra, not a regression; run Feature tests from the main checkout `web/`. Unit `*LiveCorpusTest` work in both checkouts (they don't use the container or RefreshDatabase).
- IDE static analysis flags `$this->foo` set in a Pest `beforeEach` as `P1014 Undefined property` — false positive; the whole `*LiveCorpusTest` family uses this pattern.

## Files Involved

- `web/tests/Pest.php` — the `RefreshDatabase`-on-Feature binding (line ~18-24).
- `web/tests/Unit/Search/*LiveCorpusTest.php` — real-corpus assertions; copy the `beforeEach` PDO+skip pattern.
- `web/tests/Unit/Console/ScorerBenchCommandTest.php` — Artisan-command pattern; copy the `uses(TestCase::class)` + `config()` + `DB::purge('sqlite')` recipe.
- `web/tests/Feature/ResultsPage*Test.php` — render-contract only.
- `web/phpunit.xml` — the `<env name="DB_DATABASE" value=":memory:"/>` override that necessitates the real-DB swap in command tests.
- Root `CLAUDE.md` "Pest Feature tests don't bind … from a worktree" — the binding caveat.
