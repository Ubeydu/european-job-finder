"""Phase 6 — heuristic first-pass labelling for strata B-G.

Increment 5 helper. Produces best-effort ideal_top_10 labels by scoring
each top-50 candidate via title-keyword overlap with the query, independent
of the scorer's own ranking (so the labels aren't a circular rubber-stamp
of what we're calibrating).

Per-stratum approach:
- B (partial title): keyword overlap between query words and candidate title.
  Source listing (if in top-50) gets a bonus and is first.
- C (tech token): title contains the tech token (case-insensitive substring).
- D (role name): title contains all words of the role name OR strong
  synonym (e.g. 'Sales Manager' allows 'Sales' + manager-like).
- E (free-text + country): same as C/D scoring; country filter already
  applied at Layer 1 so all candidates are in-country.
- F (free-text + role filter): same as C/D scoring within Layer-1-survivor
  set. Prefer high `role_confidence` to break ties.
- G (free-text + language filter): same as C/D scoring within Layer-1-
  survivor set.

This is NOT a substitute for human review. Labels are written to
calibration_seeded.jsonl as a starting point. The labeller reads
labelling_view.md and overrides any heuristic mistake.

Stratum A and H are NOT re-labelled here — they were seeded in
scorer_phase6_seed_labels.py with their own mechanical/heuristic.

Run from project root:
    python3 pipeline/scorer_phase6_label_heuristic.py \\
        --queries pipeline/data/scorer_phase6/queries_calibration.jsonl \\
        --bench   pipeline/data/scorer_phase6/bench_calibration_baseline.jsonl \\
        --input   pipeline/data/scorer_phase6/calibration_seeded.jsonl \\
        --output  pipeline/data/scorer_phase6/calibration_seeded.jsonl
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

# Words to drop from title-match scoring — common cross-language particles.
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "for", "with", "in", "to", "at",
    "by", "from", "on", "is", "are",
    "der", "die", "das", "und", "für", "mit", "von", "ein", "im", "zu",
    "le", "la", "les", "de", "du", "des", "et", "pour", "avec", "dans",
    "il", "lo", "che", "el", "los", "las", "y",
    "m", "f", "d", "div", "all", "genders", "gn", "x",  # tag noise
    "i", "ii", "iii", "iv",  # roman numerals (low signal)
}


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens. Drops punctuation; preserves Unicode letters."""
    return re.findall(r"[a-zA-ZÀ-ž0-9]+", text.lower())


def keyword_overlap_score(query: str, title: str) -> float:
    """Score = number of non-stopword query tokens present as substrings in title.
    Returns 0..1 (count / total non-stopword query tokens).
    """
    q_tokens = [t for t in tokenize(query) if t not in STOPWORDS and len(t) >= 2]
    if not q_tokens:
        return 0.0
    title_lower = title.lower()
    hits = sum(1 for t in q_tokens if t in title_lower)
    return hits / len(q_tokens)


def label_top_10(
    query_text: str,
    candidates: list[dict],
    source_listing_id: int | None = None,
    min_overlap: float = 0.5,
    freetext_fallback_threshold: float | None = None,
    role_confidence_tiebreak: bool = False,
) -> tuple[list[int], str]:
    """Pick up to 10 ideal candidates. Ranked by keyword overlap × freetext.raw.
    Source listing (if in candidates) is pinned to position 1.

    If `freetext_fallback_threshold` is set and title-overlap yields fewer
    than 10 candidates, top up with rows whose freetext.raw >= threshold
    (covers description-only matches that title-overlap can't see).
    """
    if not query_text:
        return [], "no query text — heuristic does not apply"

    scored = []
    seen = set()
    for c in candidates:
        title = c.get("title") or ""
        overlap = keyword_overlap_score(query_text, title)
        if overlap < min_overlap:
            continue
        ft = (c.get("breakdown") or {}).get("freetext", {}).get("raw", 0.0) or 0.0
        rank_key = (overlap, float(ft))
        if role_confidence_tiebreak:
            conf = (c.get("breakdown") or {}).get("role_match", {}).get("raw", 0.0) or 0.0
            rank_key = (overlap, float(conf), float(ft))
        scored.append((rank_key, int(c["id"])))
        seen.add(int(c["id"]))

    n_title_match = len(scored)

    # Fallback: if we have <10 title matches and a threshold is set, top up
    # with high-freetext rows (description-only matches).
    if freetext_fallback_threshold is not None and len(scored) < 10:
        for c in candidates:
            cid = int(c["id"])
            if cid in seen:
                continue
            ft = (c.get("breakdown") or {}).get("freetext", {}).get("raw", 0.0) or 0.0
            if ft >= freetext_fallback_threshold:
                # Lower-priority sort key (overlap=0)
                scored.append(((0.0, float(ft)), cid))
                seen.add(cid)

    scored.sort(reverse=True)
    picks = [cid for _, cid in scored]

    if source_listing_id is not None and source_listing_id in [int(c["id"]) for c in candidates]:
        if source_listing_id in picks:
            picks.remove(source_listing_id)
        picks.insert(0, source_listing_id)

    n_fallback = len(scored) - n_title_match
    note = f"heuristic: keyword overlap × freetext; {n_title_match} title-match, {n_fallback} freetext-fallback"
    if source_listing_id is not None and source_listing_id in picks:
        note += "; source listing pinned to #1"
    return picks[:10], note


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--bench", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True, help="Existing seeded JSONL (preserves strata A/H).")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    # Load queries (for _source_listing_id)
    queries = {}
    with args.queries.open() as f:
        for line in f:
            d = json.loads(line)
            queries[d["id"]] = d

    # Load bench output
    by_qid: dict[str, list[dict]] = defaultdict(list)
    with args.bench.open() as f:
        for line in f:
            d = json.loads(line)
            by_qid[d["query_id"]].append(d)

    # Load existing seeded labels (preserves A/H)
    existing = {}
    with args.input.open() as f:
        for line in f:
            d = json.loads(line)
            existing[d["id"]] = d

    updates = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        for qid in queries:
            entry = existing.get(qid, {})
            stratum = queries[qid]["stratum"]

            if stratum in ("A", "H"):
                # Preserve existing seed; just write through.
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
                continue

            query_text = queries[qid].get("query")
            source_id = queries[qid].get("_source_listing_id")
            candidates = sorted(by_qid.get(qid, []), key=lambda r: r["rank"])

            # Stratum-specific tuning
            tiebreak_role_conf = stratum == "F"
            min_overlap = 0.5 if stratum in ("B", "D", "E", "F", "G") else 1.0  # C needs full token match
            # For tech-token / freetext strata, allow freetext-fallback so
            # description-only matches surface (e.g. a Python job whose
            # title doesn't contain "python").
            fallback = 0.78 if stratum in ("C", "E", "F", "G") else None

            picks, note = label_top_10(
                query_text=query_text,
                candidates=candidates,
                source_listing_id=source_id,
                min_overlap=min_overlap,
                freetext_fallback_threshold=fallback,
                role_confidence_tiebreak=tiebreak_role_conf,
            )

            updated = {
                "id": qid,
                "stratum": stratum,
                "query": query_text,
                "filters": entry.get("filters", {}),
                "ideal_top_10": picks,
                "notes": f"stratum {stratum} heuristic first-draft — {note}. REVIEW required.",
            }
            f.write(json.dumps(updated, ensure_ascii=False) + "\n")
            updates += 1

    print(f"Updated {updates} entries (strata B–G); preserved seeds for A + H")
    return 0


if __name__ == "__main__":
    sys.exit(main())
