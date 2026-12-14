"""Phase 6 — measurement script for the composite scorer.

Compares a bench-output file against a labels file and prints ranking
quality metrics (NDCG@10 + MRR). Used by:

- Increment 7 (this script): build the measurement infrastructure.
- Increment 8: re-run after every weight-vector tweak to measure progress.
- Increment 9: run ONCE on the held-out labels for final reporting.

Inputs
------
- `--bench`: JSONL from `php artisan imagine:scorer-bench` (one row per
  (query, listing)).
- `--labels`: JSONL with one entry per query carrying `id`, `stratum`,
  `ideal_top_10` (list of relevant listing IDs; binary relevance).

Metrics
-------
- NDCG@10 (binary relevance, log2 discount). Capped to top-10 of the
  bench output regardless of how many were retrieved.
- MRR: reciprocal rank of the FIRST relevant listing across bench output;
  0 if no relevant listing is found in the bench's top-N.
- Recall@10: fraction of labeled-relevant listings found in bench's top-10.

Run from project root:
    python3 pipeline/scorer_phase6_score.py \\
        --bench  pipeline/data/scorer_phase6/bench_calibration_baseline.jsonl \\
        --labels pipeline/data/scorer_phase6/calibration.jsonl
"""
import argparse
import json
import math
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


def ndcg_at_k(predicted_ranked_ids: list[int], relevant_set: set[int], k: int = 10) -> float:
    """Binary-relevance NDCG@k with log2 discount.
    Returns NaN-equivalent (None) if there are no relevant items.
    """
    if not relevant_set:
        return None
    # DCG over the top-k of predicted
    dcg = 0.0
    for i, pid in enumerate(predicted_ranked_ids[:k], start=1):
        if pid in relevant_set:
            dcg += 1.0 / math.log2(i + 1)
    # IDCG: ideal case has min(k, |relevant|) ones at the top
    n_ideal = min(k, len(relevant_set))
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, n_ideal + 1))
    return dcg / idcg if idcg > 0 else 0.0


def first_relevant_rank(predicted_ranked_ids: list[int], relevant_set: set[int]) -> int | None:
    """Rank (1-indexed) of the first relevant prediction, or None if none found."""
    for i, pid in enumerate(predicted_ranked_ids, start=1):
        if pid in relevant_set:
            return i
    return None


def recall_at_k(predicted_ranked_ids: list[int], relevant_set: set[int], k: int = 10) -> float:
    if not relevant_set:
        return None
    found = sum(1 for pid in predicted_ranked_ids[:k] if pid in relevant_set)
    return found / len(relevant_set)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bench", type=Path, required=True)
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--k", type=int, default=10, help="Cutoff for NDCG@k / Recall@k. Default 10.")
    p.add_argument("--label", type=str, default="", help="Optional label printed in the header (e.g. 'baseline', 'iter1').")
    args = p.parse_args()

    if not args.bench.exists():
        sys.stderr.write(f"Bench file not found: {args.bench}\n")
        return 1
    if not args.labels.exists():
        sys.stderr.write(f"Labels file not found: {args.labels}\n")
        return 1

    bench_rows = load_jsonl(args.bench)
    labels = load_jsonl(args.labels)

    # Group bench rows by query_id, keep them in rank order
    by_qid: dict[str, list[int]] = defaultdict(list)
    for row in sorted(bench_rows, key=lambda r: (r["query_id"], r["rank"])):
        by_qid[row["query_id"]].append(int(row["id"]))

    # Compute per-query metrics
    per_query = []
    for label in labels:
        qid = label["id"]
        stratum = label.get("stratum", "?")
        relevant = set(label.get("ideal_top_10") or [])
        predicted = by_qid.get(qid, [])
        if not relevant:
            per_query.append({
                "qid": qid, "stratum": stratum,
                "n_relevant": 0, "n_predicted": len(predicted),
                "ndcg": None, "mrr": None, "recall": None,
                "skip_reason": "no relevant labels",
            })
            continue
        ndcg = ndcg_at_k(predicted, relevant, k=args.k)
        rank = first_relevant_rank(predicted, relevant)
        mrr = (1.0 / rank) if rank else 0.0
        recall = recall_at_k(predicted, relevant, k=args.k)
        per_query.append({
            "qid": qid, "stratum": stratum,
            "n_relevant": len(relevant), "n_predicted": len(predicted),
            "ndcg": ndcg, "mrr": mrr, "recall": recall,
            "first_relevant_rank": rank,
        })

    # Aggregate
    def avg(values):
        vals = [v for v in values if v is not None]
        return sum(vals) / len(vals) if vals else None

    overall_ndcg = avg([q.get("ndcg") for q in per_query])
    overall_mrr = avg([q.get("mrr") for q in per_query])
    overall_recall = avg([q.get("recall") for q in per_query])

    # Per-stratum aggregates
    by_stratum: dict[str, list[dict]] = defaultdict(list)
    for q in per_query:
        if q.get("ndcg") is not None:
            by_stratum[q["stratum"]].append(q)

    # Output
    header = f"## Scorer measurement"
    if args.label:
        header += f" — {args.label}"
    print(header)
    print()
    print(f"**Bench**: `{args.bench}`")
    print(f"**Labels**: `{args.labels}`")
    print(f"**k**: {args.k}")
    print()
    print(f"### Overall ({len([q for q in per_query if q.get('ndcg') is not None])}/{len(per_query)} measurable queries)")
    print()
    print(f"| metric | value |")
    print(f"| --- | ---: |")
    if overall_ndcg is not None:
        print(f"| NDCG@{args.k} | **{overall_ndcg:.3f}** |")
    if overall_mrr is not None:
        print(f"| MRR | **{overall_mrr:.3f}** |")
    if overall_recall is not None:
        print(f"| Recall@{args.k} | **{overall_recall:.3f}** |")
    print()

    if by_stratum:
        print("### Per-stratum NDCG@k")
        print()
        print(f"| stratum | n | NDCG@{args.k} | MRR | Recall@{args.k} |")
        print(f"| --- | ---: | ---: | ---: | ---: |")
        for s in sorted(by_stratum):
            rows = by_stratum[s]
            ndcg_s = avg([q["ndcg"] for q in rows])
            mrr_s = avg([q["mrr"] for q in rows])
            rec_s = avg([q["recall"] for q in rows])
            print(f"| {s} | {len(rows)} | {ndcg_s:.3f} | {mrr_s:.3f} | {rec_s:.3f} |")
        print()

    print("### Per-query")
    print()
    print(f"| query_id | stratum | n_rel | first_rel_rank | NDCG@{args.k} | MRR | Recall@{args.k} |")
    print(f"| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for q in per_query:
        if q.get("ndcg") is None:
            print(f"| {q['qid']} | {q['stratum']} | {q['n_relevant']} | — | — | — | — |  *{q.get('skip_reason','')}*")
        else:
            rank_str = str(q.get("first_relevant_rank") or "—")
            print(f"| {q['qid']} | {q['stratum']} | {q['n_relevant']} | {rank_str} | {q['ndcg']:.3f} | {q['mrr']:.3f} | {q['recall']:.3f} |")
    print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
