"""Phase 3a step 2 — embedding-model bake-off.

Compares two multilingual sentence-embedding models on a stratified 500-title
sample of stripped Tier-4 listings, to inform the model choice before embedding
the full 22.5k corpus:

  Model A: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
           (~470 MB, 384-dim, fast on CPU).
  Model B: BAAI/bge-m3
           (~2.3 GB, 1024-dim, SOTA multilingual at the cost of speed).

For each model we:
  1. Embed the sample (timed).
  2. Run k=20 k-means (deterministic seed).
  3. Compute silhouette score on the embeddings.

Then we cross-compare:
  - ARI (Adjusted Rand Index) between the two clusterings: how much do the
    models agree on what belongs together?
  - Side-by-side per-cluster sample-of-7 titles for eyeball judgment.

Run from pipeline/, with venv active:
    python role_phase3_bakeoff.py

Outputs:
  pipeline/data/role_phase3/bakeoff/sample.jsonl              (gitignored)
  pipeline/data/role_phase3/bakeoff/embeddings_<model>.npy    (gitignored)
  pipeline/data/role_phase3/bakeoff/labels_<model>.npy        (gitignored)
  docs/investigation/role_phase3_bakeoff.md
"""
from __future__ import annotations

import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

ROOT = Path(__file__).parent.parent
TITLES_JSONL = Path(__file__).parent / "data" / "role_phase3" / "per_record_titles.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
OUT_DIR = Path(__file__).parent / "data" / "role_phase3" / "bakeoff"
SAMPLE_OUT = OUT_DIR / "sample.jsonl"
REPORT = ROOT / "docs" / "investigation" / "role_phase3_bakeoff.md"

# Bake-off parameters — fixed seeds for reproducibility.
SEED = 20260430
SAMPLE_SIZE = 500
K = 20
SAMPLE_PER_CLUSTER = 7

# Stratification quotas: align rough corpus shares (top 6 languages = ~95%).
LANG_QUOTAS = {
    "de": 250,
    "en": 140,
    "fr": 40,
    "es": 25,
    "nl": 25,
    "it": 20,
}

MODELS = [
    ("MiniLM",  "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"),
    ("bge-m3",  "BAAI/bge-m3"),
]


def _load_titles() -> dict[int, dict]:
    """Map id -> {title, stripped_title, seniority}."""
    out = {}
    with TITLES_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = r
    return out


def _load_langs() -> dict[int, str]:
    """Map id -> primary_lang from Phase 1 output."""
    out = {}
    with LANG_JSONL.open() as f:
        for line in f:
            r = json.loads(line)
            if r.get("primary_lang"):
                out[r["id"]] = r["primary_lang"]
    return out


def _stratified_sample(titles: dict[int, dict], langs: dict[int, str]) -> list[dict]:
    """Pull SAMPLE_SIZE rows stratified by primary language.

    Skips records with no detected language and records whose stripped title
    has zero alphanumeric tokens.
    """
    rng = random.Random(SEED)
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for jid, lang in langs.items():
        row = titles.get(jid)
        if not row or not row["stripped_title"].strip() or row["stripped_to_empty"]:
            continue
        by_lang[lang].append(row)

    chosen: list[dict] = []
    quotas_left = SAMPLE_SIZE
    # Top languages first.
    for lang, quota in LANG_QUOTAS.items():
        pool = by_lang.get(lang, [])
        take = min(quota, len(pool))
        chosen.extend(rng.sample(pool, take))
        quotas_left -= take

    # Long tail: remaining slots, sampled across all OTHER languages
    # proportionally to their corpus share.
    if quotas_left > 0:
        other_pool = []
        for lang, rows in by_lang.items():
            if lang in LANG_QUOTAS:
                continue
            other_pool.extend(rows)
        rng.shuffle(other_pool)
        chosen.extend(other_pool[:quotas_left])

    rng.shuffle(chosen)
    return chosen[:SAMPLE_SIZE]


