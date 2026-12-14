"""Phase 6 — render the bench output as labellable markdown.

Helper for Increment 5 of issue #85. Converts the JSONL produced by
`php artisan imagine:scorer-bench` into one markdown section per query,
showing top-50 listings with key score-breakdown components in a table.
The labeller reads this file instead of the raw JSONL.

Run from project root:
    python3 pipeline/scorer_phase6_render_labelling.py \\
        --bench   pipeline/data/scorer_phase6/bench_calibration_baseline.jsonl \\
        --queries pipeline/data/scorer_phase6/queries_calibration.jsonl \\
        --output  pipeline/data/scorer_phase6/labelling_view.md
"""
import argparse
import json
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


def fmt_score(x) -> str:
    if x is None:
        return "—"
    return f"{float(x):.3f}"


def truncate(text: str | None, width: int) -> str:
    if text is None:
        return ""
    text = " ".join(text.split())
    if len(text) > width:
        return text[: width - 1] + "…"
    return text


def render_query_section(query: dict, results: list[dict]) -> str:
    qid = query["id"]
    stratum = query["stratum"]
    qtext = query.get("query")
    filters = {k: v for k, v in query.items() if k not in {"id", "stratum", "query"} and not k.startswith("_")}
    source_id = query.get("_source_listing_id")
    source_title = query.get("_source_title")

    parts = [f"## `{qid}` — stratum {stratum}", ""]
    if qtext is not None:
        parts.append(f"**Query**: `{qtext}`")
    else:
        parts.append("**Query**: (none — filter-only)")
    if filters:
        parts.append(f"**Filters**: `{json.dumps(filters, ensure_ascii=False)}`")
    if source_id is not None:
        line = f"**Source listing**: id `{source_id}`"
        if source_title:
            line += f" — `{source_title}`"
        parts.append(line)
    parts.append("")

    if not results:
        parts.append("_No results returned by the bench. Mark `ideal_top_10: []`._\n")
        return "\n".join(parts)

    results = sorted(results, key=lambda r: r["rank"])

    parts.append(f"_Top {len(results)} candidates as the scorer currently ranks them. Pick the ideal top-10._")
    parts.append("")
    parts.append("| rank | id | title | score | freetext | recency | dq | role | spons |")
    parts.append("| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |")

    for row in results:
        br = row.get("breakdown") or {}
        freetext_raw = br.get("freetext", {}).get("raw") if "freetext" in br else None
        recency_raw = br.get("recency", {}).get("raw") if "recency" in br else None
        dq_raw = br.get("description_quality", {}).get("raw") if "description_quality" in br else None
        role_raw = br.get("role_match", {}).get("raw") if "role_match" in br else None
        spons_raw = br.get("sponsorship_signal", {}).get("raw") if "sponsorship_signal" in br else None
        parts.append(
            f"| {row['rank']} | `{row['id']}` | "
            f"{truncate(row.get('title'), 65)} | "
            f"{fmt_score(row.get('score'))} | "
            f"{fmt_score(freetext_raw)} | "
            f"{fmt_score(recency_raw)} | "
            f"{fmt_score(dq_raw)} | "
            f"{fmt_score(role_raw)} | "
            f"{fmt_score(spons_raw)} |"
        )

    parts.append("")
    parts.append("**Label**: `ideal_top_10: [ , , , , , , , , , ]` (ordered, most-relevant first; shorter is fine)")
    parts.append("")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bench", type=Path, required=True, help="Bench output JSONL (1 row per (query, listing)).")
    parser.add_argument("--queries", type=Path, required=True, help="Original queries JSONL (1 row per query).")
    parser.add_argument("--output", type=Path, required=True, help="Output markdown file.")
    args = parser.parse_args()

    if not args.bench.exists():
        sys.stderr.write(f"Bench file not found: {args.bench}\n")
        return 1
    if not args.queries.exists():
        sys.stderr.write(f"Queries file not found: {args.queries}\n")
        return 1

    queries = load_jsonl(args.queries)
    bench_rows = load_jsonl(args.bench)

    by_qid: dict[str, list[dict]] = defaultdict(list)
    for row in bench_rows:
        by_qid[row["query_id"]].append(row)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    header = (
        "# Phase 6 — calibration labelling view\n\n"
        "One section per query. For each query, mark the ideal top-10 listings (ordered, most-relevant first; "
        "shorter than 10 is fine if fewer are genuinely relevant).\n\n"
        "Rubric + worked examples: [scorer_phase6_briefing.md](../../docs/investigation/scorer_phase6_briefing.md).\n\n"
        "---\n"
    )

    sections = [header]
    for query in queries:
        sections.append(render_query_section(query, by_qid.get(query["id"], [])))
        sections.append("---\n")

    args.output.write_text("\n".join(sections), encoding="utf-8")
    print(f"Wrote {len(queries)} query sections to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
