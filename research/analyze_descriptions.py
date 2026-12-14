"""Analyze the 50 real descriptions in tactical_sample/per_job/. Outputs docs/investigation/description_analysis.md."""
import html as html_lib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
PERJOB = ROOT / "tactical_sample" / "per_job"
REPORT = ROOT.parent / "docs" / "investigation" / "description_analysis.md"

TECH = {
    "Programming languages": [
        r"\bPython\b", r"\bJava\b(?!Script)", r"\bJavaScript\b", r"\bTypeScript\b",
        r"\bGo(?:lang)?\b", r"\bRust\b", r"\bC\+\+", r"\bC#\b", r"\bRuby\b",
        r"\bPHP\b", r"\bSwift\b", r"\bKotlin\b", r"\bScala\b", r"\bPerl\b", r"\bGroovy\b",
    ],
    "Web frontend": [
        r"\bReact(?:\.js)?\b", r"\bVue(?:\.js)?\b", r"\bAngular\b", r"\bSvelte\b",
        r"\bNext\.?js\b", r"\bNuxt\b", r"\bHTML5?\b", r"\bCSS3?\b",
        r"\bSass\b", r"\bTailwind\b", r"\bjQuery\b",
    ],
    "Web backend": [
        r"\bNode(?:\.js)?\b", r"\bDjango\b", r"\bFlask\b", r"\bFastAPI\b",
        r"\bSpring(?:\s*Boot)?\b", r"\bExpress(?:\.js)?\b", r"\bRails\b",
        r"\bLaravel\b", r"\bASP\.NET\b", r"\.NET\b",
    ],
    "Cloud / infra": [
        r"\bAWS\b", r"\bAmazon Web Services\b", r"\bAzure\b", r"\bGCP\b",
        r"\bGoogle Cloud\b", r"\bKubernetes\b", r"\bK8s\b", r"\bDocker\b",
        r"\bTerraform\b", r"\bAnsible\b", r"\bHelm\b", r"\bServerless\b",
        r"\bLambda\b", r"\bEC2\b", r"\bS3\b",
    ],
    "Databases": [
        r"\bSQL\b", r"\bMySQL\b", r"\bPostgreSQL\b", r"\bPostgres\b", r"\bMongoDB\b",
        r"\bRedis\b", r"\bCassandra\b", r"\bElasticsearch\b", r"\bDynamoDB\b",
        r"\bBigQuery\b", r"\bSnowflake\b", r"\bOracle\s+DB?\b", r"\bSQLite\b", r"\bNoSQL\b",
    ],
    "Data / ML": [
        r"\bTensorFlow\b", r"\bPyTorch\b", r"\bscikit-learn\b", r"\bsklearn\b",
        r"\bPandas\b", r"\bNumPy\b", r"\bSpark\b", r"\bAirflow\b", r"\bKafka\b",
        r"\bdbt\b", r"\bTableau\b", r"\bPower\s*BI\b", r"\bLooker\b", r"\bHadoop\b",
        r"\bDatabricks\b", r"\bSnowpark\b",
    ],
    "DevOps / SRE": [
        r"\bJenkins\b", r"\bGitLab(?:\s+CI)?\b", r"\bGitHub\s+Actions\b",
        r"\bCircleCI\b", r"\bPrometheus\b", r"\bGrafana\b", r"\bDatadog\b",
        r"\bPagerDuty\b", r"\bSplunk\b",
    ],
    "Enterprise tech": [
        r"\bSAP\b", r"\bSalesforce\b", r"\bServiceNow\b", r"\bWorkday\b",
        r"\bMicrosoft\s+365\b", r"\bSharePoint\b", r"\bGenesys\b",
        r"\bDynamics\s*365\b",
    ],
}

LANGUAGES = {
    "English": r"\bEnglish\b",
    "German": r"\b(?:German|Deutsch|Deutschkenntnisse)\b",
    "French": r"\bFrench\b|\bFranzösisch\b",
    "Spanish": r"\bSpanish\b|\bSpanisch\b|\b(?:español|espanol)\b",
    "Italian": r"\bItalian\b|\bItaliano\b",
    "Polish": r"\bPolish\b|\bPolski\b",
    "Mandarin": r"\bMandarin\b|\bChinese\b",
}

