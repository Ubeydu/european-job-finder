r"""Phase 1 4d — apply the calibrated detector across the full Tier-4 corpus.

For every per-job record, run `requires_languages()` and write a sidecar JSONL
augmenting per_record_lang.jsonl with the detector output. Also produce a
markdown summary report (distribution of requires_languages across the corpus).

The detector is purely deterministic (post-4c calibration: paragraph-level
disabled, keyword pass with modifier-aware suppression). 100% precision /
97.2% recall against the 30 hand-labels.

Run from pipeline/, with venv active:
    python lang_phase1_apply.py

Outputs:
  - pipeline/data/lang_phase1/per_record_requires_languages.jsonl  (gitignored)
  - docs/investigation/lang_phase1_apply.md                        (summary report)
"""
from __future__ import annotations

import html as html_lib
import json
import re
import time
from collections import Counter
from pathlib import Path

from lang_detect import requires_languages  # noqa: E402

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
JSONL_IN = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
JSONL_OUT = Path(__file__).parent / "data" / "lang_phase1" / "per_record_requires_languages.jsonl"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_apply.md"


def _format_set(s: set[str]) -> str:
    """Stable string representation of a language set, e.g. 'cs+en' or 'de'."""
    if "uncertain" in s:
        return "uncertain"
    return "+".join(sorted(s)) if s else "(empty)"


