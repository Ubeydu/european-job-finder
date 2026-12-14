"""Phase 0 — compare langdetect and lingua-language-detector on 10 curated samples.

Goal: pick whichever is more accurate / faster for our description corpus.
Per design-principles §1 (threshold over binary) and §5 (multi-signal
reconciliation), we evaluate three axes — top-prediction accuracy, speed,
and multi-language fidelity (bilingual / mixed-language documents).

Run from pipeline/, with venv active:
    python lang_detect_compare.py

Output: ../docs/investigation/lang_detect_comparison.md
"""
import html as html_lib
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
REPORT = ROOT / "docs" / "investigation" / "lang_detect_comparison.md"

# 10 curated samples spanning EU languages + bilingual stress test.
# (id, expected_lang_iso_code, rationale)
SAMPLES: list[tuple[int, str, str]] = [
    (66631419, "en", "Flink (Berlin) — software engineering role, clean English"),
    (53597103, "de", "NEW YORKER — Werkstudent, clean German"),
    (67022380, "nl", "Foot Locker Enschede — Dutch (often mis-classified as German)"),
    (70071635, "en+fr", "ATR — bilingual English+French in same description"),
    (73322740, "en", "PepsiCo Greece — English-language role in Greek location"),
    (74767543, "fr", "Allianz France — Conseiller Commercial, clean French"),
    (68146971, "it", "Foot Locker Italy — Addetto Vendita, clean Italian"),
    (75683211, "es", "Allianz Spain — Asesor Comercial, clean Spanish"),
    (72506669, "sv", "Bosch Sweden — Plant Controller, Swedish"),
    (74314515, "hu", "Delivery Hero Hungary — Shift Manager, Hungarian (non-Indo-European)"),
]

def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def load_sample(jid: int) -> dict:
    with open(PERJOB / f"{jid}.json") as f:
        return json.load(f)


def main() -> None:
    from langdetect import detect_langs, DetectorFactory
    from lingua import LanguageDetectorBuilder
    DetectorFactory.seed = 0  # langdetect is non-deterministic without a seed

    print("Building lingua detector (75-language model — first build is slow)...")
    t0 = time.perf_counter()
    detector = LanguageDetectorBuilder.from_all_languages().build()
    lingua_init_s = time.perf_counter() - t0
    print(f"  lingua init: {lingua_init_s:.2f}s")

    L: list[str] = ["# Phase 0 — language detection comparison", ""]
    L.append(f"*{len(SAMPLES)} curated samples comparing `langdetect` vs. `lingua-language-detector`. "
             "Per design-principles §1 (threshold over binary) and §5 (multi-signal reconciliation), "
             "we evaluate three axes: top-prediction accuracy, speed, and multi-language fidelity.*")
    L.append("")
    L.append(f"`lingua` build time (one-time cost, **not** included in per-sample timing): "
             f"**{lingua_init_s:.2f}s**.")
    L.append("")
    L.append("Each sample's description is rendered to plain text and fed in full to both libraries "
             "(no truncation — earlier 1.5k-char cap was cutting off the French half of the ATR "
             "bilingual sample, breaking the multi-language test).")
    L.append("")

    L.append("## Summary table")
    L.append("")
    L.append("| ID | Org | Chars | Expected | langdetect top | langdetect ms | lingua top | lingua ms | lingua seg ms | lingua segments (first 8) |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")

    detail_rows: list[dict] = []
    total_ld_ms = 0.0
    total_li_ms = 0.0
    total_seg_ms = 0.0

    for jid, expected, why in SAMPLES:
        record = load_sample(jid)
        text = render_text(record.get("description") or "")
        title = (record.get("title") or "")[:60]
        org = (record.get("organization") or {}).get("name", "?")

        # langdetect
        t0 = time.perf_counter()
        ld_result = detect_langs(text)
        ld_ms = (time.perf_counter() - t0) * 1000
        ld_top = str(ld_result[0]) if ld_result else "?"

        # lingua — single best
        t0 = time.perf_counter()
        li_result = detector.detect_language_of(text)
        li_ms = (time.perf_counter() - t0) * 1000
        li_top_iso = li_result.iso_code_639_1.name.lower() if li_result else "?"

        # lingua — full confidence ranking (top 3)
        li_confs = list(detector.compute_language_confidence_values(text))[:3]

        # lingua — segmented multi-language detection
        t0 = time.perf_counter()
        li_segments = detector.detect_multiple_languages_of(text)
        seg_ms = (time.perf_counter() - t0) * 1000
        seg_pairs = [
            f"{s.language.iso_code_639_1.name.lower()}:{s.end_index - s.start_index}c"
            for s in li_segments
        ]
        seg_summary_short = ", ".join(seg_pairs[:8])
        if len(seg_pairs) > 8:
            seg_summary_short += f", … (+{len(seg_pairs) - 8} more)"

        L.append(f"| {jid} | {org} | {len(text):,} | `{expected}` | `{ld_top}` | {ld_ms:.1f} | "
                 f"`{li_top_iso}` | {li_ms:.1f} | {seg_ms:.1f} | {seg_summary_short or '—'} |")

        total_ld_ms += ld_ms
        total_li_ms += li_ms
        total_seg_ms += seg_ms
        detail_rows.append({
            "jid": jid, "org": org, "title": title, "expected": expected, "why": why,
            "text": text, "ld_result": ld_result, "li_confs": li_confs,
            "li_segments": li_segments,
        })

    L.append("")
    L.append(f"**Totals** across {len(SAMPLES)} samples: "
             f"langdetect = {total_ld_ms:.1f}ms, "
             f"lingua single-best = {total_li_ms:.1f}ms, "
             f"lingua multi-segment = {total_seg_ms:.1f}ms.")
    L.append("")
    L.append("**Read the `lingua segments` column:** `en:1240c` means a 1,240-char segment "
             "classified as English. For a clean monolingual document expect one segment; "
             "for the bilingual ATR sample expect two or more.")
    L.append("")

    L.append("## Per-sample details")
    L.append("")

    for r in detail_rows:
        L.append(f"### {r['jid']} — {r['title']!r} @ {r['org']}")
        L.append("")
        L.append(f"- **Expected:** `{r['expected']}` ({r['why']})")
        L.append("- **Snippet (first 300 chars):**")
        L.append("")
        L.append("```")
        L.append(r["text"][:300])
        L.append("```")
        L.append("")

        L.append("- **langdetect** ranked predictions (top 3):")
        for pred in r["ld_result"][:3]:
            L.append(f"  - `{pred.lang}` (probability {pred.prob:.3f})")
        L.append("")

        L.append("- **lingua `compute_language_confidence_values`** (top 3):")
        for c in r["li_confs"]:
            L.append(f"  - `{c.language.iso_code_639_1.name.lower()}` (confidence {c.value:.3f})")
        L.append("")

        L.append("- **lingua `detect_multiple_languages_of`** (segmented):")
        if not r["li_segments"]:
            L.append("  - _(no segments returned)_")
        else:
            for s in r["li_segments"]:
                lang = s.language.iso_code_639_1.name.lower()
                seg_text = r["text"][s.start_index:s.end_index][:120]
                L.append(f"  - `{lang}` @ chars {s.start_index}–{s.end_index} "
                         f"({s.end_index - s.start_index} chars):")
                L.append(f"    > {seg_text}...")
        L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Analysed {len(SAMPLES)} samples.")


if __name__ == "__main__":
    main()
