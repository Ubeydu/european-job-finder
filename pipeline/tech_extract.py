"""Phase 4 increment 5b — tech-stack extraction matcher.

Applies the patterns + modality markers from `pipeline/tech_vocabulary.py` to
rendered job description text. Produces per-record term lists organized by
modality bucket.

Algorithm:

1. Find all term matches via TECH_TERMS[].patterns
2. Apply proximity validation for bare \\bGo\\b / \\bVue\\b matches via
   PROXIMITY_REQUIRED_BARE (drop matches with no nearby stack tokens)
3. Dedupe overlapping matches per character span (longest-wins same-name)
4. Apply EXCLUDE_NAMES filter (defensive — most exclusions handled at curation time)
5. Classify modality per match using a 4-rule classifier:
     a. Local nice-to-have marker within ±80 chars  → nice_to_have
     b. Local required marker within ±80 chars      → required_high
     c. Active section-header context (most recent header above match)
        → required_medium (REQUIRED) or nice_to_have (NICE_TO_HAVE)
     d. Stack-list preceder ("Tech stack:" / "We use:") within ±200 chars before
        → required_medium
     e. Descriptive prose context ("we use ...", "our platform ...")
        → mentioned_only
     Default                                          → required_medium
6. Dedupe by canonical name (when same term has multiple matches) — keep the
   STRONGEST modality. Precedence: required_high > required_medium > nice_to_have
   > mentioned_only.
7. Bucket into 3-key output: required (high+medium combined) / nice_to_have /
   mentioned. Each entry retains its specific modality so downstream filters
   can tier behavior (strict-include = required_high only; relaxed-include =
   any required tier).

Multilingual handling: the modality classifier checks both the record's
primary_lang AND English markers. EN serves as fallback for languages outside
the EN/DE/FR coverage of tech_vocabulary.py — many non-supported-language JDs
have English modality phrasing in stack sections (a known cross-lingual pattern).

This module is library-shaped (importable functions) and CLI-runnable. The
full-corpus run lives in `pipeline/tech_phase4_extract_corpus.py` (Increment 5d);
the validation harness lives in `pipeline/tech_phase4_validate.py` (Increment 5c).
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from tech_vocabulary import (
    COMPANION_REQUIRED_TERMS,
    EXCLUDE_NAMES,
    NICE_TO_HAVE_HEADERS,
    NICE_TO_HAVE_MARKERS,
    PROXIMITY_REQUIRED_BARE,
    REQUIRED_HEADERS,
    REQUIRED_MARKERS,
    STACK_LIST_PRECEDERS,
    TECH_TERMS,
)


# --------------------------------------------------------------------------- #
#  Configuration
# --------------------------------------------------------------------------- #
#
# Window sizes calibrated against Phase 2's modality classifier (years_extract.py)
# which used the same general shape. Adjustments may be made during Increment 5c
# validation if specific patterns surface.

PROXIMITY_WINDOW_CHARS = 50
"""Half-window for bare-Go / bare-Vue proximity validation. ±50 chars on each side."""

MARKER_WINDOW_CHARS = 80
"""Half-window for modality marker scan around each tech-term match."""

STACK_LIST_LOOKBACK_CHARS = 200
"""How far back from a match to scan for a stack-list preceder ("Tech stack:" etc.)."""

SECTION_HEADER_LOOKBACK_CHARS = 3000
"""How far back to scan for the most-recent active section header. ~30 lines for typical JDs."""

# Bare-pattern indices per term name. Identifies which pattern within a term's
# pattern list is the "bare" form that requires proximity validation.
BARE_PATTERN_INDICES: dict[str, list[int]] = {
    "Go": [1],       # patterns: ["\\bGolang\\b", "\\bGo\\b"] → index 1 is bare
    "Vue": [3],      # patterns: [Vue.js, VueJS, Vue 2|3, "\\bVue\\b"] → index 3 is bare
    "C": [0],        # single pattern "\\bC\\b" → bare
    "R": [0],        # single pattern "\\bR\\b" → bare
    "Combine": [0],  # single pattern "\\bCombine\\b" → bare
    "Harness": [0],  # single pattern "\\bHarness\\b" → bare (#119, ±50 proximity)
    "Glue": [0],     # single pattern "\\bGlue\\b" → bare (#119, ±50 proximity)
    "Vault": [0],    # single pattern "\\bVault\\b" → bare (#119, ±50 proximity)
}

# Modality precedence — higher numbers win when same-name term appears multiple times
MODALITY_PRECEDENCE: dict[str, int] = {
    "required_high": 4,
    "required_medium": 3,
    "nice_to_have": 2,
    "mentioned_only": 1,
}

# Descriptive-prose context indicators. Used as Rule 5 fallback when no marker,
# section, or stack-list context fires. Calibrated from Phase 4 discovery
# observations of how JDs describe tech they USE rather than tech they REQUIRE.
DESCRIPTIVE_CONTEXT_PATTERNS: list[str] = [
    r"(?i)\bwe\s+(?:use|work\s+with|build\s+with|leverage|deploy|run|operate)\b",
    r"(?i)\bour\s+(?:platform|team|infrastructure|stack|pipeline|product)\b",
    r"(?i)\b(?:has\s+been|have\s+been|is\s+being|are\s+being)\s+(?:built|migrating|migrated|using|deployed|growing|moved)\b",
    r"(?i)\bpowered\s+by\b",
    r"(?i)\b(?:millions|billions|thousands)\s+of\s+(?:events|requests|users|transactions|messages)\b",
    r"(?i)\bsince\s+\d{4}\b",
    r"(?i)\bunder\s+the\s+hood\b",
    r"(?i)\bbehind\s+the\s+scenes\b",
    # German equivalents
    r"(?i)\bwir\s+(?:nutzen|verwenden|arbeiten\s+mit|setzen\s+ein|entwickeln\s+mit)\b",
    r"(?i)\bunsere?\s+(?:plattform|systeme?|infrastruktur)\b",
    # French equivalents
    r"(?i)\bnous\s+(?:utilisons|déployons|travaillons\s+avec)\b",
    r"(?i)\bnotre\s+(?:plateforme|équipe|infrastructure)\b",
]


# --------------------------------------------------------------------------- #
#  Pre-compile patterns once at module load (perf)
# --------------------------------------------------------------------------- #

def _compile_term_patterns() -> list[tuple[str, str, list[re.Pattern], set[int]]]:
    """Pre-compile regex patterns for all TECH_TERMS entries. Returns a list of
    tuples (name, category, compiled_patterns, bare_indices)."""
    compiled = []
    for entry in TECH_TERMS:
        name = entry["name"]
        category = entry["category"]
        patterns: list[re.Pattern] = []
        for pattern in entry["patterns"]:
            try:
                patterns.append(re.compile(pattern))
            except re.error as e:
                print(f"[WARN] tech_extract: pattern {pattern!r} for {name!r} failed to compile: {e}", file=sys.stderr)
                continue
        bare_indices = set(BARE_PATTERN_INDICES.get(name, []))
        compiled.append((name, category, patterns, bare_indices))
    return compiled


def _compile_marker_table(table: dict[str, list[str]]) -> dict[str, list[re.Pattern]]:
    out = {}
    for lang, patterns in table.items():
        out[lang] = []
        for p in patterns:
            try:
                out[lang].append(re.compile(p))
            except re.error:
                continue
    return out


_COMPILED_TERMS = _compile_term_patterns()
_COMPILED_REQUIRED_MARKERS = _compile_marker_table(REQUIRED_MARKERS)
_COMPILED_NICE_TO_HAVE_MARKERS = _compile_marker_table(NICE_TO_HAVE_MARKERS)
_COMPILED_REQUIRED_HEADERS = _compile_marker_table(REQUIRED_HEADERS)
_COMPILED_NICE_TO_HAVE_HEADERS = _compile_marker_table(NICE_TO_HAVE_HEADERS)
_COMPILED_STACK_LIST_PRECEDERS = _compile_marker_table(STACK_LIST_PRECEDERS)
_COMPILED_DESCRIPTIVE_PATTERNS = [re.compile(p) for p in DESCRIPTIVE_CONTEXT_PATTERNS]

# Pre-compiled explicit-form patterns for the #119 companion reconciliation —
# unambiguous spellings (React.js / Reactjs) that always count regardless of
# nearby companions. Only terms with a non-null "explicit_pattern" appear here.
_COMPANION_EXPLICIT: dict[str, re.Pattern] = {
    term: re.compile(cfg["explicit_pattern"])
    for term, cfg in COMPANION_REQUIRED_TERMS.items()
    if cfg["explicit_pattern"]
}


# --------------------------------------------------------------------------- #
#  Match dataclass + extraction pipeline
# --------------------------------------------------------------------------- #

@dataclass
class Match:
    """A single term-pattern match in a description's text."""
    name: str
    category: str
    start: int
    end: int
    matched_substring: str
    pattern_idx: int
    is_bare: bool

    @property
    def length(self) -> int:
        return self.end - self.start


