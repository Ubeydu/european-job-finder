"""Filter-aware listing crawler: Tier 4 Europe (EU + EEA + CH + UK).

Listings only — per-job HTML phase happens in a follow-up script after
inspecting the listing data.

Incremental design: the Imagine API sorts results by `createdAt` descending,
so new jobs always appear at the front (page 0). This script:

  1. Builds a set of already-known job IDs from existing on-disk pages.
  2. Always re-fetches page 0 (overwriting any cached version) — that's
     where new jobs surface.
  3. Walks pages 1..N forward, fetching and overwriting as it goes.
  4. Stops as soon as a page introduces zero new IDs — meaning we've
     reached the section of the listing that's already on disk.

On a fresh first crawl, every page has 20 new IDs and the loop runs to
the end. On a re-run after some new jobs were added, the loop terminates
within the first few pages; total wall time is seconds-to-minutes rather
than the full multi-minute first-time cost.

Full-walk mode (`--full`): disables the early-termination logic and walks
every page from 0 to last_page. After the walk, computes the set of IDs
that were on disk BEFORE the walk but were NOT seen DURING the walk —
those are jobs that have been removed from the source. Writes that set to
`research/filtered_crawl/deleted_ids.json`. Costs ~5-15 minutes wall-clock
(1,183 paginated requests at the current 0.3s throttle). Use when you want
ghost-job detection (per #42 Increment 14).
"""
import argparse
import json
import math
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "filtered_crawl"
LISTING = OUT / "listing_pages"
LISTING.mkdir(parents=True, exist_ok=True)

ENDPOINT = "https://api.getro.com/api/v2/collections/6032/search/jobs"
UA = "ImagineBerlin-Internal/0.1 (contact: contact@example.com)"

TIER4 = [
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia",
    "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
    "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg",
    "Malta", "Netherlands", "Poland", "Portugal", "Romania", "Slovakia",
    "Slovenia", "Spain", "Sweden",
    "Iceland", "Liechtenstein", "Norway",
    "Switzerland", "United Kingdom",
]

FILTERS = {"searchable_locations": TIER4}
HITS_PER_PAGE = 20
THROTTLE = 0.3

DELETED_IDS_PATH = OUT / "deleted_ids.json"


