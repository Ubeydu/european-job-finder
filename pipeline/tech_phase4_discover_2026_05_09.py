"""Phase 4 vocabulary-drift discovery for the 2026-05-09 corpus refresh — #47 Task 1.

Runs the same Ollama `llama3.1:8b` extraction prompt as `tech_phase4_discover.py`
against the new-records sample built by `tech_phase4_sample_2026_05_09.py`.
Imports the prompt + extraction helpers from the v2 discovery module so the
calibrated few-shot template stays in one place.

The deliverable here is NOT another full vocabulary census — that already
exists at `pipeline/data/tech_phase4/vocabulary_aggregated.json` and was the
basis for the 389-entry `TECH_TERMS` list in `pipeline/tech_vocabulary.py`.
The deliverable is a **drift report**: a list of terms that surfaced in this
new-records run but are NOT already in `TECH_TERMS`. Anything on that list is
a candidate to promote into the vocabulary.

Reads:
  - pipeline/data/tech_phase4/sample_2026_05_09_new_records.jsonl
  - pipeline/tech_vocabulary.py  (TECH_TERMS — to compute the drift diff)

Writes:
  - pipeline/data/tech_phase4/extractions_2026_05_09.jsonl  (gitignored, append-only resumable)
  - pipeline/data/tech_phase4/vocabulary_aggregated_2026_05_09.json  (gitignored)
  - docs/investigation/tech_phase4_drift_2026_05_09.md  (drift report)

Run from pipeline/, with venv active and Ollama running:

    python tech_phase4_discover_2026_05_09.py
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from tech_phase4_discover import (
    DESCRIPTION_TRUNCATE_CHARS,
    OLLAMA_MODEL,
    PROMPT_TEMPLATE,
    SEED,
    _load_processed_ids,
    _normalize_name,
    _ollama_call,
    _parse_terms,
)
from tech_vocabulary import TECH_TERMS

ROOT = Path(__file__).parent.parent
SAMPLE_JSONL = (
    Path(__file__).parent / "data" / "tech_phase4" / "sample_2026_05_09_new_records.jsonl"
)
OUT_JSONL = (
    Path(__file__).parent / "data" / "tech_phase4" / "extractions_2026_05_09.jsonl"
)
OUT_AGG = (
    Path(__file__).parent
    / "data"
    / "tech_phase4"
    / "vocabulary_aggregated_2026_05_09.json"
)
REPORT = ROOT / "docs" / "investigation" / "tech_phase4_drift_2026_05_09.md"


def _known_term_keys() -> set[str]:
    """Return lowercased canonical names of every TECH_TERMS entry, plus aliases.

    TECH_TERMS is `list[dict]` where each dict has keys `name` and (optionally)
    `aliases` (list of strings). We strip `.js` and version markers (mirroring
    `_normalize_name`) to keep lookup symmetric with the aggregation key shape.
    """
    keys: set[str] = set()
    for term in TECH_TERMS:
        names = [term["name"]] + list(term.get("aliases") or [])
        for n in names:
            keys.add(_normalize_name(n).lower())
    return keys


def _extract() -> None:
    """Run Ollama on every sample record (resumable)."""
    if not SAMPLE_JSONL.exists():
        sys.exit(f"ERROR: sample file not found: {SAMPLE_JSONL}")

    samples: list[dict] = []
    with SAMPLE_JSONL.open() as f:
        for line in f:
            samples.append(json.loads(line))
    print(f"Loaded {len(samples):,} sample records from {SAMPLE_JSONL.name}")

    processed = _load_processed_ids(OUT_JSONL)
    if processed:
        print(f"Resuming: {len(processed):,} records already processed; will skip.")
    todo = [s for s in samples if s["id"] not in processed]
    print(f"To process: {len(todo):,}")

    if not todo:
        return

    t_start = time.time()
    parse_ok = 0
    parse_fail = 0

    with OUT_JSONL.open("a") as out:
        for i, rec in enumerate(todo, start=1):
            desc = (rec.get("description_text") or "")[:DESCRIPTION_TRUNCATE_CHARS]
            prompt = PROMPT_TEMPLATE.replace("{description}", desc)
            t0 = time.time()
            raw = _ollama_call(prompt)
            elapsed = time.time() - t0
            terms, ok = _parse_terms(raw)
            if ok:
                parse_ok += 1
            else:
                parse_fail += 1
            row = {
                "id": rec["id"],
                "title": rec["title"],
                "primary_lang": rec.get("primary_lang"),
                "seniority": rec.get("seniority"),
                "category_path": rec.get("category_path"),
                "terms": terms,
                "raw_response": raw if not ok else None,
                "parse_ok": ok,
                "elapsed_s": round(elapsed, 2),
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            if i % 10 == 0 or i == len(todo):
                wall = time.time() - t_start
                rate = i / wall if wall > 0 else 0
                eta = (len(todo) - i) / rate if rate > 0 else 0
                print(
                    f"[{i:>3}/{len(todo)}] parse_ok={parse_ok} fail={parse_fail} "
                    f"avg={wall/i:.2f}s eta={eta/60:.1f}min"
                )

    print(f"\nExtraction complete in {(time.time() - t_start)/60:.1f} min")
    print(f"Parse OK: {parse_ok} / {parse_ok + parse_fail}")


def _aggregate_and_report() -> None:
    """Aggregate the run's extractions and produce a drift-focused report."""
    rows: list[dict] = []
    with OUT_JSONL.open() as f:
        for line in f:
            rows.append(json.loads(line))

    by_name: dict[str, dict] = defaultdict(
        lambda: {
            "aliases": Counter(),
            "categories": Counter(),
            "modalities": Counter(),
            "count": 0,
            "record_ids": set(),
        }
    )
    n_records_with_terms = 0
    n_total_records = len(rows)
    n_parse_fail = sum(1 for r in rows if not r["parse_ok"])
    for row in rows:
        if not row["parse_ok"]:
            continue
        if row["terms"]:
            n_records_with_terms += 1
        for t in row["terms"]:
            name = (t.get("name") or "").strip()
            if not name:
                continue
            norm = _normalize_name(name)
            key = norm.lower()
            entry = by_name[key]
            entry["aliases"][norm] += 1
            entry["categories"][t.get("category", "other")] += 1
            entry["modalities"][t.get("modality", "mentioned")] += 1
            entry["count"] += 1
            entry["record_ids"].add(row["id"])

    # ── Drift diff ──────────────────────────────────────────────────
    known = _known_term_keys()
    drift_candidates = []
    for key, entry in by_name.items():
        if key in known:
            continue
        drift_candidates.append(
            {
                "lookup_key": key,
                "display_name": entry["aliases"].most_common(1)[0][0],
                "count": entry["count"],
                "n_records": len(entry["record_ids"]),
                "primary_category": entry["categories"].most_common(1)[0][0],
                "categories_seen": dict(entry["categories"]),
                "modalities_seen": dict(entry["modalities"]),
            }
        )
    drift_candidates.sort(key=lambda d: (-d["count"], -d["n_records"], d["lookup_key"]))

    in_vocab_hits = sum(
        1 for key in by_name if key in known
    )

    # ── JSON dump ────────────────────────────────────────────────────
    agg_payload = {
        "metadata": {
            "model": OLLAMA_MODEL,
            "sample_size": n_total_records,
            "records_with_terms": n_records_with_terms,
            "parse_failures": n_parse_fail,
            "distinct_terms_extracted": len(by_name),
            "terms_already_in_vocab": in_vocab_hits,
            "drift_candidates": len(drift_candidates),
            "seed": SEED,
        },
        "drift_candidates": drift_candidates,
        "all_terms_grouped_by_category": _group_by_category(by_name),
    }
    with OUT_AGG.open("w") as f:
        json.dump(agg_payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {OUT_AGG.relative_to(ROOT)}")

    # ── Markdown report ─────────────────────────────────────────────
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    L: list[str] = []
    L.append("# Phase 4 vocabulary-drift report — 2026-05-09 corpus refresh")
    L.append("")
    L.append(
        "Auto-generated by `pipeline/tech_phase4_discover_2026_05_09.py`. "
        "Driven by [#47](https://github.com/Ubeydu/imaginejobs/issues/47) Task 1."
    )
    L.append("")
    L.append("## Run metadata")
    L.append("")
    L.append(
        f"- Model: `{OLLAMA_MODEL}` (temperature=0.1, num_ctx=8192, "
        f"num_predict=512, seed={SEED})"
    )
    L.append(f"- Sample size: **{n_total_records}** new-records descriptions")
    L.append(
        f"- Records with ≥1 term extracted: **{n_records_with_terms}** "
        f"({100*n_records_with_terms/max(n_total_records,1):.1f}%)"
    )
    L.append(f"- Parse failures: **{n_parse_fail}**")
    L.append(
        f"- Distinct terms extracted (post-normalization): **{len(by_name)}**"
    )
    L.append(f"- Already in `TECH_TERMS`: **{in_vocab_hits}**")
    L.append(
        f"- **Drift candidates (NOT in `TECH_TERMS`)**: **{len(drift_candidates)}**"
    )
    L.append("")
    L.append("## Sampling design")
    L.append("")
    L.append(
        "Records introduced by the 2026-05-09 `bin/refresh.sh --full-recrawl` "
        "(the `new_ids` slice from "
        "`research/recalibration_2026_05_09/derive_id_sets.py`). Filters mirror "
        "Phase 4 v2 + Path B *without* the seniority gate, so the sample catches "
        "both junior and senior new-tech records:"
    )
    L.append("")
    L.append(
        "- record is in `new_ids.json`\n"
        "- record exists in `lang_phase1` (per-job description available)\n"
        "- `polluted == false` (per findings.md §11)\n"
        "- description rendered chars ≥ 1,500 (per findings.md §8)\n"
        "- title matches the multilingual tech-keyword regex from "
        "`pipeline/tech_phase4_targeted_inventory.py`"
    )
    L.append("")
    L.append(
        "See `pipeline/tech_phase4_sample_2026_05_09.py` for the build script "
        "and the funnel counts (recorded in #47 conversation, captured here "
        "for reproducibility)."
    )
    L.append("")
    L.append("## Drift candidates")
    L.append("")
    L.append(
        "Terms the LLM extracted from at least one new-records description "
        "that are NOT already known to `TECH_TERMS` "
        "(`pipeline/tech_vocabulary.py`). High-count or multi-record candidates "
        "are the strongest add-to-vocabulary signals; singletons may be noise."
    )
    L.append("")
    if not drift_candidates:
        L.append("**No drift candidates surfaced.** Every term the LLM extracted "
                 "in this new-records sample was already in the vocabulary. No "
                 "TECH_TERMS extension needed from the 2026-05-09 refresh.")
    else:
        L.append("| Rank | Term | Mentions | Distinct records | Primary category | Modality breakdown |")
        L.append("|---:|---|---:|---:|---|---|")
        for i, c in enumerate(drift_candidates, start=1):
            modstr = ", ".join(
                f"{k}={v}" for k, v in sorted(
                    c["modalities_seen"].items(), key=lambda kv: -kv[1]
                )
            )
            L.append(
                f"| {i} | `{c['display_name']}` | {c['count']} | "
                f"{c['n_records']} | {c['primary_category']} | {modstr} |"
            )
    L.append("")
    L.append("## All extracted terms (full list, grouped by category)")
    L.append("")
    L.append(
        "Includes both terms already in `TECH_TERMS` (✅) and drift candidates "
        "(—). Useful for cross-checking — if a known term has a wildly different "
        "category here than in the existing vocabulary, that's a calibration flag."
    )
    L.append("")
    for cat, terms in agg_payload["all_terms_grouped_by_category"].items():
        L.append(f"### {cat} ({len(terms)} distinct)")
        L.append("")
        L.append("| Term | Mentions | Records | In vocab? |")
        L.append("|---|---:|---:|:---:|")
        for t in terms:
            mark = "✅" if t["lookup_key"] in known else "—"
            L.append(
                f"| `{t['display_name']}` | {t['count']} | "
                f"{t['n_records']} | {mark} |"
            )
        L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Wrote {REPORT.relative_to(ROOT)}")


def _group_by_category(by_name: dict) -> dict[str, list[dict]]:
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for key, entry in by_name.items():
        primary_alias = entry["aliases"].most_common(1)[0][0]
        primary_cat = entry["categories"].most_common(1)[0][0]
        by_cat[primary_cat].append(
            {
                "lookup_key": key,
                "display_name": primary_alias,
                "count": entry["count"],
                "n_records": len(entry["record_ids"]),
            }
        )
    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: -x["count"])
    sorted_cats = sorted(by_cat.items(), key=lambda kv: -sum(t["count"] for t in kv[1]))
    return {c: terms for c, terms in sorted_cats}


def main() -> None:
    _extract()
    _aggregate_and_report()


if __name__ == "__main__":
    sys.exit(main())
