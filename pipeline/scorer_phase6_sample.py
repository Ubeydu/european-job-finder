"""Phase 6 — composite scorer calibration sampler.

Increment 4 of issue #85. Produces a 40-query stratified calibration set for
hand-labelling. The labelled output drives the post-#30 weight-vector
calibration of `App\\Imagine\\Search\\CompositeScorer`.

Per `docs/investigation/scorer_phase6_briefing.md` — read that briefing first
for the methodology, strata, and labelling rubric. This script just draws
the unlabeled candidate queries.

Strata (5 queries each, 40 total):
  A — Exact title (verbatim from real listings)
  B — Partial title (2–3 word substring of real titles)
  C — Tech tokens (from a curated subset of pipeline/tech_vocabulary.py)
  D — Role / occupation (curated Anglo role names)
  E — Free-text + country filter
  F — Free-text + role_top_level filter
  G — Free-text + language filter (set-subset)
  H — Filter-only (no free-text)

Deterministic per --seed (default 42).

Run from project root (stdlib only — no venv needed):
    python3 pipeline/scorer_phase6_sample.py \\
        --output pipeline/data/scorer_phase6/queries_calibration.jsonl \\
        --seed 42

Output: one JSON object per line. Each entry has at minimum {id, stratum,
query, ...filter fields}. The `imagine:scorer-bench` artisan command can
consume this directly.
"""
import argparse
import json
import random
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "web" / "database" / "database.sqlite"
DEFAULT_OUTPUT = ROOT / "pipeline" / "data" / "scorer_phase6" / "queries_calibration.jsonl"

# --- Curated inputs ---------------------------------------------------------

# Stratum C — tech tokens. Chosen from pipeline/tech_vocabulary.py with
# emphasis on corpus-significant terms per investigation/tech_phase4_*.md.
# Mix of programming language, framework, cloud, enterprise software.
TECH_TOKENS = [
    "python",
    "react",
    "sap",
    "aws",
    "kubernetes",
    "java",
    "salesforce",
    "excel",
    "sql",
    "typescript",
]

# Stratum D — common Anglo role names. Chosen for clear corpus presence per
# reference/job-taxonomy.md and to span multiple top-level categories
# (Software, Sales, Operations, Marketing, Data).
ROLE_NAMES = [
    "Backend Engineer",
    "Sales Manager",
    "Delivery Driver",
    "Marketing Specialist",
    "Data Scientist",
    "Project Manager",
    "Product Manager",
    "Customer Service Representative",
    "Operations Manager",
    "Software Engineer",
]

# Stratum E rotation — countries with strong corpus coverage per
# findings.md §13. Each stratum-E query pairs a free-text query with one
# country; 5 queries → rotate through 5 countries.
COUNTRY_ROTATION = ["Germany", "Spain", "France", "Netherlands", "United Kingdom"]

# Stratum F — pairings of free-text query × role_top_level filter, chosen
# so each combination has a meaningful intersection in the corpus. Random
# rotation isn't safe: "python" + Retail Management → 0 results; "Backend
# Engineer" + Finance → 0 results. Hand-curated pairs:
#   1 = Software & Data Engineering
#   4 = Sales
#   6 = Marketing
#  11 = Retail Management
#  19 = Finance
STRATUM_F_PAIRS = [
    ("python",            1),   # Software → strong corpus presence
    ("Backend Engineer",  1),   # Software role-name query
    ("manager",           4),   # Sales managers
    ("specialist",        6),   # Marketing specialists
    ("controller",       19),   # Finance controllers
]

# Stratum G — language sets. Set-subset semantics: `languages=[en,de]` means
# "candidate speaks EN and DE; include any job whose requires_languages is
# a subset of that." 5 rotations.
LANGUAGE_SETS = [
    ["en"],
    ["en", "de"],
    ["en", "fr"],
    ["en", "es"],
    ["en", "de", "fr"],
]

# Stratum H — 5 hand-crafted filter-only combinations.
FILTER_ONLY_QUERIES = [
    {"countries": ["Germany"]},
    {"countries": ["Spain"], "roles_top_level": [1]},
    {"seniority": ["mid_senior"], "work_mode_buckets": ["remote"]},
    {"countries": ["France"], "languages": ["en", "fr"]},
    {"countries": ["Germany"], "seniority": ["senior"], "languages": ["en", "de"]},
]


# --- Helpers ----------------------------------------------------------------