def api_post(body: dict) -> dict:
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": UA,
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def fetch_page(page: int) -> dict:
    return api_post({
        "hitsPerPage": HITS_PER_PAGE,
        "page": page,
        "filters": FILTERS,
        "query": "",
    })


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Filter-aware Tier-4 listing crawler. "
                    "Default: incremental (stops on first all-known-IDs page). "
                    "--full: walks every page; emits deleted_ids.json sidecar.",
    )
    p.add_argument(
        "--full",
        action="store_true",
        help="Disable early termination; walk every page (~5-15 min wall-clock). "
             "Required for ghost-job (deletion) detection.",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    t0 = time.time()

    # Build set of already-known job IDs from existing on-disk pages.
    # Empty on a fresh run; populated on a re-run. Drives the
    # forward-incremental termination below AND the deletion-detection
    # diff in --full mode.
    known_ids_before: set[int] = set()
    for pf in sorted(LISTING.glob("page-*.json")):
        try:
            cached = json.loads(pf.read_text())
            for job in cached.get("results", {}).get("jobs", []):
                if "id" in job:
                    known_ids_before.add(int(job["id"]))
        except (json.JSONDecodeError, OSError):
            continue
    if known_ids_before:
        print(f"Building from {len(known_ids_before):,} known job IDs on disk "
              f"(mode: {'FULL walk (deletion-detection)' if args.full else 'incremental'})")

    # Tracks IDs seen during THIS run's API responses. Used to compute
    # deletion candidates in --full mode (= known_ids_before − seen_ids_run).
    # In incremental mode this only contains IDs from the pages we walked,
    # so the diff is meaningless — deletion-detection requires --full.
    seen_ids_run: set[int] = set()

    # Page 0 is ALWAYS re-fetched and overwritten — that's where new jobs
    # surface (API sorts by createdAt desc). Caching page 0 across runs
    # would silently miss every new job ever added.
    first = fetch_page(0)
    count = first["results"]["count"]
    last_page = math.ceil(count / HITS_PER_PAGE) - 1
    print(f"Tier 4 candidate pool: {count:,} jobs across {last_page + 1:,} pages")

    out0 = LISTING / "page-0000.json"
    out0.write_text(json.dumps(first, indent=2))
    new_ids_run = 0
    new_on_page0 = 0
    for j in first["results"]["jobs"]:
        if "id" not in j:
            continue
        jid = int(j["id"])
        seen_ids_run.add(jid)
        if jid not in known_ids_before:
            new_on_page0 += 1
            new_ids_run += 1
    print(f"  saved page 0 ({len(first['results']['jobs'])} jobs, "
          f"{new_on_page0} new)")

    fetched = 1

    # --full forces a walk through every page regardless of "all-known-IDs"
    # status; required for deletion detection. Default mode terminates as
    # soon as a page introduces no new IDs.
    early_terminate_allowed = not args.full

    if (early_terminate_allowed
            and new_on_page0 == 0
            and len(known_ids_before) > len(first["results"]["jobs"])):
        # Page 0 has no new IDs AND we have a meaningful prior corpus.
        # Pages 1..N can only contain jobs already on disk; safe to stop.
        print("  page 0 had 0 new IDs — corpus is already up to date")
    else:
        for page in range(1, last_page + 1):
            time.sleep(THROTTLE)
            data = fetch_page(page)
            out = LISTING / f"page-{page:04d}.json"
            out.write_text(json.dumps(data, indent=2))
            fetched += 1

            new_on_page = 0
            for j in data["results"]["jobs"]:
                if "id" not in j:
                    continue
                jid = int(j["id"])
                seen_ids_run.add(jid)
                if jid not in known_ids_before:
                    new_on_page += 1
                    new_ids_run += 1

            if page % 25 == 0 or page == last_page or new_on_page == 0:
                n = len(data["results"]["jobs"])
                elapsed = time.time() - t0
                rate = fetched / elapsed if elapsed else 0
                eta = (last_page + 1 - page - 1) / rate if rate else 0
                print(f"  page {page:>4}/{last_page} -> {n} jobs, {new_on_page} new "
                      f"(elapsed {elapsed:.0f}s, eta {eta:.0f}s)")

            if new_on_page == 0 and early_terminate_allowed:
                print(f"  page {page}: 0 new IDs — terminating forward walk")
                break

    # Deletion detection: only meaningful in --full mode (where
    # seen_ids_run covers the entire current source). In incremental mode
    # we leave any existing deleted_ids.json untouched (a previous --full
    # run's sidecar is the authoritative deletion record).
    deleted_ids: list[int] = []
    if args.full:
        deleted_ids = sorted(known_ids_before - seen_ids_run)
        DELETED_IDS_PATH.write_text(json.dumps(deleted_ids, indent=2))
        print(f"\nDeletion detection: {len(deleted_ids):,} IDs were on disk "
              f"but NOT seen in the fresh walk; written to "
              f"{DELETED_IDS_PATH.relative_to(ROOT)}")

    elapsed = time.time() - t0
    manifest = {
        "filters": FILTERS,
        "hits_per_page": HITS_PER_PAGE,
        "throttle_s": THROTTLE,
        "count_at_crawl_time": count,
        "last_page": last_page,
        "pages_on_disk": len(list(LISTING.glob("page-*.json"))),
        "newly_fetched_this_run": fetched,
        "new_job_ids_discovered_this_run": new_ids_run,
        "full_walk_mode": args.full,
        "deletions_detected_this_run": len(deleted_ids) if args.full else None,
        "elapsed_s": round(elapsed, 1),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nDone in {elapsed:.0f}s. {manifest['pages_on_disk']} pages on disk "
          f"({manifest['newly_fetched_this_run']} re-fetched this run, "
          f"{manifest['new_job_ids_discovered_this_run']} new job IDs"
          f"{f', {len(deleted_ids)} deletions detected' if args.full else ''}).")


if __name__ == "__main__":
    main()
