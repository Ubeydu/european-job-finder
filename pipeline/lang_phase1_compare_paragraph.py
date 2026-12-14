r"""Phase 1 4d-compare — side-by-side comparison: paragraph-level signal
on vs off.

Purpose: surface evidence for the architectural decision to disable the
paragraph-level signal. Runs `requires_languages` in BOTH modes against a
stratified sample (top-N records per primary language so small-corpus
languages are still visible), then produces a comparison report showing:

  - Distribution shift (how the bilingual rate changes)
  - Per-source-language diffs
  - Sample of 20 records where the two versions disagree, with full snippet
    + the language(s) added/removed by paragraph-level

Run from project root, with venv active:
    source pipeline/venv/bin/activate
    python pipeline/lang_phase1_compare_paragraph.py

Output: docs/investigation/lang_phase1_paragraph_compare.md
"""
from __future__ import annotations

import html as html_lib
import json
import random
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from lang_detect import requires_languages, render_text  # noqa: E402

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
JSONL_IN = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_paragraph_compare.md"

PER_LANG_SAMPLE = 50  # samples per primary_lang
SEED = 42
DEFAULT_PCT = 0.15  # paragraph-enabled defaults
DEFAULT_MIN = 2


def _format(s: set[str]) -> str:
    if "uncertain" in s:
        return "uncertain"
    return "+".join(sorted(s)) if s else "(empty)"


