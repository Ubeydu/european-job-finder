"""Investigate the −2pp `extracted_years_min` populated-rate shift on the 2026-05-09 refresh.

Background (from #47):
  findings.md §15 baseline: 19.6% years populated (old corpus, 4,309/21,972 eligible)
  Post-2026-05-09 + #48: 17.6% populated (active corpus, n=23,221)
  Delta: −2.0pp, sitting exactly at the natural-drift boundary.

We're going to look at this without prejudice: compute per-slice populated rates,
then cross-tab by `primary_lang` and `seniority` since findings.md §15 documents
that the years signal is strongly language-dependent (IT 58.4% / EN 40.7% / DE 4.2%)
and seniority-dependent (internship forced-null; entry_level 9% → senior 59%).

If the new slice has more DE / more internship → −2pp is mechanically explained.
If not, we need a different read.

Inputs:
  - pipeline/data/years_phase2/per_record_years.jsonl  (post-refresh extraction)
  - research/recalibration_2026_05_09/new_ids.json
  - research/recalibration_2026_05_09/retained_ids.json

Stdlib only. Run from project root:

    python3 research/recalibration_2026_05_09/investigate_years_delta.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
YEARS_JSONL = ROOT / "pipeline" / "data" / "years_phase2" / "per_record_years.jsonl"
DIR = Path(__file__).parent
NEW_IDS_FILE = DIR / "new_ids.json"
RETAINED_IDS_FILE = DIR / "retained_ids.json"
REPORT_PATH = DIR / "years_delta_report.md"


def _load_id_set(path: Path) -> set[int]:
    return set(json.loads(path.read_text()))


def _pct(num: int, denom: int) -> str:
    if denom == 0:
        return "n/a"
    return f"{100.0 * num / denom:.2f}%"


def main() -> None:
    new_ids = _load_id_set(NEW_IDS_FILE)
    retained_ids = _load_id_set(RETAINED_IDS_FILE)

    # Per-slice raw tallies
    counts = {"new": Counter(), "retained": Counter(), "other": Counter()}
    # Per-slice (primary_lang, populated_flag) and (seniority, populated_flag)
    per_lang = {"new": defaultdict(lambda: [0, 0]),
                "retained": defaultdict(lambda: [0, 0])}
    per_sen = {"new": defaultdict(lambda: [0, 0]),
               "retained": defaultdict(lambda: [0, 0])}

    with YEARS_JSONL.open() as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            jid = rec.get("id")
            if not isinstance(jid, int):
                continue
            if jid in new_ids:
                slice_name = "new"
            elif jid in retained_ids:
                slice_name = "retained"
            else:
                slice_name = "other"

            counts[slice_name]["total"] += 1
            polluted = bool(rec.get("polluted"))
            skipped = rec.get("skipped_reason")
            min_val = rec.get("min")
            populated = (min_val is not None) and not polluted and not skipped

            if polluted:
                counts[slice_name]["polluted"] += 1
            if skipped:
                counts[slice_name]["skipped"] += 1
            if populated:
                counts[slice_name]["populated"] += 1

            if slice_name != "other":
                lang = rec.get("primary_lang") or "__null__"
                sen = rec.get("seniority") or "__null__"
                per_lang[slice_name][lang][0 if populated else 1] += 1
                per_sen[slice_name][sen][0 if populated else 1] += 1

    # Headline rates
    def _rate(slice_name: str) -> tuple[int, int, int, int]:
        c = counts[slice_name]
        return c["populated"], c["total"], c["polluted"], c["skipped"]

    new_pop, new_total, new_pol, new_skip = _rate("new")
    ret_pop, ret_total, ret_pol, ret_skip = _rate("retained")
    oth_total = counts["other"]["total"]

    print(f"Years JSONL records:  new={new_total:,}  retained={ret_total:,}  "
          f"other={oth_total:,}")
    print()
    print("Populated = (min not null) AND (not polluted) AND (not skipped)")
    print()
    print(f"NEW slice:      populated {new_pop:,} / {new_total:,} = "
          f"{_pct(new_pop, new_total)}  "
          f"(polluted={new_pol}, skipped={new_skip})")
    print(f"RETAINED slice: populated {ret_pop:,} / {ret_total:,} = "
          f"{_pct(ret_pop, ret_total)}  "
          f"(polluted={ret_pol}, skipped={ret_skip})")
    print()

    # ─── Cross-tab by primary_lang ─────────────────────────────────────
    print("Years-populated rate by primary_lang (top 10 by total records per slice):")
    print(f"  {'lang':<8}  {'new pop':>8}  {'new tot':>8}  {'new %':>7}  "
          f"{'ret pop':>8}  {'ret tot':>8}  {'ret %':>7}")
    all_langs = set(per_lang["new"]) | set(per_lang["retained"])
    lang_totals = []
    for lang in all_langs:
        new_p, new_n = per_lang["new"][lang]
        ret_p, ret_n = per_lang["retained"][lang]
        lang_totals.append((lang, new_p + new_n + ret_p + ret_n,
                            new_p, new_n, ret_p, ret_n))
    lang_totals.sort(key=lambda r: -r[1])
    for lang, _, new_p, new_n, ret_p, ret_n in lang_totals[:12]:
        new_t = new_p + new_n
        ret_t = ret_p + ret_n
        print(f"  {lang:<8}  {new_p:>8,}  {new_t:>8,}  "
              f"{_pct(new_p, new_t):>7}  {ret_p:>8,}  {ret_t:>8,}  "
              f"{_pct(ret_p, ret_t):>7}")

    print()
    # ─── Cross-tab by seniority ─────────────────────────────────────────
    print("Years-populated rate by seniority (per slice):")
    print(f"  {'seniority':<16}  {'new pop':>8}  {'new tot':>8}  {'new %':>7}  "
          f"{'ret pop':>8}  {'ret tot':>8}  {'ret %':>7}")
    sen_order = ["internship", "entry_level", "associate", "mid_senior",
                 "senior", "director", "vice_president", "cxo", "__null__"]
    all_sens = sorted(set(per_sen["new"]) | set(per_sen["retained"]),
                      key=lambda s: sen_order.index(s) if s in sen_order else 99)
    for sen in all_sens:
        new_p, new_n = per_sen["new"][sen]
        ret_p, ret_n = per_sen["retained"][sen]
        new_t = new_p + new_n
        ret_t = ret_p + ret_n
        print(f"  {sen:<16}  {new_p:>8,}  {new_t:>8,}  {_pct(new_p, new_t):>7}  "
              f"{ret_p:>8,}  {ret_t:>8,}  {_pct(ret_p, ret_t):>7}")

    # ─── Mechanical decomposition ─────────────────────────────────────
    # If new slice has different lang-mix than retained, we can show
    # how much of the gap is explained by mix-shift vs same-language drift.
    # Counterfactual: apply retained-slice's per-lang rates to new-slice's
    # lang-mix → what would the new-slice rate be if HR practice were unchanged?
    print()
    print("Counterfactual: if the new slice had per-language rates equal to")
    print("the retained slice (same HR practice), what would its rate be?")
    cf_pop = 0
    cf_total = 0
    for lang in per_lang["new"]:
        new_p, new_n = per_lang["new"][lang]
        new_t = new_p + new_n
        ret_p, ret_n = per_lang["retained"][lang]
        ret_t = ret_p + ret_n
        if ret_t == 0:
            # No retained baseline for this lang; use new-slice's own rate
            # (no shift attributable)
            cf_pop += new_p
        else:
            cf_pop += new_t * ret_p / ret_t
        cf_total += new_t
    print(f"  Counterfactual new-slice rate: "
          f"{cf_pop:.1f} / {cf_total:,} = {100.0 * cf_pop / cf_total:.2f}%")
    print(f"  Actual new-slice rate:         "
          f"{new_pop:,} / {new_total:,} = {_pct(new_pop, new_total)}")

    # Markdown report
    lines = [
        "# Years extraction −2pp drift investigation",
        "",
        "Auto-generated by "
        "`research/recalibration_2026_05_09/investigate_years_delta.py`",
        "",
        "## Setup",
        "",
        "- `findings.md` §15 baseline: 19.6% years populated "
        "(old corpus, 4,309 / 21,972 eligible)",
        "- Post-2026-05-09 + #48 active corpus: 17.6% populated "
        "(active 23,221, excluding tombstones)",
        "- Delta: **−2.0pp** sitting at the 2pp natural-drift boundary",
        "",
        "## Per-slice populated rate",
        "",
        f"| Slice | Populated | Total | Rate | Polluted | Skipped |",
        f"|---|---:|---:|---:|---:|---:|",
        f"| New | {new_pop:,} | {new_total:,} | "
        f"{_pct(new_pop, new_total)} | {new_pol} | {new_skip} |",
        f"| Retained | {ret_pop:,} | {ret_total:,} | "
        f"{_pct(ret_pop, ret_total)} | {ret_pol} | {ret_skip} |",
        "",
        "*Populated definition*: `min` is not null AND record is not flagged "
        "polluted AND no skipped_reason.",
        "",
        "## Years-populated rate by primary language (top 12)",
        "",
        f"| Lang | New pop | New total | New % | Retained pop | Retained total | Retained % |",
        f"|---|---:|---:|---:|---:|---:|---:|",
    ]
    for lang, _, new_p, new_n, ret_p, ret_n in lang_totals[:12]:
        new_t = new_p + new_n
        ret_t = ret_p + ret_n
        lines.append(
            f"| `{lang}` | {new_p:,} | {new_t:,} | {_pct(new_p, new_t)} | "
            f"{ret_p:,} | {ret_t:,} | {_pct(ret_p, ret_t)} |"
        )

    lines.append("")
    lines.append("## Years-populated rate by seniority")
    lines.append("")
    lines.append(
        "| Seniority | New pop | New total | New % | Retained pop | Retained total | Retained % |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for sen in all_sens:
        new_p, new_n = per_sen["new"][sen]
        ret_p, ret_n = per_sen["retained"][sen]
        new_t = new_p + new_n
        ret_t = ret_p + ret_n
        lines.append(
            f"| `{sen}` | {new_p:,} | {new_t:,} | {_pct(new_p, new_t)} | "
            f"{ret_p:,} | {ret_t:,} | {_pct(ret_p, ret_t)} |"
        )

    lines.append("")
    lines.append("## Counterfactual decomposition")
    lines.append("")
    lines.append(
        f"If the new slice had per-language extraction rates equal to the "
        f"retained slice (i.e. HR practice unchanged), the new slice's rate "
        f"would be **{100.0 * cf_pop / cf_total:.2f}%** vs the actual "
        f"**{_pct(new_pop, new_total)}**. The gap between these two is the "
        f"residual not explained by language-mix shift; everything else is "
        f"mix-attributable."
    )
    lines.append("")
    REPORT_PATH.write_text("\n".join(lines))
    print()
    print(f"Wrote report → {REPORT_PATH}")


if __name__ == "__main__":
    main()