def _find_all_matches(text: str) -> list[Match]:
    """Step 1: scan the text for every TECH_TERMS pattern."""
    matches = []
    for name, category, patterns, bare_indices in _COMPILED_TERMS:
        for idx, pattern in enumerate(patterns):
            for m in pattern.finditer(text):
                matches.append(Match(
                    name=name,
                    category=category,
                    start=m.start(),
                    end=m.end(),
                    matched_substring=m.group(0),
                    pattern_idx=idx,
                    is_bare=(idx in bare_indices),
                ))
    return matches


def _apply_proximity_filter(matches: list[Match], text: str) -> list[Match]:
    """Step 2: drop bare-pattern matches that lack a proximity stack token nearby."""
    keepers = []
    for m in matches:
        if m.name in PROXIMITY_REQUIRED_BARE and m.is_bare:
            window_start = max(0, m.start - PROXIMITY_WINDOW_CHARS)
            window_end = min(len(text), m.end + PROXIMITY_WINDOW_CHARS)
            window = text[window_start:window_end]
            tokens = PROXIMITY_REQUIRED_BARE[m.name]
            # Token-presence check: each token as whole word, case-INSENSITIVE.
            # Tech brand names ('TypeScript', 'Kubernetes') appear with varied
            # casing in real JD prose ('Typescript', 'kubernetes'); matching them
            # case-insensitively rescues genuine Go/Vue/C/R/Combine jobs whose only
            # nearby companion was oddly-cased, with no measured FP cost (#119).
            found = False
            for token in tokens:
                if re.search(rf"\b{re.escape(token)}\b", window, re.IGNORECASE):
                    found = True
                    break
            if found:
                keepers.append(m)
            # else: bare match without nearby stack token → drop
        else:
            keepers.append(m)
    return keepers


