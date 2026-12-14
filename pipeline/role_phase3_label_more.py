"""Phase 3a step 4c — extend labeling to all 100 k=100 clusters.

The first labeling pass (`role_phase3_label.py`) covered top-30 per algorithm.
This script labels the remaining k=100 clusters (#31 by size onward) so the
review can extend to the full 100 buckets — closing the gap noted in
`role_phase3_cluster_review.md`.

Reuses the same Ollama labeling code path; only diff is which clusters get
labelled. Cache is shared (`cluster_labels_en.json`); skips already-labelled.

Run from pipeline/, with venv active:
    python role_phase3_label_more.py
"""
from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from role_phase3_label import (
    DATA_DIR, LABELS_CACHE, INDEX_JSONL, LANG_JSONL,
    SEED, TITLES_FOR_LABEL, _ollama_label,
)

import random


def _load_index() -> list[dict]:
    return [json.loads(l) for l in INDEX_JSONL.read_text().splitlines() if l.strip()]


def _load_langs() -> dict[int, str]:
    if not LANG_JSONL.exists():
        return {}
    out = {}
    for l in LANG_JSONL.read_text().splitlines():
        if not l.strip():
            continue
        r = json.loads(l)
        if r.get("primary_lang"):
            out[r["id"]] = r["primary_lang"]
    return out


def _diverse_titles_for_label(members, langs, n, rng):
    by_lang = defaultdict(list)
    for m in members:
        by_lang[langs.get(m["id"], "?")].append(m["stripped_title"])
    for lst in by_lang.values():
        rng.shuffle(lst)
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


def main() -> None:
    rows = _load_index()
    langs = _load_langs()
    cache = json.loads(LABELS_CACHE.read_text()) if LABELS_CACHE.exists() else {}
    print(f"Loaded {len(rows):,} titles, {len(cache)} cached labels.")

    labels = np.load(DATA_DIR / "labels_kmeans_k100.npy")
    by_cluster: dict[int, list[dict]] = defaultdict(list)
    for r, lbl in zip(rows, labels):
        by_cluster[int(lbl)].append(r)

    # Order by size desc; we want to label all 100
    cluster_ids_sorted = sorted(by_cluster.keys(), key=lambda c: -len(by_cluster[c]))

    rng = random.Random(SEED)
    needs = []
    for cid in cluster_ids_sorted:
        key = f"kmeans_k100|{cid}"
        if key not in cache:
            members = by_cluster[cid]
            sample = _diverse_titles_for_label(members, langs, TITLES_FOR_LABEL, rng)
            needs.append((key, cid, len(members), sample))

    print(f"Labeling {len(needs)} additional k=100 clusters …")
    for i, (key, cid, size, sample) in enumerate(needs):
        t0 = time.perf_counter()
        label = _ollama_label(sample)
        dt = time.perf_counter() - t0
        cache[key] = label
        if (i + 1) % 10 == 0 or i == len(needs) - 1:
            print(f"  [{i+1}/{len(needs)}] cluster {cid} (n={size}) -> {label!r} ({dt:.1f}s)")
        LABELS_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2))
    print("Done.")


if __name__ == "__main__":
    main()
