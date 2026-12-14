"""Phase 1 — borderline-case sampler for hand-classification.

Reads pipeline/data/lang_phase1/per_record_lang.jsonl (output of
lang_phase1_scan.py) and selects ~30 candidates spanning four diagnostic
strata. Output is a markdown file with one section per case for the user
to fill in by hand:

  - Stratum A — Multi-language detect_langs vector (top prob < 0.85 OR
    second-rank prob >= 0.10). Tests findings.md §12's claim that per-call
    confidence is binary; surfaces real bilingual records.
  - Stratum B — Very short rendered text (chars < 300). Tests confidence
    stability on minimal inputs.
  - Stratum C — Country/language mismatch (de in FR/IT/ES/PT, en in DE/FR/IT).
    Surfaces mis-detections at specific orgs/templates and real cross-border
    roles.
  - Stratum D — §13 Class-3 mid-zone countries (NL/BE/HU/GR/PL/LU) where
    detect_langs returned >=2 languages. Highest-yield candidates for
    genuine multilingual descriptions.

The script does NOT run any new language detection — it only re-uses the
JSONL from Increment 1. Hand-labels added to the output drive Increment 4's
paragraph-threshold calibration.

Run from pipeline/ (no third-party deps needed):
    python lang_phase1_borderline.py

Output: docs/investigation/lang_phase1_borderline.md
"""
import html as html_lib
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_borderline.md"

SEED = 42
SNIPPET_CHARS = 600

# Hand-classification rubric (v2 — candidate-utility frame, persona-agnostic).
# Each case is labelled with a SET of language codes the job requires from the
# candidate. Filter logic: candidate sees this job iff
# `requires_languages(job) ⊆ candidate.speaks`. No language is privileged.
# 21 EU/EEA/CH/UK official languages, ordered by corpus frequency
# (findings.md §13).
RUBRIC_LANGS = [
    ("de", "German"), ("en", "English"), ("fr", "French"), ("es", "Spanish"),
    ("nl", "Dutch"), ("it", "Italian"), ("pl", "Polish"), ("hu", "Hungarian"),
    ("cs", "Czech"), ("pt", "Portuguese"), ("sv", "Swedish"), ("el", "Greek"),
    ("ro", "Romanian"), ("sk", "Slovak"), ("no", "Norwegian"), ("da", "Danish"),
    ("sl", "Slovenian"), ("hr", "Croatian"), ("bg", "Bulgarian"),
    ("et", "Estonian"), ("fi", "Finnish"),
]
RUBRIC_SPECIAL = [
    ("other", "specify code(s) in Notes (e.g. catalan `ca`, turkish `tr`)"),
    ("uncertain", "too short / garbled / cannot determine"),
]

# §13 Class-3 "roughly balanced" countries (mid-zone)
MID_ZONE_COUNTRIES = {"Netherlands", "Belgium", "Hungary", "Greece", "Poland", "Luxembourg"}

# §13 Class-1 local-dominant countries (for stratum-C "en in local-dominant" picks)
LOCAL_DOMINANT_COUNTRIES = {"Germany", "France", "Italy", "Switzerland", "Austria"}

# Romance/Latin countries (for stratum-C "de in non-DE country" picks)
ROMANCE_COUNTRIES = {"France", "Italy", "Spain", "Portugal"}


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def load_rendered(jid: int) -> str:
    """Re-render the description text for snippet display."""
    p = PERJOB / f"{jid}.json"
    if not p.exists():
        return ""
    j = json.loads(p.read_text())
    if not isinstance(j, dict):
        return ""
    return render_text(j.get("description") or "")


def first_tier4_country(searchable_locations: list[str], tier4: set[str]) -> str | None:
    for s in searchable_locations:
        if s in tier4:
            return s
    return None


