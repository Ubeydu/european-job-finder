"""Phase 4 increment 2 — LLM-assisted tech-stack vocabulary discovery.

Runs Ollama llama3.1:8b on each of the 500 sample descriptions with a structured
extraction prompt. Output is per-record list of {name, category, modality} tech
mentions. The discovery prompt is few-shot with 4 worked examples covering the
edge cases (required+nice-to-have mix, bare stack list, section-headed list,
ambiguous in-prose mention).

Resumable: appends to extractions.jsonl, skips already-processed ids.

After per-record extraction is complete, aggregates into vocabulary_aggregated.json
(per-term counts + modality breakdown, sorted by frequency within category) and
writes a markdown summary report.

Reads:
  - pipeline/data/tech_phase4/sample_500.jsonl

Writes:
  - pipeline/data/tech_phase4/extractions.jsonl   (gitignored, append-only)
  - pipeline/data/tech_phase4/vocabulary_aggregated.json  (gitignored)
  - docs/investigation/tech_phase4_discovery.md   (auto-generated report)

Run from pipeline/, with venv active and Ollama running:

    python tech_phase4_discover.py

Estimated wall-clock: ~12–15 min for 500 records on M2 Pro.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
SAMPLE_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "sample_v2_extended.jsonl"
OUT_JSONL = Path(__file__).parent / "data" / "tech_phase4" / "extractions.jsonl"
OUT_AGG = Path(__file__).parent / "data" / "tech_phase4" / "vocabulary_aggregated.json"
REPORT = ROOT / "docs" / "investigation" / "tech_phase4_discovery.md"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1:8b"
SEED = 42
DESCRIPTION_TRUNCATE_CHARS = 5000

# Few-shot prompt. The 4 examples cover the edge cases identified during plan
# review with the user: required+nice-to-have mix, bare stack list, section-
# headed list, ambiguous in-prose mention.
PROMPT_TEMPLATE = """You are extracting tech-stack mentions from a job description for a search filter.

For each technology mentioned, output one JSON object with three fields:
- "name": the canonical name (e.g. "Python", "React", "AWS", "PostgreSQL"). Strip version numbers ("Vue 3" -> "Vue") and ".js" suffixes ("React.js" -> "React") for grouping.
- "category": one of: language, framework, library, database, cloud_platform, cloud_service, devops_tool, data_tool, enterprise_software, operating_system, methodology_or_concept, other.
- "modality": one of:
   - "required": explicit must-have (e.g. "5+ years of X", "must have X", "fluent in X", "Required: X").
   - "nice_to_have": explicit optional (e.g. "X is a plus", "exposure to X", "ideally X", "Nice to have: X").
   - "mentioned": appears descriptively in prose without being framed as a candidate requirement (e.g. "we use X for our pipeline").
   - When a tech appears in a bare comma-separated stack list with no framing, default to "required".

Output only a JSON object with one key "terms" mapping to a list of these objects. No prose, no markdown, no commentary.

Do NOT extract: job functions (Backend Engineer), generic concepts without specific tools (CI/CD as a concept), generic product-class names ("relational databases", "NoSQL databases", "message queues", "containers" — only extract specific products like PostgreSQL, MongoDB, RabbitMQ, Docker), soft skills, methodologies without tools (Scrum, Agile — but DO extract specific Scrum tools like Jira), company names, language requirements (English, German), or non-technical platforms (LinkedIn, Indeed).

EXAMPLES:

Description: "We're looking for a Senior Backend Engineer with 5+ years of experience in Python and Django. Knowledge of Kubernetes is a plus. Experience with Redis would be beneficial."
Output: {"terms": [{"name": "Python", "category": "language", "modality": "required"}, {"name": "Django", "category": "framework", "modality": "required"}, {"name": "Kubernetes", "category": "devops_tool", "modality": "nice_to_have"}, {"name": "Redis", "category": "database", "modality": "nice_to_have"}]}

Description: "Tech stack: React, TypeScript, Node.js, AWS, PostgreSQL, Docker, Kafka."
Output: {"terms": [{"name": "React", "category": "framework", "modality": "required"}, {"name": "TypeScript", "category": "language", "modality": "required"}, {"name": "Node", "category": "framework", "modality": "required"}, {"name": "AWS", "category": "cloud_platform", "modality": "required"}, {"name": "PostgreSQL", "category": "database", "modality": "required"}, {"name": "Docker", "category": "devops_tool", "modality": "required"}, {"name": "Kafka", "category": "data_tool", "modality": "required"}]}

