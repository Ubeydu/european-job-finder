"""FTS5 search-engine spike for issue #29.

Loads N random per-job records from research/filtered_crawl/per_job/*.json,
builds two SQLite databases — one with tokenize='unicode61', one with
tokenize='trigram' — and runs a fixed list of multilingual probe queries
against both. Output: a markdown report at docs/investigation/fts_spike.md.

Stdlib only (per research/ conventions). Idempotent — rerun overwrites the
.db files and the report.

Usage:
    python3 research/search_spike/fts_spike.py
    python3 research/search_spike/fts_spike.py --limit 5000
    python3 research/search_spike/fts_spike.py --seed 99
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import time
from html.parser import HTMLParser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
PER_JOB_DIR = PROJECT_ROOT / "research" / "filtered_crawl" / "per_job"
SPIKE_DATA_DIR = Path(__file__).resolve().parent / "data"
REPORT_PATH = PROJECT_ROOT / "docs" / "investigation" / "fts_spike.md"

# 12 probe queries — see issue #29 discussion. Each has a stated hypothesis
# so the report can mark "expected vs actual" per probe.
PROBES: list[tuple[str, str, str]] = [
    # (label, fts5_query, hypothesis)
    ("EN-1 baseline single token", "python", "Both tokenizers return many results."),
    ("EN-2 multi-token AND", "senior python engineer", "Both return reasonable results; ranking quality differs."),
    ("EN-3 phrase-like", "data scientist", "Both rank 'Data Scientist' titles above unrelated text-near-matches."),
    ("EN-4 high-hit-count baseline", "manager", "Both return thousands; top results are actual manager titles."),
    ("EN-5 explicit prefix wildcard", "developer*", "Both match 'developer', 'developers', 'development'."),
    ("EN-6 partial-word infix", "kube", "unicode61 MISSES (only matches whole word 'kube'); trigram HITS (matches inside 'kubernetes')."),
    ("EN-7 compound EN word", "frontend", "Variance depending on whether the JD uses 'frontend' / 'front-end' / 'front end'."),
    ("EN-8 tech + geo multi-token", "kubernetes berlin", "Both return ranked results."),
    ("EN-9 typo (no fuzzy by default)", "developr", "Both MISS — proves FTS5 has no fuzzy matching by default."),
    ("DE-1 compound prefix (with wildcard)", "Post*", "Both match Postbote, Postfiliale, Poststelle, etc."),
    ("DE-2 compound infix (no wildcard)", "bote", "unicode61 MISSES Postbote; trigram HITS via substring."),
    ("Multi-script (Greek)", "μηχανικός", "Both handle non-Latin script without error."),
]


# ─────────────── HTML stripping (stdlib only) ───────────────


class _TextExtractor(HTMLParser):
    """Collects visible text from HTML, dropping script/style content."""

    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    @property
    def text(self) -> str:
        return " ".join(c.strip() for c in self._chunks if c.strip())


def render_text(html: str | None) -> str:
    if not html:
        return ""
    parser = _TextExtractor()
    try:
        parser.feed(html)
    except Exception:
        return ""
    return parser.text


# ─────────────── Loading and sampling ───────────────


def sample_records(limit: int, seed: int) -> list[dict]:
    """Pick `limit` random per-job records from PER_JOB_DIR."""
    rng = random.Random(seed)
    all_files = sorted(PER_JOB_DIR.glob("*.json"))
    if not all_files:
        raise SystemExit(f"No per-job JSON files found at {PER_JOB_DIR}")
    if limit > len(all_files):
        limit = len(all_files)
    chosen = rng.sample(all_files, limit)

    records: list[dict] = []
    for path in chosen:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data is None:
            continue

        title = (data.get("title") or "").strip()
        if not title:
            continue

        description_html = data.get("description") or ""
        description_text = render_text(description_html)
        org = data.get("organization") or {}
        org_name = (org.get("name") or "").strip()

        try:
            rec_id = int(data.get("id"))
        except (TypeError, ValueError):
            continue

        records.append(
            {
                "id": rec_id,
                "title": title,
                "description_text": description_text,
                "indexed_org_name": org_name,
            }
        )
    return records


# ─────────────── DB build ───────────────


def build_fts_db(db_path: Path, tokenizer: str, records: list[dict]) -> dict:
    """Create FTS5 table with the given tokenizer and bulk-insert records."""
    if db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute(
            f"""
            CREATE VIRTUAL TABLE listings_fts USING fts5(
                title,
                description_text,
                indexed_org_name,
                tokenize = '{tokenizer}'
            )
            """
        )
        t0 = time.perf_counter()
        cur.executemany(
            """
            INSERT INTO listings_fts (rowid, title, description_text, indexed_org_name)
            VALUES (:id, :title, :description_text, :indexed_org_name)
            """,
            records,
        )
        conn.commit()
        build_seconds = time.perf_counter() - t0
    finally:
        conn.close()

    return {
        "tokenizer": tokenizer,
        "db_path": str(db_path),
        "build_seconds": round(build_seconds, 3),
        "size_bytes": db_path.stat().st_size,
        "row_count": len(records),
    }


# ─────────────── Querying ───────────────


def run_probe(db_path: Path, query: str, top_n: int = 5) -> dict:
    """Run a single MATCH query and return hit count, top hits, latency.

    Returns a dict with `error` set if the query failed (e.g. malformed FTS5
    syntax). Bm25 scores from FTS5 are negative-low-is-best; we report them
    raw and let the report formatter explain.
    """
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()

        # Hit count
        t0 = time.perf_counter()
        try:
            cur.execute(
                "SELECT COUNT(*) FROM listings_fts WHERE listings_fts MATCH ?",
                (query,),
            )
            hit_count = cur.fetchone()[0]
        except sqlite3.OperationalError as e:
            return {"query": query, "error": str(e)}
        count_seconds = time.perf_counter() - t0

        # Top N by bm25 (lower bm25 = more relevant)
        t1 = time.perf_counter()
        cur.execute(
            """
            SELECT rowid, title, bm25(listings_fts) AS score
            FROM listings_fts
            WHERE listings_fts MATCH ?
            ORDER BY bm25(listings_fts)
            LIMIT ?
            """,
            (query, top_n),
        )
        top_rows = [
            {"rowid": r[0], "title": r[1], "score": round(r[2], 3)}
            for r in cur.fetchall()
        ]
        top_seconds = time.perf_counter() - t1
    finally:
        conn.close()

    return {
        "query": query,
        "hit_count": hit_count,
        "top": top_rows,
        "count_seconds": round(count_seconds, 4),
        "top_seconds": round(top_seconds, 4),
    }


# ─────────────── Report formatting ───────────────


def fmt_size(n: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TiB"


def write_report(
    args: argparse.Namespace,
    records: list[dict],
    builds: dict[str, dict],
    results: dict[str, list[dict]],
    total_seconds: float,
) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("# FTS5 spike — `unicode61` vs `trigram` (issue #29)")
    lines.append("")
    lines.append(
        "Auto-generated by `research/search_spike/fts_spike.py`. "
        "Run `python3 research/search_spike/fts_spike.py` to regenerate."
    )
    lines.append("")
    lines.append("## Run parameters")
    lines.append("")
    lines.append(f"- Records sampled: **{len(records):,}** (target: {args.limit})")
    lines.append(f"- RNG seed: `{args.seed}`")
    lines.append(f"- Source dir: `research/filtered_crawl/per_job/`")
    lines.append(f"- Probe queries: **{len(PROBES)}**")
    lines.append(f"- Total wall-clock: **{total_seconds:.2f}s**")
    lines.append("")

    lines.append("## Index builds")
    lines.append("")
    lines.append("| Tokenizer | Rows | Build time | Index size |")
    lines.append("| --- | ---: | ---: | ---: |")
    for tok in ("unicode61", "trigram"):
        b = builds[tok]
        lines.append(
            f"| `{tok}` | {b['row_count']:,} | {b['build_seconds']:.3f}s | {fmt_size(b['size_bytes'])} |"
        )
    lines.append("")
    u_size = builds["unicode61"]["size_bytes"]
    t_size = builds["trigram"]["size_bytes"]
    if u_size > 0:
        ratio = t_size / u_size
        lines.append(
            f"`trigram` index is **{ratio:.2f}×** the size of `unicode61` "
            f"({fmt_size(t_size - u_size)} larger in absolute terms)."
        )
    lines.append("")

    lines.append("## Probe results")
    lines.append("")
    lines.append(
        "BM25 scores from SQLite FTS5: **lower (more negative) = more relevant**. "
        "`hit_count` is the total matching rows; `top` shows up to 5 best-ranked titles."
    )
    lines.append("")
    for label, query, hypothesis in PROBES:
        lines.append(f"### {label} — query: `{query}`")
        lines.append("")
        lines.append(f"**Hypothesis:** {hypothesis}")
        lines.append("")
        for tok in ("unicode61", "trigram"):
            r = results[tok][PROBES.index((label, query, hypothesis))]
            lines.append(f"**`{tok}`**:")
            if "error" in r:
                lines.append(f"- ERROR: `{r['error']}`")
                lines.append("")
                continue
            lines.append(
                f"- hits: **{r['hit_count']:,}**  "
                f"·  count latency: {r['count_seconds'] * 1000:.1f}ms  "
                f"·  top-N latency: {r['top_seconds'] * 1000:.1f}ms"
            )
            if r["top"]:
                lines.append("- top 5:")
                for hit in r["top"]:
                    title = hit["title"][:90].replace("\n", " ")
                    lines.append(
                        f"  - `bm25={hit['score']:>7.3f}`  id={hit['rowid']}  · {title}"
                    )
            else:
                lines.append("- (no hits)")
            lines.append("")

    lines.append("## How to read this report")
    lines.append("")
    lines.append(
        "- **EN-6 `kube` and DE-2 `bote`** are the load-bearing comparison: "
        "`unicode61` should miss substring matches that `trigram` catches."
    )
    lines.append(
        "- **EN-9 `developr`** should miss in both — confirms FTS5 has no fuzzy / typo tolerance by default."
    )
    lines.append(
        "- Compare top-5 titles across the two tokenizers for the same query: "
        "if `trigram`'s top-5 looks like word salad while `unicode61`'s top-5 reads sensibly, "
        "that's a signal `trigram` is too noisy for V1 ranking."
    )
    lines.append(
        "- BM25 absolute values are not comparable across tokenizers (different vocabularies); "
        "compare *ordering* and *titles*, not raw scores."
    )
    lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


# ─────────────── Entry point ───────────────


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=2000, help="Number of records to sample (default: 2000).")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for sampling (default: 42).")
    args = parser.parse_args()

    overall_t0 = time.perf_counter()

    print(f"Sampling {args.limit:,} records from {PER_JOB_DIR} (seed={args.seed})...")
    records = sample_records(args.limit, args.seed)
    print(f"  → {len(records):,} usable records loaded")

    builds: dict[str, dict] = {}
    for tokenizer in ("unicode61", "trigram"):
        db_path = SPIKE_DATA_DIR / f"fts_{tokenizer}.db"
        print(f"Building FTS5 index with tokenizer={tokenizer} → {db_path}")
        builds[tokenizer] = build_fts_db(db_path, tokenizer, records)
        b = builds[tokenizer]
        print(f"  → {b['row_count']:,} rows, {b['build_seconds']:.3f}s, {fmt_size(b['size_bytes'])}")

    results: dict[str, list[dict]] = {"unicode61": [], "trigram": []}
    for tokenizer in ("unicode61", "trigram"):
        db_path = SPIKE_DATA_DIR / f"fts_{tokenizer}.db"
        print(f"Running {len(PROBES)} probes on {tokenizer}...")
        for label, query, _ in PROBES:
            results[tokenizer].append(run_probe(db_path, query))

    total_seconds = time.perf_counter() - overall_t0
    write_report(args, records, builds, results, total_seconds)
    print(f"Report written to {REPORT_PATH} ({total_seconds:.2f}s total)")


if __name__ == "__main__":
    main()