def fetch_active_titles(cursor: sqlite3.Cursor, limit: int) -> list[tuple[int, str]]:
    """Return (id, title) tuples for active-canonical English-primary
    listings, ordered by DLU desc so the sample skews fresher.

    EN-primary filter rationale: the candidate's default language profile
    is ['en'] per config/imagine_defaults.php. Strata A and B draw from
    real listings; if a German/Italian/French title is drawn, the
    candidate's EN-only language filter strips the listing at Layer 1
    and the calibration query returns 0 results. Multilingual coverage
    is provided by strata G (free-text + language filter) and H
    (filter-only) which set `languages` explicitly.
    """
    cursor.execute(
        """
        SELECT id, title FROM listings
        WHERE is_canonical = 1 AND is_polluted = 0 AND is_deleted = 0
          AND title IS NOT NULL AND TRIM(title) != ''
          AND primary_language = 'en'
        ORDER BY description_last_updated_at DESC
        LIMIT ?
        """,
        (limit,),
    )
    return [(row[0], row[1]) for row in cursor.fetchall()]


def is_distinctive_title(title: str) -> bool:
    """Filter out generic / template-y titles for stratum A. Stratum A wants
    titles where 'this listing is the right answer' is unambiguous.
    """
    t = title.strip()
    if len(t) < 12 or len(t) > 80:
        return False
    # Drop language tags + gender clauses for the length check.
    cleaned = re.sub(r"\s*\([mfdwxhf/\\\-\s]+\)\s*", " ", t, flags=re.IGNORECASE).strip()
    if len(cleaned) < 10:
        return False
    # Drop generic template titles.
    generic_prefixes = {
        "sales representative", "sales associate", "customer service",
        "delivery associate", "delivery driver", "merchandiser",
        "store associate", "retail associate",
    }
    if any(cleaned.lower().startswith(p) for p in generic_prefixes):
        return False
    return True


# Small multilingual stopword list — words to AVOID anchoring a stratum-B
# substring on. A substring made entirely of stopwords ("für Schutz und",
# "Studente Studentessa") returns 0 FTS results and is useless for
# labelling.
STRATUM_B_STOPWORDS = {
    # English
    "the", "and", "for", "with", "of", "in", "to", "at", "by",
    # German
    "der", "die", "das", "und", "für", "mit", "von", "bei", "im", "in",
    "zu", "den", "dem", "des", "ein", "eine",
    # French
    "le", "la", "les", "de", "du", "des", "et", "pour", "avec", "dans",
    "un", "une",
    # Italian / Spanish
    "il", "lo", "gli", "che", "di", "del", "della", "el", "los", "las",
    "y", "para", "con",
}


def extract_substring(title: str, rng: random.Random) -> str | None:
    """Pick a 2–3 word contiguous substring from a title for stratum B.
    Strips parenthetical language/gender tags first; rejects substrings
    whose tokens are all stopwords. Returns None when no acceptable
    substring exists (caller skips to next title).
    """
    cleaned = re.sub(r"\s*\([^)]*\)\s*", " ", title).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    words = [w for w in cleaned.split() if len(w) > 1]
    if len(words) < 2:
        return None
    # Try several random spans; accept the first one with at least one
    # non-stopword token. Cap at 8 attempts to keep runtime bounded.
    for _ in range(8):
        span = rng.choice([2, 3]) if len(words) >= 3 else 2
        start = rng.randint(0, len(words) - span)
        candidate_words = words[start : start + span]
        if any(w.lower() not in STRATUM_B_STOPWORDS for w in candidate_words):
            return " ".join(candidate_words)
    return None


def build_stratum_a(cursor: sqlite3.Cursor, rng: random.Random) -> list[dict]:
    """Stratum A: 5 exact-title queries from distinctive real listings."""
    candidates = fetch_active_titles(cursor, limit=1000)
    distinctive = [(i, t) for i, t in candidates if is_distinctive_title(t)]
    rng.shuffle(distinctive)
    picks = distinctive[:5]
    return [
        {
            "id": f"stratumA_q{idx + 1:02d}",
            "stratum": "A",
            "query": title,
            "_source_listing_id": listing_id,  # informational; bench ignores _-prefixed keys
        }
        for idx, (listing_id, title) in enumerate(picks)
    ]