def _dedupe_overlaps(matches: list[Match]) -> list[Match]:
    """Step 3: longest-match-wins for same-name overlapping spans.

    e.g., Vue.js matches both 'Vue.js' pattern (longer) and bare \\bVue\\b
    (shorter, contained). Keep the longer one only.

    Different terms at overlapping positions are kept (e.g., 'PostgreSQL' and
    'SQL' may both legitimately match in a span; both are valid terms).
    """
    sorted_matches = sorted(matches, key=lambda m: (m.start, -m.length))
    keepers: list[Match] = []
    occupied: list[Match] = []  # already-kept matches; check containment
    for m in sorted_matches:
        contained = False
        for k in occupied:
            if k.name == m.name and k.start <= m.start and m.end <= k.end and not (k.start == m.start and k.end == m.end and k.pattern_idx == m.pattern_idx):
                contained = True
                break
        if contained:
            continue
        keepers.append(m)
        occupied.append(m)
    return keepers


def _apply_exclude_names(matches: list[Match]) -> list[Match]:
    """Step 4: drop matches whose canonical name or matched-substring is in
    EXCLUDE_NAMES (case-insensitive). Most exclusions are handled at curation
    time; this is a defensive safety net."""
    keepers = []
    for m in matches:
        if m.name.lower() in EXCLUDE_NAMES:
            continue
        if m.matched_substring.lower() in EXCLUDE_NAMES:
            continue
        keepers.append(m)
    return keepers


