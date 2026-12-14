"""Phase 3c step 2 — LLM signal-source calibration.

Tests three input conditions for the Phase 3c LLM classifier on a 200-title
ambiguous-pile sample:

  - title_only:    just the stripped title
  - short_context: title + first 1000 chars of plain-text description
  - full_context:  title + first 5000 chars of plain-text description

For each title × condition, asks the local Ollama llama3.1:8b to assign
exactly one leaf from the 22-top-level, 82-leaf taxonomy (per
`docs/reference/job-taxonomy.md`), or `OTHER` if no leaf fits.

After this script writes the sample + raw classifications, ground-truth
labels are produced (Claude labels 30 cases by hand, user spot-checks 10),
then `role_phase3_signal_score.py` computes per-condition accuracy.

Run from pipeline/, with venv active and Ollama serving:
    python role_phase3_signal_compare.py

Outputs:
  pipeline/data/role_phase3/signal_compare/sample.jsonl              (200 titles)
  pipeline/data/role_phase3/signal_compare/llm_results.jsonl         (200 × 3 results)
"""
from __future__ import annotations

import json
import random
import re
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
TITLES_JSONL = Path(__file__).parent / "data" / "role_phase3" / "per_record_titles.jsonl"
HEUR_JSONL = Path(__file__).parent / "data" / "role_phase3" / "heuristic_classifications.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
OUT_DIR = Path(__file__).parent / "data" / "role_phase3" / "signal_compare"
SAMPLE_OUT = OUT_DIR / "sample.jsonl"
RESULTS_OUT = OUT_DIR / "llm_results.jsonl"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1:8b"
SEED = 20260503
SAMPLE_SIZE = 200
SHORT_CHARS = 1000
FULL_CHARS = 5000

# Stratification (top-6 languages cover >95% of ambiguous pile).
LANG_QUOTAS = {
    "de": 90,
    "en": 60,
    "fr": 20,
    "es": 10,
    "nl": 10,
    "it": 10,
}


# -- Taxonomy import ----------------------------------------------------------
from role_phase3_keywords import LEAVES


def _build_taxonomy_block() -> str:
    """Compact taxonomy listing for the LLM prompt: ID + name per leaf."""
    lines = ["Categories (assign exactly one ID; or OTHER if no fit):"]
    last_top = 0
    for leaf in LEAVES:
        if leaf.top_level != last_top:
            lines.append(f"")
            last_top = leaf.top_level
        lines.append(f"  {leaf.top_level}.{leaf.leaf}  {leaf.path}")
    lines.append("")
    lines.append("  OTHER  Other / Uncategorized (use only when no leaf fits)")
    return "\n".join(lines)


TAXONOMY_BLOCK = _build_taxonomy_block()


PROMPT_TEMPLATE = """You are a job-title classifier. Assign each job to exactly one category from the taxonomy below.

# Conflict-resolution rules
1. Apprenticeships / Training programs classify by TARGET FUNCTION, not as their own category. E.g., "Ausbildung zum Verkäufer" → 10.1 Sales Associate. "Apprentice Data Analyst" → 2.1 Data Analyst.
2. Ignore title-shape suffix words (Specialist, Assistant, Associate, Expert, Team Leader, Partner, Minijob, Part Time, Full Time) when picking function. Look at the OTHER words. E.g., "Digital Marketing Specialist" → 6.3 Digital Marketing.
3. If title is ambiguous and description is provided, use description content to decide.
4. Software-engineering specializations live as sub-leaves under 1.x. Stack-specific filters (Laravel/React) belong to a separate tech filter, not this one.
5. If no leaf truly fits, return OTHER. Don't stretch a leaf.

# Taxonomy

{taxonomy}

# Worked examples

Example 1 — In-store retail "Verkauf"/"vente" titles classify as 10.1, NOT 4.1 Sales Rep.
  Title: Verkaufshilfe Teilzeit                    → Label: 10.1 Sales Associate
  Title: Werkstudent im Verkauf                    → Label: 10.1 Sales Associate
  Title: Collaborateur Charge Des Ventes           → Label: 10.1 Sales Associate

Example 2 — Body shop / vehicle paint titles classify as 15.3.
  Title: Autoschadehersteller / Autospuiter        → Label: 15.3 Body Shop / Painter
  Title: Karosseriemechaniker KFZ Lackierer        → Label: 15.3 Body Shop / Painter

Example 3 — Firefighter (Werkfeuerwehr / Feuerwehr) folds into 21.2 Security Guard.
  Title: Anwärter:innen für die Werkfeuerwehr      → Label: 21.2 Security Guard

Example 4 — Production Supervisor is OPERATIONS (7.2), not engineering (3.3). 3.3 is for engineers who DESIGN processes; 7.2 is for supervisors who RUN shifts.
  Title: Production Supervisor                     → Label: 7.2 Operations Management
  Title: Plant Manager                             → Label: 7.2 Operations Management
  Title: Manufacturing Process Engineer            → Label: 3.3 Production / Manufacturing Engineering

Example 5 — Apprenticeships ("Ausbildung", "Apprenti", "ALT", "Duales Studium") classify by TARGET FUNCTION (rule 1).
  Title: Ausbildung zum Verkäufer                  → Label: 10.1 Sales Associate
  Title: Ausbildung Fachkraft für Lagerlogistik    → Label: 14.3 Logistics Coordinator
  Title: ALT 2026 Apprenti Ingénieur Qualité       → Label: 3.4 Quality Engineering

# Job to classify

Title: {title}
{context_block}

# Response format

Output ONLY a single-line JSON object. Do NOT include reasoning, explanation, or prose.

{{"category": "<id>", "leaf_name": "<short name from taxonomy>"}}

Examples of valid IDs: "1.1", "10.1", "22.3", "OTHER"

JSON:"""


