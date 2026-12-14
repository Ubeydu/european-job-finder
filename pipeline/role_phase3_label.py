"""Phase 3a step 4b — generate English labels for each cluster, regenerate report.

The cluster report from `role_phase3_cluster.py` shows sample titles in their
original languages. Since the corpus is 53% German + 8% French + 22 other
languages, the report is hard to hand-inspect for an English-only reader.

This script labels each top-30 cluster (per algorithm) by sending 7
representative titles to a local Ollama `llama3.1:8b` instance with a
prompt that requests a 3–7 word English function label. It also reorders
the displayed sample titles so English ones appear first.

Caches labels to `pipeline/data/role_phase3/cluster_labels_en.json` so
re-runs only label new/changed clusters.

Pre-requisite: Ollama serving at localhost:11434 with llama3.1:8b pulled.

Run from pipeline/, with venv active:
    python role_phase3_label.py

Outputs:
  pipeline/data/role_phase3/cluster_labels_en.json     (cache)
  docs/investigation/role_phase3_cluster.md            (overwritten with labels)
"""
from __future__ import annotations

import json
import random
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import urllib.request

ROOT = Path(__file__).parent.parent
DATA_DIR = Path(__file__).parent / "data" / "role_phase3"
INDEX_JSONL = DATA_DIR / "index.jsonl"
LANG_JSONL = Path(__file__).parent / "data" / "lang_phase1" / "per_record_lang.jsonl"
LABELS_CACHE = DATA_DIR / "cluster_labels_en.json"
REPORT = ROOT / "docs" / "investigation" / "role_phase3_cluster.md"

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.1:8b"
SEED = 20260430
TOP_CLUSTERS = 30
SAMPLE_PER_CLUSTER = 10
TITLES_FOR_LABEL = 7
HDBSCAN_MIN_CLUSTER_SIZE = 30

ALGORITHMS = [
    ("kmeans_k20", "K-means at k=20", 20),
    ("kmeans_k50", "K-means at k=50", 50),
    ("kmeans_k100", "K-means at k=100", 100),
    ("hdbscan", f"HDBSCAN (min_cluster_size={HDBSCAN_MIN_CLUSTER_SIZE})", None),
]

LABEL_PROMPT = """You are labelling a cluster of similar job titles.

Below are job titles from a single cluster. They may be in multiple languages
(German, French, Italian, English, etc.). Your task: output a 3 to 7 word
English label that describes the *job function* or *family* this cluster
represents. Use function-style naming (e.g., "Backend Engineering",
"Sales / Account Management", "Postal Delivery Worker", "Retail Sales
Associate", "Industrial Mechanic Apprenticeship"). Do not include
job-level qualifiers (Senior, Junior) or contract-type qualifiers
(internship, part-time) unless the entire cluster is defined by them.

Output ONLY the label. No quotes, no explanation, no preamble.

Job titles in cluster:
{titles}

Label:"""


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


def _ollama_label(titles: list[str], retries: int = 2, timeout: int = 60) -> str:
    """Call Ollama for a single English cluster label."""
    titles_block = "\n".join(f"- {t}" for t in titles)
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": LABEL_PROMPT.format(titles=titles_block),
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 30,
            "seed": SEED,
        },
    }
    body = json.dumps(payload).encode("utf-8")

    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(
                OLLAMA_URL,
                data=body,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read())
            label = (data.get("response") or "").strip()
            # Strip surrounding quotes if model added them
            if (label.startswith('"') and label.endswith('"')) or (
                label.startswith("'") and label.endswith("'")
            ):
                label = label[1:-1]
            # Take first line if model spilled over
            label = label.split("\n")[0].strip()
            return label
        except Exception as e:
            last_err = e
            if attempt < retries:
                time.sleep(2 ** attempt)
    return f"_(label failed: {type(last_err).__name__})_"


