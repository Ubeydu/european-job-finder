# Orphan per-job JSONs — 2026-05-09 refresh investigation

Closes [#49](https://github.com/Ubeydu/imaginejobs/issues/49). Investigates the gap between the import's `"5,485 skipped"` warning and the 3,595-entry `deleted_ids.json` sidecar produced by the 2026-05-09 `--full-recrawl`.

The short version: ~2,041 per-job JSONs sit on disk with no current listing-page record AND no entry in `deleted_ids.json`. They are real records from the original 2026-04-27 per-job crawl, dropped from source listings before the May-9 snapshot baseline was taken, so Layer 1's snapshot-to-snapshot deletion detector never saw them. They are harmless (~150 MB of disk) and the only user-visible side-effect was a misleading import warning, which is now tightened to distinguish "tombstoned upstream" from "pure orphan" (see [§4](#4-warning-tightening)).

## 1. Math reconciliation

| Set | Count |
| --- | ---: |
| `research/filtered_crawl/per_job/*.json` on disk | 28,721 |
| Current `research/filtered_crawl/listing_pages/` IDs | 23,773 |
| `research/filtered_crawl/deleted_ids.json` | 3,595 |
| `pipeline/data/lang_phase1/per_record_lang.jsonl` records | 28,706 |
| `lang_phase1 ∩ ¬listing` (the `"5,485 skipped"` warning) | **5,485** |
| **Disk orphans** (`per_job − listing − deleted`) | **2,041** |
| `lang_phase1 ∩ ¬listing ∩ ¬deleted` | 2,040 |

The issue's hypothesised `5,485 − 3,595 = 1,890` underestimated by ~150 because it implicitly assumed every deleted ID also lives in `lang_phase1`. About 150 don't — those are deletions detected against a state newer than the lang_phase1 build (or pre-lang_phase1-build records that vanished after lang_phase1 was generated). The two orphan definitions (disk-side vs lang_phase1-side) agree within 1 record (2,041 vs 2,040), confirming the issue's structural hypothesis even with the count adjustment.

## 2. Orphan identity — real records from the original April crawl

Spot-check + full-set inventory of the 2,041 disk orphans:

- **All 2,041 mtimes = 2026-04-27**, matching the original `filtered_per_job.py` per-job HTML fetch.
- **Shape: flat XHR-API records** (top-level `id` / `title` / `organization` / `description`), not the SSR-nested `__NEXT_DATA__` shape — same shape `filtered_per_job.py` writes today.
- **Top orgs**: Deutsche Post (915), Allianz (307), ALDI Nord (148), Bosch (93), Airbus (89), Scalable Capital (37), Delivery Hero (32), HelloFresh (30), Klüh (27), AUTO1 (26), Infineon (23) — mirrors the main corpus' org distribution. NOT a long-tail of weird companies; NOT random pre-Tier-4 entries.
- **Sample record** (`per_job/75322436.json`): ALDI Nord `Werkstudent im Verkauf (m/w/d)` in Hessisch Oldendorf, Germany, full description in German, `status: "active"`, `postedAt: 2026-04-18`, no `deactivatedAt` / `closedAt`. The source-side never marked this record as closed; it just stopped appearing in our listing crawl.
- **Tier-4 status**: `searchable_locations` is `null` on these flat-shape records (it's a listing-side field, not a per-job-side field), but `locations[].name` shows legitimate Tier-4 cities (Hessisch Oldendorf, etc.).

Conclusion: these are not test artifacts, pre-Tier-4-filter relics, or pre-[#39](https://github.com/Ubeydu/imaginejobs/issues/39)-filter relics. They are valid Tier-4 records that legitimately existed in the source listing at the moment of the April per-job crawl.

## 3. Mechanism — why Layer 1 didn't catch them

Layer 1's deletion detector in `bin/refresh.sh --full-recrawl` compares two snapshots:

- **Old snapshot**: `research/filtered_crawl/_backup_*/listing_pages/*.json` (taken just before the refresh kicks the new crawl).
- **New snapshot**: the fresh `research/filtered_crawl/listing_pages/*.json` written by the refresh.

Anything in old-but-not-new becomes a `deleted_ids.json` entry.

But: **zero of the 2,041 orphans appear in either of the two May-9 backup snapshots** (`_backup_2026-05-09T11-13-25` and `_backup_2026-05-09T11-35-51` — each containing 23,581 IDs). They were already gone from the listing-side before the May-9 baseline was taken, somewhere between the original 2026-04-27/28 listing crawl and whatever subsequent listing refresh produced the May-9 starting state.

So Layer 1 was correct for what it could see — its diff is mathematically exact between adjacent snapshots — but it has a structural blind spot for records that vanished between the original per-job fetch and the first snapshot that became a deletion baseline. This is a one-time history artifact; future refreshes will not re-create the gap because the May-9 backup is now the running baseline.

This is *not* a Layer 1 bug. It is a pre-existing-state limitation that surfaces only because per-job JSONs from the original April fetch outlived the listing-page snapshots they were originally fetched from.

## 4. Warning tightening

The user-visible side-effect of these orphans was the import warning at [`web/app/Console/Commands/ImportImagineData.php`](../../web/app/Console/Commands/ImportImagineData.php) (formerly line 497):

```
! 5,485 lang_phase1 ids had no matching listing-page record (skipped)
```

Post-[#48](https://github.com/Ubeydu/imaginejobs/issues/48) this is misleading. Of the 5,485 skipped IDs:

- **3,445 are tombstoned upstream** by `seedDeletedListings()` (they ARE represented in the DB as `is_deleted=true` rows, just not via the listing-row insert path that emits this warning).
- **2,040 are pure orphans** with no referent anywhere (this investigation's subject).

The warning has been tightened to distinguish the two:

```
! 5,485 lang_phase1 ids had no current listing-page record:
    → 3,445 will be tombstoned in seedDeletedListings() (deleted-from-source IDs)
    → 2,040 are pre-baseline-snapshot orphans (see docs/investigation/orphan_per_job_jsons.md)
```

The fall-back single-line message is preserved when the deletion sidecar is absent (i.e., the non-`--full-recrawl` import path, which doesn't have a deleted_ids.json to consult).

## 5. Disk cost & cleanup decision

- 2,041 files × ~75 KB average = **~150 MB** of dead per-job HTMLs.
- These files are not referenced by anything: not by `lang_phase1` (or any other phase output), not by current listing pages, not by deleted_ids.json. They cost only disk space.
- A cleanup script could trivially remove them. **Not done in this issue** per the issue's "Out of scope" section. If disk pressure becomes a concern, the one-shot deletion is `set(per_job glob) − lang_phase1_ids` (which is the 5,485-record union of "true orphans + deleted-from-source"); restricting to `set(per_job glob) − lang_phase1_ids − deleted_ids` would preserve the per-job JSONs that the tombstone seeder reads from. The investigation surfaced no value in keeping the pure-orphan slice around.

## 6. Verification recipe

To re-run the investigation math on a fresh state:

```python
import json
from pathlib import Path

per_job_ids = {int(p.stem) for p in Path('research/filtered_crawl/per_job').glob('*.json')}
listing_ids = set()
for p in Path('research/filtered_crawl/listing_pages').glob('*.json'):
    for rec in json.loads(p.read_text()).get('results', {}).get('jobs', []):
        listing_ids.add(rec['id'])
deleted_ids = set(json.loads(Path('research/filtered_crawl/deleted_ids.json').read_text()))

orphans = per_job_ids - listing_ids - deleted_ids
print(f'per_job={len(per_job_ids)}  listing={len(listing_ids)}  deleted={len(deleted_ids)}  orphans={len(orphans)}')
```

Expected current output: `per_job=28721  listing=23773  deleted=3595  orphans=2041`.