def _strip_html(html: str) -> str:
    """Crude HTML strip to plain text."""
    if not html:
        return ""
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&[a-z]+;", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"&#\d+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _load_perjob(jid: int) -> dict | None:
    p = PERJOB_DIR / f"{jid}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def _description_text(jid: int) -> str:
    rec = _load_perjob(jid)
    if not rec:
        return ""
    desc = rec.get("description")
    if not desc:
        return ""
    return _strip_html(desc)


def _ollama_classify(prompt: str, retries: int = 2, timeout: int = 120) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 200,
            "num_ctx": 8192,
            "seed": SEED,
        },
    }
    body = json.dumps(payload).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=body,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read())
            return (data.get("response") or "").strip()
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(2 ** attempt)
    return f"ERROR: {type(last_err).__name__}"


def _parse_response(raw: str) -> tuple[str | None, str | None, str]:
    """Extract (category_id, leaf_name, raw_response). Tolerant of LLM noise."""
    # Try strict JSON first
    m = re.search(r"\{[^}]*\}", raw)
    if m:
        try:
            obj = json.loads(m.group(0))
            cat = str(obj.get("category", "")).strip()
            name = str(obj.get("leaf_name", "")).strip()
            return cat, name, raw
        except Exception:
            pass
    # Fallback: find a leaf-id pattern like X.Y
    m = re.search(r"\b(\d{1,2}\.\d{1,2}|OTHER)\b", raw)
    if m:
        return m.group(1), None, raw
    return None, None, raw


def _stratified_sample(
    ambiguous_titles: list[dict],
    langs: dict[int, str],
) -> list[dict]:
    rng = random.Random(SEED)
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for t in ambiguous_titles:
        lang = langs.get(t["id"], "?")
        by_lang[lang].append(t)
    chosen: list[dict] = []
    for lang, quota in LANG_QUOTAS.items():
        pool = by_lang.get(lang, [])
        take = min(quota, len(pool))
        chosen.extend(rng.sample(pool, take))
    # Long tail to fill if quotas underflow
    if len(chosen) < SAMPLE_SIZE:
        other_pool: list[dict] = []
        for lang, items in by_lang.items():
            if lang in LANG_QUOTAS:
                continue
            other_pool.extend(items)
        rng.shuffle(other_pool)
        chosen.extend(other_pool[: SAMPLE_SIZE - len(chosen)])
    rng.shuffle(chosen)
    return chosen[:SAMPLE_SIZE]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading inputs …")
    heur = [json.loads(l) for l in HEUR_JSONL.read_text().splitlines() if l.strip()]
    ambiguous = [r for r in heur if r.get("role_category") is None]
    print(f"  {len(heur):,} total titles, {len(ambiguous):,} ambiguous (heuristic kicked to LLM)")

    langs: dict[int, str] = {}
    if LANG_JSONL.exists():
        for line in LANG_JSONL.read_text().splitlines():
            r = json.loads(line)
            if r.get("primary_lang"):
                langs[r["id"]] = r["primary_lang"]

    print("Building stratified sample …")
    sample = _stratified_sample(ambiguous, langs)
    lang_dist = Counter(langs.get(r["id"], "?") for r in sample)
    print(f"  sampled {len(sample)}; lang mix: {dict(lang_dist.most_common())}")

    # Enrich each row with description text
    enriched = []
    print("Loading per-job descriptions …")
    for r in sample:
        desc = _description_text(r["id"])
        enriched.append({**r, "description_text": desc, "primary_lang": langs.get(r["id"], "?")})
    nz = sum(1 for e in enriched if e["description_text"])
    print(f"  {nz}/{len(enriched)} have non-empty descriptions")

    with SAMPLE_OUT.open("w") as f:
        for e in enriched:
            # Don't dump full description into sample.jsonl (too big);
            # store length only for reproducibility.
            row = {k: v for k, v in e.items() if k != "description_text"}
            row["description_chars"] = len(e["description_text"])
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"  wrote {SAMPLE_OUT.relative_to(ROOT)}")

    # Run 3 conditions
    print(f"\nRunning {SAMPLE_SIZE} × 3 = {SAMPLE_SIZE * 3} LLM calls …")
    results = []
    for i, e in enumerate(enriched):
        title = e["stripped_title"]
        desc = e["description_text"]
        for condition, ctx_block in [
            ("title_only", ""),
            (
                "short_context",
                f"Description (first {SHORT_CHARS} chars):\n{desc[:SHORT_CHARS]}" if desc else "(no description available)"
            ),
            (
                "full_context",
                f"Description (first {FULL_CHARS} chars):\n{desc[:FULL_CHARS]}" if desc else "(no description available)"
            ),
        ]:
            prompt = PROMPT_TEMPLATE.format(
                taxonomy=TAXONOMY_BLOCK,
                title=title,
                context_block=ctx_block,
            )
            t0 = time.perf_counter()
            raw = _ollama_classify(prompt)
            dt = time.perf_counter() - t0
            cat, name, _ = _parse_response(raw)
            results.append({
                "id": e["id"],
                "condition": condition,
                "category": cat,
                "leaf_name": name,
                "raw_response": raw,
                "wall_seconds": dt,
            })
        if (i + 1) % 25 == 0:
            print(f"  [{i+1}/{SAMPLE_SIZE}] last 3 conditions: "
                  f"title={results[-3]['category']!r}  short={results[-2]['category']!r}  full={results[-1]['category']!r}")

    with RESULTS_OUT.open("w") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {RESULTS_OUT.relative_to(ROOT)}")
    print(f"Total LLM calls: {len(results):,}")


if __name__ == "__main__":
    main()