def main() -> None:
    rng = random.Random(SEED)

    # Load and group by primary_lang
    by_lang: dict[str, list[dict]] = defaultdict(list)
    with JSONL_IN.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("polluted") or not r.get("primary_lang") or r.get("error"):
                continue
            by_lang[r["primary_lang"]].append(r)

    # Stratified sample
    samples: list[dict] = []
    for code in sorted(by_lang.keys()):
        pool = by_lang[code]
        n = min(PER_LANG_SAMPLE, len(pool))
        samples.extend(rng.sample(pool, k=n))

    print(f"Stratified sample: {len(samples)} records across {len(by_lang)} languages.")

    # For each sample, run BOTH versions
    results: list[dict] = []
    t0 = time.perf_counter()
    for idx, r in enumerate(samples):
        jid = r["id"]
        primary = r["primary_lang"]
        p = PERJOB / f"{jid}.json"
        if not p.exists():
            continue
        try:
            j = json.loads(p.read_text())
            if not isinstance(j, dict):
                continue
            desc = j.get("description") or ""
        except Exception:
            continue

        # Paragraph-disabled (current default, post-4c calibration)
        req_off = requires_languages(desc, primary_lang=primary)
        # Paragraph-enabled (15% / 2)
        req_on = requires_languages(
            desc,
            primary_lang=primary,
            paragraph_substantive_pct=DEFAULT_PCT,
            paragraph_substantive_min=DEFAULT_MIN,
        )
        results.append({
            "id": jid,
            "primary": primary,
            "chars": r.get("chars", 0),
            "off": req_off,
            "on": req_on,
            "diff": sorted(req_on - req_off),  # languages added by paragraph-on
        })
        if (idx + 1) % 100 == 0:
            rate = (idx + 1) / (time.perf_counter() - t0)
            print(f"  {idx + 1:>5} / {len(samples)} processed ({rate:.0f} rec/s)", flush=True)

    elapsed = time.perf_counter() - t0
    print(f"Done in {elapsed:.1f}s ({len(results) / elapsed:.0f} rec/s).")

    # Aggregate stats
    n = len(results)
    diff_count = sum(1 for r in results if r["off"] != r["on"])
    bilingual_off = sum(1 for r in results if "uncertain" not in r["off"] and len(r["off"]) >= 2)
    bilingual_on = sum(1 for r in results if "uncertain" not in r["on"] and len(r["on"]) >= 2)
    monolingual_off = sum(1 for r in results if "uncertain" not in r["off"] and len(r["off"]) == 1)
    monolingual_on = sum(1 for r in results if "uncertain" not in r["on"] and len(r["on"]) == 1)

    # Languages added by paragraph signal — what language is most often gained?
    lang_added_freq: Counter[str] = Counter()
    for r in results:
        for code in r["diff"]:
            lang_added_freq[code] += 1

    # Per-primary-language diff rates
    per_primary: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "diff": 0})
    for r in results:
        per_primary[r["primary"]]["total"] += 1
        if r["off"] != r["on"]:
            per_primary[r["primary"]]["diff"] += 1

    L: list[str] = ["# Phase 1 4d-compare — paragraph-level signal: ON vs OFF", ""]
    L.append(f"_Stratified sample of {n} records ({PER_LANG_SAMPLE} per primary language, "
             f"capped at pool size). Both detector versions run side-by-side: "
             f"\"OFF\" = post-4c calibrated (paragraph signal disabled), \"ON\" = "
             f"paragraph signal at default {int(DEFAULT_PCT * 100)}% / "
             f"{DEFAULT_MIN} paragraphs._")
    L.append("")

    L.append("## Overall headline")
    L.append("")
    L.append("| Metric | OFF (current) | ON (paragraphs at default) | Δ |")
    L.append("| --- | --- | --- | --- |")
    L.append(f"| Monolingual records | {monolingual_off:,} ({monolingual_off / n * 100:.1f}%) "
             f"| {monolingual_on:,} ({monolingual_on / n * 100:.1f}%) | "
             f"{monolingual_on - monolingual_off:+,} |")
    L.append(f"| Bilingual records | {bilingual_off:,} ({bilingual_off / n * 100:.1f}%) "
             f"| {bilingual_on:,} ({bilingual_on / n * 100:.1f}%) | "
             f"{bilingual_on - bilingual_off:+,} |")
    L.append(f"| **Records that change between versions** | — | — | **{diff_count:,} ({diff_count / n * 100:.1f}%)** |")
    L.append("")

    L.append("## What does paragraph-level add?")
    L.append("")
    L.append("Counts how often each language code is *added* by the paragraph "
             "signal (i.e. present in ON but not in OFF for the same record):")
    L.append("")
    L.append("| Language added | Records | % of all changed |")
    L.append("| --- | --- | --- |")
    for code, count in lang_added_freq.most_common(15):
        L.append(f"| `{code}` | {count:,} | {count / max(1, diff_count) * 100:.1f}% |")
    L.append("")

    L.append("## Per-primary-language diff rate")
    L.append("")
    L.append("How often does the paragraph signal change the result, per JD primary language?")
    L.append("")
    L.append("| Primary | Sample | Changed | % changed |")
    L.append("| --- | --- | --- | --- |")
    for code in sorted(per_primary.keys(), key=lambda c: -per_primary[c]["diff"]):
        p = per_primary[code]
        L.append(f"| `{code}` | {p['total']} | {p['diff']} | "
                 f"{p['diff'] / max(1, p['total']) * 100:.1f}% |")
    L.append("")

    # Sample 20 disagreement records with snippets
    disagreement = [r for r in results if r["off"] != r["on"]]
    rng2 = random.Random(SEED + 1)
    rng2.shuffle(disagreement)
    sample_diffs = disagreement[:20]

    L.append("## 20 sample disagreement cases (random)")
    L.append("")
    L.append("For each: the OFF (current) and ON (paragraphs-on) outputs, plus a "
             "300-char snippet from the *end* of the JD (where corporate "
             "boilerplate trailers usually live). Use this to judge: are the "
             "+languages added by paragraph signal *real* requirements or "
             "boilerplate-driven false-positives?")
    L.append("")

    for i, r in enumerate(sample_diffs, start=1):
        jid = r["id"]
        try:
            j = json.loads((PERJOB / f"{jid}.json").read_text())
            text = render_text(j.get("description") or "")
        except Exception:
            text = ""
        # Trailing snippet (last 300 chars)
        tail = text[-300:].replace("\n", " ").strip()

        L.append(f"### Sample {i} — id `{jid}` — primary `{r['primary']}` — chars {r['chars']:,}")
        L.append("")
        L.append(f"- **OFF:** `{_format(r['off'])}`")
        L.append(f"- **ON:**  `{_format(r['on'])}`")
        L.append(f"- **Languages added by paragraph signal:** {r['diff']}")
        L.append("")
        L.append("**Last 300 chars of rendered text** (corporate-trailer territory):")
        L.append("")
        L.append("```")
        L.append(tail or "(empty)")
        L.append("```")
        L.append("")
        L.append(f"_[per-job JSON](../../research/filtered_crawl/per_job/{jid}.json)_")
        L.append("")
        L.append("---")
        L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Records that change between versions: {diff_count} / {n} ({diff_count / n * 100:.1f}%)")


if __name__ == "__main__":
    main()
