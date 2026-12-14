"""Phase 9 validator — measure the corpus extractor against the labelled set.

Issue #57 increment 5. Compares `pipeline/data/phase9/per_record_phase9.jsonl`
(the extractor's running output) against `pipeline/data/phase9/sample_labelled_final.jsonl`
(the 231-row held-out ground truth from issue #51), and emits a markdown
report at `docs/investigation/phase9_extract_validation.md`.

Designed to be runnable BOTH during and after the extraction:

  - During: reports coverage (X of 231 labelled records processed so far) +
    metrics over the processed slice. Useful as a periodic safety check.
  - After: reports complete metrics with Wilson 95% confidence intervals.

Per-axis outcomes (mirrors phase9_bakeoff.py):

  TP             — labelled positive AND extractor got the same value
  FN             — labelled positive AND extractor said none_stated
  FP             — labelled none_stated AND extractor said non-none_stated
  VALUE_MISMATCH — labelled positive AND extractor said a different positive
                   (right axis fired, wrong enum value). Counted as FP in
                   the precision figure.
  TN             — labelled none_stated AND extractor said none_stated

Calibration-set leakage caveat (per design-principles §13 + §15):
  - The keyword patterns in `phase9_extract.py` were hand-derived from the
    labelled set's phrasings. So precision/recall on keyword-path records
    overestimates corpus-wide keyword precision (calibration ≠ held-out).
  - The LLM path has not seen the labels; LLM-path metrics ARE honest
    held-out measurements.
  - The report breaks out keyword-path vs LLM-path metrics separately so
    each can be read honestly.

CLI:

  python3 pipeline/phase9_extract_validate.py
        # Compute metrics over whatever's in per_record_phase9.jsonl
        # right now; write report + print stdout summary.

  python3 pipeline/phase9_extract_validate.py --quiet
        # Suppress markdown generation; only print stdout summary.
        # Useful for periodic monitoring during a long extraction run.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent.parent
PIPELINE_DIR = Path(__file__).parent
LABELS_PATH = PIPELINE_DIR / "data" / "phase9" / "sample_labelled_final.jsonl"
EXTRACTOR_PATH = PIPELINE_DIR / "data" / "phase9" / "per_record_phase9.jsonl"
LANG_PATH = PIPELINE_DIR / "data" / "lang_phase1" / "per_record_lang.jsonl"
REPORT_PATH = ROOT / "docs" / "investigation" / "phase9_extract_validation.md"

AXES = ("apply_gate", "sponsorship", "relocation")
NONE_STATED = "none_stated"


# ─── Data loading ───────────────────────────────────────────────────────

def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out: list[dict] = []
    with path.open() as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    return out


def _index_by_id(rows: list[dict]) -> dict[int, dict]:
    return {int(r["id"]): r for r in rows if "id" in r}


# ─── Per-axis classification ────────────────────────────────────────────

def _classify(label_val: Optional[str], got_val: Optional[str]) -> str:
    """Return one of TP, FN, FP, VALUE_MISMATCH, TN."""
    label_pos = bool(label_val) and label_val != NONE_STATED
    got_pos = bool(got_val) and got_val != NONE_STATED
    if label_pos and got_pos:
        return "TP" if label_val == got_val else "VALUE_MISMATCH"
    if label_pos and not got_pos:
        return "FN"
    if not label_pos and got_pos:
        return "FP"
    return "TN"


# ─── Wilson 95% CI (Phase 2 pattern) ────────────────────────────────────

def _wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval at 95% confidence. Returns (low, high)."""
    if total == 0:
        return (0.0, 0.0)
    p = successes / total
    n = total
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def _format_metric(successes: int, denom: int, kind: str) -> str:
    """Render `S/D = pp.p% (CI low–high)` or `—` if denom is zero."""
    if denom == 0:
        return f"— ({kind} undefined; denominator is 0)"
    pct = 100.0 * successes / denom
    lo, hi = _wilson(successes, denom)
    return f"{successes}/{denom} = {pct:.1f}% (CI: {100*lo:.1f}–{100*hi:.1f}%)"


# ─── Tally aggregation ──────────────────────────────────────────────────

def _empty_tally() -> dict:
    return {ax: {"TP": 0, "FN": 0, "FP": 0, "TN": 0} for ax in AXES}