YEARS_RX = re.compile(r"(\d+)\s*\+?\s*(?:to\s*\d+\s*)?years?(?:\s+of\s+(?:experience|exp|professional))?", re.I)
DEGREE_RX = re.compile(r"\b(Bachelor'?s?|Master'?s?|PhD|Ph\.D\.|BSc|MSc|MBA|degree|Diplom|Hochschulabschluss)\b", re.I)
SALARY_RX = re.compile(r"(?:€|EUR|USD|\$|£|GBP)\s*[\d.,]+(?:\s*[-–]\s*[\d.,]+)?", re.I)


def render_text(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or ""))).strip()


def extract_section_headers(html: str) -> list[str]:
    if not html:
        return []
    raw = re.findall(r"<(?:h[1-6]|strong|b)[^>]*>(.*?)</(?:h[1-6]|strong|b)>", html, re.I | re.S)
    headers = [render_text(h) for h in raw]
    return [h for h in headers if 3 < len(h) < 80]


def count_matches(text: str, patterns: list[str]) -> Counter:
    c: Counter = Counter()
    for p in patterns:
        m = re.findall(p, text, re.I)
        if m:
            label = re.sub(r"\\[bswSWBd.+*?()|^$\[\]{}]", "", p).replace("\\", "").strip()
            label = re.sub(r"[\s]+", " ", label).strip(" .")
            c[label] = len(m)
    return c


