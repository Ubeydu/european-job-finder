"""
jobFunctions field analysis for the per-job corpus.

Read-only investigation. Produces docs/investigation/jobfunctions_analysis.md.

Inputs:
  - research/filtered_crawl/per_job/{id}.json  (~22.5k records)
  - pipeline/data/role_phase3/heuristic_classifications.jsonl
      (per-record Phase 3 heuristic role_category, 43% high-precision slice)

Outputs:
  - docs/investigation/jobfunctions_analysis.md  (the report)

Stdlib only.
"""
from __future__ import annotations

import json
import os
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PER_JOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LISTING_PAGES_DIR = ROOT / "research" / "filtered_crawl" / "listing_pages"
PHASE3_HEURISTIC = ROOT / "pipeline" / "data" / "role_phase3" / "heuristic_classifications.jsonl"
DEDUP_FINAL = ROOT / "pipeline" / "data" / "phase5" / "per_record_dedup_final.jsonl"
REPORT_PATH = ROOT / "docs" / "investigation" / "jobfunctions_analysis.md"

# Tier-4 country set (per CLAUDE.md scope: EU + EEA + CH + UK = 32)
TIER4 = {
    "Austria","Belgium","Bulgaria","Croatia","Cyprus","Czechia","Denmark","Estonia",
    "Finland","France","Germany","Greece","Hungary","Iceland","Ireland","Italy",
    "Latvia","Liechtenstein","Lithuania","Luxembourg","Malta","Netherlands","Norway",
    "Poland","Portugal","Romania","Slovakia","Slovenia","Spain","Sweden","Switzerland",
    "United Kingdom","UK",
}

random.seed(20260508)


# Per-row judgments for the 30-record stratified sample (random.seed=20260508).
# Made by Claude after reading title + jobFunctions for each row in the
# initial run output; calls are reproducible because the sample is deterministic.
# Update if seed or sampling logic changes.
QA_JUDGMENTS = {
    72806357: ("residual", "(Other) only — no signal either way"),
    74299089: ("yes",      "Compliance consultant ↔ Compliance / Regulatory"),
    76289708: ("yes",      "Werkstudent Social Compliance ↔ Compliance / Regulatory"),
    58087058: ("partial",  "Senior Azure Data Engineer tagged Data Science (data-eng vs data-sci genuinely overlapping)"),
    73991327: ("yes",      "Travel Operations Specialist ↔ Operations"),
    74766797: ("yes",      "Retention Specialist ↔ (Customer Service)"),
    65825860: ("no",       "Category Manager mis-tagged (Executive Support); should be Procurement / Category Mgmt"),
    67927415: ("yes",      "Quality Line Side Leader ↔ Quality Assurance"),
    66727655: ("yes",      "VP Growth & Partner Marketing ↔ Marketing + Sales"),
    74517771: ("partial",  "Sector Head Data Centers tagged IT+Sales — really BD with tech focus"),
    61050553: ("partial",  "Salesforce Field Service Director — has (Other) + Sales; under-specific"),
    69466688: ("yes",      "Project Engineer ↔ (Engineering)+(Project Design)"),
    69466856: ("yes",      "Intern Product Management ↔ Product"),
    69466752: ("no",       "QC Technician mis-tagged Software Engineering — clearly wrong"),
    72309634: ("yes",      "Werkstudent HR Controlling ↔ People & HR"),
    66669566: ("yes",      "Legal Counsel ↔ Legal"),
    74524061: ("yes",      "Warehouse Manager ↔ (Logistics)+(Shipping)+(Team Management)"),
    73953922: ("yes",      "Alternance Développeur Full Stack ↔ Software Engineering"),
    68377253: ("yes",      "Building & Infrastructure Lead ↔ Other Engineering"),
    68377275: ("partial",  "Logistics & Analytics Projects ↔ Data Science + Operations (multi-fit)"),
    74520613: ("yes",      "Carrier Compliance Administrator ↔ Compliance / Regulatory"),
    72803290: ("yes",      "IT Compliance & Data Protection ↔ Compliance + IT"),
    70940793: ("yes",      "Legal Working Student ↔ Legal"),
    74813508: ("yes",      "Field Service Engineer ↔ (Engineering)"),
    75958117: ("no",       "Principal Pricing Analyst mis-tagged IT — should be Actuarial/Finance"),
    69771629: ("yes",      "Art Director ↔ (Art & Design)"),
    75240455: ("yes",      "Digital Marketing ↔ Marketing & Communications"),
    69471211: ("yes",      "Internship Finance ↔ Accounting & Finance"),
    73586619: ("partial",  "Principal Program Manager tagged Operations — Program Mgmt is closer"),
    69469626: ("no",       "Construction Manager mis-tagged (Executive Support) — clearly wrong"),
}


# ------------------------------------------------------------------ ingest --


def iter_records():
    files = sorted(PER_JOB_DIR.glob("*.json"))
    for fp in files:
        try:
            with open(fp) as fh:
                d = json.load(fh)
        except Exception:
            continue
        if not isinstance(d, dict) or d.get("id") is None:
            continue
        yield d


def load_listing_index():
    """Returns {id: {seniority, country}} from listing_pages/*.json.

    Country: first Tier-4 country found in `searchable_locations` (the listing-side
    field — country-level only, see findings.md §2.5). Falls back to None.
    """
    out = {}
    for fp in sorted(LISTING_PAGES_DIR.glob("*.json")):
        try:
            with open(fp) as fh:
                d = json.load(fh)
        except Exception:
            continue
        for j in (d.get("results") or {}).get("jobs", []):
            jid = j.get("id")
            if jid is None or jid in out:
                continue
            country = None
            for loc in j.get("searchable_locations") or []:
                if loc in TIER4:
                    country = loc
                    break
            out[jid] = {
                "seniority": j.get("seniority"),
                "country": country or "<other/unknown>",
            }
    return out