def _bump(tally: dict, ax: str, outcome: str) -> None:
    # VALUE_MISMATCH counts as FP for precision
    bucket = "FP" if outcome == "VALUE_MISMATCH" else outcome
    tally[ax][bucket] += 1


def _format_pr(tally: dict) -> str:
    """One-line summary for a single axis's tally."""
    lines = []
    for ax in AXES:
        t = tally[ax]
        p_denom = t["TP"] + t["FP"]
        r_denom = t["TP"] + t["FN"]
        prec = _format_metric(t["TP"], p_denom, "precision")
        rec = _format_metric(t["TP"], r_denom, "recall")
        lines.append(f"  {ax:<13}  P: {prec}\n  {' '*15} R: {rec}")
    return "\n".join(lines)


# ─── Main analysis ──────────────────────────────────────────────────────

def analyze(
    labels: list[dict],
    extractor: dict[int, dict],
    lang_by_id: dict[int, dict],
) -> dict:
    """Build the full validation report data structure."""
    overall = _empty_tally()
    by_stratum: dict[str, dict] = defaultdict(_empty_tally)
    by_lang: dict[str, dict] = defaultdict(_empty_tally)
    by_path: dict[str, dict] = defaultdict(_empty_tally)
    disagreements: list[dict] = []

    coverage_by_stratum: dict[str, dict] = defaultdict(lambda: {"total": 0, "processed": 0})
    path_counter: Counter = Counter()
    processed_ids: set[int] = set()
    not_processed_ids: list[int] = []

    for row in labels:
        jid = int(row["id"])
        stratum = row.get("stratum") or "unknown"
        primary_lang = (lang_by_id.get(jid) or {}).get("primary_lang") or "?"
        coverage_by_stratum[stratum]["total"] += 1

        ex = extractor.get(jid)
        if ex is None:
            not_processed_ids.append(jid)
            continue

        coverage_by_stratum[stratum]["processed"] += 1
        processed_ids.add(jid)
        path = ex.get("extractor_path") or "unknown"
        path_counter[path] += 1

        for ax in AXES:
            label_val = row.get(ax) or NONE_STATED
            got_val = ex.get(ax) or NONE_STATED
            outcome = _classify(label_val, got_val)
            _bump(overall, ax, outcome)
            _bump(by_stratum[stratum], ax, outcome)
            _bump(by_lang[primary_lang], ax, outcome)
            _bump(by_path[path], ax, outcome)
            if outcome in ("FN", "FP", "VALUE_MISMATCH"):
                disagreements.append({
                    "id": jid,
                    "stratum": stratum,
                    "primary_lang": primary_lang,
                    "extractor_path": path,
                    "axis": ax,
                    "label": label_val,
                    "got": got_val,
                    "outcome": outcome,
                })

    return {
        "overall": overall,
        "by_stratum": dict(by_stratum),
        "by_lang": dict(by_lang),
        "by_path": dict(by_path),
        "disagreements": disagreements,
        "coverage_by_stratum": dict(coverage_by_stratum),
        "path_counter": dict(path_counter),
        "processed_count": len(processed_ids),
        "not_processed_ids": not_processed_ids,
        "labelled_count": len(labels),
    }


# ─── Stdout summary (compact, for periodic monitoring) ──────────────────

def print_summary(result: dict) -> None:
    proc = result["processed_count"]
    total = result["labelled_count"]
    pct = 100.0 * proc / total if total else 0.0

    print(f"\n── Phase 9 validator — coverage ──")
    print(f"  labelled records:  {total}")
    print(f"  processed so far:  {proc} ({pct:.1f}%)")
    print(f"  not yet processed: {len(result['not_processed_ids'])}")
    if proc < total:
        print("  (re-run later as the extractor adds more rows.)")

    if proc == 0:
        print("  No processed records yet; metrics undefined.")
        return

    print(f"\n── extractor path breakdown (processed labelled records) ──")
    for path, count in sorted(result["path_counter"].items()):
        share = 100.0 * count / proc
        print(f"  {path:<10}  {count:>4}  ({share:.1f}%)")

    print(f"\n── overall metrics (all processed labelled records) ──")
    print(_format_pr(result["overall"]))

    if result["disagreements"]:
        print(f"\n  disagreements: {len(result['disagreements'])}")
    else:
        print(f"\n  zero disagreements so far.")


