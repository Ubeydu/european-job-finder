"""Phase 4 increment 5d — full-corpus tech-stack extraction.

Applies `tech_extract.extract()` to every record in the Tier-4 corpus that has
a usable per-job description. Writes one JSON object per line:

    {
      "id": <int>,
      "primary_lang": <str>,
      "polluted": <bool>,
      "required":     [{name, category, modality}, ...],   # required_high + required_medium
      "nice_to_have": [{name, category, modality}, ...],
      "mentioned":    [{name, category, modality}, ...]
    }

Filters applied:
  - record exists in lang_phase1 (per-job description available)
  - polluted == false (per findings.md §11; polluted records flagged but not extracted)
  - description rendered text is non-empty

Reads:
  - pipeline/data/lang_phase1/per_record_lang.jsonl (record metadata)
  - research/filtered_crawl/per_job/<id>.json       (per-job HTML)

Writes:
  - pipeline/data/tech_phase4/per_record_tech.jsonl  (gitignored, ~22.5k records)

Resumable: append-only JSONL, skips already-processed ids on restart.

Run from pipeline/ with venv active:

    python tech_phase4_extract_corpus.py

Estimated wall-clock: ~2-5 min on M2 Pro for ~22,500 records (extraction is
pure Python regex, no external compute).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from lang_detect import render_text
import tech_extract


ROOT = Path(__file__).parent.parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "per_record_tech.jsonl"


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
    if not LANG_JSONL.exists():
        print(f"ERROR: {LANG_JSONL} not found", file=sys.stderr)
        sys.exit(1)

    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)

    # Load lang_phase1 metadata in memory (~22.5k records)
    lang_records: list[dict] = []
    with LANG_JSONL.open() as f:
        for line in f:
            lang_records.append(json.loads(line))
    print(f"[load] lang_phase1 records: {len(lang_records):,}")

    processed = _load_processed_ids(OUT_JSONL)
    if processed:
        print(f"[resume] already processed: {len(processed):,}")
    todo = [r for r in lang_records if r["id"] not in processed]
    print(f"[todo] to process: {len(todo):,}")

    t_start = time.time()
    n_extracted = 0
    n_polluted = 0
    n_empty = 0
    n_no_perjob = 0

    with OUT_JSONL.open("a") as out:
        for i, lang_rec in enumerate(todo, start=1):
            jid = lang_rec["id"]
            primary_lang = lang_rec.get("primary_lang") or "en"
            polluted = bool(lang_rec.get("polluted"))

            # Polluted records: flag but don't extract (text is corrupted)
            if polluted:
                row = {
                    "id": jid,
                    "primary_lang": primary_lang,
                    "polluted": True,
                    "required": [],
                    "nice_to_have": [],
                    "mentioned": [],
                }
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                n_polluted += 1
                continue

            # Load per-job HTML, render text
            path = PERJOB_DIR / f"{jid}.json"
            if not path.exists():
                n_no_perjob += 1
                continue
            try:
                with path.open() as f:
                    pj = json.load(f)
            except (json.JSONDecodeError, OSError):
                n_no_perjob += 1
                continue
            if pj is None:
                n_no_perjob += 1
                continue

            desc_html = pj.get("description") or ""
            desc_text = render_text(desc_html)

            if not desc_text:
                # Empty description: write a flagged row so downstream knows
                row = {
                    "id": jid,
                    "primary_lang": primary_lang,
                    "polluted": False,
                    "description_empty": True,
                    "required": [],
                    "nice_to_have": [],
                    "mentioned": [],
                }
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                n_empty += 1
                continue

            # Extract (title enables the #119 companion-reconciliation title-bypass)
            result = tech_extract.extract(desc_text, primary_lang, title=pj.get("title") or "")
            row = {
                "id": jid,
                "primary_lang": primary_lang,
                "polluted": False,
                "required": result["required"],
                "nice_to_have": result["nice_to_have"],
                "mentioned": result["mentioned"],
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            n_extracted += 1

            if i % 2500 == 0 or i == len(todo):
                wall = time.time() - t_start
                rate = i / wall if wall > 0 else 0
                eta = (len(todo) - i) / rate if rate > 0 else 0
                print(
                    f"[{i:>6,}/{len(todo):,}] extracted={n_extracted:,} polluted={n_polluted} "
                    f"empty={n_empty} no_perjob={n_no_perjob} "
                    f"avg={wall/i*1000:.1f}ms/rec eta={eta/60:.1f}min"
                )

    elapsed = (time.time() - t_start) / 60
    print(f"\n=== Full-corpus run complete in {elapsed:.1f} min ===")
    print(f"Extracted:        {n_extracted:,}")
    print(f"Polluted (flagged): {n_polluted}")
    print(f"Empty descriptions: {n_empty}")
    print(f"No per-job HTML:    {n_no_perjob}")
    print(f"Output: {OUT_JSONL.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
