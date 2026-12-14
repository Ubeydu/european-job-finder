"""Phase 6 — produce first-pass labelling drafts.

Helper for Increment 5 of issue #85. Reads the queries + bench output and
produces a partially-labelled `calibration_seeded.jsonl` file. Drafts cover
the strata where the right answer is mechanically inferable:

- Stratum A (exact title): `ideal_top_10 = [_source_listing_id]`. Confident.
- Stratum H (filter-only): `ideal_top_10 = top-10 by recency.raw desc`.
  Heuristic seed — the labeller should review and override (e.g. demote
  any degenerate cookie-policy / Bertelsmann-stub records, per
  findings.md §9).
- Strata B–G: `ideal_top_10 = null`. Labeller fills in from the markdown
  view in `pipeline/data/scorer_phase6/labelling_view.md`.

The seeded file is a STARTING POINT, not the final labels. The labeller's
review converts it into `pipeline/data/scorer_phase6/calibration.jsonl`.

Run from project root:
    python3 pipeline/scorer_phase6_seed_labels.py \\
        --queries pipeline/data/scorer_phase6/queries_calibration.jsonl \\
        --bench   pipeline/data/scorer_phase6/bench_calibration_baseline.jsonl \\
        --output  pipeline/data/scorer_phase6/calibration_seeded.jsonl
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(json.loads(line))
    return out


def seed_stratum_a(query: dict, _results: list[dict]) -> tuple[list[int] | None, str | None]:
    """Stratum A: mechanically, the source listing IS the right answer."""
    src = query.get("_source_listing_id")
    if src is None:
        return None, "stratum A but no _source_listing_id — labeller fill in"
    return [int(src)], "stratum A: source-listing is the mechanical top-1 (confident)"


def seed_stratum_h(_query: dict, results: list[dict]) -> tuple[list[int] | None, str | None]:
    """Stratum H: filter-only. The only differentiator at scoring time is
    recency, so seed top-10 by recency.raw descending. Labeller reviews:
    cookie-policy stubs etc. should be demoted out.
    """
    if not results:
        return None, "stratum H but bench returned 0 rows — labeller fill in"

    def recency_raw(r):
        br = r.get("breakdown") or {}
        rec = br.get("recency") or {}
        return float(rec.get("raw") or 0.0)

    ranked = sorted(results, key=recency_raw, reverse=True)
    top10 = [int(r["id"]) for r in ranked[:10] if r.get("id") is not None]
    return top10, "stratum H seed: top-10 by recency.raw desc (heuristic — review for degenerate records)"


SEEDERS = {
    "A": seed_stratum_a,
    "H": seed_stratum_h,
}


def filter_state_from_query(query: dict) -> dict:
    """Return the filter-state fields (everything that isn't an id/stratum/query/_-prefix)."""
    return {k: v for k, v in query.items() if k not in {"id", "stratum", "query"} and not k.startswith("_")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--bench", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if not args.queries.exists():
        sys.stderr.write(f"Queries file not found: {args.queries}\n")
        return 1
    if not args.bench.exists():
        sys.stderr.write(f"Bench file not found: {args.bench}\n")
        return 1

    queries = load_jsonl(args.queries)
    bench_rows = load_jsonl(args.bench)
    by_qid: dict[str, list[dict]] = defaultdict(list)
    for row in bench_rows:
        by_qid[row["query_id"]].append(row)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    seeded_count = 0
    placeholder_count = 0

    with args.output.open("w", encoding="utf-8") as f:
        for query in queries:
            stratum = query["stratum"]
            results = sorted(by_qid.get(query["id"], []), key=lambda r: r["rank"])
            seeder = SEEDERS.get(stratum)

            if seeder:
                ideal, note = seeder(query, results)
                seeded_count += 1
            else:
                ideal, note = None, f"stratum {stratum}: labeller to fill in"
                placeholder_count += 1

            entry = {
                "id": query["id"],
                "stratum": stratum,
                "query": query.get("query"),
                "filters": filter_state_from_query(query),
                "ideal_top_10": ideal,
                "notes": note,
            }
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"Wrote {len(queries)} entries to {args.output}")
    print(f"  Seeded (strata A + H): {seeded_count}")
    print(f"  Placeholder (B–G; labeller fills in): {placeholder_count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
