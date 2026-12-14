"""Filtered-crawl per-job HTML phase.

Fetches per-job HTML for every listing in filtered_crawl/listing_pages/ that
has has_description=True. Resumable, retry-tolerant, skips persistent failures.

Run via:
    caffeinate -i python3 filtered_per_job.py

Resumes cleanly after interruption (closes the lid, network drop, ctrl-C).
Re-running skips files already on disk. Persistent failures land in
filtered_crawl/failures.json and can be re-attempted later.
"""
import json
import re
import time
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).parent
SRC = ROOT / "filtered_crawl"
LISTING = SRC / "listing_pages"
PERJOB = SRC / "per_job"
FAILURES_PATH = SRC / "failures.json"
PERJOB.mkdir(parents=True, exist_ok=True)

UA = "Imagine-Local-Tool/0.1"
THROTTLE = 0.5
MAX_RETRIES = 3
PROGRESS_EVERY = 50


def collect_targets() -> list[dict]:
    """All listings with has_description=True, sorted newest first by id."""
    seen_ids = set()
    targets = []
    for f in sorted(LISTING.glob("page-*.json")):
        for j in json.loads(f.read_text())["results"]["jobs"]:
            if not j.get("has_description"):
                continue
            jid = j["id"]
            if jid in seen_ids:
                continue
            seen_ids.add(jid)
            targets.append(j)
    targets.sort(key=lambda j: -j["id"])
    return targets


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode()


def extract_currentjob(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("__NEXT_DATA__ script tag not found")
    nd = json.loads(m.group(1))
    return nd["props"]["pageProps"]["initialState"]["jobs"]["currentJob"]


def fetch_one_with_retry(j: dict) -> tuple[str, dict] | None:
    """Returns (html, currentJob) or None if persistent failure."""
    org_slug = (j.get("organization") or {}).get("slug")
    url = f"https://jobs.joinimagine.com/companies/{org_slug}/jobs/{j['slug']}"
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            html = fetch_html(url)
            current = extract_currentjob(html)
            return html, current
        except Exception as e:
            last_error = f"{type(e).__name__}: {e}"
            if attempt < MAX_RETRIES:
                backoff = 2 ** attempt
                time.sleep(backoff)
    print(f"    !! giving up on {j['id']} after {MAX_RETRIES} attempts: {last_error}")
    return None


def load_failures() -> dict:
    if FAILURES_PATH.exists():
        return json.loads(FAILURES_PATH.read_text())
    return {}


def save_failures(failures: dict) -> None:
    FAILURES_PATH.write_text(json.dumps(failures, indent=2))


def main() -> None:
    t0 = time.time()
    targets = collect_targets()
    print(f"{len(targets):,} listings have has_description=True")

    failures = load_failures()
    fetched_this_run = 0
    skipped_cached = 0
    new_failures = 0

    for i, j in enumerate(targets, 1):
        json_path = PERJOB / f"{j['id']}.json"
        # Cache hit is decided by the JSON alone. The JSON holds the complete
        # `currentJob` payload (all 27 fields per findings.md §4) and is what
        # every downstream consumer reads — the pipeline extractors, the
        # validators, and ImportImagineData. Nothing reads the .html; it is the
        # raw page shell (nav chrome, unrelated Redux slices) kept only as an
        # archive. Requiring it here meant deleting archived HTML silently
        # queued thousands of pointless re-downloads onto the next refresh.
        if json_path.exists():
            skipped_cached += 1
            continue

        result = fetch_one_with_retry(j)
        if result is None:
            failures[str(j["id"])] = {
                "title": j.get("title"),
                "org_slug": (j.get("organization") or {}).get("slug"),
                "slug": j.get("slug"),
                "ts": int(time.time()),
            }
            new_failures += 1
            # Persist failures map immediately so progress isn't lost
            save_failures(failures)
            time.sleep(THROTTLE)
            continue

        # The raw page is deliberately NOT written to disk. It was never read
        # back by anything: the extracted `currentJob` below carries all 27
        # fields (findings.md §4), and in a 143 KB page the whole Redux
        # initialState is 11.8 KB of which currentJob is 9.9 KB — the rest is
        # empty scaffolding. Its JSON-LD block looked like it might add signal
        # (it has validThrough, while expiresAt is 0% populated) but that value
        # is exactly crawl-date + 90 days, a Google-for-Jobs SEO placeholder.
        # Keeping it cost ~7 GB, ~1.4 GB per refresh, for no recoverable data.
        _raw_html, current = result
        json_path.write_text(json.dumps(current, indent=2))
        fetched_this_run += 1

        if fetched_this_run % PROGRESS_EVERY == 0:
            elapsed = time.time() - t0
            done = fetched_this_run + skipped_cached
            remaining = len(targets) - done
            rate = fetched_this_run / max(elapsed - skipped_cached * 0.001, 1)
            eta_s = remaining / rate if rate else 0
            print(f"  [{i:>5}/{len(targets):,}]  fetched={fetched_this_run:,}  "
                  f"cached_skip={skipped_cached:,}  failures={new_failures}  "
                  f"elapsed={elapsed/60:.1f}m  eta={eta_s/60:.0f}m")
        time.sleep(THROTTLE)

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed/60:.1f} min")
    print(f"  fetched this run: {fetched_this_run:,}")
    print(f"  skipped (cached): {skipped_cached:,}")
    print(f"  persistent failures: {new_failures} (in this run, total {len(failures)} ever)")
    on_disk = len(list(PERJOB.glob("*.json")))
    print(f"  on disk: {on_disk:,} per-job JSON records")


if __name__ == "__main__":
    main()
