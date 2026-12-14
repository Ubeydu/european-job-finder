"""Phase 4 vocabulary-drift sampling for the 2026-05-09 corpus refresh — #47 Task 1.

Builds a vocabulary-discovery sample from records introduced by the
2026-05-09 `bin/refresh.sh --full-recrawl` (the "new_ids" slice derived by
`research/recalibration_2026_05_09/derive_id_sets.py`).

Goal: surface tech-stack terms in records that were NOT part of the original
Phase 4 v2-extended discovery pool (780 records). Anything new the LLM
extracts here is a candidate for the `TECH_TERMS` vocabulary in
`pipeline/tech_vocabulary.py`.

Filters applied (mirror Phase 4 v2 + Path B, minus the seniority gate so we
catch both junior and senior new-tech records):

  - id ∈ new_ids.json (record introduced this refresh)
  - record exists in lang_phase1 (per-job description available)
  - polluted == false (per findings.md §11)
  - description rendered_chars >= 1500 (drops nav-breadcrumb pattern per §8)
  - title matches TECH_TITLE_REGEX (multilingual, copied verbatim from
    `pipeline/tech_phase4_targeted_inventory.py`)

Output schema matches `sample_v2_extended.jsonl` so the discovery script can
consume it as a drop-in (with paths overridden).

Reads:
  - research/recalibration_2026_05_09/new_ids.json
  - pipeline/data/lang_phase1/per_record_lang.jsonl
  - pipeline/data/role_phase3/heuristic_classifications.jsonl  (optional;
    populates role_category / category_path when the Phase 3 heuristic
    matched, otherwise null)
  - pipeline/data/role_phase3/per_record_titles.jsonl  (stripped_title)
  - research/filtered_crawl/per_job/<id>.json  (description HTML to render)

Writes:
  - pipeline/data/tech_phase4/sample_2026_05_09_new_records.jsonl  (gitignored)

Run from pipeline/, with venv active:

    python tech_phase4_sample_2026_05_09.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

from lang_detect import render_text

ROOT = Path(__file__).parent.parent
NEW_IDS_FILE = ROOT / "research" / "recalibration_2026_05_09" / "new_ids.json"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
ROLE_JSONL = (
    Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
)
STRIPPED_JSONL = (
    Path(__file__).parent / "data" / "role_phase3" / "per_record_titles.jsonl"
)
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
OUT_DIR = Path(__file__).parent / "data" / "tech_phase4"
OUT_JSONL = OUT_DIR / "sample_2026_05_09_new_records.jsonl"

# Verbatim copy from tech_phase4_targeted_inventory.py — keep aligned.
TECH_TITLE_REGEX = re.compile(
    r"(?i)\b("
    r"program(?:mer|ming)?|"
    r"develop(?:er|ment)?|"
    r"devs?|"
    r"software|"
    r"web|"
    r"IT|"
    r"cod(?:er|ing)?|"
    r"frontend|front[\s-]?end|"
    r"backend|back[\s-]?end|"
    r"full[\s-]?stack|"
    r"mobile|iOS|android|"
    r"QA|tester|"
    r"sysadmin|helpdesk|devops|"
    r"programmierer(?:in)?|"
    r"entwickler(?:in)?|"
    r"softwareentwickl\w*|"
    r"webentwickl\w*|"
    r"anwendungsentwickler(?:in)?|"
    r"fachinformatiker(?:in)?|"
    r"développeur(?:se)?|"
    r"programmeur(?:se)?|"
    r"développement|"
    r"informatique|"
    r"programador(?:a)?|"
    r"desarrollador(?:a)?|"
    r"desarrollo|"
    r"programmatore|"
    r"sviluppatore|"
    r"informatico|"
    r"ontwikkelaar"
    r")\b"
)

MIN_DESCRIPTION_CHARS = 1500


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    new_ids = set(json.loads(NEW_IDS_FILE.read_text()))
    print(f"new_ids: {len(new_ids):,}")

    # Index lang_phase1 by id (restrict to new_ids on the fly)
    lang_by_id: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r["id"] in new_ids:
                lang_by_id[r["id"]] = r
    print(f"lang_phase1 hits inside new_ids: {len(lang_by_id):,}")

    # Index role_phase3 heuristic classifications (optional; many new_ids
    # won't have a heuristic match, that's fine — we keep them anyway)
    role_by_id: dict[int, dict] = {}
    if ROLE_JSONL.is_file():
        with ROLE_JSONL.open() as f:
            for line in f:
                r = json.loads(line)
                if r["id"] in new_ids:
                    role_by_id[r["id"]] = r
    print(f"role_phase3 heuristic hits inside new_ids: {len(role_by_id):,}")

    # Index stripped_titles (every record should have one)
    stripped_by_id: dict[int, str] = {}
    if STRIPPED_JSONL.is_file():
        with STRIPPED_JSONL.open() as f:
            for line in f:
                r = json.loads(line)
                if r["id"] in new_ids:
                    stripped_by_id[r["id"]] = r.get("stripped_title", r.get("title", ""))

    # Apply filters and emit sample records
    written = 0
    skip_polluted = 0
    skip_short = 0
    skip_no_title_match = 0
    skip_no_perjob = 0
    seniority_dist: Counter[str] = Counter()
    lang_dist: Counter[str] = Counter()
    role_present = 0

    with OUT_JSONL.open("w") as out:
        for jid, lang_rec in lang_by_id.items():
            if lang_rec.get("polluted"):
                skip_polluted += 1
                continue
            chars = lang_rec.get("chars", 0) or 0
            if chars < MIN_DESCRIPTION_CHARS:
                skip_short += 1
                continue
            title = lang_rec.get("title") or ""
            if not TECH_TITLE_REGEX.search(title):
                skip_no_title_match += 1
                continue

            # Render description text from per-job HTML
            perjob_path = PERJOB_DIR / f"{jid}.json"
            if not perjob_path.is_file():
                skip_no_perjob += 1
                continue
            with perjob_path.open() as fh:
                pj = json.load(fh)
            if pj is None:
                skip_no_perjob += 1
                continue
            desc_html = pj.get("description") or ""
            desc_text = render_text(desc_html)
            if not desc_text:
                # Defensive: lang_phase1 says chars>=1500 but render returns
                # empty. Shouldn't happen, but skip rather than emit junk.
                skip_no_perjob += 1
                continue

            role_rec = role_by_id.get(jid)
            if role_rec:
                role_category = role_rec.get("role_category")
                category_path = role_rec.get("category_path")
                role_present += 1
            else:
                role_category = None
                category_path = None

            out_rec = {
                "id": jid,
                "title": title,
                "stripped_title": stripped_by_id.get(jid, title),
                "organization_name": lang_rec.get("org") or "",
                "role_category": role_category,
                "category_path": category_path,
                "seniority": lang_rec.get("seniority"),
                "primary_lang": lang_rec.get("primary_lang"),
                "description_chars": len(desc_text),
                "description_text": desc_text,
                "_source": "phase4_drift_2026_05_09",
            }
            out.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
            written += 1
            seniority_dist[out_rec["seniority"] or "__null__"] += 1
            lang_dist[out_rec["primary_lang"] or "__null__"] += 1

    print()
    print(f"  emitted:                {written:,}")
    print(f"  skipped (polluted):     {skip_polluted}")
    print(f"  skipped (chars<{MIN_DESCRIPTION_CHARS}):  {skip_short}")
    print(f"  skipped (no title regex match): {skip_no_title_match}")
    print(f"  skipped (no per-job / empty):   {skip_no_perjob}")
    print(f"  records with Phase 3 heuristic role: {role_present:,} "
          f"({100.0 * role_present / max(written,1):.1f}% of emitted)")
    print()
    print(f"Seniority distribution of sample:")
    for sen, c in sorted(seniority_dist.items(), key=lambda kv: -kv[1]):
        print(f"  {sen:<16}  {c:>5,}")
    print(f"Primary language distribution of sample:")
    for lang, c in sorted(lang_dist.items(), key=lambda kv: -kv[1]):
        print(f"  {lang:<8}  {c:>5,}")
    print()
    print(f"Wrote → {OUT_JSONL}")


if __name__ == "__main__":
    main()
