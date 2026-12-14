<?php

use App\Console\Commands\ImportImagineData;
use Illuminate\Console\OutputStyle;
use Illuminate\Support\Facades\DB;
use Symfony\Component\Console\Input\ArrayInput;
use Symfony\Component\Console\Output\NullOutput;

/**
 * Tests for ImportImagineData::seedDeletedListings() — the tombstone-insert
 * pass that fixes #48.
 *
 * Pattern: build a tiny tmp fixture (deleted_ids.json + a few per-job/{id}.json
 * files), point the import config at it, invoke the protected method via
 * reflection on a fresh command instance. Asserts run against the DB shaped by
 * RefreshDatabase + manual organization pre-seeding.
 */
beforeEach(function () {
    // Schema is in place via RefreshDatabase, but the listings/organizations
    // migrations don't seed anything; the import command's caller is what
    // populates them. We pre-seed organizations as needed per test.
    $this->tempDir = sys_get_temp_dir().'/seed_deleted_listings_test_'.uniqid();
    mkdir($this->tempDir);
    mkdir($this->tempDir.'/per_job');
    $this->sidecarPath = $this->tempDir.'/deleted_ids.json';

    // Override the two config keys the method reads; everything else in the
    // import config stays at its real value, but this test never touches it.
    config([
        'imagine_import.optional_sources.deleted_ids' => $this->sidecarPath,
        'imagine_import.sources.per_job_dir' => $this->tempDir.'/per_job',
    ]);
});

afterEach(function () {
    // Recursive cleanup of tmp dir (small fixtures, no symlinks).
    if (isset($this->tempDir) && is_dir($this->tempDir)) {
        $iter = new RecursiveIteratorIterator(
            new RecursiveDirectoryIterator($this->tempDir, FilesystemIterator::SKIP_DOTS),
            RecursiveIteratorIterator::CHILD_FIRST,
        );
        foreach ($iter as $f) {
            $f->isDir() ? rmdir($f->getRealPath()) : unlink($f->getRealPath());
        }
        rmdir($this->tempDir);
    }
});

/**
 * Write a per-job JSON file under the test's tmp `per_job/` dir.
 */
function writePerJob(string $tempDir, int $id, array $payload): void
{
    file_put_contents("{$tempDir}/per_job/{$id}.json", json_encode($payload));
}

/**
 * Minimal valid per-job JSON for tombstone tests.
 */
function makePerJob(int $id, int $orgId, string $orgName, ?string $orgSlug = null, array $extras = []): array
{
    return array_merge([
        'id' => $id,
        'title' => "Test Job {$id}",
        'url' => "https://example.test/jobs/{$id}",
        'description' => '<p>A test description.</p>',
        'postedAt' => '2026-01-01T00:00:00.000Z',
        'organization' => [
            'id' => $orgId,
            'name' => $orgName,
            'slug' => $orgSlug,
            'logoUrl' => null,
            'approxEmployees' => null,
            'stage' => null,
        ],
    ], $extras);
}

/**
 * Pre-seed an organization row (so the FK works for tombstones referencing it).
 */
function seedOrg(int $id, string $slug, string $name): void
{
    DB::table('organizations')->insert([
        'id' => $id, 'slug' => $slug, 'name' => $name,
        'logo_url' => null, 'head_count' => null, 'stage' => null,
    ]);
}

/**
 * Pre-seed an ACTIVE listing row for {$id}. Reuses the command's own
 * buildTombstoneRow() to produce a schema-valid row, then flips is_deleted
 * to false so it reads as a live listing. Models the "re-listed" case where
 * the same id is in both the fresh crawl AND the deleted_ids sidecar.
 */
function seedActiveListing(int $id, int $orgId, string $orgName, ?string $orgSlug = null): void
{
    $cmd = app(ImportImagineData::class);
    $ref = new ReflectionMethod($cmd, 'buildTombstoneRow');
    $ref->setAccessible(true);
    $row = $ref->invoke($cmd, $id, makePerJob($id, $orgId, $orgName, $orgSlug));
    $row['is_deleted'] = false;
    DB::table('listings')->insert($row);
}

/**
 * Invoke the protected ImportImagineData::seedDeletedListings() method.
 *
 * @return array{inserted: int, orphan_orgs_added: int, skipped_no_per_job: int, skipped_malformed: int, skipped_active: int, deletions_known: bool}
 */
