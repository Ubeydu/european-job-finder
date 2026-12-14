"""Phase 2 increment 1 — years-extraction scan over the full Tier-4 corpus.

For every per-job record with a supported primary_lang (EN/DE in increment 1),
runs `extract_years()` and writes a sidecar JSONL row plus a markdown summary
report. Polluted records (per findings.md §11) and empty descriptions are
skipped with a `skipped_reason` annotation so downstream phases see them.

Reads pipeline/data/lang_phase1/per_record_lang.jsonl to get primary_lang and
seniority per record (no re-detection needed).

Run from pipeline/, with venv active:
    python years_phase2_scan.py

Outputs:
  - pipeline/data/years_phase2/per_record_years.jsonl  (gitignored)
  - docs/investigation/years_phase2_scan.md            (summary report)
"""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

from years_extract import extract_years, is_internship_title

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "years_phase2"
OUT_JSONL = OUT_DIR / "per_record_years.jsonl"
REPORT = ROOT / "docs" / "investigation" / "years_phase2_scan.md"

SUPPORTED_LANGS = {
    "en", "de", "fr", "es", "it", "nl", "pl", "cs", "hu", "pt", "ro",
}  # increment 2


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    lang_meta: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            lang_meta[r["id"]] = r

    print(f"Loaded {len(lang_meta):,} records from lang_phase1.")

    n_total = 0
    n_polluted = 0
    n_empty = 0
    n_unsupported = 0
    n_io_error = 0
    n_extracted = 0
    n_with_signal = 0
    n_inferred = 0
    n_matches = 0

    by_lang_eligible: Counter = Counter()
    by_lang_signal: Counter = Counter()
    kind_dist: Counter = Counter()
    modality_dist: Counter = Counter()
    min_dist: Counter = Counter()
    skipped_lang_dist: Counter = Counter()
    seniority_signal: Counter = Counter()  # (seniority, has_signal) -> count

    t0 = time.perf_counter()
    PROGRESS_EVERY = 1000

    with OUT_JSONL.open("w") as fout:
        for idx, (jid, meta) in enumerate(lang_meta.items()):
            n_total += 1
            primary = meta.get("primary_lang")
            polluted = meta.get("polluted")
            chars = meta.get("chars", 0)
            seniority = meta.get("seniority")

            row = {
                "id": jid,
                "primary_lang": primary,
                "polluted": polluted,
                "chars": chars,
                "seniority": seniority,
                "min": None,
                "max": None,
                "role_specific": False,
                "lang_used": None,
                "n_matches": 0,
                "matches": [],
                "skipped_reason": None,
            }

            if polluted:
                n_polluted += 1
                row["skipped_reason"] = "polluted"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            if not chars:
                n_empty += 1
                row["skipped_reason"] = "empty"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            if primary not in SUPPORTED_LANGS:
                n_unsupported += 1
                skipped_lang_dist[primary or "(none)"] += 1
                row["skipped_reason"] = f"lang:{primary}"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            pj = PERJOB / f"{jid}.json"
            try:
                blob = json.loads(pj.read_text())
                desc = blob.get("description", "") or ""
                title = blob.get("title", "") or ""
            except (FileNotFoundError, json.JSONDecodeError):
                n_io_error += 1
                row["skipped_reason"] = "io_error"
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                continue

            res = extract_years(desc, primary)

            # Multi-signal reconciliation (Principle 5): if the listing-API
            # seniority is internship OR the title contains an internship
            # keyword in the primary language, override extracted years to
            # null. The in-text suppressors miss many cases where
            # Praktikum/Ausbildung are far from the year-mention
            # (apprenticeship duration, age gates, etc.). Listing-side
            # seniority is the most reliable internship signal at apply
            # step; the title check (Case 95 PT "Estágio..." / Case 60 NL
            # "MBO Stage...") catches mis-tagged listings whose enum is
            # wrong but whose title is unambiguous.
            internship_signal = (
                seniority == "internship"
                or is_internship_title(title, primary)
            )
            if internship_signal and res["min"] is not None:
                res = {**res, "min": None, "max": None,
                       "role_specific": False}
                row["seniority_override"] = True
            else:
                row["seniority_override"] = False

            row["min"] = res["min"]
            row["max"] = res["max"]
            row["role_specific"] = res["role_specific"]
            row["lang_used"] = res["lang_used"]
            row["n_matches"] = len(res["all_matches"])
            row["matches"] = res["all_matches"]
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")

            n_extracted += 1
            n_matches += len(res["all_matches"])
            by_lang_eligible[primary] += 1

            for mm in res["all_matches"]:
                kind_dist[mm["kind"]] += 1
                modality_dist[mm["modality"]] += 1

            has_signal = res["min"] is not None
            if has_signal:
                n_with_signal += 1
                min_dist[res["min"]] += 1
                by_lang_signal[primary] += 1
                if res["role_specific"]:
                    n_inferred += 1
            seniority_signal[(seniority or "(null)", "with" if has_signal else "without")] += 1

            if (idx + 1) % PROGRESS_EVERY == 0:
                elapsed = time.perf_counter() - t0
                rate = (idx + 1) / elapsed if elapsed else 0
                print(f"  ... {idx + 1:,}/{len(lang_meta):,}  ({rate:.0f} rec/s)")

    elapsed = time.perf_counter() - t0
    rate_str = f"{n_extracted / elapsed:.0f}" if elapsed else "n/a"
    print(f"Done in {elapsed:.0f}s. JSONL: {OUT_JSONL.relative_to(ROOT)}")

    coverage_pct = (n_with_signal / n_extracted * 100) if n_extracted else 0.0

    lines: list[str] = [
        "# Phase 2 increment 1 — years-extraction scan",
        "",
        "Auto-generated by `pipeline/years_phase2_scan.py`. Re-run to regenerate.",
        "",
        "## Scope",
        "",
        f"- Records considered: **{n_total:,}**",
        f"- Polluted (skipped per findings §11): **{n_polluted:,}**",
        f"- Empty rendered text: **{n_empty:,}**",
        f"- Unsupported language (increment 1 covers EN+DE only): **{n_unsupported:,}**",
        f"- I/O errors reading per-job JSON: **{n_io_error:,}**",
        f"- Eligible & extracted: **{n_extracted:,}**",
        "",
        f"Wall-clock: {elapsed:.0f}s ({rate_str} extractions/sec).",
        "",
        "## Top-line signal",
        "",
        f"- Records with usable years-filter signal (`min` not null): **{n_with_signal:,} / {n_extracted:,} = {coverage_pct:.1f}%**",
        f"- Of which umbrella-inferred (sub-only matches, Pattern D): **{n_inferred:,}**",
        f"- Total year-matches across eligible records: **{n_matches:,}**",
        "",
    ]

    lines += ["## Match classification", "",
              "| Kind | Count |", "| --- | --- |"]
    for k, c in kind_dist.most_common():
        lines.append(f"| {k} | {c:,} |")
    lines += ["",
              "| Modality | Count |", "| --- | --- |"]
    for k, c in modality_dist.most_common():
        lines.append(f"| {k} | {c:,} |")

    lines += ["", "## Min-years distribution (records with signal)", "",
              "Reading: `≤N` columns answer 'a candidate with N years clears how many",
              "jobs?'; `≥N` columns answer 'how many jobs require at least N years?'.",
              "Percentages are over the total signal records (denominator equals the",
              "bottom-row `≤N count` and top-row `≥N count`).",
              "",
              "| min years | Count | ≤N count | ≤N % | ≥N count | ≥N % |",
              "| --- | --- | --- | --- | --- | --- |"]
    sig_total = sum(min_dist.values()) or 1
    asc = 0
    for k in sorted(min_dist.keys()):
        c = min_dist[k]
        asc += c
        desc = sig_total - (asc - c)
        lines.append(
            f"| {k} | {c:,} | {asc:,} | {asc / sig_total * 100:.1f}% | "
            f"{desc:,} | {desc / sig_total * 100:.1f}% |"
        )

    lines += ["", "## Per language", "",
              "| primary_lang | Eligible | With signal | Coverage |",
              "| --- | --- | --- | --- |"]
    for lang in sorted(by_lang_eligible.keys()):
        elig = by_lang_eligible[lang]
        sig = by_lang_signal[lang]
        cov = (sig / elig * 100) if elig else 0
        lines.append(f"| {lang} | {elig:,} | {sig:,} | {cov:.1f}% |")

    if skipped_lang_dist:
        lines += ["", "## Records skipped due to unsupported primary_lang", "",
                  "Top skipped languages (increments 2+ will pick these up):", "",
                  "| primary_lang | Count |", "| --- | --- |"]
        for lang, c in skipped_lang_dist.most_common(15):
            lines.append(f"| {lang} | {c:,} |")

    lines += ["", "## Seniority × signal-presence cross-tab",
              "",
              "Eligible records only. The years-filter signal density should",
              "rise with seniority (mid_senior+ JDs are more likely to state",
              "explicit years). Soft sanity check; not yet calibration data.",
              "",
              "| seniority | with signal | without signal |",
              "| --- | --- | --- |"]
    seniorities = sorted({k[0] for k in seniority_signal.keys()})
    for s in seniorities:
        with_n = seniority_signal.get((s, "with"), 0)
        without_n = seniority_signal.get((s, "without"), 0)
        lines.append(f"| {s} | {with_n:,} | {without_n:,} |")

    lines += ["",
              "## Notes",
              "",
              "Increment 1 scope: EN+DE patterns only. Increments 2+ extend to",
              "fr/es/it/nl/pl/cs/hu/pt/ro per the findings §13 distribution.",
              "",
              "Per-record output (gitignored) at",
              "`pipeline/data/years_phase2/per_record_years.jsonl`. Each row",
              "includes the full `matches` list with `kind`/`modality`/`context`",
              "for hand-audit at the borderline-labelling stage.",
              ""]

    REPORT.write_text("\n".join(lines))
    print(f"Report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
