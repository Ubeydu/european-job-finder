"""Investigate the +4pp `seniority` populated-rate shift on the 2026-05-09 refresh.

Background (from #47):
  findings.md baseline: 91.9% seniority populated (old corpus, 23,656)
  Post-2026-05-09 + #48: 95.9% populated (active corpus, 23,221)
  Delta: +4.0pp ⚠ — above the 2pp natural-drift threshold.

Hypothesis (from #47 comment): the new-records slice carries more
populated-seniority MNC roles, lifting the aggregate rate.

This script tests that hypothesis by computing populated-rate separately on:
  - new_ids slice (records introduced since the 2026-05-09 refresh)
  - retained_ids slice (records that survived the refresh unchanged-in-identity)

If the new slice's rate is materially higher than the retained slice's rate,
the hypothesis holds. Otherwise we need a different explanation.

Reads listing-API records from research/filtered_crawl/listing_pages/, which
is where `seniority` lives. (The per-job JSON has the same field but is
slower to scan and adds no information for this question.)

Stdlib only. Run from project root:

    python3 research/recalibration_2026_05_09/investigate_seniority_delta.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
LISTING_PAGES = ROOT / "research" / "filtered_crawl" / "listing_pages"
DIR = Path(__file__).parent
NEW_IDS_FILE = DIR / "new_ids.json"
RETAINED_IDS_FILE = DIR / "retained_ids.json"

REPORT_PATH = DIR / "seniority_delta_report.md"


def _load_id_set(path: Path) -> set[int]:
    return set(json.loads(path.read_text()))


def _walk_listings():
    """Yield (job_id, seniority, organization_name) for every job in listings."""
    for page_path in sorted(LISTING_PAGES.glob("page-*.json")):
        with page_path.open() as fh:
            payload = json.load(fh)
        for job in payload.get("results", {}).get("jobs", []) or []:
            jid = job.get("id")
            if not isinstance(jid, int):
                continue
            sen = job.get("seniority")  # str | None
            org = (job.get("organization") or {}).get("name") or ""
            yield jid, sen, org


def _pct(num: int, denom: int) -> str:
    if denom == 0:
        return "n/a"
    return f"{100.0 * num / denom:.2f}%"


def main() -> None:
    new_ids = _load_id_set(NEW_IDS_FILE)
    retained_ids = _load_id_set(RETAINED_IDS_FILE)

    print(f"new_ids:       {len(new_ids):,}")
    print(f"retained_ids:  {len(retained_ids):,}")
    print()

    # Per-slice tallies
    new_populated = 0
    new_total = 0
    new_by_value: Counter[str] = Counter()
    new_org_when_populated: Counter[str] = Counter()
    new_org_when_null: Counter[str] = Counter()

    retained_populated = 0
    retained_total = 0
    retained_by_value: Counter[str] = Counter()

    other_total = 0  # listings whose ID is in neither set (shouldn't happen)

    for jid, sen, org in _walk_listings():
        if jid in new_ids:
            new_total += 1
            if sen:
                new_populated += 1
                new_by_value[sen] += 1
                new_org_when_populated[org] += 1
            else:
                new_by_value["__null__"] += 1
                new_org_when_null[org] += 1
        elif jid in retained_ids:
            retained_total += 1
            if sen:
                retained_populated += 1
                retained_by_value[sen] += 1
            else:
                retained_by_value["__null__"] += 1
        else:
            other_total += 1

    print(f"Listings walked: new={new_total:,} retained={retained_total:,} "
          f"other(unexpected)={other_total:,}")
    print()
    print(f"Populated rate on NEW slice:      "
          f"{new_populated:,} / {new_total:,} = "
          f"{_pct(new_populated, new_total)}")
    print(f"Populated rate on RETAINED slice: "
          f"{retained_populated:,} / {retained_total:,} = "
          f"{_pct(retained_populated, retained_total)}")

    # Per-value distribution
    print()
    print("Seniority value distribution (per slice):")
    all_values = sorted(set(new_by_value) | set(retained_by_value))
    print(f"  {'value':<16}  {'new':>8}  {'new%':>7}  {'retain':>8}  {'retain%':>7}")
    for v in all_values:
        n = new_by_value.get(v, 0)
        r = retained_by_value.get(v, 0)
        print(f"  {v:<16}  {n:>8,}  {_pct(n, new_total):>7}  "
              f"{r:>8,}  {_pct(r, retained_total):>7}")

    # Top 10 orgs in the NEW slice, populated-vs-null
    print()
    print("Top 10 orgs in NEW slice by record count (populated → null counts):")
    new_org_total: Counter[str] = Counter()
    for org, c in new_org_when_populated.items():
        new_org_total[org] += c
    for org, c in new_org_when_null.items():
        new_org_total[org] += c
    for org, total in new_org_total.most_common(10):
        pop = new_org_when_populated.get(org, 0)
        null = new_org_when_null.get(org, 0)
        print(f"  {org:<40s}  total={total:>5,}  populated={pop:>5,}  "
              f"null={null:>5,}")

    # Markdown report
    lines = [
        "# Seniority +4pp drift investigation",
        "",
        "Auto-generated by "
        "`research/recalibration_2026_05_09/investigate_seniority_delta.py`",
        "",
        "## Setup",
        "",
        "- `findings.md` §3 baseline: 91.9% `seniority` populated "
        "(old 23,656-record corpus)",
        "- Post-2026-05-09 + #48 active corpus: 95.9% populated "
        "(active 23,221, excluding tombstones)",
        "- Delta: **+4.0pp** above the 2pp natural-drift threshold",
        "",
        "Listings-side scan; the per-job HTML carries the same field "
        "but doesn't add evidence.",
        "",
        "## Per-slice populated rate",
        "",
        f"| Slice | Populated | Total | Rate |",
        f"|---|---:|---:|---:|",
        f"| New (introduced this refresh) | {new_populated:,} | "
        f"{new_total:,} | {_pct(new_populated, new_total)} |",
        f"| Retained (survived the refresh) | {retained_populated:,} | "
        f"{retained_total:,} | {_pct(retained_populated, retained_total)} |",
        "",
        "## Seniority value distribution per slice",
        "",
        f"| Value | New count | New % | Retained count | Retained % |",
        f"|---|---:|---:|---:|---:|",
    ]
    for v in all_values:
        n = new_by_value.get(v, 0)
        r = retained_by_value.get(v, 0)
        lines.append(
            f"| `{v}` | {n:,} | {_pct(n, new_total)} | "
            f"{r:,} | {_pct(r, retained_total)} |"
        )
    lines.append("")
    lines.append("## Top 10 organizations in the new-records slice")
    lines.append("")
    lines.append(
        "| Organization | Records | Populated | Null |"
    )
    lines.append("|---|---:|---:|---:|")
    for org, total in new_org_total.most_common(10):
        pop = new_org_when_populated.get(org, 0)
        null = new_org_when_null.get(org, 0)
        lines.append(f"| {org} | {total:,} | {pop:,} | {null:,} |")
    lines.append("")
    REPORT_PATH.write_text("\n".join(lines))
    print()
    print(f"Wrote report → {REPORT_PATH}")


if __name__ == "__main__":
    main()
