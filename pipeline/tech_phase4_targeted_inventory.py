"""Phase 4a Path B step T1 — inventory targeted junior-tech candidates.

Path B is a targeted bias-mitigation pass over the 13,405-record LLM-pending
pile from Phase 3 (records where the heuristic role classifier didn't match a
keyword). We filter that pile to junior-seniority records whose titles contain
multilingual tech-affinity keywords, producing a candidate list for Phase 3's
LLM classifier in step T2.

Filters applied:
  - role_category IS NULL  (record is in the LLM-pending pile from Phase 3)
  - record exists in lang_phase1 (per-job description available)
  - polluted == false (per findings.md §11)
  - chars >= 1500 (drops nav-breadcrumb pattern, findings.md §8)
  - seniority IN {internship, entry_level, associate, null}
  - title matches multilingual tech-affinity regex (see TECH_TITLE_REGEX below)

Read-only against existing JSONLs. Writes one new JSONL with candidate IDs.

Run from pipeline/, with venv active:

    python tech_phase4_targeted_inventory.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
ROLE_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "tech_phase4"
OUT_JSONL = OUT_DIR / "targeted_candidates.jsonl"

JUNIOR_SENIORITY = {"internship", "entry_level", "associate", None}

# Inclusive multilingual tech-keyword regex. Designed for high recall; the Phase 3
# LLM in step T2 is the precision filter, and false positives self-suppress in
# discovery aggregation (documented in the v2 report's "Sampling design" section).
#
# Per-language stems (case-insensitive):
#   EN: programmer, developer, devs, software, web, IT, coder, frontend, backend,
#       full-stack, mobile, iOS, android, QA, tester, sysadmin, helpdesk, devops
#   DE: programmierer(in), entwickler(in), softwareentwicklung, webentwicklung,
#       anwendungsentwickler(in), fachinformatiker(in)
#   FR: développeur(se), programmeur(se), développement, informatique
#   ES: programador(a), desarrollador(a), desarrollo
#   IT: programmatore, sviluppatore, informatico
#   NL: ontwikkelaar
#
# Deliberately NOT in the regex: junior-marker words ("junior", "intern", "trainee",
# "Werkstudent", "Praktikum", "stagiaire", "tirocinio", "apprenti"). The seniority
# enum already filters junior records; adding these keywords would redundantly
# match retail/marketing/admin junior roles.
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


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Stage 1 — pending pile: role_category IS NULL
    pending: dict[int, dict] = {}
    role_total = 0
    role_assigned = 0
    with ROLE_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            role_total += 1
            if r.get("role_category"):
                role_assigned += 1
                continue
            pending[r["id"]] = r
    print(f"[role] total rows: {role_total:,}")
    print(f"[role] confidently assigned (heuristic): {role_assigned:,}")
    print(f"[role] LLM-pending (role_category=null): {len(pending):,}")

    # Stage 2 — intersect with lang_phase1 + apply quality filters
    candidates: list[dict] = []
    no_perjob = 0
    skipped_polluted = 0
    skipped_short = 0
    skipped_seniority = 0
    skipped_title = 0
    seen_in_lang: set[int] = set()

    with LANG_JSONL.open() as f:
        for line in f:
            lr = json.loads(line)
            jid = lr["id"]
            if jid not in pending:
                continue
            seen_in_lang.add(jid)
            if lr.get("polluted"):
                skipped_polluted += 1
                continue
            if (lr.get("chars") or 0) < 1500:
                skipped_short += 1
                continue
            seniority = lr.get("seniority")
            if seniority not in JUNIOR_SENIORITY:
                skipped_seniority += 1
                continue
            role_rec = pending[jid]
            title = role_rec.get("title") or ""
            if not TECH_TITLE_REGEX.search(title):
                skipped_title += 1
                continue
            candidates.append({
                "id": jid,
                "title": title,
                "seniority": seniority,
                "primary_lang": lr.get("primary_lang"),
                "chars": lr.get("chars"),
            })

    no_perjob = len(pending) - len(seen_in_lang)
    print(f"[filter] pending records w/o lang_phase1 entry: {no_perjob:,} (no per-job description)")
    print(f"[filter] pending ∩ lang_phase1: {len(seen_in_lang):,}")
    print(f"[filter] skipped polluted: {skipped_polluted:,}")
    print(f"[filter] skipped <1500 chars: {skipped_short:,}")
    print(f"[filter] skipped seniority not in {{internship,entry_level,associate,null}}: {skipped_seniority:,}")
    print(f"[filter] skipped title without tech keyword: {skipped_title:,}")
    print(f"[candidates] final pool: {len(candidates):,}")

    # Distributions over the candidate pool
    by_lang = Counter(c.get("primary_lang") or "(null)" for c in candidates)
    by_seniority = Counter(c.get("seniority") or "(null)" for c in candidates)

    print("\n[candidates] by primary_lang:")
    for lang, n in by_lang.most_common():
        pct = 100 * n / max(len(candidates), 1)
        print(f"  {lang}: {n} ({pct:.1f}%)")

    print("\n[candidates] by seniority:")
    seniority_order = ["internship", "entry_level", "associate", "(null)"]
    for s in seniority_order:
        if s in by_seniority:
            print(f"  {s}: {by_seniority[s]}")

    print("\n[candidates] seniority × language:")
    crosstab: dict[tuple[str, str], int] = defaultdict(int)
    for c in candidates:
        s = c.get("seniority") or "(null)"
        lang = c.get("primary_lang") or "(null)"
        crosstab[(s, lang)] += 1
    langs_present = sorted({lang for (_s, lang) in crosstab.keys()})
    header = f"  {'tier':<14}" + "".join(f" {lang:>5}" for lang in langs_present) + f" {'total':>7}"
    print(header)
    for s in seniority_order:
        row_total = 0
        cells = []
        for lang in langs_present:
            n = crosstab.get((s, lang), 0)
            row_total += n
            cells.append(f" {n:>5}" if n else f" {'.':>5}")
        if row_total > 0:
            print(f"  {s:<14}" + "".join(cells) + f" {row_total:>7}")

    # Random sample of titles (deterministic seed for reproducibility)
    print("\n[candidates] random sample of 30 titles:")
    random.seed(42)
    sample = random.sample(candidates, min(30, len(candidates)))
    for c in sample:
        lang = c.get("primary_lang") or "?"
        sen = c.get("seniority") or "(null)"
        print(f"  [{lang}/{sen:<14}] {c['title']}")

    # Write candidates JSONL
    with OUT_JSONL.open("w") as f:
        for c in candidates:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT_JSONL.relative_to(ROOT)} ({len(candidates):,} candidates)")


if __name__ == "__main__":
    sys.exit(main())