function callSeedDeletedListings(): array
{
    $cmd = app(ImportImagineData::class);
    $cmd->setOutput(new OutputStyle(
        new ArrayInput([]),
        new NullOutput,
    ));
    $ref = new ReflectionMethod($cmd, 'seedDeletedListings');
    $ref->setAccessible(true);

    return $ref->invoke($cmd);
}

it('inserts a tombstone when per-job JSON exists and org is already in DB', function () {
    seedOrg(1001, 'acme', 'Acme Corp');
    writePerJob($this->tempDir, 5001, makePerJob(5001, 1001, 'Acme Corp', 'acme'));
    file_put_contents($this->sidecarPath, json_encode([5001]));

    $result = callSeedDeletedListings();

    expect($result['deletions_known'])->toBeTrue();
    expect($result['inserted'])->toBe(1);
    expect($result['orphan_orgs_added'])->toBe(0);
    expect($result['skipped_no_per_job'])->toBe(0);
    expect($result['skipped_malformed'])->toBe(0);

    $tombstone = DB::table('listings')->where('id', 5001)->first();
    expect($tombstone)->not->toBeNull();
    expect((bool) $tombstone->is_deleted)->toBeTrue();
    expect($tombstone->organization_id)->toBe(1001);
    expect($tombstone->title)->toBe('Test Job 5001');
    expect($tombstone->primary_language)->toBeNull();
    expect($tombstone->seniority)->toBeNull();
    expect($tombstone->work_mode)->toBeNull();
    expect($tombstone->dedup_canonical_id)->toBeNull();
    expect((int) $tombstone->cluster_size)->toBe(1);
    expect((bool) $tombstone->is_canonical)->toBeTrue();
    expect((bool) $tombstone->is_polluted)->toBeFalse();
});

it('recovers an orphan organization when the deleted ID references an org missing from DB', function () {
    // No org pre-seeded for id=2002 — this is the orphan branch.
    writePerJob($this->tempDir, 5002, makePerJob(5002, 2002, 'Ghost Inc', 'ghost-inc'));
    file_put_contents($this->sidecarPath, json_encode([5002]));

    $result = callSeedDeletedListings();

    expect($result['inserted'])->toBe(1);
    expect($result['orphan_orgs_added'])->toBe(1);

    $org = DB::table('organizations')->where('id', 2002)->first();
    expect($org)->not->toBeNull();
    expect($org->slug)->toBe('ghost-inc');
    expect($org->name)->toBe('Ghost Inc');

    $tombstone = DB::table('listings')->where('id', 5002)->first();
    expect($tombstone->organization_id)->toBe(2002);
});

it('de-dupes orphan orgs across multiple deleted IDs that share the same org', function () {
    writePerJob($this->tempDir, 5003, makePerJob(5003, 3003, 'Mass Layoffs LLC', 'mass-layoffs'));
    writePerJob($this->tempDir, 5004, makePerJob(5004, 3003, 'Mass Layoffs LLC', 'mass-layoffs'));
    writePerJob($this->tempDir, 5005, makePerJob(5005, 3003, 'Mass Layoffs LLC', 'mass-layoffs'));
    file_put_contents($this->sidecarPath, json_encode([5003, 5004, 5005]));

    $result = callSeedDeletedListings();

    expect($result['inserted'])->toBe(3);
    expect($result['orphan_orgs_added'])->toBe(1);
    expect((int) DB::table('organizations')->where('id', 3003)->count())->toBe(1);
    expect((int) DB::table('listings')->where('organization_id', 3003)->count())->toBe(3);
});

it('counts and skips deleted IDs whose per-job JSON file is missing on disk', function () {
    seedOrg(4004, 'present', 'Present Co');
    // Only write per-job for one of two IDs.
    writePerJob($this->tempDir, 5006, makePerJob(5006, 4004, 'Present Co', 'present'));
    file_put_contents($this->sidecarPath, json_encode([5006, 5007]));

    $result = callSeedDeletedListings();

    expect($result['inserted'])->toBe(1);
    expect($result['skipped_no_per_job'])->toBe(1);
    expect($result['skipped_malformed'])->toBe(0);
    expect((int) DB::table('listings')->count())->toBe(1);
});

