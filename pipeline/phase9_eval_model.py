"""Phase 9 model-evaluation driver — run the hybrid over the 231-row held-out set.

Issue [#135](https://github.com/Ubeydu/imaginejobs/issues/135). Runs the SAME
Phase 9 hybrid (keyword pass → LLM fallback) as the production corpus extractor
(`phase9_extract_corpus.py`), but tuned for *evaluation*, not production:

  - **Drives over the 231 labelled held-out IDs** (`sample_labelled_final.jsonl`),
    NOT the full corpus / canonical filter. The labelled set is the ground-truth
    yardstick, so we classify every one of the 231 regardless of dedup status.
  - **Writes to a SCRATCH JSONL** (`eval_<model-slug>.jsonl`), never the production
    `per_record_phase9.jsonl` (the preserved #123/#134 cloud asset). The eval must
    not touch production data.
  - **Defaults to a LOCAL model** (`gemma4:12b-it-qat` @ localhost) with the
    production-realistic config decided in the #135 groom: `think=False`,
    `num_ctx=16384` (matches the cloud baseline's context → no truncation
    confound), `timeout=300`.

The keyword/LLM decision tree is REUSED verbatim from `phase9_extract_corpus._process_one`
— only the driver set, model, and output path differ — so a Gemma row is built
exactly as a production row would be. Append-mode + resume-by-id: a long run
(~2–4 h at ~30–60 s/LLM-call × ~200 LLM-path records) survives Ctrl-C / lid-close.

Score the output against the gold labels with the existing validator:

    python3 pipeline/phase9_extract_validate.py \
        --extractor pipeline/data/phase9/eval_gemma4_12b_it_qat.jsonl \
        --report docs/investigation/phase9_eval_gemma4_12b.md

The cloud baseline is the validator run with default args (it reads the
production `per_record_phase9.jsonl`). Diff the two reports' per-axis recall +
per-path breakdown — that's the #135 Slot-2 verdict.

CLI:

    python3 pipeline/phase9_eval_model.py
        # gemma4:12b-it-qat @ localhost, think=False, num_ctx=16384, timeout=300
        # → pipeline/data/phase9/eval_gemma4_12b_it_qat.jsonl
    python3 pipeline/phase9_eval_model.py --max-records 5
        # sanity test: 5 unprocessed records then stop
    python3 pipeline/phase9_eval_model.py --clean
        # delete the scratch output and restart

Long-running pattern (mirrors the corpus crawler):

    caffeinate -i ./pipeline/venv/bin/python -u pipeline/phase9_eval_model.py \\
        2>&1 | tee -a pipeline/data/phase9/eval_run.log
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

PIPELINE_DIR = Path(__file__).parent
LABELS_JSONL = PIPELINE_DIR / "data" / "phase9" / "sample_labelled_final.jsonl"
LANG_JSONL = PIPELINE_DIR / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = PIPELINE_DIR / "data" / "phase9"

sys.path.insert(0, str(PIPELINE_DIR))
# Reuse the production decision tree verbatim — zero logic duplication.
from phase9_extract_corpus import _process_one, PERJOB_DIR, _summary  # noqa: E402
from phase9_extract_llm import OllamaClient  # noqa: E402

DEFAULT_MODEL = "gemma4:12b-it-qat"
DEFAULT_HOST = "http://localhost:11434"
DEFAULT_NUM_CTX = 16384       # match the cloud baseline's context (no truncation confound)
DEFAULT_TIMEOUT_S = 300.0     # generous; a slow first local call must not time out
PROGRESS_EVERY = 10


def _slug(model: str) -> str:
    """gemma4:12b-it-qat → gemma4_12b_it_qat (for the output filename)."""
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def _load_labelled_ids() -> list[int]:
    ids: list[int] = []
    with LABELS_JSONL.open() as f:
        for line in f:
            try:
                ids.append(int(json.loads(line)["id"]))
            except Exception:
                continue
    return ids


def _load_lang_index() -> dict[int, dict]:
    if not LANG_JSONL.exists():
        sys.stderr.write(f"ERROR: lang_phase1 driver file not found: {LANG_JSONL}\n")
        sys.exit(1)
    idx: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            try:
                r = json.loads(line)
                idx[int(r["id"])] = r
            except Exception:
                continue
    return idx


def _load_completed_ids(out_path: Path) -> set[int]:
    if not out_path.exists():
        return set()
    done: set[int] = set()
    with out_path.open() as f:
        for line in f:
            try:
                done.add(int(json.loads(line)["id"]))
            except Exception:
                continue
    return done


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Phase 9 model eval — run the hybrid over the 231-row held-out set into a scratch JSONL."
    )
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model. Default: {DEFAULT_MODEL}")
    ap.add_argument("--host", default=DEFAULT_HOST, help=f"Ollama host. Default: {DEFAULT_HOST} (local, keyless)")
    ap.add_argument("--num-ctx", type=int, default=DEFAULT_NUM_CTX, help=f"Context window. Default: {DEFAULT_NUM_CTX}")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S, help=f"Per-call read timeout (s). Default: {DEFAULT_TIMEOUT_S}")
    ap.add_argument(
        "--think",
        action="store_true",
        help="Enable the model's reasoning trace. Default OFF (think=False) — the "
        "production-realistic config; faster, no accuracy cost observed in the smoke.",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Output JSONL. Default: pipeline/data/phase9/eval_<model-slug>.jsonl",
    )
    ap.add_argument(
        "--max-records",
        type=int,
        default=0,
        help="Process only N unprocessed records (after resume-skip), then exit. 0 = all. "
        "Use --max-records 5 for a sanity test before the full run.",
    )
    ap.add_argument(
        "--clean",
        action="store_true",
        help="DESTRUCTIVE — delete the scratch output JSONL before running.",
    )
    args = ap.parse_args()

    out_path = Path(args.out) if args.out else OUT_DIR / f"eval_{_slug(args.model)}.jsonl"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.clean and out_path.exists():
        print(f"--clean: removing {out_path}")
        out_path.unlink()

    if not LABELS_JSONL.exists():
        sys.stderr.write(f"ERROR: labelled set not found: {LABELS_JSONL}\n")
        sys.exit(1)

    labelled_ids = _load_labelled_ids()
    lang_idx = _load_lang_index()
    completed = _load_completed_ids(out_path)
    think = args.think  # default False (store_true)

    print(f"Labelled set : {LABELS_JSONL}  ({len(labelled_ids)} ids)")
    print(f"Output       : {out_path}")
    print(f"Model        : {args.model} @ {args.host}")
    print(f"Config       : num_ctx={args.num_ctx}, timeout={args.timeout}s, think={think}")
    print(f"Resume       : {len(completed)} already done")
    if args.max_records:
        print(f"Max this run : {args.max_records}")

    # Fails fast on a bad host / missing cloud key (not applicable for localhost).
    llm_client = OllamaClient(
        model=args.model,
        host=args.host,
        num_ctx=args.num_ctx,
        timeout_s=args.timeout,
        think=think,
    )

    started = time.monotonic()
    stats = {
        "processed": 0, "keyword": 0, "llm": 0, "polluted": 0,
        "empty": 0, "deferred": 0, "missing_perjob": 0,
    }
    new_this_run = 0

    for jid in labelled_ids:
        if jid in completed:
            continue

        lang_rec = lang_idx.get(jid, {})
        primary_lang = lang_rec.get("primary_lang")
        polluted = bool(lang_rec.get("polluted", False))

        # All 231 labelled per-job JSONs are confirmed on disk; guard anyway.
        if not (PERJOB_DIR / f"{jid}.json").exists():
            stats["missing_perjob"] += 1
            continue

        try:
            row = _process_one(jid, primary_lang, polluted, llm_client)
        except KeyboardInterrupt:
            print(f"\n^C received — partial progress preserved in {out_path}")
            break

        stats["processed"] += 1
        if row is None:
            # LLM deferred (transient/parse failure). No row written; resume retries.
            stats["deferred"] += 1
        else:
            with out_path.open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            path = row["extractor_path"]
            stats[path] = stats.get(path, 0) + 1
            new_this_run += 1

        if stats["processed"] % PROGRESS_EVERY == 0:
            print(f"  [{stats['processed']}] {_summary(stats, started)}")

        if args.max_records and new_this_run >= args.max_records:
            print(f"\nReached --max-records {args.max_records}; stopping.")
            break

    print(f"\nDone. {_summary(stats, started)}")
    print(f"Output: {out_path}")
    print(
        "Next — score against the gold labels:\n"
        f"  python3 pipeline/phase9_extract_validate.py --extractor {out_path} "
        f"--report docs/investigation/phase9_eval_{_slug(args.model)}.md"
    )


if __name__ == "__main__":
    main()
