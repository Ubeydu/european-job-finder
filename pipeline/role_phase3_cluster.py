"""Phase 3a step 4 — clustering on the full-corpus title embeddings.

Reads the cached bge-m3 embeddings from `role_phase3_embed.py` and runs:

  - k-means at k ∈ {20, 50, 100}
  - HDBSCAN at min_cluster_size=30 (density-based; reports its own cluster count
    plus a noise bucket of titles that don't cluster densely anywhere).

Generates a hand-inspection report with the **top 30 clusters per algorithm/k**
showing 10 sample titles each, plus a per-cluster language-mix breakdown so
language-based artifacts surface as part of the eyeball check.

Run from pipeline/, with venv active:
    python role_phase3_cluster.py

Outputs:
  pipeline/data/role_phase3/labels_kmeans_k{20,50,100}.npy   (gitignored)
  pipeline/data/role_phase3/labels_hdbscan.npy               (gitignored)
  docs/investigation/role_phase3_cluster.md                  (the hand-inspection report)
"""
from __future__ import annotations

import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.metrics import silhouette_score

ROOT = Path(__file__).parent.parent
DATA_DIR = Path(__file__).parent / "data" / "role_phase3"
EMB_NPY = DATA_DIR / "embeddings.npy"
INDEX_JSONL = DATA_DIR / "index.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
REPORT = ROOT / "docs" / "investigation" / "role_phase3_cluster.md"

SEED = 20260430
K_VALUES = [20, 50, 100]
HDBSCAN_MIN_CLUSTER_SIZE = 30
TOP_CLUSTERS = 30
SAMPLE_PER_CLUSTER = 10
SILHOUETTE_SAMPLE = 5000  # silhouette on full 23k is slow; sample for speed


def _load_index() -> list[dict]:
    rows = []
    with INDEX_JSONL.open() as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def _load_langs() -> dict[int, str]:
    out = {}
    if not LANG_JSONL.exists():
        return out
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("primary_lang"):
                out[r["id"]] = r["primary_lang"]
    return out


def _silhouette_sample(emb: np.ndarray, labels: np.ndarray, n: int = SILHOUETTE_SAMPLE) -> float:
    rng = np.random.default_rng(SEED)
    if len(emb) <= n:
        idx = np.arange(len(emb))
    else:
        idx = rng.choice(len(emb), size=n, replace=False)
    sub_labels = labels[idx]
    # silhouette undefined if only one label in sample
    if len(set(sub_labels)) < 2:
        return float("nan")
    return float(silhouette_score(emb[idx], sub_labels, metric="cosine", random_state=SEED))


def _composition(
    rows: list[dict],
    labels: np.ndarray,
    langs: dict[int, str],
    top_n: int,
    sample_per: int,
    rng_seed: int,
) -> list[dict]:
    """Build per-cluster summary, sorted by size descending. Skips noise (-1)."""
    rng = random.Random(rng_seed)
    by_cluster: dict[int, list[dict]] = defaultdict(list)
    for row, lbl in zip(rows, labels):
        by_cluster[int(lbl)].append(row)

    summary = []
    for cid, members in by_cluster.items():
        if cid == -1:
            continue
        sample_titles = [m["stripped_title"] for m in members]
        if len(sample_titles) > sample_per:
            sample_titles = rng.sample(sample_titles, sample_per)
        # Language mix
        lang_counts = Counter(langs.get(m["id"], "?") for m in members)
        top_langs = ", ".join(f"{lang}:{cnt}" for lang, cnt in lang_counts.most_common(3))
        summary.append({
            "cluster_id": cid,
            "size": len(members),
            "sample_titles": sample_titles,
            "top_langs": top_langs,
        })
    summary.sort(key=lambda c: -c["size"])
    return summary[:top_n]


