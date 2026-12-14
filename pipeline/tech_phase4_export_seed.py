"""Export the canonical Phase 4 tech vocabulary as a Laravel-friendly JSON seed.

The PHP import command (`php artisan imagine:import`) needs the 389 canonical
tech terms to populate the `tech_terms` reference table. The terms live in
`pipeline/tech_vocabulary.py` as a Python data structure with regex patterns +
notes that are pipeline-only. This script strips those down to just the two
fields the database stores (`canonical_name`, `category`) and writes a
deterministically-sorted JSON file PHP can read with a single `json_decode()`.

Re-run any time `tech_vocabulary.py` changes; output is checked into git.

Run from project root:

    python3 pipeline/tech_phase4_export_seed.py
"""

from __future__ import annotations

import json
from pathlib import Path

from tech_vocabulary import TECH_TERMS

OUTPUT_PATH = Path(__file__).parent / "data" / "tech_phase4" / "tech_terms_seed.json"


def main() -> None:
    rows = sorted(
        ({"canonical_name": t["name"], "category": t["category"]} for t in TECH_TERMS),
        key=lambda r: (r["category"], r["canonical_name"]),
    )
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Wrote {len(rows):,} entries to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
