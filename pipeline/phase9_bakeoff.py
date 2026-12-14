"""Phase 9 LLM bake-off — compare candidate models against the labelled set.

Issue #57 increment 3. Runs each model on a hand-picked 12-case subset of the
231-row labelled set (`sample_labelled_final.jsonl`), records each model's
output + latency + JSON-validity, and emits a markdown report comparing
per-axis precision/recall, per-case agreement, and per-model disagreements.

The 12 cases are NOT random; they're hand-picked to probe specific failure
modes — multi-axis sentences, conditional language, non-English text, the
rubric-gap citizenship cases, and modal-silent cases (for false-positive
testing). See BAKEOFF_CASES below for the rationale per case.

Outputs:
  - pipeline/data/phase9/bakeoff_results.jsonl — one row per (model, case),
    append-mode + skip-if-already-present so the run is resumable if quotas
    chunk it across sessions. Re-run with --clean to start fresh.
  - docs/investigation/phase9_bakeoff.md — human-readable report.

Run from project root with venv active and OLLAMA_API_KEY exported:

    python3 pipeline/phase9_bakeoff.py

Default models = the four that passed the increment-2 smoke test on free
tier (gemma4:31b-cloud, gpt-oss:20b-cloud, gpt-oss:120b-cloud,
nemotron-3-super:cloud). Override with `--models a,b,c`.

Quota footprint: 12 cases × N models. With 4 models = 48 calls total.
Sequential pacing: one call at a time. Expected wall-clock ~5-10 min.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent.parent
PIPELINE_DIR = Path(__file__).parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LABELS_PATH = PIPELINE_DIR / "data" / "phase9" / "sample_labelled_final.jsonl"
OUT_JSONL = PIPELINE_DIR / "data" / "phase9" / "bakeoff_results.jsonl"
OUT_REPORT = ROOT / "docs" / "investigation" / "phase9_bakeoff.md"

sys.path.insert(0, str(PIPELINE_DIR))
from phase9_extract_llm import OllamaClient  # noqa: E402
from phase9_sample import render_with_paragraphs, classify_url_host  # noqa: E402


# Hand-picked bake-off cases. Each tuple: (id, org_short, primary_lang, rationale).
# Order is deliberate — positives first (1-9), then 3 silent cases (10-12) for
# the false-positive test.
BAKEOFF_CASES: list[tuple[int, str, str, str]] = [
    (66873378, "PepsiCo UK", "en", "Multi-axis terse bullets ('Visa sponsorship.' + 'Relocation package.')"),
    (71372335, "Bosch UK", "en", "No-sponsorship + 'right to work' trap (must not map to apply_gate)"),
    (75390456, "HelloFresh UK", "en", "Softened no-sponsorship ('unfortunately...at this time')"),
    (74688061, "N26", "en", "Multi-axis in a single sentence ('Relocation package with visa support')"),
    (76618899, "Zalando", "de", "German conditional ('Umzugshilfe verfügbar — vorbehaltlich vorheriger Vereinbarung')"),
    (73705169, "AUTO1", "es", "Spanish JD with 3 distinct relocation phrasings"),
    (29949873, "Kion CZ", "cs", "Czech 'Bydliště Plzeň' — the case Codex caught but Claude missed"),
    (50489504, "Kyndryl NL", "nl", "Dutch citizenship gate ('Nederlands paspoort + VGB')"),
    (76587556, "Airbus VIE", "en", "EU citizenship requirement (rubric: required_eu_residency)"),
    (71010711, "Autodesk AT", "en", "Modal silent EN + Workday URL (ats_gate_suspected=true)"),
    (60375914, "Sonova FR", "fr", "Modal silent in French + named_ats URL"),
    (74514342, "Deutsche Post", "de", "Modal silent in German junior-template JD"),
]


DEFAULT_MODELS = (
    "gemma4:31b-cloud,gpt-oss:20b-cloud,gpt-oss:120b-cloud,nemotron-3-super:cloud"
)


# ─── Data loading + I/O ─────────────────────────────────────────────────

def _load_labels() -> dict[int, dict]:
    out: dict[int, dict] = {}
    with LABELS_PATH.open() as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = r
    return out


def _load_completed_runs() -> set[tuple[str, int]]:
    if not OUT_JSONL.exists():
        return set()
    done: set[tuple[str, int]] = set()
    with OUT_JSONL.open() as f:
        for line in f:
            try:
                r = json.loads(line)
                done.add((r["model"], r["case_id"]))
            except Exception:
                continue
    return done


def _append_result(row: dict) -> None:
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _render_record(jid: int) -> tuple[str, str]:
    """Return (rendered_description, apply_url). Empty strings if file missing."""
    fp = PERJOB_DIR / f"{jid}.json"
    if not fp.exists():
        return "", ""
    try:
        d = json.loads(fp.read_text())
    except Exception:
        return "", ""
    return render_with_paragraphs(d.get("description")), (d.get("url") or "")


# ─── Per-record runner ──────────────────────────────────────────────────

def _run_one(
    client: OllamaClient,
    jid: int,
    text: str,
    lang: str,
    url: str,
) -> dict:
    result = client.classify(text, lang, url)
    return {
        "model": client.model,
        "case_id": jid,
        "primary_lang": lang,
        "url_host_class": classify_url_host(url),
        "latency_s": result.latency_s,
        "attempts": result.attempts,
        "error": result.error,
        "data": result.data,
    }


# ─── Scoring ────────────────────────────────────────────────────────────

AXES = ("apply_gate", "sponsorship", "relocation")


def _classify_outcome(label_val: Optional[str], got_val: Optional[str]) -> str:
    """Return one of: TP, FN, FP, VALUE_MISMATCH, TN."""
    label_pos = bool(label_val) and label_val != "none_stated"
    got_pos = bool(got_val) and got_val != "none_stated"

    if label_pos and got_pos:
        return "TP" if label_val == got_val else "VALUE_MISMATCH"
    if label_pos and not got_pos:
        return "FN"
    if not label_pos and got_pos:
        return "FP"
    return "TN"


def _score(rows: list[dict], labels: dict[int, dict]) -> dict:
    by_model: dict[str, list[dict]] = {}
    for r in rows:
        by_model.setdefault(r["model"], []).append(r)

    report: dict = {}
    for model, model_rows in by_model.items():
        tally = {ax: {"TP": 0, "FN": 0, "FP": 0, "TN": 0} for ax in AXES}
        cases_detail = []
        latencies = []
        json_failures = 0

        for r in model_rows:
            jid = r["case_id"]
            label_row = labels.get(jid, {})
            case_d = {"id": jid, "axes": {}}

            if r["data"] is None:
                # Full-row failure — count axes accordingly (labelled-positive
                # becomes FN, labelled-silent becomes TN).
                for ax in AXES:
                    label_val = label_row.get(ax, "none_stated")
                    kind = _classify_outcome(label_val, None)
                    # _classify_outcome maps None → not got_pos
                    # so it'll return TN or FN. VALUE_MISMATCH is impossible.
                    if kind == "VALUE_MISMATCH":
                        kind = "FN"
                    tally[ax][kind] += 1
                    case_d["axes"][ax] = {"label": label_val, "got": None, "kind": kind}
                json_failures += 1
                cases_detail.append(case_d)
                continue

            latencies.append(r["latency_s"])
            for ax in AXES:
                label_val = label_row.get(ax, "none_stated")
                got_val = r["data"].get(ax, "none_stated")
                kind = _classify_outcome(label_val, got_val)
                # VALUE_MISMATCH is counted as FP in the headline metric
                # (the model fired on the axis but committed to the wrong value).
                if kind == "VALUE_MISMATCH":
                    tally[ax]["FP"] += 1
                else:
                    tally[ax][kind] += 1
                case_d["axes"][ax] = {"label": label_val, "got": got_val, "kind": kind}
            cases_detail.append(case_d)

        report[model] = {
            "tally": tally,
            "cases_detail": cases_detail,
            "latency_mean": sum(latencies) / len(latencies) if latencies else None,
            "latency_max": max(latencies) if latencies else None,
            "json_failures": json_failures,
        }
    return report


# ─── Report rendering ───────────────────────────────────────────────────

def _format_pr(t: dict) -> str:
    p_denom = t["TP"] + t["FP"]
    r_denom = t["TP"] + t["FN"]
    p = f"{t['TP']}/{p_denom}={100*t['TP']/p_denom:.0f}%" if p_denom else "—"
    r = f"{t['TP']}/{r_denom}={100*t['TP']/r_denom:.0f}%" if r_denom else "—"
    return f"P={p}, R={r}"


def _kinds_summary(case: dict) -> str:
    """Render the per-axis disagreement summary for one case as a short string."""
    nontn = []
    for ax in AXES:
        kind = case["axes"][ax]["kind"]
        if kind != "TN":
            short = {"apply_gate": "ag", "sponsorship": "sp", "relocation": "re"}[ax]
            nontn.append(f"{short}={kind}")
    return ", ".join(nontn) if nontn else "all TN"


def _write_report(report: dict, models: list[str]) -> None:
    OUT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    lines.append("# Phase 9 LLM bake-off")
    lines.append("")
    lines.append(
        f"Issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57) "
        f"increment 3 — comparing {len(models)} candidate LLM fallback models "
        f"against {len(BAKEOFF_CASES)} hand-picked cases from "
        f"`pipeline/data/phase9/sample_labelled_final.jsonl`."
    )
    lines.append("")
    lines.append(
        "Auto-generated by `pipeline/phase9_bakeoff.py`. Regenerable with "
        "`python3 pipeline/phase9_bakeoff.py --clean`."
    )
    lines.append("")

    # ─── Cases ─────
    lines.append("## The 12 cases")
    lines.append("")
    lines.append(
        "Hand-picked to probe specific failure modes (multi-axis, conditional "
        "language, non-English, rubric-gap citizenship cases, modal-silent for "
        "false-positive testing). See `phase9_bakeoff.py` for the rationale "
        "block alongside each case."
    )
    lines.append("")
    lines.append("| # | id | Org | Lang | Probes |")
    lines.append("|---|---|---|---|---|")
    for i, (cid, org, lang, desc) in enumerate(BAKEOFF_CASES, 1):
        lines.append(f"| {i} | `{cid}` | {org} | {lang} | {desc} |")
    lines.append("")

    # ─── Summary ─────
    lines.append("## Summary table")
    lines.append("")
    lines.append(
        "Per-axis precision (P) and recall (R) computed against "
        "`sample_labelled_final.jsonl`'s ground-truth values. "
        "Value-mismatches (right axis triggered, wrong enum value) "
        "count as FP in the precision figure — the model committed to a "
        "claim, just the wrong one."
    )
    lines.append("")
    lines.append("| Model | apply_gate | sponsorship | relocation | mean latency | max latency | JSON failures |")
    lines.append("|---|---|---|---|---|---|---|")
    for m in models:
        r = report.get(m)
        if not r:
            lines.append(f"| `{m}` | (no data) | — | — | — | — | — |")
            continue
        t = r["tally"]
        mean_lat = f"{r['latency_mean']:.1f}s" if r["latency_mean"] is not None else "—"
        max_lat = f"{r['latency_max']:.1f}s" if r["latency_max"] is not None else "—"
        lines.append(
            f"| `{m}` | {_format_pr(t['apply_gate'])} | "
            f"{_format_pr(t['sponsorship'])} | {_format_pr(t['relocation'])} | "
            f"{mean_lat} | {max_lat} | {r['json_failures']} |"
        )
    lines.append("")

    # ─── Per-case agreement grid ─────
    lines.append("## Per-case agreement grid")
    lines.append("")
    lines.append(
        "Each cell summarises which axes disagreed with the label for that "
        "(case, model). `all TN` means the model correctly stayed silent on "
        "all three axes. Codes: ag=apply_gate, sp=sponsorship, re=relocation. "
        "Outcomes: TP=correct positive, FN=missed positive, FP=false positive "
        "(over-claim on silent JD), VALUE_MISMATCH=right axis, wrong enum value."
    )
    lines.append("")
    header = "| # | id | Org | Lang | " + " | ".join(f"`{m}`" for m in models) + " |"
    sep = "|---|---|---|---|" + "|".join(["---"] * len(models)) + "|"
    lines.append(header)
    lines.append(sep)
    for i, (cid, org, lang, _desc) in enumerate(BAKEOFF_CASES, 1):
        cells = [str(i), f"`{cid}`", org, lang]
        for m in models:
            r = report.get(m, {})
            case = next((c for c in r.get("cases_detail", []) if c["id"] == cid), None)
            if case is None:
                cells.append("(no data)")
            else:
                cells.append(_kinds_summary(case))
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")

    # ─── Per-model disagreement details ─────
    lines.append("## Per-model disagreement details")
    lines.append("")
    for m in models:
        r = report.get(m)
        lines.append(f"### `{m}`")
        lines.append("")
        if not r:
            lines.append("(no data)")
            lines.append("")
            continue
        disagreements = []
        for case in r["cases_detail"]:
            for ax in AXES:
                a = case["axes"][ax]
                if a["kind"] in ("FN", "FP", "VALUE_MISMATCH"):
                    disagreements.append(
                        {"id": case["id"], "axis": ax, "label": a["label"], "got": a["got"], "kind": a["kind"]}
                    )
        if not disagreements:
            lines.append("Perfect score — every case agreed with the label on every axis.")
            lines.append("")
            continue
        for d in disagreements:
            lines.append(
                f"- `id={d['id']}` **{d['axis']}**: label=`{d['label']}`, "
                f"got=`{d['got']}` → **{d['kind']}**"
            )
        lines.append("")

    OUT_REPORT.write_text("\n".join(lines))


# ─── Main ────────────────────────────────────────────────────────────────

def main() -> None:
    ap = argparse.ArgumentParser(description="Phase 9 LLM bake-off across Ollama Cloud models.")
    ap.add_argument(
        "--models",
        default=DEFAULT_MODELS,
        help=f"CSV list of Ollama Cloud model names. Default: {DEFAULT_MODELS}",
    )
    ap.add_argument(
        "--clean",
        action="store_true",
        help=f"Delete {OUT_JSONL} before running (fresh run vs resume).",
    )
    args = ap.parse_args()

    if args.clean and OUT_JSONL.exists():
        print(f"Removing existing {OUT_JSONL}")
        OUT_JSONL.unlink()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    print(f"Bake-off: {len(models)} models × {len(BAKEOFF_CASES)} cases = "
          f"{len(models) * len(BAKEOFF_CASES)} calls")
    print(f"Models: {models}")
    print(f"Cases: {[c[0] for c in BAKEOFF_CASES]}")

    labels = _load_labels()
    completed = _load_completed_runs()
    print(f"Already completed (resume): {len(completed)}")

    # Pre-render once per case.
    rendered: dict[int, tuple[str, str, str]] = {}
    for cid, _org, lang, _desc in BAKEOFF_CASES:
        text, url = _render_record(cid)
        if not text:
            sys.stderr.write(f"WARNING: per_job/{cid}.json missing or empty\n")
        rendered[cid] = (text, lang, url)

    for model in models:
        print(f"\n── Model: {model} ──")
        try:
            client = OllamaClient(model=model)
        except Exception as exc:
            sys.stderr.write(f"Could not construct client for {model}: {exc}\n")
            continue

        for cid, org, lang_hint, _desc in BAKEOFF_CASES:
            key = (model, cid)
            if key in completed:
                print(f"  id={cid} ({org}, {lang_hint}) [skip — already in JSONL]")
                continue
            text, lang, url = rendered[cid]
            print(f"  id={cid} ({org}, {lang_hint}, {len(text):,} chars) ...",
                  end="", flush=True)
            try:
                row = _run_one(client, cid, text, lang, url)
            except Exception as exc:
                # OllamaClient raises on FATAL (401/403/404). Stop this model
                # but continue with others.
                sys.stderr.write(f"\n  FATAL — stopping this model: {exc}\n")
                break
            _append_result(row)
            if row["data"] is None:
                print(f" FAILED ({row['latency_s']:.1f}s) error={row.get('error')}")
            else:
                d = row["data"]
                print(
                    f" OK{row['latency_s']:.1f}s "
                    f"ag={d['apply_gate']} sp={d['sponsorship']} re={d['relocation']}"
                )

    # Re-load all results (pre-existing + just-added) and score.
    if not OUT_JSONL.exists():
        sys.stderr.write("No results produced; nothing to score.\n")
        return
    with OUT_JSONL.open() as f:
        rows = [json.loads(line) for line in f]
    report = _score(rows, labels)
    _write_report(report, models)
    print(f"\nOKReport written to {OUT_REPORT}")
    print(f"  Raw results in {OUT_JSONL}")


if __name__ == "__main__":
    main()
