"""Phase 9 increment 1 — stratified sampler for residency/sponsorship recon.

Reads:
- research/filtered_crawl/listing_pages/page-NNNN.json (listing API output, all
  pages)
- pipeline/data/lang_phase1/per_record_requires_languages.jsonl (Phase 1 output)
- pipeline/data/phase5/per_record_dedup_final.jsonl (Phase 5 dedup output)
- research/filtered_crawl/per_job/{id}.json (per-sampled-record description HTML)

Writes:
- pipeline/data/phase9/sample.jsonl (240 rows; schema per
  docs/investigation/phase9_briefing.md §2)

Stratification: Option A (country-bloc + seniority + work_mode). See briefing
§2.1 for stratum definitions. Eligible pool: canonical records (Phase 5
dedup_canonical_id IS NULL) with non-null primary_lang (Phase 1) and not
flagged polluted. Empty-description records stay in. Diversification: max 2
cases per organization_name per stratum. Random seed = 42.

For non-English records, an English MT block is added via deep-translator's
GoogleTranslator (truncated to 2500 chars, 0.3s pause between calls). The
original description_text remains the source of truth for labelling.

Issue: #51.

Run from project root, with venv active:
    pip install deep-translator
    python pipeline/phase9_sample.py [--dry-run]

--dry-run skips MT translation; emits description_text_mt_en=null for every
non-EN record. Use for verifying stratification before paying the MT cost.
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent.parent
LISTING_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_requires_languages.jsonl"
DEDUP_JSONL = Path(__file__).parent / "data" / "phase5" / "per_record_dedup_final.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "phase9"
OUT = OUT_DIR / "sample.jsonl"

SEED = 42
CASES_PER_STRATUM = 40
MAX_PER_ORG = 2
TRANSLATION_MAX_CHARS = 2500
TRANSLATION_PAUSE = 0.3

# Stratification keys
SENIOR_PLUS = {"mid_senior", "senior", "director", "vice_president", "cxo"}
JUNIOR = {"entry_level", "internship", "associate"}
DE_BLOC = {"Germany", "Austria", "Switzerland"}
UK_BLOC = {"United Kingdom", "Ireland"}

# Tier-4 = EU + EEA + CH + UK (32 countries). Canonical English names as used
# in listing API's searchable_locations field.
TIER4_COUNTRIES = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia",
    "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
    "Hungary", "Iceland", "Ireland", "Italy", "Latvia", "Liechtenstein",
    "Lithuania", "Luxembourg", "Malta", "Netherlands", "Norway", "Poland",
    "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
    "Switzerland", "United Kingdom",
}
COUNTRY_ALIAS = {
    "UK": "United Kingdom",
    "Czech Republic": "Czechia",
}

# URL host classification. Matched in priority order: workday > named_ats >
# linkedin > direct > other.
WORKDAY_PATTERNS = [
    re.compile(r"\.myworkdayjobs\.com$"),
    re.compile(r"\.myworkday\.com$"),
]
NAMED_ATS_PATTERNS = [
    re.compile(r"\.smartrecruiters\.com$"),
    re.compile(r"\.greenhouse\.io$"),
    re.compile(r"\.lever\.co$"),
    re.compile(r"\.workable\.com$"),
    re.compile(r"\.softgarden\.io$"),
    re.compile(r"\.teamtailor\.com$"),
    re.compile(r"\.personio\.com$"),
    re.compile(r"\.personio\.de$"),
    # Added after dry-run inspection (issue #51): real ATSes initially
    # landing in `other` or `direct` because their hosts aren't on the
    # original named-ATS list.
    re.compile(r"\.successfactors\.com$"),
    re.compile(r"\.successfactors\.eu$"),
    re.compile(r"\.csod\.com$"),
    re.compile(r"\.hibob\.com$"),
    re.compile(r"\.ashbyhq\.com$"),
]
LINKEDIN_PATTERN = re.compile(r"\.linkedin\.com$")

# Multilingual subdomain tokens for "direct" (company's own careers page).
# Sourced from cross-LLM review (ChatGPT + Gemini, see issue #51 thread).
# All ASCII / lowercase; subdomains are ASCII even on non-Latin-script sites.
DIRECT_SUBDOMAIN_TOKENS = {
    # English
    "careers", "career", "jobs", "job", "recruitment", "recruiting",
    "vacancies", "vacancy", "hiring", "hire", "workwithus", "joinus",
    "opportunities", "talent", "talenthub", "talentnetwork", "apply",
    # German
    "karriere", "karrieren", "stellen", "stellenangebote", "beruf",
    "berufe", "bewerbung", "bewerbungen", "mitarbeit",
    # French
    "carrieres", "carriere", "emploi", "emplois", "recrutement",
    "recrutements", "talents", "opportunites", "rejoigneznous", "postes",
    # Italian
    "lavoro", "lavori", "lavora", "lavoraconnoi", "selezione",
    "assunzioni", "talenti", "posizioni",
    # Spanish
    "carreras", "carrera", "empleo", "empleos", "trabajos", "trabajo",
    "reclutamiento", "seleccion", "talento", "oportunidades",
    "trabajaconnosotros",
    # Dutch
    "vacatures", "vacature", "werkenbij", "werving",
    # Polish
    "kariera", "kariery", "praca", "prace", "rekrutacja", "ofertypracy",
    "dolaczdonas",
    # Czech
    "volnamista", "nabor",
    # Hungarian
    "karrier", "allas", "allasok", "toborzas", "munka",
    # Portuguese
    "carreiras", "trabalheconosco", "vagas", "trabalha",
    # Romanian
    "cariere", "joburi", "recrutare", "angajari",
    # Greek (transliterated; subdomains are ASCII)
    "karieres", "theseis", "proslipseis", "proslipsis", "ergasia",
    # Swedish
    "karriar", "karriarer", "jobb", "ledigajobb", "rekrytering",
    # Danish
    "ledigestillinger", "rekruttering", "sokjob",
    # Norwegian
    "stillinger", "soknad",
    # Finnish
    "ura", "urat", "tyopaikat", "rekry", "rekrytointi", "avoimettyopaikat",
}
# Anchored at host start; separator after the token is `.` or `-`
# (catches `careers.example.com` and `rejoignez-nous.totalenergies.fr`).
# Sorted by length desc so longer tokens win over shorter prefixes.
_DIRECT_TOKEN_GROUP = "|".join(
    re.escape(t) for t in sorted(DIRECT_SUBDOMAIN_TOKENS, key=len, reverse=True)
)
DIRECT_REGEX = re.compile(rf"^({_DIRECT_TOKEN_GROUP})[\.\-]", re.IGNORECASE)


def classify_url_host(url: str | None) -> str:
    """Bucket the apply-URL host into one of five categories.

    Match order: workday > named_ats > linkedin > direct > other.
    Returns 'other' for empty/malformed URLs.
    """
    if not url:
        return "other"
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return "other"
    if not host:
        return "other"
    for rx in WORKDAY_PATTERNS:
        if rx.search(host):
            return "workday"
    for rx in NAMED_ATS_PATTERNS:
        if rx.search(host):
            return "named_ats"
    if LINKEDIN_PATTERN.search(host):
        return "linkedin"
    if DIRECT_REGEX.search(host):
        return "direct"
    return "other"


def tier4_countries_in(searchable_locations: list[str] | None) -> list[str]:
    """Extract Tier-4 country names from `searchable_locations`.

    `searchable_locations` mixes 'City, Country', bare-country, and 'Europe'
    meta-tag entries. We take the post-comma portion of each entry (or the
    whole entry if no comma) and filter to TIER4_COUNTRIES (after alias
    normalization). Result is sorted/unique.
    """
    if not searchable_locations:
        return []
    out = set()
    for loc in searchable_locations:
        candidate = loc.split(",")[-1].strip()
        canonical = COUNTRY_ALIAS.get(candidate, candidate)
        if canonical in TIER4_COUNTRIES:
            out.add(canonical)
    return sorted(out)


def stratum_of(rec: dict) -> str | None:
    """Assign a record to one of strata 1-5, lowest-numbered wins. None if no match."""
    work_mode = rec.get("work_mode")
    if work_mode == "remote":
        return "remote"
    if work_mode != "on_site":
        return None
    seniority = rec.get("seniority")
    countries = set(rec["searchable_locations_tier4"])
    if seniority in SENIOR_PLUS:
        if countries & DE_BLOC:
            return "on_site_senior_de_bloc"
        if countries & UK_BLOC:
            return "on_site_senior_uk_bloc"
        if countries:
            return "on_site_senior_rest_tier4"
        return None
    if seniority in JUNIOR:
        return "on_site_junior_template"
    return None


# Description rendering (lifted from years_phase2_borderline_v2.py)
_BLOCK_BOUNDARY = re.compile(
    r"</p\s*>|<br\s*/?>|</?h[1-6]\s*>|</li\s*>|</?div\s*>",
    re.IGNORECASE,
)
_HTML_TAG = re.compile(r"<[^>]+>")
_WS_INLINE = re.compile(r"[ \t]+")


def render_with_paragraphs(html: str | None) -> str:
    if not html:
        return ""
    s = _BLOCK_BOUNDARY.sub("\n", html)
    s = _HTML_TAG.sub(" ", s)
    s = html_lib.unescape(s)
    lines = [_WS_INLINE.sub(" ", ln).strip() for ln in s.split("\n")]
    lines = [ln for ln in lines if ln]
    return "\n\n".join(lines)


def draw_with_diversification(
    pool: list[dict],
    n: int,
    max_per_org: int,
    rng: random.Random,
) -> tuple[list[dict], dict]:
    """Sample up to `n` records from `pool`, max `max_per_org` per organization_name."""
    shuffled = list(pool)
    rng.shuffle(shuffled)
    out = []
    per_org = Counter()
    for rec in shuffled:
        if len(out) >= n:
            break
        org = rec.get("organization_name") or ""
        if per_org[org] >= max_per_org:
            continue
        out.append(rec)
        per_org[org] += 1
    info = {
        "target": n,
        "filled": len(out),
        "pool_size": len(pool),
        "distinct_orgs_in_sample": len(per_org),
        "top_orgs": per_org.most_common(5),
    }
    return out, info


def load_phase1() -> dict[int, dict]:
    out = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = r
    return out


def load_phase5() -> dict[int, dict]:
    out = {}
    with DEDUP_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = r
    return out


def iter_listings():
    for p in sorted(LISTING_DIR.glob("page-*.json")):
        d = json.loads(p.read_text())
        yield from d["results"]["jobs"]


def build_eligible_pool(phase1: dict, phase5: dict) -> list[dict]:
    out = []
    seen_ids: set[int] = set()
    for j in iter_listings():
        jid = j["id"]
        # Dedupe: the listing crawl has time-based pagination overlap that
        # can yield the same id in two consecutive page-*.json files.
        # Without this, the sampler can emit the same record twice in a
        # single stratum (caught during Phase 9 labelling: id 74521660).
        if jid in seen_ids:
            continue
        seen_ids.add(jid)
        p1 = phase1.get(jid)
        p5 = phase5.get(jid)
        if not p1 or not p5:
            continue
        if p5.get("dedup_canonical_id") is not None:
            continue
        if not p1.get("primary_lang"):
            continue
        if p1.get("polluted"):
            continue
        rec = {
            "id": jid,
            "title": j.get("title") or "",
            "organization_name": (j.get("organization") or {}).get("name") or "",
            "seniority": j.get("seniority"),
            "work_mode": j.get("work_mode"),
            "url": j.get("url") or "",
            "primary_lang": p1["primary_lang"],
            "requires_languages": p1.get("requires_languages") or [],
            "url_host_class": classify_url_host(j.get("url")),
            "searchable_locations_tier4": tier4_countries_in(j.get("searchable_locations") or []),
        }
        out.append(rec)
    return out


def load_per_job_description(jid: int) -> str:
    fp = PERJOB_DIR / f"{jid}.json"
    if not fp.exists():
        return ""
    try:
        d = json.loads(fp.read_text())
    except Exception:
        return ""
    return render_with_paragraphs(d.get("description"))


def translate_to_en(text: str) -> str | None:
    from deep_translator import GoogleTranslator
    if not text:
        return None
    trimmed = text[:TRANSLATION_MAX_CHARS]
    try:
        result = GoogleTranslator(source="auto", target="en").translate(trimmed)
        time.sleep(TRANSLATION_PAUSE)
        return result or None
    except Exception as e:
        print(f"    MT failed: {e}", file=sys.stderr)
        time.sleep(TRANSLATION_PAUSE)
        return None


STRATA_1_TO_5 = [
    "remote",
    "on_site_senior_de_bloc",
    "on_site_senior_uk_bloc",
    "on_site_senior_rest_tier4",
    "on_site_junior_template",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="Skip MT translation; emit description_text_mt_en=null for non-EN records")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading Phase 1 + Phase 5 outputs...")
    phase1 = load_phase1()
    phase5 = load_phase5()
    print(f"  Phase 1: {len(phase1):,} records")
    print(f"  Phase 5: {len(phase5):,} records")

    print("Building eligible pool from listings...")
    eligible = build_eligible_pool(phase1, phase5)
    print(f"  Eligible pool: {len(eligible):,} records "
          "(canonicals/singletons, non-polluted, primary_lang detected)")

    print("Assigning strata 1-5...")
    by_stratum: dict[str, list[dict]] = defaultdict(list)
    for rec in eligible:
        s = stratum_of(rec)
        if s:
            by_stratum[s].append(rec)
    for s in STRATA_1_TO_5:
        print(f"  {s}: {len(by_stratum[s]):,} eligible")

    print(f"\nDrawing {CASES_PER_STRATUM} from each stratum (seed={SEED}, max_per_org={MAX_PER_ORG})...")
    sampled: list[dict] = []
    for i, s in enumerate(STRATA_1_TO_5):
        rng = random.Random(SEED + i)
        drawn, info = draw_with_diversification(
            by_stratum[s], CASES_PER_STRATUM, MAX_PER_ORG, rng,
        )
        for rec in drawn:
            rec_out = dict(rec)
            rec_out["stratum"] = s
            sampled.append(rec_out)
        print(f"  {s}: drew {info['filled']}/{info['target']} "
              f"({info['distinct_orgs_in_sample']} distinct orgs)")

    print(f"\nDrawing random_control from full eligible pool (seed={SEED + 999})...")
    rng6 = random.Random(SEED + 999)
    drawn6, info6 = draw_with_diversification(
        eligible, CASES_PER_STRATUM, MAX_PER_ORG, rng6,
    )
    sampled_ids_so_far = {r["id"] for r in sampled}
    collisions = [r["id"] for r in drawn6 if r["id"] in sampled_ids_so_far]
    for rec in drawn6:
        rec_out = dict(rec)
        rec_out["stratum"] = "random_control"
        sampled.append(rec_out)
    print(f"  random_control: drew {info6['filled']}/{info6['target']} "
          f"({info6['distinct_orgs_in_sample']} distinct orgs)")
    print(f"  collisions with strata 1-5: {len(collisions)}"
          + (f" (IDs: {collisions})" if collisions else ""))

    print(f"\nTotal sampled: {len(sampled)}")

    print("\nRendering descriptions"
          + (" (--dry-run: skipping MT)" if args.dry_run else " + MT translating non-EN records") + "...")
    mt_count = 0
    missing_perjob = 0
    for i, rec in enumerate(sampled):
        text = load_per_job_description(rec["id"])
        if not text:
            missing_perjob += 1
        rec["description_chars"] = len(text)
        rec["description_text"] = text
        if rec["primary_lang"] != "en" and text and not args.dry_run:
            rec["description_text_mt_en"] = translate_to_en(text)
            mt_count += 1
        else:
            rec["description_text_mt_en"] = None
        if (i + 1) % 20 == 0:
            print(f"  ...{i + 1}/{len(sampled)} processed")
    if not args.dry_run:
        print(f"  MT translated: {mt_count}")
    print(f"  Missing per-job files: {missing_perjob}")

    print(f"\nWriting {OUT}...")
    field_order = [
        "id", "stratum", "title", "organization_name", "seniority",
        "work_mode", "primary_lang", "requires_languages", "url",
        "url_host_class", "searchable_locations_tier4", "description_chars",
        "description_text", "description_text_mt_en",
    ]
    with OUT.open("w") as f:
        for rec in sampled:
            row = {k: rec.get(k) for k in field_order}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"  Done. {len(sampled)} rows written.")


if __name__ == "__main__":
    main()