def main() -> None:
    print("Loading inputs …")
    rows = _load_index()
    emb = np.load(EMB_NPY)
    langs = _load_langs()
    print(f"  {len(rows):,} titles, {emb.shape} embeddings, {len(langs):,} lang records")

    runs: dict[str, dict] = {}

    # K-means sweep
    for k in K_VALUES:
        label = f"kmeans_k{k}"
        print(f"\n--- {label} ---")
        t0 = time.perf_counter()
        km = KMeans(n_clusters=k, random_state=SEED, n_init=10)
        labels = km.fit_predict(emb)
        wall = time.perf_counter() - t0
        sil = _silhouette_sample(emb, labels)
        print(f"  fit in {wall:.1f}s; silhouette (n={SILHOUETTE_SAMPLE}) = {sil:.4f}")
        np.save(DATA_DIR / f"labels_{label}.npy", labels)
        comp = _composition(rows, labels, langs, TOP_CLUSTERS, SAMPLE_PER_CLUSTER, SEED)
        runs[label] = {
            "labels": labels,
            "wall": wall,
            "silhouette": sil,
            "n_clusters": k,
            "compositions": comp,
            "noise_count": 0,
        }

    # HDBSCAN
    print(f"\n--- hdbscan (min_cluster_size={HDBSCAN_MIN_CLUSTER_SIZE}) ---")
    t0 = time.perf_counter()
    hdb = HDBSCAN(
        min_cluster_size=HDBSCAN_MIN_CLUSTER_SIZE,
        metric="euclidean",  # bge-m3 is L2-normalized so euclidean ≈ cosine
        cluster_selection_method="eom",
        n_jobs=-1,
    )
    labels = hdb.fit_predict(emb)
    wall = time.perf_counter() - t0
    n_clusters = int(labels.max() + 1) if labels.max() >= 0 else 0
    n_noise = int((labels == -1).sum())
    print(f"  fit in {wall:.1f}s; {n_clusters} clusters, {n_noise:,} noise titles "
          f"({100*n_noise/len(labels):.1f}%)")
    sil = _silhouette_sample(
        emb[labels != -1], labels[labels != -1]
    ) if n_clusters >= 2 else float("nan")
    print(f"  silhouette (excluding noise, n={min(SILHOUETTE_SAMPLE, (labels!=-1).sum())}) = {sil:.4f}")
    np.save(DATA_DIR / "labels_hdbscan.npy", labels)
    comp = _composition(rows, labels, langs, TOP_CLUSTERS, SAMPLE_PER_CLUSTER, SEED)
    runs["hdbscan"] = {
        "labels": labels,
        "wall": wall,
        "silhouette": sil,
        "n_clusters": n_clusters,
        "compositions": comp,
        "noise_count": n_noise,
    }

    # Build the report
    lines: list[str] = []
    lines.append("# Phase 3a step 4 — full-corpus clustering for hand-inspection\n")
    lines.append(
        "Auto-generated by `pipeline/role_phase3_cluster.py`. Reads the "
        "23,653-title bge-m3 embeddings from `role_phase3_embed.py` and clusters "
        f"with k-means at k ∈ {{{', '.join(map(str, K_VALUES))}}} plus HDBSCAN "
        f"(`min_cluster_size={HDBSCAN_MIN_CLUSTER_SIZE}`).\n"
    )
    lines.append(
        "**Use of this report:** hand-inspect the top "
        f"{TOP_CLUSTERS} clusters per algorithm. Notes for each: does the "
        "cluster represent a coherent function? What's the right *name* for it? "
        "Are similar clusters split unnecessarily, or distinct functions "
        "merged? These notes feed Phase 3b — picking the ESCO seed groups and "
        "drafting the function-style sub-categories.\n"
    )
    lines.append("Decision checkpoint #2 sits here, per `analysis-plan.md`.\n")

    lines.append("## Run summary\n")
    lines.append(
        "| Algorithm | # clusters | Wall-time | Silhouette (sample) | Notes |"
    )
    lines.append("|---|---:|---:|---:|---|")
    for label, r in runs.items():
        if label == "hdbscan":
            note = f"{r['noise_count']:,} noise titles ({100*r['noise_count']/len(emb):.1f}%)"
        else:
            note = "all titles assigned"
        lines.append(
            f"| `{label}` | {r['n_clusters']} | {r['wall']:.1f}s | "
            f"{r['silhouette']:.4f} | {note} |"
        )
    lines.append("")
    lines.append(
        "*Silhouette computed on a 5,000-title sample for speed; absolute values "
        "are calibration-only and not directly comparable across algorithms.*\n"
    )

    # Per-algorithm cluster tables
    for label in ["kmeans_k20", "kmeans_k50", "kmeans_k100", "hdbscan"]:
        r = runs[label]
        title_for_label = {
            "kmeans_k20": "K-means at k=20",
            "kmeans_k50": "K-means at k=50",
            "kmeans_k100": "K-means at k=100",
            "hdbscan": f"HDBSCAN (min_cluster_size={HDBSCAN_MIN_CLUSTER_SIZE})",
        }[label]
        covered = sum(c["size"] for c in r["compositions"])
        lines.append(f"## {title_for_label}\n")
        lines.append(
            f"Top {len(r['compositions'])} of {r['n_clusters']} clusters; "
            f"covers {covered:,} / {len(rows):,} titles "
            f"({100*covered/len(rows):.1f}%).\n"
        )
        if label == "hdbscan":
            lines.append(
                f"Plus {r['noise_count']:,} noise titles "
                f"({100*r['noise_count']/len(rows):.1f}% of corpus) not assigned "
                "to any cluster.\n"
            )
        lines.append("| # | Size | Top langs | Sample stripped titles |")
        lines.append("|---:|---:|---|---|")
        for c in r["compositions"]:
            sample_str = "<br>".join(
                t.replace("|", "\\|") for t in c["sample_titles"]
            ) or "_(empty)_"
            lines.append(
                f"| {c['cluster_id']} | {c['size']:,} | {c['top_langs']} | {sample_str} |"
            )
        lines.append("")

    REPORT.write_text("\n".join(lines))
    print(f"\nWrote {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
