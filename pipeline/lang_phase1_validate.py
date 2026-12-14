r"""Phase 1 4b — validation harness against the 30 hand-labels.

Parses the v2 hand-classifications from
docs/investigation/lang_phase1_borderline.md (the [x] checkbox markers per
case), runs the deterministic detector against each case's full per-job
JSON, and computes per-case agreement, per-language precision/recall, and
a confusion-style summary.

Success criterion (analysis-plan §1): ≥95% precision overall.

Run from pipeline/, with venv active:
    python lang_phase1_validate.py

Output: docs/investigation/lang_phase1_validation.md
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from lang_detect import requires_languages, render_text  # noqa: E402

ROOT = Path(__file__).parent.parent
BORDERLINE = ROOT / "docs" / "investigation" / "lang_phase1_borderline.md"
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_validation.md"

# Match a case header and capture id; markdown structure is:
#   ## Case N — Stratum X — id `12345` — ...
CASE_HEADER = re.compile(
    r"^## Case (\d+) — Stratum [A-D] — id `(\d+)`",
    re.MULTILINE,
)


def parse_hand_labels() -> list[dict]:
    """Parse v2 [x]-marked checkboxes per case from the borderline report.

    Returns a list of dicts:
      {
        "case": int,
        "id": int,
        "labels": set[str],   # ticked language codes (or {'uncertain'})
      }
    """
    text = BORDERLINE.read_text()
    cases: list[dict] = []

    # Split on case headers; capture (case_num, id, body)
    parts = re.split(r"(## Case (\d+) — Stratum [A-D] — id `(\d+)`)", text)
    i = 1
    while i < len(parts):
        case_num = int(parts[i + 1])
        case_id = int(parts[i + 2])
        body = parts[i + 3] if i + 3 < len(parts) else ""
        # Find ticked checkboxes in the Hand-classification block
        ticked = set()
        for m in re.finditer(r"^- \[x\] `(\w+)` —", body, re.MULTILINE):
            ticked.add(m.group(1))
        cases.append({"case": case_num, "id": case_id, "labels": ticked})
        i += 4
    return cases


def load_description(jid: int) -> str:
    p = PERJOB / f"{jid}.json"
    if not p.exists():
        return ""
    try:
        j = json.loads(p.read_text())
        if not isinstance(j, dict):
            return ""
        return j.get("description") or ""
    except Exception:
        return ""


def main() -> None:
    cases = parse_hand_labels()
    print(f"Loaded {len(cases)} hand-labelled cases.")

    rows: list[dict] = []
    for case in cases:
        desc = load_description(case["id"])
        text = render_text(desc)
        # Run detector
        predicted = requires_languages(desc)
        # 'uncertain' on either side is a special case
        rows.append({
            "case": case["case"],
            "id": case["id"],
            "chars": len(text),
            "labels": case["labels"],
            "predicted": predicted,
        })

    # Per-language precision/recall (treating 'uncertain' as a label like any other).
    # For each language code: TP = both ticked, FP = predicted not labelled,
    # FN = labelled not predicted.
    all_codes = set()
    for r in rows:
        all_codes |= r["labels"]
        all_codes |= r["predicted"]

    confusion = {c: {"TP": 0, "FP": 0, "FN": 0} for c in all_codes}
    exact_match_count = 0
    for r in rows:
        L, P = r["labels"], r["predicted"]
        if L == P:
            exact_match_count += 1
        for c in L | P:
            if c in L and c in P:
                confusion[c]["TP"] += 1
            elif c in P:
                confusion[c]["FP"] += 1
            else:
                confusion[c]["FN"] += 1

    # Aggregate (overall)
    total_TP = sum(c["TP"] for c in confusion.values())
    total_FP = sum(c["FP"] for c in confusion.values())
    total_FN = sum(c["FN"] for c in confusion.values())
    precision = total_TP / max(1, total_TP + total_FP)
    recall = total_TP / max(1, total_TP + total_FN)

    # Build report
    L: list[str] = ["# Phase 1 4b — detector validation against 30 hand-labels", ""]
    L.append(f"_Validation of `pipeline/lang_detect.py` against the v2 "
             f"`requires_languages` labels in [lang_phase1_borderline.md]"
             f"(lang_phase1_borderline.md). Success criterion (analysis-plan §1): "
             f"**≥95% precision overall**._")
    L.append("")

    L.append("## Headline metrics")
    L.append("")
    L.append("| Metric | Value |")
    L.append("| --- | --- |")
    L.append(f"| Cases evaluated | {len(rows)} |")
    L.append(f"| Exact-match cases (predicted set == labelled set) | {exact_match_count} / {len(rows)} ({exact_match_count / len(rows) * 100:.1f}%) |")
    L.append(f"| Total TP (both ticked) | {total_TP} |")
    L.append(f"| Total FP (predicted not labelled) | {total_FP} |")
    L.append(f"| Total FN (labelled not predicted) | {total_FN} |")
    L.append(f"| **Overall precision** | **{precision * 100:.1f}%** |")
    L.append(f"| **Overall recall** | **{recall * 100:.1f}%** |")
    L.append("")

    success = precision >= 0.95
    L.append(f"**Success criterion (≥95% precision):** {'✅ MET' if success else '❌ NOT MET'}")
    L.append("")

    L.append("## Per-language confusion")
    L.append("")
    L.append("| Code | TP | FP | FN | Precision | Recall |")
    L.append("| --- | --- | --- | --- | --- | --- |")
    for code in sorted(confusion.keys()):
        c = confusion[code]
        denom_p = c["TP"] + c["FP"]
        denom_r = c["TP"] + c["FN"]
        p_str = f"{c['TP'] / denom_p * 100:.0f}%" if denom_p else "—"
        r_str = f"{c['TP'] / denom_r * 100:.0f}%" if denom_r else "—"
        L.append(f"| `{code}` | {c['TP']} | {c['FP']} | {c['FN']} | {p_str} | {r_str} |")
    L.append("")

    # Per-case detail (showing only mismatches, then full table)
    L.append("## Mismatches (predicted ≠ labelled)")
    L.append("")
    mismatches = [r for r in rows if r["labels"] != r["predicted"]]
    if not mismatches:
        L.append("_None — every case matched._")
    else:
        L.append("| Case | id | Labelled | Predicted | Diff |")
        L.append("| --- | --- | --- | --- | --- |")
        for r in mismatches:
            labelled_str = " ".join(f"`{x}`" for x in sorted(r["labels"]))
            predicted_str = " ".join(f"`{x}`" for x in sorted(r["predicted"]))
            missed = r["labels"] - r["predicted"]
            extra = r["predicted"] - r["labels"]
            diff_parts = []
            if missed:
                diff_parts.append(f"FN: {' '.join(f'`{x}`' for x in sorted(missed))}")
            if extra:
                diff_parts.append(f"FP: {' '.join(f'`{x}`' for x in sorted(extra))}")
            L.append(f"| {r['case']} | {r['id']} | {labelled_str} | {predicted_str} | {' • '.join(diff_parts)} |")
    L.append("")

    L.append("## All cases (full table)")
    L.append("")
    L.append("| Case | id | chars | Labelled | Predicted | Match? |")
    L.append("| --- | --- | --- | --- | --- | --- |")
    for r in rows:
        labelled_str = " ".join(f"`{x}`" for x in sorted(r["labels"]))
        predicted_str = " ".join(f"`{x}`" for x in sorted(r["predicted"]))
        match = "✓" if r["labels"] == r["predicted"] else "✗"
        L.append(f"| {r['case']} | {r['id']} | {r['chars']:,} | {labelled_str} | {predicted_str} | {match} |")
    L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Overall precision: {precision * 100:.1f}%  (target: ≥95%)")
    print(f"Overall recall:    {recall * 100:.1f}%")
    print(f"Exact-match cases: {exact_match_count}/{len(rows)}")


if __name__ == "__main__":
    main()
