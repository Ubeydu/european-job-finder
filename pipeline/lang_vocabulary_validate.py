r"""Phase 1 4a-ii — vocabulary validation against per-language corpus samples.

For each primary-language code with sufficient records in our corpus, sample N
JDs and run `find_language_mentions` against them. Report what each sample's
text matches across the full LANGUAGE_NAMES table, plus what nice-to-have
suppressions fired. The author reviews and flags gaps.

Goal: surface false-negatives in vocabulary (real language requirements that
the regex tables miss). False-positives are also surfaced (matches that look
like FPs from context).

Run from pipeline/, with venv active:
    python lang_vocabulary_validate.py

Output: docs/investigation/lang_vocabulary_validation.md
"""
from __future__ import annotations

import html as html_lib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from lang_detect import (  # noqa: E402
    POLLUTED_THRESHOLD,
    SUPPRESS_WINDOW,
    find_language_mentions,
    render_text,
)
from lang_vocabulary import (  # noqa: E402
    CONFIDENCE_TIER,
    LANGUAGE_NAMES,
)

ROOT = Path(__file__).parent.parent
JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
REPORT = ROOT / "docs" / "investigation" / "lang_vocabulary_validation.md"

SAMPLE_TARGET = 5  # JDs per language. Higher → more thorough; lower → faster.
SEED = 42

# CEFR markers. If these appear in a JD with no LANGUAGE_NAME hits, the
# vocabulary likely missed a language-name pattern in that source language.
CEFR_PATTERN = re.compile(r"\b[ABC][12]\b")


def main() -> None:
    rng = random.Random(SEED)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    # Index records by primary_lang (skipping polluted/uncertain rows)
    by_lang: dict[str, list[dict]] = defaultdict(list)
    with JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("polluted"):
                continue
            if not r.get("primary_lang"):
                continue
            by_lang[r["primary_lang"]].append(r)

    L: list[str] = ["# Phase 1 4a-ii — vocabulary validation", ""]
    L.append(f"_For each primary language with ≥{SAMPLE_TARGET} records, "
             f"{SAMPLE_TARGET} JDs were sampled (deterministic seed={SEED}). "
             "For each, the report shows what LANGUAGE_NAMES patterns matched "
             "across all 21 target languages, plus which matches were suppressed "
             "by a nice-to-have modifier in the source language. Author reviews "
             "the report and flags gaps (false-positives or unmatched-but-implied-"
             "required languages)._")
    L.append("")
    L.append("**Goal**: surface vocabulary gaps. Look for:")
    L.append("- **False positives** — matches that read as country/nationality, not language requirement")
    L.append("- **False negatives** — JDs containing CEFR markers (B1/B2/C1/C2) or obvious language-skill phrasings where no LANGUAGE_NAME pattern fired")
    L.append("- **Suppressor gaps** — matches that should have been suppressed (i.e. the JD says \"X is a plus\" in a phrasing the vocabulary missed)")
    L.append("")

    # Summary header — pool sizes per language
    L.append("## Pool sizes per primary language")
    L.append("")
    L.append("| Code | Tier | Records | Sampled |")
    L.append("| --- | --- | --- | --- |")
    for code in sorted(by_lang.keys(), key=lambda c: -len(by_lang[c])):
        tier = CONFIDENCE_TIER.get(code, "—")
        n = len(by_lang[code])
        sampled = min(SAMPLE_TARGET, n)
        L.append(f"| `{code}` | {tier} | {n:,} | {sampled} |")
    L.append("")
    L.append("---")
    L.append("")

    # Per-language sample sections
    for code in sorted(by_lang.keys()):
        records = by_lang[code]
        sample = rng.sample(records, k=min(SAMPLE_TARGET, len(records)))
        tier = CONFIDENCE_TIER.get(code, "—")

        L.append(f"## `{code}` — primary language ({tier} tier, {len(records):,} records, sampling {len(sample)})")
        L.append("")

        for i, r in enumerate(sample, start=1):
            jid = r["id"]
            org = r.get("org", "?")
            title = r.get("title", "")[:80]
            chars = r.get("chars", 0)

            # Load and render full text
            json_path = PERJOB / f"{jid}.json"
            full_text = ""
            if json_path.exists():
                try:
                    j = json.loads(json_path.read_text())
                    if isinstance(j, dict):
                        full_text = render_text(j.get("description") or "")
                except Exception:
                    pass

            mentions = find_language_mentions(full_text, code)
            cefr_hits = CEFR_PATTERN.findall(full_text)

            L.append(f"### `{code}` sample {i}: id `{jid}` — {org} — *{title}*")
            L.append(f"_chars: {chars:,}_  •  "
                     f"_[per-job JSON](../../research/filtered_crawl/per_job/{jid}.json)_")
            L.append("")

            # Matches table
            if not mentions:
                L.append("**No LANGUAGE_NAME matches found anywhere.**")
                if cefr_hits:
                    L.append(f"⚠️ **CEFR markers present** ({set(cefr_hits)}) — "
                             "potential vocabulary gap (a language requirement is "
                             "stated but no language-name pattern matched).")
                L.append("")
                continue

            L.append("**Language matches:**")
            L.append("")
            L.append("| Target lang | Un-suppressed matches | Suppressed (showing first) |")
            L.append("| --- | --- | --- |")
            for target_lang, bucket in sorted(mentions.items()):
                matches = bucket["matches"]
                suppressed = bucket["suppressed"]
                m_str = ""
                if matches:
                    m_str = "<br>".join(
                        f"`...{snip}...`" for _, _, snip in matches[:3]
                    )
                    if len(matches) > 3:
                        m_str += f"<br>(+{len(matches) - 3} more)"
                s_str = ""
                if suppressed:
                    s, e, snip, sup_pat = suppressed[0]
                    s_str = f"`...{snip}...`<br>by `{sup_pat}`"
                    if len(suppressed) > 1:
                        s_str += f"<br>(+{len(suppressed) - 1} more)"
                L.append(f"| `{target_lang}` | {m_str or '—'} | {s_str or '—'} |")
            L.append("")

            if cefr_hits:
                L.append(f"_CEFR markers in JD_: {sorted(set(cefr_hits))}")
                L.append("")

        L.append("---")
        L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Languages sampled: {len(by_lang)}")
    total_samples = sum(min(SAMPLE_TARGET, len(records)) for records in by_lang.values())
    print(f"Total samples: {total_samples}")


if __name__ == "__main__":
    main()
