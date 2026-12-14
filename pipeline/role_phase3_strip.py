"""Phase 3a step 1 — strip noise modifiers from listing titles.

Reads every Tier-4 listing from research/filtered_crawl/listing_pages/,
applies role_vocabulary.strip_title(), and writes:

  pipeline/data/role_phase3/per_record_titles.jsonl  (one row per listing)
  docs/investigation/role_phase3_strip.md            (audit summary)

Run from pipeline/, with venv active:
    python role_phase3_strip.py

The audit report covers:
  - Coverage stats (titles modified / unchanged / stripped-to-empty).
  - Top-30 stripped tokens by frequency (separated by category).
  - Random 30 before/after sample (seeded for reproducibility).
  - Audit: titles where strip removed >50% of chars (over-strip risk).
  - Audit: top-20 same-stripped-form clusters (sanity for Phase 3a embed).
"""
from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from role_vocabulary import strip_title

ROOT = Path(__file__).parent.parent
LISTING_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
OUT_DIR = Path(__file__).parent / "data" / "role_phase3"
OUT_JSONL = OUT_DIR / "per_record_titles.jsonl"
REPORT = ROOT / "docs" / "investigation" / "role_phase3_strip.md"

SAMPLE_SEED = 20260430
SAMPLE_SIZE = 30
TOP_N = 30


def _load_listings():
    """Yield (id, title, seniority) per listing across all page-*.json files."""
    pages = sorted(LISTING_DIR.glob("page-*.json"))
    for path in pages:
        with path.open() as f:
            data = json.load(f)
        for job in data.get("results", {}).get("jobs", []) or []:
            yield (
                job.get("id"),
                job.get("title") or "",
                job.get("seniority"),
            )


