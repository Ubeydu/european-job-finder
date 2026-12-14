"""Phase 0 outlier-threshold calibration.

Buckets all valid per-job descriptions into length bands, computes the
artifact-signal rate per band, and dumps 3 random sample records per band
with five-point text snippets (head / 25% / 50% / 75% / tail).

The goal: find the empirical cliff where leaked-state contamination starts,
so the cleanup threshold isn't a guess inherited from doc lore.

Stdlib only. Read-only on the data; writes one markdown report.

Output: docs/investigation/outlier_threshold_calibration.md
"""
import html as html_lib
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).parent
PERJOB = ROOT / "filtered_crawl" / "per_job"
REPORT = ROOT.parent / "docs" / "investigation" / "outlier_threshold_calibration.md"

# (lo, hi) inclusive-exclusive char bands. None as hi means "no upper bound".
BANDS: list[tuple[int, int | None]] = [
    (0, 5_000),
    (5_000, 10_000),
    (10_000, 20_000),
    (20_000, 30_000),
    (30_000, 50_000),
    (50_000, 80_000),
    (80_000, 100_000),
    (100_000, 120_000),
    (120_000, 140_000),
    (140_000, 200_000),
    (200_000, None),
]

SAMPLES_PER_BAND = 3
SEED = 42

# Signal regexes (subset of inspect_outliers.py — the most diagnostic ones).
RX_TITLE = re.compile(r"<title[\s\S]*?</title>", re.I)
RX_CODE = re.compile(r"<code[\s\S]*?</code>", re.I)
RX_STYLE = re.compile(r"<style[\s\S]*?</style>", re.I)
RX_SCRIPT = re.compile(r"<script[\s\S]*?</script>", re.I)
RX_JSON_KEY = re.compile(r'(?<!\\)"[A-Za-z_][A-Za-z0-9_-]*"\s*:')
RX_ESC_JSON_KEY = re.compile(r'\\"[A-Za-z_][A-Za-z0-9_-]*\\"\s*:')
RX_CSS_VAR = re.compile(r"--[A-Za-z][A-Za-z0-9_-]*\s*:")


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def signal_counts(html: str) -> dict[str, int]:
    return {
        "title": len(RX_TITLE.findall(html)),
        "code": len(RX_CODE.findall(html)),
        "style": len(RX_STYLE.findall(html)),
        "script": len(RX_SCRIPT.findall(html)),
        "json_keys": len(RX_JSON_KEY.findall(html)),
        "esc_json_keys": len(RX_ESC_JSON_KEY.findall(html)),
        "css_vars": len(RX_CSS_VAR.findall(html)),
    }


def is_artifact(s: dict[str, int]) -> bool:
    """Conservative rule: any of these markers above their noise floor."""
    return (
        s["title"] >= 1
        or s["code"] >= 1
        or s["json_keys"] >= 50
        or s["esc_json_keys"] >= 5
        or s["css_vars"] >= 3
    )


def band_label(lo: int, hi: int | None) -> str:
    if hi is None:
        return f"{lo // 1000}k+"
    return f"{lo // 1000}k–{hi // 1000}k"


def in_band(n: int, lo: int, hi: int | None) -> bool:
    return n >= lo and (hi is None or n < hi)