def _apply_companion_reconciliation(matches: list[Match], text: str, title: str) -> list[Match]:
    """Step 5 (#119): whole-listing companion check for common-word / role-name terms.

    For each term in COMPANION_REQUIRED_TERMS that the listing matched, drop ALL of
    its matches unless ANY of:
      - a companion tech term also appears among the listing's matched names, OR
      - title_bypass is True AND the term word appears in the job title, OR
      - an explicit unambiguous spelling appears in the text (React.js / Reactjs).

    Unlike the per-match ±50-char PROXIMITY_REQUIRED_BARE guard, this reconciles at
    WHOLE-LISTING scope — the right tool for terms whose stack is described far from
    the term (job-title role-names like "iOS Engineer"). See the COMPANION_REQUIRED_TERMS
    doc-comment in tech_vocabulary.py for why Go/Vue deliberately do NOT use this.
    """
    if not matches:
        return matches
    matched_names = {m.name for m in matches}
    title = title or ""
    drop: set[str] = set()
    for term, cfg in COMPANION_REQUIRED_TERMS.items():
        if term not in matched_names:
            continue
        if matched_names & cfg["companions"]:
            continue  # a companion tech term is present on the listing
        if cfg["title_bypass"] and re.search(rf"(?i)\b{re.escape(term)}\b", title):
            continue  # term names the role in the job title
        explicit = _COMPANION_EXPLICIT.get(term)
        if explicit and explicit.search(text):
            continue  # unambiguous spelling present (e.g. React.js)
        drop.add(term)
    if not drop:
        return matches
    return [m for m in matches if m.name not in drop]


# --------------------------------------------------------------------------- #
#  Modality classifier (4-rule)
# --------------------------------------------------------------------------- #

# Clause boundary regex — matches transitions between bullets / sentences /
# paragraphs. Used to scope the local marker check so a marker on one bullet
# doesn't leak into a neighboring bullet's classification.
_CLAUSE_BOUNDARY_RE = re.compile(
    r"(?:"
    r"\n\s*[-•*◦▪▫]\s+|"   # bullet starts (incl. bullet point variants)
    r"\n\s*\d+[.)]\s+|"     # numbered list "1. " / "1) "
    r"[.!?][\s\"'»)]|"      # sentence end (followed by whitespace/closing punct)
    r"\n\n+|"               # paragraph break
    r"\s+;\s+"              # semicolon-separated clauses (in compact stack lists)
    r")"
)


def _clause_window(text: str, pos: int, max_window: int) -> str:
    """Return the text of the bullet/sentence/clause containing position `pos`,
    bounded by ±max_window chars in case the clause is unusually long.

    This solves the cross-bullet leakage problem where a marker on one bullet
    (e.g., "Familiarity with X") falsely classifies a term on the previous
    bullet ("5+ years experience with Y") as nice_to_have. Each bullet/sentence
    becomes its own modality scope.
    """
    start = max(0, pos - max_window)
    end = min(len(text), pos + max_window)

    backward_text = text[start:pos]
    boundaries = list(_CLAUSE_BOUNDARY_RE.finditer(backward_text))
    if boundaries:
        clause_start = start + boundaries[-1].end()
    else:
        clause_start = start

    forward_text = text[pos:end]
    forward_match = _CLAUSE_BOUNDARY_RE.search(forward_text)
    if forward_match:
        clause_end = pos + forward_match.start()
    else:
        clause_end = end

    return text[clause_start:clause_end]


def _has_compiled_marker_in_window(window: str, patterns: list[re.Pattern]) -> bool:
    for p in patterns:
        if p.search(window):
            return True
    return False


def _langs_to_check(primary_lang: str | None) -> list[str]:
    """Return ordered list of language codes to check: primary first, then EN
    fallback. Deduped; primary may be None (treat as 'en')."""
    primary = primary_lang or "en"
    if primary == "en":
        return ["en"]
    return [primary, "en"]


# Section-termination pattern: a section ends at a blank line (\n\n+) followed
# by content that doesn't look like a list item (no bullet, no numbered prefix,
# no leading whitespace). Used to distinguish "Required:\n- bullet\n- bullet"
# from "Required:\n- bullet\n\nTech stack: ..." where the second context isn't
# in the Required section anymore.
_SECTION_END_PATTERN = re.compile(r"\n\n+\s*(?![-•*◦▪▫]|\d+[.)])\S")