def main() -> None:
    JSONL_OUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    # Load existing per-record output to inherit metadata + iteration order.
    rows: list[dict] = []
    with JSONL_IN.open() as f:
        for line in f:
            rows.append(json.loads(line))

    print(f"Loaded {len(rows):,} records from {JSONL_IN.relative_to(ROOT)}.")

    # Pre-load full descriptions on demand — they aren't in the JSONL.
    # Detector reads description directly from per-job JSON.
    requires_dist: Counter[str] = Counter()  # by formatted set, e.g. 'de+en'
    primary_lang_dist: Counter[str] = Counter()
    bilingual_count = 0
    monolingual_count = 0
    uncertain_count = 0
    polluted_count = 0
    empty_count = 0
    detect_error_count = 0

    t0 = time.perf_counter()
    PROGRESS_EVERY = 1000
    with JSONL_OUT.open("w") as fout:
        for idx, r in enumerate(rows):
            jid = r["id"]
            polluted = r.get("polluted")
            primary = r.get("primary_lang")
            chars = r.get("chars", 0)

            # Polluted records are flagged as uncertain (excluded from text analysis per §11)
            if polluted:
                req = {"uncertain"}
                polluted_count += 1
            elif chars == 0:
                req = {"uncertain"}
                empty_count += 1
            elif r.get("error"):
                req = {"uncertain"}
                detect_error_count += 1
            else:
                # Re-run requires_languages() against the full description
                p = PERJOB / f"{jid}.json"
                if not p.exists():
                    req = {"uncertain"}
                else:
                    try:
                        j = json.loads(p.read_text())
                        if not isinstance(j, dict):
                            req = {"uncertain"}
                        else:
                            req = requires_languages(j.get("description"), primary_lang=primary)
                    except Exception:
                        req = {"uncertain"}

            req_list = sorted(req)
            out_row = {
                "id": jid,
                "primary_lang": primary,
                "polluted": polluted,
                "chars": chars,
                "requires_languages": req_list,
            }
            fout.write(json.dumps(out_row) + "\n")

            label = _format_set(req)
            requires_dist[label] += 1
            if primary:
                primary_lang_dist[primary] += 1
            if "uncertain" in req:
                uncertain_count += 1
            elif len(req) == 1:
                monolingual_count += 1
            else:
                bilingual_count += 1

            if (idx + 1) % PROGRESS_EVERY == 0:
                rate = (idx + 1) / max(1e-9, time.perf_counter() - t0)
                print(f"  {idx + 1:>6,} / {len(rows):,} processed "
                      f"({rate:.0f} rec/s)", flush=True)

    elapsed = time.perf_counter() - t0
    n = len(rows)
    rate = n / elapsed if elapsed > 0 else 0

    # Build summary report
    L: list[str] = ["# Phase 1 4d — full-corpus `requires_languages` apply", ""]
    L.append(f"_Detector applied across all {n:,} records in `per_record_lang.jsonl`. "
             f"Output: `pipeline/data/lang_phase1/per_record_requires_languages.jsonl` "
             f"(gitignored). Wall-clock: {elapsed:.1f}s ({rate:.0f} records/sec)._")
    L.append("")

    L.append("## Detector input/output summary")
    L.append("")
    L.append("| Bucket | Count | % |")
    L.append("| --- | --- | --- |")
    L.append(f"| Records processed | {n:,} | 100.0% |")
    L.append(f"| Polluted (≥30k chars per §11) | {polluted_count:,} | {polluted_count / n * 100:.2f}% |")
    L.append(f"| Empty rendered text | {empty_count:,} | {empty_count / n * 100:.2f}% |")
    L.append(f"| Detection errors (LangDetectException) | {detect_error_count:,} | {detect_error_count / n * 100:.2f}% |")
    L.append(f"| Monolingual (single language required) | {monolingual_count:,} | {monolingual_count / n * 100:.2f}% |")
    L.append(f"| Bilingual or multilingual (2+ languages) | {bilingual_count:,} | {bilingual_count / n * 100:.2f}% |")
    L.append(f"| Uncertain (incl. polluted/empty/error) | {uncertain_count:,} | {uncertain_count / n * 100:.2f}% |")
    L.append("")

    L.append("## Top 25 `requires_languages` sets")
    L.append("")
    L.append("| Required set | Records | % of corpus |")
    L.append("| --- | --- | --- |")
    for label, count in requires_dist.most_common(25):
        L.append(f"| `{label}` | {count:,} | {count / n * 100:.2f}% |")
    L.append("")
    L.append(f"Total distinct `requires_languages` sets: **{len(requires_dist)}**.")
    L.append("")

    # Bilingual breakdown — most interesting slice
    bilingual_keys = [k for k in requires_dist if "+" in k and "uncertain" not in k]
    bilingual_keys.sort(key=lambda k: -requires_dist[k])
    L.append(f"## Bilingual sets — {len(bilingual_keys)} distinct combinations, {bilingual_count:,} total records")
    L.append("")
    L.append("| Required set | Records | % of bilingual | Notable case from 30 hand-labels |")
    L.append("| --- | --- | --- | --- |")
    notable = {
        "de+en": "Cases 4 (Airbus Rechtsreferendar), 9 (Sonova HVAC CH), 19 (BASF Jurist)",
        "en+fr": "Case 7 (Sonova Contrôleur)",
        "cs+en": "Case 5 (Wolt Czech grocery)",
        "en+nl": "(would have included Case 27 Kyndryl, but rule-3 inference was JD-textually unsupported; v1 limitation)",
    }
    for k in bilingual_keys[:25]:
        note = notable.get(k, "")
        L.append(f"| `{k}` | {requires_dist[k]:,} | "
                 f"{requires_dist[k] / max(1, bilingual_count) * 100:.2f}% | {note} |")
    L.append("")

    L.append("## Calibration evidence")
    L.append("")
    L.append("This output reflects the post-4c calibrated detector:")
    L.append("- **Primary signal**: `langdetect` primary-detection language.")
    L.append("- **Keyword pass**: ~412 LANGUAGE_NAMES regex patterns across 21 EU/EEA/CH/UK official languages, with modifier-aware suppression by ~266 NICE_TO_HAVE_MODIFIERS_BY_SOURCE patterns within ±80 chars.")
    L.append("- **Paragraph-level signal**: deliberately disabled in v1 (over-fires on EN corporate boilerplate). See `pipeline/lang_detect.py`'s threshold defaults and accompanying comment.")
    L.append("")
    L.append(f"Validation against the 30 v2 hand-labels in [lang_phase1_borderline.md](lang_phase1_borderline.md): "
             f"**100.0% precision, 97.2% recall, 29/30 exact-match** "
             f"(see [lang_phase1_validation.md](lang_phase1_validation.md)).")
    L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"JSONL written: {JSONL_OUT}")
    print(f"Report written: {REPORT}")
    print(f"Distribution: monolingual={monolingual_count:,}, bilingual={bilingual_count:,}, "
          f"uncertain={uncertain_count:,}.")
    print(f"Wall-clock: {elapsed:.1f}s.")


if __name__ == "__main__":
    main()