def five_point_snippets(text: str) -> list[tuple[str, str]]:
    n = len(text)
    if n < 2000:
        return [
            ("head", text[:250]),
            ("tail", text[-250:] if n > 250 else ""),
        ]
    return [
        ("head", text[:250]),
        ("25%", text[max(0, n // 4 - 250): n // 4 + 250]),
        ("50%", text[max(0, n // 2 - 250): n // 2 + 250]),
        ("75%", text[max(0, (3 * n) // 4 - 250): (3 * n) // 4 + 250]),
        ("tail", text[-250:]),
    ]


def main() -> None:
    rng = random.Random(SEED)
    records: list[dict] = []  # each: {id, title, org, n, html, text, sig, artifact}

    for f in sorted(PERJOB.glob("*.json")):
        try:
            j = json.loads(f.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(j, dict):
            continue
        html = j.get("description") or ""
        text = render_text(html)
        if len(text) == 0:
            continue
        sig = signal_counts(html)
        records.append({
            "id": j.get("id", -1),
            "title": (j.get("title") or "")[:80],
            "org": (j.get("organization") or {}).get("name") or "?",
            "n": len(text),
            "html": html,
            "text": text,
            "sig": sig,
            "artifact": is_artifact(sig),
        })

    L: list[str] = ["# Phase 0 — outlier threshold calibration", ""]
    L.append(f"_Source: `research/filtered_crawl/per_job/`. {len(records):,} valid non-empty descriptions analysed._")
    L.append("")
    L.append("## How records are flagged")
    L.append("")
    L.append("A record is flagged `artifact` if any of:")
    L.append("- contains `<title>` tag (real job descriptions never embed `<title>`)")
    L.append("- contains `<code>` block")
    L.append("- ≥50 unescaped JSON keys (`\"key\":`)")
    L.append("- ≥5 escaped JSON keys (`\\\"key\\\":`)")
    L.append("- ≥3 CSS custom properties (`--name:`)")
    L.append("")
    L.append("These thresholds are deliberately conservative — they should fire on Redux-state / page-chrome / branding-data leaks but not on a job posting that incidentally mentions `\"team\": yes`.")
    L.append("")

    # Band-level summary
    L.append("## Artifact rate by length band")
    L.append("")
    L.append("| Band | Count | % of corpus | Artifacts | Artifact rate |")
    L.append("|---|---:|---:|---:|---:|")
    total = len(records)
    band_records: dict[str, list[dict]] = {}
    for lo, hi in BANDS:
        label = band_label(lo, hi)
        in_this = [r for r in records if in_band(r["n"], lo, hi)]
        band_records[label] = in_this
        n = len(in_this)
        n_art = sum(1 for r in in_this if r["artifact"])
        rate = (n_art / n * 100) if n else 0.0
        share = (n / total * 100) if total else 0.0
        L.append(f"| {label} | {n:,} | {share:.1f}% | {n_art:,} | {rate:.1f}% |")
    L.append("")
    L.append("**Read this table to find the cliff** — the band where artifact rate jumps from ~0% to high. That's the empirical threshold.")
    L.append("")

    # Per-band random samples
    L.append("## Random samples per band (3 records each, five-point snippets)")
    L.append("")
    L.append("Snippet positions: `head` = chars 0–250; `25%/50%/75%` = 500-char windows centred at those positions; `tail` = last 250 chars. For records under 2,000 chars only head + tail are shown.")
    L.append("")

    for lo, hi in BANDS:
        label = band_label(lo, hi)
        in_this = band_records[label]
        L.append(f"### Band {label}  ({len(in_this):,} records)")
        L.append("")
        if not in_this:
            L.append("_No records in this band._")
            L.append("")
            continue
        sample = rng.sample(in_this, min(SAMPLES_PER_BAND, len(in_this)))
        for r in sample:
            verdict = "**artifact**" if r["artifact"] else "clean"
            sig = r["sig"]
            L.append(f"#### id={r['id']} — {r['title']!r} @ {r['org']}")
            L.append("")
            L.append(f"- length: {r['n']:,} chars")
            L.append(f"- verdict: {verdict}")
            L.append(f"- signals: title={sig['title']}, code={sig['code']}, "
                     f"json_keys={sig['json_keys']}, esc_json_keys={sig['esc_json_keys']}, "
                     f"css_vars={sig['css_vars']}, style={sig['style']}, script={sig['script']}")
            L.append("")
            for tag, snippet in five_point_snippets(r["text"]):
                L.append(f"`[{tag}]`")
                L.append("")
                L.append("```")
                L.append(snippet)
                L.append("```")
                L.append("")

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Analysed {len(records):,} records across {len(BANDS)} bands.")


if __name__ == "__main__":
    main()
