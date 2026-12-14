"""Derive the new / retained / deleted ID sets for the 2026-05-09 refresh.

The 2026-05-09 `bin/refresh.sh --full-recrawl` produced a +185 net change but
~31% identity churn (3,812 new + 3,595 deleted IDs). The crawler logged the
*counts* in `manifest.json` but not the *lists*. This script derives the
lists by diffing the current `research/filtered_crawl/listing_pages/` against
the pre-refresh snapshot under `_backup_2026-05-09T11-13-25/listing_pages/`.

The three outputs feed downstream recalibration investigations (issue #47):
  - Task 3 sanity-comparison: retained-vs-new slice analysis for `seniority`
    (+4pp drift) and `extracted_years_min` (-2pp drift)
  - Task 1 Phase 4 vocab discovery: new-records-only filtered sample

Stdlib only. Run from project root:

    python3 research/recalibration_2026_05_09/derive_id_sets.py

Outputs (under research/recalibration_2026_05_09/):
  - new_ids.json          — IDs present in current corpus, not in backup
  - retained_ids.json     — IDs present in both
  - deleted_ids_check.json — IDs in backup but not in current (cross-check
                             against `deleted_ids.json` written by Layer 1)
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
CURRENT_PAGES = ROOT / "research" / "filtered_crawl" / "listing_pages"
BACKUP_PAGES = (
    ROOT
    / "research"
    / "filtered_crawl"
    / "_backup_2026-05-09T11-13-25"
    / "listing_pages"
)
LAYER1_DELETED = ROOT / "research" / "filtered_crawl" / "deleted_ids.json"

OUTDIR = Path(__file__).parent
OUT_NEW = OUTDIR / "new_ids.json"
OUT_RETAINED = OUTDIR / "retained_ids.json"
OUT_DELETED_CHECK = OUTDIR / "deleted_ids_check.json"


def _collect_ids(pages_dir: Path) -> set[int]:
    """Scan listing pages and collect job IDs."""
    if not pages_dir.is_dir():
        raise SystemExit(f"Missing listing_pages dir: {pages_dir}")
    ids: set[int] = set()
    page_files = sorted(pages_dir.glob("page-*.json"))
    if not page_files:
        raise SystemExit(f"No page-*.json files under {pages_dir}")
    for page_path in page_files:
        with page_path.open() as fh:
            payload = json.load(fh)
        jobs = payload.get("results", {}).get("jobs", []) or []
        for job in jobs:
            jid = job.get("id")
            if isinstance(jid, int):
                ids.add(jid)
    return ids


def main() -> None:
    print(f"Reading current pages from: {CURRENT_PAGES}")
    current_ids = _collect_ids(CURRENT_PAGES)
    print(f"  → {len(current_ids):,} unique IDs in current corpus")

    print(f"Reading backup pages from:  {BACKUP_PAGES}")
    backup_ids = _collect_ids(BACKUP_PAGES)
    print(f"  → {len(backup_ids):,} unique IDs in pre-refresh backup")

    new_ids = sorted(current_ids - backup_ids)
    retained_ids = sorted(current_ids & backup_ids)
    deleted_check = sorted(backup_ids - current_ids)

    OUT_NEW.write_text(json.dumps(new_ids, indent=0) + "\n")
    OUT_RETAINED.write_text(json.dumps(retained_ids, indent=0) + "\n")
    OUT_DELETED_CHECK.write_text(json.dumps(deleted_check, indent=0) + "\n")

    print()
    print(f"  new_ids        = {len(new_ids):,}  →  {OUT_NEW.name}")
    print(f"  retained_ids   = {len(retained_ids):,}  →  {OUT_RETAINED.name}")
    print(f"  deleted_check  = {len(deleted_check):,}  →  {OUT_DELETED_CHECK.name}")
    print(
        f"  sum-check: new + retained = {len(new_ids) + len(retained_ids):,}"
        f" (should equal current = {len(current_ids):,})"
    )
    print(
        f"  sum-check: deleted + retained = {len(deleted_check) + len(retained_ids):,}"
        f" (should equal backup = {len(backup_ids):,})"
    )

    if LAYER1_DELETED.is_file():
        layer1 = set(json.loads(LAYER1_DELETED.read_text()))
        match = set(deleted_check) == layer1
        print()
        print(f"  Layer 1 deleted_ids.json: {len(layer1):,} IDs")
        print(f"  Match with our diff:      {'YES' if match else 'NO'}")
        if not match:
            only_diff = set(deleted_check) - layer1
            only_layer1 = layer1 - set(deleted_check)
            if only_diff:
                print(f"    only in our diff ({len(only_diff):,}): "
                      f"{sorted(only_diff)[:5]}...")
            if only_layer1:
                print(f"    only in Layer 1 ({len(only_layer1):,}): "
                      f"{sorted(only_layer1)[:5]}...")


if __name__ == "__main__":
    main()
