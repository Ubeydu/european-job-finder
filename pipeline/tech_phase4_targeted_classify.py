"""Phase 4a Path B step T2 — classify targeted candidates with Phase 3's LLM.

Reads pipeline/data/tech_phase4/targeted_candidates.jsonl (T1 output) and runs
each title through Phase 3's shipped LLM classifier (the A2 title_only prompt,
per findings.md §16). The goal is to confirm which keyword-filtered candidates
are actually tech roles before adding them to the Phase 4 discovery sample.

Why we reuse Phase 3's prompt + config verbatim (rather than building a new one):
  - Consistency: any role tags this script produces match what Phase 3's full
    LLM run would produce for the same titles.
  - Calibration is known: Phase 3's acceptance test landed at 44% top-level,
    which is the basis for the false-positive caveat we documented for Path B.
  - Reproducibility: same seed (20260503) → same outputs.

False positives are accepted by design and self-suppress in Phase 4 discovery
aggregation (non-tech records produce ~0 tech terms). See the report's
"Sampling design" section for the full caveat.

Resumable: appends to JSONL, skips already-processed IDs on restart.

Reads:
  - pipeline/data/tech_phase4/targeted_candidates.jsonl

Writes:
  - pipeline/data/tech_phase4/targeted_classifications.jsonl  (gitignored)

Run from pipeline/, with venv active and Ollama serving:

    python tech_phase4_targeted_classify.py

Estimated wall-clock: ~7-15 min for 333 candidates on M2 Pro (~1.3-2.5s/call
for title-only on llama3.1:8b).
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

# Reuse Phase 3's shipped prompt + Ollama helpers verbatim.
from role_phase3_signal_compare import (
    OLLAMA_MODEL,
    PROMPT_TEMPLATE,
    SEED,
    TAXONOMY_BLOCK,
    _ollama_classify,
    _parse_response,
)

ROOT = Path(__file__).parent.parent
CANDIDATES_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "targeted_candidates.jsonl"
OUT_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "targeted_classifications.jsonl"


def _build_prompt(title: str) -> str:
    """Phase 3 title_only prompt: empty context_block, taxonomy + worked examples."""
    return PROMPT_TEMPLATE.format(
        taxonomy=TAXONOMY_BLOCK,
        title=title,
        context_block="",
    )


def _load_processed_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    seen: set[int] = set()
    with path.open() as f:
        for line in f:
            try:
                seen.add(json.loads(line)["id"])
            except (json.JSONDecodeError, KeyError):
                continue
    return seen


def main() -> None:
    if not CANDIDATES_JSONL.exists():
        print(f"ERROR: candidates file not found: {CANDIDATES_JSONL}", file=sys.stderr)
        print("Run tech_phase4_targeted_inventory.py first.", file=sys.stderr)
        sys.exit(1)

    candidates: list[dict] = []
    with CANDIDATES_JSONL.open() as f:
        for line in f:
            candidates.append(json.loads(line))
    print(f"Loaded {len(candidates):,} candidates")
    print(f"Using Phase 3 prompt config: model={OLLAMA_MODEL}, seed={SEED}")

    processed = _load_processed_ids(OUT_JSONL)
    if processed:
        print(f"Resuming: {len(processed):,} candidates already classified; will skip.")
    todo = [c for c in candidates if c["id"] not in processed]
    print(f"To classify: {len(todo):,}")

    t_start = time.time()
    parse_ok = 0
    parse_fail = 0

    with OUT_JSONL.open("a") as out:
        for i, cand in enumerate(todo, start=1):
            prompt = _build_prompt(cand["title"])
            t0 = time.time()
            raw = _ollama_classify(prompt)
            elapsed = time.time() - t0
            cat_id, leaf_name, _ = _parse_response(raw)
            ok = cat_id is not None
            if ok:
                parse_ok += 1
            else:
                parse_fail += 1
            row = {
                "id": cand["id"],
                "title": cand["title"],
                "seniority": cand.get("seniority"),
                "primary_lang": cand.get("primary_lang"),
                "category_id": cat_id,
                "leaf_name": leaf_name,
                "raw_response": raw if not ok else None,
                "parse_ok": ok,
                "elapsed_s": round(elapsed, 2),
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            if i % 25 == 0 or i == len(todo):
                wall = time.time() - t_start
                rate = i / wall if wall > 0 else 0
                eta = (len(todo) - i) / rate if rate > 0 else 0
                print(
                    f"[{i:>3}/{len(todo)}] parse_ok={parse_ok} fail={parse_fail} "
                    f"avg={wall/i:.2f}s eta={eta/60:.1f}min"
                )

    print(f"\nClassification complete in {(time.time() - t_start)/60:.1f} min")
    print(f"Parse OK: {parse_ok} / {parse_ok + parse_fail}")

    # Summary: how many candidates landed in tech (top_level 1 or 2)?
    rows: list[dict] = []
    with OUT_JSONL.open() as f:
        for line in f:
            rows.append(json.loads(line))

    by_top_level: Counter = Counter()
    for r in rows:
        cat = r.get("category_id") or ""
        if cat == "OTHER":
            by_top_level["OTHER"] += 1
            continue
        # Parse "X.Y" → top_level X
        if "." in cat:
            try:
                tl = int(cat.split(".")[0])
                by_top_level[tl] += 1
            except ValueError:
                by_top_level["unparseable"] += 1
        else:
            by_top_level["unparseable"] += 1

    print("\n[summary] all classifications by top-level:")
    for tl, n in sorted(by_top_level.items(), key=lambda x: (isinstance(x[0], str), str(x[0]))):
        marker = " ← TECH" if tl in (1, 2) else ""
        print(f"  top_level={tl}: {n}{marker}")

    tech_count = by_top_level.get(1, 0) + by_top_level.get(2, 0)
    pct = 100 * tech_count / max(len(rows), 1)
    print(f"\n[summary] confirmed tech (top_level ∈ {{1,2}}): {tech_count} / {len(rows)} = {pct:.1f}%")

    # Tech-confirmed broken down by language
    tech_by_lang: Counter = Counter()
    for r in rows:
        cat = r.get("category_id") or ""
        if "." in cat:
            try:
                tl = int(cat.split(".")[0])
                if tl in (1, 2):
                    tech_by_lang[r.get("primary_lang") or "(null)"] += 1
            except ValueError:
                pass
    print("\n[summary] tech-confirmed by primary_lang:")
    for lang, n in tech_by_lang.most_common():
        print(f"  {lang}: {n}")

    # Tech-confirmed sample (first 15) for spot-check
    tech_rows = [r for r in rows if r.get("category_id", "").split(".")[0] in ("1", "2")]
    print("\n[spot check] first 15 tech-confirmed titles:")
    for r in tech_rows[:15]:
        print(f"  [{r.get('primary_lang','?')}/{r.get('seniority') or '(null)':<14}] [{r['category_id']}] {r['title']}")


if __name__ == "__main__":
    sys.exit(main())