def _section_still_active(text: str, header_end_pos: int, target_pos: int) -> bool:
    """True if a section that started at `header_end_pos` is still active at `target_pos`.

    A section terminates when there's a blank line followed by content that
    doesn't match a bullet/numbered-list pattern. This prevents earlier headers
    from spuriously matching terms that appear in unrelated paragraphs below.
    """
    if target_pos <= header_end_pos:
        return False
    between = text[header_end_pos:target_pos]
    return not _SECTION_END_PATTERN.search(between)


def _find_active_section(text: str, pos: int, primary_lang: str | None) -> str | None:
    """Return the modality of the most-recent header above `pos` whose section
    is still active at `pos`. Returns 'required' / 'nice_to_have' / None.

    Uses _section_still_active to filter headers whose section was terminated
    by a blank-line + non-list-content boundary before `pos`.
    """
    lookback_start = max(0, pos - SECTION_HEADER_LOOKBACK_CHARS)
    above = text[lookback_start:pos]

    last_required_pos = -1
    last_nice_pos = -1

    for lang in _langs_to_check(primary_lang):
        for p in _COMPILED_REQUIRED_HEADERS.get(lang, []):
            for m in p.finditer(above):
                header_end_abs = lookback_start + m.end()
                if not _section_still_active(text, header_end_abs, pos):
                    continue
                if m.start() > last_required_pos:
                    last_required_pos = m.start()
        for p in _COMPILED_NICE_TO_HAVE_HEADERS.get(lang, []):
            for m in p.finditer(above):
                header_end_abs = lookback_start + m.end()
                if not _section_still_active(text, header_end_abs, pos):
                    continue
                if m.start() > last_nice_pos:
                    last_nice_pos = m.start()

    if last_required_pos < 0 and last_nice_pos < 0:
        return None
    if last_nice_pos > last_required_pos:
        return "nice_to_have"
    return "required"


def _has_stack_list_preceder_before(text: str, pos: int, primary_lang: str | None) -> bool:
    lookback_start = max(0, pos - STACK_LIST_LOOKBACK_CHARS)
    before = text[lookback_start:pos]
    for lang in _langs_to_check(primary_lang):
        for p in _COMPILED_STACK_LIST_PRECEDERS.get(lang, []):
            if p.search(before):
                return True
    return False


def _has_descriptive_context(window: str) -> bool:
    for p in _COMPILED_DESCRIPTIVE_PATTERNS:
        if p.search(window):
            return True
    return False


def _classify_modality(m: Match, text: str, primary_lang: str | None) -> str:
    """4-tier modality classifier. Returns one of:
       required_high / required_medium / nice_to_have / mentioned_only.
    """
    # Clause-bounded window for local-marker checks (rules 1-2). This prevents
    # a marker on one bullet from leaking into the next bullet's classification.
    clause = _clause_window(text, m.start, MARKER_WINDOW_CHARS)

    # Wider window for descriptive-context check (rule 5) — descriptive prose
    # can span multiple sentences (e.g., "We process ... using Kafka. The platform...")
    # so we look at ±MARKER_WINDOW_CHARS without clause-bounding.
    wide_window_start = max(0, m.start - MARKER_WINDOW_CHARS)
    wide_window_end = min(len(text), m.end + MARKER_WINDOW_CHARS)
    wide_window = text[wide_window_start:wide_window_end]

    # Rule 1 — local nice-to-have marker (within match's clause)
    for lang in _langs_to_check(primary_lang):
        if _has_compiled_marker_in_window(clause, _COMPILED_NICE_TO_HAVE_MARKERS.get(lang, [])):
            return "nice_to_have"

    # Rule 2 — local required marker (within match's clause) → required_high
    for lang in _langs_to_check(primary_lang):
        if _has_compiled_marker_in_window(clause, _COMPILED_REQUIRED_MARKERS.get(lang, [])):
            return "required_high"

    # Rule 3 — active section header (whole text lookback)
    section = _find_active_section(text, m.start, primary_lang)
    if section == "nice_to_have":
        return "nice_to_have"
    if section == "required":
        return "required_medium"

    # Rule 4 — stack-list preceder before match
    if _has_stack_list_preceder_before(text, m.start, primary_lang):
        return "required_medium"

    # Rule 5 — descriptive prose context (wider window — descriptive cues span sentences)
    if _has_descriptive_context(wide_window):
        return "mentioned_only"

    # Default
    return "required_medium"


