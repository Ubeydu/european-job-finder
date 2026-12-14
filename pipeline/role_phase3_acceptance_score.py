"""Phase 3c step 5 (continued) — score the acceptance-50 hand-labels.

Reads:
  pipeline/data/role_phase3/acceptance_50/results.jsonl  (50 LLM classifications)
  pipeline/data/role_phase3/acceptance_50/worksheet.md   (with **Label:** lines filled in)

Parses the user's hand-labels from the worksheet, compares against the LLM
output, and writes:
  pipeline/data/role_phase3/acceptance_50/labels.jsonl    (machine-readable labels)
  docs/investigation/role_phase3_acceptance_50.md         (acceptance report)

Phase 3c success criterion:
  - ≥80% precision overall
  - no leaf with <60% precision

Run from pipeline/, with venv active:
    python role_phase3_acceptance_score.py
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
DATA = Path(__file__).parent / "data" / "role_phase3" / "acceptance_50"
RESULTS = DATA / "results.jsonl"
WORKSHEET = DATA / "worksheet.md"
LABELS_OUT = DATA / "labels.jsonl"
REPORT = ROOT / "docs" / "investigation" / "role_phase3_acceptance_50.md"

LABEL_BAR_OVERALL = 0.80
LABEL_BAR_PER_LEAF = 0.60


def _top_level(cat: str | None) -> str | None:
    if not cat:
        return None
    if cat == "OTHER":
        return "OTHER"
    return cat.split(".")[0]


def _parse_worksheet(text: str) -> dict[int, dict]:
    """Extract per-case labels: {id: {expected_category, expected_name}}."""
    out: dict[int, dict] = {}
    # Each case starts with `## Case N/M — id <int>`; look for **Label:** lines.
    # Worksheet structure is stable so we can scan blocks.
    for block in re.split(r"(?m)^## Case ", text):
        m = re.search(r"id\s+(\d+)", block)
        if not m:
            continue
        jid = int(m.group(1))
        # Find first non-empty Label line in this block
        label_match = re.search(r"\*\*Label:\*\*\s*(.+?)(?:\n|$)", block)
        if not label_match:
            continue
        raw = label_match.group(1).strip()
        if not raw:
            continue
        # Accept formats: "10.1 Sales Associate", "10.1", "OTHER", "OTHER xxx"
        cat_match = re.match(r"(\d{1,2}\.\d{1,2}|OTHER)\b\s*(.*)", raw)
        if not cat_match:
            continue
        cat = cat_match.group(1)
        name = cat_match.group(2).strip()
        out[jid] = {"expected_category": cat, "expected_name": name}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Score a role acceptance run against the worksheet hand-labels."
    )
    ap.add_argument(
        "--results",
        default=str(RESULTS),
        help="LLM results JSONL to score. Default: acceptance_50/results.jsonl "
        "(the llama3.1:8b baseline). Point at a candidate-model file (#135).",
    )
    ap.add_argument(
        "--report",
        default=str(REPORT),
        help="Markdown report output path. Default: docs/investigation/"
        "role_phase3_acceptance_50.md. Override so a candidate run doesn't overwrite it.",
    )
    args = ap.parse_args()
    results_path = Path(args.results)
    report_path = Path(args.report)

    results = [json.loads(l) for l in results_path.read_text().splitlines() if l.strip()]
    print(f"Loaded {len(results)} LLM results from {results_path}.")

    if not WORKSHEET.exists():
        print(f"ERROR: {WORKSHEET.relative_to(ROOT)} not found.")
        return

    labels = _parse_worksheet(WORKSHEET.read_text())
    print(f"Parsed {len(labels)} labels from worksheet.")
    if len(labels) < len(results):
        missing = [r["id"] for r in results if r["id"] not in labels]
        print(f"  WARNING: {len(missing)} cases unlabelled. First 5: {missing[:5]}")

    # Persist labels for downstream use
    with LABELS_OUT.open("w") as f:
        for r in results:
            jid = r["id"]
            if jid in labels:
                f.write(json.dumps({"id": jid, **labels[jid]}, ensure_ascii=False) + "\n")
    print(f"Wrote {LABELS_OUT.relative_to(ROOT)}")

    # Score
    leaf_correct = 0
    top_correct = 0
    leaf_unparsed = 0
    n = 0
    per_leaf: dict[str, dict] = defaultdict(lambda: {"n": 0, "ok": 0, "rows": []})
    rows: list[dict] = []
    for r in results:
        jid = r["id"]
        if jid not in labels:
            continue
        n += 1
        gt_cat = labels[jid]["expected_category"]
        gt_name = labels[jid]["expected_name"]
        llm_cat = r.get("category")
        llm_name = r.get("leaf_name") or ""
        leaf_ok = llm_cat == gt_cat
        top_ok = _top_level(llm_cat) == _top_level(gt_cat)
        if not llm_cat:
            leaf_unparsed += 1
        if leaf_ok:
            leaf_correct += 1
        if top_ok:
            top_correct += 1
        per_leaf[gt_cat]["n"] += 1
        if leaf_ok:
            per_leaf[gt_cat]["ok"] += 1
        per_leaf[gt_cat]["rows"].append({
            "id": jid,
            "title": r["title"],
            "stripped_title": r["stripped_title"],
            "primary_lang": r.get("primary_lang"),
            "expected": gt_cat,
            "expected_name": gt_name,
            "llm": llm_cat,
            "llm_name": llm_name,
            "leaf_ok": leaf_ok,
            "top_ok": top_ok,
        })
        rows.append(per_leaf[gt_cat]["rows"][-1])

    leaf_pct = 100 * leaf_correct / n if n else 0
    top_pct = 100 * top_correct / n if n else 0

    print(f"\nLeaf-level precision : {leaf_correct}/{n} = {leaf_pct:.1f}%")
    print(f"Top-level precision  : {top_correct}/{n} = {top_pct:.1f}%")
    print(f"Unparsed LLM responses: {leaf_unparsed}")

    # Build report
    lines: list[str] = []
    lines.append("# Phase 3c step 5 — acceptance test on 50 random ambiguous titles\n")
    lines.append(
        "Auto-generated by `pipeline/role_phase3_acceptance_score.py`. Companion to "
        "`pipeline/role_phase3_acceptance_50.py` (sampler + LLM run).\n"
    )
    lines.append(
        "Phase 3c success criteria (per `docs/analysis-plan.md` §3c): "
        f"**≥{int(LABEL_BAR_OVERALL*100)}% precision overall**, "
        f"**no leaf with <{int(LABEL_BAR_PER_LEAF*100)}% precision**.\n"
    )
    lines.append("## Headline\n")
    lines.append("| Metric | Value | Bar | Status |")
    lines.append("|---|---:|---:|:---:|")
    overall_ok = "✅" if leaf_pct >= LABEL_BAR_OVERALL * 100 else "❌"
    lines.append(f"| Leaf-level precision | {leaf_correct}/{n} = **{leaf_pct:.1f}%** | ≥{int(LABEL_BAR_OVERALL*100)}% | {overall_ok} |")
    lines.append(f"| Top-level precision | {top_correct}/{n} = **{top_pct:.1f}%** | (informational) | — |")
    lines.append(f"| Unparsed LLM responses | {leaf_unparsed}/{n} | (informational) | — |")
    lines.append("")

    lines.append("## Per-leaf precision (expected leaves only)\n")
    lines.append("Where the *hand-label* says a leaf, how often did the LLM agree?\n")
    lines.append("| Expected leaf | n | Correct | Precision | Bar |")
    lines.append("|---|---:|---:|---:|:---:|")
    failing_leaves: list[str] = []
    for leaf in sorted(per_leaf.keys(), key=lambda x: (-per_leaf[x]["n"], x)):
        d = per_leaf[leaf]
        pct = 100 * d["ok"] / d["n"]
        bar_status = "✅" if pct >= LABEL_BAR_PER_LEAF * 100 else "❌"
        if pct < LABEL_BAR_PER_LEAF * 100:
            failing_leaves.append(leaf)
        lines.append(f"| `{leaf}` | {d['n']} | {d['ok']} | {pct:.0f}% | {bar_status} |")
    lines.append("")

    lines.append("## Disagreements\n")
    disagreements = [r for r in rows if not r["leaf_ok"]]
    if not disagreements:
        lines.append("None — all 50 cases agree at leaf level.\n")
    else:
        lines.append(f"{len(disagreements)} cases where LLM ≠ hand-label.\n")
        lines.append("| ID | Lang | Title | Expected | LLM said | Top-level match |")
        lines.append("|---|---|---|---|---|:---:|")
        for r in disagreements:
            top_mark = "✓" if r["top_ok"] else "✗"
            t = r["title"].replace("|", "\\|")
            lines.append(
                f"| {r['id']} | {r['primary_lang']} | {t} | "
                f"`{r['expected']}` {r['expected_name']} | "
                f"`{r['llm']}` {r['llm_name']} | {top_mark} |"
            )
        lines.append("")

    # Verdict
    lines.append("## Verdict\n")
    if leaf_pct >= LABEL_BAR_OVERALL * 100 and not failing_leaves:
        lines.append("**Phase 3c success bars cleared.** Pipeline is ready for the full-corpus run.\n")
    else:
        lines.append("**Below Phase 3c success bars.** Failure points:\n")
        if leaf_pct < LABEL_BAR_OVERALL * 100:
            lines.append(
                f"- Overall leaf precision {leaf_pct:.1f}% < {int(LABEL_BAR_OVERALL*100)}% target."
            )
        if failing_leaves:
            lines.append(
                f"- Leaves below {int(LABEL_BAR_PER_LEAF*100)}% per-leaf bar: "
                + ", ".join(f"`{l}`" for l in failing_leaves)
            )
        lines.append("")
        lines.append(
            "**Next moves to consider:** (a) refine prompt for failing leaves and "
            "re-run; (b) try a mid-sized model (qwen2.5:14b — ~9 GB, fits on 16 GB "
            "RAM); (c) reframe scope (e.g., ship at top-level granularity only); "
            "(d) accept the floor and document.\n"
        )

    report_path.write_text("\n".join(lines))
    print(f"\nWrote {report_path}")


if __name__ == "__main__":
    main()
