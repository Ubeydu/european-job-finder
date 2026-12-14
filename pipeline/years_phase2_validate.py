"""Phase 2 increment 4 — validation harness (v2).

Reads the hand-labels from docs/investigation/years_phase2_borderline_v2.md
(100-case stratified sample, issue #8) and joins against the current
pipeline/data/years_phase2/per_record_years.jsonl to compute precision,
recall, exact-match rate, and per-stratum / per-language breakdowns.
Reports 95% Wilson confidence intervals for the headline ratios.
Mirrors the Phase 1 validation pattern.

Definitions:
  - extracted_min  := JSONL row's `min` (None if no signal)
  - expected_min   := label parsed from borderline.md (None if blank)
  - extracted_max  := JSONL row's `max`
  - expected_max   := label parsed from borderline.md
  - exact_match    := extracted_min == expected_min AND extracted_max == expected_max
  - precision      := among rows where extracted_min is not None,
                       fraction where extracted_min == expected_min (max ignored)
  - recall         := among rows where expected_min is not None,
                       fraction where extracted_min == expected_min

Run from pipeline/, with venv active:
    python years_phase2_validate.py

Outputs:
  - docs/investigation/years_phase2_validation.md
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
BORDERLINE_MD = ROOT / "docs" / "investigation" / "years_phase2_borderline_v2.md"
EXPECTED_CASES = 100
JSONL = Path(__file__).parent / "data" / "years_phase2" / "per_record_years.jsonl"
OUT = ROOT / "docs" / "investigation" / "years_phase2_validation.md"

CASE_HEADER_RE = re.compile(
    r"^### Case\s+(\d+)\s+—\s+id=(\d+)\s+\(([^,]+),\s*([^,]+),\s*([^)]+)\)",
    re.MULTILINE,
)
LABEL_MIN_RE = re.compile(r"^- `expected_min`:[ \t]*(.*?)[ \t]*$", re.MULTILINE)
LABEL_MAX_RE = re.compile(r"^- `expected_max`:[ \t]*(.*?)[ \t]*$", re.MULTILINE)
NOTES_RE = re.compile(r"^- `notes`:[ \t]*(.*?)[ \t]*$", re.MULTILINE)


def parse_label_value(raw: str) -> int | None:
    """Convert label text to int or None.

    Convention: blank or 'null' → None. Otherwise integer. Anything else is a
    parse error and gets surfaced.
    """
    s = raw.strip()
    if s == "" or s.lower() in {"null", "none", "n/a"}:
        return None
    try:
        return int(s)
    except ValueError:
        raise ValueError(f"Unparseable label value: {s!r}")


def parse_borderline(text: str) -> list[dict]:
    """Walk the borderline markdown and yield one labelled case dict per case.

    Each dict has: case_no, id, primary_lang, seniority, stratum,
    expected_min, expected_max, notes.
    """
    headers = list(CASE_HEADER_RE.finditer(text))
    cases: list[dict] = []
    for i, m in enumerate(headers):
        case_no = int(m.group(1))
        jid = int(m.group(2))
        primary_lang = m.group(3).strip()
        seniority = m.group(4).strip()
        stratum = m.group(5).strip()

        # Slice the body of this case (between this header and the next or EOF).
        start = m.end()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[start:end]

        min_m = LABEL_MIN_RE.search(body)
        max_m = LABEL_MAX_RE.search(body)
        notes_m = NOTES_RE.search(body)

        if not min_m or not max_m:
            raise ValueError(f"Case {case_no} (id={jid}) is missing label fields")

        cases.append({
            "case_no": case_no,
            "id": jid,
            "primary_lang": primary_lang,
            "seniority": seniority,
            "stratum": stratum,
            "expected_min": parse_label_value(min_m.group(1)),
            "expected_max": parse_label_value(max_m.group(1)),
            "notes": notes_m.group(1).strip() if notes_m else "",
        })
    return cases


def load_jsonl_index() -> dict[int, dict]:
    idx: dict[int, dict] = {}
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            idx[r["id"]] = r
    return idx


def fmt_val(v: int | None) -> str:
    return "null" if v is None else str(v)


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a binomial proportion.

    Returns (lo, hi) as fractions in [0, 1]. For n == 0 returns (nan, nan).
    Wilson is preferred over normal-approx for small n and proportions near
    0/1 (which is exactly the regime here: n≈100, ratios ≥85%).
    """
    if n == 0:
        return float("nan"), float("nan")
    phat = successes / n
    denom = 1 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    margin = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - margin), min(1.0, center + margin)