def _pick_device() -> str:
    """Apple-Silicon-friendly device selection."""
    try:
        import torch
        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def _embed(model_id: str, texts: list[str], device: str) -> tuple[np.ndarray, float]:
    """Load model, embed texts, return (embeddings, wall_seconds)."""
    from sentence_transformers import SentenceTransformer

    print(f"  loading {model_id} on {device} …")
    t0 = time.perf_counter()
    model = SentenceTransformer(model_id, device=device)
    t_load = time.perf_counter() - t0

    print(f"  loaded in {t_load:.1f}s; embedding {len(texts)} titles …")
    t1 = time.perf_counter()
    emb = model.encode(
        texts,
        batch_size=32,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    t_embed = time.perf_counter() - t1
    print(f"  embedded in {t_embed:.1f}s ({len(texts)/t_embed:.1f}/s)")
    return emb, t_load + t_embed


def _cluster(emb: np.ndarray) -> tuple[np.ndarray, float]:
    """K-means at K. Returns (labels, silhouette)."""
    km = KMeans(n_clusters=K, random_state=SEED, n_init=10)
    labels = km.fit_predict(emb)
    sil = float(silhouette_score(emb, labels, metric="cosine", random_state=SEED))
    return labels, sil


def _cluster_compositions(
    sample: list[dict], labels: np.ndarray, rng_seed: int
) -> list[dict]:
    """Build per-cluster summary: size + sample-of-N stripped titles."""
    rng = random.Random(rng_seed)
    by_cluster: dict[int, list[dict]] = defaultdict(list)
    for row, lbl in zip(sample, labels):
        by_cluster[int(lbl)].append(row)

    summary = []
    for cid in range(K):
        members = by_cluster.get(cid, [])
        sample_titles = [m["stripped_title"] for m in members]
        if len(sample_titles) > SAMPLE_PER_CLUSTER:
            sample_titles = rng.sample(sample_titles, SAMPLE_PER_CLUSTER)
        summary.append({
            "cluster_id": cid,
            "size": len(members),
            "sample_titles": sample_titles,
        })
    summary.sort(key=lambda c: -c["size"])
    return summary


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)

    print("Loading inputs …")
    titles = _load_titles()
    langs = _load_langs()
    print(f"  {len(titles):,} titles, {len(langs):,} language records")

    print("Building stratified sample …")
    sample = _stratified_sample(titles, langs)
    lang_dist = Counter(langs.get(r["id"], "?") for r in sample)
    print(f"  sampled {len(sample)} titles; lang mix: {dict(lang_dist.most_common())}")

    with SAMPLE_OUT.open("w") as f:
        for r in sample:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    texts = [r["stripped_title"] for r in sample]
    device = _pick_device()
    print(f"Device: {device}")

    results: dict[str, dict] = {}
    for label, model_id in MODELS:
        print(f"\n=== {label} ({model_id}) ===")
        emb, wall = _embed(model_id, texts, device)
        np.save(OUT_DIR / f"embeddings_{label}.npy", emb)
        print(f"  clustering at k={K} …")
        cluster_labels, sil = _cluster(emb)
        np.save(OUT_DIR / f"labels_{label}.npy", cluster_labels)
        print(f"  silhouette = {sil:.4f}")
        comp = _cluster_compositions(sample, cluster_labels, rng_seed=SEED)
        results[label] = {
            "model_id": model_id,
            "wall_seconds": wall,
            "embedding_dim": int(emb.shape[1]),
            "silhouette": sil,
            "labels": cluster_labels,
            "compositions": comp,
        }

    # Cross-model agreement
    labels_a = results[MODELS[0][0]]["labels"]
    labels_b = results[MODELS[1][0]]["labels"]
    ari = float(adjusted_rand_score(labels_a, labels_b))
    print(f"\nARI(MiniLM, bge-m3) = {ari:.4f}")

    # Side-by-side: for each MiniLM cluster, what's the bge-m3 distribution?
    co = defaultdict(Counter)
    for a, b in zip(labels_a, labels_b):
        co[int(a)][int(b)] += 1

    # Build the report
    lines: list[str] = []
    lines.append("# Phase 3a step 2 — embedding-model bake-off\n")
    lines.append(
        "Auto-generated by `pipeline/role_phase3_bakeoff.py`. Compares "
        f"`paraphrase-multilingual-MiniLM-L12-v2` and `BAAI/bge-m3` on a "
        f"{SAMPLE_SIZE}-title stratified sample of stripped Tier-4 listings, "
        "with k-means at k="
        f"{K}.\n"
    )

    lines.append("## Sample composition\n")
    lines.append(f"- Total: **{len(sample)}** stripped titles.")
    lines.append(f"- Random seed: {SEED} (reproducible).")
    lines.append(f"- Language mix:")
    for lang, cnt in lang_dist.most_common():
        lines.append(f"  - `{lang}`: {cnt}")
    lines.append("")

    lines.append("## Headline metrics\n")
    lines.append("| Model | Embed dim | Wall-time (load+embed) | Silhouette (cosine) |")
    lines.append("|---|---:|---:|---:|")
    for label, _ in MODELS:
        r = results[label]
        lines.append(
            f"| {label} | {r['embedding_dim']} | {r['wall_seconds']:.1f}s | "
            f"{r['silhouette']:.4f} |"
        )
    lines.append("")
    lines.append(
        f"**ARI between the two clusterings: {ari:.4f}** — 0 means random "
        "agreement, 1 means identical partitions. Higher = the two models "
        "are reaching the same conclusions about what belongs together; "
        "lower = they disagree, in which case the side-by-side cluster tables "
        "below tell us *how*.\n"
    )

    lines.append("## Per-model cluster compositions\n")
    lines.append(
        "Clusters sorted by size. Each cell shows up to "
        f"{SAMPLE_PER_CLUSTER} random stripped titles from the cluster.\n"
    )

    for label, _ in MODELS:
        r = results[label]
        lines.append(f"### {label}\n")
        lines.append(f"| # | Size | Sample stripped titles |")
        lines.append("|---:|---:|---|")
        for c in r["compositions"]:
            sample_str = "<br>".join(
                t.replace("|", "\\|") for t in c["sample_titles"]
            ) or "_(empty)_"
            lines.append(f"| {c['cluster_id']} | {c['size']} | {sample_str} |")
        lines.append("")

    lines.append("## Cross-model overlap (top MiniLM cluster → bge-m3 distribution)\n")
    lines.append(
        "For each of the top-10 MiniLM clusters, where do its members land in "
        "the bge-m3 partition? Tight clustering (members concentrated in 1–2 "
        "bge-m3 clusters) means bge-m3 agrees; broad spread means they "
        "disagree on the granularity of that group.\n"
    )
    lines.append("| MiniLM cluster | Size | Top bge-m3 destinations (cluster:count) |")
    lines.append("|---:|---:|---|")
    sorted_minilm = sorted(co.items(), key=lambda kv: -sum(kv[1].values()))[:10]
    for mlm_cid, dest in sorted_minilm:
        size = sum(dest.values())
        top_dest = ", ".join(f"{cid}:{cnt}" for cid, cnt in dest.most_common(5))
        lines.append(f"| {mlm_cid} | {size} | {top_dest} |")
    lines.append("")

    lines.append("## Decision template\n")
    lines.append(
        "Skim the per-model cluster tables. Ask of each model:\n"
        "- Do the largest clusters look like *coherent functions* "
        "(Backend Engineering / Sales / Logistics) or are they polyglot "
        "messes?\n"
        "- Where the two models disagree (bottom of cross-overlap), is one "
        "noticeably more sensible than the other?\n"
        "- Is bge-m3's quality lift enough to justify ~5× the wall-time?\n"
        "\n"
        "Default: pick MiniLM unless bge-m3 is clearly better. The full-corpus "
        "embed will be ~46× this sample size, so wall-time matters at scale.\n"
    )

    REPORT.write_text("\n".join(lines))
    print(f"\nWrote {REPORT.relative_to(ROOT)}.")


if __name__ == "__main__":
    main()
