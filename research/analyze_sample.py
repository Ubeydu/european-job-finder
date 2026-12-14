"""Analyze the tactical sample. Produces docs/investigation/analysis_report.md."""
import html as html_lib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
SAMPLE = ROOT / "tactical_sample"
LISTING = SAMPLE / "listing_pages"
PERJOB = SAMPLE / "per_job"
QUERIES = SAMPLE / "queries"
REPORT = ROOT.parent / "docs" / "investigation" / "analysis_report.md"


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def fmt_pct(n: int, total: int) -> str:
    return f"{n}/{total} ({n / max(1, total) * 100:.1f}%)"


def stats(values: list[int]) -> str:
    if not values:
        return "(empty)"
    s = sorted(values)
    return f"min={s[0]} median={s[len(s)//2]} max={s[-1]} mean={sum(s)//len(s)}"


def load_listings() -> list[dict]:
    out = []
    for f in sorted(LISTING.glob("page-*.json")):
        page = int(f.stem.split("-")[1])
        for j in json.loads(f.read_text())["results"]["jobs"]:
            j["_page"] = page
            out.append(j)
    return out


def load_perjobs() -> list[dict]:
    return [json.loads(f.read_text()) for f in PERJOB.glob("*.json")]


def main() -> None:
    listings = load_listings()
    perjobs = load_perjobs()
    listing_by_id = {j["id"]: j for j in listings}

    L: list[str] = ["# Tactical sample analysis", ""]
    L.append(f"- Listing jobs sampled: **{len(listings)}** across {len({j['_page'] for j in listings})} pages")
    L.append(f"- Per-job pages fetched: **{len(perjobs)}**")
    L.append(f"- Real-query samples: **{len(list(QUERIES.glob('*.json')))}**")
    L.append("")

    # ---- has_description across the dataset
    L.append("## 1. `has_description` distribution")
    has_true = sum(1 for j in listings if j.get("has_description"))
    L.append(f"- Across the full 1000-job stratified sample: **{fmt_pct(has_true, len(listings))}**.")
    L.append("")
    L.append("By page bucket (roughly chronological — page 1 = newest, page 2360 = oldest):")
    L.append("| Page range | Sample size | has_description=True |")
    L.append("|---|---|---|")
    buckets: dict[int, list[dict]] = {}
    for j in listings:
        b = (j["_page"] - 1) // 250
        buckets.setdefault(b, []).append(j)
    for b in sorted(buckets):
        bjobs = buckets[b]
        bn = sum(1 for j in bjobs if j.get("has_description"))
        L.append(f"| {b*250+1}–{(b+1)*250} | {len(bjobs)} | {fmt_pct(bn, len(bjobs))} |")
    L.append("")

    # ---- Field populated rates
    L.append("## 2. Listing field populated rates")
    L.append("| Field | Populated |")
    L.append("|---|---|")
    fields = [
        "seniority", "work_mode", "compensation_amount_min_cents",
        "compensation_amount_max_cents", "compensation_currency",
        "compensation_period", "compensation_offers_equity",
    ]
    for fname in fields:
        n = sum(1 for j in listings if j.get(fname) is not None)
        L.append(f"| `{fname}` | {fmt_pct(n, len(listings))} |")
    skills_n = sum(1 for j in listings if j.get("skills"))
    L.append(f"| `skills` (non-empty) | {fmt_pct(skills_n, len(listings))} |")
    feat_n = sum(1 for j in listings if j.get("featured"))
    L.append(f"| `featured` | {fmt_pct(feat_n, len(listings))} |")
    L.append("")

    # ---- Value distributions
    sen = Counter(j.get("seniority") for j in listings)
    L.append("### `seniority` value distribution")
    for k, v in sen.most_common():
        L.append(f"- `{k}`: {v}")
    wm = Counter(j.get("work_mode") for j in listings)
    L.append("")
    L.append("### `work_mode` value distribution")
    for k, v in wm.most_common():
        L.append(f"- `{k}`: {v}")
    stage = Counter(j["organization"].get("stage") for j in listings)
    L.append("")
    L.append("### `organization.stage` value distribution")
    for k, v in stage.most_common():
        L.append(f"- `{k}`: {v}")
    L.append("")

    # ---- Top organizations / locations
    L.append("## 3. Coverage")
    org_count = Counter(j["organization"]["name"] for j in listings)
    L.append("### Top 15 organizations in sample")
    L.append("| Org | Jobs |")
    L.append("|---|---|")
    for n, c in org_count.most_common(15):
        L.append(f"| {n} | {c} |")
    L.append(f"\n*(distinct organizations: {len(org_count)})*")
    L.append("")
    loc_count = Counter(loc for j in listings for loc in (j.get("locations") or []))
    L.append("### Top 15 locations")
    L.append("| Location | Jobs |")
    L.append("|---|---|")
    for n, c in loc_count.most_common(15):
        L.append(f"| {n} | {c} |")
    L.append(f"\n*(distinct locations: {len(loc_count)})*")
    L.append("")

    # ---- Per-job analysis
    L.append("## 4. Per-job page analysis")
    if not perjobs:
        L.append("(no per-job pages fetched)")
    else:
        jf_pop = sum(1 for j in perjobs if j.get("jobFunctions"))
        et_pop = sum(1 for j in perjobs if j.get("employmentTypes"))
        L.append(f"- `jobFunctions` populated: **{fmt_pct(jf_pop, len(perjobs))}**")
        L.append(f"- `employmentTypes` populated: **{fmt_pct(et_pop, len(perjobs))}**")

        text_lengths = [len(render_text(j.get("description") or "")) for j in perjobs]
        L.append(f"- description text length (rendered): {stats(text_lengths)}")
        L.append("")
        L.append("### Description text length, split by listing's `has_description` flag")
        by_flag: dict[bool, list[int]] = {True: [], False: []}
        for j in perjobs:
            listing = listing_by_id.get(j.get("id"))
            flag = bool(listing.get("has_description")) if listing else bool(j.get("hasDescription"))
            by_flag[flag].append(len(render_text(j.get("description") or "")))
        L.append("| `has_description` | n | min | median | max |")
        L.append("|---|---|---|---|---|")
        for flag in (True, False):
            v = by_flag[flag]
            if not v:
                continue
            v.sort()
            L.append(f"| {flag} | {len(v)} | {v[0]} | {v[len(v)//2]} | {v[-1]} |")
        L.append("")
        L.append("### Top jobFunctions across per-job sample")
        jf_count: Counter = Counter()
        for j in perjobs:
            for f in (j.get("jobFunctions") or []):
                if isinstance(f, dict):
                    jf_count[f.get("name", "?")] += 1
                else:
                    jf_count[str(f)] += 1
        L.append("| Function | Count |")
        L.append("|---|---|")
        for n, c in jf_count.most_common(15):
            L.append(f"| {n} | {c} |")
        L.append(f"\n*(distinct functions: {len(jf_count)})*")
        L.append("")

        L.append("### Sample descriptions: 3 shortest non-empty + 3 longest")
        non_empty = [(len(render_text(j.get("description") or "")), j) for j in perjobs if (j.get("description") or "").strip()]
        non_empty.sort(key=lambda t: t[0])
        for n, j in non_empty[:3] + non_empty[-3:]:
            text = render_text(j.get("description") or "")[:200]
            org = (j.get("organization") or {}).get("name", "?")
            L.append(f"- **{n} chars** — `{j['title']}` @ {org} — {text!r}")
        L.append("")

    # ---- Real query samples
    L.append("## 5. Real-query samples")
    for f in sorted(QUERIES.glob("*.json")):
        d = json.loads(f.read_text())
        q = d.get("query", f.stem)
        jobs = d.get("results", {}).get("jobs", [])
        L.append(f"\n### `{q}` (top 10 of {len(jobs)})")
        for j in jobs[:10]:
            org = (j.get("organization") or {}).get("name", "?")
            locs = ", ".join((j.get("locations") or [])[:2])
            L.append(f"- `{j['id']}` **{j['title']}** — {org} — {locs}")
        L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print("\n" + "\n".join(L[:20]))


if __name__ == "__main__":
    main()
