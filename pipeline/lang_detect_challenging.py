"""Phase 0 — stress-test langdetect on 5 challenging samples.

The 10-sample comparison run (lang_detect_compare.py) produced top-confidence
≈ 1.000 for every sample on both libraries. That broke the analysis-plan §1
hypothesis of calibrating a confidence threshold for borderline cases.

Open question: is the binary 1.0 / 0.0 output a tooling limit, or just a
property of well-formed mid-length descriptions? This script answers it by
running langdetect on 5 deliberately challenging inputs and reporting the
full ranked confidence distribution. If we see gradients (0.6 / 0.3 / 0.1
type ranking), confidence-thresholding is viable for hard cases. If every
challenging sample still scores 1.0, the binary issue is universal and
fasttext or another library would be needed to recover gradients.

Run from pipeline/, with venv active:
    python lang_detect_challenging.py

Output: ../docs/investigation/lang_detect_challenging.md
"""
import html as html_lib
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
REPORT = ROOT / "docs" / "investigation" / "lang_detect_challenging.md"

# 5 challenging samples — each picked to stress a different failure mode.
SAMPLES: list[tuple[int, str, str, str]] = [
    (40875393, "navigation-only short text",
     "?",
     "Booking.com job whose 'description' is 234 chars of UI breadcrumbs ('Teams Locations Life at Booking.com...') with no real job prose. Tests whether langdetect can produce a sensible verdict on near-empty, noun-salad inputs."),
    (36263423, "mixed-script (Cyrillic + Latin)",
     "de",
     "AUTO1 German Sales Manager description with embedded Cyrillic characters somewhere in the body. Tests script-mixing robustness."),
    (29904394, "English doc that names 4 EU languages",
     "en",
     "Autodesk Product Support Team — English description that explicitly mentions 'French', 'German', 'Italian', 'Spanish' (multilingual support role). Tests whether named language tokens nudge the verdict."),
    (27276793, "bullet-list-heavy German",
     "de",
     "NEW YORKER German Projektmanager role with 23 <li> items — fragment-heavy, short bullets. Tests whether bullet density produces low-confidence."),
    (35248003, "proper-noun-heavy German",
     "de",
     "Klüh Service Sicherheitsmitarbeiter (security guard) — 64% of words start with a capital, due to German noun-capitalization plus proper nouns (Klüh, Burghausen, etc.). Tests whether the lib confuses 'highly capitalized' with another language."),
]


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def load_sample(jid: int) -> dict:
    with open(PERJOB / f"{jid}.json") as f:
        return json.load(f)


def main() -> None:
    from langdetect import detect_langs, DetectorFactory
    DetectorFactory.seed = 0  # langdetect is non-deterministic without a seed

    L: list[str] = ["# Phase 0 — langdetect stress test on challenging samples", ""]
    L.append("*Goal: validate whether langdetect's binary 1.0/0.0 confidence behaviour holds on "
             "deliberately challenging inputs, or whether challenging cases produce real gradients "
             "we could threshold against in Phase 1.*")
    L.append("")
    L.append("Each sample is fed in full (no truncation). For each we report langdetect's full "
             "ranked language list with probabilities — these sum to ~1.0 across all detected "
             "languages, so the spread tells us whether the detector is confident or hesitant.")
    L.append("")

    L.append("## Summary table")
    L.append("")
    L.append("| ID | Type | Expected | Chars | Top language | Top probability | # langs returned | All langs |")
    L.append("| --- | --- | --- | --- | --- | --- | --- | --- |")

    detail_rows: list[dict] = []

    for jid, kind, expected, why in SAMPLES:
        record = load_sample(jid)
        text = render_text(record.get("description") or "")
        title = (record.get("title") or "")[:60]
        org = (record.get("organization") or {}).get("name", "?")

        t0 = time.perf_counter()
        result = detect_langs(text)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        top = result[0] if result else None
        top_lang = top.lang if top else "?"
        top_prob = f"{top.prob:.4f}" if top else "—"
        all_langs = ", ".join(f"{r.lang}:{r.prob:.3f}" for r in result)

        L.append(f"| {jid} | {kind} | `{expected}` | {len(text):,} | "
                 f"`{top_lang}` | {top_prob} | {len(result)} | {all_langs} |")

        detail_rows.append({
            "jid": jid, "kind": kind, "expected": expected, "why": why,
            "title": title, "org": org, "text": text, "result": result,
            "elapsed_ms": elapsed_ms,
        })

    L.append("")
    L.append("**Reading the table:**")
    L.append("- **Top probability ≈ 1.0** with **# langs = 1** → langdetect is fully confident, no gradient.")
    L.append("- **Top probability < 0.95** OR **# langs > 1** → genuine gradient that could be thresholded against.")
    L.append("")

    L.append("## Per-sample details")
    L.append("")

    for r in detail_rows:
        L.append(f"### {r['jid']} — {r['title']!r} @ {r['org']}")
        L.append("")
        L.append(f"- **Type:** {r['kind']}")
        L.append(f"- **Expected:** `{r['expected']}` — {r['why']}")
        L.append(f"- **Length:** {len(r['text']):,} chars")
        L.append(f"- **langdetect call time:** {r['elapsed_ms']:.1f} ms")
        L.append("")
        L.append("- **First 350 chars of text:**")
        L.append("")
        L.append("```")
        L.append(r["text"][:350])
        L.append("```")
        L.append("")
        L.append("- **Last 250 chars of text:**")
        L.append("")
        L.append("```")
        L.append(r["text"][-250:])
        L.append("```")
        L.append("")
        L.append("- **langdetect ranked predictions (ALL — probabilities sum to ~1):**")
        for pred in r["result"]:
            L.append(f"  - `{pred.lang}` (probability {pred.prob:.4f})")
        L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Analysed {len(SAMPLES)} challenging samples.")


if __name__ == "__main__":
    main()
