<?php

namespace App\Imagine;

/**
 * Loads the optional ghost-job sidecar produced by
 * `research/filtered_crawl.py --full` (per #42 Increment 14).
 *
 * The sidecar at `research/filtered_crawl/deleted_ids.json` is a flat
 * JSON array of integer job IDs that were on disk before a full Layer 1
 * walk but were NOT seen during it — meaning the source has removed them.
 *
 * Absence of the file is the common case (most refresh runs use the
 * incremental Layer 1 crawler, which can't detect deletions). The loader
 * tolerates this by returning an empty set, in which case the import
 * command imports every listing as not-deleted (today's default).
 *
 * Returns a set-shaped array `[id => true, ...]` for O(1) `isset()`
 * lookup at the import-loop hot path.
 */
class DeletedIdSet
{
    /**
     * Load the sidecar from a path. Tolerated missing/malformed.
     *
     * @return array<int, true>
     */
    public static function fromPath(string $path): array
    {
        if (! file_exists($path)) {
            return [];
        }
        $raw = file_get_contents($path);
        if ($raw === false) {
            return [];
        }
        $ids = json_decode($raw, true);
        if (! is_array($ids)) {
            return [];
        }

        $set = [];
        foreach ($ids as $id) {
            if (is_int($id)) {
                $set[$id] = true;
            } elseif (is_string($id) && ctype_digit($id)) {
                $set[(int) $id] = true;
            }
            // Anything else (floats, strings with non-digit chars, nested
            // structures): silently skipped — treat the file as
            // partially-corrupt rather than failing the whole import.
        }

        return $set;
    }

    /**
     * Convenience constructor that pulls the path from the import config.
     *
     * @return array<int, true>
     */
    public static function fromConfig(): array
    {
        $path = config('imagine_import.optional_sources.deleted_ids');
        if (! is_string($path)) {
            return [];
        }

        return self::fromPath($path);
    }
}
