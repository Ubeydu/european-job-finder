"""Data-claims audit — verify 15 documented claims against the full Tier-4 corpus.

Read-only mechanical counting. For each claim documented in `data-fields.md` /
`findings.md`, run an aggregation against the corpus and confirm whether the
claim holds. No analysis, no recommendations.

Stdlib only. Run from project root:

    python3 research/data_claims_audit.py

Outputs:
  - docs/investigation/data_claims_audit.md   (the report)

Inputs:
  - research/filtered_crawl/listing_pages/page-XXXX.json — listing-level fields
  - research/filtered_crawl/per_job/{id}.json            — per-job fields + description HTML
  - pipeline/data/lang_phase1/per_record_requires_languages.jsonl   (Phase 1)
  - pipeline/data/role_phase3/heuristic_classifications.jsonl       (Phase 3 heuristic only)
  - pipeline/data/phase5/per_record_dedup_final.jsonl               (Phase 5)
  - pipeline/tech_vocabulary.py                                     (TECH_TERMS for check 14)
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).parent.parent
LISTINGS_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LANG_JSONL = ROOT / "pipeline" / "data" / "lang_phase1" / "per_record_requires_languages.jsonl"
ROLE_JSONL = ROOT / "pipeline" / "data" / "role_phase3" / "heuristic_classifications.jsonl"
DEDUP_JSONL = ROOT / "pipeline" / "data" / "phase5" / "per_record_dedup_final.jsonl"
REPORT = ROOT / "docs" / "investigation" / "data_claims_audit.md"
SEED = 42

POLLUTION_THRESHOLD = 30_000


# --------------------------------------------------------------------------- #
#  HTML stripping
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


def jsonl_load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out: list[dict] = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


# --------------------------------------------------------------------------- #
#  Load corpora
# --------------------------------------------------------------------------- #

def load_listings() -> dict[int, dict]:
    """Concat all listing pages; dedupe by id (last-write wins)."""
    listings: dict[int, dict] = {}
    files = sorted(LISTINGS_DIR.glob("page-*.json"))
    for fp in files:
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        for job in (d.get("results") or {}).get("jobs") or []:
            jid = job.get("id")
            if jid is None:
                continue
            listings[int(jid)] = job
    return listings


def load_perjob_meta() -> tuple[dict[int, dict], int, int]:
    """For each per-job JSON: rendered desc length + per-job-only fields.

    Returns: (meta_by_id, total_files_scanned, null_records)
    """
    meta: dict[int, dict] = {}
    files = sorted(PERJOB_DIR.glob("*.json"))
    null_count = 0
    for fp in files:
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        if d is None:
            null_count += 1
            continue
        try:
            jid = int(d.get("id") or fp.stem)
        except (TypeError, ValueError):
            continue
        desc_html = d.get("description") or ""
        desc_text = strip_html(desc_html)
        meta[jid] = {
            "desc_chars": len(desc_text),
            "has_desc_html": bool(desc_html),
            "postedAt": d.get("postedAt"),
            "expiresAt": d.get("expiresAt"),
            "closedAt": d.get("closedAt"),
            "description_html_len": len(desc_html),
        }
    return meta, len(files), null_count


# --------------------------------------------------------------------------- #
#  Checks
# --------------------------------------------------------------------------- #

def pct(n: int, d: int) -> str:
    return f"{(n / d * 100):.1f}%" if d else "—"


def check_coverage(listings: dict, perjob: dict) -> list[dict]:
    rows: list[dict] = []
    n_list = len(listings)

    # Check 1 — location_details[].area_type='locality' populated
    n = sum(
        1 for j in listings.values()
        if any((ld.get("area_type") == "locality") for ld in (j.get("location_details") or []))
    )
    rows.append({
        "n": 1,
        "field": "location_details has ≥1 area_type='locality'",
        "claim": "implicit (T11 radius slider depends on it)",
        "actual": f"{n:,} / {n_list:,} = {pct(n, n_list)}",
        "verdict": "✅ high coverage" if (n / n_list) >= 0.95 else "ambiguous",
        "notes": "no quantitative claim documented; reporting actual",
    })

    # Check 2 — seniority populated
    n = sum(1 for j in listings.values() if j.get("seniority") is not None)
    actual_pct = n / n_list * 100 if n_list else 0
    rows.append({
        "n": 2,
        "field": "seniority populated",
        "claim": "90.7%",
        "actual": f"{n:,} / {n_list:,} = {pct(n, n_list)}",
        "verdict": "✅" if abs(actual_pct - 90.7) <= 2.0 else "❌",
        "notes": f"delta vs claim: {actual_pct - 90.7:+.1f}pp",
    })

    # Check 3 — work_mode populated + distribution
    work_mode_dist = Counter(j.get("work_mode") for j in listings.values())
    n = sum(v for k, v in work_mode_dist.items() if k is not None)
    actual_pct = n / n_list * 100 if n_list else 0
    hybrid_count = work_mode_dist.get("hybrid", 0)
    on_site_count = work_mode_dist.get("on_site", 0)
    remote_count = work_mode_dist.get("remote", 0)
    null_count = work_mode_dist.get(None, 0)
    rows.append({
        "n": 3,
        "field": "work_mode populated",
        "claim": "97.4%; hybrid not observed",
        "actual": (
            f"populated: {n:,} / {n_list:,} = {pct(n, n_list)}; "
            f"distribution: on_site={on_site_count:,}, remote={remote_count:,}, "
            f"hybrid={hybrid_count:,}, null={null_count:,}"
        ),
        "verdict": "✅ pop-rate; ❌ hybrid claim" if (
            abs(actual_pct - 97.4) <= 2.0 and hybrid_count > 0
        ) else (
            "✅" if abs(actual_pct - 97.4) <= 2.0 and hybrid_count == 0 else "❌"
        ),
        "notes": (
            f"pop delta: {actual_pct - 97.4:+.1f}pp; hybrid present: {hybrid_count} records "
            f"(claim said not observed in 1000-job sample)"
        ),
    })

    # Check 4 — compensation_amount_min_cents populated
    n = sum(
        1 for j in listings.values() if j.get("compensation_amount_min_cents") is not None
    )
    actual_pct = n / n_list * 100 if n_list else 0
    rows.append({
        "n": 4,
        "field": "compensation_amount_min_cents populated",
        "claim": "21.7%",
        "actual": f"{n:,} / {n_list:,} = {pct(n, n_list)}",
        "verdict": "✅" if abs(actual_pct - 21.7) <= 2.0 else "❌",
        "notes": f"delta vs claim: {actual_pct - 21.7:+.1f}pp",
    })

    # Check 5 — skills non-empty list
    n = sum(1 for j in listings.values() if (j.get("skills") or []))
    actual_pct = n / n_list * 100 if n_list else 0
    rows.append({
        "n": 5,
        "field": "skills (non-empty list)",
        "claim": "79.4%",
        "actual": f"{n:,} / {n_list:,} = {pct(n, n_list)}",
        "verdict": "✅" if abs(actual_pct - 79.4) <= 2.0 else "❌",
        "notes": f"delta vs claim: {actual_pct - 79.4:+.1f}pp",
    })

    # Check 6 — postedAt / expiresAt / closedAt populated
    n_per = len(perjob)
    posted = sum(1 for m in perjob.values() if m.get("postedAt"))
    expires = sum(1 for m in perjob.values() if m.get("expiresAt"))
    closed = sum(1 for m in perjob.values() if m.get("closedAt"))
    rows.append({
        "n": 6,
        "field": "postedAt / expiresAt / closedAt populated (per-job corpus)",
        "claim": "varies / varies / rarely (never quantified)",
        "actual": (
            f"postedAt: {posted:,} ({pct(posted, n_per)}); "
            f"expiresAt: {expires:,} ({pct(expires, n_per)}); "
            f"closedAt: {closed:,} ({pct(closed, n_per)})"
        ),
        "verdict": "ambiguous (no number claimed)",
        "notes": f"denominator: {n_per:,} per-job records",
    })

    return rows


def check_consistency(listings: dict, perjob: dict, lang_by_id: dict, dedup_by_id: dict) -> list[dict]:
    rows: list[dict] = []

    # Check 7 — has_description ↔ non-empty description text
    has_desc_true_empty = 0
    has_desc_false_nonempty = 0
    has_desc_true_count = 0
    for jid, j in listings.items():
        hd = j.get("has_description")
        if hd is True:
            has_desc_true_count += 1
        m = perjob.get(jid)
        if m is None:
            continue
        if hd is True and m["desc_chars"] == 0:
            has_desc_true_empty += 1
        elif hd is False and m["desc_chars"] > 0:
            has_desc_false_nonempty += 1
    rows.append({
        "n": 7,
        "claim": "has_description=True ↔ desc text non-empty (perfect)",
        "actual": (
            f"has_description=True AND desc_chars=0: {has_desc_true_empty}; "
            f"has_description=False AND desc_chars>0: {has_desc_false_nonempty}"
        ),
        "verdict": (
            "✅" if (has_desc_true_empty == 0 and has_desc_false_nonempty == 0) else "❌"
        ),
        "notes": (
            "joined listings ↔ per_job by id; only records present in both corpora counted; "
            "per-job corpus only fetched for has_description=True listings, so most "
            "has_description=False listings have no per-job match (excluded from this check)"
        ),
    })

    # Check 8 — polluted ↔ desc rendered text >= 30k chars
    flagged_under = 0
    unflagged_over = 0
    for jid, m in perjob.items():
        info = lang_by_id.get(jid) or {}
        polluted = bool(info.get("polluted"))
        chars = m["desc_chars"]
        if polluted and chars < POLLUTION_THRESHOLD:
            flagged_under += 1
        if (not polluted) and chars >= POLLUTION_THRESHOLD:
            unflagged_over += 1
    rows.append({
        "n": 8,
        "claim": "polluted ↔ desc rendered text ≥ 30,000 chars (perfect)",
        "actual": (
            f"flagged_polluted AND chars<30k: {flagged_under}; "
            f"NOT flagged AND chars≥30k: {unflagged_over}"
        ),
        "verdict": "✅" if (flagged_under == 0 and unflagged_over == 0) else "❌",
        "notes": (
            "lang phase1 'polluted' flag joined to per-job desc-char count; "
            f"both populations should be 0 per findings.md §11"
        ),
    })

    # Check 9 — dedup_canonical_id integrity (every non-null canonical_id must be a valid record id)
    all_ids = set(perjob.keys()) | set(listings.keys()) | set(dedup_by_id.keys())
    bad = 0
    bad_examples: list[int] = []
    for jid, row in dedup_by_id.items():
        cid = row.get("dedup_canonical_id")
        if cid is None:
            continue
        if int(cid) not in all_ids:
            bad += 1
            if len(bad_examples) < 5:
                bad_examples.append(int(cid))
    rows.append({
        "n": 9,
        "claim": "dedup_canonical_id refers to a record present in the corpus (orphans = 0)",
        "actual": f"orphans: {bad}" + (f" (e.g. {bad_examples})" if bad_examples else ""),
        "verdict": "✅" if bad == 0 else "❌",
        "notes": (
            "checked dedup_canonical_id ∈ (per_job ∪ listings ∪ dedup-rows); "
            f"total records with non-null canonical_id: "
            f"{sum(1 for r in dedup_by_id.values() if r.get('dedup_canonical_id') is not None):,}"
        ),
    })

    # Check 10 — requires_languages=['uncertain'] correlates with empty/polluted
    uncertain_total = 0
    uncertain_empty_or_polluted = 0
    for jid, info in lang_by_id.items():
        rl = info.get("requires_languages") or []
        if rl == ["uncertain"]:
            uncertain_total += 1
            polluted = bool(info.get("polluted"))
            chars_phase1 = info.get("chars", None)
            chars_perjob = (perjob.get(jid) or {}).get("desc_chars", 0)
            chars = chars_phase1 if isinstance(chars_phase1, int) else chars_perjob
            if polluted or chars < 100:
                uncertain_empty_or_polluted += 1
    rows.append({
        "n": 10,
        "claim": "requires_languages=['uncertain'] records are empty/polluted (cross-tab)",
        "actual": (
            f"{uncertain_empty_or_polluted:,} / {uncertain_total:,} = "
            f"{pct(uncertain_empty_or_polluted, uncertain_total)} of uncertain records "
            f"are polluted or have <100 chars"
        ),
        "verdict": "ambiguous (no numeric threshold claimed)",
        "notes": "expected high but not necessarily 100% — reporting actual",
    })

    return rows


def check_enums(listings: dict) -> list[dict]:
    rows: list[dict] = []

    # Check 11 — organization.topics distinct values
    topics_seen: Counter = Counter()
    for j in listings.values():
        for t in ((j.get("organization") or {}).get("topics") or []):
            topics_seen[t] += 1
    expected = {"Corporate", "Start & Scale-Ups", "Imagine Top Choice"}
    actual_set = set(topics_seen.keys())
    rows.append({
        "n": 11,
        "claim": "organization.topics distinct values: exactly 3 (Corporate / Start & Scale-Ups / Imagine Top Choice)",
        "actual": (
            f"{len(actual_set)} distinct values: "
            + "; ".join(f"{k}: {v}" for k, v in topics_seen.most_common())
        ),
        "verdict": "✅" if actual_set == expected else "❌",
        "notes": (
            f"missing from actual: {expected - actual_set}; "
            f"extra in actual: {actual_set - expected}"
        ),
    })

    # Check 12 — seniority distinct values: 8 enum values
    seniority_seen: Counter = Counter()
    for j in listings.values():
        s = j.get("seniority")
        if s is not None:
            seniority_seen[s] += 1
    expected_sen = {
        "entry_level", "associate", "mid_senior", "senior",
        "director", "vice_president", "cxo", "internship",
    }
    actual_sen = set(seniority_seen.keys())
    rows.append({
        "n": 12,
        "claim": "seniority distinct values: 8 enum values",
        "actual": (
            f"{len(actual_sen)} distinct values: "
            + ", ".join(f"{k}={v:,}" for k, v in seniority_seen.most_common())
        ),
        "verdict": "✅" if actual_sen == expected_sen else "❌",
        "notes": (
            f"missing: {expected_sen - actual_sen}; "
            f"extra: {actual_sen - expected_sen}"
        ),
    })

    # Check 13 — location_details[].area_type distinct values
    area_types: Counter = Counter()
    for j in listings.values():
        for ld in (j.get("location_details") or []):
            at = ld.get("area_type")
            if at is not None:
                area_types[at] += 1
            else:
                area_types["(null)"] += 1
    rows.append({
        "n": 13,
        "claim": "location_details[].area_type distinct values (no claim documented)",
        "actual": (
            f"{len(area_types)} distinct values: "
            + ", ".join(f"{k}={v:,}" for k, v in area_types.most_common())
        ),
        "verdict": "ambiguous (no claim)",
        "notes": "reporting actual; T11 radius slider needs 'locality' coverage",
    })

    return rows


# --------------------------------------------------------------------------- #
#  Check 14 — TECH_TERMS spot-check
# --------------------------------------------------------------------------- #

# A focused candidate list of well-known terms that *might* be missing from
# TECH_TERMS — used for an empirical missing-term check on 30 random
# tech-containing descriptions. Expanded from common ML / web / cloud / data
# vocabulary.
CANDIDATE_TERMS = [
    "FastAPI", "Pydantic", "Flask", "Django", "Streamlit", "Gradio",
    "TensorFlow", "PyTorch", "Keras", "Hugging Face", "HuggingFace", "MLflow",
    "scikit-learn", "sklearn", "pandas", "NumPy", "SciPy", "Matplotlib",
    "Tailwind", "Bootstrap", "jQuery", "Webpack", "Vite", "Babel",
    "Svelte", "SvelteKit", "Nuxt", "NestJS", "Astro", "Solid.js", "Remix",
    "GraphQL", "gRPC", "OpenAPI", "Swagger", "OAuth", "JWT", "OpenID", "SAML",
    "BigQuery", "Snowflake", "Databricks", "Cloud Run", "Lambda", "ECS", "EKS",
    "Airflow", "dbt", "Spark", "Hadoop", "Apache Beam", "Flink", "Dataflow",
    "RabbitMQ", "ActiveMQ", "Pulsar", "NATS",
    "Laravel", "Symfony", "WordPress", "Drupal", "Eloquent", "Composer",
    "Vue", "Pinia", "Vuex", "Inertia",
    "GitLab", "Bitbucket", "ArgoCD", "Spinnaker",
    "Datadog", "Grafana", "Prometheus", "New Relic", "Sentry",
    "Cassandra", "ScyllaDB", "DynamoDB", "Redis", "MongoDB",
    "Kafka", "Kinesis",
    "TypeScript", "JavaScript", "Rust", "Go", "C++", "C#", "Java",
]


def tech_spot_check(perjob: dict) -> dict:
    """Run a 30-record eyeball pass for tech terms not in canonical TECH_TERMS."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    try:
        from tech_vocabulary import TECH_TERMS  # type: ignore
    except Exception as e:
        return {"error": f"could not import tech_vocabulary: {e}"}

    canonical_lc: set[str] = set()
    for entry in TECH_TERMS:
        canonical_lc.add(entry["name"].lower())
        for a in entry.get("aliases", []) or []:
            canonical_lc.add(a.lower())

    candidate_status: list[tuple[str, bool]] = []
    for t in CANDIDATE_TERMS:
        candidate_status.append((t, t.lower() in canonical_lc))

    candidates_missing = [t for t, in_canon in candidate_status if not in_canon]

    rng = random.Random(SEED)
    eligible_ids = [jid for jid, m in perjob.items() if m["desc_chars"] >= 200]
    sample_n = min(30, len(eligible_ids))
    sample_ids = rng.sample(eligible_ids, sample_n)

    found_in_sample: Counter = Counter()
    sample_lengths: list[int] = []
    for jid in sample_ids:
        fp = PERJOB_DIR / f"{jid}.json"
        try:
            d = json.loads(fp.read_text())
        except Exception:
            continue
        text = strip_html(d.get("description") or "")
        sample_lengths.append(len(text))
        text_lc = text.lower()
        for t in candidates_missing:
            if t.lower() in text_lc:
                found_in_sample[t] += 1

    return {
        "tech_terms_count": len(TECH_TERMS),
        "candidate_count": len(CANDIDATE_TERMS),
        "candidates_already_in_canonical": sum(
            1 for _, in_canon in candidate_status if in_canon
        ),
        "candidates_missing_from_canonical": candidates_missing,
        "sample_size": sample_n,
        "found_in_sample": dict(found_in_sample.most_common()),
    }


