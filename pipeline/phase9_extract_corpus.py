"""Phase 9 full-corpus extractor — keyword pass + LLM fallback.

Issue [#57](https://github.com/Ubeydu/imaginejobs/issues/57) increment 4. Walks
every Tier-4 record in the corpus, applies the keyword extractor first
(`phase9_extract.extract`), falls back to the LLM (`phase9_extract_llm`) for
records the keyword pass didn't classify, and writes one row per successful
classification to `pipeline/data/phase9/per_record_phase9.jsonl`.

Decision tree per record (mirrors phase9_recon.md §7):

  1. Lang_phase1 flagged polluted=True → write polluted-disposition row
     (all three axes = none_stated, uncertainty_flags = ['polluted_text_cookie']).
     No LLM call.
  2. Description renders to <100 chars → write empty-disposition row
     (all three axes = none_stated, uncertainty_flags = ['empty_description']).
     No LLM call.
  3. Keyword pass fires on at least one axis → use keyword result. Other axes
     default to none_stated. No LLM call. This is the "LLM fallback on the
     residue" interpretation per the recon §7.
  4. Keyword pass fires on no axes → call LLM. Use LLM's result. If LLM
     succeeds, write the row. If LLM fails (transient retry exhaustion, parse
     failure, quota gate), do NOT write a row — the resume mechanism picks
     this id up next invocation.

The append-mode + resume-by-id design (mirrors `tech_phase4_extract_corpus.py`)
makes the long-running job survivable: Ctrl-C / lid-close / quota-hit /
network blip all just mean "stop where you are; restart later and continue."

Schema of each output row:

    {
      "id": <int>,
      "primary_lang": <str | null>,
      "url_host_class": <str>,                # workday / named_ats / etc.
      "apply_gate": <str>,                    # always set (sentinel or LLM value)
      "sponsorship": <str>,                   # ditto
      "relocation": <str>,                    # ditto
      "phrasings": <list of {axis, value, text, lang, ...}>,
      "ats_gate_suspected": <bool>,
      "ats_gate_reason": <str | null>,
      "uncertainty_flags": <list of str>,
      "extractor_path": <"keyword" | "llm" | "polluted" | "empty">,
      "model": <str | null>,                  # only set for extractor_path="llm"
      "latency_s": <float | null>,            # only set for extractor_path="llm"
      "attempts": <int | null>,               # only set for extractor_path="llm"
    }

CLI:

    python3 pipeline/phase9_extract_corpus.py
        # Default (issue #146): the local, keyless model gemma4:12b-it-qat @
        # http://localhost:11434 — no OLLAMA_API_KEY needed, just a running
        # Ollama daemon with the model pulled. Add --no-think for the exact
        # #135-validated config. Processes every record in the lang_phase1
        # driver file; resumes from existing rows in per_record_phase9.jsonl.
        # bin/refresh.sh drives this path by default.

    python3 pipeline/phase9_extract_corpus.py --max-records 5
        # Sanity test: process only the first 5 unprocessed records, then exit.

    python3 pipeline/phase9_extract_corpus.py \\
        --host https://ollama.com --model gpt-oss:120b-cloud
        # CLOUD override (needs OLLAMA_API_KEY + Ollama Pro for a full run).
        # The original #57 bake-off winner; reasoning stays on (think unset).

    python3 pipeline/phase9_extract_corpus.py --skip-llm
        # Run keyword pass only; no LLM calls. Useful for measuring the
        # keyword-only baseline before incurring quota cost.

    python3 pipeline/phase9_extract_corpus.py --clean
        # Delete the existing output JSONL and start over. Destructive;
        # confirm before using.

Long-running pattern (matches the per-job crawler in CLAUDE.md):

    caffeinate -i python3 -u pipeline/phase9_extract_corpus.py \\
        2>&1 | tee -a pipeline/data/phase9/extract_corpus.log

This prevents your Mac from sleeping mid-run, makes Python output unbuffered
(so tee actually sees lines as they're emitted), and tees stdout+stderr to a
log so progress is preserved if the terminal closes.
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
LANG_JSONL = PIPELINE_DIR / "data" / "lang_phase1" / "per_record_lang.jsonl"
DEDUP_JSONL = PIPELINE_DIR / "data" / "phase5" / "per_record_dedup_final.jsonl"
OUT_JSONL = PIPELINE_DIR / "data" / "phase9" / "per_record_phase9.jsonl"

sys.path.insert(0, str(PIPELINE_DIR))
from phase9_extract import (  # noqa: E402
    APPLY_NONE, SPONS_NONE, RELOC_NONE,
    ATS_GATE_HOSTS, ATS_GATE_REASON,
    extract as keyword_extract,
)
from phase9_extract_llm import OllamaClient  # noqa: E402
from phase9_sample import render_with_paragraphs, classify_url_host  # noqa: E402


# Issue #146: the Phase 9 production default is now the local, keyless model
# validated in #135 — gemma4:12b-it-qat @ a localhost Ollama daemon, think=False,
# num_ctx=16384, timeout=300. These mirror phase9_eval_model.py's defaults so the
# corpus runner and the eval driver agree. Cloud (gpt-oss:120b-cloud @
# https://ollama.com, needs OLLAMA_API_KEY + Ollama Pro for a full run) is now an
# explicit override, not the default. bin/refresh.sh drives the local path by
# default and only goes cloud when PHASE9_CLOUD_MODEL + a key are configured.
DEFAULT_MODEL = "gemma4:12b-it-qat"
DEFAULT_HOST = "http://localhost:11434"
DEFAULT_NUM_CTX = 16384
DEFAULT_TIMEOUT_S = 300.0
PROGRESS_EVERY = 50  # print summary every N records


# ─── Output JSONL helpers ───────────────────────────────────────────────

def _load_completed_ids() -> set[int]:
    """Read existing output JSONL; return set of ids already written."""
    if not OUT_JSONL.exists():
        return set()
    done: set[int] = set()
    with OUT_JSONL.open() as f:
        for line in f:
            try:
                done.add(int(json.loads(line)["id"]))
            except Exception:
                continue
    return done


def _load_canonical_ids() -> set[int]:
    """Read Phase 5 dedup JSONL; return ids of canonicals + singletons + skipped.

    Per findings.md §18: a record's `dedup_canonical_id IS NULL` iff it is a
    canonical, singleton, or skipped (polluted/empty) record. Cluster members
    have a non-null `dedup_canonical_id` pointing at their cluster's canonical.

    Phase 9 only LLMs the canonicals + singletons + skipped (~13,158 records).
    Cluster members (~9,345 records) inherit their canonical's Phase 9 values
    at import time per a join on `dedup_canonical_id`. Justification: per
    Phase 5, cluster members share >=85% Jaccard similarity with their
    canonical; the description-derived signals (sponsorship language,
    relocation language, residency claims) are HR-template-level and
    essentially identical across cluster members. Issue #57 increment 4 picked
    this design to fit the corpus run inside Ollama Cloud's free/Pro tier
    weekly quotas.
    """
    if not DEDUP_JSONL.exists():
        sys.stderr.write(
            f"ERROR: Phase 5 dedup file not found: {DEDUP_JSONL}\n"
            f"Run pipeline/dedup_phase5_*.py first (see bin/refresh.sh).\n"
        )
        sys.exit(1)

    ids: set[int] = set()
    with DEDUP_JSONL.open() as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("dedup_canonical_id") is None:
                    ids.add(int(r["id"]))
            except Exception:
                continue
    return ids


def _append_row(row: dict) -> None:
    """Caller must have ensured OUT_JSONL.parent exists (done once at startup)."""
    with OUT_JSONL.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ─── Per-job HTML rendering ─────────────────────────────────────────────

def _render_perjob(jid: int) -> tuple[str, str]:
    """Return (rendered_description_text, apply_url). Empty strings if missing."""
    fp = PERJOB_DIR / f"{jid}.json"
    if not fp.exists():
        return "", ""
    try:
        d = json.loads(fp.read_text())
    except Exception:
        return "", ""
    if not isinstance(d, dict):
        return "", ""
    return render_with_paragraphs(d.get("description")), (d.get("url") or "")


# ─── Per-record orchestrator ────────────────────────────────────────────

AXES = ("apply_gate", "sponsorship", "relocation")


def _process_one(
    jid: int,
    primary_lang: Optional[str],
    polluted: bool,
    llm_client: Optional[OllamaClient],
) -> Optional[dict]:
    """Run the keyword+LLM pipeline on one record.

    Returns the row dict to be appended, or None if the LLM step deferred
    and the caller should skip writing (resume picks it up next time).
    """
    text, url = _render_perjob(jid)
    url_host_class = classify_url_host(url)

    base = {
        "id": jid,
        "primary_lang": primary_lang,
        "url_host_class": url_host_class,
        "model": None,
        "latency_s": None,
        "attempts": None,
    }

    # Step 1 — polluted disposition (the Phase 1 polluted flag is set on
    # records over the 30k-char artifact threshold, per findings.md §11).
    if polluted:
        ats_suspected = url_host_class in ATS_GATE_HOSTS
        base.update({
            "apply_gate": APPLY_NONE,
            "sponsorship": SPONS_NONE,
            "relocation": RELOC_NONE,
            "phrasings": [],
            "ats_gate_suspected": ats_suspected,
            "ats_gate_reason": ATS_GATE_REASON if ats_suspected else None,
            "uncertainty_flags": ["polluted_text_cookie"],
            "extractor_path": "polluted",
        })
        return base

    # Step 2 — keyword pass. Handles empty/short text internally (sets all
    # three axes to none_stated + adds empty_description flag).
    kw = keyword_extract(text, primary_lang, url)

    # Distinguish "empty disposition" (kw set all axes to none_stated +
    # empty_description flag) from "real keyword pass fired".
    if "empty_description" in kw.get("uncertainty_flags", []):
        base.update({
            **{k: kw[k] for k in (
                "apply_gate", "sponsorship", "relocation",
                "phrasings", "ats_gate_suspected", "ats_gate_reason",
                "uncertainty_flags",
            )},
            "extractor_path": "empty",
        })
        return base

    # Step 3 — keyword pass fired on at least one axis → use it.
    if any(kw[ax] is not None for ax in AXES):
        # Fill un-fired axes with the rubric's default (none_stated).
        for ax in AXES:
            if kw[ax] is None:
                kw[ax] = "none_stated"
        base.update({
            **{k: kw[k] for k in (
                "apply_gate", "sponsorship", "relocation",
                "phrasings", "ats_gate_suspected", "ats_gate_reason",
                "uncertainty_flags",
            )},
            "extractor_path": "keyword",
        })
        return base

    # Step 4 — keyword pass fired on nothing → LLM fallback.
    if llm_client is None:
        # --skip-llm mode: write a row with everything as none_stated +
        # a flag noting the LLM was skipped. This lets the user measure
        # the keyword-only baseline without burning LLM quota.
        base.update({
            "apply_gate": APPLY_NONE,
            "sponsorship": SPONS_NONE,
            "relocation": RELOC_NONE,
            "phrasings": [],
            "ats_gate_suspected": kw["ats_gate_suspected"],
            "ats_gate_reason": kw["ats_gate_reason"],
            "uncertainty_flags": ["llm_skipped"],
            "extractor_path": "keyword",
        })
        return base

    result = llm_client.classify(text, primary_lang, url)
    if result.data is None:
        # Deferred — return None so caller skips writing. The resume
        # mechanism will retry this id on the next invocation.
        # The error message (which contains the raw output for parse
        # failures) is printed by the caller for diagnostic purposes.
        return None

    base.update({
        **{k: result.data[k] for k in (
            "apply_gate", "sponsorship", "relocation",
            "phrasings", "ats_gate_suspected", "ats_gate_reason",
            "uncertainty_flags",
        )},
        "extractor_path": "llm",
        "model": result.model,
        "latency_s": round(result.latency_s, 2),
        "attempts": result.attempts,
    })
    return base


# ─── Main loop ──────────────────────────────────────────────────────────

def _summary(stats: dict, started_at: float) -> str:
    elapsed = time.monotonic() - started_at
    n = stats["processed"]
    rate = n / elapsed if elapsed > 0 else 0.0
    return (
        f"processed={n} | kw={stats['keyword']} llm={stats['llm']} "
        f"polluted={stats['polluted']} empty={stats['empty']} "
        f"deferred={stats['deferred']} missing_perjob={stats['missing_perjob']} | "
        f"elapsed={elapsed:.0f}s ({rate:.2f} rec/s)"
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Phase 9 full-corpus extractor (keyword + LLM hybrid)."
    )
    ap.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Ollama model name for the LLM fallback. Default: {DEFAULT_MODEL} "
        "(local, keyless — issue #146). For the cloud path pass "
        "--host https://ollama.com --model gpt-oss:120b-cloud (needs OLLAMA_API_KEY).",
    )
    ap.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Ollama host. Default: {DEFAULT_HOST} (the keyless LOCAL daemon — "
        "issue #146). Pass --host https://ollama.com for Ollama Cloud "
        "(needs OLLAMA_API_KEY).",
    )
    ap.add_argument(
        "--num-ctx",
        type=int,
        default=DEFAULT_NUM_CTX,
        help=f"Context window for each LLM call. Default: {DEFAULT_NUM_CTX}.",
    )
    ap.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_S,
        help=f"Per-call read timeout in seconds. Default: {DEFAULT_TIMEOUT_S} "
        "(generous for a local model's slow first call). Lower it for cloud if you like.",
    )
    ap.add_argument(
        "--think",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Reasoning trace knob. --no-think suppresses it (the #135-validated "
        "local Gemma config — faster, no accuracy cost); --think forces it on. "
        "Default (unset) leaves the model's own behavior, so the cloud gpt-oss "
        "path stays byte-for-byte unchanged.",
    )
    ap.add_argument(
        "--max-records",
        type=int,
        default=0,
        help="Process only N records (after resume-skip), then exit. 0 = all. "
        "Use --max-records 5 for a sanity-test before the full run.",
    )
    ap.add_argument(
        "--skip-llm",
        action="store_true",
        help="Run keyword pass only; never call LLM. Records that would fall "
        "to LLM get extractor_path=keyword + uncertainty_flag=llm_skipped.",
    )
    ap.add_argument(
        "--clean",
        action="store_true",
        help=f"DESTRUCTIVE — delete {OUT_JSONL} before running.",
    )
    args = ap.parse_args()

    if args.clean and OUT_JSONL.exists():
        print(f"--clean: removing {OUT_JSONL}")
        OUT_JSONL.unlink()

    # One-shot mkdir at startup so _append_row doesn't pay the syscall
    # on every record write in the multi-hour main loop.
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)

    if not LANG_JSONL.exists():
        sys.stderr.write(
            f"ERROR: lang_phase1 driver file not found: {LANG_JSONL}\n"
            f"Run pipeline/lang_phase1_scan.py first.\n"
        )
        sys.exit(1)

    completed = _load_completed_ids()
    eligible = _load_canonical_ids()
    print(f"Driver: {LANG_JSONL}")
    print(f"Dedup filter: {DEDUP_JSONL}")
    print(f"Output: {OUT_JSONL}")
    print(f"Eligible (canonicals + singletons + skipped): {len(eligible):,}")
    print(f"Already completed (resume): {len(completed):,}")
    print(f"Model: {args.model}{' (LLM SKIPPED)' if args.skip_llm else ''}")
    if not args.skip_llm:
        print(
            f"Host: {args.host}  "
            f"(num_ctx={args.num_ctx}, timeout={args.timeout}s, think={args.think})"
        )
    if args.max_records > 0:
        print(f"Max records this run: {args.max_records}")

    # Construct LLM client unless --skip-llm. Fails fast on missing API key.
    llm_client: Optional[OllamaClient] = None
    if not args.skip_llm:
        try:
            llm_client = OllamaClient(
                model=args.model,
                host=args.host,
                num_ctx=args.num_ctx,
                timeout_s=args.timeout,
                think=args.think,
            )
        except SystemExit:
            # OllamaClient already printed the actionable error.
            raise

    started_at = time.monotonic()
    stats = {
        "processed": 0,
        "keyword": 0,
        "llm": 0,
        "polluted": 0,
        "empty": 0,
        "deferred": 0,
        "missing_perjob": 0,
    }
    new_this_run = 0

    with LANG_JSONL.open() as f:
        for line_no, line in enumerate(f, 1):
            try:
                rec = json.loads(line)
            except Exception:
                continue
            jid = int(rec.get("id", 0))
            if not jid:
                continue
            if jid in completed:
                continue
            if jid not in eligible:
                # Cluster member — its values come from the canonical at
                # import time. No LLM call needed here.
                continue

            primary_lang = rec.get("primary_lang")
            polluted = bool(rec.get("polluted", False))

            # Check per_job JSON exists before doing any work.
            if not (PERJOB_DIR / f"{jid}.json").exists():
                stats["missing_perjob"] += 1
                continue

            try:
                row = _process_one(jid, primary_lang, polluted, llm_client)
            except KeyboardInterrupt:
                print(f"\n^C received — partial progress preserved in {OUT_JSONL}")
                print(_summary(stats, started_at))
                sys.exit(130)

            stats["processed"] += 1

            if row is None:
                # LLM deferred. No row written.
                stats["deferred"] += 1
            else:
                _append_row(row)
                path = row["extractor_path"]
                stats[path] = stats.get(path, 0) + 1
                new_this_run += 1

            if stats["processed"] % PROGRESS_EVERY == 0:
                print(f"  [{line_no:,}] {_summary(stats, started_at)}")

            if args.max_records and new_this_run >= args.max_records:
                print(f"\nReached --max-records {args.max_records}; stopping.")
                break

    print(f"\nDone. {_summary(stats, started_at)}")
    print(f"Output: {OUT_JSONL}")


if __name__ == "__main__":
    main()