# --------------------------------------------------------------------------- #
#  Public API
# --------------------------------------------------------------------------- #

def extract(text: str, primary_lang: str | None = "en", title: str = "") -> dict:
    """Extract tech-stack terms from JD description text.

    Args:
        text: rendered description text (post-HTML-strip)
        primary_lang: ISO 639-1 code ('en', 'de', 'fr', 'nl', etc.) or None
        title: job title (optional) — enables the #119 companion-reconciliation
            title-bypass (e.g. an "iOS Engineer" title keeps the iOS tag even when
            the Apple stack is described beyond any text window). Empty string means
            no title signal — the conservative path; existing callers/tests unaffected.

    Returns:
        {
          "required":     [ {name, category, modality}, ... ],  # required_high + required_medium
          "nice_to_have": [ {name, category, modality}, ... ],
          "mentioned":    [ {name, category, modality}, ... ],
        }
        Each entry retains its specific 4-tier modality; the bucket key collapses
        required_high+required_medium together for downstream filter UI use.
    """
    if not text:
        return {"required": [], "nice_to_have": [], "mentioned": []}

    matches = _find_all_matches(text)
    matches = _apply_proximity_filter(matches, text)
    matches = _dedupe_overlaps(matches)
    matches = _apply_exclude_names(matches)
    matches = _apply_companion_reconciliation(matches, text, title)

    # Classify each match's modality, then dedupe by canonical name keeping
    # the strongest modality (e.g., if Python appears once in a "Required:"
    # section AND once in mentioned-only prose, keep the required tier).
    by_name: dict[str, dict] = {}
    for m in matches:
        modality = _classify_modality(m, text, primary_lang)
        entry = {"name": m.name, "category": m.category, "modality": modality}
        existing = by_name.get(m.name)
        if existing is None:
            by_name[m.name] = entry
        else:
            if MODALITY_PRECEDENCE[modality] > MODALITY_PRECEDENCE[existing["modality"]]:
                by_name[m.name] = entry

    # Bucket into 3-key output
    buckets: dict[str, list[dict]] = {"required": [], "nice_to_have": [], "mentioned": []}
    for entry in by_name.values():
        mod = entry["modality"]
        if mod in ("required_high", "required_medium"):
            buckets["required"].append(entry)
        elif mod == "nice_to_have":
            buckets["nice_to_have"].append(entry)
        elif mod == "mentioned_only":
            buckets["mentioned"].append(entry)
    return buckets


def extract_from_record(record: dict) -> dict:
    """Convenience wrapper. Reads description_text + primary_lang from a record
    dict and returns an extraction result tagged with the record id.

    Expects record fields:
        - id (int)
        - description_text (str)
        - primary_lang (str, optional)
    """
    out = extract(
        record.get("description_text") or "",
        record.get("primary_lang"),
        record.get("title") or "",
    )
    out["id"] = record["id"]
    return out


# --------------------------------------------------------------------------- #
#  CLI smoke test
# --------------------------------------------------------------------------- #

_DEMO_TEXT = """
We are looking for a Senior Backend Engineer to join our Payments team.

About our team:
We process billions of events daily using Kafka and store data in a Snowflake warehouse.
The platform is built on AWS with Kubernetes for orchestration.

Required:
- 5+ years of experience with Python
- Strong knowledge of Kubernetes and Docker
- Familiarity with PostgreSQL

Nice to have:
- Experience with Terraform
- Exposure to Datadog or Grafana

Tech stack: Python, Django, PostgreSQL, Redis, Docker, Kubernetes, AWS, Kafka.
"""


def _demo() -> None:
    """Run a quick demo extraction on a sample English JD and print the result."""
    result = extract(_DEMO_TEXT, "en")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _demo()
    elif sys.argv[1] == "--demo":
        _demo()
    elif sys.argv[1] == "--file":
        # Read a description from a file and extract. Useful for ad-hoc testing.
        path = Path(sys.argv[2])
        text = path.read_text()
        primary_lang = sys.argv[3] if len(sys.argv) > 3 else "en"
        result = extract(text, primary_lang)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Usage:\n  python tech_extract.py [--demo | --file PATH [LANG]]", file=sys.stderr)
        sys.exit(1)
