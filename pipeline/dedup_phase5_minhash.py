"""Phase 5 increment 4 — MinHash near-duplicate detection on the S1 residue.

Strategy 1 (exact hash on stripped text) caught the byte-after-strip duplicates
(7,382 records in 1,389 within-org clusters). Strategy 2 (MinHash + LSH) runs
on the residue — records NOT in any S1 cluster — to find pairs whose
normalized text is *similar* but not identical, e.g., the same template with
one HR rep adding a sentence or rephrasing a bullet.

Pipeline:
  1. Build the residue set: hashable records not in any S1 cluster.
  2. Re-render + light-strip each residue description (URLs/dates/salary/
     numbers/lowercase; intentionally NO city stripping — MinHash handles
     small variation, and the location regex is the slow part).
  3. Tokenize into word-shingle 5-grams.
  4. Compute MinHash signature (num_perm=128) per record.
  5. Insert into MinHashLSH at threshold=0.85.
  6. For each record, query LSH for candidate matches (within-org only).
  7. For each candidate pair, compute exact Jaccard on shingle sets;
     keep pairs >=0.85, >=0.90, >=0.95 separately.
  8. Build clusters via union-find at each threshold.

Run from pipeline/ or repo root. Requires the venv (see pipeline/README.md):
    pipeline/venv/bin/python3 pipeline/dedup_phase5_minhash.py

Outputs:
  - pipeline/data/phase5/clusters_s2_t085.jsonl  (Jaccard >= 0.85)
  - pipeline/data/phase5/clusters_s2_t090.jsonl  (Jaccard >= 0.90)
  - pipeline/data/phase5/clusters_s2_t095.jsonl  (Jaccard >= 0.95)
  - docs/investigation/phase5_strategy2_minhash.md  (auto-generated report)
"""
from __future__ import annotations

import html
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from datasketch import MinHash, MinHashLSH

ROOT = Path(__file__).parent.parent
PERJOB = ROOT / "research" / "filtered_crawl" / "per_job"
DEDUP_JSONL = Path(__file__).parent / "data" / "phase5" / "per_record_dedup.jsonl"
CLUSTERS_S1_JSONL = Path(__file__).parent / "data" / "phase5" / "clusters_s1.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "phase5"
REPORT = ROOT / "docs" / "investigation" / "phase5_strategy2_minhash.md"

NUM_PERM = 128
LSH_THRESHOLD = 0.80  # broad recall — exact verification follows
SHINGLE_K = 5         # word 5-grams
THRESHOLDS = (0.85, 0.90, 0.95)

# Lighter strip pipeline than Strategy 1 — no city dictionary, since MinHash
# tolerates location variation in word-5-grams.
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
DATE_RE = re.compile(
    r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b|\b(?:19|20)\d{2}\b",
    re.IGNORECASE,
)
SALARY_RE = re.compile(
    r"(?:€|EUR|GBP|£|USD|\$|CHF|PLN|CZK|HUF|RON|SEK|NOK|DKK|BGN)\s?\d[\d\s.,]*"
    r"|\d[\d\s.,]*\s?(?:€|EUR|GBP|£|USD|\$|CHF|PLN|CZK|HUF|RON|SEK|NOK|DKK|BGN)\b",
    re.IGNORECASE,
)
NUMERIC_RE = re.compile(r"\b\d[\d.,]*\b")