def _en_first_sample(
    members: list[dict], langs: dict[int, str], n: int, rng: random.Random
) -> list[str]:
    """Pick `n` sample titles, with EN titles preferred at the front."""
    en_titles = [m["stripped_title"] for m in members if langs.get(m["id"]) == "en"]
    other_titles = [m["stripped_title"] for m in members if langs.get(m["id"]) != "en"]
    rng.shuffle(en_titles)
    rng.shuffle(other_titles)
    take_en = min(len(en_titles), n)
    take_other = min(len(other_titles), n - take_en)
    return en_titles[:take_en] + other_titles[:take_other]


def _diverse_titles_for_label(
    members: list[dict], langs: dict[int, str], n: int, rng: random.Random
) -> list[str]:
    """Pick `n` titles spread across languages, for stronger label generation."""
    by_lang = defaultdict(list)
    for m in members:
        by_lang[langs.get(m["id"], "?")].append(m["stripped_title"])
    for lst in by_lang.values():
        rng.shuffle(lst)
    # Round-robin across languages until we have n.
    out = []
    while len(out) < n and any(by_lang.values()):
        for lang in list(by_lang.keys()):
            if not by_lang[lang]:
                del by_lang[lang]
                continue
            out.append(by_lang[lang].pop())
            if len(out) >= n:
                break
    return out


def _run_summary_lines(rows: list[dict], algo_label: str) -> dict | None:
    """Compute per-algorithm wall + silhouette by reading saved labels."""
    label_path = DATA_DIR / f"labels_{algo_label}.npy"
    if not label_path.exists():
        return None
    labels = np.load(label_path)
    n_clusters = (labels.max() + 1) if labels.max() >= 0 else 0
    n_noise = int((labels == -1).sum())
    return {"labels": labels, "n_clusters": int(n_clusters), "n_noise": n_noise}


def _build_compositions(
    rows: list[dict],
    labels: np.ndarray,
    langs: dict[int, str],
    top_n: int,
) -> list[dict]:
    rng = random.Random(SEED)
    by_cluster: dict[int, list[dict]] = defaultdict(list)
    for row, lbl in zip(rows, labels):
        by_cluster[int(lbl)].append(row)
    summary = []
    for cid, members in by_cluster.items():
        if cid == -1:
            continue
        en_first = _en_first_sample(members, langs, SAMPLE_PER_CLUSTER, rng)
        diverse = _diverse_titles_for_label(members, langs, TITLES_FOR_LABEL, rng)
        lang_counts = Counter(langs.get(m["id"], "?") for m in members)
        top_langs = ", ".join(f"{lang}:{cnt}" for lang, cnt in lang_counts.most_common(3))
        summary.append({
            "cluster_id": cid,
            "size": len(members),
            "sample_titles": en_first,
            "label_input": diverse,
            "top_langs": top_langs,
        })
    summary.sort(key=lambda c: -c["size"])
    return summary[:top_n]