# ─── Markdown report ────────────────────────────────────────────────────

def _format_pr_table_row(t: dict) -> tuple[str, str, str]:
    """Return (P_cell, R_cell, n_cell) strings for one axis tally."""
    p_denom = t["TP"] + t["FP"]
    r_denom = t["TP"] + t["FN"]
    return (
        _format_metric(t["TP"], p_denom, "precision"),
        _format_metric(t["TP"], r_denom, "recall"),
        f"{t['TP'] + t['FN'] + t['FP'] + t['TN']}",
    )


def _axis_table(tally: dict, lead_label: str) -> list[str]:
    """Render a markdown table comparing the three axes for one tally."""
    lines = [
        f"| {lead_label} | apply_gate | sponsorship | relocation |",
        "|---|---|---|---|",
    ]
    p_row = ["P"]
    r_row = ["R"]
    n_row = ["n"]
    for ax in AXES:
        p, r, n = _format_pr_table_row(tally[ax])
        p_row.append(p)
        r_row.append(r)
        n_row.append(n)
    for row in (p_row, r_row, n_row):
        lines.append("| " + " | ".join(row) + " |")
    return lines


def write_report(result: dict, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    proc = result["processed_count"]
    total = result["labelled_count"]
    pct = 100.0 * proc / total if total else 0.0

    lines.append("# Phase 9 extractor validation")
    lines.append("")
    lines.append(
        f"Issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57) increment 5 — "
        f"measures the corpus extractor's output (`pipeline/data/phase9/per_record_phase9.jsonl`) "
        f"against the 231-row held-out labelled set (`pipeline/data/phase9/sample_labelled_final.jsonl`)."
    )
    lines.append("")
    lines.append("Auto-generated by `pipeline/phase9_extract_validate.py`. Regenerable.")
    lines.append("")
    lines.append("## Coverage")
    lines.append("")
    lines.append(
        f"- **Labelled records**: {total}"
    )
    lines.append(
        f"- **Processed by extractor so far**: {proc} ({pct:.1f}%)"
    )
    lines.append(
        f"- **Not yet processed**: {len(result['not_processed_ids'])}"
    )
    if proc < total:
        lines.append("")
        lines.append(
            "_Extraction is still in progress. Re-run this validator to refresh "
            "metrics as more rows are written._"
        )
    lines.append("")
    lines.append("### Coverage by stratum")
    lines.append("")
    lines.append("| Stratum | Processed / Labelled |")
    lines.append("|---|---|")
    for stratum, c in sorted(result["coverage_by_stratum"].items()):
        lines.append(f"| `{stratum}` | {c['processed']} / {c['total']} |")
    lines.append("")

    if proc == 0:
        lines.append("_No processed records yet; metrics undefined._")
        report_path.write_text("\n".join(lines))
        return

    lines.append("## Extractor-path breakdown")
    lines.append("")
    lines.append("Distribution of which decision path each processed labelled record took.")
    lines.append("")
    lines.append("| Path | n | % of processed |")
    lines.append("|---|---|---|")
    for path, count in sorted(result["path_counter"].items()):
        share = 100.0 * count / proc
        lines.append(f"| `{path}` | {count} | {share:.1f}% |")
    lines.append("")

    lines.append("## Overall metrics (per-axis precision and recall)")
    lines.append("")
    lines.append(
        "Wilson 95% confidence intervals — matches the Phase 2 calibration pattern "
        "(see `docs/investigation/years_phase2_validation.md`). VALUE_MISMATCH "
        "outcomes (right axis fired, wrong enum value) count as FP in the precision "
        "figure: the extractor committed to a claim, just the wrong one."
    )
    lines.append("")
    lines.extend(_axis_table(result["overall"], "Metric"))
    lines.append("")

    lines.append("## Calibration-set leakage caveat")
    lines.append("")
    lines.append(
        "Per [design-principles §13](../design-principles.md#13-empirical-human-validated-calibration) "
        "and [§15](../design-principles.md#15-held-out-validation-separated-from-calibration), "
        "the keyword patterns in `pipeline/phase9_extract.py` were hand-derived "
        "from this labelled set's positive phrasings (e.g. Bosch UK's `unable to "
        "sponsor`, AUTO1's Spanish relocation cluster, the Czech `Bydliště` anchor)."
    )
    lines.append("")
    lines.append(
        "**Implication**: precision/recall on keyword-path records is calibration "
        "data, not a held-out measurement — high numbers here are expected and "
        "do NOT generalize to fresh corpus data. The LLM path has never seen the "
        "labels and IS a fair held-out measurement. See the per-path breakdown "
        "below to read each register honestly."
    )
    lines.append("")

    lines.append("## Per-path metrics (read honestly)")
    lines.append("")
    for path in sorted(result["by_path"].keys()):
        path_note = ""
        if path == "keyword":
            path_note = " — calibration leakage; ceiling, not estimate."
        elif path == "llm":
            path_note = " — true held-out; honest estimate."
        elif path == "polluted":
            path_note = " — disposition-forced all none_stated; no decision."
        elif path == "empty":
            path_note = " — disposition-forced all none_stated; no decision."
        lines.append(f"### `{path}`{path_note}")
        lines.append("")
        lines.extend(_axis_table(result["by_path"][path], "Metric"))
        lines.append("")

    lines.append("## Per-stratum metrics")
    lines.append("")
    for stratum in sorted(result["by_stratum"].keys()):
        lines.append(f"### `{stratum}`")
        lines.append("")
        lines.extend(_axis_table(result["by_stratum"][stratum], "Metric"))
        lines.append("")

    lines.append("## Per-language metrics")
    lines.append("")
    for lang in sorted(result["by_lang"].keys()):
        lines.append(f"### `{lang}`")
        lines.append("")
        lines.extend(_axis_table(result["by_lang"][lang], "Metric"))
        lines.append("")

    lines.append("## Disagreements")
    lines.append("")
    if not result["disagreements"]:
        lines.append("_Zero disagreements across all processed records and axes._")
    else:
        lines.append(
            f"{len(result['disagreements'])} (case, axis) disagreements where the "
            f"extractor differs from the label. Per-row: id, stratum, language, "
            f"path, axis, label vs got, outcome code."
        )
        lines.append("")
        lines.append(
            "| id | stratum | lang | path | axis | label | got | outcome |"
        )
        lines.append("|---|---|---|---|---|---|---|---|")
        for d in result["disagreements"]:
            lines.append(
                f"| `{d['id']}` | `{d['stratum']}` | `{d['primary_lang']}` | "
                f"`{d['extractor_path']}` | `{d['axis']}` | "
                f"`{d['label']}` | `{d['got']}` | **{d['outcome']}** |"
            )
    lines.append("")

    report_path.write_text("\n".join(lines))


# ─── Main ────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(
        description="Validate the Phase 9 corpus extractor against the labelled set."
    )
    ap.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress markdown report; only print the stdout summary. "
        "Useful for periodic monitoring during a long extraction run.",
    )
    ap.add_argument(
        "--extractor",
        default=str(EXTRACTOR_PATH),
        help="Extractor output JSONL to score against the gold labels. Default: the "
        "production per_record_phase9.jsonl (the cloud baseline). Point at a scratch "
        "eval file (e.g. pipeline/data/phase9/eval_gemma4_12b_it_qat.jsonl) to score a "
        "candidate model — issue #135.",
    )
    ap.add_argument(
        "--report",
        default=str(REPORT_PATH),
        help="Markdown report output path. Default: "
        "docs/investigation/phase9_extract_validation.md. Override when scoring a "
        "candidate model so the production report isn't overwritten.",
    )
    args = ap.parse_args()

    labels = _load_jsonl(LABELS_PATH)
    if not labels:
        sys.stderr.write(f"ERROR: labelled set is empty or missing: {LABELS_PATH}\n")
        sys.exit(1)

    print(f"Scoring extractor: {args.extractor}")
    extractor_rows = _load_jsonl(Path(args.extractor))
    extractor_by_id = _index_by_id(extractor_rows)
    if not extractor_by_id:
        print("WARNING: extractor output is empty — nothing to validate yet.")

    lang_rows = _load_jsonl(LANG_PATH)
    lang_by_id = _index_by_id(lang_rows)

    result = analyze(labels, extractor_by_id, lang_by_id)
    print_summary(result)

    if not args.quiet:
        write_report(result, Path(args.report))
        print(f"\nReport written to {args.report}")


if __name__ == "__main__":
    main()
