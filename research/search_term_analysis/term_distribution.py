"""Search-term title-vs-description distribution analysis.

Read-only pass over the per-job corpus to answer: for each of 8 representative
search terms, what fraction of records match the term in (title only / title +
description / org-name only / description only)? Then dump 15 random
description-only matches per term as excerpts so a human can hand-classify them
as "real X jobs" vs tangential mentions.

Drives the V1 search-engine Path A vs Path B decision (issue #29).

Stdlib only — matches research/ convention. Run from project root:

    python3 research/search_term_analysis/term_distribution.py

Outputs:
  - research/search_term_analysis/data/coverage.json
  - research/search_term_analysis/data/samples_<term>.jsonl  (one per term)

Scope caveat: iterates the full per-job corpus, NOT only Tier-4 Europe. Per the
analysis brief §4 path (b), accepting non-Tier-4 contamination is fine because
this analysis is about term-level matching pollution, not geo distribution.
"""
from __future__ import annotations

import json
import random
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
OUTDIR = Path(__file__).parent / "data"

SEED = 42
SAMPLES_PER_TERM = 15
EXCERPT_RADIUS = 150  # chars on each side of the matched substring

# --- 8 representative terms covering the description-pollution spectrum.
# Rationale per term lives in the report's §1.
TERMS: list[str] = [
    "Postbote",
    "Werkstudent",
    "Postgres",
    "Kubernetes",
    "React",
    "SAP",
    "Manager",
    "Frontend",
]


# --------------------------------------------------------------------------- #
#  HTML stripping (mirrors pipeline/lang_phase1_apply.py's pattern)
# --------------------------------------------------------------------------- #

class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        self._chunks.append(data)

    def get_text(self) -> str:
        return " ".join(self._chunks)


_WS = re.compile(r"\s+")


def strip_html(html: str) -> str:
    if not html:
        return ""
    p = _TextExtractor()
    try:
        p.feed(html)
        p.close()
    except Exception:
        return ""
    return _WS.sub(" ", p.get_text()).strip()


# --------------------------------------------------------------------------- #
#  Corpus loading
# --------------------------------------------------------------------------- #

def iter_records():
    """Yield (job_id, title, org_name, desc_text) tuples, skipping null files."""
    files = sorted(PERJOB.glob("*.json"))
    for fp in files:
        try:
            data = json.loads(fp.read_text())
        except Exception:
            continue
        if data is None:
            continue
        title = (data.get("title") or "").strip()
        org = ((data.get("organization") or {}).get("name") or "").strip()
        desc_html = data.get("description") or ""
        desc_text = strip_html(desc_html)
        try:
            jid = int(fp.stem)
        except ValueError:
            continue
        yield jid, title, org, desc_text


# --------------------------------------------------------------------------- #
#  Matching + bucketing
# --------------------------------------------------------------------------- #

def match_buckets(term: str, title: str, org: str, desc: str) -> str | None:
    """Classify a record's match for `term`. Returns None if no field matches.

    Buckets:
      - 'title_only'         : term in title, NOT in desc, NOT in org
      - 'title_and_desc'     : term in title AND desc (org irrelevant for this slice)
      - 'org_only'           : term in org, NOT in title, NOT in desc
      - 'desc_only'          : term in desc, NOT in title, NOT in org
      - 'title_and_org_only' : term in title and org but NOT desc (rare; folded into title_only for the table)
      - 'org_and_desc'       : term in org and desc but NOT title (folded into desc_only — match wouldn't be hidden by Path B since org would surface it; we'll separate in the report)
    """
    t = term.lower()
    in_title = t in title.lower()
    in_org = t in org.lower()
    in_desc = t in desc.lower()
    if not (in_title or in_org or in_desc):
        return None
    if in_title and in_desc:
        return "title_and_desc"
    if in_title and not in_desc:
        return "title_only"  # absorbs title+org no-desc
    # not in title from here on
    if in_desc and in_org:
        return "org_and_desc"
    if in_desc:
        return "desc_only"
    return "org_only"


def find_excerpt(term: str, desc: str, radius: int = EXCERPT_RADIUS) -> str:
    """Return ±radius chars around the first case-insensitive occurrence of `term`."""
    idx = desc.lower().find(term.lower())
    if idx < 0:
        return ""
    start = max(0, idx - radius)
    end = min(len(desc), idx + len(term) + radius)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(desc) else ""
    return prefix + desc[start:end] + suffix


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #

def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    # bucket counters per term
    counts = {t: {"title_only": 0, "title_and_desc": 0, "org_only": 0,
                  "org_and_desc": 0, "desc_only": 0} for t in TERMS}
    # collect desc_only records per term (id + title + org + excerpt)
    desc_only_records: dict[str, list[dict]] = {t: [] for t in TERMS}

    total_records = 0
    skipped_no_desc = 0

    for jid, title, org, desc in iter_records():
        total_records += 1
        if not desc:
            skipped_no_desc += 1
            # still allow title/org matching
        for term in TERMS:
            bucket = match_buckets(term, title, org, desc)
            if bucket is None:
                continue
            counts[term][bucket] += 1
            if bucket == "desc_only":
                desc_only_records[term].append({
                    "id": jid,
                    "title": title,
                    "org": org,
                    "excerpt": find_excerpt(term, desc),
                })

    # write coverage.json
    coverage = {
        "total_records_iterated": total_records,
        "records_with_no_description_text": skipped_no_desc,
        "seed": SEED,
        "samples_per_term": SAMPLES_PER_TERM,
        "by_term": {},
    }
    for term in TERMS:
        c = counts[term]
        total_term_matches = sum(c.values())
        coverage["by_term"][term] = {
            **c,
            "total_matches": total_term_matches,
            "pct_desc_only": (c["desc_only"] / total_term_matches * 100) if total_term_matches else 0.0,
        }
    (OUTDIR / "coverage.json").write_text(json.dumps(coverage, indent=2, ensure_ascii=False))

    # sample SAMPLES_PER_TERM desc-only records per term (deterministic seed)
    for term in TERMS:
        pool = desc_only_records[term]
        n = min(SAMPLES_PER_TERM, len(pool))
        sample = rng.sample(pool, n) if pool else []
        out = OUTDIR / f"samples_{term}.jsonl"
        with out.open("w") as f:
            for rec in sample:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # console summary
    print(f"\nIterated {total_records:,} records ({skipped_no_desc:,} had no description text).")
    print(f"\n{'Term':<14}{'Title only':>12}{'Title+desc':>12}{'Org only':>12}{'Org+desc':>12}{'Desc only':>12}{'Total':>10}{'%desc-only':>12}")
    print("-" * 92)
    for term in TERMS:
        c = counts[term]
        tot = sum(c.values())
        pct = (c["desc_only"] / tot * 100) if tot else 0.0
        print(f"{term:<14}{c['title_only']:>12,}{c['title_and_desc']:>12,}{c['org_only']:>12,}{c['org_and_desc']:>12,}{c['desc_only']:>12,}{tot:>10,}{pct:>11.1f}%")
    print(f"\nWrote coverage.json + 8 samples_*.jsonl to {OUTDIR.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