def main() -> None:
    rows = _load_index()
    langs = _load_langs()
    print(f"Loaded {len(rows):,} titles, {len(langs):,} lang records.")

    # Load cache
    cache: dict[str, str] = {}
    if LABELS_CACHE.exists():
        cache = json.loads(LABELS_CACHE.read_text())
        print(f"Loaded {len(cache)} cached labels.")

    # Build compositions per algorithm
    runs: dict[str, dict] = {}
    for algo, _, expected_k in ALGORITHMS:
        info = _run_summary_lines(rows, algo)
        if not info:
            print(f"  WARN: missing labels file for {algo}; skipping")
            continue
        comp = _build_compositions(rows, info["labels"], langs, TOP_CLUSTERS)
        runs[algo] = {
            "n_clusters": info["n_clusters"],
            "n_noise": info["n_noise"],
            "compositions": comp,
            "covered": sum(c["size"] for c in comp),
        }

    # Label each cluster (with cache)
    n_to_label = sum(
        1 for r in runs.values() for c in r["compositions"]
        if f"{r}_{c['cluster_id']}" not in cache  # placeholder; real key below
    )
    # Compute keys correctly
    needs_label: list[tuple[str, dict]] = []
    for algo, r in runs.items():
        for c in r["compositions"]:
            key = f"{algo}|{c['cluster_id']}"
            if key not in cache:
                needs_label.append((key, c))
    print(f"Generating {len(needs_label)} labels via Ollama (cache hit on {sum(len(r['compositions']) for r in runs.values()) - len(needs_label)}) …")

    for i, (key, c) in enumerate(needs_label):
        t0 = time.perf_counter()
        label = _ollama_label(c["label_input"])
        dt = time.perf_counter() - t0
        cache[key] = label
        if (i + 1) % 5 == 0 or i == len(needs_label) - 1:
            print(f"  [{i+1}/{len(needs_label)}] {key} -> {label!r} ({dt:.1f}s)")
        # Save cache incrementally
        LABELS_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2))

    # Build the report
    lines: list[str] = []
    lines.append("# Phase 3a step 4 — full-corpus clustering for hand-inspection\n")
    lines.append(
        "Auto-generated by `pipeline/role_phase3_cluster.py` (clusters) and "
        "`pipeline/role_phase3_label.py` (English labels via local "
        f"Ollama `{OLLAMA_MODEL}`). Reads the 23,653-title bge-m3 embeddings "
        "from `role_phase3_embed.py`.\n"
    )
    lines.append(
        "**How to read this report.** The corpus is 53% German + 8% French + "
        "many other languages. Each cluster carries an *AI-generated English "
        "label* describing the function or family. The displayed sample titles "
        "are reordered so any English titles appear first; the rest are in "
        "their original languages.\n"
    )
    lines.append(
        "Skim the labels first. Dig into the sample titles only when a label "
        "looks ambiguous, surprising, or wrong. Notes feed Phase 3b — picking "
        "ESCO seed groups and drafting function-style sub-categories.\n"
    )
    lines.append("Decision checkpoint #2 sits here, per `analysis-plan.md`.\n")

    lines.append("## Run summary\n")
    lines.append("| Algorithm | # clusters | Notes |")
    lines.append("|---|---:|---|")
    for algo, title, _ in ALGORITHMS:
        r = runs.get(algo)
        if not r:
            continue
        if algo == "hdbscan":
            note = f"{r['n_noise']:,} noise titles ({100*r['n_noise']/len(rows):.1f}%)"
        else:
            note = "all titles assigned"
        lines.append(f"| `{algo}` | {r['n_clusters']} | {note} |")
    lines.append("")

    for algo, title, _ in ALGORITHMS:
        r = runs.get(algo)
        if not r:
            continue
        covered = r["covered"]
        lines.append(f"## {title}\n")
        lines.append(
            f"Top {len(r['compositions'])} of {r['n_clusters']} clusters; "
            f"covers {covered:,} / {len(rows):,} titles ({100*covered/len(rows):.1f}%).\n"
        )
        if algo == "hdbscan":
            lines.append(
                f"Plus {r['n_noise']:,} noise titles "
                f"({100*r['n_noise']/len(rows):.1f}% of corpus) not assigned to any cluster.\n"
            )
        lines.append("| # | Size | Top langs | **English label** | Sample stripped titles (EN first) |")
        lines.append("|---:|---:|---|---|---|")
        for c in r["compositions"]:
            key = f"{algo}|{c['cluster_id']}"
            lbl = cache.get(key, "_(missing)_")
            sample_str = "<br>".join(t.replace("|", "\\|") for t in c["sample_titles"]) or "_(empty)_"
            lines.append(
                f"| {c['cluster_id']} | {c['size']:,} | {c['top_langs']} | "
                f"**{lbl}** | {sample_str} |"
            )
        lines.append("")

    REPORT.write_text("\n".join(lines))
    print(f"\nWrote {REPORT.relative_to(ROOT)}")
    print(f"Cache: {LABELS_CACHE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
