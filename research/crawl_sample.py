"""Tactical sample crawler: stratified listings, per-job pages, real queries."""
import json
import random
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
SAMPLE = ROOT / "tactical_sample"
LISTING = SAMPLE / "listing_pages"
PERJOB = SAMPLE / "per_job"
QUERIES = SAMPLE / "queries"
for d in (LISTING, PERJOB, QUERIES):
    d.mkdir(parents=True, exist_ok=True)

ENDPOINT = "https://api.getro.com/api/v2/collections/6032/search/jobs"
UA = "ImagineBerlin-Internal/0.1 (contact: contact@example.com)"

SAMPLED_PAGES = [0] + list(range(1, 2361, 48))
QUERY_SAMPLES = ["software engineer", "berlin", "remote", "junior", "data scientist"]
PER_JOB_SAMPLE_SIZE = 80
API_THROTTLE = 0.3
HTML_THROTTLE = 0.5

random.seed(42)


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


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode()


def extract_currentjob(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    nd = json.loads(m.group(1))
    return nd["props"]["pageProps"]["initialState"]["jobs"]["currentJob"]


def search(query: str, page: int) -> dict:
    return api_post({"hitsPerPage": 20, "page": page, "filters": {}, "query": query})


def crawl_listings() -> None:
    print(f"Phase A: stratified listing pages ({len(SAMPLED_PAGES)} pages)")
    for i, page in enumerate(SAMPLED_PAGES, 1):
        out = LISTING / f"page-{page:04d}.json"
        if out.exists():
            print(f"  [{i:>2}/{len(SAMPLED_PAGES)}] page {page:>4} cached")
            continue
        data = search("", page)
        out.write_text(json.dumps(data, indent=2))
        n = len(data["results"]["jobs"])
        print(f"  [{i:>2}/{len(SAMPLED_PAGES)}] page {page:>4} -> {n} jobs")
        time.sleep(API_THROTTLE)


def collect_listing_jobs() -> list[dict]:
    jobs = []
    for f in sorted(LISTING.glob("page-*.json")):
        page = int(f.stem.split("-")[1])
        for j in json.loads(f.read_text())["results"]["jobs"]:
            j["_page"] = page
            jobs.append(j)
    return jobs


def crawl_per_job(listings: list[dict]) -> None:
    has_true = [j for j in listings if j.get("has_description")]
    has_false = [j for j in listings if not j.get("has_description")]
    print(f"\nPhase B: per-job pages "
          f"({len(has_true)} desc=True available, {len(has_false)} desc=False available)")

    take_true = has_true[: min(50, len(has_true))]
    n_false_target = PER_JOB_SAMPLE_SIZE - len(take_true)
    take_false = random.sample(has_false, min(n_false_target, len(has_false))) if has_false else []
    targets = take_true + take_false
    print(f"  fetching {len(targets)} pages "
          f"({len(take_true)} desc=True + {len(take_false)} desc=False)")

    for i, j in enumerate(targets, 1):
        html_path = PERJOB / f"{j['id']}.html"
        json_path = PERJOB / f"{j['id']}.json"
        if html_path.exists() and json_path.exists():
            print(f"  [{i:>3}/{len(targets)}] {j['id']} cached")
            continue
        url = f"https://jobs.joinimagine.com/companies/{j['organization']['slug']}/jobs/{j['slug']}"
        try:
            html = fetch_html(url)
            current = extract_currentjob(html)
        except Exception as e:
            print(f"  [{i:>3}/{len(targets)}] {j['id']} ERROR {type(e).__name__}: {e}")
            time.sleep(HTML_THROTTLE)
            continue
        html_path.write_text(html)
        json_path.write_text(json.dumps(current, indent=2))
        flag = "T" if j.get("has_description") else "F"
        print(f"  [{i:>3}/{len(targets)}] {j['id']} [{flag}] {j['title'][:50]:52} ({j['organization']['name']})")
        time.sleep(HTML_THROTTLE)


def crawl_queries() -> None:
    print(f"\nPhase C: real queries ({len(QUERY_SAMPLES)})")
    for q in QUERY_SAMPLES:
        slug = re.sub(r"\W+", "_", q.strip().lower()).strip("_")
        out = QUERIES / f"{slug}.json"
        if out.exists():
            print(f"  q={q!r} cached")
            continue
        data = search(q, 0)
        out.write_text(json.dumps({"query": q, **data}, indent=2))
        n = len(data["results"]["jobs"])
        print(f"  q={q!r} -> {n} top results")
        time.sleep(API_THROTTLE)


def main() -> None:
    t0 = time.time()
    crawl_listings()
    listings = collect_listing_jobs()
    has_true = sum(1 for j in listings if j.get("has_description"))
    print(f"\nGot {len(listings)} listing jobs from {len(SAMPLED_PAGES)} pages | "
          f"has_description=True: {has_true} ({has_true/len(listings)*100:.1f}%)")
    crawl_per_job(listings)
    crawl_queries()

    manifest = {
        "sampled_pages": SAMPLED_PAGES,
        "query_samples": QUERY_SAMPLES,
        "per_job_sample_size": PER_JOB_SAMPLE_SIZE,
        "total_listing_jobs": len(listings),
        "throttle_api_s": API_THROTTLE,
        "throttle_html_s": HTML_THROTTLE,
        "elapsed_s": round(time.time() - t0, 1),
    }
    (SAMPLE / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"\nDone in {manifest['elapsed_s']}s. Manifest: tactical_sample/manifest.json")


if __name__ == "__main__":
    main()
