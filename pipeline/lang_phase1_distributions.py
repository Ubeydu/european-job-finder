"""Phase 1 — language distributions over the scanned corpus.

Reads pipeline/data/lang_phase1/per_record_lang.jsonl (output of
lang_phase1_scan.py) and produces four distributions:

1. Overall primary-language histogram (with EU/EEA/CH/UK annotation)
2. Per-country language mix (weighted 1/n attribution across a record's
   Tier-4 countries)
3. Per-organization language mix (top 30 by record count)
4. Seniority × language cross-tab

Tier-4 country list is loaded from research/filtered_crawl/manifest.json so
the script tracks the actual crawl scope.

Run from pipeline/, with venv active (no third-party deps needed; runs in
seconds — kept here for proximity to the upstream scan):
    python lang_phase1_distributions.py

Output: docs/investigation/lang_phase1_distributions.md
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
MANIFEST = ROOT / "research" / "filtered_crawl" / "manifest.json"
REPORT = ROOT / "docs" / "investigation" / "lang_phase1_distributions.md"

# EU + EEA + CH + UK official languages (ISO 639-1 codes).
# Source: union of EU 24 + Norway/Iceland/Liechtenstein/Switzerland/UK official
# languages. Used to annotate the overall histogram and (in Increment 5) drive
# the filter dropdown.
EU_EEA_UK_OFFICIAL = {
    "bg": "Bulgarian", "cs": "Czech", "da": "Danish", "de": "German",
    "el": "Greek", "en": "English", "es": "Spanish", "et": "Estonian",
    "fi": "Finnish", "fr": "French", "ga": "Irish", "hr": "Croatian",
    "hu": "Hungarian", "is": "Icelandic", "it": "Italian", "lt": "Lithuanian",
    "lv": "Latvian", "mt": "Maltese", "nl": "Dutch", "no": "Norwegian",
    "pl": "Polish", "pt": "Portuguese", "ro": "Romanian", "sk": "Slovak",
    "sl": "Slovenian", "sv": "Swedish",
    # CH adds rm (Romansh); ga = Irish; mt = Maltese already covered.
    "rm": "Romansh",
}

# Friendly names for any language we might surface that isn't in EU_EEA_UK_OFFICIAL
EXTRA_LANG_NAMES = {
    "ca": "Catalan",
    "tr": "Turkish",
    "ru": "Russian",
    "uk": "Ukrainian",
    "af": "Afrikaans",
    "tl": "Tagalog",
    "id": "Indonesian",
    "vi": "Vietnamese",
    "sw": "Swahili",
    "so": "Somali",
    "cy": "Welsh",
}


def lang_name(code: str) -> str:
    return EU_EEA_UK_OFFICIAL.get(code) or EXTRA_LANG_NAMES.get(code) or code


def load_tier4() -> set[str]:
    m = json.loads(MANIFEST.read_text())
    return set(m["filters"]["searchable_locations"])


def load_rows() -> list[dict]:
    rows = []
    with JSONL.open() as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def render_overall(L: list[str], detected: list[dict]) -> None:
    hist: Counter[str] = Counter(r["primary_lang"] for r in detected)
    L.append("## 1. Overall primary-language histogram")
    L.append("")
    L.append(f"Counts the top entry of `detect_langs` for each of the {len(detected):,} "
             "successfully-detected records (excludes empty / polluted / "
             "`LangDetectException` rows). The full multi-language vector is preserved "
             "per-record in the JSONL and used by Increment 4.")
    L.append("")
    L.append("`✔` in the **EU/EEA/CH/UK official** column means the language is in the "
             "official-languages superset for the Tier-4 region (drives the Increment 5 "
             "filter dropdown).")
    L.append("")
    L.append("| Rank | Code | Language | Records | % of detected | EU/EEA/CH/UK official |")
    L.append("|---:|---|---|---:|---:|:---:|")
    for i, (code, n) in enumerate(hist.most_common(), start=1):
        official = "✔" if code in EU_EEA_UK_OFFICIAL else ""
        L.append(f"| {i} | `{code}` | {lang_name(code)} | {n:,} | "
                 f"{n / max(1, len(detected)) * 100:.2f}% | {official} |")
    L.append("")
    L.append(f"Distinct primary languages: **{len(hist)}**. "
             f"In EU/EEA/CH/UK official set: **{sum(1 for c in hist if c in EU_EEA_UK_OFFICIAL)}**.")
    L.append("")


def render_per_country(L: list[str], detected: list[dict], tier4: set[str]) -> None:
    # Attribution rule Q1(a): for a record with K Tier-4 countries in its
    # searchable_locations, each country gets weight 1/K. Records with zero
    # Tier-4 countries → "_unknown" bucket.
    country_total: dict[str, float] = defaultdict(float)
    country_lang: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    unknown_count = 0
    for r in detected:
        countries = [c for c in (r.get("searchable_locations") or []) if c in tier4]
        if not countries:
            unknown_count += 1
            country_total["_unknown"] += 1.0
            country_lang["_unknown"][r["primary_lang"]] += 1.0
            continue
        w = 1.0 / len(countries)
        for c in countries:
            country_total[c] += w
            country_lang[c][r["primary_lang"]] += w

    L.append("## 2. Per-country language mix")
    L.append("")
    L.append("Each record contributes weight `1 / (# Tier-4 countries in its "
             "`searchable_locations`)`. Records with no Tier-4 country in the field "
             "fall into `_unknown`.")
    L.append("")
    L.append(f"_Tier-4 country set (loaded from `research/filtered_crawl/manifest.json`): "
             f"{len(tier4)} countries._")
    L.append(f"_`_unknown` (no Tier-4 country in `searchable_locations`): "
             f"**{unknown_count:,}** records._")
    L.append("")
    L.append("| Country | Records (weighted) | Top 3 languages |")
    L.append("|---|---:|---|")
    sorted_countries = sorted(country_total.items(), key=lambda kv: kv[1], reverse=True)
    for c, total in sorted_countries:
        top3 = sorted(country_lang[c].items(), key=lambda kv: kv[1], reverse=True)[:3]
        top3_str = ", ".join(
            f"`{code}` {n / max(1e-9, total) * 100:.0f}%" for code, n in top3
        )
        L.append(f"| {c} | {total:.0f} | {top3_str} |")
    L.append("")


def render_per_org(L: list[str], detected: list[dict], top_n: int = 30) -> None:
    org_total: Counter[str] = Counter()
    org_lang: dict[str, Counter[str]] = defaultdict(Counter)
    for r in detected:
        org = r["org"]
        org_total[org] += 1
        org_lang[org][r["primary_lang"]] += 1

    L.append(f"## 3. Per-organization language mix (top {top_n})")
    L.append("")
    L.append("Top organizations by detected-record count. The mix surfaces "
             "monoglot template-driven orgs (e.g. Deutsche Post all-DE) versus "
             "multi-locale orgs (e.g. Accenture / Workday-feed companies).")
    L.append("")
    L.append("| Organization | Records | Top 3 languages |")
    L.append("|---|---:|---|")
    for org, total in org_total.most_common(top_n):
        top3 = org_lang[org].most_common(3)
        top3_str = ", ".join(f"`{c}` {n / total * 100:.0f}%" for c, n in top3)
        L.append(f"| {org} | {total:,} | {top3_str} |")
    L.append("")


def render_seniority_x_lang(L: list[str], detected: list[dict]) -> None:
    # Cross-tab: rows = seniority, cols = top-N global languages.
    global_hist: Counter[str] = Counter(r["primary_lang"] for r in detected)
    top_langs = [c for c, _ in global_hist.most_common(8)]

    sen_total: Counter[str] = Counter()
    sen_lang: dict[str, Counter[str]] = defaultdict(Counter)
    for r in detected:
        s = r.get("seniority") or "(null)"
        sen_total[s] += 1
        sen_lang[s][r["primary_lang"]] += 1

    L.append("## 4. Seniority × primary-language cross-tab")
    L.append("")
    L.append("Percentages are within-row (per-seniority share). Languages outside the "
             "global top 8 are summed into `other`.")
    L.append("")
    header = "| Seniority | Records | " + " | ".join(f"`{c}`" for c in top_langs) + " | other |"
    sep = "|---|---:|" + "---:|" * (len(top_langs) + 1)
    L.append(header)
    L.append(sep)
    for s, total in sen_total.most_common():
        cells = []
        for c in top_langs:
            n = sen_lang[s].get(c, 0)
            cells.append(f"{n / total * 100:.1f}%")
        other = total - sum(sen_lang[s].get(c, 0) for c in top_langs)
        cells.append(f"{other / total * 100:.1f}%")
        L.append(f"| `{s}` | {total:,} | " + " | ".join(cells) + " |")
    L.append("")


def main() -> None:
    rows = load_rows()
    tier4 = load_tier4()
    detected = [r for r in rows if not r.get("polluted") and r.get("primary_lang")]

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    L: list[str] = ["# Phase 1 — language distributions", ""]
    L.append(f"_Source: `{JSONL.relative_to(ROOT)}` "
             f"({len(rows):,} rows; {len(detected):,} successfully detected)_")
    L.append("")

    render_overall(L, detected)
    render_per_country(L, detected, tier4)
    render_per_org(L, detected)
    render_seniority_x_lang(L, detected)

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Rows considered: {len(rows):,}; detected: {len(detected):,}.")


if __name__ == "__main__":
    main()