def main() -> None:
    perjobs = []
    for f in sorted(PERJOB.glob("*.json")):
        j = json.loads(f.read_text())
        text = render_text(j.get("description") or "")
        if len(text) > 100:
            j["_text"] = text
            j["_html"] = j.get("description") or ""
            perjobs.append(j)

    L: list[str] = ["# Description analysis (50 real descriptions)", ""]
    L.append(f"- Descriptions analyzed: **{len(perjobs)}**")
    lengths = [len(j["_text"]) for j in perjobs]
    lengths.sort()
    L.append(f"- Length: min={lengths[0]}, median={lengths[len(lengths)//2]}, max={lengths[-1]}, total={sum(lengths):,} chars")
    L.append("")

    # ---- 1. Section headers
    L.append("## 1. Section structure")
    headers = Counter()
    for j in perjobs:
        for h in extract_section_headers(j["_html"]):
            headers[h.lower()] += 1
    L.append(f"- **{sum(1 for j in perjobs if extract_section_headers(j['_html']))}/{len(perjobs)}** descriptions have at least one detected header (h1-h6/strong/b)")
    L.append("")
    L.append("Most common headers (top 20):")
    L.append("| Header | Count |")
    L.append("|---|---|")
    for h, n in headers.most_common(20):
        L.append(f"| {h} | {n} |")
    L.append("")

    # ---- 2. Tech stack signal
    L.append("## 2. Tech stack signal strength")
    per_job_total = []
    per_category_jobs: dict[str, set[int]] = {cat: set() for cat in TECH}
    keyword_count: Counter = Counter()
    keyword_jobs: dict[str, set[int]] = {}
    for idx, j in enumerate(perjobs):
        total = 0
        for cat, patterns in TECH.items():
            cnt = count_matches(j["_text"], patterns)
            total += sum(cnt.values())
            if cnt:
                per_category_jobs[cat].add(idx)
            for kw, n in cnt.items():
                keyword_count[kw] += n
                keyword_jobs.setdefault(kw, set()).add(idx)
        per_job_total.append(total)

    n_with_any_tech = sum(1 for t in per_job_total if t > 0)
    L.append(f"- **{n_with_any_tech}/{len(perjobs)}** descriptions mention at least one tech keyword")
    L.append(f"- Tech mentions per description: min={min(per_job_total)}, "
             f"median={sorted(per_job_total)[len(per_job_total)//2]}, max={max(per_job_total)}, "
             f"mean={sum(per_job_total)//max(1,len(per_job_total))}")
    L.append("")
    L.append("### By category — how many of the 50 jobs mention something in this category")
    L.append("| Category | Jobs |")
    L.append("|---|---|")
    for cat, jobs_idx in per_category_jobs.items():
        L.append(f"| {cat} | {len(jobs_idx)} |")
    L.append("")
    L.append("### Top keywords (by total mentions)")
    L.append("| Keyword | Mentions | Jobs containing |")
    L.append("|---|---|---|")
    for kw, n in keyword_count.most_common(25):
        L.append(f"| `{kw}` | {n} | {len(keyword_jobs.get(kw, set()))} |")
    L.append("")

    # ---- 3. Other signals
    L.append("## 3. Other extractable signals")
    yrs = []
    for j in perjobs:
        for m in YEARS_RX.findall(j["_text"]):
            try:
                yrs.append(int(m))
            except ValueError:
                pass
    n_with_years = sum(1 for j in perjobs if YEARS_RX.search(j["_text"]))
    L.append(f"- **Years of experience**: mentioned in **{n_with_years}/{len(perjobs)}** descriptions; "
             f"distribution of numbers: {Counter(yrs).most_common(8)}")
    n_with_degree = sum(1 for j in perjobs if DEGREE_RX.search(j["_text"]))
    L.append(f"- **Degree/education**: mentioned in **{n_with_degree}/{len(perjobs)}** descriptions")
    n_with_salary = sum(1 for j in perjobs if SALARY_RX.search(j["_text"]))
    L.append(f"- **Salary numbers (€/$/etc)**: mentioned in **{n_with_salary}/{len(perjobs)}** descriptions")
    L.append("")
    L.append("### Language requirements")
    L.append("| Language | Jobs |")
    L.append("|---|---|")
    for name, rx in LANGUAGES.items():
        n = sum(1 for j in perjobs if re.search(rx, j["_text"]))
        L.append(f"| {name} | {n} |")
    L.append("")

    # ---- 4. Tech-rich vs tech-poor
    L.append("## 4. Per-job: tech-richest vs tech-poorest")
    ranked = sorted(zip(per_job_total, perjobs), key=lambda t: t[0], reverse=True)
    L.append("### Top 8 most tech-mentioning")
    L.append("| Tech mentions | Title | Company |")
    L.append("|---|---|---|")
    for total, j in ranked[:8]:
        L.append(f"| {total} | `{j['title'][:60]}` | {j['organization']['name']} |")
    L.append("")
    L.append("### Bottom 8 (least tech)")
    L.append("| Tech mentions | Title | Company |")
    L.append("|---|---|---|")
    for total, j in ranked[-8:]:
        L.append(f"| {total} | `{j['title'][:60]}` | {j['organization']['name']} |")
    L.append("")

    # ---- 5. Tech-by-org
    L.append("### Tech mentions by org (avg per description)")
    by_org: dict[str, list[int]] = {}
    for total, j in zip(per_job_total, perjobs):
        by_org.setdefault(j["organization"]["name"], []).append(total)
    L.append("| Org | Jobs | Avg tech mentions | Median |")
    L.append("|---|---|---|---|")
    for org, lst in sorted(by_org.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
        avg = sum(lst) / len(lst)
        med = sorted(lst)[len(lst)//2]
        L.append(f"| {org} | {len(lst)} | {avg:.1f} | {med} |")
    L.append("")

    # ---- 6. Sample excerpts
    L.append("## 5. Sample excerpts (3 tech-rich, 3 tech-poor)")
    for total, j in ranked[:3]:
        excerpt = j["_text"][:500]
        L.append(f"\n#### `{j['title']}` @ {j['organization']['name']} ({total} tech keywords, {len(j['_text'])} chars)")
        L.append(f"> {excerpt}...")
    L.append("")
    for total, j in ranked[-3:]:
        excerpt = j["_text"][:500]
        L.append(f"\n#### `{j['title']}` @ {j['organization']['name']} ({total} tech keywords, {len(j['_text'])} chars)")
        L.append(f"> {excerpt}...")
    L.append("")

    REPORT.write_text("\n".join(L) + "\n")
    print(f"Report written: {REPORT}")
    print(f"Analyzed {len(perjobs)} descriptions, ~{sum(lengths):,} total chars.")


if __name__ == "__main__":
    main()