Description: "Required: Python, Django, PostgreSQL. Nice to have: Redis, AWS, Docker."
Output: {"terms": [{"name": "Python", "category": "language", "modality": "required"}, {"name": "Django", "category": "framework", "modality": "required"}, {"name": "PostgreSQL", "category": "database", "modality": "required"}, {"name": "Redis", "category": "database", "modality": "nice_to_have"}, {"name": "AWS", "category": "cloud_platform", "modality": "nice_to_have"}, {"name": "Docker", "category": "devops_tool", "modality": "nice_to_have"}]}

Description: "Our platform processes billions of events daily. We use Kafka for our event pipeline and Snowflake as our warehouse. The team has been migrating from Redshift over the past year."
Output: {"terms": [{"name": "Kafka", "category": "data_tool", "modality": "mentioned"}, {"name": "Snowflake", "category": "data_tool", "modality": "mentioned"}, {"name": "Redshift", "category": "data_tool", "modality": "mentioned"}]}

Now extract from this description:

{description}

Output:"""


def _ollama_call(prompt: str, retries: int = 2, timeout: int = 120) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 512,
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
    return f"ERROR: {type(last_err).__name__}: {last_err}"


def _parse_terms(raw: str) -> tuple[list[dict], bool]:
    """Tolerant JSON extraction. Returns (terms_list, parse_ok)."""
    if raw.startswith("ERROR:"):
        return [], False
    # Try strict parse first
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and isinstance(obj.get("terms"), list):
            return [t for t in obj["terms"] if isinstance(t, dict) and t.get("name")], True
    except json.JSONDecodeError:
        pass
    # Fallback: regex-extract the outermost {...} block
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict) and isinstance(obj.get("terms"), list):
                return [t for t in obj["terms"] if isinstance(t, dict) and t.get("name")], True
        except json.JSONDecodeError:
            pass
    return [], False


def _normalize_name(name: str) -> str:
    """Light normalization for aggregation grouping. Keeps display capitalization."""
    s = name.strip()
    # Strip trailing version markers like " 3", " 3.x", " v3"
    s = re.sub(r"\s+v?\d+(\.\d+)*(\.x)?$", "", s)
    # Strip ".js" suffix on a name (React.js -> React, Node.js -> Node)
    s = re.sub(r"\.js$", "", s, flags=re.IGNORECASE)
    return s.strip()


def _load_processed_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    seen: set[int] = set()
    with path.open() as f:
        for line in f:
            try:
                seen.add(json.loads(line)["id"])
            except (json.JSONDecodeError, KeyError):
                continue
    return seen


def main() -> None:
    if not SAMPLE_JSONL.exists():
        print(f"ERROR: sample file not found: {SAMPLE_JSONL}", file=sys.stderr)
        sys.exit(1)

    samples: list[dict] = []
    with SAMPLE_JSONL.open() as f:
        for line in f:
            samples.append(json.loads(line))
    print(f"Loaded {len(samples):,} sample records")

    processed = _load_processed_ids(OUT_JSONL)
    if processed:
        print(f"Resuming: {len(processed):,} records already processed; will skip.")
    todo = [s for s in samples if s["id"] not in processed]
    print(f"To process: {len(todo):,}")

    t_start = time.time()
    parse_ok = 0
    parse_fail = 0

    with OUT_JSONL.open("a") as out:
        for i, rec in enumerate(todo, start=1):
            desc = rec["description_text"][:DESCRIPTION_TRUNCATE_CHARS]
            prompt = PROMPT_TEMPLATE.replace("{description}", desc)
            t0 = time.time()
            raw = _ollama_call(prompt)
            elapsed = time.time() - t0
            terms, ok = _parse_terms(raw)
            if ok:
                parse_ok += 1
            else:
                parse_fail += 1
            row = {
                "id": rec["id"],
                "title": rec["title"],
                "category_path": rec["category_path"],
                "terms": terms,
                "raw_response": raw if not ok else None,
                "parse_ok": ok,
                "elapsed_s": round(elapsed, 2),
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            if i % 25 == 0 or i == len(todo):
                wall = time.time() - t_start
                rate = i / wall if wall > 0 else 0
                eta = (len(todo) - i) / rate if rate > 0 else 0
                print(
                    f"[{i:>3}/{len(todo)}] parse_ok={parse_ok} fail={parse_fail} "
                    f"avg={wall/i:.2f}s eta={eta/60:.1f}min"
                )

    print(f"\nExtraction complete in {(time.time() - t_start)/60:.1f} min")
    print(f"Parse OK: {parse_ok} / {parse_ok + parse_fail}")

    _aggregate_and_report()


def _aggregate_and_report() -> None:
    """Read extractions.jsonl, build vocabulary_aggregated.json + markdown report."""
    rows: list[dict] = []
    with OUT_JSONL.open() as f:
        for line in f:
            rows.append(json.loads(line))

    # Per-term aggregation: normalized_name -> {category_counter, modality_counter, aliases, count}
    by_name: dict[str, dict] = defaultdict(lambda: {
        "aliases": Counter(),
        "categories": Counter(),
        "modalities": Counter(),
        "count": 0,
    })
    n_records_with_terms = 0
    n_total_records = len(rows)
    n_parse_fail = sum(1 for r in rows if not r["parse_ok"])
    for row in rows:
        if not row["parse_ok"]:
            continue
        if row["terms"]:
            n_records_with_terms += 1
        for t in row["terms"]:
            name = t.get("name", "").strip()
            if not name:
                continue
            norm = _normalize_name(name)
            # Group by lowercased normalized name; keep aliases for display
            key = norm.lower()
            entry = by_name[key]
            entry["aliases"][norm] += 1
            cat = t.get("category", "other")
            entry["categories"][cat] += 1
            mod = t.get("modality", "mentioned")
            entry["modalities"][mod] += 1
            entry["count"] += 1

    # Build aggregated structure: by category -> sorted list of terms
    agg_by_category: dict[str, list[dict]] = defaultdict(list)
    for key, entry in by_name.items():
        primary_alias = entry["aliases"].most_common(1)[0][0]
        primary_category = entry["categories"].most_common(1)[0][0]
        agg_by_category[primary_category].append({
            "name": primary_alias,
            "lookup_key": key,
            "count": entry["count"],
            "categories_seen": dict(entry["categories"]),
            "modalities_seen": dict(entry["modalities"]),
            "aliases": dict(entry["aliases"]),
        })
    for cat in agg_by_category:
        agg_by_category[cat].sort(key=lambda x: -x["count"])

    # Sort categories by total mentions
    cat_totals = {c: sum(t["count"] for t in terms) for c, terms in agg_by_category.items()}
    sorted_cats = sorted(cat_totals.items(), key=lambda x: -x[1])

    # Write JSON
    agg_payload = {
        "metadata": {
            "model": OLLAMA_MODEL,
            "sample_size": n_total_records,
            "records_with_terms": n_records_with_terms,
            "parse_failures": n_parse_fail,
            "distinct_terms": len(by_name),
        },
        "by_category": {c: agg_by_category[c] for c, _ in sorted_cats},
    }
    with OUT_AGG.open("w") as f:
        json.dump(agg_payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {OUT_AGG.relative_to(ROOT)} ({len(by_name)} distinct terms)")

    # Write markdown report
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    L: list[str] = []
    L.append("# Phase 4 increment 2 — Tech-stack vocabulary discovery")
    L.append("")
    L.append("Auto-generated by `pipeline/tech_phase4_discover.py`. Do not edit by hand.")
    L.append("")
    L.append("## Run metadata")
    L.append("")
    L.append(f"- Model: `{OLLAMA_MODEL}` (temperature=0.1, num_ctx=8192, num_predict=512, seed={SEED})")
    L.append(f"- Sample size: **{n_total_records}** descriptions")
    L.append(f"- Records with ≥1 term extracted: **{n_records_with_terms}** ({100*n_records_with_terms/max(n_total_records,1):.1f}%)")
    L.append(f"- Parse failures: **{n_parse_fail}**")
    L.append(f"- Distinct terms (post-normalization): **{len(by_name)}**")
    L.append(f"- Description truncation: first {DESCRIPTION_TRUNCATE_CHARS:,} chars")
    L.append("")
    # ----------------- Sampling design section -----------------
    # Computed live from sample_v2_extended.jsonl (the input to this run) so that
    # any future re-run of _aggregate_and_report() reflects whatever sample is on
    # disk. v1 reference numbers are hardcoded since v1 is sealed audit history.

    SAMPLE_FILE = SAMPLE_JSONL  # this run's input
    sample_records: list[dict] = []
    if SAMPLE_FILE.exists():
        with SAMPLE_FILE.open() as f:
            for line in f:
                sample_records.append(json.loads(line))

    SENIOR_TIERS = {"mid_senior", "senior", "director", "vice_president", "cxo"}

    by_source = Counter(r.get("_source") or "(unknown)" for r in sample_records)
    by_seniority_full = Counter(r.get("seniority") or "(null)" for r in sample_records)
    by_lang_full = Counter(r.get("primary_lang") or "(null)" for r in sample_records)
    senior_count = sum(by_seniority_full.get(t, 0) for t in SENIOR_TIERS)
    senior_pct = 100 * senior_count / max(len(sample_records), 1)
    nonen_count = sum(n for lang, n in by_lang_full.items() if lang != "en")
    nonen_pct = 100 * nonen_count / max(len(sample_records), 1)

    L.append("## Sampling design")
    L.append("")
    L.append(
        "This v2 sample was built after the v1 EN-only sample (500 records, 87% senior+) "
        "was discarded for introducing a methodological seniority bias via the "
        "`primary_lang == 'en'` filter. The v1 audit trail is preserved at "
        "`pipeline/data/tech_phase4/*_v1_en_only.*` for reproducibility. The v2 redesign "
        "had two phases:"
    )
    L.append("")
    L.append("### Phase A — Drop the language filter, process the full role-tagged tech pool")
    L.append("")
    L.append(
        "Filters applied at sample build time:"
    )
    L.append("")
    L.append("- `role_category` non-null AND `top_level ∈ {1 Software & Data Engineering, 2 Data & Analytics}`")
    L.append("- record exists in `lang_phase1` (per-job description available)")
    L.append("- `polluted == false` (per [findings.md §11](../findings.md#11-outlier-descriptions--scraping-artifacts-and-content-corruption))")
    L.append("- description rendered text >= 1,500 chars (drops nav-breadcrumb pattern, [findings.md §8](../findings.md#8-description-content-profile-50-description-sample))")
    L.append("- **No language filter** (the v1 EN-only filter is gone)")
    L.append("")
    L.append(
        "Result: 583 records (the v2 base). Senior%: 85.6%. The 1.4 percentage-point drop "
        "from v1's 87.0% revealed that the language filter was NOT the dominant bias source — "
        "the heuristic role-tagger itself only catches keyword titles, which structurally "
        "skew senior MNC."
    )
    L.append("")
    L.append("### Phase B — Targeted junior-tech expansion via the Phase 3 LLM-pending pile")
    L.append("")
    L.append(
        "To reach junior tech roles whose titles don't match the heuristic role-tagger's "
        "keyword patterns (e.g. `Werkstudent IT`, `Stagiaire Développement Software`, "
        "`Praktikum Softwareentwicklung`), Path B fishes from the 13,360-record LLM-pending "
        "pile produced by Phase 3 ([findings.md §16](../findings.md#16-job-role-taxonomy-and-classification)) "
        "and runs Phase 3's shipped LLM classifier on the keyword-targeted subset:"
    )
    L.append("")
    L.append("1. **T1 inventory** — filter the LLM-pending pile to:")
    L.append("   - `seniority IN {internship, entry_level, associate, null}`")
    L.append("   - `polluted == false` AND `chars >= 1500`")
    L.append("   - title matches multilingual tech-keyword regex (EN/DE/FR/ES/IT/NL stems)")
    L.append("   - Result: 333 keyword-filtered candidates (48% EN / 52% non-EN)")
    L.append("2. **T2 LLM classification** — run Phase 3's title-only A2 prompt on each candidate.")
    L.append("   Result: 197 confirmed `top_level ∈ {1, 2}` (59.2% precision over the 333).")
    L.append("3. **T3 sample build** — combine v2 base (583) + path_b additions (197) into the 780-record extended pool.")
    L.append("")
    L.append("**False-positive caveat for Phase B**: Phase 3's LLM is 44% top-level accurate on the acceptance test ([findings.md §16](../findings.md#16-job-role-taxonomy-and-classification)). The 197 path_b additions therefore include an estimated ~80 false positives (non-tech roles tagged tech). These produce ~0 tech terms in this discovery run and self-suppress in aggregation — they don't pollute the vocabulary table, only consume ~12 minutes of compute. Verified empirically in T4's 20-record smoke test (records #17 and #19 confirmed the self-suppression).")
    L.append("")
    L.append("### Final extended-pool composition")
    L.append("")
    L.append("| Metric | Value |")
    L.append("|---|---|")
    L.append(f"| Total records processed | **{len(sample_records):,}** |")
    L.append(f"| from v2 base (full role-tagged pool, no lang filter) | {by_source.get('v2_base', 0):,} |")
    L.append(f"| from Path B targeted (junior-tech via Phase 3 LLM) | {by_source.get('path_b_targeted', 0):,} |")
    L.append(f"| Senior+ share | **{senior_count}/{len(sample_records)} = {senior_pct:.1f}%** |")
    L.append(f"| Non-EN share | {nonen_count}/{len(sample_records)} = {nonen_pct:.1f}% |")
    L.append(f"| Languages represented | {len(by_lang_full)} |")
    L.append("")
    L.append("**Bias-mitigation progression**:")
    L.append("")
    L.append("- v1 EN-only baseline: **87.0%** senior+ (rejected; methodological-bias artefact)")
    L.append("- v2 base only: 85.6% senior+ (small drop; revealed structural cause)")
    L.append(f"- v2 extended (this run): **{senior_pct:.1f}%** senior+ (Path B's targeted junior expansion)")
    L.append("")
    L.append("### Documented residual limitation")
    L.append("")
    L.append(
        "The corpus genuinely under-represents small-shop European web-dev work (PHP/Laravel/"
        "WordPress/Symfony shops, junior frontend bootcamp tooling). The role-tagged + LLM-pending "
        "subsets sampled here are dominated by MNC junior roles (Bosch/Airbus/Daimler "
        "Werkstudent and Praktikum positions in IT/embedded/data) and IT support / "
        "Microsoft Dynamics / SAP roles — different vocabulary than what the user's "
        "Laravel/Vue/AWS profile lives in. Empirical evidence: Laravel surfaced 1 mention "
        "in v1, 1 mention in v2 extended. Vue: 6 → 10. Symfony: 2 → 2. WordPress: 0 → 0."
    )
    L.append("")
    L.append(
        "Consequence: discovery cannot find what isn't in the corpus at scale. The "
        "Increment 3 hand-extension list (~20–30 web-dev terms anchored on the user's "
        "profile: Laravel/Eloquent/Composer, Vue/Pinia/Vuex/Nuxt/Inertia/Livewire, "
        "Tailwind/Bootstrap/jQuery/htmx/Alpine, plus WordPress/Drupal/Joomla, plus "
        "junior-leaning ML libs Streamlit/Gradio) is the production mechanism that gives "
        "the user's filter coverage of small-shop tech. This is by design per "
        "[design-principles.md §1 (threshold over binary)](../design-principles.md#1-threshold-over-binary) "
        "and §13 (empirical, human-validated calibration)."
    )
    L.append("")
    L.append("## Per-category top terms (top 30)")
    L.append("")
    for cat, total in sorted_cats:
        terms = agg_by_category[cat]
        L.append(f"### {cat} ({len(terms)} distinct, {total} mentions)")
        L.append("")
        L.append("| Term | Mentions | Required | Nice-to-have | Mentioned |")
        L.append("|---|---:|---:|---:|---:|")
        for t in terms[:30]:
            mods = t["modalities_seen"]
            L.append(
                f"| `{t['name']}` | {t['count']} | "
                f"{mods.get('required', 0)} | "
                f"{mods.get('nice_to_have', 0)} | "
                f"{mods.get('mentioned', 0)} |"
            )
        L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Wrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
