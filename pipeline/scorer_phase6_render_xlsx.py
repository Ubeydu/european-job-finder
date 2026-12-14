"""Phase 6 — render bench output as labellable .xlsx files (one per query).

Companion to scorer_phase6_render_labelling.py: produces the same view but
as Excel sheets, which is the format the original Phase 6 labelling pass
used (per the `notes` field in calibration.jsonl). The labeller marks 'y'
in the `relevant` column for each listing they consider genuinely relevant
to the query; afterwards, `scorer_phase6_read_xlsx_labels.py` consumes the
marked sheets back into a labels JSONL.

Run from project root:
    python3 pipeline/scorer_phase6_render_xlsx.py \\
        --bench   pipeline/data/scorer_phase6/bench_calibration_n100.jsonl \\
        --queries pipeline/data/scorer_phase6/queries_calibration.jsonl \\
        --output-dir pipeline/data/scorer_phase6/labelling_xlsx/

Filename pattern follows the Phase 6 convention seen in calibration.jsonl
`notes` fields: `{NN}_{stratum}_{slug}.xlsx`.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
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


def slugify(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s-]+", "_", s).strip("_")
    return s[:60]


def main() -> int:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
    except ImportError:
        print("ERROR: openpyxl not installed. pip install openpyxl", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bench", required=True, type=Path)
    parser.add_argument("--queries", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    bench = load_jsonl(args.bench)
    queries = {q["id"]: q for q in load_jsonl(args.queries)}

    by_qid: dict[str, list[dict]] = defaultdict(list)
    for row in bench:
        by_qid[row["query_id"]].append(row)
    for qid in by_qid:
        by_qid[qid].sort(key=lambda r: r["rank"])

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Filename ordering matches the calibration.jsonl notes: NN_stratum_slug.xlsx
    sorted_qids = sorted(by_qid.keys())
    for idx, qid in enumerate(sorted_qids, start=1):
        q = queries.get(qid, {})
        stratum = q.get("stratum") or qid.split("_")[0].replace("stratum", "")
        query_text = q.get("query") or "<no free-text query>"
        rows = by_qid[qid]

        slug = slugify(query_text)
        filename = f"{idx:02d}_{stratum}_{slug}.xlsx"
        out_path = args.output_dir / filename

        wb = Workbook()
        ws = wb.active
        ws.title = qid[:31]  # Excel sheet name length cap

        # Header block: query + filters context (rows 1-3)
        ws.cell(row=1, column=1, value=f"Query: {query_text}").font = Font(bold=True, size=13)
        filters_str = ", ".join(
            f"{k}={v}"
            for k, v in q.items()
            if k not in ("id", "stratum", "query", "_source_listing_id", "_source_title")
        ) or "(none)"
        ws.cell(row=2, column=1, value=f"Filters: {filters_str}").font = Font(italic=True, size=10)
        ws.cell(row=3, column=1, value="Mark `y` in the 'relevant' column for genuinely-relevant listings.").font = Font(italic=True, size=10, color="666666")

        # Column header (row 5)
        header_row = 5
        headers = ["rank", "id", "title", "relevant?", "score", "freetext", "recency", "dq", "role", "spons"]
        for col_idx, label in enumerate(headers, start=1):
            cell = ws.cell(row=header_row, column=col_idx, value=label)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="EEEEEE", end_color="EEEEEE", fill_type="solid")

        # Data rows
        for i, r in enumerate(rows, start=header_row + 1):
            bd = r.get("breakdown") or {}

            def fmt(v):
                return round(float(v), 3) if isinstance(v, (int, float)) else None

            ws.cell(row=i, column=1, value=int(r["rank"]))
            ws.cell(row=i, column=2, value=int(r["id"]))
            ws.cell(row=i, column=3, value=r.get("title") or "")
            ws.cell(row=i, column=4, value="")  # `relevant?` — user fills 'y'
            ws.cell(row=i, column=5, value=fmt(r.get("score")))
            ws.cell(row=i, column=6, value=fmt((bd.get("freetext") or {}).get("normalized")))
            ws.cell(row=i, column=7, value=fmt((bd.get("recency") or {}).get("normalized")))
            ws.cell(row=i, column=8, value=fmt((bd.get("description_quality") or {}).get("normalized")))
            ws.cell(row=i, column=9, value=fmt((bd.get("role_match") or {}).get("normalized")))
            ws.cell(row=i, column=10, value=fmt((bd.get("sponsorship_signal") or {}).get("normalized")))

        # Column widths
        widths = [6, 12, 70, 12, 9, 10, 10, 8, 8, 8]
        for col_idx, w in enumerate(widths, start=1):
            ws.column_dimensions[chr(ord("A") + col_idx - 1)].width = w

        # Freeze the header row so it stays visible while scrolling.
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)

        # Yellow tint on the `relevant?` column so it's obvious where to type.
        yellow = PatternFill(start_color="FFFBE6", end_color="FFFBE6", fill_type="solid")
        for i in range(header_row + 1, header_row + 1 + len(rows)):
            ws.cell(row=i, column=4).fill = yellow

        wb.save(out_path)
        print(f"  wrote {out_path} ({len(rows)} rows)")

    print(f"\n{len(sorted_qids)} sheet(s) in {args.output_dir}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