def check_role_distribution(listings: dict, role_by_id: dict) -> dict:
    """Check 15 — role_top_level distribution for the heuristic-classified subset."""
    if not role_by_id:
        return {"error": "Phase 3 heuristic output not present"}
    by_top: Counter = Counter()
    by_leaf: Counter = Counter()
    for jid, row in role_by_id.items():
        rc = row.get("role_category")
        if not isinstance(rc, list) or len(rc) < 1:
            continue
        top = rc[0]
        leaf = rc[1] if len(rc) > 1 else None
        by_top[top] += 1
        by_leaf[(top, leaf)] += 1
    expected_top = set(range(1, 23))  # categories 1..22
    actual_top = set(by_top.keys())
    return {
        "n_classified": len(role_by_id),
        "n_listings": len(listings),
        "coverage_pct": pct(len(role_by_id), len(listings)),
        "distinct_top_levels": len(actual_top),
        "missing_top_levels": sorted(expected_top - actual_top),
        "extra_top_levels": sorted(actual_top - expected_top),
        "low_count_top_levels": sorted(t for t, c in by_top.items() if c < 10),
        "distribution": dict(sorted(by_top.items())),
    }


# --------------------------------------------------------------------------- #
#  Report writer
# --------------------------------------------------------------------------- #

def write_report(
    listings_count: int,
    perjob_count: int,
    perjob_files: int,
    perjob_nulls: int,
    coverage_rows: list[dict],
    consistency_rows: list[dict],
    enum_rows: list[dict],
    tech_check: dict,
    role_check: dict,
) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    all_rows = coverage_rows + consistency_rows + enum_rows
    pass_count = sum(1 for r in all_rows if str(r.get("verdict", "")).startswith("✅"))
    fail_count = sum(1 for r in all_rows if "❌" in str(r.get("verdict", "")))
    ambig_count = sum(1 for r in all_rows if str(r.get("verdict", "")).startswith("ambiguous"))

    role_pass = (
        role_check.get("missing_top_levels") == [] and "error" not in role_check
    )

    out: list[str] = []
    out.append("# Data-claims audit\n")
    out.append(
        "Mechanical verification of 15 documented claims about the Tier-4 corpus, run "
        "against the full data layer (listings + per-job descriptions + Phase 1 / 3 / 5 "
        "outputs). No analysis or recommendations — pure pass/fail with actuals.\n"
    )
    out.append("Generated by `research/data_claims_audit.py`. Read-only.\n")
    out.append("")
    out.append("## Corpus accounting\n")
    out.append(f"- Listing records (deduped by id across all `page-XXXX.json`): **{listings_count:,}**")
    out.append(f"- Per-job JSON files: **{perjob_files:,}** (null records: {perjob_nulls}; valid: {perjob_count:,})")
    out.append(f"- Phase 1 lang output rows: see check 8 / 10")
    out.append(f"- Phase 3 heuristic-classified rows: **{role_check.get('n_classified', 0):,}** ({role_check.get('coverage_pct', '—')} of listings)")
    out.append(f"- Phase 5 dedup rows: see check 9")
    out.append("")

    out.append("## TL;DR\n")
    out.append(
        f"Of 15 checks: **{pass_count} ✅ pass**, **{fail_count} ❌ fail**, **{ambig_count} ambiguous "
        "(no quantitative claim documented)**. The most consequential failures: "
        "(see §5 for the explicit list and impact-on-V1 notes).\n"
    )
    out.append("")

    # §1 Coverage
    out.append("## §1 Coverage claims (checks 1-6)\n")
    out.append("| # | Field | Documented claim | Actual | ✅/❌ | Notes |")
    out.append("|---|---|---|---|---|---|")
    for r in coverage_rows:
        out.append(
            f"| {r['n']} | {r['field']} | {r['claim']} | {r['actual']} | "
            f"{r['verdict']} | {r['notes']} |"
        )
    out.append("")

    # §2 Consistency
    out.append("## §2 Cross-field consistency (checks 7-10)\n")
    out.append("| # | Claim | Actual | ✅/❌ | Notes |")
    out.append("|---|---|---|---|---|")
    for r in consistency_rows:
        out.append(
            f"| {r['n']} | {r['claim']} | {r['actual']} | {r['verdict']} | {r['notes']} |"
        )
    out.append("")

    # §3 Enums
    out.append("## §3 Enum completeness (checks 11-13)\n")
    out.append("| # | Claim | Actual distinct values | ✅/❌ | Notes |")
    out.append("|---|---|---|---|---|")
    for r in enum_rows:
        out.append(
            f"| {r['n']} | {r['claim']} | {r['actual']} | {r['verdict']} | {r['notes']} |"
        )
    out.append("")

    # §4 Phase output integrity
    out.append("## §4 Phase output integrity (checks 14-15)\n")
    out.append("### Check 14 — TECH_TERMS coverage spot-check\n")
    if "error" in tech_check:
        out.append(f"- **Error**: {tech_check['error']}")
    else:
        out.append(f"- TECH_TERMS canonical entries: **{tech_check['tech_terms_count']}**")
        out.append(f"- Candidate plausibly-missing terms tested: **{tech_check['candidate_count']}**")
        out.append(
            f"- Of those, **already in canonical** (name or alias): "
            f"{tech_check['candidates_already_in_canonical']}"
        )
        out.append(
            f"- Candidates **NOT in canonical**: "
            f"{len(tech_check['candidates_missing_from_canonical'])} "
            f"({', '.join(tech_check['candidates_missing_from_canonical']) or '—'})"
        )
        out.append(
            f"- Of the missing candidates, occurrences in **{tech_check['sample_size']}-record sample** "
            "(case-insensitive substring match):"
        )
        if tech_check.get("found_in_sample"):
            for term, count in tech_check["found_in_sample"].items():
                out.append(f"  - `{term}` — {count} record(s)")
        else:
            out.append("  - none")
        out.append("")
        out.append(
            "Verdict: **ambiguous** for any candidate found ≥1 time in the 30-record sample — "
            "could be a vocabulary gap, could be an alias not configured. "
            "Sample size is too small to draw firm conclusions; this is the brief's "
            "explicit \"eyeball pass\" mode."
        )
    out.append("")

    out.append("### Check 15 — role_top_level distribution\n")
    if "error" in role_check:
        out.append(f"- **Skipped/Limited**: {role_check['error']}")
    else:
        out.append(f"- Heuristic-classified records: **{role_check['n_classified']:,}** of {role_check['n_listings']:,} listings ({role_check['coverage_pct']})")
        out.append(f"- Distinct `top_level` values present (out of expected 1-22): **{role_check['distinct_top_levels']}**")
        out.append(f"- Missing top-level categories: `{role_check['missing_top_levels'] or '—'}`")
        out.append(f"- Extra top-level values (outside 1-22): `{role_check['extra_top_levels'] or '—'}`")
        out.append(f"- Top-levels with **<10 records** (taxonomy-gap flag): `{role_check['low_count_top_levels'] or '—'}`")
        out.append("")
        out.append("Per-top-level counts (heuristic only — full corpus needs LLM run, not done):")
        out.append("")
        out.append("| top_level | count |")
        out.append("|---:|---:|")
        for t, c in sorted(role_check["distribution"].items()):
            out.append(f"| {t} | {c:,} |")
        out.append("")
        out.append(
            "**Caveat**: per [findings.md §16](../findings.md#16-job-role-taxonomy-and-classification), "
            "the LLM-completed role_category for the ~57% non-heuristic-classified residue has not "
            "been run yet (~5 hr compute). Distribution above reflects only the heuristic-classified "
            "~43% (clear-keyword matches), which under-represents categories that depend on LLM "
            "disambiguation."
        )
    out.append("")

    # §5 Discrepancies
    out.append("## §5 Discrepancies summary\n")
    out.append(
        "Every claim that did NOT pass cleanly, with actual number. **Per the brief, "
        "no fix recommendations — just flagging.**\n"
    )
    out.append("| # | Field/claim | Documented | Actual | Verdict |")
    out.append("|---|---|---|---|---|")
    for r in all_rows:
        v = str(r.get("verdict", ""))
        if "❌" in v or v.startswith("ambiguous"):
            field = r.get("field") or r.get("claim", "")
            out.append(
                f"| {r['n']} | {field} | {r.get('claim', '—')} | {r['actual']} | {v} |"
            )
    if role_check.get("error"):
        out.append(f"| 15 | role_top_level distribution | all 22 represented | {role_check['error']} | partial — heuristic only |")
    elif role_check.get("missing_top_levels"):
        out.append(
            f"| 15 | role_top_level distribution | all 22 represented | "
            f"missing in heuristic: {role_check['missing_top_levels']} | "
            f"❌ in heuristic-only view |"
        )
    out.append("")

    REPORT.write_text("\n".join(out))


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #

def main() -> None:
    print("Loading listings …")
    listings = load_listings()
    print(f"  {len(listings):,} unique listings")

    print("Loading per-job metadata + computing rendered desc lengths …")
    perjob, perjob_files, perjob_nulls = load_perjob_meta()
    print(f"  {len(perjob):,} valid records ({perjob_nulls} nulls; {perjob_files:,} files)")

    print("Loading Phase 1 lang output …")
    lang_rows = jsonl_load(LANG_JSONL)
    lang_by_id = {int(r["id"]): r for r in lang_rows}
    print(f"  {len(lang_by_id):,} rows")

    print("Loading Phase 3 heuristic output …")
    role_rows = jsonl_load(ROLE_JSONL)
    role_by_id = {int(r["id"]): r for r in role_rows}
    print(f"  {len(role_by_id):,} rows")

    print("Loading Phase 5 dedup output …")
    dedup_rows = jsonl_load(DEDUP_JSONL)
    dedup_by_id = {int(r["id"]): r for r in dedup_rows}
    print(f"  {len(dedup_by_id):,} rows")

    print("Running checks …")
    coverage = check_coverage(listings, perjob)
    consistency = check_consistency(listings, perjob, lang_by_id, dedup_by_id)
    enums = check_enums(listings)
    tech = tech_spot_check(perjob)
    role = check_role_distribution(listings, role_by_id)

    print("Writing report …")
    write_report(
        len(listings), len(perjob), perjob_files, perjob_nulls,
        coverage, consistency, enums, tech, role,
    )
    print(f"Wrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