def build_stratum_b(cursor: sqlite3.Cursor, rng: random.Random) -> list[dict]:
    """Stratum B: 5 partial-title 2–3 word substring queries.
    Skips titles where no content-word substring is available
    (e.g. titles consisting only of stopwords + role keywords already
    used by another stratum).
    """
    candidates = fetch_active_titles(cursor, limit=1000)
    distinctive = [(i, t) for i, t in candidates if is_distinctive_title(t)]
    rng.shuffle(distinctive)
    out = []
    seen = set()
    for listing_id, title in distinctive:
        sub = extract_substring(title, rng)
        if sub is None or sub.lower() in seen or len(sub) < 5:
            continue
        seen.add(sub.lower())
        out.append({
            "id": f"stratumB_q{len(out) + 1:02d}",
            "stratum": "B",
            "query": sub,
            "_source_listing_id": listing_id,
            "_source_title": title,
        })
        if len(out) == 5:
            break
    return out


def build_stratum_c(rng: random.Random) -> list[dict]:
    """Stratum C: 5 tech tokens."""
    tokens = TECH_TOKENS[:]
    rng.shuffle(tokens)
    return [
        {"id": f"stratumC_q{idx + 1:02d}", "stratum": "C", "query": tok}
        for idx, tok in enumerate(tokens[:5])
    ]


def build_stratum_d(rng: random.Random) -> list[dict]:
    """Stratum D: 5 role / occupation queries."""
    roles = ROLE_NAMES[:]
    rng.shuffle(roles)
    return [
        {"id": f"stratumD_q{idx + 1:02d}", "stratum": "D", "query": role}
        for idx, role in enumerate(roles[:5])
    ]


def build_stratum_e(rng: random.Random) -> list[dict]:
    """Stratum E: free-text + country. 5 free-text queries × 5 countries (rotation)."""
    queries = (TECH_TOKENS[:3] + ROLE_NAMES[:2])
    rng.shuffle(queries)
    return [
        {
            "id": f"stratumE_q{idx + 1:02d}",
            "stratum": "E",
            "query": q,
            "countries": [COUNTRY_ROTATION[idx % len(COUNTRY_ROTATION)]],
        }
        for idx, q in enumerate(queries[:5])
    ]


def build_stratum_f(rng: random.Random) -> list[dict]:
    """Stratum F: free-text + role_top_level filter. Uses hand-curated
    pairings so each combination has a meaningful intersection (random
    rotation produces 0-result queries like 'python' + Retail Management).
    """
    pairs = STRATUM_F_PAIRS[:]
    rng.shuffle(pairs)
    return [
        {
            "id": f"stratumF_q{idx + 1:02d}",
            "stratum": "F",
            "query": q,
            "roles_top_level": [role_id],
        }
        for idx, (q, role_id) in enumerate(pairs[:5])
    ]


def build_stratum_g(rng: random.Random) -> list[dict]:
    """Stratum G: free-text + language filter."""
    queries = (TECH_TOKENS[:3] + ROLE_NAMES[:2])
    rng.shuffle(queries)
    return [
        {
            "id": f"stratumG_q{idx + 1:02d}",
            "stratum": "G",
            "query": q,
            "languages": LANGUAGE_SETS[idx % len(LANGUAGE_SETS)],
        }
        for idx, q in enumerate(queries[:5])
    ]


def build_stratum_h() -> list[dict]:
    """Stratum H: filter-only (no free-text). 5 hand-crafted combinations."""
    return [
        {"id": f"stratumH_q{idx + 1:02d}", "stratum": "H", **flt}
        for idx, flt in enumerate(FILTER_ONLY_QUERIES)
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to listings SQLite DB.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output JSONL path.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    args = parser.parse_args()

    if not args.db.exists():
        sys.stderr.write(f"DB not found: {args.db}\n")
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)

    rng = random.Random(args.seed)

    conn = sqlite3.connect(str(args.db))
    cursor = conn.cursor()

    queries: list[dict] = []
    queries += build_stratum_a(cursor, rng)
    queries += build_stratum_b(cursor, rng)
    queries += build_stratum_c(rng)
    queries += build_stratum_d(rng)
    queries += build_stratum_e(rng)
    queries += build_stratum_f(rng)
    queries += build_stratum_g(rng)
    queries += build_stratum_h()

    conn.close()

    with args.output.open("w", encoding="utf-8") as f:
        for entry in queries:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"Wrote {len(queries)} queries to {args.output}")
    stratum_counts: dict[str, int] = {}
    for q in queries:
        stratum_counts[q["stratum"]] = stratum_counts.get(q["stratum"], 0) + 1
    for s in sorted(stratum_counts):
        print(f"  Stratum {s}: {stratum_counts[s]} queries")

    return 0


if __name__ == "__main__":
    sys.exit(main())
