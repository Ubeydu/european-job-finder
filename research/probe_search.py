import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "relevance_probe"
OUT.mkdir(exist_ok=True)

ENDPOINT = "https://api.getro.com/api/v2/collections/6032/search/jobs"
UA = "ImagineBerlin-Internal/0.1 (contact: contact@example.com)"

QUERIES = {
    "web_developer": "web developer",
    "web_only": "web",
    "developer_only": "developer",
    "developer_web": "developer web",
    "phrase_quoted": '"web developer"',
}

THROTTLE = 0.25


def call(body: dict) -> dict:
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


def search_page(query: str, page: int) -> list[dict]:
    body = {"hitsPerPage": 20, "page": page, "filters": {}, "query": query}
    return call(body)["results"]["jobs"]


def exact_total(query: str) -> tuple[int, int]:
    body = {"hitsPerPage": 20, "page": 0, "filters": {}, "query": query}
    count = call(body)["results"]["count"]
    last_page = (count - 1) // 20 if count > 0 else -1
    return count, last_page


def main() -> None:
    results = {}
    for label, q in QUERIES.items():
        print(f"\n--- {label}: {q!r} ---")
        first = search_page(q, 0)
        time.sleep(THROTTLE)
        total, last_page = exact_total(q)
        print(f"  total={total}  (last non-empty page={last_page})")
        for j in first[:5]:
            org = (j.get("organization") or {}).get("name", "?")
            print(f"    {j['id']:>9}  {j['title'][:60]:62}  — {org}")
        (OUT / f"{label}.json").write_text(json.dumps({
            "query": q, "total": total, "first_page": first,
        }, indent=2))
        results[label] = {"q": q, "total": total, "first_page": first}

    print("\n=== overlap of top-20 result sets ===")
    ids = {k: {j["id"] for j in r["first_page"]} for k, r in results.items()}
    pairs = [
        ("web_developer", "web_only"),
        ("web_developer", "developer_only"),
        ("web_only", "developer_only"),
        ("web_developer", "developer_web"),
        ("web_developer", "phrase_quoted"),
    ]
    for a, b in pairs:
        n = len(ids[a] & ids[b])
        print(f"  {a:18} ∩ {b:18} : {n:>2}/20")

    print("\n=== AND vs OR test ===")
    print(f"  total('web')          = {results['web_only']['total']}")
    print(f"  total('developer')    = {results['developer_only']['total']}")
    print(f"  total('web developer')= {results['web_developer']['total']}")
    print(f"  total('developer web')= {results['developer_web']['total']}")
    print(f"  total('\"web developer\"' quoted) = {results['phrase_quoted']['total']}")


if __name__ == "__main__":
    main()