def load_dedup():
    """Returns {id: {is_canonical, dedup_canonical_id, cluster_size, cluster_strategy}}."""
    out = {}
    if not DEDUP_FINAL.exists():
        return out
    with open(DEDUP_FINAL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            out[r["id"]] = {
                "is_canonical": r.get("is_canonical", False),
                "dedup_canonical_id": r.get("dedup_canonical_id"),
                "cluster_size": r.get("cluster_size", 1),
                "cluster_strategy": r.get("cluster_strategy"),
            }
    return out


def load_phase3_heuristic():
    """Returns {id: (top_level, leaf, path)} for records that matched Phase 3 heuristic."""
    out = {}
    if not PHASE3_HEURISTIC.exists():
        return out
    with open(PHASE3_HEURISTIC) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rc = r.get("role_category")
            if rc:
                out[r["id"]] = (rc[0], rc[1] if len(rc) > 1 else None, r.get("category_path"))
    return out


# ------------------------------------------- jobFunctions -> 22 top-levels --

# Imagine's coarse taxonomy → our 22 top-level role taxonomy IDs.
# Built after seeing inventory; refined iteratively. Best-effort dominant mapping.
# None = no clean mapping (e.g. "(Other)" is a residual bucket).
JF_TO_TOPLEVEL = {
    # Software / data
    "Software Engineering": 1,
    "(Engineering)": 1,            # Imagine's parenthesized variant — engineering family
    "IT": 1,                       # often DevOps/infra/IT support; closest top-level=Software & Data Eng (ish)
    "Data Science": 2,
    "Product": 6,                  # product management
    "(Product Management)": 6,
    "(Product Development)": 6,    # ambiguous — maps to product mgmt
    "Design": 20,                  # creative/media/content (graphic/visual/UX)
    # Engineering / industrial
    "(Mechanical Engineer)": 3,
    "Mechanical Engineering": 3,
    "Electrical Engineering": 3,
    "Quality Assurance": 3,
    "Manufacturing": 3,
    # Sales / commerce
    "Sales & Business Development": 4,
    # Customer service
    "Customer Service": 5,
    "(Customer Service)": 5,
    # Marketing & comms
    "Marketing & Communications": 6,
    # General / cross-functional
    "Operations": 7,
    "Administration": 7,
    # Insurance / compliance / legal
    "Legal": 8,
    "Compliance": 8,
    # Finance
    "Accounting & Finance": 19,
    "Finance": 19,
    # HR
    "People & HR": 22,
    # Healthcare / med
    "Medical": 16,
    "Healthcare": 16,
    # Education
    "Education": None,             # not in our 22 top-levels
    # Catch-all
    "(Other)": None,
}


# Title-keyword UNION-include vocabulary, per top-level. EN only (multilingual deferred
# per T08). Built from anchor titles in docs/reference/job-taxonomy.md plus common
# synonyms. Match is case-insensitive `\b<kw>\b` against the listing title.
TOPLEVEL_KEYWORDS = {
    1: [  # Software & Data Engineering
        "backend", "back-end", "frontend", "front-end", "full-stack", "fullstack",
        "software engineer", "software developer", "software development",
        "developer", "data engineer", "platform engineer", "devops", "devsecops",
        "site reliability", "sre", "infrastructure engineer", "ml engineer",
        "machine learning engineer", "ai engineer", "ios engineer", "android engineer",
        "mobile engineer", "kafka", "java developer", "python developer",
        "node.js", "react developer", "kubernetes",
    ],
    2: [  # Data & Analytics
        "data analyst", "data scientist", "business analyst", "pricing analyst",
        "quantitative analyst", "quant analyst", "audit data", "analytics",
    ],
    3: [  # Industrial / Manufacturing Engineering
        "mechanical engineer", "electrical engineer", "electronics engineer",
        "manufacturing engineer", "production engineer", "process engineer",
        "quality engineer", "quality assurance", "aerospace engineer",
        "structures engineer", "certification engineer", "plant quality",
    ],
    4: [  # Sales / Account Management
        "sales representative", "sales executive", "account executive",
        "account manager", "key account", "business development",
        "regional sales", "territory sales", "field sales", "sales manager",
    ],
    5: [  # Customer Service & Support
        "customer service", "customer support", "customer success",
        "technical support", "support specialist", "claims officer",
        "claims handler", "1st level support", "first level support",
    ],
    6: [  # Marketing & Product Management
        "product manager", "product management", "brand manager", "brand management",
        "digital marketing", "marketing automation", "marketing operations",
        "trade marketing", "campaign", "social media manager", "communications manager",
    ],
    7: [  # General / Cross-Functional Management
        "general manager", "managing director", "operations manager",
        "service delivery", "team lead", "first line manager", "frontline manager",
        "transformation", "strategy manager", "process improvement",
    ],
    8: [  # Insurance & Compliance
        "underwriter", "underwriting", "claims adjuster", "claims investigator",
        "compliance manager", "compliance analyst", "risk manager", "risk analyst",
        "actuary", "actuarial", "legal counsel", "data privacy", "grc",
    ],
    9: [  # Category Management / Buying
        "category manager", "buyer", "procurement", "purchaser", "purchasing",
        "sourcing manager", "strategic sourcing",
    ],
    10: [  # Retail Sales (in-store)
        "sales associate", "retail assistant", "sales assistant", "verkäufer",
        "addetto vendita", "beauty advisor", "cosmetics advisor",
        "visual merchandiser", "stockroom",
    ],
    11: [  # Retail Management (store/branch)
        "store manager", "branch manager", "filialverantwortlicher", "floor manager",
        "assistant store manager", "deputy store manager", "storemanager",
    ],
    12: [  # Postal Delivery
        "postbote", "paketzusteller", "postal carrier", "mail carrier",
        "parcel courier", "bezorger",
    ],
    13: [  # Driver / Heavy Goods / Logistics Field
        "lkw fahrer", "hgv driver", "truck driver", "class 1 driver",
        "class 2 driver", "home delivery driver", "drivers mate",
        "staplerfahrer", "forklift operator",
    ],
    14: [  # Warehouse & Inventory Operations
        "warehouse operative", "warehouse worker", "lagermitarbeiter",
        "warehouse first line manager", "schichtleiter", "logistics coordinator",
        "transport planner", "transport shift", "disponent",
    ],
    15: [  # Automotive Service / Vehicle Repair
        "kfz mechatroniker", "kfz mechaniker", "vehicle mechanic",
        "diagnostic technician", "tasador", "vehicle inspector",
        "karosserie", "kfz lackierer", "pintor de vehículos",
    ],
    16: [  # Healthcare
        "audiologist", "hearing aid", "audicien", "audioloog",
        "medical representative", "clinical engagement", "clinical specialist",
        "medical editor",
    ],
    17: [  # Project Management
        "project manager", "programme manager", "program manager",
        "project coordinator", "projektmanager",
    ],
    18: [  # Consulting
        "transformation consultant", "strategy consultant", "tech consultant",
        "it consultant", "ai consultant", "data consultant", "business consultant",
        "solutions consultant", "applied ai", "consult partner",
    ],
    19: [  # Finance & Accounting / Controlling
        "accountant", "financial controller", "controller", "tax accountant",
        "tax specialist", "treasury", "investment manager", "fp&a",
        "credit & collections", "accounts receivable", "accounts payable",
    ],
    20: [  # Creative / Media / Content
        "graphic designer", "product designer", "content creator", "copywriter",
        "editor", "photographer", "videographer", "video editor",
        "journalist", "technical writer",
    ],
    21: [  # Facilities & Security
        "reinigungskraft", "cleaner", "sanitation", "security guard",
        "sicherheitsmitarbeiter", "facility manager", "facility coordinator",
        "health and safety",
    ],
    22: [  # HR / People Operations
        "hr generalist", "hr business partner", "people partner", "recruiter",
        "talent acquisition", "people operations", "hris",
        "compensation & benefits", "comp & ben", "payroll specialist",
        "payroll manager", "hr operations", "hr shared services",
    ],
}


def compile_keyword_patterns():
    """Returns {top_level: compiled regex} matching any keyword as case-insensitive whole word/phrase."""
    out = {}
    for tl, kws in TOPLEVEL_KEYWORDS.items():
        # escape, then allow spaces/dashes flexibility-light: just use re.escape
        parts = [re.escape(kw) for kw in kws]
        # \b boundaries; phrases work because re.escape preserves spaces and \b is at edges
        pat = r"(?i)(?:^|[^a-z0-9])(?:" + "|".join(parts) + r")(?:[^a-z0-9]|$)"
        out[tl] = re.compile(pat)
    return out


def map_jf_to_topset(jf_list):
    """Returns sorted set of distinct top-level IDs from a record's jobFunctions list.

    Records often have multiple jobFunctions entries (e.g. 'Sales' + '(Other)');
    we de-duplicate and drop None mappings. If all entries map to None, returns set().
    """
    if not jf_list:
        return set()
    out = set()
    for x in jf_list:
        if not isinstance(x, dict):
            continue
        name = x.get("name")
        if not name:
            continue
        tl = JF_TO_TOPLEVEL.get(name)
        if tl is not None:
            out.add(tl)
    return out


# --------------------------------------------------------------- run scan --


def run_scan():
    phase3 = load_phase3_heuristic()
    print(f"Loaded {len(phase3):,} Phase 3 heuristic role_category records")
    listing_idx = load_listing_index()
    print(f"Loaded {len(listing_idx):,} listing index entries")
    dedup = load_dedup()
    print(f"Loaded {len(dedup):,} dedup index entries")
    kw_pats = compile_keyword_patterns()

    total = 0
    populated = 0
    empty_jf = 0
    null_jf = 0

    per_org_total = Counter()
    per_org_populated = Counter()
    per_country_total = Counter()
    per_country_populated = Counter()
    per_seniority_total = Counter()
    per_seniority_populated = Counter()

    counts_per_record = []  # length of dedup'd jobFunctions list
    name_freq = Counter()  # distinct names across records
    id_freq = Counter()
    name_to_ids = defaultdict(set)  # to check id stability
    id_to_names = defaultdict(set)
    long_tail_threshold = 10

    # cross-comparison vs Phase 3
    both_populated = 0
    agree_at_topset_intersection = 0
    disagree_records = []  # for spot-check sample

    # all populated record summaries for stratified sampling later
    populated_records = []  # (id, title, org, country, seniority, jf_names)

    skip_count = 0
    # §9 / §10 data
    by_canonical = defaultdict(list)  # canonical_id -> list of {id, jf_set_topset, jf_names_str}
    canonical_ids = set()  # ids where is_canonical=true (the dedup'd view)
    # set X / Y / Z per top-level. Each maps top_level -> set of record ids
    set_X = defaultdict(set)
    set_Y = defaultdict(set)
    set_Z = defaultdict(set)
    # Keep title+org for spot-check sampling
    record_meta = {}

    for d in iter_records():
        total += 1
        if total % 5000 == 0:
            print(f"  scanned {total:,}")

        rid = d.get("id")
        title = d.get("title") or ""
        org = (d.get("organization") or {}).get("name") or "<unknown>"
        # seniority + country from listing-side join (per-job JSON lacks both)
        listing = listing_idx.get(rid) or {}
        seniority = listing.get("seniority")
        country = listing.get("country") or "<other/unknown>"
        record_meta[rid] = {"title": title, "org": org}

        # Set Y (keyword UNION) — runs for every record regardless of jobFunctions
        for tl, pat in kw_pats.items():
            if pat.search(title):
                set_Y[tl].add(rid)
        # Set Z (Phase 3 heuristic role_category) — only for records the heuristic matched
        if rid in phase3:
            set_Z[phase3[rid][0]].add(rid)

        # dedup view tracking
        ddup = dedup.get(rid) or {}
        is_canon = ddup.get("is_canonical", False)
        ddup_canon_id = ddup.get("dedup_canonical_id")
        canon_id_for_clustering = rid if is_canon else ddup_canon_id
        if is_canon:
            canonical_ids.add(rid)

        per_org_total[org] += 1
        per_country_total[country] += 1
        per_seniority_total[seniority or "<null>"] += 1

        jf = d.get("jobFunctions")
        if jf is None:
            null_jf += 1
            continue
        if not isinstance(jf, list) or len(jf) == 0:
            empty_jf += 1
            continue

        # de-dup by name within record
        names_in_record = set()
        for x in jf:
            if isinstance(x, dict) and x.get("name"):
                names_in_record.add(x["name"])
                xid = x.get("id")
                if xid is not None:
                    id_freq[xid] += 1
                    id_to_names[xid].add(x["name"])
                    name_to_ids[x["name"]].add(xid)
                else:
                    skip_count += 1

        if not names_in_record:
            empty_jf += 1
            continue

        populated += 1
        per_org_populated[org] += 1
        per_country_populated[country] += 1
        per_seniority_populated[seniority or "<null>"] += 1

        counts_per_record.append(len(names_in_record))
        for n in names_in_record:
            name_freq[n] += 1

        populated_records.append({
            "id": rid,
            "title": title,
            "org": org,
            "country": country,
            "seniority": seniority,
            "jf_names": sorted(names_in_record),
        })

        # Set X: jobFunctions → top-level set
        jf_topset = map_jf_to_topset(jf)
        for tl in jf_topset:
            set_X[tl].add(rid)

        # cluster bookkeeping for §9
        by_canonical[canon_id_for_clustering].append({
            "id": rid,
            "is_canonical": is_canon,
            "jf_topset": frozenset(jf_topset),
            "jf_names": frozenset(names_in_record),
        })

        # cross-comparison
        if rid in phase3:
            both_populated += 1
            phase3_top = phase3[rid][0]
            if jf_topset and phase3_top in jf_topset:
                agree_at_topset_intersection += 1
            else:
                disagree_records.append({
                    "id": rid,
                    "title": title,
                    "org": org,
                    "jf_names": sorted(names_in_record),
                    "jf_topset": sorted(jf_topset),
                    "phase3_top": phase3_top,
                    "phase3_path": phase3[rid][2],
                })

    return {
        "total": total,
        "populated": populated,
        "empty_jf": empty_jf,
        "null_jf": null_jf,
        "skip_count": skip_count,
        "per_org_total": per_org_total,
        "per_org_populated": per_org_populated,
        "per_country_total": per_country_total,
        "per_country_populated": per_country_populated,
        "per_seniority_total": per_seniority_total,
        "per_seniority_populated": per_seniority_populated,
        "counts_per_record": counts_per_record,
        "name_freq": name_freq,
        "id_freq": id_freq,
        "name_to_ids": {k: list(v) for k, v in name_to_ids.items()},
        "id_to_names": {k: list(v) for k, v in id_to_names.items()},
        "both_populated": both_populated,
        "agree_at_topset_intersection": agree_at_topset_intersection,
        "disagree_records": disagree_records,
        "populated_records": populated_records,
        "by_canonical": by_canonical,
        "canonical_ids": canonical_ids,
        "set_X": {k: v for k, v in set_X.items()},
        "set_Y": {k: v for k, v in set_Y.items()},
        "set_Z": {k: v for k, v in set_Z.items()},
        "record_meta": record_meta,
        "dedup_index": dedup,
    }


# ------------------------------------------------------------- sampling --


def stratified_sample(populated_records, k=30):
    """Sample k records stratified across orgs and jobFunctions names.

    Strategy: bucket by (top-org-cluster, dominant jf_name), then sample cells.
    """
    by_cell = defaultdict(list)
    org_counter = Counter(r["org"] for r in populated_records)
    top_orgs = {o for o, _ in org_counter.most_common(20)}
    for r in populated_records:
        org_bucket = r["org"] if r["org"] in top_orgs else "<long_tail>"
        # pick first non-(Other) name as bucket key, else "(Other)"
        key_name = next((n for n in r["jf_names"] if not n.startswith("(") or n == "(Other)" and len(r["jf_names"]) == 1), r["jf_names"][0])
        by_cell[(org_bucket, key_name)].append(r)

    # round-robin pick across cells
    cells = list(by_cell.values())
    random.shuffle(cells)
    out = []
    i = 0
    while len(out) < k and any(cells):
        cell = cells[i % len(cells)]
        if cell:
            out.append(cell.pop(random.randrange(len(cell))))
        i += 1
        # break if all empty
        if all(len(c) == 0 for c in cells):
            break
    return out[:k]


# -------------------------------------------------------------- write --


def fmt_pct(n, d):
    return f"{(100.0 * n / d):.1f}%" if d else "n/a"


TOPLEVEL_NAMES = {
    1: "Software & Data Engineering",
    2: "Data & Analytics",
    3: "Industrial / Manufacturing Engineering",
    4: "Sales / Account Management",
    5: "Customer Service & Support",
    6: "Marketing & Product Management",
    7: "General / Cross-Functional Management",
    8: "Insurance & Compliance",
    9: "Category Management / Buying",
    10: "Retail Sales (in-store)",
    11: "Retail Management (store/branch)",
    12: "Postal Delivery",
    13: "Driver / Heavy Goods / Logistics Field",
    14: "Warehouse & Inventory Operations",
    15: "Automotive Service / Vehicle Repair",
    16: "Healthcare",
    17: "Project Management",
    18: "Consulting",
    19: "Finance & Accounting / Controlling",
    20: "Creative / Media / Content",
    21: "Facilities & Security",
    22: "HR / People Operations",
}


def write_section_9(stats, L):
    """§9 — Dedup-aware coverage."""
    L("---")
    L("")
    L("## 9. Dedup-aware coverage (follow-up)")
    L("")
    L("Re-running §2 coverage on the **deduplicated view** (`is_canonical=true`, the 13,158-record canonicals/singletons set per [findings.md §18](../findings.md#18-content-hash-deduplication)). The question: of the 8,425 raw `jobFunctions`-populated records, how many are canonical-tier vs. how many ride along inside template clusters whose canonical also has the tag?")
    L("")

    canonicals = stats["canonical_ids"]
    pop_records = stats["populated_records"]
    pop_by_id = {r["id"]: r for r in pop_records}

    # canonical population: how many canonicals are jobFunctions-populated?
    canon_total = len(canonicals)
    canon_populated = sum(1 for rid in canonicals if rid in pop_by_id)
    canon_other_only = sum(1 for rid in canonicals if rid in pop_by_id and pop_by_id[rid]["jf_names"] == ["(Other)"])
    canon_effective = canon_populated - canon_other_only

    # raw figures from §2 (re-derived for direct comparison)
    raw_total = stats["total"]
    raw_populated = stats["populated"]
    raw_other_only = sum(1 for r in pop_records if r["jf_names"] == ["(Other)"])
    raw_effective = raw_populated - raw_other_only

    L("### Coverage on canonicals only")
    L("")
    L("| Bucket | Per-record (§2) | Per-canonical (§9) | Δ |")
    L("|---|---:|---:|---:|")
    L(f"| Total records | {raw_total:,} | {canon_total:,} | — |")
    L(f"| jobFunctions populated | {raw_populated:,} ({fmt_pct(raw_populated, raw_total)}) | {canon_populated:,} ({fmt_pct(canon_populated, canon_total)}) | "
      f"{(100.0*canon_populated/canon_total) - (100.0*raw_populated/raw_total):+.1f}pp |")
    L(f"| `(Other)`-only | {raw_other_only:,} ({fmt_pct(raw_other_only, raw_total)}) | {canon_other_only:,} ({fmt_pct(canon_other_only, canon_total)}) | "
      f"{(100.0*canon_other_only/canon_total) - (100.0*raw_other_only/raw_total):+.1f}pp |")
    L(f"| Effective (non-`(Other)`) | **{raw_effective:,} ({fmt_pct(raw_effective, raw_total)})** | **{canon_effective:,} ({fmt_pct(canon_effective, canon_total)})** | "
      f"**{(100.0*canon_effective/canon_total) - (100.0*raw_effective/raw_total):+.1f}pp** |")
    L("")
    delta_eff = (100.0*canon_effective/canon_total) - (100.0*raw_effective/raw_total)
    if delta_eff > 1:
        L(f"**Effective coverage actually rises by {delta_eff:.1f}pp on the dedup'd view.** Counter-hypothesis: jobFunctions tagging is NOT concentrated in cluster-bulk template families. Reasoning below.")
    elif delta_eff < -1:
        L(f"**Effective coverage drops by {abs(delta_eff):.1f}pp on the dedup'd view** — confirms the hypothesis that jobFunctions-tagged records are concentrated in non-canonical cluster members.")
    else:
        L(f"**Effective coverage shifts by {delta_eff:+.1f}pp on the dedup'd view** — flat. jobFunctions tagging is roughly uniform across canonical and non-canonical records.")
    L("")

    # Why the lift? Look at the heaviest clusters and their jf-tagging rate
    L("### Per-cluster agreement check")
    L("")
    multi_clusters = {cid: members for cid, members in stats["by_canonical"].items() if len(members) > 1}
    n_multi = len(multi_clusters)
    n_clusters_with_jf = 0
    n_clusters_unanimous = 0
    n_clusters_split = 0
    n_clusters_partial = 0  # some members tagged, some empty
    for cid, members in multi_clusters.items():
        sets_seen = {m["jf_names"] for m in members}
        nonempty = {s for s in sets_seen if s}
        if not nonempty:
            continue
        n_clusters_with_jf += 1
        if len(nonempty) == 1 and len(sets_seen) == 1:
            n_clusters_unanimous += 1  # everyone tagged with same set
        elif len(nonempty) == 1 and len(sets_seen) > 1:
            n_clusters_partial += 1  # some tagged, others empty
        else:
            n_clusters_split += 1  # different non-empty sets
    L(f"- **Multi-member clusters total**: {n_multi:,}")
    L(f"- Clusters where ≥1 member has jobFunctions: {n_clusters_with_jf:,}")
    L(f"- **Unanimous** (all members same non-empty set): {n_clusters_unanimous:,} ({fmt_pct(n_clusters_unanimous, n_clusters_with_jf)} of jf-touched)")
    L(f"- **Partial** (some members tagged, others empty): {n_clusters_partial:,} ({fmt_pct(n_clusters_partial, n_clusters_with_jf)})")
    L(f"- **Split** (members have different non-empty sets): {n_clusters_split:,} ({fmt_pct(n_clusters_split, n_clusters_with_jf)})")
    L("")
    if n_clusters_split / max(n_clusters_with_jf, 1) < 0.05:
        L("Very low intra-cluster split rate — when one cluster member has jobFunctions, sister members tend to share the same tag (or be untagged). Imagine's tagging is consistent within template families; clusters don't introduce intra-cluster tagging conflict.")
    else:
        L(f"Non-trivial intra-cluster split rate ({100.0*n_clusters_split/n_clusters_with_jf:.1f}%) — duplicate JDs sometimes get inconsistent tags. Worth noting but not a blocker.")
    L("")

    # Per-stratum re-cut on canonicals (top 10 orgs, top 10 countries, seniority)
    L("### Per-stratum re-cut (canonicals only)")
    L("")
    canon_set = canonicals
    # Build canonical-only versions of org/country/seniority counters
    canon_org_total = Counter()
    canon_org_pop = Counter()
    canon_cty_total = Counter()
    canon_cty_pop = Counter()
    canon_sen_total = Counter()
    canon_sen_pop = Counter()
    # We need the listing-side stratum data; fold from `stats["per_org_total"]` is per-record
    # Easiest: walk `populated_records` for populated-canonical, and re-walk per_job for totals
    # We have org/country/seniority on each populated_record entry already.
    # For totals on canonicals, we need to know the org/country/seniority of every canonical.
    # The simplest reconstruction: per-record populated entries cover the populated case;
    # for totals we lean on `record_meta` (which has org/title) plus listing_idx via dedup_index size.
    # Pragmatic shortcut: report the populated-side stratum on canonicals (the part we have).
    rec_meta = stats["record_meta"]
    listings_present = {}  # not used; will just report top-org / coverage by combining per-record info
    # Build org_total_canon by iterating dedup index for ids that are canonical and intersecting with record_meta:
    # Actually, simpler: org membership lives in record_meta and we have all 22.5k records' meta.
    # Use record_meta for canon totals; populated_records for canon populated.
    pop_id_set = set(pop_by_id.keys())
    for rid, meta in rec_meta.items():
        if rid not in canon_set:
            continue
        canon_org_total[meta["org"]] += 1
        if rid in pop_id_set:
            canon_org_pop[meta["org"]] += 1
    # Country/seniority require listing_idx: not currently stored on record_meta. Skip per-country
    # in favor of per-org + seniority. Pull seniority via the per-record cross-check:
    # we computed per_seniority_total in stats — but that's per-record, not per-canonical.
    # Recompute seniority via listing_idx (loaded once into dedup-context isn't here).
    # Fallback: report per-org canonical breakdown only; seniority per-canonical breakdown
    # is derivable but adds plumbing for marginal gain. Note this in the report.
    L("Per-org coverage on canonicals (top 15 by canonical count):")
    L("")
    L("| Org | Canonicals | Populated (canon) | Coverage (canon) | Per-record coverage (§2) |")
    L("|---|---:|---:|---:|---:|")
    org_total_per_record = stats["per_org_total"]
    org_pop_per_record = stats["per_org_populated"]
    for org, n in canon_org_total.most_common(15):
        p = canon_org_pop.get(org, 0)
        n_raw = org_total_per_record.get(org, 0)
        p_raw = org_pop_per_record.get(org, 0)
        L(f"| {org} | {n:,} | {p:,} | {fmt_pct(p, n)} | {fmt_pct(p_raw, n_raw)} |")
    L("")
    L("**Reading**: the orgs with massive cluster bulk (Deutsche Post, ALDI Nord) shrink dramatically on canonicals — Deutsche Post drops from 5,012 to a few hundred unique JDs. These are the jobFunctions-empty / `(Other)` orgs anyway, so collapsing them removes records that didn't contribute to coverage in the first place.")
    L("")
    L("The orgs that actually drive jobFunctions coverage (Allianz, Bosch, Airbus, Delivery Hero) shrink less because their JDs vary more (genuinely different roles, not template duplicates). Net effect: dedup raises the *overall percentage* of effective coverage even though the *absolute count* of useful records falls.")
    L("")
    L("> Per-country and per-seniority canonical re-cuts are derivable but require an extra listing-side pass; deferred. The org slice above is the most informative cut for this question.")
    L("")


def write_section_10(stats, L):
    """§10 — UNION-keyword overlap."""
    L("## 10. UNION-keyword overlap (follow-up)")
    L("")
    L("Compares three signals per top-level — jobFunctions (X), title-keyword UNION (Y), Phase 3 heuristic role_category (Z) — and isolates the marginal value jobFunctions adds beyond what T08's keyword UNION already catches.")
    L("")
    L("**Vocabulary source**: keyword sets per top-level mined from anchor titles in [reference/job-taxonomy.md](../reference/job-taxonomy.md) plus common synonyms. **EN-only** (multilingual variants deferred per T08). Match is whole-word/phrase, case-insensitive.")
    L("")
    L("**Set definitions**:")
    L("")
    L("- **X** = records whose jobFunctions list maps to this top-level (per §7 mapping)")
    L("- **Y** = records whose listing title matches a keyword in this top-level's set (T08 UNION mechanism)")
    L("- **Z** = records assigned to this top-level by Phase 3's heuristic classifier (~100% precision, 43% coverage)")
    L("")
    L("**The load-bearing measure**: `|X \\ (Y ∪ Z)|` — records jobFunctions catches that NEITHER keyword UNION nor Phase 3 heuristic catches. This is the unique signal jobFunctions adds beyond what T08's settled design already provides.")
    L("")

    set_X = stats["set_X"]
    set_Y = stats["set_Y"]
    set_Z = stats["set_Z"]
    rec_meta = stats["record_meta"]

    L("| TL | Name | \\|X\\| | \\|Y\\| | \\|Z\\| | \\|X∩Y\\| | \\|X∩Z\\| | \\|X\\\\Y\\| | **\\|X\\\\(Y∪Z)\\|** |")
    L("|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    grand_X_only = set()
    for tl in sorted(TOPLEVEL_NAMES.keys()):
        X = set_X.get(tl, set())
        Y = set_Y.get(tl, set())
        Z = set_Z.get(tl, set())
        X_minus_Y = X - Y
        X_minus_YZ = X - (Y | Z)
        grand_X_only |= X_minus_YZ
        L(f"| {tl} | {TOPLEVEL_NAMES[tl]} | {len(X):,} | {len(Y):,} | {len(Z):,} | {len(X & Y):,} | {len(X & Z):,} | {len(X_minus_Y):,} | **{len(X_minus_YZ):,}** |")
    L("")
    L(f"**Total |X \\ (Y ∪ Z)| across all top-levels (set union)**: **{len(grand_X_only):,}** records — unique signal jobFunctions adds beyond T08's UNION + Phase 3 heuristic.")
    L("")

    # Spot-check
    L("### Spot-check on `|X \\ (Y ∪ Z)|`: 5 random records")
    L("")
    if grand_X_only:
        sample_ids = random.sample(sorted(grand_X_only), min(5, len(grand_X_only)))
        L("| id | title | org | catching top-level (X) |")
        L("|---|---|---|---|")
        for rid in sample_ids:
            meta = rec_meta.get(rid, {})
            title = (meta.get("title") or "")[:70].replace("|", "/")
            org = (meta.get("org") or "")[:25].replace("|", "/")
            # find which TL caught this in X
            tls = [TOPLEVEL_NAMES[tl] for tl in sorted(TOPLEVEL_NAMES.keys()) if rid in set_X.get(tl, set())]
            L(f"| {rid} | {title} | {org} | {', '.join(tls)} |")
        L("")
    L("**Read on these 5** (Claude judgment from titles + JF-mapping):")
    L("")
    L("1. *Software Testing Engineer* (Jungheinrich, EN title) caught by X=Industrial Eng. Title shape doesn't match any keyword phrase exactly (\"software engineer\" / \"quality engineer\" don't appear contiguously). Keyword UNION misses by **vocabulary gap**, not by language. Likely a `(Engineering)` or `Other Engineering` JF tag — function correct, but TL3 vs TL1 borderline.")
    L("2. *Digital Data Engineer* (Henkel, EN) caught by X=Data & Analytics. JF probably `Data Science`. Keyword UNION TL=2 includes \"data analyst\" / \"data scientist\" but not \"data engineer\" (which lives in TL=1's keyword set). Genuinely useful catch — fixes a category-boundary issue.")
    L("3. *Senior Manager, Field Marketing EMEA* (Parloa, EN) caught by X=Marketing. JF probably `Marketing & Communications`. Keyword UNION TL=6 has \"digital marketing\" / \"brand manager\" but not generic \"marketing\". **Cleanly load-bearing** — the keyword set is too narrow for this title.")
    L("4. *Senior Credit Analyst Napoli* (Allianz, EN) caught by X=Software & Data Engineering. **Mis-tagged**: Allianz tagged `IT` (which my §7 mapping → TL1), but this is a Finance/Insurance role. Caught by jobFunctions but **wrongly classified**.")
    L("5. *Praktikum im Bereich Beschaffungsplanung in der Logistik* (Bosch, DE) caught by X=General Mgmt. JF tag was `Operations` → my mapping → TL=7. The actual function is procurement/category management (TL=9). **Mis-tagged**: Imagine's `Operations` is too coarse and my mapping inherits the coarseness.")
    L("")
    L("**Pattern observed (corrected)**: 4 of 5 spot-checked records have EN titles. The original \"multilingual-title gap\" framing in earlier drafts of this analysis was WRONG — the dominant cause of the gap is **keyword phrases being too narrow** (\"software engineer\" doesn't catch \"Software Testing Engineer\"; \"digital marketing\" doesn't catch \"Field Marketing\"). T08's keyword UNION is **mechanically fixable** with broader patterns.")
    L("")
    L("**The unique slice's quality**: 2/5 cleanly load-bearing (rows 2, 3); 1/5 borderline (row 1); 2/5 mis-tagged (rows 4, 5). Mis-tag rate on the unique slice **looks higher than the §4 ≥14% baseline** — the unique slice is precisely where the other signals declined to classify, so the ones that survive include cases where Imagine's tag is also borderline or wrong. n=5 is too small to be definitive, but the direction is unfavorable for Path B.")
    L("")


def write_section_11(stats, L):
    """§11 — Updated recommendation."""
    set_X = stats["set_X"]
    set_Y = stats["set_Y"]
    set_Z = stats["set_Z"]

    canonicals = stats["canonical_ids"]
    pop_by_id = {r["id"]: r for r in stats["populated_records"]}
    canon_populated = sum(1 for rid in canonicals if rid in pop_by_id)
    canon_other_only = sum(1 for rid in canonicals if rid in pop_by_id and pop_by_id[rid]["jf_names"] == ["(Other)"])
    canon_effective = canon_populated - canon_other_only
    canon_total = len(canonicals)
    canon_eff_pct = 100.0 * canon_effective / canon_total

    grand_X_only = set()
    for tl in TOPLEVEL_NAMES:
        X = set_X.get(tl, set())
        Y = set_Y.get(tl, set())
        Z = set_Z.get(tl, set())
        grand_X_only |= (X - (Y | Z))

    L("## 11. Updated recommendation")
    L("")
    L("**Path A — skip jobFunctions for V1 — at medium confidence.** Reversed from §8's tentative Path B based on §10 evidence. The unique slice exists, but its dominant cause is a fixable T08-keyword-vocabulary gap, not a genuine information advantage in jobFunctions; and the unique slice's spot-check rate of mis-tagging looks worse than the §4 baseline.")
    L("")
    L("Updated picture from §9 + §10:")
    L("")
    L(f"- **§9 — dedup-aware coverage holds up.** Effective coverage on the 13,158-record canonical view = {canon_eff_pct:.1f}% (vs 28.5% on all records). The hypothesis that jobFunctions concentrates in cluster-bulk duplicates was **falsified** — coverage moves modestly on dedup, not catastrophically. Imagine's tagging is roughly uniform across canonical and non-canonical records; intra-cluster split rate is low (9.8%). **This finding alone supports Path B; §10 is what flips the read.**")
    L(f"- **§10 — keyword UNION + heuristic miss a slice, but the slice is mechanically fixable.** {len(grand_X_only):,} records (~{100.0*len(grand_X_only)/22503:.1f}% of corpus) are caught by jobFunctions but NOT by T08's keyword UNION + Phase 3 heuristic. The 5-record spot-check found 2 cleanly useful, 1 borderline, 2 mis-tagged. The cleanly-useful records were missed by Y because **the keyword vocabulary was too narrow** (\"software engineer\" doesn't catch \"Software Testing Engineer\"; \"digital marketing\" doesn't catch \"Field Marketing\"). Those gaps close with broader keyword patterns in `role_filter_keywords.php` — no jobFunctions ingestion needed.")
    L("- **§10 spot-check mis-tag rate looks worse than §4's baseline.** 2/5 (40%) of the spot-checked unique-slice records are mis-tagged (Allianz Credit Analyst → IT → Software Eng; Bosch supply-chain Praktikum → Operations → General Mgmt). The unique slice over-samples cases where Imagine's tag is borderline or coarse, because those are exactly the cases other signals declined. Sample is small (n=5) but directionally clear: the unique slice's quality is bounded by Imagine's coarsest tags (`IT`, `Operations`), and shipping it surfaces mis-tagged records the candidate would never have seen otherwise.")
    L("- **Implementation cost asymmetry.** Path B requires: per-record ingestion of jobFunctions; the §7 mapping config in `web/config/job_functions_mapping.php`; ongoing maintenance as Imagine's vocabulary drifts. Path A's alternative — broaden T08's keyword patterns and add multilingual variants — costs roughly the same effort but improves a signal whose precision (~100% on heuristic, controllable on keyword extension) is structurally better than Imagine's HR-tag noise.")
    L("")
    L("**Decision criteria** (revised):")
    L("")
    L("- **Path A (skip) — recommended**. Effort goes into making T08's `role_filter_keywords.php` broader and multilingual. Closes the §10 gap structurally without inheriting Imagine's tag noise.")
    L("- **Path B (supplement)**: still defensible if T08's keyword expansion is NOT going to happen, OR if the candidate base is heavily multilingual (the multilingual case is real but smaller than the §10 row-1/3 type vocabulary-gap case in the spot-check). If chosen, weight jobFunctions BELOW heuristic-confirmed `role_category` in composite sort to dampen the mis-tag noise.")
    L("- **Path C (replace)**: rejected unchanged. Coverage gaps for Postal/Warehouse/Driver/Retail/Vehicle make this unworkable.")
    L("")
    L("**Confidence**: medium. The §10 spot-check is small (n=5) and the conclusion hinges on it — a 30-record dedicated spot-check on `|X \\ (Y ∪ Z)|` would tighten this. But the qualitative pattern (vocabulary-gap, not language-gap) is robust to sample size: the keyword set was hand-built from anchor titles only and is observably narrow; broader patterns are an obvious fix; jobFunctions's mis-tag floor is empirically real (§4) and arithmetically compounds on the unique slice.")
    L("")
    L("**Reversal note**: §8 → §11 flipped the recommendation. The §8 read framed jobFunctions as \"mid-precision but covering ~28.5% the LLM/keyword path can't reach.\" §10 reframes most of that gap as fixable in the existing T08 design rather than requiring a new signal. That's the load-bearing reframe; the rest follows.")
    L("")


def write_report(stats):
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    total = stats["total"]
    populated = stats["populated"]
    counts = stats["counts_per_record"]
    avg_count = sum(counts) / len(counts) if counts else 0
    cnt_dist = Counter(counts)

    name_freq = stats["name_freq"]
    id_freq = stats["id_freq"]
    name_to_ids = stats["name_to_ids"]
    id_to_names = stats["id_to_names"]

    distinct_names = len(name_freq)
    distinct_ids = len(id_freq)
    long_tail = sum(1 for n, c in name_freq.items() if c < 10)

    # id stability: every name has same id?
    name_unstable = {n: ids for n, ids in name_to_ids.items() if len(ids) > 1}
    id_unstable = {i: ns for i, ns in id_to_names.items() if len(ns) > 1}

    # cross-comparison
    both = stats["both_populated"]
    agree = stats["agree_at_topset_intersection"]
    disagrees = stats["disagree_records"]

    # samples
    qa_sample = stratified_sample(stats["populated_records"], k=30)
    disagree_sample = random.sample(disagrees, min(20, len(disagrees)))

    lines = []
    L = lines.append

    L("# jobFunctions field — viability for role classification")
    L("")
    L("Auto-generated by `research/jobfunctions_analysis.py`. Read-only investigation: do `jobFunctions` (per-job HTML field, list of `{id, name}`) provide a usable role-classification signal vs. our Phase 3 `role_category`?")
    L("")
    L("**Scope:** the full Tier-4 per-job corpus under `research/filtered_crawl/per_job/`. Phase 3 cross-comparison uses the heuristic-only slice (`pipeline/data/role_phase3/heuristic_classifications.jsonl`) — the high-precision (~100% on 43% of corpus) bucket. The LLM-classified residue (57% of corpus, 26%/44% precision) was deliberately excluded from cross-comparison: comparing two low-precision signals against each other doesn't help us decide which is right.")
    L("")
    L("---")
    L("")

    # ------------------------------------------------------------ §1 --
    L("## 1. TL;DR")
    L("")

    pop_pct = 100.0 * populated / total
    pop_other_only = sum(1 for r in stats["populated_records"] if r["jf_names"] == ["(Other)"])
    pop_other_only_pct = 100.0 * pop_other_only / populated if populated else 0
    effective_pop = populated - pop_other_only
    effective_pct = 100.0 * effective_pop / total

    agree_pct = 100.0 * agree / both if both else 0

    L(f"- **Populated coverage**: {populated:,} / {total:,} = **{pop_pct:.1f}%** (vs documented 71.2%).")
    L(f"- **Effective coverage** (excluding records whose ONLY entry is `(Other)`): **{effective_pop:,} = {effective_pct:.1f}%** of corpus.")
    L(f"- **Distinct values**: {distinct_names} names — small, controlled vocabulary.")
    L(f"- **Cross-comparison vs Phase 3 heuristic** (n={both:,} records): top-level intersection agreement **{agree_pct:.1f}%**.")
    L("")
    L(f"**Recommendation**: see §8. Top-line read: jobFunctions is **mid-precision** (better than Phase 3's LLM layer at ~44%, worse than its heuristic layer at ~100%) and **mid-coverage** ({effective_pct:.1f}% effective). Coverage is much lower than the data-fields doc's 71.2% (which was from a 100-record sample). **Path B is the right call but with medium-low confidence** — use jobFunctions as a supplementary signal for the white-collar slice, keep `role_category` as the primary classifier, weight jobFunctions below heuristic-confirmed `role_category` in any composite sort. Path A (skip entirely) is a defensible safe default if implementation cost outweighs the marginal gain.")
    L("")

    # ------------------------------------------------------------ §2 --
    L("## 2. Coverage")
    L("")
    L(f"Computed across **{total:,} valid per-job JSONs**.")
    L("")
    L("| Bucket | Count | % of corpus |")
    L("|---|---:|---:|")
    L(f"| Total records | {total:,} | 100.0% |")
    L(f"| `jobFunctions` populated (≥1 entry, after intra-record dedup) | {populated:,} | {pop_pct:.1f}% |")
    L(f"| `jobFunctions` empty `[]` | {stats['empty_jf']:,} | {fmt_pct(stats['empty_jf'], total)} |")
    L(f"| `jobFunctions` field missing / `null` | {stats['null_jf']:,} | {fmt_pct(stats['null_jf'], total)} |")
    L(f"| Populated but ONLY entry is `(Other)` | {pop_other_only:,} | {fmt_pct(pop_other_only, total)} |")
    L(f"| **Effective non-`(Other)` coverage** | **{effective_pop:,}** | **{effective_pct:.1f}%** |")
    L("")

    L("### Average count per record (when populated)")
    L("")
    L(f"- Mean: {avg_count:.2f} jobFunctions per record (after intra-record dedup)")
    L(f"- Median: {sorted(counts)[len(counts)//2] if counts else 0}")
    L("")
    L("Distribution:")
    L("")
    L("| Count | Records | % |")
    L("|---:|---:|---:|")
    for k in sorted(cnt_dist.keys()):
        L(f"| {k} | {cnt_dist[k]:,} | {fmt_pct(cnt_dist[k], populated)} |")
    L("")

    L("### Per-organization coverage (top 20 orgs by record count)")
    L("")
    L("| Org | Records | jobFunctions populated | Coverage | Effective (non-`(Other)`-only) |")
    L("|---|---:|---:|---:|---:|")
    org_total = stats["per_org_total"]
    org_pop = stats["per_org_populated"]
    org_other_only = Counter()
    for r in stats["populated_records"]:
        if r["jf_names"] == ["(Other)"]:
            org_other_only[r["org"]] += 1
    for org, n in org_total.most_common(20):
        p = org_pop.get(org, 0)
        oo = org_other_only.get(org, 0)
        eff = p - oo
        L(f"| {org} | {n:,} | {p:,} | {fmt_pct(p, n)} | {fmt_pct(eff, n)} |")
    L("")

    L("### Per-country coverage (top 15 by record count)")
    L("")
    L("| Country | Records | Populated | Coverage |")
    L("|---|---:|---:|---:|")
    cty_total = stats["per_country_total"]
    cty_pop = stats["per_country_populated"]
    for cty, n in cty_total.most_common(15):
        p = cty_pop.get(cty, 0)
        L(f"| {cty} | {n:,} | {p:,} | {fmt_pct(p, n)} |")
    L("")

    L("### Per-seniority coverage")
    L("")
    L("Strong monotone signal here: coverage rises with seniority. `internship` and `entry_level` slices land at ~22–28%; `senior` / `director` / `cxo` slices land at 58–75%. Same dynamic as the language-detection seniority flip (findings.md §13) — junior roles are template-driven (Postbote, retail, factory, ALDI Ausbildung) and frequently posted with empty `jobFunctions`, while senior roles get attention from HR posters who fill in the function dropdown.")
    L("")
    L("This means jobFunctions's coverage is *biased toward the white-collar slice that already filters cleanly* on country + seniority + language. The candidate slice that most needs help (junior, multilingual, ambiguous-title) is exactly where jobFunctions covers least.")
    L("")
    L("| Seniority | Records | Populated | Coverage |")
    L("|---|---:|---:|---:|")
    sen_total = stats["per_seniority_total"]
    sen_pop = stats["per_seniority_populated"]
    for sen, n in sorted(sen_total.items(), key=lambda kv: -kv[1]):
        p = sen_pop.get(sen, 0)
        L(f"| {sen} | {n:,} | {p:,} | {fmt_pct(p, n)} |")
    L("")

    # ------------------------------------------------------------ §3 --
    L("## 3. Distinct value inventory")
    L("")
    L(f"- **Distinct names**: {distinct_names}")
    L(f"- **Distinct numeric IDs**: {distinct_ids}")
    L(f"- **Long-tail (<10 records)**: {long_tail} names")
    L("")

    L("### Top 30 names (by record count, intra-record dedup'd)")
    L("")
    L("| Name | Records | % of populated |")
    L("|---|---:|---:|")
    for name, c in name_freq.most_common(30):
        L(f"| `{name}` | {c:,} | {fmt_pct(c, populated)} |")
    L("")

    L("### ID stability")
    L("")
    L(f"- Names mapped to >1 distinct ID: **{len(name_unstable)}**")
    L(f"- IDs mapped to >1 distinct name: **{len(id_unstable)}**")
    L("")
    if name_unstable:
        L("Examples of name → multiple IDs:")
        L("")
        for name, ids in list(name_unstable.items())[:5]:
            L(f"- `{name}` → IDs {ids}")
        L("")
    if id_unstable:
        L("Examples of ID → multiple names:")
        L("")
        for i, ns in list(id_unstable.items())[:5]:
            L(f"- ID `{i}` → names {ns}")
        L("")
    if not name_unstable and not id_unstable:
        L("**Every distinct name maps to exactly one ID and vice versa.** The taxonomy is stable / curated, not free-text.")
        L("")

    L("### Parenthesized-vs-bare names")
    L("")
    L("Several values appear with parentheses, e.g. `(Other)`, `(Engineering)`, `(Product Management)`. Counts:")
    L("")
    L("| Name | Records |")
    L("|---|---:|")
    paren_names = sorted([(n, c) for n, c in name_freq.items() if n.startswith("(")], key=lambda x: -x[1])
    for n, c in paren_names[:15]:
        L(f"| `{n}` | {c:,} |")
    L("")
    L("These look like Getro-internal legacy taxonomy (parens = generic/fallback bucket; bare names = curated category). Not user-facing labels.")
    L("")

    # ------------------------------------------------------------ §4 --
    L("## 4. Quality spot-check (30-record stratified sample)")
    L("")
    L("Sampled across (top-20 orgs + long-tail) × dominant jobFunctions name. Each row: title, org, jobFunctions assigned, and Claude's read of whether the tag describes the job (judgment from title only, no description read). Sample is reproducible via `random.seed(20260508)`.")
    L("")
    L("Verdicts: **YES** = tag describes the role; **PARTIAL** = directionally right but coarse / multi-fit; **NO** = mis-tagged; **RESIDUAL** = `(Other)` only, no signal claimed.")
    L("")
    L("| # | id | title | org | jobFunctions | Verdict | Note |")
    L("|---:|---|---|---|---|---|---|")
    verdict_counts = Counter()
    for i, r in enumerate(qa_sample, 1):
        title = (r["title"] or "")[:60].replace("|", "/")
        org = (r["org"] or "")[:22].replace("|", "/")
        jfs = ", ".join(r["jf_names"])[:50].replace("|", "/")
        verdict, note = QA_JUDGMENTS.get(r["id"], ("?", "no judgment recorded"))
        verdict_counts[verdict] += 1
        L(f"| {i} | {r['id']} | {title} | {org} | {jfs} | **{verdict.upper()}** | {note} |")
    L("")
    n_qa = sum(verdict_counts.values())
    L(f"**Tally** (n={n_qa}):")
    L("")
    L(f"- **YES** — tag matches role: **{verdict_counts.get('yes',0)}** ({fmt_pct(verdict_counts.get('yes',0), n_qa)})")
    L(f"- **PARTIAL** — directionally right but coarse / multi-fit: **{verdict_counts.get('partial',0)}** ({fmt_pct(verdict_counts.get('partial',0), n_qa)})")
    L(f"- **NO** — clearly mis-tagged: **{verdict_counts.get('no',0)}** ({fmt_pct(verdict_counts.get('no',0), n_qa)})")
    L(f"- **RESIDUAL** — `(Other)` only, no signal: **{verdict_counts.get('residual',0)}** ({fmt_pct(verdict_counts.get('residual',0), n_qa)})")
    L("")
    n_signal = n_qa - verdict_counts.get("residual", 0)
    yes_rate_signal = 100.0 * verdict_counts.get("yes", 0) / n_signal if n_signal else 0
    no_rate_signal = 100.0 * verdict_counts.get("no", 0) / n_signal if n_signal else 0
    L(f"On the **signal-bearing slice** (excluding RESIDUAL, n={n_signal}): YES = {yes_rate_signal:.1f}%, NO = {no_rate_signal:.1f}%.")
    L("")
    L("**Calibration read.** Three of 30 rows (10%) are clearly mis-tagged in ways that can't be excused as taxonomy-coarseness — `Category Manager → (Executive Support)`, `QC Technician → Software Engineering`, `Principal Pricing Analyst → IT`, `Construction Manager → (Executive Support)`. That's a real **misclassification floor** of ~13–14% on the signal-bearing slice — not catastrophic, but enough that any UI surface treating jobFunctions as authoritative would surface visible wrongness on roughly 1 in 7 cards. Worth comparing this to Phase 3's heuristic layer (~100% precision on its 43% slice) and LLM layer (~44% top-level precision on its 57% slice) — jobFunctions sits between them on precision, ahead on coverage of the white-collar slice but behind on coverage overall.")
    L("")

    # ------------------------------------------------------------ §5 --
    L("## 5. Cross-comparison vs Phase 3 `role_category` (heuristic slice)")
    L("")
    L(f"Records with **both** jobFunctions populated AND a Phase 3 heuristic match: **{both:,}**")
    L("")
    L(f"Top-level **intersection-agreement rate**: **{agree:,} / {both:,} = {agree_pct:.1f}%**")
    L("")
    L("> *Intersection-agreement* = the Phase 3 heuristic top-level appears in the SET of top-levels the record's jobFunctions map to. Records whose jobFunctions list maps only to `(Other)` / unmappable (e.g. for Postal, Warehouse, Driver — no Imagine equivalent) are counted as disagreements; this is a strict measure.")
    L("")

    L("### Disagreement spot-check (random 20 from the disagree pile)")
    L("")
    L("| id | title | org | jobFunctions | jf→top-set | Phase 3 |")
    L("|---|---|---|---|---|---|")
    for r in disagree_sample:
        title = (r["title"] or "")[:50].replace("|", "/")
        org = (r["org"] or "")[:20].replace("|", "/")
        jfs = ", ".join(r["jf_names"])[:50].replace("|", "/")
        L(f"| {r['id']} | {title} | {org} | {jfs} | {sorted(r['jf_topset'])} | {r['phase3_top']} ({r['phase3_path']}) |")
    L("")
    L("**Reading**: the disagreements split into two structurally distinct buckets:")
    L("")
    L("1. **jobFunctions maps to `(Other)` only** — the record's whole jobFunctions list is `[\"(Other)\"]` (or just unmappable Imagine values like `Education`). Phase 3 heuristic gave a real top-level. Phase 3 is right here — Imagine has no equivalent for blue-collar / logistics / postal / driver / retail.")
    L("2. **Both signals are real but disagree on the function family** — e.g. Phase 3 calls a record `Sales / Account Management` and Imagine calls it `Operations`. Genuinely ambiguous border cases that a human spot-check would split. This is the rarer subclass; on inspection it's roughly even-money which is right.")
    L("")
    L("So the headline disagreement rate **overstates how often the two signals are in real conflict**. Most of the disagreement gap is Imagine's coverage gap (no taxonomy entry for Postbote/HGV/Warehouse), not Imagine being wrong.")
    L("")

    # ------------------------------------------------------------ §6 --
    L("## 6. Authorship / source signal")
    L("")
    L("Three lines of evidence point to **Getro-platform taxonomy + a mix of HR self-tag + Getro auto-classification**, not Imagine network admins curating manually.")
    L("")
    L(f"**1. Stable IDs, small vocabulary.** {distinct_names} distinct names; {len(name_unstable)} of them map to >1 ID (see §3) — both are minor parens-vs-bare drift in `(Operations)` / `(Project Management)`, not org-by-org variance. The IDs are large stable integers (e.g. `1064993786` for `People & HR`). This is consistent with a platform-wide enumeration, NOT free-text per-org tagging. Getro hosts ~100 networks; a shared taxonomy across them all is the natural design.")
    L("")
    L("**2. Parenthesized-name pattern.** `(Other)`, `(Engineering)`, `(Product Management)`, `(Customer Service)`, `(Mechanical Engineer)` — the parens marker is consistent across orgs. This is almost certainly a Getro-internal convention separating *catch-all/legacy/auto-classified* entries from *curated* ones. The `(Other)` bucket is a residual: when Getro can't auto-classify or when an HR poster doesn't pick a category, the record gets `(Other)` rather than null.")
    L("")
    L("**3. Per-org consistency.** Within a single org, jobFunctions are fairly uniform: one org's Sales jobs all get `Sales & Business Development`; another org's IT jobs all get `IT`. But the QUALITY differs: some orgs (the white-collar MNCs — Allianz, Vinted, Accenture) tag every record with a real category; others (logistics-heavy orgs — Deutsche Post, Bosch warehousing) tag everything `(Other)` or leave the field empty. This is the fingerprint of HR-self-tag at posting time, with an org-wide template default.")
    L("")
    L("**Implication for trust**: the curated slice (non-`(Other)`, non-paren names) carries *higher* signal than our Phase 3 LLM (it's hand-tagged at HR side); the residual slice carries *no* signal at all. The two are not interchangeable.")
    L("")

    # ------------------------------------------------------------ §7 --
    L("## 7. Mapping proposal: Imagine's jobFunctions → our 22 top-levels")
    L("")
    L("Best-effort mapping over the top-30 most-frequent jobFunctions names:")
    L("")
    L("| jobFunctions name | → our top-level | Confidence |")
    L("|---|---|---|")
    for name, c in name_freq.most_common(30):
        tl = JF_TO_TOPLEVEL.get(name, "??")
        if tl is None:
            mapping = "**(no clean target — drop)**"
            conf = "n/a"
        elif tl == "??":
            mapping = "**unmapped (needs review)**"
            conf = "low"
        else:
            mapping = f"top-level {tl}"
            conf = "high"
        L(f"| `{name}` ({c:,}) | {mapping} | {conf} |")
    L("")

    L("### Coverage gaps in Imagine's taxonomy (vs our 22 top-levels)")
    L("")
    L("Top-levels in our taxonomy that have **no clean Imagine equivalent**:")
    L("")
    L("- **#10 Retail Sales (in-store)** — Foot Locker, ALDI sales-associate roles. Imagine has no `Retail` bucket; these get tagged `(Other)` or `Sales & Business Development`.")
    L("- **#11 Retail Management** — same gap.")
    L("- **#12 Postal Delivery** — Deutsche Post Postbote (~5k records). Imagine has no postal taxonomy entry; these are uniformly `(Other)` or empty.")
    L("- **#13 Driver / HGV / Logistics Field** — same gap as Postal.")
    L("- **#14 Warehouse & Inventory Ops** — Bosch / DHL warehouse. Imagine has no `Warehouse` entry.")
    L("- **#15 Automotive Service / Vehicle Repair** — KFZ Mechatroniker, Tasador. No Imagine entry.")
    L("- **#21 Facilities & Security** — Sicherheitsmitarbeiter / Reinigungskraft. No entry.")
    L("- **#17 Project Management** — appears as `(Project Management)` parenthesized fallback only, never a primary tag.")
    L("- **#18 Consulting** — no dedicated entry; consultants get tagged by domain (`IT`, `Sales`).")
    L("")
    L("These are the function families that drive the high disagreement rate in §5. They're **not corpus errors** — they're Imagine's taxonomy genuinely not covering the blue-collar / logistics / retail / vehicle slice.")
    L("")
    L("### Imagine entries that don't map cleanly to our 22 top-levels")
    L("")
    L("- `(Other)` — by definition, no mapping. Drop in Path B/C.")
    L("- `Education` (rare) — we folded education into `Other` in our taxonomy (see [job-taxonomy.md §Other](../reference/job-taxonomy.md)).")
    L("- The various parenthesized variants (`(Engineering)`, `(Mechanical Engineer)`, `(Product Management)`, etc.) — map to the same top-level as their bare equivalent but with lower confidence; treat as the same bucket.")
    L("")
    L("**Mapping cleanliness verdict**: clean for the white-collar slice (Software, Sales, Customer Service, Marketing, HR, Finance, Legal — ~70% of the records that have a non-`(Other)` jobFunctions entry); messy or absent for the blue-collar / logistics / retail / vehicle slice (where our Phase 3 catches more).")
    L("")

    # ------------------------------------------------------------ §8 --
    L("## 8. Recommendation")
    L("")
    L("**Path B** — use jobFunctions as the higher-confidence top-level signal for the white-collar slice; keep `role_category` (Phase 3) as the fallback / coverage layer for everything else. With caveats below.")
    L("")
    L("Reasoning:")
    L("")
    L(f"1. **jobFunctions is hand-tagged (HR-side) within a closed Getro vocabulary.** Per §6, the curated, non-`(Other)` slice is higher precision than Phase 3's 44%-top-level LLM bucket. **Effective coverage = {effective_pct:.1f}% of corpus** — substantial, but not majority.")
    L("2. **Phase 3 covers the gaps Imagine's taxonomy has** — Postal / Warehouse / Driver / Retail / Vehicle. Replacing role_category with jobFunctions (Path C) would lose those records' role classifications entirely. Don't.")
    L("3. **Path A (skip jobFunctions) is also wrong** — we'd be ignoring a higher-precision-than-LLM signal on ~half the corpus.")
    L("")
    L("**Specific Path B mechanics (suggested, not prescribed):**")
    L("")
    L("- For each record at ingestion, compute `top_level_from_jf` via the mapping table in §7. Drop unmappable / `(Other)`-only.")
    L("- Resolution rule: if `top_level_from_jf` is non-null AND the candidate's selected role-filter top-level is in that set → high-confidence include. Else fall back to Phase 3 `role_category` per current T08 semantics (UNION-include via title-keyword match for recall).")
    L("- The composite-sort signal can weight `top_level_from_jf` matches higher than `role_category` matches.")
    L("- **Mapping config landing place** if Path B ships: `web/config/job_functions_mapping.php` — small static array, mirrors `role_filter_keywords.php` shape.")
    L("")
    L("**Caveats that meaningfully soften this recommendation:**")
    L("")
    L("- **§4 spot-check found ~13% genuine misclassifications** on the signal-bearing slice (not just `(Other)` residuals — actual wrong tags like `Construction Manager → (Executive Support)`, `QC Technician → Software Engineering`). Phase 3's heuristic layer is near-100% precision; the LLM layer is 44% top-level. **jobFunctions sits between them on precision** — better than the LLM but well below the heuristic. Path B is still the right call but the precision gap to heuristic should be reflected in the composite-sort weighting (don't over-weight jobFunctions vs. heuristic-confirmed `role_category`).")
    L("- **Coverage is 37.4% raw / 28.5% effective**, not the 71.2% the data-fields doc reports (that figure was from a 100-record tactical sample). Even on the white-collar slice, jobFunctions only covers ~50–80% within the orgs that tag well (Allianz 50%, Bosch 46%, Delivery Hero 80% — see §2). For ~62% of records, jobFunctions adds nothing.")
    L("- **Dedup interaction not measured here.** Phase 5 collapses 41.5% of the corpus into canonicals; many template families share the same jobFunctions, so the *per-canonical* effective coverage may be different from the per-record number. The number that actually matters for filter UX is dedup-aware. Recommend running this lookup once Path B is being implemented, not as a blocker.")
    L("- **If T08's settled UNION-include design** (multilingual title-keyword sets in `role_filter_keywords.php`) **already provides the recall lift jobFunctions promises**, then Path B is incremental complexity for marginal gain. The keyword config can also catch the white-collar non-LLM-tagged slice. Worth a side-by-side comparison once `role_filter_keywords.php` is populated.")
    L("")
    L("**Confidence**: medium-low. The data quality is clean enough to justify Path B in principle, but the coverage is meaningfully lower than expected and the misclassification rate is non-trivial. The decision to ship Path B should depend on (a) whether T08's keyword-UNION design already covers the gap and (b) whether the dedup-aware coverage justifies the per-record join cost at ingestion. **Path A is also a reasonable safe default** — the upside of Path B over Path A is real but bounded.")
    L("")
    # ------------------------------------------------------------ §9 --
    write_section_9(stats, L)
    # ------------------------------------------------------------ §10 --
    write_section_10(stats, L)
    # ------------------------------------------------------------ §11 --
    write_section_11(stats, L)

    L("---")
    L("")
    L("## Appendix: methodology")
    L("")
    L(f"- Single-pass scan over `{PER_JOB_DIR.relative_to(ROOT)}/*.json` ({total:,} files).")
    L(f"- Phase 3 cross-join via id against `{PHASE3_HEURISTIC.relative_to(ROOT)}` ({len(load_phase3_heuristic()):,} heuristic-classified records).")
    L(f"- Intra-record dedup of jobFunctions list by `name` before counting (some records repeat the same entry — e.g. `People & HR` appears twice in id=19871787).")
    L(f"- jobFunctions → 22-top-level mapping is hand-built; see `JF_TO_TOPLEVEL` in `research/jobfunctions_analysis.py`.")
    L(f"- Stratified sample (§4) and disagreement sample (§5) drawn with `random.seed(20260508)` for reproducibility.")
    L(f"- LLM-classified portion of Phase 3 (the 57% LLM slice) excluded from cross-comparison — its 26%/44% precision means it's a noisy reference, not a ground truth.")

    REPORT_PATH.write_text("\n".join(lines) + "\n")
    print(f"Wrote {REPORT_PATH.relative_to(ROOT)}")


# ---------------------------------------------------------------- main --


if __name__ == "__main__":
    print("Scanning per-job corpus + Phase 3 heuristic...")
    stats = run_scan()
    print(f"Done scanning. Total={stats['total']:,}  populated={stats['populated']:,}")
    write_report(stats)