it('counts and skips deleted IDs whose per-job JSON is null or missing org', function () {
    seedOrg(4005, 'whatever', 'Whatever Co');
    // Three malformed shapes: literal null, missing organization key, JSON garbage.
    file_put_contents($this->tempDir.'/per_job/5008.json', 'null');
    file_put_contents($this->tempDir.'/per_job/5009.json', json_encode(['id' => 5009, 'title' => 'No Org']));
    file_put_contents($this->tempDir.'/per_job/5010.json', '{not valid json');
    file_put_contents($this->sidecarPath, json_encode([5008, 5009, 5010]));

    $result = callSeedDeletedListings();

    expect($result['inserted'])->toBe(0);
    expect($result['skipped_malformed'])->toBe(3);
    expect((int) DB::table('listings')->count())->toBe(0);
});

it('skips a deleted ID that is also live in the fresh crawl (re-listed) instead of colliding on the PK', function () {
    seedOrg(7007, 'relisted', 'Relisted Co');
    // The job is ALREADY in the DB as an ACTIVE listing (seedListings inserted
    // it from the fresh crawl) AND it appears in the deleted_ids sidecar.
    seedActiveListing(7012, 7007, 'Relisted Co', 'relisted');
    writePerJob($this->tempDir, 7012, makePerJob(7012, 7007, 'Relisted Co', 'relisted'));
    file_put_contents($this->sidecarPath, json_encode([7012]));

    $result = callSeedDeletedListings();

    // Skipped, not tombstoned — and crucially NOT a UNIQUE-constraint crash.
    expect($result['skipped_active'])->toBe(1);
    expect($result['inserted'])->toBe(0);

    // Exactly one row for the id, still ACTIVE (no duplicate, no tombstone).
    expect((int) DB::table('listings')->where('id', 7012)->count())->toBe(1);
    expect((bool) DB::table('listings')->where('id', 7012)->first()->is_deleted)->toBeFalse();
});

it('tombstones genuinely-deleted IDs while skipping re-listed active ones in the same batch', function () {
    seedOrg(7008, 'mixed', 'Mixed Co');
    seedActiveListing(7013, 7008, 'Mixed Co', 'mixed'); // re-listed → active
    writePerJob($this->tempDir, 7013, makePerJob(7013, 7008, 'Mixed Co', 'mixed'));
    writePerJob($this->tempDir, 7014, makePerJob(7014, 7008, 'Mixed Co', 'mixed')); // genuinely gone
    file_put_contents($this->sidecarPath, json_encode([7013, 7014]));

    $result = callSeedDeletedListings();

    expect($result['skipped_active'])->toBe(1);
    expect($result['inserted'])->toBe(1);
    expect((bool) DB::table('listings')->where('id', 7013)->first()->is_deleted)->toBeFalse(); // stayed active
    expect((bool) DB::table('listings')->where('id', 7014)->first()->is_deleted)->toBeTrue();  // tombstoned
});

it('returns a no-op result when the sidecar file is absent', function () {
    // Don't write the sidecar.
    $result = callSeedDeletedListings();

    expect($result['deletions_known'])->toBeFalse();
    expect($result['inserted'])->toBe(0);
    expect($result['orphan_orgs_added'])->toBe(0);
    expect($result['skipped_no_per_job'])->toBe(0);
    expect($result['skipped_malformed'])->toBe(0);
});

it('populates description_text and posted_at from the per-job JSON', function () {
    seedOrg(6006, 'descco', 'DescCo');
    writePerJob($this->tempDir, 5011, makePerJob(5011, 6006, 'DescCo', 'descco', [
        'description' => '<div>Hello <strong>world</strong> &mdash; apply now.</div>',
        'postedAt' => '2025-06-15T12:34:56.000Z',
    ]));
    file_put_contents($this->sidecarPath, json_encode([5011]));

    $result = callSeedDeletedListings();

    expect($result['inserted'])->toBe(1);

    $row = DB::table('listings')->where('id', 5011)->first();
    expect($row->description_text)->toBe('Hello world — apply now.');
    expect((bool) $row->has_description)->toBeTrue();
    expect((int) $row->posted_at)->toBe(strtotime('2025-06-15T12:34:56.000Z'));
    // created_at falls back to posted_at when per-job carries no createdAt.
    expect((int) $row->created_at)->toBe((int) $row->posted_at);
});
