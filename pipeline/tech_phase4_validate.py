"""Phase 4 increment 5c — validation harness for the tech-stack matcher.

Loads the 100 hand-labelled validation cases, runs `tech_extract.extract()` on
each, compares matcher output to ground truth, and reports precision / recall
/ modality-accuracy across multiple slices (stratum, modality tier, language,
category).

The validation set is held out — drawn from records OUTSIDE the discovery sample
to avoid the calibration-set leakage that hurt Phase 3 (findings.md §16).

Algorithm:

For each labelled case:
  1. Look up its description text + primary_lang from validation_cases.jsonl
  2. Run tech_extract.extract(text, primary_lang)
  3. Term-level compare against ground-truth labels:
       TP = term-name in both (case-insensitive)
       FP = term in matcher output, not in ground truth
       FN = term in ground truth, not in matcher output
  4. For each TP, compare modalities (4-tier exact + 3-bucket collapsed)

Aggregations:
  - Per stratum                         (4 slices)
  - Per ground-truth modality tier      (4 slices, term-level)
  - Per case primary_lang               (~8 slices, with small-n flags)
  - Per ground-truth category           (~12 slices, with small-n flags)

Outputs:
  - pipeline/data/tech_phase4/validation_results.jsonl  (per-case detail)
  - docs/investigation/tech_phase4_validation.md         (summary report)

Run from pipeline/ with venv active:

    python tech_phase4_validate.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
from pathlib import Path

import tech_extract


ROOT = Path(__file__).parent.parent
CASES_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "validation_cases.jsonl"
LABELS_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "validation_cases_labelled.jsonl"
RESULTS_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "validation_results.jsonl"
REPORT = ROOT / "docs" / "investigation" / "tech_phase4_validation.md"

SMALL_SAMPLE_THRESHOLD = 10  # below this n, annotate slices with (low n)
BUCKET_COLLAPSE = {
    "required_high": "required",
    "required_medium": "required",
    "nice_to_have": "nice_to_have",
    "mentioned_only": "mentioned_only",
}


# --------------------------------------------------------------------------- #
#  Data shapes
# --------------------------------------------------------------------------- #

@dataclass
class TermResult:
    """A single term-level comparison outcome."""
    case_id: int
    stratum: str
    primary_lang: str
    name: str                          # canonical term name (lowercased for keying)
    name_display: str                  # original casing for display
    ground_truth_modality: str | None  # None for FPs
    matcher_modality: str | None       # None for FNs
    ground_truth_category: str | None  # None for FPs
    matcher_category: str | None       # None for FNs
    match_type: str                    # 'tp' / 'fp' / 'fn'


# --------------------------------------------------------------------------- #
#  Per-case comparison
# --------------------------------------------------------------------------- #

def _matcher_output_to_term_dict(matcher_output: dict) -> dict[str, dict]:
    """Flatten matcher output buckets into {name_lower: entry} dict."""
    flat = {}
    for bucket in ("required", "nice_to_have", "mentioned"):
        for entry in matcher_output.get(bucket, []):
            key = entry["name"].lower()
            flat[key] = entry
    return flat


def _labels_to_term_dict(labels: list[dict]) -> dict[str, dict]:
    flat = {}
    for label in labels:
        if not label.get("name"):
            continue
        key = label["name"].lower()
        flat[key] = label
    return flat


def compare_case(matcher_output: dict, gt_labels: list[dict],
                 case_id: int, stratum: str, primary_lang: str) -> list[TermResult]:
    """Return a list of TermResult objects covering all matched/missed/extra terms."""
    matcher = _matcher_output_to_term_dict(matcher_output)
    gt = _labels_to_term_dict(gt_labels)

    matcher_names = set(matcher.keys())
    gt_names = set(gt.keys())

    results: list[TermResult] = []

    # True positives
    for name in matcher_names & gt_names:
        results.append(TermResult(
            case_id=case_id,
            stratum=stratum,
            primary_lang=primary_lang,
            name=name,
            name_display=matcher[name]["name"],
            ground_truth_modality=gt[name].get("modality"),
            matcher_modality=matcher[name].get("modality"),
            ground_truth_category=gt[name].get("category"),
            matcher_category=matcher[name].get("category"),
            match_type="tp",
        ))

    # False positives
    for name in matcher_names - gt_names:
        results.append(TermResult(
            case_id=case_id,
            stratum=stratum,
            primary_lang=primary_lang,
            name=name,
            name_display=matcher[name]["name"],
            ground_truth_modality=None,
            matcher_modality=matcher[name].get("modality"),
            ground_truth_category=None,
            matcher_category=matcher[name].get("category"),
            match_type="fp",
        ))

    # False negatives
    for name in gt_names - matcher_names:
        results.append(TermResult(
            case_id=case_id,
            stratum=stratum,
            primary_lang=primary_lang,
            name=name,
            name_display=gt[name].get("name", name),
            ground_truth_modality=gt[name].get("modality"),
            matcher_modality=None,
            ground_truth_category=gt[name].get("category"),
            matcher_category=None,
            match_type="fn",
        ))

    return results


# --------------------------------------------------------------------------- #
#  Metric computation
# --------------------------------------------------------------------------- #

def _safe_div(num: int, den: int) -> float | None:
    return num / den if den > 0 else None


def _compute_metrics(term_results: list[TermResult]) -> dict:
    """Compute precision/recall/modality-accuracy from a list of TermResult."""
    tp = sum(1 for r in term_results if r.match_type == "tp")
    fp = sum(1 for r in term_results if r.match_type == "fp")
    fn = sum(1 for r in term_results if r.match_type == "fn")

    tps = [r for r in term_results if r.match_type == "tp"]
    modality_4tier_correct = sum(
        1 for r in tps if r.ground_truth_modality == r.matcher_modality
    )
    modality_3bucket_correct = sum(
        1 for r in tps
        if BUCKET_COLLAPSE.get(r.ground_truth_modality) == BUCKET_COLLAPSE.get(r.matcher_modality)
    )

    return {
        "n_terms": tp + fp + fn,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": _safe_div(tp, tp + fp),
        "recall": _safe_div(tp, tp + fn),
        "modality_4tier_accuracy": _safe_div(modality_4tier_correct, tp),
        "modality_3bucket_accuracy": _safe_div(modality_3bucket_correct, tp),
    }


def _aggregate_by_slice(term_results: list[TermResult], slice_fn) -> dict[str, dict]:
    """Group term_results by slice_fn(result), compute metrics per slice."""
    by_slice: dict[str, list[TermResult]] = defaultdict(list)
    for r in term_results:
        key = slice_fn(r)
        if key is None:
            continue
        by_slice[key].append(r)
    return {key: _compute_metrics(results) for key, results in by_slice.items()}


# --------------------------------------------------------------------------- #
#  Report formatting
# --------------------------------------------------------------------------- #

def _fmt_pct(val: float | None) -> str:
    if val is None:
        return "—"
    return f"{val * 100:.1f}%"


def _fmt_metrics_row(label: str, m: dict, total_n_for_slice: int | None = None) -> str:
    n_label = m["n_terms"]
    flag = " *(low n)*" if (total_n_for_slice or n_label) < SMALL_SAMPLE_THRESHOLD else ""
    return (
        f"| {label} | {n_label}{flag} | {m['tp']} / {m['fp']} / {m['fn']} | "
        f"{_fmt_pct(m['precision'])} | {_fmt_pct(m['recall'])} | "
        f"{_fmt_pct(m['modality_3bucket_accuracy'])} | {_fmt_pct(m['modality_4tier_accuracy'])} |"
    )


def _format_report(
    overall: dict,
    by_stratum: dict,
    by_modality: dict,
    by_language: dict,
    by_category: dict,
    n_total_cases: int,
) -> str:
    L: list[str] = []
    L.append("# Phase 4 increment 5c — Tech-stack matcher validation")
    L.append("")
    L.append("Auto-generated by `pipeline/tech_phase4_validate.py`. Do not edit by hand.")
    L.append("")
    L.append("Measures the heuristic matcher (`pipeline/tech_extract.py`) against the "
             "100-case hand-labelled validation set "
             "(`pipeline/data/tech_phase4/validation_cases_labelled.jsonl`). The validation "
             "set was held out — drawn from records OUTSIDE the discovery sample to "
             "avoid calibration-set leakage (per Phase 3's lesson, "
             "[findings.md §16](../findings.md#16-job-role-taxonomy-and-classification)).")
    L.append("")

    # ----------------- Headline -----------------
    L.append("## Headline metrics")
    L.append("")
    L.append("| Metric | Value |")
    L.append("|---|---|")
    L.append(f"| Cases evaluated | {n_total_cases} |")
    L.append(f"| Total terms in ground truth | {overall['tp'] + overall['fn']} |")
    L.append(f"| Total terms claimed by matcher | {overall['tp'] + overall['fp']} |")
    L.append(f"| True positives (matcher correctly identified term) | **{overall['tp']}** |")
    L.append(f"| False positives (matcher claim, no ground truth) | {overall['fp']} |")
    L.append(f"| False negatives (ground truth, matcher missed) | {overall['fn']} |")
    L.append(f"| **Precision** | **{_fmt_pct(overall['precision'])}** |")
    L.append(f"| **Recall** | **{_fmt_pct(overall['recall'])}** |")
    L.append(f"| Modality accuracy (4-tier exact) | {_fmt_pct(overall['modality_4tier_accuracy'])} |")
    L.append(f"| Modality accuracy (3-bucket collapsed) | {_fmt_pct(overall['modality_3bucket_accuracy'])} |")
    L.append("")
    L.append("Notes:")
    L.append("- **Precision / Recall** are term-level: precision = of all terms the matcher "
             "claimed to find, what fraction were also in the ground-truth labels; recall = "
             "of all ground-truth labels, what fraction the matcher caught.")
    L.append("- **Modality accuracy** is computed only over true-positive matches "
             "(matched on name). 4-tier compares `required_high` / `required_medium` / "
             "`nice_to_have` / `mentioned_only` exactly; 3-bucket collapses "
             "`required_high` + `required_medium` → `required` (matches the matcher's "
             "output bucket structure).")
    L.append(f"- **Small-sample flag** *(low n)* applied when slice has fewer than "
             f"{SMALL_SAMPLE_THRESHOLD} terms — numbers are directional.")
    L.append("")

    # ----------------- Per-slice tables -----------------
    def _table(title: str, metrics_by_slice: dict, slice_label: str = "Slice"):
        L.append(f"## {title}")
        L.append("")
        L.append(f"| {slice_label} | n terms | TP / FP / FN | Precision | Recall | "
                 f"Modality (3-bucket) | Modality (4-tier) |")
        L.append("|---|---:|---|---:|---:|---:|---:|")
        # Sort by n_terms desc
        for key in sorted(metrics_by_slice.keys(),
                          key=lambda k: (-metrics_by_slice[k]["n_terms"], str(k))):
            m = metrics_by_slice[key]
            L.append(_fmt_metrics_row(str(key), m))
        L.append("")

    _table("Per stratum", by_stratum, slice_label="Stratum")
    _table("Per ground-truth modality tier", by_modality, slice_label="Modality tier (ground truth)")
    _table("Per primary language", by_language, slice_label="Language")
    _table("Per ground-truth category", by_category, slice_label="Category")

    # ----------------- Notes for interpretation -----------------
    L.append("## Interpretation guide")
    L.append("")
    L.append("- A LOW PRECISION on a slice means the matcher is over-claiming — "
             "patterns are too aggressive for that slice. Action: tighten regex, "
             "add proximity constraints, or expand EXCLUDE_NAMES.")
    L.append("- A LOW RECALL on a slice means the matcher misses real terms — "
             "vocabulary gaps. Action: expand TECH_TERMS, hand-extend, or fix "
             "alias-merging.")
    L.append("- LOW MODALITY ACCURACY on TPs means the matcher correctly finds "
             "the term but mis-classifies its modality — modality-marker tables "
             "or section-detection logic need work for that slice.")
    L.append("- The 3-bucket modality accuracy is the relevant number for the "
             "downstream filter UI (which operates on required vs nice-to-have vs "
             "mentioned). The 4-tier accuracy is for internal calibration only.")
    L.append("")
    L.append("Per-case detail (TP / FP / FN per case) is in "
             "`pipeline/data/tech_phase4/validation_results.jsonl` (gitignored).")
    L.append("")

    return "\n".join(L)


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #

def main() -> None:
    if not CASES_JSONL.exists():
        print(f"ERROR: {CASES_JSONL} not found. Run tech_phase4_validation_inventory.py first.", file=sys.stderr)
        sys.exit(1)
    if not LABELS_JSONL.exists():
        print(f"ERROR: {LABELS_JSONL} not found. Labels must be produced by the fresh-chat "
              "labelling session (see docs/investigation/tech_phase4_validation_briefing.md).",
              file=sys.stderr)
        sys.exit(1)

    # Load cases (description text) keyed by id
    cases_by_id: dict[int, dict] = {}
    with CASES_JSONL.open() as f:
        for line in f:
            rec = json.loads(line)
            cases_by_id[rec["id"]] = rec

    # Load labels keyed by id
    labels_by_id: dict[int, dict] = {}
    with LABELS_JSONL.open() as f:
        for line in f:
            rec = json.loads(line)
            labels_by_id[rec["id"]] = rec

    print(f"[load] cases:  {len(cases_by_id):,}")
    print(f"[load] labels: {len(labels_by_id):,}")

    # Run matcher on each labelled case
    all_term_results: list[TermResult] = []
    per_case_records: list[dict] = []

    for case_id, label_rec in labels_by_id.items():
        case = cases_by_id.get(case_id)
        if not case:
            print(f"  [warn] case_id {case_id} in labels but not in validation_cases.jsonl — skipping", file=sys.stderr)
            continue

        text = case.get("description_text", "")
        primary_lang = case.get("primary_lang") or "en"
        stratum = label_rec.get("stratum") or case.get("stratum", "(unknown)")

        matcher_output = tech_extract.extract(text, primary_lang)

        gt_labels = label_rec.get("labels", [])
        term_results = compare_case(
            matcher_output, gt_labels,
            case_id=case_id, stratum=stratum, primary_lang=primary_lang,
        )
        all_term_results.extend(term_results)

        # Build per-case record for the JSONL output (debug detail)
        per_case_records.append({
            "id": case_id,
            "stratum": stratum,
            "primary_lang": primary_lang,
            "matcher_output": matcher_output,
            "ground_truth": gt_labels,
            "comparison": {
                "true_positives": [
                    {"name": r.name_display, "gt_modality": r.ground_truth_modality,
                     "matcher_modality": r.matcher_modality}
                    for r in term_results if r.match_type == "tp"
                ],
                "false_positives": [
                    {"name": r.name_display, "matcher_modality": r.matcher_modality,
                     "matcher_category": r.matcher_category}
                    for r in term_results if r.match_type == "fp"
                ],
                "false_negatives": [
                    {"name": r.name_display, "gt_modality": r.ground_truth_modality,
                     "gt_category": r.ground_truth_category}
                    for r in term_results if r.match_type == "fn"
                ],
            },
        })

    print(f"[matcher] ran on {len(per_case_records)} cases")

    # Compute metrics
    overall = _compute_metrics(all_term_results)
    by_stratum = _aggregate_by_slice(all_term_results, lambda r: r.stratum)
    by_language = _aggregate_by_slice(all_term_results, lambda r: r.primary_lang or "(null)")
    # Per-modality slice — keyed by ground-truth modality. FPs (no GT modality) excluded.
    by_modality = _aggregate_by_slice(
        all_term_results, lambda r: r.ground_truth_modality
    )
    # Per-category slice — keyed by ground-truth category. FPs excluded similarly.
    by_category = _aggregate_by_slice(
        all_term_results, lambda r: r.ground_truth_category
    )

    # Write per-case JSONL
    RESULTS_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_JSONL.open("w") as f:
        for rec in per_case_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"Wrote {RESULTS_JSONL.relative_to(ROOT)} ({len(per_case_records)} cases)")

    # Write report
    report_md = _format_report(
        overall=overall,
        by_stratum=by_stratum,
        by_modality=by_modality,
        by_language=by_language,
        by_category=by_category,
        n_total_cases=len(per_case_records),
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(report_md)
    print(f"Wrote {REPORT.relative_to(ROOT)}")

    # Headline numbers to console
    print()
    print("=== Headline ===")
    print(f"  Precision: {_fmt_pct(overall['precision'])}")
    print(f"  Recall:    {_fmt_pct(overall['recall'])}")
    print(f"  Modality (3-bucket): {_fmt_pct(overall['modality_3bucket_accuracy'])}")
    print(f"  Modality (4-tier):   {_fmt_pct(overall['modality_4tier_accuracy'])}")
    print()
    print("=== By stratum ===")
    for stratum, m in sorted(by_stratum.items(), key=lambda x: -x[1]["n_terms"]):
        print(f"  {stratum:<26} n={m['n_terms']:>4}  P={_fmt_pct(m['precision'])}  "
              f"R={_fmt_pct(m['recall'])}  Mod3={_fmt_pct(m['modality_3bucket_accuracy'])}")


if __name__ == "__main__":
    main()
