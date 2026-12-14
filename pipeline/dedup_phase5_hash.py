"""Phase 5 increment 1 — render + strip + hash all Tier-4 records.

For every per-job record with usable description content, normalize the text
and emit two SHA1 hashes per record:

  - hash_full:       SHA1 of the rendered plain text (no stripping; lowercase
                     + whitespace collapse only). Diagnostic baseline.
  - hash_normalized: SHA1 after stripping URLs, dates, salary expressions,
                     city/region/country names from the corpus location dict,
                     all-numeric tokens, and final whitespace/case folding.
                     This is the dedup-clustering signal.

Skips polluted (>=30k chars per findings.md §11), empty descriptions, and
langdetect-error records. Each is emitted to the JSONL with skipped_reason
set so downstream phases see them.

Reads pipeline/data/lang_phase1/per_record_lang.jsonl for per-record metadata
(id, org, title, polluted, chars, primary_lang, locations).

Run from pipeline/ or repo root, with venv active:
    python3 pipeline/dedup_phase5_hash.py

Outputs:
  - pipeline/data/phase5/per_record_dedup.jsonl  (gitignored)
  - docs/investigation/phase5_strategy1_hash.md  (auto-generated report)
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "phase5"
OUT_JSONL = OUT_DIR / "per_record_dedup.jsonl"
REPORT = ROOT / "docs" / "investigation" / "phase5_strategy1_hash.md"

POLLUTED_THRESHOLD = 30_000  # chars; per findings.md §11

# ---------------------------------------------------------------------------
# Rendering: HTML -> plain text. Same approach used in earlier phases.
# ---------------------------------------------------------------------------

def render(html_str: str) -> str:
    if not html_str:
        return ""
    txt = re.sub(r"<br\s*/?>", "\n", html_str)
    txt = re.sub(r"</p>", "\n\n", txt)
    txt = re.sub(r"</li>", "\n", txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


# ---------------------------------------------------------------------------
# Stripping patterns. Order matters: URLs first (so URL-embedded numbers/dates
# don't confuse later passes), then dates (incl. years), salary, locations,
# numbers, then final fold.
# ---------------------------------------------------------------------------

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)

# Date patterns across EU languages we have content in
_DATE_PATTERNS = [
    r"\b\d{4}-\d{1,2}-\d{1,2}\b",                    # ISO
    r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b",            # slash/dot
    # English month names with day/year
    r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,\s*\d{2,4})?\b",
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)(?:\s+\d{2,4})?\b",
    # German
    r"\b(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s+\d{1,2}(?:,\s*\d{2,4})?\b",
    r"\b\d{1,2}\.\s*(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)(?:\s+\d{2,4})?\b",
    # French
    r"\b\d{1,2}(?:er)?\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)(?:\s+\d{2,4})?\b",
    # Spanish (with "de")
    r"\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?:\s+(?:de\s+)?\d{2,4})?\b",
    # Italian
    r"\b\d{1,2}\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)(?:\s+\d{2,4})?\b",
    # Dutch
    r"\b\d{1,2}\s+(?:januari|februari|maart|april|mei|juni|juli|augustus|september|oktober|november|december)(?:\s+\d{2,4})?\b",
    # Polish
    r"\b\d{1,2}\s+(?:stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|września|października|listopada|grudnia)(?:\s+\d{2,4})?\b",
    # bare 4-digit years (catches stragglers)
    r"\b(?:19|20)\d{2}\b",
]
DATE_RE = re.compile("|".join(_DATE_PATTERNS), re.IGNORECASE)

# Salary expressions: currency symbol/code adjacent to numbers, plus "Xk" / "X-Yk"
SALARY_RE = re.compile(
    r"(?:€|EUR|GBP|£|USD|US\$|\$|CHF|PLN|CZK|HUF|RON|SEK|NOK|DKK|BGN|HRK)\s?\d[\d\s.,]*"
    r"|\d[\d\s.,]*\s?(?:€|EUR|GBP|£|USD|US\$|\$|CHF|PLN|CZK|HUF|RON|SEK|NOK|DKK|BGN|HRK)\b"
    r"|\b\d+\s?[-–]\s?\d+\s?k\b"
    r"|\b\d{2,3}\s?k\s?(?:€|EUR|GBP|USD|\$|CHF|/year|/yr|/an)?\b",
    re.IGNORECASE
)

# All-numeric tokens (aggressive — strips "5 years", "Python 3", etc.)
# Phase 5 goal is exact-content dedup; numeric variation across template
# instances ("3 years"/"5 years" within same template) is exactly the noise
# we want to ignore.
NUMERIC_RE = re.compile(r"\b\d[\d.,]*\b")

# Final fold: collapse all whitespace + non-letter to single space, lowercase
FOLD_RE = re.compile(r"[^a-z0-9äöüßéèêàâçñõ]+", re.IGNORECASE)
WS_RE = re.compile(r"\s+")


def build_location_dict(records_meta: dict[int, dict]) -> re.Pattern:
    """Collect all city/region/country strings from `searchable_locations`
    and `locations[].name`/`description`, build a length-sorted alternation
    regex with word boundaries.
    """
    names: set[str] = set()
    for meta in records_meta.values():
        for s in (meta.get("searchable_locations") or []):
            if isinstance(s, str):
                # entries are typically "City, Country" or bare country
                for part in s.split(","):
                    p = part.strip()
                    if len(p) >= 3:
                        names.add(p)
        for loc in (meta.get("locations") or []):
            if isinstance(loc, dict):
                n = loc.get("name") or loc.get("description") or ""
                if isinstance(n, str):
                    for part in n.split(","):
                        p = part.strip()
                        if len(p) >= 3:
                            names.add(p)
    # Drop tokens that are too generic (would over-match)
    GENERIC = {"Europe", "Remote", "remote", "europe"}
    names -= GENERIC
    # Sort longest-first so multi-word cities match before substrings
    sorted_names = sorted(names, key=lambda x: (-len(x), x.lower()))
    pattern = r"\b(?:" + "|".join(re.escape(n) for n in sorted_names) + r")\b"
    return re.compile(pattern, re.IGNORECASE), len(sorted_names)


def normalize_text(text: str, location_re: re.Pattern) -> str:
    """Apply the full strip pipeline. Returns lowercased, whitespace-collapsed,
    letters-and-some-diacritics-only text suitable for hashing."""
    t = URL_RE.sub(" ", text)
    t = DATE_RE.sub(" ", t)
    t = SALARY_RE.sub(" ", t)
    t = location_re.sub(" ", t)
    t = NUMERIC_RE.sub(" ", t)
    t = t.lower()
    t = FOLD_RE.sub(" ", t)
    t = WS_RE.sub(" ", t).strip()
    return t


def fold_full(text: str) -> str:
    """Lowercase + whitespace fold only — no content stripping."""
    return WS_RE.sub(" ", text.lower()).strip()


def sha1(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest() if s else ""


# ---------------------------------------------------------------------------
# Main pass
# ---------------------------------------------------------------------------

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading lang_phase1 metadata...")
    records_meta: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            records_meta[r["id"]] = r
    print(f"  loaded {len(records_meta):,} records")

    print("Building location dictionary...")
    location_re, n_locations = build_location_dict(records_meta)
    print(f"  {n_locations:,} unique location names compiled")

    n_total = 0
    n_polluted = 0
    n_empty = 0
    n_io_error = 0
    n_emitted = 0

    chars_rendered: list[int] = []
    chars_normalized: list[int] = []

    hash_normalized_counter: Counter = Counter()
    hash_full_counter: Counter = Counter()

    PROGRESS_EVERY = 2000
    t0 = time.perf_counter()

    with OUT_JSONL.open("w") as fout:
        for idx, (jid, meta) in enumerate(records_meta.items()):
            n_total += 1
            polluted = bool(meta.get("polluted"))
            chars = int(meta.get("chars") or 0)
            org = meta.get("org") or ""
            title = meta.get("title") or ""
            primary_lang = meta.get("primary_lang")

            row: dict = {
                "id": jid,
                "org": org,
                "title": title,
                "primary_lang": primary_lang,
                "chars_rendered": 0,
                "chars_normalized": 0,
                "hash_full": None,
                "hash_normalized": None,
                "skipped_reason": None,
            }

            if polluted:
                n_polluted += 1
                row["skipped_reason"] = "polluted"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue
            if chars == 0:
                n_empty += 1
                row["skipped_reason"] = "empty"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            path = PERJOB / f"{jid}.json"
            try:
                rec = json.loads(path.read_text())
            except Exception:
                n_io_error += 1
                row["skipped_reason"] = "io_error"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            desc_html = rec.get("description") or ""
            text = render(desc_html)
            if not text:
                n_empty += 1
                row["skipped_reason"] = "empty_after_render"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            full_folded = fold_full(text)
            normalized = normalize_text(text, location_re)

            row["chars_rendered"] = len(text)
            row["chars_normalized"] = len(normalized)
            row["hash_full"] = sha1(full_folded)
            row["hash_normalized"] = sha1(normalized)

            chars_rendered.append(len(text))
            chars_normalized.append(len(normalized))
            hash_full_counter[row["hash_full"]] += 1
            hash_normalized_counter[row["hash_normalized"]] += 1
            n_emitted += 1

            fout.write(json.dumps(row, ensure_ascii=False) + "\n")

            if (idx + 1) % PROGRESS_EVERY == 0:
                elapsed = time.perf_counter() - t0
                rate = (idx + 1) / elapsed
                print(f"  ... {idx+1:,}/{len(records_meta):,}  ({rate:.0f} rec/s)")

    elapsed = time.perf_counter() - t0
    print(f"Done in {elapsed:.0f}s. JSONL: {OUT_JSONL}")

    write_report(
        n_total=n_total,
        n_polluted=n_polluted,
        n_empty=n_empty,
        n_io_error=n_io_error,
        n_emitted=n_emitted,
        n_locations=n_locations,
        chars_rendered=chars_rendered,
        chars_normalized=chars_normalized,
        hash_full_counter=hash_full_counter,
        hash_normalized_counter=hash_normalized_counter,
        elapsed=elapsed,
    )
    print(f"Report: {REPORT}")


def _percentile(values: list[int], pct: float) -> int:
    if not values:
        return 0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round((pct / 100.0) * (len(s) - 1)))))
    return s[k]


def _bucket_dist(counter: Counter) -> tuple[int, int, int, int, int, int]:
    """Return (n_unique_hashes, n_singletons, n_in_clusters, n_clusters,
    largest_cluster_size, n_records_in_largest_5)."""
    n_unique = len(counter)
    n_singletons = sum(1 for c in counter.values() if c == 1)
    cluster_sizes = sorted((c for c in counter.values() if c > 1), reverse=True)
    n_clusters = len(cluster_sizes)
    n_in_clusters = sum(cluster_sizes)
    largest = cluster_sizes[0] if cluster_sizes else 0
    top5 = sum(cluster_sizes[:5])
    return n_unique, n_singletons, n_in_clusters, n_clusters, largest, top5


def write_report(
    *,
    n_total: int,
    n_polluted: int,
    n_empty: int,
    n_io_error: int,
    n_emitted: int,
    n_locations: int,
    chars_rendered: list[int],
    chars_normalized: list[int],
    hash_full_counter: Counter,
    hash_normalized_counter: Counter,
    elapsed: float,
) -> None:
    full = _bucket_dist(hash_full_counter)
    norm = _bucket_dist(hash_normalized_counter)

    lines: list[str] = []
    lines.append("# Phase 5 increment 1 — content hash scan")
    lines.append("")
    lines.append("Auto-generated by `pipeline/dedup_phase5_hash.py`. Re-run after any")
    lines.append("change to the stripping pipeline. The Strategy 1 cluster pass in")
    lines.append("increment 2 reads `pipeline/data/phase5/per_record_dedup.jsonl`.")
    lines.append("")
    lines.append("## Corpus accounting")
    lines.append("")
    lines.append(f"- Total records scanned: **{n_total:,}**")
    lines.append(f"- Polluted (>=30k chars, per findings.md §11): {n_polluted:,}")
    lines.append(f"- Empty / no rendered content: {n_empty:,}")
    lines.append(f"- I/O errors: {n_io_error:,}")
    lines.append(f"- **Hashable records emitted: {n_emitted:,}**")
    lines.append(f"- Wall-clock: {elapsed:.0f}s")
    lines.append("")
    lines.append(f"Location dictionary built from corpus `searchable_locations` + `locations[]`: **{n_locations:,}** unique names compiled into the strip regex.")
    lines.append("")
    lines.append("## Length distribution (chars)")
    lines.append("")
    lines.append("| Stage | min | p10 | median | mean | p90 | max |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    if chars_rendered:
        lines.append(
            f"| rendered (HTML stripped) | {min(chars_rendered):,} | {_percentile(chars_rendered, 10):,} | "
            f"{int(median(chars_rendered)):,} | {int(sum(chars_rendered)/len(chars_rendered)):,} | "
            f"{_percentile(chars_rendered, 90):,} | {max(chars_rendered):,} |"
        )
    if chars_normalized:
        lines.append(
            f"| normalized (post-strip) | {min(chars_normalized):,} | {_percentile(chars_normalized, 10):,} | "
            f"{int(median(chars_normalized)):,} | {int(sum(chars_normalized)/len(chars_normalized)):,} | "
            f"{_percentile(chars_normalized, 90):,} | {max(chars_normalized):,} |"
        )
    lines.append("")
    if chars_rendered and chars_normalized:
        avg_drop = 1.0 - (sum(chars_normalized) / max(1, sum(chars_rendered)))
        lines.append(f"Mean char drop after stripping: **{avg_drop*100:.1f}%**.")
        lines.append("")

    lines.append("## Hash distributions")
    lines.append("")
    lines.append("Both columns count over the **same** set of {:,} hashable records — they only differ in what got stripped before hashing.".format(n_emitted))
    lines.append("")
    lines.append("| Metric | hash_full (rendered + lowercase only) | hash_normalized (full strip) |")
    lines.append("| --- | ---: | ---: |")
    lines.append(f"| Distinct hashes | {full[0]:,} | {norm[0]:,} |")
    lines.append(f"| Singleton records | {full[1]:,} | {norm[1]:,} |")
    lines.append(f"| Records in clusters of size >=2 | {full[2]:,} | {norm[2]:,} |")
    lines.append(f"| Number of clusters (size >=2) | {full[3]:,} | {norm[3]:,} |")
    lines.append(f"| Largest cluster size | {full[4]:,} | {norm[4]:,} |")
    lines.append(f"| Records in top-5 clusters | {full[5]:,} | {norm[5]:,} |")
    lines.append("")
    lines.append("**Reading the table:** if `hash_normalized` shows substantially more clustering than `hash_full`, the stripping pipeline is doing useful work — collapsing template families that differ only in city / pay / dates / numbers. If they're close, stripping isn't catching the variation, and clustering will rely on Strategy 2 (MinHash) instead.")
    lines.append("")
    lines.append("## Top 20 most-clustered hashes (by hash_normalized)")
    lines.append("")
    lines.append("This is a global cross-org view. For Strategy 1, increment 2 will re-cluster within `(org, hash_normalized)` keyed pairs and report cluster sizes by org.")
    lines.append("")
    lines.append("| Rank | Cluster size | hash_normalized prefix |")
    lines.append("| ---: | ---: | --- |")
    for rank, (h, count) in enumerate(hash_normalized_counter.most_common(20), 1):
        lines.append(f"| {rank} | {count:,} | `{h[:16]}...` |")
    lines.append("")
    lines.append("## Next step")
    lines.append("")
    lines.append("Increment 2: cluster within `(org, hash_normalized)`. Top-20 most-clustered orgs + sample title per cluster + per-cluster size histogram.")
    lines.append("")
    REPORT.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