def main() -> None:
    rng = random.Random(SEED)

    # Load Tier-4 country set from manifest.
    manifest = json.loads(
        (ROOT / "research" / "filtered_crawl" / "manifest.json").read_text()
    )
    tier4 = set(manifest["filters"]["searchable_locations"])

    # Load JSONL, restrict to detected non-polluted rows.
    rows: list[dict] = []
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("polluted") or not r.get("primary_lang"):
                continue
            r["_country"] = first_tier4_country(r.get("searchable_locations") or [], tier4)
            rows.append(r)

    print(f"Loaded {len(rows):,} detected non-polluted records.")

    # ------- Stratum A — multi-language detect_langs vector -------
    def is_multi_lang(r):
        dl = r.get("detect_langs") or []
        if not dl:
            return False
        top_prob = dl[0][1]
        second = dl[1][1] if len(dl) > 1 else 0.0
        return top_prob < 0.85 or second >= 0.10

    multi = [r for r in rows if is_multi_lang(r)]
    print(f"  Stratum A (multi-language vector) candidate pool: {len(multi):,}")
    stratum_a = rng.sample(multi, k=min(10, len(multi)))

    # ------- Stratum B — very short rendered text (<300 chars) -------
    short = [r for r in rows if r["chars"] < 300]
    print(f"  Stratum B (very short, chars<300) candidate pool: {len(short):,}")
    stratum_b = rng.sample(short, k=min(8, len(short)))

    # ------- Stratum C — country/language mismatch -------
    # 4× de-detected jobs in Romance countries
    de_in_romance = [
        r for r in rows
        if r["primary_lang"] == "de" and r["_country"] in ROMANCE_COUNTRIES
    ]
    # 4× en-detected jobs in local-dominant countries
    en_in_local = [
        r for r in rows
        if r["primary_lang"] == "en" and r["_country"] in LOCAL_DOMINANT_COUNTRIES
    ]
    print(f"  Stratum C de-in-Romance pool: {len(de_in_romance):,}; "
          f"en-in-local-dominant pool: {len(en_in_local):,}")
    stratum_c = (
        rng.sample(de_in_romance, k=min(4, len(de_in_romance)))
        + rng.sample(en_in_local, k=min(4, len(en_in_local)))
    )

    # ------- Stratum D — mid-zone countries with multi-language vector -------
    mid_zone_multi = [
        r for r in rows
        if r["_country"] in MID_ZONE_COUNTRIES and is_multi_lang(r)
    ]
    print(f"  Stratum D (mid-zone × multi-lang) pool: {len(mid_zone_multi):,}")
    stratum_d = rng.sample(mid_zone_multi, k=min(4, len(mid_zone_multi)))

    cases = (
        [("A", r) for r in stratum_a]
        + [("B", r) for r in stratum_b]
        + [("C", r) for r in stratum_c]
        + [("D", r) for r in stratum_d]
    )

    # Render report.
    L: list[str] = ["# Phase 1 — borderline cases for hand-classification", ""]
    L.append(f"_{len(cases)} cases sampled deterministically (seed={SEED}) from "
             f"`{JSONL.relative_to(ROOT)}`. Hand-fill the checkboxes per case and "
             "commit. Increment 4 reads these labels to calibrate the paragraph-"
             "level multilingual threshold and validate the keyword pass._")
    L.append("")
    L.append("## Stratum legend")
    L.append("")
    L.append("- **A** — `detect_langs` top prob < 0.85 OR second-rank prob ≥ 0.10. "
             "Tests findings.md §12's binary-confidence claim; surfaces real bilingual records.")
    L.append("- **B** — rendered text < 300 chars. Tests detection stability on minimal inputs.")
    L.append("- **C** — country/language mismatch (`de` in FR/IT/ES/PT or `en` in "
             "DE/FR/IT/CH/AT). Surfaces template mis-detections and real cross-border roles.")
    L.append("- **D** — §13 Class-3 mid-zone countries (NL, BE, HU, GR, PL, LU) AND "
             "multi-language vector. Highest-yield candidates for genuine multilingual descriptions.")
    L.append("")
    L.append("## Pool sizes")
    L.append("")
    L.append("| Stratum | Pool | Sampled |")
    L.append("| --- | --- | --- |")
    L.append(f"| A | {len(multi):,} | {len(stratum_a)} |")
    L.append(f"| B | {len(short):,} | {len(stratum_b)} |")
    L.append(f"| C (de-in-Romance) | {len(de_in_romance):,} | {min(4, len(de_in_romance))} |")
    L.append(f"| C (en-in-local-dominant) | {len(en_in_local):,} | {min(4, len(en_in_local))} |")
    L.append(f"| D | {len(mid_zone_multi):,} | {len(stratum_d)} |")
    L.append(f"| **Total** | — | **{len(cases)}** |")
    L.append("")
    L.append("---")
    L.append("")

    for i, (stratum, r) in enumerate(cases, start=1):
        text = load_rendered(r["id"])
        snippet = text[:SNIPPET_CHARS]
        if len(text) > SNIPPET_CHARS:
            snippet += "…"
        full_text = text

        dl_str = ", ".join(f"`{c}`:{p:.3f}" for c, p in r.get("detect_langs") or [])
        sl_str = ", ".join(f"`{s}`" for s in r.get("searchable_locations") or [])

        L.append(f"## Case {i} — Stratum {stratum} — id `{r['id']}` — "
                 f"{r['org']} @ {r['_country'] or '?'} — chars {r['chars']:,}")
        L.append("")
        L.append(f"**Title:** {r['title']!r}")
        L.append(f"**`detect_langs`:** {dl_str}")
        L.append(f"**`searchable_locations`:** {sl_str}")
        L.append(f"**`seniority`:** `{r.get('seniority')}` "
                 f"• **`work_mode`:** `{r.get('work_mode')}`")
        # Clickable path so the user can inspect the full per-job JSON
        # (relative path is from the report at docs/investigation/).
        L.append(f"**Per-job JSON:** [{r['id']}.json]"
                 f"(../../research/filtered_crawl/per_job/{r['id']}.json)")
        L.append("")
        L.append(f"**Snippet (first {SNIPPET_CHARS} chars of rendered text):**")
        L.append("")
        L.append("```")
        L.append(snippet or "(no snippet — empty after rendering)")
        L.append("```")
        L.append("")
        # Collapsible full-rendered text for human verification — markdown
        # viewers (incl. VSCode preview, GitHub) render <details> as
        # click-to-expand.
        L.append("<details>")
        L.append(f"<summary>Full rendered description (click to expand) — "
                 f"{len(full_text):,} chars</summary>")
        L.append("")
        L.append("```")
        L.append(full_text or "(empty after rendering)")
        L.append("```")
        L.append("")
        L.append("</details>")
        L.append("")
        L.append("**Hand-classification — `requires_languages`:**")
        L.append("")
        L.append("_Tick all languages this job requires from the candidate. "
                 "Tick `uncertain` alone if undeterminable. Filter logic: "
                 "candidate sees this job if `requires_languages ⊆ candidate.speaks`._")
        L.append("")
        for code, name in RUBRIC_LANGS:
            L.append(f"- [ ] `{code}` — {name}")
        for code, desc in RUBRIC_SPECIAL:
            L.append(f"- [ ] `{code}` — {desc}")
        L.append("")
        L.append("**Notes:** _free-text — surprises, template patterns, "
                 "mis-detections, explicit language requirement keywords spotted, etc._")
        L.append("")
        L.append("---")
        L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Cases sampled: {len(cases)}")


if __name__ == "__main__":
    main()
