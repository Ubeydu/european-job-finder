"""Phase 3 role-classifier re-bake on the EXISTING 50-case acceptance set (#135 Slot 1).

Re-runs the **frozen A2 `title_only` prompt** over the SAME 50 titles already drawn
in `acceptance_50/sample.jsonl`, with a parameterized model (default the local
`gemma4:12b-it-qat`), and writes a model-specific results file so the
`llama3.1:8b` baseline (`results.jsonl`, ~26% leaf) is preserved.

Why a dedicated script instead of re-running `role_phase3_acceptance_50.py`:
  - That runner RE-DRAWS the sample from `heuristic_classifications.jsonl`, which
    the #134 recrawl regenerated — it would pick different 50 ids than the
    hand-labelled ones.
  - It also REWRITES `worksheet.md`, blanking the hand-labels.
  Reading the existing `sample.jsonl` avoids both. The prompt + parser are imported
  verbatim from `role_phase3_signal_compare` — calibration provenance untouched, so
  this is an honest model swap, not a re-tune (design-principles §15).

The `title_only` condition needs only `stripped_title` (present in sample.jsonl), so
no per-job descriptions are read — the #134 tombstoning of some ids is irrelevant.

think=False by default: Gemma 4 is a reasoning model; with reasoning ON its
chain-of-thought can blow the `num_predict=200` budget and truncate the JSON answer
(a measurement artifact, not a real miss). think=False makes it answer directly —
the production-realistic config, mirroring the Slot-2 Phase-9 decision. Pass --think
to compare.

Then score against the existing hand-labels:
    python3 pipeline/role_phase3_acceptance_score.py \
        --results pipeline/data/role_phase3/acceptance_50/results_gemma4_12b_it_qat.jsonl \
        --report docs/investigation/role_phase3_acceptance_50_gemma4_12b_it_qat.md

CLI:
    python3 pipeline/role_phase3_rebake.py                    # gemma4:12b-it-qat, think=False
    python3 pipeline/role_phase3_rebake.py --model llama3.1:8b  # reproduce the baseline
    python3 pipeline/role_phase3_rebake.py --think             # Gemma with reasoning ON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

PIPELINE_DIR = Path(__file__).parent
ACC_DIR = PIPELINE_DIR / "data" / "role_phase3" / "acceptance_50"
SAMPLE = ACC_DIR / "sample.jsonl"

sys.path.insert(0, str(PIPELINE_DIR))
# Frozen prompt + parser — identical to the original acceptance run (no re-tune).
from role_phase3_signal_compare import (  # noqa: E402
    PROMPT_TEMPLATE,
    TAXONOMY_BLOCK,
    _parse_response,
)

OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "gemma4:12b-it-qat"
SEED = 20260504           # match the acceptance runner's seed
NUM_PREDICT = 200         # match the original run
NUM_CTX = 8192            # match the original run (title_only prompt is small)
TIMEOUT_S = 300


def _slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def _classify(prompt: str, model: str, think: bool | None, retries: int = 2) -> str:
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": NUM_PREDICT,
            "num_ctx": NUM_CTX,
            "seed": SEED,
        },
    }
    if think is not None:
        payload["think"] = think  # /api/generate accepts top-level think (Ollama 0.30+)
    body = json.dumps(payload).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                OLLAMA_URL, data=body, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read())
            return (data.get("response") or "").strip()
        except Exception as e:  # noqa: BLE001
            last_err = e
            if attempt < retries:
                time.sleep(2 ** attempt)
    return f"ERROR: {type(last_err).__name__}"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Re-bake the existing 50-case role acceptance set with a chosen model (#135 Slot 1)."
    )
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model. Default: {DEFAULT_MODEL}")
    ap.add_argument(
        "--think",
        action="store_true",
        help="Enable the reasoning trace. Default OFF (production-realistic; avoids "
        "num_predict truncation on reasoning models).",
    )
    ap.add_argument("--out", default=None, help="Output JSONL. Default: acceptance_50/results_<model-slug>.jsonl")
    args = ap.parse_args()

    if not SAMPLE.exists():
        sys.stderr.write(f"ERROR: acceptance sample not found: {SAMPLE}\n")
        sys.exit(1)

    out = Path(args.out) if args.out else ACC_DIR / f"results_{_slug(args.model)}.jsonl"
    think = args.think  # store_true → already a bool

    sample = [json.loads(l) for l in SAMPLE.read_text().splitlines() if l.strip()]
    print(f"Sample : {SAMPLE}  ({len(sample)} titles)")
    print(f"Model  : {args.model} @ {OLLAMA_URL}  (think={think})")
    print(f"Output : {out}")
    print(f"Running {len(sample)} title_only classifications (frozen A2 prompt)…")

    results = []
    t_all = time.perf_counter()
    for i, e in enumerate(sample, 1):
        prompt = PROMPT_TEMPLATE.format(
            taxonomy=TAXONOMY_BLOCK, title=e["stripped_title"], context_block=""
        )
        t0 = time.perf_counter()
        raw = _classify(prompt, args.model, think)
        dt = time.perf_counter() - t0
        cat, name, _ = _parse_response(raw)
        results.append({
            "id": e["id"],
            "title": e["title"],
            "stripped_title": e["stripped_title"],
            "primary_lang": e.get("primary_lang"),
            "seniority": e.get("seniority"),
            "category": cat,
            "leaf_name": name,
            "raw_response": raw,
            "wall_seconds": dt,
        })
        if i % 10 == 0:
            print(f"  [{i}/{len(sample)}] last={cat!r} ({name!r}) wall={dt:.1f}s")

    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n")
    print(f"\nWrote {out}  ({time.perf_counter() - t_all:.0f}s total)")
    print(
        "Next — score against the existing hand-labels:\n"
        f"  python3 pipeline/role_phase3_acceptance_score.py --results {out} "
        f"--report docs/investigation/role_phase3_acceptance_50_{_slug(args.model)}.md"
    )


if __name__ == "__main__":
    main()
