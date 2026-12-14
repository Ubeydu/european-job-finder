import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
RAW = ROOT / "raw"
RAW.mkdir(exist_ok=True)

ENDPOINT = "https://api.getro.com/api/v2/collections/6032/search/jobs"
USER_AGENT = "ImagineBerlin-Internal-Scraper/0.1 (contact: contact@example.com)"

EXPECTED_JOB_KEYS = {
    "id", "slug", "title", "url",
    "organization", "locations", "searchable_locations", "location_details",
    "work_mode", "seniority", "skills", "source", "featured", "weight",
    "created_at", "has_description",
    "compensation_amount_min_cents", "compensation_amount_max_cents",
    "compensation_currency", "compensation_period", "compensation_offers_equity",
}


def fetch_page(page: int) -> tuple[dict, int]:
    body = json.dumps({
        "hitsPerPage": 20,
        "page": page,
        "filters": {},
        "query": "",
    }).encode()
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = resp.read()
        return json.loads(raw), len(raw)


def summarise(page: int, payload: dict, raw_bytes: int) -> None:
    results = payload.get("results", {})
    jobs = results.get("jobs", [])
    print(f"\n=== page {page} ===")
    print(f"  bytes: {raw_bytes:,}")
    print(f"  top-level keys: {sorted(payload.keys())}")
    print(f"  results.count: {results.get('count')}")
    print(f"  jobs returned: {len(jobs)}")
    if not jobs:
        return

    actual = set(jobs[0].keys())
    missing = EXPECTED_JOB_KEYS - actual
    extra = actual - EXPECTED_JOB_KEYS
    print(f"  schema match: missing={sorted(missing) or 'OK'}  extra={sorted(extra) or 'OK'}")

    print(f"  first 3 ids: {[j['id'] for j in jobs[:3]]}")
    print(f"  last  3 ids: {[j['id'] for j in jobs[-3:]]}")

    print("  --- 2 sample jobs ---")
    for j in jobs[:2]:
        org = j.get("organization") or {}
        comp_min = j.get("compensation_amount_min_cents")
        comp_max = j.get("compensation_amount_max_cents")
        comp = (
            f"{(comp_min or 0)//100}-{(comp_max or 0)//100} {j.get('compensation_currency')}"
            if comp_min or comp_max else "—"
        )
        print(f"    [{j['id']}] {j['title']!r}")
        print(f"       org={org.get('name')!r} stage={org.get('stage')} headcount={org.get('head_count')}")
        print(f"       locations={j.get('locations')}  work_mode={j.get('work_mode')}  seniority={j.get('seniority')}")
        print(f"       comp={comp}  has_description={j.get('has_description')}")
        print(f"       url={j.get('url')}")


def main() -> None:
    for page in (0, 1):
        payload, raw_bytes = fetch_page(page)
        out = RAW / f"page-{page:03d}.json"
        out.write_text(json.dumps(payload, indent=2))
        print(f"saved {out.relative_to(ROOT)}")
        summarise(page, payload, raw_bytes)


if __name__ == "__main__":
    main()
