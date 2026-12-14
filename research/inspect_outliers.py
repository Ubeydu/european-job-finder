"""Phase 0 outlier inspection — what's making the longest descriptions long?

Loads the top-5 outlier records (IDs hard-coded from sanity_check.py output)
and writes a markdown report of what's in the raw HTML: SVG embeds, data-URL
images, style blocks, base64-looking blobs. Includes head/tail snippets of
rendered text and raw HTML so they can be eyeballed.
Stdlib only.

Output: docs/investigation/outlier_inspection.md
"""
import html as html_lib
import json
import re
from pathlib import Path

ROOT = Path(__file__).parent
PERJOB = ROOT / "filtered_crawl" / "per_job"
REPORT = ROOT.parent / "docs" / "investigation" / "outlier_inspection.md"

OUTLIER_IDS = [76170442, 76170440, 76170441, 63275413, 74025719]


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def inspect(jid: int, lines: list[str]) -> None:
    f = PERJOB / f"{jid}.json"
    if not f.exists():
        lines.append(f"## id={jid}")
        lines.append("")
        lines.append(f"_File not found at `{f}`_")
        lines.append("")
        return
    j = json.loads(f.read_text())
    if not isinstance(j, dict):
        lines.append(f"## id={jid}")
        lines.append("")
        lines.append("_Null record (top-level JSON null)._")
        lines.append("")
        return

    html = j.get("description") or ""
    text = render_text(html)
    title = j.get("title") or ""
    org = (j.get("organization") or {}).get("name") or "?"

    n_html = len(html)
    n_text = len(text)
    delta = n_html - n_text

    svg_blobs = re.findall(r"<svg[\s\S]*?</svg>", html, re.I)
    data_url_imgs = re.findall(r'<img[^>]*src=["\']data:[^"\']{50,}["\'][^>]*>', html, re.I)
    style_blocks = re.findall(r"<style[\s\S]*?</style>", html, re.I)
    script_blocks = re.findall(r"<script[\s\S]*?</script>", html, re.I)
    base64_runs = re.findall(r"[A-Za-z0-9+/]{200,}={0,2}", html)
    inline_styles = re.findall(r'style="[^"]{50,}"', html)

    title_tags = re.findall(r"<title[\s\S]*?</title>", html, re.I)
    empty_div_ids = re.findall(r'<div\s+id=["\'][^"\']+["\']\s*></div>', html, re.I)
    code_blocks = re.findall(r"<code[\s\S]*?</code>", html, re.I)
    escaped_json_keys = re.findall(r'\\"[A-Za-z_][A-Za-z0-9_-]*\\"\s*:', html)
    json_keys = re.findall(r'(?<!\\)"[A-Za-z_][A-Za-z0-9_-]*"\s*:', html)
    css_vars = re.findall(r"--[A-Za-z][A-Za-z0-9_-]*\s*:", html)
    js_markers = re.findall(r"\b(?:window\.|function\s*\(|var\s+[A-Za-z_]|let\s+[A-Za-z_]|const\s+[A-Za-z_])", html)

    biggest_svg = max((len(b) for b in svg_blobs), default=0)
    biggest_data_url = max((len(b) for b in data_url_imgs), default=0)
    biggest_b64 = max((len(b) for b in base64_runs), default=0)
    biggest_code = max((len(b) for b in code_blocks), default=0)
    sum_svg = sum(len(b) for b in svg_blobs)
    sum_data_url = sum(len(b) for b in data_url_imgs)
    sum_b64 = sum(len(b) for b in base64_runs)
    sum_style = sum(len(b) for b in style_blocks)
    sum_script = sum(len(b) for b in script_blocks)
    sum_code = sum(len(b) for b in code_blocks)

    leak_signals = (len(title_tags) + len(empty_div_ids) + len(code_blocks)
                    + len(escaped_json_keys) + len(css_vars))
    is_artifact = leak_signals > 0

    lines.append(f"## id={jid} — {title!r}")
    lines.append("")
    lines.append(f"**Organization:** {org}")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    lines.append(f"| Raw HTML chars | {n_html:,} |")
    lines.append(f"| Rendered text chars | {n_text:,} |")
    lines.append(f"| Delta (markup) | {delta:,} ({delta / max(1, n_html) * 100:.1f}% of HTML) |")
    lines.append("")
    lines.append("### Verdict")
    lines.append("")
    if is_artifact:
        lines.append("**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.")
    else:
        lines.append("No clear scraping-artifact signals. May be genuinely long content or other bloat (check snippets).")
    lines.append("")
    lines.append("### Leakage / artifact signals")
    lines.append("")
    lines.append("| Pattern | Count | Notes |")
    lines.append("|---|---:|---|")
    lines.append(f"| `<title>` tags | {len(title_tags)} | should be 0 in a real description |")
    lines.append(f"| Empty `<div id=\"...\"></div>` | {len(empty_div_ids)} | DOM scaffolding leak |")
    lines.append(f"| `<code>` blocks | {len(code_blocks)} | sum={sum_code:,}, biggest={biggest_code:,} |")
    lines.append(f"| Escaped JSON keys `\\\"key\\\":` | {len(escaped_json_keys)} | Redux-state leak signature |")
    lines.append(f"| Unescaped JSON keys `\"key\":` | {len(json_keys)} | leaked JSON literal |")
    lines.append(f"| CSS custom props `--name:` | {len(css_vars)} | theme/branding bleed |")
    lines.append(f"| JS markers (`window.`, `function(`, `var/let/const`) | {len(js_markers)} | embedded JavaScript |")
    lines.append("")
    lines.append("### Embedded media / styling")
    lines.append("")
    lines.append("| Element | Count | Sum chars | Biggest |")
    lines.append("|---|---:|---:|---:|")
    lines.append(f"| `<svg>` blocks | {len(svg_blobs)} | {sum_svg:,} | {biggest_svg:,} |")
    lines.append(f"| `<img src=\"data:...\">` embeds | {len(data_url_imgs)} | {sum_data_url:,} | {biggest_data_url:,} |")
    lines.append(f"| `<style>` blocks | {len(style_blocks)} | {sum_style:,} | — |")
    lines.append(f"| `<script>` blocks | {len(script_blocks)} | {sum_script:,} | — |")
    lines.append(f"| Inline `style=\"...\"` attrs (≥50 chars) | {len(inline_styles)} | — | — |")
    lines.append(f"| Base64-ish runs (≥200 chars) | {len(base64_runs)} | {sum_b64:,} | {biggest_b64:,} |")
    lines.append("")
    lines.append("### Rendered text — first 500 chars")
    lines.append("")
    lines.append("```")
    lines.append(text[:500])
    lines.append("```")
    lines.append("")
    lines.append("### Rendered text — last 500 chars")
    lines.append("")
    lines.append("```")
    lines.append(text[-500:])
    lines.append("```")
    lines.append("")
    lines.append("### Raw HTML — first 800 chars")
    lines.append("")
    lines.append("```html")
    lines.append(html[:800])
    lines.append("```")
    lines.append("")


def main() -> None:
    L: list[str] = ["# Phase 0 — outlier inspection", ""]
    L.append(f"_Inspecting top-5 longest descriptions: {OUTLIER_IDS}_")
    L.append("")
    L.append("Goal: classify each as **HTML pollution** (SVG/image/style bloat) "
             "vs. **real long content** vs. **mixed**, then decide a cleanup rule.")
    L.append("")
    for jid in OUTLIER_IDS:
        inspect(jid, L)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")


if __name__ == "__main__":
    main()
