"""Phase 1 — primary-language scan over the full per-job corpus.

Walks research/filtered_crawl/per_job/*.json, runs langdetect on every valid
non-polluted description, and writes one JSONL row per record plus a markdown
summary report.

Per findings.md §11, records with rendered-text length >= 30,000 chars are
flagged `polluted=true` and excluded from description-text analysis (their lang
fields are left null but the row is still written so downstream phases see
them).

Per findings.md §12, langdetect's `detect_langs()` returns a proportional
probability vector — the multi-language signal Phase 1 builds on. We capture
the full vector, not just the top entry.

Run from pipeline/, with venv active:
    python lang_phase1_scan.py

Outputs:
  - pipeline/data/lang_phase1/per_record_lang.jsonl
  - docs/investigation/lang_phase1_scan.md
"""
import html as html_lib
import json
import re
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
LISTING_PAGES = ROOT / "research" / "filtered_crawl" / "listing_pages"
OUT_DIR = Path(__file__).parent / "data" / "lang_phase1"
OUT_JSONL = OUT_DIR / "per_record_lang.jsonl"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_scan.md"

POLLUTED_THRESHOLD = 30_000  # findings.md §11

# Listing-only fields we copy into each row (per-job JSON does not carry them;
# per findings.md §3 vs §4, these are listing-API-only fields).
LISTING_FIELDS = ("seniority", "searchable_locations", "work_mode")


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def build_listing_index() -> dict[int, dict]:
    """Walk listing_pages/*.json once and return id -> {seniority, searchable_locations, work_mode}."""
    index: dict[int, dict] = {}
    for f in sorted(LISTING_PAGES.glob("*.json")):
        page = json.loads(f.read_text())
        for j in page.get("results", {}).get("jobs", []) or []:
            jid = j.get("id")
            if jid is None:
                continue
            index[jid] = {k: j.get(k) for k in LISTING_FIELDS}
    return index


