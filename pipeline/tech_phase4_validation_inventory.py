"""Phase 4 increment 4 — build the held-out validation case inventory.

Produces 100 cases for hand-labelling, stratified across 4 strata that target
known coverage gaps + the senior baseline:

  S1 — Junior tech (held-out): role_category=null + junior seniority + title
       matches broader tech-keyword regex than T1 used. Tests vocabulary
       coverage on JDs the heuristic role-tagger missed.
  S2 — Non-EN local-language tech (held-out): primary_lang != 'en' + title
       matches tech keywords. Tests multilingual modality marker recall.
  S3 — Senior MNC control (held-out): senior seniority + role_category=null
       + title matches tech keywords. Heuristic-missed senior records — easier
       cases that should achieve high recall (validates baseline).
  S4 — Small-shop web-dev: description text mentions Laravel/WordPress/PHP/Vue/
       Symfony/Drupal/jQuery/Bootstrap (etc.). Targets the documented residual
       limitation (corpus under-represents small-shop web-dev). Pulls from full
       corpus regardless of seniority/language.

Records are HELD OUT — explicitly excluded if present in
`pipeline/data/tech_phase4/sample_v2_extended.jsonl` (the discovery sample).
This avoids the calibration-set leakage that hurt Phase 3 ([findings.md §16](../docs/findings.md)).

Common filters applied to all strata:
  - record exists in lang_phase1 (per-job description available)
  - polluted == false (per findings.md §11)
  - description rendered chars >= 1500 (drops nav-breadcrumb pattern)

Per-org cap (3 records max per organization within each stratum) prevents
template-duplication from biasing the validation set.

Reads:
  - pipeline/data/role_phase3/heuristic_classifications.jsonl
  - pipeline/data/lang_phase1/per_record_lang.jsonl
  - pipeline/data/tech_phase4/sample_v2_extended.jsonl  (discovery sample to exclude)
  - research/filtered_crawl/per_job/<id>.json (for description text in S4)

Writes:
  - pipeline/data/tech_phase4/validation_cases.jsonl  (gitignored)

Run from pipeline/ with venv active:

    python tech_phase4_validation_inventory.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from lang_detect import render_text

ROOT = Path(__file__).parent.parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
ROLE_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
DISCOVERY_SAMPLE = Path(__file__).parent / "data" / "tech_phase4" / "sample_v2_extended.jsonl"
OUT_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "validation_cases.jsonl"

SEED = 42
TARGET_PER_STRATUM = 25
MAX_PER_ORG_PER_STRATUM = 3
MIN_CHARS = 1500
JUNIOR_SENIORITY = {"internship", "entry_level", "associate", None}
SENIOR_SENIORITY = {"mid_senior", "senior", "director"}

# Broad tech-keyword regex for S1/S2/S3 — broader than T1's regex (used in Path B).
# Adds: engineer, ingénieur, architect, specialist, technician, technologist,
# administrator, support, plus generic IT/digital/data/cloud/automation tokens.
# Inclusive: false-positives self-suppress when the labeller (fresh chat) reads
# the description and finds no tech terms.
TECH_TITLE_REGEX_BROAD = re.compile(
    r"(?i)\b("
    # Programming / software / web (covers T1's set + broader)
    r"program(?:mer|ming)?|"
    r"develop(?:er|ment)?|devs?|software|web|IT|cod(?:er|ing)?|"
    r"frontend|front[\s-]end|backend|back[\s-]end|full[\s-]?stack|"
    r"mobile|iOS|android|QA|tester|sysadmin|helpdesk|devops|"
    # Broader engineering / architect / specialist titles
    r"engineer|ingénieur|architect|architecte|specialist|spezialist|spécialiste|"
    r"technician|technicien|techniker|technologist|"
    r"administrator|administrateur|administrator(?:in)?|"
    # Domain-specific tech
    r"data|cloud|infra(?:structure)?|database|cybersecurity|security|"
    r"automation|automatisation|automatisierung|"
    r"AI|ML|machine[\s-]?learning|deep[\s-]?learning|"
    # German
    r"programmierer(?:in)?|entwickler(?:in)?|softwareentwickl\w*|webentwickl\w*|"
    r"anwendungsentwickler(?:in)?|fachinformatiker(?:in)?|systemadministrator(?:in)?|"
    # French
    r"développeur(?:se)?|programmeur(?:se)?|développement|informatique|"
    # Spanish
    r"programador(?:a)?|desarrollador(?:a)?|desarrollo|"
    # Italian
    r"programmatore|sviluppatore|informatico|"
    # Dutch
    r"ontwikkelaar|programmeur"
    r")\b"
)

# S4 patterns — small-shop web-dev tech that the corpus under-represents.
# Search description text (not title) since these terms typically appear in
# stack lists or skill bullets, not titles.
SMALL_SHOP_PATTERNS = [
    (re.compile(r"(?i)\bLaravel\b"), "Laravel"),
    (re.compile(r"(?i)\bWord[Pp]ress\b"), "WordPress"),
    (re.compile(r"(?i)\bPHP\b(?!\s*\d)"), "PHP"),  # exclude "PHP 8" version specs which are noise
    (re.compile(r"(?i)\bVue(?:\.?js)?\b"), "Vue"),
    (re.compile(r"(?i)\bSymfony\b"), "Symfony"),
    (re.compile(r"(?i)\bDrupal\b"), "Drupal"),
    (re.compile(r"(?i)\bjQuery\b"), "jQuery"),
    (re.compile(r"(?i)\bBootstrap\b"), "Bootstrap"),
    (re.compile(r"(?i)\bCodeIgniter\b"), "CodeIgniter"),
    (re.compile(r"(?i)\bJoomla\b"), "Joomla"),
    (re.compile(r"(?i)\bShopify\b"), "Shopify"),
    (re.compile(r"(?i)\bMagento\b"), "Magento"),
]


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open() as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def _build_record_payload(jid: int, role_records: dict, lang_meta_map: dict, perjob: dict) -> dict | None:
    """Build the per-case dict written to validation_cases.jsonl."""
    role_rec = role_records.get(jid)
    lang_rec = lang_meta_map.get(jid)
    desc_html = perjob.get("description") or ""
    desc_text = render_text(desc_html)
    if len(desc_text) < MIN_CHARS:
        return None
    return {
        "id": jid,
        "title": (role_rec or {}).get("title") or perjob.get("title"),
        "stripped_title": (role_rec or {}).get("stripped_title"),
        "organization_name": (perjob.get("organization") or {}).get("name"),
        "seniority": (lang_rec or {}).get("seniority") or perjob.get("seniority"),
        "primary_lang": (lang_rec or {}).get("primary_lang"),
        "role_category": (role_rec or {}).get("role_category"),
        "description_chars": len(desc_text),
        "description_text": desc_text,
    }


def _load_perjob(jid: int) -> dict | None:
    path = PERJOB_DIR / f"{jid}.json"
    if not path.exists():
        return None
    try:
        with path.open() as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def _stratified_sample(
    candidate_ids: list[int],
    role_records: dict,
    lang_meta_map: dict,
    target_n: int,
    rng: random.Random,
    stratum_label: str,
    extra_fields_fn=None,
) -> list[dict]:
    """Random-sample up to `target_n` cases from `candidate_ids` with per-org cap.

    extra_fields_fn(record_payload) — optional callable that adds stratum-specific
    fields to the payload (e.g. matched terms for S4).
    """
    rng.shuffle(candidate_ids)
    picks: list[dict] = []
    by_org: dict[str, int] = defaultdict(int)
    for jid in candidate_ids:
        if len(picks) >= target_n:
            break
        perjob = _load_perjob(jid)
        if not perjob:
            continue
        rec = _build_record_payload(jid, role_records, lang_meta_map, perjob)
        if not rec:
            continue
        org = rec.get("organization_name") or "(unknown)"
        if by_org[org] >= MAX_PER_ORG_PER_STRATUM:
            continue
        rec["stratum"] = stratum_label
        if extra_fields_fn:
            extras = extra_fields_fn(rec)
            if extras is None:
                continue
            rec.update(extras)
        picks.append(rec)
        by_org[org] += 1
    return picks


def main() -> None:
    rng = random.Random(SEED)

    # -- Load all metadata in memory --
    role_records: dict[int, dict] = {r["id"]: r for r in _load_jsonl(ROLE_JSONL)}
    lang_meta_map: dict[int, dict] = {r["id"]: r for r in _load_jsonl(LANG_JSONL)}
    discovery_records = _load_jsonl(DISCOVERY_SAMPLE)
    discovery_ids: set[int] = {r["id"] for r in discovery_records}

    print(f"[load] role_records: {len(role_records):,}")
    print(f"[load] lang_meta:    {len(lang_meta_map):,}")
    print(f"[load] discovery sample (to exclude): {len(discovery_ids):,}")

    # -- Common eligibility filter --
    def is_eligible(jid: int, role_only: bool = False) -> bool:
        if jid in discovery_ids:
            return False
        if jid not in lang_meta_map:
            return False
        lm = lang_meta_map[jid]
        if lm.get("polluted"):
            return False
        if (lm.get("chars") or 0) < MIN_CHARS:
            return False
        if role_only and jid not in role_records:
            return False
        return True

    # -- Stratum 1: Junior tech (held-out) --
    s1_candidates: list[int] = []
    for jid, rr in role_records.items():
        if rr.get("role_category"):  # exclude tagged ones
            continue
        if not is_eligible(jid):
            continue
        seniority = lang_meta_map[jid].get("seniority")
        if seniority not in JUNIOR_SENIORITY:
            continue
        title = rr.get("title") or ""
        if not TECH_TITLE_REGEX_BROAD.search(title):
            continue
        s1_candidates.append(jid)
    print(f"[S1 junior tech] candidate pool: {len(s1_candidates):,}")
    s1 = _stratified_sample(
        s1_candidates, role_records, lang_meta_map, TARGET_PER_STRATUM, rng,
        stratum_label="junior_tech_holdout",
    )
    print(f"[S1 junior tech] picked: {len(s1)}")

    s_picked_ids = {r["id"] for r in s1}

    # -- Stratum 2: Non-EN local-language tech (held-out) --
    s2_candidates: list[int] = []
    for jid, rr in role_records.items():
        if jid in s_picked_ids:
            continue
        if not is_eligible(jid):
            continue
        if lang_meta_map[jid].get("primary_lang") == "en":
            continue
        title = rr.get("title") or ""
        if not TECH_TITLE_REGEX_BROAD.search(title):
            continue
        s2_candidates.append(jid)
    print(f"[S2 non-EN tech] candidate pool: {len(s2_candidates):,}")
    s2 = _stratified_sample(
        s2_candidates, role_records, lang_meta_map, TARGET_PER_STRATUM, rng,
        stratum_label="non_en_holdout",
    )
    print(f"[S2 non-EN tech] picked: {len(s2)}")

    s_picked_ids.update(r["id"] for r in s2)

    # -- Stratum 3: Senior MNC control (held-out, role_category=null) --
    s3_candidates: list[int] = []
    for jid, rr in role_records.items():
        if jid in s_picked_ids:
            continue
        if rr.get("role_category"):  # role-tagged → typically in discovery sample
            continue
        if not is_eligible(jid):
            continue
        seniority = lang_meta_map[jid].get("seniority")
        if seniority not in SENIOR_SENIORITY:
            continue
        title = rr.get("title") or ""
        if not TECH_TITLE_REGEX_BROAD.search(title):
            continue
        s3_candidates.append(jid)
    print(f"[S3 senior MNC] candidate pool: {len(s3_candidates):,}")
    s3 = _stratified_sample(
        s3_candidates, role_records, lang_meta_map, TARGET_PER_STRATUM, rng,
        stratum_label="senior_mnc_control",
    )
    print(f"[S3 senior MNC] picked: {len(s3)}")

    s_picked_ids.update(r["id"] for r in s3)

    # -- Stratum 4: Small-shop web-dev (any seniority/lang/role-tag) --
    # Pool: scan all eligible held-out records' descriptions for small-shop patterns.
    # Slightly slower step (~1-2 min for 21k records).
    s4_candidates: list[tuple[int, list[str]]] = []
    print(f"[S4 small-shop] scanning held-out records' descriptions ...")
    eligible_held_out: list[int] = []
    for jid in role_records.keys() | lang_meta_map.keys():  # union to catch records with desc but no role tag
        if jid in s_picked_ids:
            continue
        if not is_eligible(jid):
            continue
        eligible_held_out.append(jid)
    print(f"[S4 small-shop] eligible held-out records to scan: {len(eligible_held_out):,}")

    for i, jid in enumerate(eligible_held_out):
        if i and i % 5000 == 0:
            print(f"  scanned {i:,} / {len(eligible_held_out):,}")
        perjob = _load_perjob(jid)
        if not perjob:
            continue
        desc = render_text(perjob.get("description") or "")
        if len(desc) < MIN_CHARS:
            continue
        matches = []
        for pat, name in SMALL_SHOP_PATTERNS:
            if pat.search(desc):
                matches.append(name)
        if matches:
            s4_candidates.append((jid, matches))
    print(f"[S4 small-shop] candidate pool: {len(s4_candidates):,}")

    # Pick S4 with a custom callback that adds matched terms to the payload
    s4_ids = [c[0] for c in s4_candidates]
    s4_match_map = dict(s4_candidates)

    def s4_extras(rec: dict) -> dict | None:
        return {"matched_small_shop_terms": s4_match_map.get(rec["id"], [])}

    s4 = _stratified_sample(
        s4_ids, role_records, lang_meta_map, TARGET_PER_STRATUM, rng,
        stratum_label="small_shop_web_dev",
        extra_fields_fn=s4_extras,
    )
    print(f"[S4 small-shop] picked: {len(s4)}")

    # -- Combine & write --
    all_cases = s1 + s2 + s3 + s4
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_JSONL.open("w") as f:
        for r in all_cases:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {OUT_JSONL.relative_to(ROOT)} ({len(all_cases)} cases total)")

    # -- Summary distributions for sanity check --
    by_stratum = Counter(r["stratum"] for r in all_cases)
    by_lang = Counter(r.get("primary_lang") or "(null)" for r in all_cases)
    by_seniority = Counter(r.get("seniority") or "(null)" for r in all_cases)
    by_org = Counter(r.get("organization_name") or "(unknown)" for r in all_cases)

    print("\n[distribution] by stratum:")
    for s, n in sorted(by_stratum.items()):
        print(f"  {s:<24} {n}")
    print("\n[distribution] by primary_lang:")
    for lang, n in by_lang.most_common(10):
        print(f"  {lang}: {n}")
    print("\n[distribution] by seniority:")
    for s, n in by_seniority.most_common():
        print(f"  {s}: {n}")
    print(f"\n[distribution] distinct organizations: {len(by_org)}")
    print(f"  top 5 by case count: {dict(by_org.most_common(5))}")

    # S4-specific: which small-shop terms surfaced
    if s4:
        all_s4_terms = Counter()
        for r in s4:
            for t in r.get("matched_small_shop_terms", []):
                all_s4_terms[t] += 1
        print(f"\n[S4 small-shop] terms surfaced in picked cases:")
        for t, n in all_s4_terms.most_common():
            print(f"  {t}: {n}")


if __name__ == "__main__":
    sys.exit(main())