def render(html_str: str) -> str:
    if not html_str:
        return ""
    txt = re.sub(r"<br\s*/?>", "\n", html_str)
    txt = re.sub(r"</p>", "\n\n", txt)
    txt = re.sub(r"</li>", "\n", txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def light_normalize(text: str) -> str:
    t = URL_RE.sub(" ", text)
    t = DATE_RE.sub(" ", t)
    t = SALARY_RE.sub(" ", t)
    t = NUMERIC_RE.sub(" ", t)
    t = t.lower()
    t = re.sub(r"[^a-z0-9äöüßéèêàâçñõ\s]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def shingles(text: str, k: int = SHINGLE_K) -> set[str]:
    tokens = text.split()
    if len(tokens) < k:
        return set()
    return {" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def build_minhash(shingle_set: set[str], num_perm: int = NUM_PERM) -> MinHash:
    m = MinHash(num_perm=num_perm)
    for s in shingle_set:
        m.update(s.encode("utf-8"))
    return m


class UnionFind:
    def __init__(self, items):
        self.parent = {i: i for i in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb

    def groups(self) -> dict[int, list]:
        out: dict = defaultdict(list)
        for i in self.parent:
            out[self.find(i)].append(i)
        return out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading S1 cluster membership...")
    in_s1: set[int] = set()
    with CLUSTERS_S1_JSONL.open() as f:
        for line in f:
            c = json.loads(line)
            in_s1.update(c["member_ids"])
    print(f"  {len(in_s1):,} records are in some S1 cluster")

    print("Loading per_record_dedup metadata...")
    rows: list[dict] = []
    with DEDUP_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("skipped_reason"):
                continue
            if not r.get("hash_normalized"):
                continue
            if r["id"] in in_s1:
                continue
            rows.append(r)
    print(f"  residue size: {len(rows):,} records (hashable AND not in S1)")

    print("Loading lang_phase1 metadata for org lookup...")
    lang_meta: dict[int, dict] = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            lang_meta[r["id"]] = r

    print("Computing shingles + MinHash signatures...")
    t0 = time.perf_counter()
    minhashes: dict[int, MinHash] = {}
    shingle_sets: dict[int, set[str]] = {}
    org_by_id: dict[int, str] = {}
    title_by_id: dict[int, str] = {}
    n_too_short = 0
    n_io_error = 0

    PROGRESS_EVERY = 1000
    for idx, r in enumerate(rows):
        jid = r["id"]
        org_by_id[jid] = r.get("org") or "(unknown_org)"
        title_by_id[jid] = r.get("title") or ""

        path = PERJOB / f"{jid}.json"
        try:
            rec = json.loads(path.read_text())
        except Exception:
            n_io_error += 1
            continue

        text = render(rec.get("description") or "")
        normalized = light_normalize(text)
        ss = shingles(normalized)
        if len(ss) < 5:
            n_too_short += 1
            continue
        m = build_minhash(ss)
        minhashes[jid] = m
        shingle_sets[jid] = ss

        if (idx + 1) % PROGRESS_EVERY == 0:
            elapsed = time.perf_counter() - t0
            print(f"  ... {idx+1:,}/{len(rows):,} ({(idx+1)/elapsed:.0f} rec/s)")

    print(f"  {len(minhashes):,} signatures built; "
          f"{n_too_short:,} too short; {n_io_error:,} io_error")

    print(f"Building MinHashLSH (threshold={LSH_THRESHOLD}, num_perm={NUM_PERM})...")
    lsh = MinHashLSH(threshold=LSH_THRESHOLD, num_perm=NUM_PERM)
    for jid, m in minhashes.items():
        lsh.insert(str(jid), m)

    print("Querying LSH for candidate pairs...")
    candidate_pairs: set[tuple[int, int]] = set()
    for jid, m in minhashes.items():
        for cand_id_str in lsh.query(m):
            cand_id = int(cand_id_str)
            if cand_id == jid:
                continue
            # within-org filter
            if org_by_id.get(jid) != org_by_id.get(cand_id):
                continue
            pair = (min(jid, cand_id), max(jid, cand_id))
            candidate_pairs.add(pair)
    print(f"  {len(candidate_pairs):,} candidate pairs (within-org)")

    print("Verifying candidates with exact Jaccard...")
    pairs_by_threshold: dict[float, list[tuple[int, int, float]]] = {t: [] for t in THRESHOLDS}
    for a, b in candidate_pairs:
        sa, sb = shingle_sets.get(a), shingle_sets.get(b)
        if sa is None or sb is None:
            continue
        if not sa or not sb:
            continue
        inter = len(sa & sb)
        union = len(sa | sb)
        if union == 0:
            continue
        jac = inter / union
        for t in THRESHOLDS:
            if jac >= t:
                pairs_by_threshold[t].append((a, b, jac))
    for t in THRESHOLDS:
        print(f"  threshold {t}: {len(pairs_by_threshold[t]):,} verified pairs")

    elapsed = time.perf_counter() - t0
    print(f"Total: {elapsed:.0f}s")

    # Cluster pairs at each threshold
    cluster_stats: dict[float, dict] = {}
    for t in THRESHOLDS:
        ids_in_pairs = set()
        for a, b, _ in pairs_by_threshold[t]:
            ids_in_pairs.add(a)
            ids_in_pairs.add(b)
        uf = UnionFind(ids_in_pairs)
        for a, b, _ in pairs_by_threshold[t]:
            uf.union(a, b)
        groups = uf.groups()
        clusters = [members for members in groups.values() if len(members) >= 2]
        clusters.sort(key=lambda c: -len(c))
        cluster_stats[t] = {
            "n_clusters": len(clusters),
            "n_records": sum(len(c) for c in clusters),
            "largest": len(clusters[0]) if clusters else 0,
            "size_dist": Counter(len(c) for c in clusters),
            "top10": clusters[:10],
        }
        # Write cluster jsonl
        out_path = OUT_DIR / f"clusters_s2_t{int(t*100):03d}.jsonl"
        with out_path.open("w") as fout:
            for ci, members in enumerate(clusters):
                row = {
                    "cluster_id": f"s2_t{int(t*100):03d}_{ci:06d}",
                    "size": len(members),
                    "org": org_by_id.get(members[0], "(unknown_org)"),
                    "member_ids": members,
                    "sample_title": title_by_id.get(members[0], ""),
                    "threshold": t,
                }
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"  wrote {out_path}")

    # ---- Report ----
    lines: list[str] = []
    lines.append("# Phase 5 increment 4 — Strategy 2 MinHash near-duplicate detection")
    lines.append("")
    lines.append("Auto-generated by `pipeline/dedup_phase5_minhash.py`. Runs MinHash + LSH")
    lines.append("on the **residue** of records not caught by Strategy 1 (exact-hash).")
    lines.append("")
    lines.append("## Setup")
    lines.append("")
    lines.append(f"- num_perm: **{NUM_PERM}**")
    lines.append(f"- shingle: word **{SHINGLE_K}-grams** of light-normalized text")
    lines.append(f"- LSH recall threshold: **{LSH_THRESHOLD}** (then exact Jaccard verification)")
    lines.append(f"- Verified-pair thresholds: **{', '.join(str(t) for t in THRESHOLDS)}**")
    lines.append("- Within-org filter applied at LSH-query step.")
    lines.append("")
    lines.append("## Residue & signatures")
    lines.append("")
    lines.append(f"- Residue records (hashable, not in any S1 cluster): **{len(rows):,}**")
    lines.append(f"- Signatures built: **{len(minhashes):,}**")
    lines.append(f"- Skipped (text too short for {SHINGLE_K}-gram shingling): {n_too_short:,}")
    lines.append(f"- I/O errors: {n_io_error:,}")
    lines.append(f"- Wall-clock: {elapsed:.0f}s")
    lines.append("")
    lines.append("## Candidate-pair funnel")
    lines.append("")
    lines.append(f"- LSH candidate pairs (within-org): **{len(candidate_pairs):,}**")
    lines.append("")
    lines.append("| Jaccard threshold | Verified pairs | Records in clusters | Clusters | Largest |")
    lines.append("| ---: | ---: | ---: | ---: | ---: |")
    for t in THRESHOLDS:
        s = cluster_stats[t]
        lines.append(f"| ≥ {t} | {len(pairs_by_threshold[t]):,} | {s['n_records']:,} | {s['n_clusters']:,} | {s['largest']:,} |")
    lines.append("")
    lines.append("Reading: at higher thresholds we keep only the most-similar pairs (less recall,")
    lines.append("more precision). The 0.85 column is the inclusive 'near-duplicate' count;")
    lines.append("0.95 is essentially 'identical with at most a sentence or two of variation'.")
    lines.append("")

    for t in THRESHOLDS:
        s = cluster_stats[t]
        lines.append(f"## Cluster size distribution (threshold ≥ {t})")
        lines.append("")
        lines.append("| Cluster size | # clusters | # records |")
        lines.append("| ---: | ---: | ---: |")
        for size in sorted(s["size_dist"]):
            n = s["size_dist"][size]
            lines.append(f"| {size} | {n:,} | {size*n:,} |")
        lines.append("")
        if s["top10"]:
            lines.append(f"### Top 10 largest clusters (threshold ≥ {t})")
            lines.append("")
            lines.append("| Rank | Size | Org | Sample title |")
            lines.append("| ---: | ---: | --- | --- |")
            for rank, members in enumerate(s["top10"], 1):
                org = org_by_id.get(members[0], "(unknown_org)")
                title = (title_by_id.get(members[0], "") or "")[:80].replace("|", "\\|")
                lines.append(f"| {rank} | {len(members):,} | {org[:40]} | {title} |")
            lines.append("")

    lines.append("## Threshold pick recommendation")
    lines.append("")
    lines.append("Spot-check by hand at each threshold. Per design-principles §13 (empirical")
    lines.append("calibration), the threshold pick is a hand-validated decision, not a heuristic.")
    lines.append("Suggested workflow:")
    lines.append("- If the 0.85 clusters contain visible false positives (different jobs)")
    lines.append("  → step up to 0.90.")
    lines.append("- If the 0.95 clusters miss visible near-duplicates that 0.90 catches without")
    lines.append("  introducing FPs → settle at 0.90.")
    lines.append("- Default: 0.90 unless evidence pushes either way.")
    lines.append("")
    lines.append("## Next step")
    lines.append("")
    lines.append("Increment 5: at the picked threshold, merge S1 + S2 clusters and compute the")
    lines.append("final per-record `dedup_canonical_id` (canonical = lowest-ID member of each")
    lines.append("cluster; singletons get `null`).")
    lines.append("")
    REPORT.write_text("\n".join(lines))
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