def main() -> None:
    from langdetect import detect_langs, DetectorFactory
    from langdetect.lang_detect_exception import LangDetectException
    DetectorFactory.seed = 0  # deterministic; matches lang_detect_compare.py

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Building listing index...")
    t_idx = time.perf_counter()
    listing_index = build_listing_index()
    print(f"  indexed {len(listing_index):,} listing records in "
          f"{time.perf_counter() - t_idx:.1f}s")

    files = sorted(PERJOB.glob("*.json"))
    total_files = len(files)
    listing_hits = 0
    listing_misses = 0

    parse_errors = 0
    null_records = 0
    empty_descriptions = 0
    polluted = 0
    detected = 0
    detect_errors = 0
    primary_hist: Counter[str] = Counter()
    error_examples: list[tuple[int, str]] = []

    t0 = time.perf_counter()
    with OUT_JSONL.open("w") as out:
        for f in files:
            try:
                j = json.loads(f.read_text())
            except (json.JSONDecodeError, UnicodeDecodeError):
                parse_errors += 1
                continue

            if not isinstance(j, dict):
                null_records += 1
                continue

            text = render_text(j.get("description") or "")
            chars = len(text)
            jid = j.get("id", -1)
            org = (j.get("organization") or {}).get("name") or "?"
            title = (j.get("title") or "")[:200]
            locations = j.get("locations") or []

            listing = listing_index.get(jid)
            if listing is None:
                listing_misses += 1
                searchable_locations = []
                seniority = None
                work_mode = None
            else:
                listing_hits += 1
                searchable_locations = listing.get("searchable_locations") or []
                seniority = listing.get("seniority")
                work_mode = listing.get("work_mode")

            row = {
                "id": jid,
                "org": org,
                "title": title,
                "searchable_locations": searchable_locations,
                "locations": locations,
                "seniority": seniority,
                "work_mode": work_mode,
                "chars": chars,
                "polluted": False,
                "primary_lang": None,
                "primary_prob": None,
                "detect_langs": None,
                "error": None,
            }

            if chars == 0:
                empty_descriptions += 1
                out.write(json.dumps(row) + "\n")
                continue

            if chars >= POLLUTED_THRESHOLD:
                polluted += 1
                row["polluted"] = True
                out.write(json.dumps(row) + "\n")
                continue

            try:
                vec = detect_langs(text)
                detected += 1
                row["detect_langs"] = [[p.lang, round(p.prob, 6)] for p in vec]
                if vec:
                    row["primary_lang"] = vec[0].lang
                    row["primary_prob"] = round(vec[0].prob, 6)
                    primary_hist[vec[0].lang] += 1
            except LangDetectException as e:
                detect_errors += 1
                row["error"] = str(e)[:200]
                if len(error_examples) < 10:
                    error_examples.append((jid, row["error"]))

            out.write(json.dumps(row) + "\n")

    elapsed = time.perf_counter() - t0
    valid_records = total_files - parse_errors - null_records
    rate = detected / elapsed if elapsed > 0 else 0.0

    L: list[str] = ["# Phase 1 — primary-language scan", ""]
    L.append(f"_Source: `{PERJOB.relative_to(ROOT)}`_")
    L.append(f"_Per-record output: `{OUT_JSONL.relative_to(ROOT)}` (gitignored)_")
    L.append("")
    L.append("## Run summary")
    L.append("")
    L.append("| Metric | Count | % of total |")
    L.append("|---|---:|---:|")
    L.append(f"| Total `.json` files | {total_files:,} | 100.0% |")
    L.append(f"| Parse errors | {parse_errors:,} | {parse_errors / max(1, total_files) * 100:.2f}% |")
    L.append(f"| Null records | {null_records:,} | {null_records / max(1, total_files) * 100:.2f}% |")
    L.append(f"| **Valid records** | **{valid_records:,}** | **{valid_records / max(1, total_files) * 100:.1f}%** |")
    L.append("")
    L.append("| Description metric | Count | % of valid |")
    L.append("|---|---:|---:|")
    L.append(f"| Empty (no text) | {empty_descriptions:,} | {empty_descriptions / max(1, valid_records) * 100:.2f}% |")
    L.append(f"| Polluted (>= {POLLUTED_THRESHOLD:,} chars, findings.md §11) | {polluted:,} | "
             f"{polluted / max(1, valid_records) * 100:.2f}% |")
    L.append(f"| Successfully detected | {detected:,} | {detected / max(1, valid_records) * 100:.2f}% |")
    L.append(f"| `LangDetectException` errors | {detect_errors:,} | "
             f"{detect_errors / max(1, valid_records) * 100:.2f}% |")
    L.append("")
    L.append(f"**Wall-clock**: {elapsed:.1f}s ({rate:.0f} detections/sec).")
    L.append("")
    L.append(f"**Listing-side merge**: {listing_hits:,} hits, {listing_misses:,} misses "
             f"(per-job IDs not present in `listing_pages/`). Misses keep "
             "`searchable_locations` empty and `seniority`/`work_mode` null.")
    L.append("")

    L.append("## Primary-language histogram (top 20)")
    L.append("")
    L.append("Counts the top entry of each record's `detect_langs` vector. The full vector "
             "(used for multi-language signals in later increments) is preserved per-record "
             "in the JSONL output.")
    L.append("")
    L.append("| Rank | Language | Records | % of detected |")
    L.append("|---:|---|---:|---:|")
    for i, (lang, n) in enumerate(primary_hist.most_common(20), start=1):
        L.append(f"| {i} | `{lang}` | {n:,} | {n / max(1, detected) * 100:.2f}% |")
    L.append("")
    L.append(f"**Total distinct primary languages detected**: {len(primary_hist)}.")
    L.append("")

    if error_examples:
        L.append("## First detection errors (up to 10)")
        L.append("")
        L.append("| Job ID | Error |")
        L.append("|---|---|")
        for jid, err in error_examples:
            L.append(f"| {jid} | `{err}` |")
        L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"JSONL written: {OUT_JSONL}")
    print(f"Report written: {REPORT}")
    print(f"Detected {detected:,} / {valid_records:,} valid in {elapsed:.1f}s.")


if __name__ == "__main__":
    main()
