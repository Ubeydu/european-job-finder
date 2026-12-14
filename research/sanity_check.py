"""Phase 0 sanity glance over the per-job corpus.

Walks research/filtered_crawl/per_job/*.json and writes a markdown report
covering record health, description coverage, length distribution, and the
longest outliers. Stdlib only.

Output: docs/investigation/sanity_check.md
"""
import html as html_lib
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).parent
PERJOB = ROOT / "filtered_crawl" / "per_job"
REPORT = ROOT.parent / "docs" / "investigation" / "sanity_check.md"


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def percentile(sorted_vals: list[int], p: float) -> int:
    if not sorted_vals:
        return 0
    k = max(0, min(len(sorted_vals) - 1, int(round((p / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[k]


def main() -> None:
    files = sorted(PERJOB.glob("*.json"))
    total_files = len(files)

    parse_errors: list[tuple[str, str]] = []
    null_records: list[str] = []
    no_description = 0
    has_description = 0
    text_lengths: list[int] = []
    by_id: list[tuple[int, int, str, str]] = []  # (text_len, id, title, org)

    for f in files:
        try:
            j = json.loads(f.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            parse_errors.append((f.name, str(e)[:120]))
            continue

        if not isinstance(j, dict):
            null_records.append(f.name)
            continue

        raw = j.get("description") or ""
        text = render_text(raw)
        n = len(text)
        text_lengths.append(n)
        if n == 0:
            no_description += 1
        else:
            has_description += 1
        by_id.append((
            n,
            j.get("id", -1),
            (j.get("title") or "")[:70],
            (j.get("organization") or {}).get("name") or "?",
        ))

    valid_records = total_files - len(parse_errors) - len(null_records)
    L: list[str] = ["# Phase 0 — corpus sanity glance", ""]
    L.append(f"_Source: `{PERJOB.relative_to(ROOT.parent)}`_")
    L.append("")
    L.append("## Record health")
    L.append("")
    L.append("| Metric | Count | % of total |")
    L.append("|---|---:|---:|")
    L.append(f"| Total `.json` files | {total_files:,} | 100.0% |")
    L.append(f"| Parsed successfully | {total_files - len(parse_errors):,} | "
             f"{(total_files - len(parse_errors)) / max(1, total_files) * 100:.1f}% |")
    L.append(f"| Parse errors | {len(parse_errors):,} | "
             f"{len(parse_errors) / max(1, total_files) * 100:.1f}% |")
    L.append(f"| Null records (JSON null) | {len(null_records):,} | "
             f"{len(null_records) / max(1, total_files) * 100:.1f}% |")
    L.append(f"| **Valid job records** | **{valid_records:,}** | "
             f"**{valid_records / max(1, total_files) * 100:.1f}%** |")
    L.append("")
    L.append("| Description metric | Count | % of valid |")
    L.append("|---|---:|---:|")
    L.append(f"| With description text | {has_description:,} | "
             f"{has_description / max(1, valid_records) * 100:.1f}% |")
    L.append(f"| Empty description | {no_description:,} | "
             f"{no_description / max(1, valid_records) * 100:.1f}% |")
    L.append("")

    if parse_errors:
        L.append("### First 10 parse errors")
        L.append("")
        L.append("| File | Error |")
        L.append("|---|---|")
        for name, err in parse_errors[:10]:
            L.append(f"| `{name}` | {err} |")
        L.append("")

    if text_lengths:
        nonzero = sorted(n for n in text_lengths if n > 0)
        L.append("## Description length distribution (chars, non-empty only)")
        L.append("")
        L.append("| Stat | Value |")
        L.append("|---|---:|")
        L.append(f"| count | {len(nonzero):,} |")
        L.append(f"| min | {nonzero[0]:,} |")
        L.append(f"| p50 | {percentile(nonzero, 50):,} |")
        L.append(f"| p75 | {percentile(nonzero, 75):,} |")
        L.append(f"| p90 | {percentile(nonzero, 90):,} |")
        L.append(f"| p99 | {percentile(nonzero, 99):,} |")
        L.append(f"| max | {nonzero[-1]:,} |")
        L.append(f"| mean | {int(statistics.mean(nonzero)):,} |")
        L.append("")

        threshold = 140_000
        big = [n for n in nonzero if n >= threshold]
        L.append(f"**Outliers (≥ {threshold:,} chars):** {len(big)}")
        L.append("")

        L.append("## Top 10 longest descriptions")
        L.append("")
        L.append("| Job ID | Chars | Title | Organization |")
        L.append("|---:|---:|---|---|")
        by_id.sort(reverse=True)
        for n, jid, title, org in by_id[:10]:
            safe_title = title.replace("|", "\\|")
            L.append(f"| {jid} | {n:,} | {safe_title} | {org} |")
        L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")


if __name__ == "__main__":
    main()