def _alphanum_tokens(s: str) -> list[str]:
    return [w for w in re.findall(r"\w+", s) if not re.fullmatch(r"\d+", w)]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    log_counter = Counter()
    n_modified = 0
    n_unchanged = 0
    n_stripped_to_empty = 0
    n_intern_tagged_modified = 0
    n_with_seniority_strip = 0
    n_with_intern_strip = 0
    n_with_gender_strip = 0
    n_with_paren_strip = 0

    for jid, title, sen in _load_listings():
        stripped, log = strip_title(title)

        modified = stripped != title
        n_orig = len(title)
        n_strip = len(stripped)
        empty = len(_alphanum_tokens(stripped)) == 0

        if modified:
            n_modified += 1
            if sen == "internship":
                n_intern_tagged_modified += 1
        else:
            n_unchanged += 1

        if empty:
            n_stripped_to_empty += 1

        intern_hit = any(t.startswith("intern:") for t in log)
        level_hit = any(t.startswith("level:") for t in log)
        gender_hit = any(t.startswith("gender:") for t in log)
        paren_hit = any(t.startswith("paren:") for t in log)
        if intern_hit:
            n_with_intern_strip += 1
        if level_hit:
            n_with_seniority_strip += 1
        if gender_hit:
            n_with_gender_strip += 1
        if paren_hit:
            n_with_paren_strip += 1

        for token in log:
            log_counter[token] += 1

        rows.append({
            "id": jid,
            "title": title,
            "stripped_title": stripped,
            "strip_log": log,
            "seniority": sen,
            "n_chars_orig": n_orig,
            "n_chars_stripped": n_strip,
            "stripped_to_empty": empty,
        })

    # Write JSONL
    with OUT_JSONL.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Build report
    total = len(rows)
    rng = random.Random(SAMPLE_SEED)
    modified_rows = [r for r in rows if r["title"] != r["stripped_title"]]
    sample = rng.sample(modified_rows, min(SAMPLE_SIZE, len(modified_rows)))

    # Over-strip risk: stripped <50% of original chars
    over_stripped = [
        r for r in modified_rows
        if r["n_chars_orig"] > 0 and r["n_chars_stripped"] < 0.5 * r["n_chars_orig"]
    ]

    # Same-stripped-form clusters (titles that collapse to identical stripped form)
    by_stripped: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["stripped_title"]:
            by_stripped[r["stripped_title"].lower()].append(r)
    cluster_sizes = Counter({k: len(v) for k, v in by_stripped.items()})
    top_clusters = cluster_sizes.most_common(20)

    # Top tokens per category
    intern_tokens = Counter({k: v for k, v in log_counter.items() if k.startswith("intern:")})
    level_tokens = Counter({k: v for k, v in log_counter.items() if k.startswith("level:")})
    gender_tokens = Counter({k: v for k, v in log_counter.items() if k.startswith("gender:")})
    paren_tokens = Counter({k: v for k, v in log_counter.items() if k.startswith("paren:")})

    lines: list[str] = []
    lines.append("# Phase 3a step 1 — title-strip audit\n")
    lines.append(
        "Auto-generated by `pipeline/role_phase3_strip.py`. Inputs: every Tier-4 "
        "listing under `research/filtered_crawl/listing_pages/`. Outputs: per-record "
        "stripped titles in `pipeline/data/role_phase3/per_record_titles.jsonl` "
        "(gitignored), plus the stats below.\n"
    )

    lines.append("## Coverage\n")
    lines.append(f"| Metric | Count | % of {total:,} |")
    lines.append("|---|---:|---:|")
    lines.append(f"| Total titles processed | {total:,} | 100.00% |")
    lines.append(f"| Modified (strip changed the title) | {n_modified:,} | {100*n_modified/total:.2f}% |")
    lines.append(f"| Unchanged | {n_unchanged:,} | {100*n_unchanged/total:.2f}% |")
    lines.append(f"| Stripped to empty (zero alphanumeric tokens) | {n_stripped_to_empty:,} | {100*n_stripped_to_empty/total:.2f}% |")
    lines.append("")
    lines.append("By strip category (a single title may trigger multiple categories):\n")
    lines.append("| Category | Titles affected | % of total |")
    lines.append("|---|---:|---:|")
    lines.append(f"| Internship/contract markers | {n_with_intern_strip:,} | {100*n_with_intern_strip/total:.2f}% |")
    lines.append(f"| Seniority/level markers | {n_with_seniority_strip:,} | {100*n_with_seniority_strip/total:.2f}% |")
    lines.append(f"| Gender boilerplate `(m/w/d)` etc. | {n_with_gender_strip:,} | {100*n_with_gender_strip/total:.2f}% |")
    lines.append(f"| Generic parentheticals (location etc.) | {n_with_paren_strip:,} | {100*n_with_paren_strip/total:.2f}% |")
    lines.append("")
    lines.append(
        f"Of the {n_modified:,} modified titles, {n_intern_tagged_modified:,} are "
        f"`seniority=internship` records — sanity check: every internship-tagged "
        f"title that strips to a function word feeds Phase 3a's clustering on the "
        f"function rather than the contract type.\n"
    )

    lines.append("## Top stripped tokens\n")
    for label, counter in [
        ("Internship/contract", intern_tokens),
        ("Seniority/level", level_tokens),
        ("Gender boilerplate", gender_tokens),
        ("Generic parentheticals", paren_tokens),
    ]:
        lines.append(f"### {label}\n")
        if not counter:
            lines.append("_(none observed)_\n")
            continue
        lines.append("| Token | Count |")
        lines.append("|---|---:|")
        for tok, cnt in counter.most_common(TOP_N):
            display = tok.split(":", 1)[1] if ":" in tok else tok
            lines.append(f"| `{display}` | {cnt:,} |")
        lines.append("")

    lines.append("## Random before/after sample\n")
    lines.append("Seed: " + str(SAMPLE_SEED) + "; sample size: " + str(SAMPLE_SIZE) + "; reproducible.\n")
    lines.append("| ID | Original | Stripped | Removed |")
    lines.append("|---|---|---|---|")
    for r in sample:
        log_str = "; ".join(r["strip_log"]) or "_(none)_"
        # escape pipes for table safety
        lines.append(
            f"| {r['id']} | {r['title'].replace('|','\\|')} | "
            f"{r['stripped_title'].replace('|','\\|')} | {log_str.replace('|','\\|')} |"
        )
    lines.append("")

    lines.append("## Over-strip audit (>50% of chars removed)\n")
    lines.append(
        f"Titles where stripping removed more than half the original characters. "
        f"Heavy reduction is normal for templates like `Werkstudent (m/w/d) - HR` → "
        f"`HR`; flagged here so anything genuinely surprising surfaces.\n"
    )
    lines.append(f"Total over-stripped titles: **{len(over_stripped):,}**.\n")
    lines.append("First 30 examples:\n")
    lines.append("| ID | Original | Stripped | Removed |")
    lines.append("|---|---|---|---|")
    for r in over_stripped[:30]:
        log_str = "; ".join(r["strip_log"]) or "_(none)_"
        lines.append(
            f"| {r['id']} | {r['title'].replace('|','\\|')} | "
            f"{r['stripped_title'].replace('|','\\|')} | {log_str.replace('|','\\|')} |"
        )
    lines.append("")

    lines.append("## Top-20 same-stripped-form clusters\n")
    lines.append(
        "Titles that collapse to the identical stripped form — sanity that the "
        "stripper is merging same-function records. Each row's count is how many "
        "distinct original titles share the same stripped form.\n"
    )
    lines.append("| Stripped form | # variants | Sample originals |")
    lines.append("|---|---:|---|")
    for stripped_lc, cnt in top_clusters:
        members = by_stripped[stripped_lc]
        # show up to 3 distinct originals
        seen_orig = []
        for m in members:
            if m["title"] not in seen_orig:
                seen_orig.append(m["title"])
            if len(seen_orig) >= 3:
                break
        sample_orig = "; ".join(t.replace("|", "\\|") for t in seen_orig)
        # Use first member's actual cased stripped form for display
        display_stripped = members[0]["stripped_title"].replace("|", "\\|")
        lines.append(f"| `{display_stripped}` | {cnt} | {sample_orig} |")
    lines.append("")

    REPORT.write_text("\n".join(lines))
    print(f"Wrote {OUT_JSONL.relative_to(ROOT)} ({total:,} rows).")
    print(f"Wrote {REPORT.relative_to(ROOT)}.")
    print(
        f"Modified: {n_modified:,} ({100*n_modified/total:.2f}%); "
        f"stripped to empty: {n_stripped_to_empty:,}; "
        f"over-stripped (>50%): {len(over_stripped):,}."
    )


if __name__ == "__main__":
    main()