def fmt_ci(successes: int, n: int) -> str:
    if n == 0:
        return "n/a"
    lo, hi = wilson_ci(successes, n)
    return f"{lo * 100:.1f}–{hi * 100:.1f}%"


def main() -> None:
    text = BORDERLINE_MD.read_text()
    cases = parse_borderline(text)
    if len(cases) != EXPECTED_CASES:
        print(f"WARNING: expected {EXPECTED_CASES} cases, parsed {len(cases)}")

    jsonl = load_jsonl_index()

    rows: list[dict] = []
    for c in cases:
        r = jsonl.get(c["id"])
        if r is None:
            print(f"WARNING: case {c['case_no']} (id={c['id']}) not in JSONL")
            continue
        extracted_min = r.get("min")
        extracted_max = r.get("max")
        rows.append({
            **c,
            "extracted_min": extracted_min,
            "extracted_max": extracted_max,
            "min_match": extracted_min == c["expected_min"],
            "max_match": extracted_max == c["expected_max"],
            "exact": (extracted_min == c["expected_min"]
                      and extracted_max == c["expected_max"]),
            "n_matches_in_jsonl": r.get("n_matches", 0),
            "role_specific": r.get("role_specific"),
            "lang_used": r.get("lang_used"),
        })

    # ------------------------------------------------------------------
    # Aggregate metrics
    # ------------------------------------------------------------------
    total = len(rows)
    n_exact = sum(1 for r in rows if r["exact"])
    n_min_match = sum(1 for r in rows if r["min_match"])

    extracted_non_null = [r for r in rows if r["extracted_min"] is not None]
    expected_non_null = [r for r in rows if r["expected_min"] is not None]

    n_prec_succ = sum(1 for r in extracted_non_null if r["min_match"])
    n_rec_succ = sum(1 for r in expected_non_null if r["min_match"])

    precision = (
        n_prec_succ / len(extracted_non_null)
        if extracted_non_null else float("nan")
    )
    recall = (
        n_rec_succ / len(expected_non_null)
        if expected_non_null else float("nan")
    )

    prec_ci = fmt_ci(n_prec_succ, len(extracted_non_null))
    rec_ci = fmt_ci(n_rec_succ, len(expected_non_null))
    exact_ci = fmt_ci(n_exact, total)
    min_match_ci = fmt_ci(n_min_match, total)

    # Per-stratum breakdown
    by_stratum: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_stratum[r["stratum"]].append(r)

    # Per-language breakdown
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_lang[r["primary_lang"]].append(r)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    lines: list[str] = [
        "# Phase 2 increment 4 — extractor validation against hand-labels",
        "",
        "Auto-generated by `pipeline/years_phase2_validate.py`. Re-run after",
        "any change to the extractor or to the borderline labels.",
        "",
        "Compares the current `pipeline/data/years_phase2/per_record_years.jsonl`",
        f"output against the {total} hand-labels in",
        "`docs/investigation/years_phase2_borderline_v2.md`. Phase 2 success bars:",
        "≥85% precision, ≥60% recall (per `docs/analysis-plan.md` §2).",
        "",
        "## Definitions",
        "",
        "- **min_match** — `extracted_min == expected_min` (the year-filter signal).",
        "- **exact** — both `min` AND `max` match the label.",
        "- **precision** — among cases where the extractor returned a non-null",
        "  `min`, the fraction whose `min` matched the label.",
        "- **recall** — among cases where the label says a non-null `min` exists,",
        "  the fraction the extractor caught.",
        "- **95% CI** — Wilson score interval. Tighter than normal-approx for",
        "  proportions near 0/1 at our sample size.",
        "",
        "## Headline metrics",
        "",
        f"- Total cases: **{total}**",
        f"- Exact match (min AND max): **{n_exact} / {total} = "
        f"{n_exact / total * 100:.1f}%** (95% CI: {exact_ci})"
        if total else "- (no rows)",
        f"- min_match: **{n_min_match} / {total} = "
        f"{n_min_match / total * 100:.1f}%** (95% CI: {min_match_ci})"
        if total else "- (no rows)",
        f"- Precision (min): **{precision * 100:.1f}%** "
        f"(over {len(extracted_non_null)} non-null extractions, "
        f"95% CI: {prec_ci}). Target ≥85%.",
        f"- Recall (min): **{recall * 100:.1f}%** "
        f"(over {len(expected_non_null)} non-null labels, "
        f"95% CI: {rec_ci}). Target ≥60%.",
        "",
    ]

    # Per-stratum (with Wilson CIs on precision/recall)
    lines += ["## Per stratum", "",
              "| Stratum | N | exact | min_match | precision (95% CI) | "
              "recall (95% CI) |",
              "| --- | --- | --- | --- | --- | --- |"]
    for stratum in ("explicit_single", "none", "multiple"):
        sub = by_stratum.get(stratum, [])
        n = len(sub)
        if not n:
            continue
        ex = sum(1 for r in sub if r["exact"])
        mm = sum(1 for r in sub if r["min_match"])
        s_extr_nn = [r for r in sub if r["extracted_min"] is not None]
        s_exp_nn = [r for r in sub if r["expected_min"] is not None]
        s_prec_succ = sum(1 for r in s_extr_nn if r["min_match"])
        s_rec_succ = sum(1 for r in s_exp_nn if r["min_match"])
        prec = (s_prec_succ / len(s_extr_nn)
                if s_extr_nn else float("nan"))
        rec = (s_rec_succ / len(s_exp_nn)
               if s_exp_nn else float("nan"))

        def _pct(v: float) -> str:
            return "n/a" if v != v else f"{v * 100:.1f}%"

        prec_cell = (
            "n/a" if not s_extr_nn
            else f"{_pct(prec)} ({fmt_ci(s_prec_succ, len(s_extr_nn))})"
        )
        rec_cell = (
            "n/a" if not s_exp_nn
            else f"{_pct(rec)} ({fmt_ci(s_rec_succ, len(s_exp_nn))})"
        )
        lines.append(
            f"| {stratum} | {n} | {ex}/{n} | {mm}/{n} | "
            f"{prec_cell} | {rec_cell} |"
        )
    lines.append("")

    # Per language
    lines += ["## Per language", "",
              "| primary_lang | N | exact | min_match |",
              "| --- | --- | --- | --- |"]
    for lang in sorted(by_lang.keys()):
        sub = by_lang[lang]
        n = len(sub)
        ex = sum(1 for r in sub if r["exact"])
        mm = sum(1 for r in sub if r["min_match"])
        lines.append(f"| {lang} | {n} | {ex}/{n} | {mm}/{n} |")
    lines.append("")

    # Per-case detail
    lines += ["## Per case",
              "",
              "| # | id | lang | seniority | stratum | extracted (min/max) | "
              "expected (min/max) | min_match | exact |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in sorted(rows, key=lambda r: r["case_no"]):
        ex_str = f"{fmt_val(r['extracted_min'])} / {fmt_val(r['extracted_max'])}"
        exp_str = f"{fmt_val(r['expected_min'])} / {fmt_val(r['expected_max'])}"
        lines.append(
            f"| {r['case_no']} | {r['id']} | {r['primary_lang']} | "
            f"{r['seniority']} | {r['stratum']} | {ex_str} | {exp_str} | "
            f"{'✓' if r['min_match'] else '✗'} | "
            f"{'✓' if r['exact'] else '✗'} |"
        )
    lines.append("")

    # Disagreements (focused list)
    disagreements = [r for r in rows if not r["min_match"]]
    if disagreements:
        lines += ["## Disagreements (min_match = ✗)", ""]
        for r in sorted(disagreements, key=lambda r: r["case_no"]):
            lines.append(
                f"### Case {r['case_no']} — id={r['id']} ({r['primary_lang']}, "
                f"{r['seniority']}, {r['stratum']})"
            )
            lines.append("")
            lines.append(
                f"- extracted: `min={fmt_val(r['extracted_min'])} "
                f"max={fmt_val(r['extracted_max'])}`"
            )
            lines.append(
                f"- expected: `min={fmt_val(r['expected_min'])} "
                f"max={fmt_val(r['expected_max'])}`"
            )
            lines.append(
                f"- Δmin: "
                + (
                    "extractor over-reported"
                    if (r["extracted_min"] is not None
                        and r["expected_min"] is None)
                    else "extractor missed (expected non-null, extracted null)"
                    if (r["extracted_min"] is None
                        and r["expected_min"] is not None)
                    else f"value disagreement ({fmt_val(r['extracted_min'])} "
                         f"vs {fmt_val(r['expected_min'])})"
                )
            )
            if r.get("notes"):
                lines.append(f"- notes: {r['notes']}")
            lines.append("")
    else:
        lines += ["## Disagreements", "",
                  f"None — extractor matches all {total} labels.", ""]

    OUT.write_text("\n".join(lines))
    print(f"Wrote {OUT.relative_to(ROOT)}")
    print(f"  total: {total}, exact: {n_exact}, min_match: {n_min_match}")
    print(f"  precision: {precision * 100:.1f}%  recall: {recall * 100:.1f}%")


if __name__ == "__main__":
    main()
