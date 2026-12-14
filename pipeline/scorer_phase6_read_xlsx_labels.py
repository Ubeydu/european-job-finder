"""Phase 6 — read labelled .xlsx files back into a labels JSONL.

Companion to scorer_phase6_render_xlsx.py. Reads each .xlsx, finds rows
where column D (`relevant?`) is marked 'y' (case-insensitive, whitespace
trimmed), and emits one labels JSONL line per query in the same shape
the scoring harness consumes.

`ideal_top_10` is built by walking the sheet top-to-bottom (i.e., scorer
rank order) and collecting marked rows' ids — matches the Phase 6 notes
'binary relevance, original-rank order preserved.'

Run from project root:
    python3 pipeline/scorer_phase6_read_xlsx_labels.py \\
        --xlsx-dir pipeline/data/scorer_phase6/labelling_xlsx/ \\
        --queries  pipeline/data/scorer_phase6/queries_calibration.jsonl \\
                   pipeline/data/scorer_phase6/queries_holdout_final.jsonl \\
        --output   pipeline/data/scorer_phase6/relabelled_postfix94.jsonl

Pass --queries multiple times (or with multiple paths) to merge across
calibration + holdout query files.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_jsonl(path: Path) -> list[dict]:
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                out.append(json.loads(line))
    return out


def main() -> int:
    try:
        from openpyxl import load_workbook
    except ImportError:
        print("ERROR: openpyxl not installed. pip install openpyxl", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--xlsx-dir", required=True, type=Path)
    parser.add_argument("--queries", required=True, nargs="+", type=Path,
                        help="Query JSONL file(s); pass multiple to merge.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    queries: dict[str, dict] = {}
    for qpath in args.queries:
        for q in load_jsonl(qpath):
            queries[q["id"]] = q

    xlsx_files = sorted(args.xlsx_dir.glob("*.xlsx"))
    if not xlsx_files:
        print(f"ERROR: no .xlsx files found in {args.xlsx_dir}", file=sys.stderr)
        return 1

    records: list[dict] = []

    for xlsx_path in xlsx_files:
        wb = load_workbook(xlsx_path, data_only=True)
        ws = wb.active
        qid = ws.title

        if qid not in queries:
            print(f"  WARNING: sheet name {qid!r} from {xlsx_path.name} not found in queries; skipping",
                  file=sys.stderr)
            continue

        q = queries[qid]
        ideal_top_10: list[int] = []

        # Data starts on row 6 (header was row 5).
        for row in ws.iter_rows(min_row=6, values_only=True):
            if not row or row[0] is None:
                continue
            try:
                listing_id = int(row[1])
            except (TypeError, ValueError):
                continue
            marker = row[3]
            if marker is None:
                continue
            if str(marker).strip().lower() == "y":
                ideal_top_10.append(listing_id)

        record = {
            "id": qid,
            "stratum": q.get("stratum") or qid.split("_")[0].replace("stratum", ""),
            "query": q.get("query"),
            "filters": {
                k: v for k, v in q.items()
                if k not in ("id", "stratum", "query", "_source_listing_id", "_source_title")
            },
            "ideal_top_10": ideal_top_10,
            "notes": f"hand-labelled via xlsx ({xlsx_path.name}) for #94 re-labelling; binary relevance, original-rank order preserved.",
        }
        records.append(record)
        print(f"  {qid}: {len(ideal_top_10)} marked relevant -> {ideal_top_10}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nWrote {len(records)} record(s) to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
