"""Apply the curated TECH_TERMS + EXCLUDE_NAMES from curate_output.py to tech_vocabulary.py.

One-shot script — runs once to replace the placeholder TECH_TERMS (4 schema-illustration
entries) with the full curated list, and the empty EXCLUDE_NAMES stub with the populated set.

After this script runs, the curate_output.py becomes a sealed audit artifact (last-applied
state); future curation changes go through tech_vocabulary_curate.py and re-apply via this
patcher.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
VOCAB_FILE = Path(__file__).parent / "tech_vocabulary.py"
CURATED_FILE = Path(__file__).parent / "data" / "tech_phase4" / "curate_output.py"


def main() -> int:
    if not VOCAB_FILE.exists():
        print(f"ERROR: {VOCAB_FILE} not found", file=sys.stderr)
        return 1
    if not CURATED_FILE.exists():
        print(f"ERROR: {CURATED_FILE} not found — run tech_vocabulary_curate.py first", file=sys.stderr)
        return 1

    vocab_src = VOCAB_FILE.read_text()
    curated_src = CURATED_FILE.read_text()

    # Extract the new TECH_TERMS block from curate_output.py
    m = re.search(r"^(TECH_TERMS:.*?^\])", curated_src, re.DOTALL | re.MULTILINE)
    if not m:
        print("ERROR: could not find TECH_TERMS in curate_output.py", file=sys.stderr)
        return 1
    new_tech_terms = m.group(1)

    # Extract the new EXCLUDE_NAMES block
    m = re.search(r"^(EXCLUDE_NAMES:.*?^\})", curated_src, re.DOTALL | re.MULTILINE)
    if not m:
        print("ERROR: could not find EXCLUDE_NAMES in curate_output.py", file=sys.stderr)
        return 1
    new_excludes = m.group(1)

    # Replace TECH_TERMS in vocab_src
    new_vocab = re.sub(
        r"^TECH_TERMS:.*?^\]",
        new_tech_terms.replace("\\", "\\\\"),  # escape backslashes for re.sub replacement
        vocab_src,
        count=1,
        flags=re.DOTALL | re.MULTILINE,
    )

    # Replace EXCLUDE_NAMES in vocab_src
    new_vocab = re.sub(
        r"^EXCLUDE_NAMES:.*?^\}",
        new_excludes.replace("\\", "\\\\"),
        new_vocab,
        count=1,
        flags=re.DOTALL | re.MULTILINE,
    )

    if new_vocab == vocab_src:
        print("WARNING: no changes made to tech_vocabulary.py", file=sys.stderr)
        return 1

    VOCAB_FILE.write_text(new_vocab)

    # Quick stats
    tech_terms_lines = new_tech_terms.count("\n")
    excludes_lines = new_excludes.count("\n")
    print(f"Patched {VOCAB_FILE.relative_to(ROOT)}")
    print(f"  TECH_TERMS block: {tech_terms_lines} lines")
    print(f"  EXCLUDE_NAMES block: {excludes_lines} lines")
    print(f"  Total file size: {len(new_vocab):,} chars, {new_vocab.count(chr(10)):,} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
