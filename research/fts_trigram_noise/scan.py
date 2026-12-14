"""FTS5 trigram substring-noise scan for issue #107.

Walks every term in `tech_terms.canonical_name` plus a small list of common
English words, measures the gap between FTS5-trigram MATCH hits and tight
word-bounded regex matches, and dumps a JSON data file + a draft markdown
report.

Background: the V1 search engine uses SQLite FTS5 with `tokenize=trigram`
(picked in #29 to catch German compound substrings like `bote` → Postbote
and `kube` → kubernetes). The same substring-matching mechanism makes `react`
match `reactive` / `reactor` / `Bioreactor`, `rust` match `trust` / `robust`,
etc. — the #107 class. This script quantifies the class corpus-wide.

Methodology (tight, not the conservative LIKE estimate the issue body uses):

  For each candidate term:
    1. Run FTS5 `MATCH '"<term>"'` against the active-corpus listings
       (is_canonical=1 AND is_deleted=0 AND is_polluted=0 — same baseline
       the candidate-facing UI applies).
    2. For each hit row, pull title + description_text + indexed_org_name
       from `listings_fts` (self-contained — text stored in the virtual
       table). Apply Python regex `\\b<term>\\b` (case-insensitive) over
       the three fields.
    3. word_bounded = hits where the term appears as a real word.
       noise_pct = 1 − word_bounded / fts_hits.
    4. For high-noise terms (noise_pct > 50%), capture 5 random sample
       excerpts of the noise rows so the report can show what was matching
       and why.

Stdlib only. Idempotent — rerun overwrites the JSON + report.

Output:
  - research/fts_trigram_noise/data/noise_table.json — full per-term data.
  - docs/investigation/fts_trigram_noise.md — six-section report (§1
    methodology, §2 full noise table, §3 common-English probes, §4 sample
    excerpts, §5 fix-option weigh-up + empirical Option-A validation, §6
    recommendation). All sections rendered by `render_draft_report`.

Usage:
    python3 research/fts_trigram_noise/scan.py
    python3 research/fts_trigram_noise/scan.py --db /custom/path.sqlite

Per #107 workflow: this script lives in the worktree but is intended to be
RUN FROM MAIN (worktree warning). Reads against the symlinked DB are safe
either way; writes go to `research/fts_trigram_noise/data/` and
`docs/investigation/fts_trigram_noise.md`, which are real per-worktree
paths but conservative discipline is to keep the run main-side.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sqlite3
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / "web" / "database" / "database.sqlite"
OUTDIR = Path(__file__).resolve().parent / "data"
REPORT_PATH = PROJECT_ROOT / "docs" / "investigation" / "fts_trigram_noise.md"

# Common English words used in candidate free-text search. Selected to
# answer the issue body's "tech-only or general?" question — includes
# overlapping tech/English duals (rust, spring, lead, next) plus plausible
# candidate-typed nouns (data, ops, test, art, lab).
COMMON_ENGLISH_PROBES: list[str] = [
    "lead",
    "next",
    "back",
    "spring",
    "rust",
    "data",
    "ops",
    "test",
    "art",
    "lab",
]

BASELINE_FILTER = "l.is_canonical = 1 AND l.is_deleted = 0 AND l.is_polluted = 0"

SEED = 42
SAMPLES_PER_NOISY_TERM = 5
EXCERPT_RADIUS = 80  # chars on each side of the substring match in excerpts
NOISE_BUCKET_CATASTROPHIC = 0.90  # ≥90% noise
NOISE_BUCKET_SIGNIFICANT = 0.50  # 50–90%
NOISE_BUCKET_MODERATE = 0.20  # 20–50%
# < 20% = clean


def fetch_tech_terms(conn: sqlite3.Connection) -> list[str]:
    """All canonical_name from tech_terms, sorted alphabetically."""
    cur = conn.execute(
        "SELECT canonical_name FROM tech_terms ORDER BY canonical_name"
    )
    return [row[0] for row in cur.fetchall()]


def tokenize_like_sanitizer(query: str) -> list[str]:
    """Mirror FtsQuerySanitizer::tokenize() — split on non-word chars."""
    return [t for t in re.split(r"[^\w]+", query, flags=re.UNICODE) if t]


def trigram_indexable(term: str) -> bool:
    """SQLite FTS5 trigram tokenizer needs len>=3 to index a token."""
    return len(term) >= 3


def measure_term(conn: sqlite3.Connection, term: str) -> dict:
    """Measure fts_hits / word_bounded / noise_pct for a single-token term."""
    fts_match = f'"{term}"'

    # listings_fts is a self-contained FTS5 table (per the schema migration's
    # class doc): text is stored in the virtual table, so we can SELECT
    # indexed columns directly. Join to listings only to apply the baseline
    # filter on canonical/deleted/polluted.
    cur = conn.execute(
        f"""
        SELECT lf.rowid, lf.title, lf.description_text, lf.indexed_org_name
        FROM listings_fts lf
        JOIN listings l ON l.id = lf.rowid
        WHERE listings_fts MATCH ?
          AND {BASELINE_FILTER}
        """,
        (fts_match,),
    )
    hits = cur.fetchall()
    fts_count = len(hits)

    if fts_count == 0:
        return {
            "term": term,
            "fts_hits": 0,
            "word_bounded": 0,
            "noise_pct": 0.0,
            "noise_samples": [],
        }

    word_re = re.compile(r"\b" + re.escape(term) + r"\b", flags=re.IGNORECASE)

    word_bounded = 0
    noise_rows: list[tuple] = []
    for row_id, title, body, org in hits:
        fields = (title or "", body or "", org or "")
        if any(word_re.search(f) for f in fields):
            word_bounded += 1
        else:
            noise_rows.append((row_id, title, body, org))

    noise_pct = 1.0 - (word_bounded / fts_count)

    # Collect sample excerpts for the report — only for noisy terms.
    samples: list[dict] = []
    if noise_pct > NOISE_BUCKET_SIGNIFICANT and noise_rows:
        substr_re = re.compile(re.escape(term), flags=re.IGNORECASE)
        rnd = random.Random(SEED ^ (hash(term) & 0xFFFFFFFF))
        chosen = rnd.sample(noise_rows, k=min(SAMPLES_PER_NOISY_TERM, len(noise_rows)))
        for row_id, title, body, org in chosen:
            candidates = [("description_text", body or ""), ("title", title or ""), ("indexed_org_name", org or "")]
            excerpt = None
            field_name = None
            for fname, text in candidates:
                m = substr_re.search(text)
                if m:
                    start = max(0, m.start() - EXCERPT_RADIUS)
                    end = min(len(text), m.end() + EXCERPT_RADIUS)
                    excerpt = text[start:end].replace("\n", " ").strip()
                    field_name = fname
                    break
            samples.append(
                {
                    "id": row_id,
                    "title": (title or "")[:200],
                    "matched_field": field_name,
                    "excerpt": excerpt,
                }
            )

    return {
        "term": term,
        "fts_hits": fts_count,
        "word_bounded": word_bounded,
        "noise_pct": noise_pct,
        "noise_samples": samples,
    }


def classify_bucket(noise_pct: float) -> str:
    if noise_pct >= NOISE_BUCKET_CATASTROPHIC:
        return "catastrophic"
    if noise_pct >= NOISE_BUCKET_SIGNIFICANT:
        return "significant"
    if noise_pct >= NOISE_BUCKET_MODERATE:
        return "moderate"
    return "clean"


def _bucket_count(rows: list[dict], bucket: str) -> int:
    return sum(1 for r in rows if r.get("bucket") == bucket and r["fts_hits"] > 0)


def render_draft_report(results: dict) -> str:
    """Generate docs/investigation/fts_trigram_noise.md from the scan results.

    Renders all six sections (§1 methodology, §2 full noise table, §3
    common-English probes, §4 sample excerpts, §5 fix-option weigh-up +
    empirical validation, §6 recommendation) from the data + hand-authored
    prose baked into this function. Rerunning the script overwrites the
    report; edit this function to change the prose.
    """
    meta = results["metadata"]
    tech_rows = sorted(
        results["tech_terms"]["single_word"],
        key=lambda r: (-r["noise_pct"], -r["fts_hits"], r["term"]),
    )
    eng_rows = sorted(
        results["common_english"],
        key=lambda r: (-r["noise_pct"], -r["fts_hits"], r["term"]),
    )
    n_cata = _bucket_count(tech_rows, "catastrophic")
    n_sig = _bucket_count(tech_rows, "significant")
    n_mod = _bucket_count(tech_rows, "moderate")
    n_clean = _bucket_count(tech_rows, "clean")
    n_zero = sum(1 for r in tech_rows if r["fts_hits"] == 0)
    n_hit = sum(1 for r in tech_rows if r["fts_hits"] > 0)

    lines: list[str] = []
    lines.append("# FTS5 trigram substring-noise scan (issue #107)")
    lines.append("")
    lines.append(
        "_Auto-generated by `research/fts_trigram_noise/scan.py`. Rerun the script to regenerate; do not edit the markdown directly — edit the script's `render_draft_report` function instead._"
    )
    lines.append("")

    # ───────────────────── Metadata ─────────────────────
    lines.append("## Metadata")
    lines.append("")
    lines.append(f"- Scan elapsed: {meta['elapsed_sec']:.1f}s")
    lines.append(f"- Baseline filter: `{meta['baseline_filter']}`")
    lines.append(
        f"- Noise buckets: catastrophic ≥{int(meta['noise_buckets']['catastrophic']*100)}%, "
        f"significant ≥{int(meta['noise_buckets']['significant']*100)}%, "
        f"moderate ≥{int(meta['noise_buckets']['moderate']*100)}%, "
        f"clean <{int(meta['noise_buckets']['moderate']*100)}%."
    )
    lines.append(
        f"- tech_terms scanned (single-word, indexable, ≥1 hit): {n_hit}"
    )
    lines.append(
        f"- tech_terms with 0 corpus hits: {n_zero}"
    )
    lines.append(
        f"- tech_terms skipped — multi-word, structurally lower noise risk under phrase mode: "
        f"{len(results['tech_terms']['multi_word'])}"
    )
    lines.append(
        f"- tech_terms skipped — len<3, invisible to trigram tokenizer: "
        f"{len(results['tech_terms']['too_short'])} "
        f"({', '.join('`' + t['canonical_name'] + '`' for t in results['tech_terms']['too_short'])})"
    )
    lines.append(f"- Common-English probes: {len(results['common_english'])}")
    lines.append("")
    lines.append(
        f"**Bucket distribution (tech_terms with ≥1 hit, n={n_hit})**: "
        f"catastrophic {n_cata}, significant {n_sig}, moderate {n_mod}, clean {n_clean}."
    )
    lines.append("")

    # ───────────────────── §1 — Methodology ─────────────────────
    lines.append("## §1 — Methodology")
    lines.append("")
    lines.append(
        "The V1 search engine uses SQLite FTS5 with `tokenize=trigram` "
        "(picked in [#29](https://github.com/Ubeydu/imaginejobs/issues/29) to catch "
        "German compound substrings like `bote` → Postbote and `kube` → kubernetes). "
        "The trigram tokenizer indexes every 3-character substring of the indexed "
        "text — so a query for `react` matches anywhere those trigrams sit in "
        "sequence, including inside `reactive`, `reactor`, `Bioreactor`. There are "
        "no word boundaries."
    )
    lines.append("")
    lines.append(
        "**How each percentage was derived.** Using `Rust` as a worked example:"
    )
    lines.append("")
    lines.append(
        "1. Ask FTS5 for every active-corpus listing matching `\"rust\"`. → "
        "**1,704 listings** come back (everything containing those 4 letters in "
        "a row, anywhere — `t`**rust**, `ind`**ust**`ry`, `c`**rust**`acean`, etc.)."
    )
    lines.append(
        "2. For each of those 1,704, check whether `rust` appears as a real "
        "standalone word — Python regex `\\brust\\b`, case-insensitive, across "
        "the listing's title + description text + indexed org name. → only "
        "**32 hits** are the actual word."
    )
    lines.append(
        "3. `noise_pct = 1 − 32/1704 = 98.1%`. The other 1,672 listings have "
        "`rust` only as a substring of an unrelated longer word."
    )
    lines.append("")
    lines.append(
        "Same recipe for every term in §2 and §3. The result is a tight, "
        "non-conservative measurement — strictly tighter than the LIKE-based "
        "estimate the issue body uses (which misses `react.` / `react!` / "
        "line-leading matches). Small per-term diffs (issue: `React` ~36% noise; "
        "this scan: 34.1%) are the methodology improvement, not corpus drift."
    )
    lines.append("")
    lines.append(
        "**Baseline filter.** All counts apply the same filter the V1 UI "
        "applies: `is_canonical=1 AND is_deleted=0 AND is_polluted=0`. Tombstones "
        "(per [#48](https://github.com/Ubeydu/imaginejobs/issues/48)) and "
        "polluted records (per [findings.md §11](../findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption)) "
        "don't reach search results, so they're excluded from the denominator too."
    )
    lines.append("")
    lines.append(
        "**What's excluded from §2 and why.** Multi-word `canonical_name` "
        "entries (e.g., `Machine Learning`, `Next.js`, `Cloud Run`) tokenize "
        "to 2+ tokens by the sanitizer "
        "([FtsQuerySanitizer.php](../../web/app/Imagine/Search/FtsQuerySanitizer.php)) "
        "and run in phrase mode with NEAR(100). Phrase + NEAR structurally "
        "neutralizes most substring noise (matching `next` and `js` as separate "
        "words within 100 trigrams of each other is far less promiscuous than "
        "matching `next` alone). They are still listed in the JSON for "
        "reference but kept out of §2's table. Terms with `len<3` after "
        "sanitizer tokenization (`C`, `R`, `Go`, `Qt`, `S3`, plus `C#` and `C++` "
        "which both tokenize to single-char `C`) are invisible to the trigram "
        "tokenizer entirely — they index zero matches by construction, "
        "documented as a separate known V1 trade-off "
        "([#29](https://github.com/Ubeydu/imaginejobs/issues/29))."
    )
    lines.append("")

    # ───────────────────── §2 — Full table ─────────────────────
    lines.append("## §2 — Full noise table (tech_terms, single-word, sorted by noise_pct descending)")
    lines.append("")
    lines.append("| Term | FTS hits | Word-bounded | Noise % | Bucket |")
    lines.append("| --- | ---: | ---: | ---: | --- |")
    for r in tech_rows:
        if r["fts_hits"] == 0:
            continue
        lines.append(
            f"| `{r['term']}` | {r['fts_hits']:,} | {r['word_bounded']:,} | "
            f"{r['noise_pct']*100:.1f}% | {r['bucket']} |"
        )
    zero_hit_terms = [r["term"] for r in tech_rows if r["fts_hits"] == 0]
    if zero_hit_terms:
        lines.append("")
        lines.append(
            f"**Zero corpus hits** ({len(zero_hit_terms)}): "
            + ", ".join(f"`{t}`" for t in zero_hit_terms)
            + ". Term exists in `tech_terms.canonical_name` but no listing matches "
              "even by substring; noise is undefined."
        )
    lines.append("")

    # ───────────────────── §3 — Common-English ─────────────────────
    lines.append("## §3 — Common-English probes (tech-only or general?)")
    lines.append("")
    lines.append(
        "10 short common English words a candidate might plausibly type — "
        "deliberately includes dual-use words (`rust`, `spring`, `lead`, `next`) "
        "to test whether tech-vocabulary and general-English follow the same "
        "noise pattern."
    )
    lines.append("")
    lines.append("| Term | FTS hits | Word-bounded | Noise % | Bucket |")
    lines.append("| --- | ---: | ---: | ---: | --- |")
    for r in eng_rows:
        lines.append(
            f"| `{r['term']}` | {r['fts_hits']:,} | {r['word_bounded']:,} | "
            f"{r['noise_pct']*100:.1f}% | {r['bucket']} |"
        )
    lines.append("")
    lines.append(
        "**Finding: this is not a tech-only problem.** Short 3–4-letter common "
        "English nouns are catastrophically noisy by the same mechanism — `lab` "
        "matches inside `available` / `establish` / `collaborate`; `art` matches "
        "inside `part` / `start` / `smart` / `depart`; `back` matches inside "
        "`feedback` / `background` / `tackle`. The trigram tokenizer indexes "
        "every length-3 substring, so any 3-letter word that's also a common "
        "morpheme inside longer words inherits noise from those longer words. "
        "Tech-vocabulary just happens to include many such 3-letter brand names "
        "(`Git`, `NET`, `ARM`, `iOS`, `RAG`, `ROS`, `RDS`). The longer the term, "
        "the lower the noise floor — `data` (4 chars) sits at 11%, `next` "
        "(4 chars, but ends in a less-common suffix) at 2%, while 3-letter "
        "common substrings cluster at 90%+."
    )
    lines.append("")

    # ───────────────────── §4 — Sample excerpts ─────────────────────
    lines.append("## §4 — Sample excerpts (top noisy terms)")
    lines.append("")
    lines.append(
        "5 random sample excerpts per term, drawn from the noise rows (the "
        "listings FTS matched where the term does NOT appear as a real word). "
        "The substring context shows exactly where the trigram match fired — "
        "rendering a tangential listing into the candidate's result set. "
        "Showing the catastrophic-bucket terms plus a few significant-bucket "
        "headliners; the full sample set is in `data/noise_table.json`."
    )
    lines.append("")
    # Show samples for catastrophic + first few significant terms.
    excerpt_terms = [
        r for r in tech_rows
        if r["bucket"] in ("catastrophic", "significant") and r["noise_samples"]
    ][:30]
    excerpt_terms += [
        r for r in eng_rows
        if r["bucket"] in ("catastrophic", "significant") and r["noise_samples"]
    ]

    for r in excerpt_terms:
        lines.append(
            f"### `{r['term']}` — {r['fts_hits']:,} hits, "
            f"{r['noise_pct']*100:.1f}% noise ({r['bucket']})"
        )
        lines.append("")
        for s in r["noise_samples"]:
            title = s["title"]
            excerpt = s["excerpt"]
            field = s["matched_field"]
            lines.append(f"- **{title}** (id `{s['id']}`, matched in `{field}`)")
            lines.append(f"  > …{excerpt}…")
        lines.append("")

    # ───────────────────── §5 — Fix-option weigh-up ─────────────────────
    lines.append("## §5 — Fix-option weigh-up")
    lines.append("")
    lines.append(
        "The issue body lists four candidate fixes. Each is judged against four "
        "axes: precision lift (does it cut catastrophic noise?), recall cost "
        "(does it lose legitimate matches?), per-query latency (the hot path), "
        "and code/schema surface (where the change lives + regression risk)."
    )
    lines.append("")

    # ── Option A
    lines.append("### Option A — Secondary `unicode61` FTS5 index, RANK-BLENDED with trigram")
    lines.append("")
    lines.append(
        "**Mechanism.** Add a second virtual table `listings_fts_word` with "
        "`tokenize='unicode61'` populated from the same source columns. Unicode61 "
        "is SQLite FTS5's default tokenizer and is **natively word-aware** — "
        "`rust` matches only listings where `rust` appears as a tokenized word, "
        "never as a substring. At query time, MATCH both indexes; blend their "
        "results by **rank tiers** — any listing returned by unicode61 ranks "
        "ABOVE any listing returned only by trigram; within each tier, sort by "
        "the existing column-weighted bm25 (title=10, body=1, org=5)."
    )
    lines.append("")
    lines.append(
        "**Why rank-blending, NOT zero-hit routing.** Empirically verified during "
        "this investigation: a candidate typing `postgres` gets 110 trigram hits "
        "but only 26 are word-matches; the other 84 say `PostgreSQL` (the "
        "`Postgres` substring sits inside `PostgreSQL` with no word boundary). "
        "Trigram is accidentally bridging the synonym pair. A zero-hit-routing "
        "rule (\"fall back to trigram only when unicode61 returns 0\") would "
        "never fire here — unicode61 returns 26, non-zero — so the candidate "
        "would silently lose 84 PostgreSQL matches. Rank-blending keeps both: "
        "the 26 word-bounded `Postgres` matches rank above the 84 "
        "`PostgreSQL`-via-substring matches, but both surface. Same logic for "
        "any abbreviation pair the trigram accidentally bridges."
    )
    lines.append("")
    lines.append(
        "**Cost.** Disk +30–60% on the FTS index (trigram is ~2.35× unicode61 "
        "per the [#29 spike](fts_spike.md); adding unicode61 alongside is "
        "roughly +40% net at corpus scale; tens of MB, not hundreds). Latency "
        "+~80–150 ms per query worst case (two MATCH calls). Schema: one new "
        "virtual table + repopulation in `ImportImagineData`'s "
        "`buildFullTextIndex` step. Code: a single touch in `QueryBuilder::fromAndFts` "
        "to route or union the two indexes, plus a scorer component if blending."
    )
    lines.append("")
    lines.append(
        "**Precision lift.** Maximum possible — unicode61's word semantics are "
        "exact; the catastrophic bucket disappears entirely for queries the "
        "unicode61 path serves (the 23 catastrophic + 18 significant tech "
        "terms all collapse to near-zero noise under unicode61). The "
        "general-English class (`art`, `lab`, `ops`, `back`) collapses too."
    )
    lines.append("")
    lines.append(
        "**Recall cost.** Zero if blended (trigram still available as fallback "
        "for terms unicode61 misses entirely). The `bote` / `kube` German-compound "
        "wins from #29 survive via the fallback path. Tunable per scorer "
        "weight if rank-blending."
    )
    lines.append("")
    lines.append(
        "**Regression surface.** Schema migration touches the import pipeline "
        "and `bin/refresh.sh`. Existing `FtsQuerySanitizerTest` / "
        "`SearchServiceLiveCorpusTest` cover the trigram path; both need "
        "extension to assert unicode61 behavior. Plus the calibration questions: "
        "what's the routing condition (0 hits? <N hits? always-blend?), and how "
        "does the scorer weight the two sources?"
    )
    lines.append("")

    # ── Option B
    lines.append("### Option B — PHP post-filter after FTS5 returns candidates")
    lines.append("")
    lines.append(
        "**Mechanism.** FTS5 returns rows; `SearchService` runs `preg_match('/\\b' . "
        "preg_quote($term) . '\\b/iu', ...)` per row over title/description/org, "
        "drops non-word-bounded hits."
    )
    lines.append("")
    lines.append(
        "**Cost.** Brutal on the hot path. `rust` returns 1,704 candidate rows; "
        "regex per row over body text means re-fetching `description_text` "
        "in the bulk SELECT — undoing the [findings.md §20.3](../findings.md#203-description_text-body-must-not-come-through-the-bulk-select) "
        "fix that pushed `description_text` out of the bulk SELECT to keep "
        "the PHP `memory_limit` under control. Latency: hundreds of ms added "
        "per query at the catastrophic scale. **Pagination/count semantics also "
        "break** — FTS5 says 1,704 hits but only 32 are real; the result page "
        "would need a second COUNT path that applies the regex too. The "
        "composite scorer iterates every matching row already, so the cost "
        "compounds with the existing scorer hot path."
    )
    lines.append("")
    lines.append(
        "**Precision lift.** Maximum (regex `\\b` is exact). Same as Option A "
        "on that axis."
    )
    lines.append("")
    lines.append(
        "**Recall cost.** Zero (post-filter only drops; never adds noise)."
    )
    lines.append("")
    lines.append(
        "**Regression surface.** Disqualified by the hot-path cost — undoes a "
        "deliberate prior fix and breaks page-count honesty. Listed for "
        "completeness; should not be chosen."
    )
    lines.append("")

    # ── Option C
    lines.append("### Option C — Per-term proximity rewriting in `FtsQuerySanitizer`")
    lines.append("")
    lines.append(
        "**Mechanism.** Analog of the existing `VUE_PROXIMITY_TOKENS` / "
        "`GO_PROXIMITY_TOKENS` from [pipeline/tech_vocabulary.py](../../pipeline/tech_vocabulary.py) "
        "(#20 Phase 4d), but lifted from extraction-layer into search-layer. "
        "For each known-noisy term, maintain a curated set of stack-context "
        "tokens; rewrite the query as `NEAR(\"rust\" \"<context-token>\", 50)`. "
        "A `rust` query only matches listings where `rust` appears within 50 "
        "trigrams of, say, `programming` / `language` / `developer` / `engineer`."
    )
    lines.append("")
    lines.append(
        "**Cost.** Single-file change in `FtsQuerySanitizer.php`. No schema "
        "migration. Per-query latency unchanged (one MATCH call). Hot path "
        "untouched."
    )
    lines.append("")
    lines.append(
        "**Precision lift.** Meaningful for the terms covered, but inherits "
        "the #20 prior art's known weaknesses: every new noisy term needs "
        "hand-curated tokens; a missed proximity token = missed real job "
        "(false negative). For the catastrophic 23 plus significant 18, "
        "that's 41 token-sets to design + maintain."
    )
    lines.append("")
    lines.append(
        "**Recall cost.** Non-trivial. A Rust job whose description mentions "
        "`Rust` once, far from a stack-context word, falls out. The corpus "
        "carries many such MNC-template Rust mentions (single-sentence "
        "callouts in long bullet lists)."
    )
    lines.append("")
    lines.append(
        "**Regression surface.** Doesn't address the general-English class "
        "from §3 (`art`, `lab`, `back`, `ops`) — those words have no "
        "stack-context tokens by definition. Solves part of the problem, "
        "creates a per-term maintenance ledger."
    )
    lines.append("")

    # ── Option D
    lines.append("### Option D — Title-only or hybrid routing for known-noisy terms")
    lines.append("")
    lines.append(
        "**Mechanism.** Maintain a noisy-term list (derived from this scan's "
        "catastrophic + significant buckets). When the query's sole token is "
        "on the list, rewrite from `\"rust\"` to `title:\"rust\"` — restricting "
        "the MATCH to the title column only (the FTS5 column-prefix syntax). "
        "Drops description-only matches entirely for these terms."
    )
    lines.append("")
    lines.append(
        "**Cost.** Tiny — single-file change in `FtsQuerySanitizer`, plus "
        "shipping the noisy-term list (could live as a PHP constant or a "
        "config file). Per-query latency unchanged."
    )
    lines.append("")
    lines.append(
        "**Precision lift.** Strong for the title-side — titles rarely carry "
        "substring noise (a listing whose title contains the literal word "
        "`Rust` is almost certainly a Rust job). The catastrophic bucket "
        "collapses from 90%+ noise to near-zero."
    )
    lines.append("")
    lines.append(
        "**Recall cost.** Catastrophic — far worse than the initial estimate. "
        "Empirical title-vs-body split measured during this investigation: for "
        "EVERY catastrophic/moderate term sampled, the title-only count is 0 or "
        "1. `Rust` real hits = 32, with 0 title-only and 31 body-only. `React` "
        "= 162 real hits, 1 title-only, 147 body-only, 14 in both. `Python` = "
        "1,008 real hits, 0 title-only, 993 body-only. **Title-only routing "
        "would return 1–2 results per term**, dropping 90–100% of legitimate "
        "matches. This corpus stores tech mentions in description bodies; "
        "titles carry role names. Option D is dead, not just sub-optimal."
    )
    lines.append("")
    lines.append(
        "**Regression surface.** Mild — the list is data-driven from this "
        "scan; rerunning after a corpus refresh re-derives it. Doesn't help "
        "the general-English class either (a candidate typing `lab` isn't "
        "limited to title-only results being useful)."
    )
    lines.append("")

    # ── Comparison table
    lines.append("### Side-by-side")
    lines.append("")
    lines.append("| Axis | A (unicode61 blend) | B (post-filter) | C (proximity tokens) | D (title-only routing) |")
    lines.append("| --- | --- | --- | --- | --- |")
    lines.append("| Precision lift | Max | Max | Partial (covered terms only) | Strong (title side) |")
    lines.append("| Recall cost | None (blended) | None | Non-trivial (missed tokens) | Significant (body-only jobs lost) |")
    lines.append("| Per-query latency | +80–150ms | +hundreds of ms | unchanged | unchanged |")
    lines.append("| Disk delta | +30–60% on FTS | none | none | none |")
    lines.append("| Solves general-English class | Yes | Yes | No | No |")
    lines.append("| Maintenance burden | One-shot migration | One-shot code | Ongoing per-term curation | Periodic list re-derivation |")
    lines.append("| Code/schema surface | New table + import + query layer | SearchService + scorer + count path | FtsQuerySanitizer single file | FtsQuerySanitizer single file |")
    lines.append("| Test surface | Sanitizer + service + import path | Service + scorer + count path | Sanitizer | Sanitizer |")
    lines.append("")

    # ───────────────────── §5.5 — Empirical validation ─────────────────────
    lines.append("### Empirical validation — simulated before/after for Option A")
    lines.append("")
    lines.append(
        "To move Option A from \"plausible direction\" to \"demonstrably "
        "works,\" the investigation built an in-memory `unicode61` FTS5 index "
        "over the active corpus (2.2 seconds build time for 13,281 listings) "
        "and simulated rank-blending against six catastrophic queries plus "
        "three German-compound regression cases plus three clean sanity "
        "cases."
    )
    lines.append("")
    lines.append("**Catastrophic terms — top 5 real-match counts before/after:**")
    lines.append("")
    lines.append("| Query | BEFORE real/5 | AFTER real/5 | Change |")
    lines.append("| --- | :---: | :---: | --- |")
    lines.append("| `rust` | 1/5 | 3/5 | +2 (real Rust eng at #1; remaining ✗ are *real-word, wrong-domain* — Czech jobs mentioning rust as a noun) |")
    lines.append("| `scala` | 1/5 | 5/5 | +4 — fully clean |")
    lines.append("| `react` | 3/5 | 5/5 | +2 — Bioreactor / Reactivations gone |")
    lines.append("| `iOS` | 2/5 | 5/5 | +3 — Spanish Precios/Concesionarios gone |")
    lines.append("| `Git` | 0/5 | 5/5 | +5 — Digital Marketing/Officer/etc gone |")
    lines.append("| `lab` | 0/5 | 5/5 | +5 — Labour Relations / Collaborateur gone |")
    lines.append("")
    lines.append(
        "The `rust` row's 3/5 (not 5/5) surfaces a residual limit: the two "
        "remaining ✗ rows contain `rust` as a real English noun (`Back Office "
        "a Treasury`, Czech `Konzultant`). Word-aware matching cannot "
        "disambiguate the noun `rust` from the programming language `Rust`. "
        "That is a separate, harder problem (semantic disambiguation, not "
        "tokenizer choice) and out of scope for any of the four options. The "
        "important thing: the fix takes us out of the **substring-noise hole** "
        "(1,672 of 1,704 results wrong) and leaves us in the much smaller "
        "**real-word-wrong-domain** hole (~2 of 32 wrong) — a tractable "
        "step-change in candidate experience."
    )
    lines.append("")
    lines.append("**Regression check — compound-substring queries (#29 wins):**")
    lines.append("")
    lines.append(
        "All three preserved identically. `bote` / `kube` / `gres` return "
        "zero from unicode61, so their entire result set comes from trigram "
        "via tier 2. Top 5 IDs are byte-identical before vs after. The "
        "[fts_spike.md](fts_spike.md) #29 wins survive by construction."
    )
    lines.append("")
    lines.append("**Clean sanity — `Python` / `Kubernetes` / `Terraform`:**")
    lines.append("")
    lines.append(
        "Quality preserved (5/5 real in every case, both before and after). "
        "`Python` and `Terraform` show minor top-5 reordering because "
        "trigram's bm25 and unicode61's bm25 score equally-relevant matches "
        "slightly differently (different token counts feed different IDF "
        "calculations). Same listings appear, slightly different order. Not a "
        "quality regression."
    )
    lines.append("")
    lines.append("**Multi-word query (`kubernetes engineer`) — phrase mode + NEAR(100):**")
    lines.append("")
    lines.append(
        "Top 5 mostly identical (4/5 same listings in same order; only #5 "
        "swaps PostgreSQL-Platform-Engineer ↔ Senior-DevOps-Engineer). But "
        "one subtle finding: under trigram, `NEAR(100)` means \"within 100 "
        "trigrams\" (~100 chars ≈ 25 words); under unicode61, it means "
        "\"within 100 words\". The unicode61 NEAR window is effectively ~4× "
        "wider, sweeping more candidates per multi-word query (86 under "
        "blend vs 38 under trigram-only for `kubernetes engineer`). Not a "
        "blocker for the recommendation — top-5 is still good — but **the "
        "NEAR distance calibrated at 100 in #94 applies to trigram tokens; "
        "it likely needs separate calibration for unicode61.** Documented as "
        "a follow-up consideration in §6."
    )
    lines.append("")
    lines.append("**Performance:**")
    lines.append("")
    lines.append(
        "- unicode61 index build time: 2.2 sec for 13,281 active corpus. "
        "Runs once per `bin/refresh.sh`; trivial."
    )
    lines.append(
        "- Per-query latency under rank-blending: 5–92ms for the queries "
        "sampled, comparable to today's trigram-only path (sometimes faster "
        "because unicode61 returns fewer rows to rank). No hot-path concern."
    )
    lines.append("")

    # ───────────────────── §6 — Recommendation ─────────────────────
    lines.append("## §6 — Recommendation")
    lines.append("")
    lines.append(
        "**Option A — secondary `unicode61` index, RANK-BLENDED with trigram.** "
        "High confidence — direction AND blending strategy both empirically "
        "validated above."
    )
    lines.append("")
    lines.append(
        "**Why this and not the others.** The problem this scan documents is "
        "fundamentally a **word-boundary semantics gap** — the trigram "
        "tokenizer doesn't have them, and we need them. The cleanest fix is "
        "to add the missing semantics back as a parallel index, keep trigram "
        "for the cases that actually need substring matching (`bote` → "
        "Postbote, `kube` → Kubernetes, `gres` → PostgreSQL from #29), and "
        "rank-blend the two. The simulation in §5.5 shows the catastrophic "
        "queries collapse from 0–3 real-matches-in-top-5 to 3–5 "
        "real-matches-in-top-5, while #29 regression cases stay byte-identical "
        "and clean cases remain clean. Every other option papers over the "
        "gap rather than closes it: B blows up the hot path; C and D leave "
        "the general-English class (§3 — `art` / `lab` / `back` / `ops`) "
        "structurally unaddressed; D additionally loses 90–100% of real "
        "matches because this corpus stores tech mentions in bodies, not "
        "titles."
    )
    lines.append("")
    lines.append("### Concrete shape of the fix (for the follow-up issue)")
    lines.append("")
    lines.append(
        "1. **New migration** — create `listings_fts_word` as a "
        "self-contained FTS5 virtual table mirroring `listings_fts`'s "
        "column list (`title, description_text, indexed_org_name`), with "
        "`tokenize='unicode61'` instead of `trigram`."
    )
    lines.append(
        "2. **Import pipeline** — `ImportImagineData::buildFullTextIndex()` "
        "populates BOTH FTS tables in the same pass (one extra `INSERT INTO "
        "listings_fts_word SELECT ...`); `bin/refresh.sh` flow unchanged."
    )
    lines.append(
        "3. **Query layer** — `QueryBuilder::fromAndFts()` issues two MATCH "
        "queries (one per index), produces a UNION result with a tier "
        "column (`1` if listing is in unicode61 hit set, `2` otherwise). "
        "ORDER BY tier ASC, then by the existing column-weighted bm25. The "
        "scorer's `componentFreetext` consumes the resulting bm25; the tier "
        "column either lives as an extra `componentWordPrecision` signal "
        "(weighted via the scorer) or is encoded directly in the rank "
        "ordering before the scorer."
    )
    lines.append(
        "4. **Sanitizer** — `FtsQuerySanitizer` is shared between both "
        "indexes; no changes needed to its tokenization or NEAR logic for "
        "single-word and comma-separated keyword modes."
    )
    lines.append("")
    lines.append("### Known follow-up considerations (not blockers)")
    lines.append("")
    lines.append(
        "1. **NEAR distance recalibration for multi-word queries.** "
        "Under trigram, `NEAR(100)` means ~100 trigrams ≈ ~25 words; "
        "under unicode61, it means 100 actual words. Effectively ~4× "
        "wider window for unicode61. The simulation showed this doesn't "
        "hurt top-5 for `kubernetes engineer`, but the implementation "
        "should pick a unicode61-specific NEAR distance (likely 25–30) "
        "and re-run the [scorer_phase6_calibration](scorer_phase6_calibration.md) "
        "NDCG harness to validate against the labelled set. Two NEAR "
        "constants live cleanly side-by-side in `FtsQuerySanitizer`."
    )
    lines.append("")
    lines.append(
        "2. **Tier-2 visibility floor.** Decide whether trigram-only "
        "(tier 2) hits should appear at all, or only when tier 1 is "
        "empty/sparse. The aggressive simulation showed tier 1 > tier 2 "
        "in all sampled cases without hurting top-5, but for queries with "
        "very few unicode61 hits and lots of trigram-only hits, the "
        "candidate may want the tier-2 tail visible on page 2+. Tunable "
        "via a per-tier limit or scorer weight; verify with one of the "
        "scorer benchmark queries."
    )
    lines.append("")
    lines.append(
        "3. **Equally-relevant reordering nuance.** For clean terms "
        "(Python, Terraform), the same set of 5 listings appears in "
        "slightly different order under blending vs trigram-only. Same "
        "quality. The acceptance criterion should be \"5/5 real in top "
        "5,\" not \"IDs identical to today.\" Worth pre-stating so the "
        "follow-up implementer doesn't chase a non-regression."
    )
    lines.append("")
    lines.append(
        "4. **Pre-existing limit not addressed here: real-word-wrong-domain "
        "noise.** The `rust` simulation surfaces this — two Czech business "
        "descriptions contain the noun \"rust\" tangentially. Word-aware "
        "matching cannot disambiguate the noun from the programming "
        "language. Solving it requires semantic / context-aware ranking "
        "(role-classifier signal weights, query-intent detection, "
        "embedding similarity, etc.) and is squarely a V2 problem. The "
        "fix from this report takes substring noise (~1,672 of 1,704 "
        "Rust results wrong) down to real-word noise (~2 of 32 "
        "results tangential) — a ~50× improvement, not perfection."
    )
    lines.append("")
    lines.append("### Acceptance criterion for the follow-up issue")
    lines.append("")
    lines.append(
        "Lifted verbatim from #107's body: *for affected high-noise "
        "terms (`rust`, `scala`, `react`, `vue`, `java`, `swift`, "
        "`spring`), a query for `<term>` returns predominantly listings "
        "where `<term>` appears as a word in the title or as part of a "
        "literal tech-stack mention, not where it's a substring of an "
        "unrelated English/German/French word.*"
    )
    lines.append("")
    lines.append(
        "**Measurement protocol.** Re-run `research/fts_trigram_noise/scan.py` "
        "post-fix; the §2 noise table becomes the new baseline. Plus "
        "spot-check the same six catastrophic queries from §5.5 "
        "(`rust`, `scala`, `react`, `iOS`, `Git`, `lab`) by hand against "
        "the running UI — confirm top-5 matches the simulated AFTER above. "
        "Plus run the scorer_phase6 NDCG harness to confirm no regression "
        "on the labelled query set."
    )
    lines.append("")
    lines.append("### Adjacent free wins (not the deliverable target)")
    lines.append("")
    lines.append(
        "- **Two-char trade-off from #29.** Tokens `C`, `R`, `Go`, `Qt`, `S3` "
        "are invisible to trigram. Unicode61 indexes them as full tokens, so "
        "Option A makes them searchable as a free side-effect."
    )
    lines.append(
        "- **The `Git` → `Digital` pollution class.** Disappears entirely "
        "under rank-blending (5/5 → 0/5 noise in simulated top-5). Same "
        "for `lab` → `Labour` / `Collaborate` and many others in the "
        "catastrophic bucket."
    )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="FTS5 trigram substring-noise scan (issue #107)."
    )
    parser.add_argument(
        "--db",
        default=str(DB_PATH),
        help="Path to the SQLite database (default: web/database/database.sqlite).",
    )
    args = parser.parse_args()

    db_uri = f"file:{args.db}?mode=ro"
    OUTDIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    print(f"Opening DB read-only: {args.db}")
    start = time.time()

    with sqlite3.connect(db_uri, uri=True) as conn:
        tech_terms = fetch_tech_terms(conn)
        print(f"Loaded {len(tech_terms)} tech_terms.canonical_name entries.")

        results: dict = {
            "metadata": {
                "scan_started_unix": start,
                "baseline_filter": BASELINE_FILTER,
                "noise_buckets": {
                    "catastrophic": NOISE_BUCKET_CATASTROPHIC,
                    "significant": NOISE_BUCKET_SIGNIFICANT,
                    "moderate": NOISE_BUCKET_MODERATE,
                },
                "samples_per_noisy_term": SAMPLES_PER_NOISY_TERM,
                "common_english_probes": COMMON_ENGLISH_PROBES,
            },
            "tech_terms": {
                "single_word": [],
                "multi_word": [],
                "too_short": [],
            },
            "common_english": [],
        }

        for i, raw_term in enumerate(tech_terms, start=1):
            tokens = tokenize_like_sanitizer(raw_term)
            if not tokens:
                continue
            if len(tokens) > 1:
                results["tech_terms"]["multi_word"].append(
                    {"canonical_name": raw_term, "tokens": tokens}
                )
                continue
            single = tokens[0]
            if not trigram_indexable(single):
                results["tech_terms"]["too_short"].append(
                    {"canonical_name": raw_term, "length": len(single)}
                )
                continue

            r = measure_term(conn, single)
            r["canonical_name"] = raw_term
            r["bucket"] = classify_bucket(r["noise_pct"])
            results["tech_terms"]["single_word"].append(r)

            if i % 25 == 0 or i == len(tech_terms):
                print(
                    f"  [{i:3d}/{len(tech_terms)}] {raw_term!r}: "
                    f"{r['fts_hits']:,} hits, {r['noise_pct']*100:.1f}% noise"
                )

        print(f"Common-English probes ({len(COMMON_ENGLISH_PROBES)}):")
        for term in COMMON_ENGLISH_PROBES:
            if not trigram_indexable(term):
                continue
            r = measure_term(conn, term)
            r["bucket"] = classify_bucket(r["noise_pct"])
            results["common_english"].append(r)
            print(
                f"  [eng] {term!r}: {r['fts_hits']:,} hits, {r['noise_pct']*100:.1f}% noise"
            )

    elapsed = time.time() - start
    results["metadata"]["elapsed_sec"] = elapsed
    print(f"\nScan done in {elapsed:.1f}s.")

    out_json = OUTDIR / "noise_table.json"
    out_json.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"Wrote {out_json}")

    REPORT_PATH.write_text(render_draft_report(results))
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    main()
