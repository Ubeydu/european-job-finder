"""Vocabulary for role-classification preprocessing (Phase 3a).

Strips three classes of "noise" from job titles before embedding:

  1. Internship / contract-type markers — imported from years_vocabulary so
     we maintain one source of truth across phases.
  2. Seniority / level prefixes — Senior / Junior / Lead / Head of / etc.
     These ride on the `seniority` enum filter axis (independent dimension).
  3. Gender-diversity boilerplate — "(m/w/d)", "(h/f)", "(f/m/x)" etc.
     Pure HR notation, zero function signal.

Why strip: per design-principles §5 (multi-signal reconciliation) and §8
(function-style taxonomy), `role_category` should describe *what the
candidate does*, not *what level* or *what contract type*. Those compose
by AND in the future filter UI. Keeping modifiers in titles would split
same-function clusters by level rather than function.

See findings.md §15 conflict-resolution rules for the analogous decision
in Phase 2 (years extraction).
"""
from __future__ import annotations

import re

from years_vocabulary import LANGS as YEARS_LANGS


# 1. Internship markers — reuse Phase 2's per-language patterns.
# Every pattern is already \b-anchored. Deduplicate across languages.
_INTERN_PATTERNS: list[str] = sorted({
    pat
    for lang_dict in YEARS_LANGS.values()
    for pat in lang_dict.get("internship_markers", [])
})


# 2. Seniority prefixes / level qualifiers.
# Conservative list — only words that almost always function as level
# modifiers in titles. False-positive risk for each:
#   Senior/Junior/Sr/Jr        — vanishingly rare as content nouns
#   Lead/Principal/Staff       — could be content nouns ("sales lead",
#                                "office staff") but rare in titles
#   Head of / Director of      — always level prefix when followed by "of"
#   Chief / VP / Vice President — always exec level
#   DE Leitende(r)/Leiter(in)  — DE level words; keep \w* to catch declensions
#   FR Chef de / Responsable   — FR-style level prefixes
#   ES Jefe/Responsable/Director de — ES equivalents
#   IT Responsabile / Direttore — IT equivalents
SENIORITY_PATTERNS: list[str] = [
    # English
    r"\bSenior\b",
    r"\bSr\.?\b",
    r"\bSnr\b",
    r"\bJunior\b",
    r"\bJr\.?\b",
    r"\bJnr\b",
    r"\bLead\b",
    r"\bPrincipal\b",
    r"\bStaff\b",
    r"\bHead\s+of\b",
    r"\bDirector\s+of\b",
    r"\bChief\b",
    r"\bVP\b",
    r"\bV\.P\.?\b",
    r"\bVice\s+President\b",
    r"\b(?:Group|Global|Regional|EMEA|APAC|EU)\s+Head\b",
    # German
    r"\b(?:Leitende[rn]?|Leiter|Leiterin|Leitung)\b",
    # French
    r"\bSénior\b",
    r"\bChef\s+(?:de|d['’])\b",
    r"\bResponsable\b",
    r"\bDirecteur\b",
    r"\bDirectrice\b",
    # Spanish
    r"\bJefe\s+de\b",
    r"\bJefa\s+de\b",
    r"\bDirector\s+de\b",
    r"\bDirectora\s+de\b",
    # Italian
    r"\bResponsabile\b",
    r"\bDirettore\b",
    r"\bDirettrice\b",
    r"\bCapo\b",
]


# 3. Gender / diversity boilerplate.
# Matches a parenthesized group of single-letter codes (m, w, d, f, h, x, s)
# separated by slashes. Examples observed in the corpus:
#   (m/w/d) (m/f/d) (m/f/x) (h/f) (f/m) (f/m/x) (d/w/m) (w/m/d) (m/f) (d/f/m)
GENDER_PATTERN = re.compile(
    r"\(\s*[mfdwhxs](?:\s*/\s*[mfdwhxs]){1,3}\s*\)",
    re.IGNORECASE,
)


# 4. Post-strip cleanup patterns — surfaced when bottom-70 cluster review showed
#    ~800 titles in 5 clusters were entirely strip leftovers like:
#      "Werkstudent (m/w/d) im Verkauf" → "im Verkauf"   (preposition + noun)
#      "* IM VERKAUF"                   → "* IM VERKAUF" (asterisk + connective)
#      "Verkäufer*"                     → "Verkäufer*"   (DE gender-inclusive *)
#    Without these the strip emits fragments that cluster together by suffix
#    artifact rather than by function.
ATTACHED_ASTERISK_PATTERN = re.compile(r"(?<=\w)\*")  # "Verkäufer*" → "Verkäufer"
LEADING_ASTERISK_PATTERN = re.compile(r"^\s*\*+\s*")   # "* IM VERKAUF" → "IM VERKAUF"
# Leading prepositions / articles in EN/DE/FR/ES/IT — strip only if followed by
# a content word so we don't kill the entire title.
LEADING_PREP_PATTERN = re.compile(
    r"^(?:"
    r"im\s+Bereich|in\s+the\s+Field\s+of|in\s+der|in\s+dem|im\s+Be|"
    r"im|in|als|für|am|auf|aux|au|to|for|de|da|el|al|en|der|die|das|the|"
    r"als\s+der|als\s+die|als\s+das"
    r")\s+(?=\w)",
    re.IGNORECASE,
)


# Compile combined regexes once.
_INTERN_RE = re.compile("|".join(_INTERN_PATTERNS), re.IGNORECASE)
_SENIORITY_RE = re.compile("|".join(SENIORITY_PATTERNS), re.IGNORECASE)
_PARENS_RE = re.compile(r"\([^)]*\)")
_SEPARATORS_RE = re.compile(r"[\s\-–—,:|/]+")
_ALPHANUM_TOKEN_RE = re.compile(r"\w+")


def _has_content_word(s: str) -> bool:
    """True iff `s` has at least one alphanumeric token that isn't pure digits
    or a leading-prep stopword (a strip residue should never qualify)."""
    stopwords = {
        "im", "in", "als", "für", "fur", "am", "auf", "aux", "au",
        "to", "for", "de", "da", "el", "al", "en",
        "der", "die", "das", "den", "dem", "des", "the",
    }
    for tok in _ALPHANUM_TOKEN_RE.findall(s):
        if tok.isdigit():
            continue
        if tok.lower() in stopwords:
            continue
        return True
    return False


def strip_title(title: str) -> tuple[str, list[str]]:
    """Strip internship + seniority + gender + remaining parentheticals,
    then run post-strip cleanup (asterisks + leading prepositions). If the
    final result has no content words, fall back to the original title.

    Returns:
        (stripped_title, log_of_removed_tokens)

    The log records what each pass removed, in order:
      - "intern:<token>" for internship-marker matches
      - "level:<token>"  for seniority-marker matches
      - "gender:<token>" for explicit gender-paren matches
      - "paren:<token>"  for any remaining parentheticals (location, etc.)
      - "asterisk:<position>"  for asterisk cleanup
      - "prep:<token>"    for leading preposition/article strip
      - "fallback:degenerate"  if we reverted to the original title
    """
    if not title:
        return "", []

    log: list[str] = []
    s = title

    def _intern_sub(m: re.Match) -> str:
        log.append(f"intern:{m.group(0)}")
        return " "

    def _level_sub(m: re.Match) -> str:
        log.append(f"level:{m.group(0)}")
        return " "

    def _gender_sub(m: re.Match) -> str:
        log.append(f"gender:{m.group(0)}")
        return " "

    def _paren_sub(m: re.Match) -> str:
        log.append(f"paren:{m.group(0)}")
        return " "

    # Order matters: gender-paren first (specific), then intern + level
    # (which may live inside parens like "Werkstudent (m/w/d)"), then
    # any remaining parens (locations, contract notes, etc.).
    s = GENDER_PATTERN.sub(_gender_sub, s)
    s = _INTERN_RE.sub(_intern_sub, s)
    s = _SENIORITY_RE.sub(_level_sub, s)
    s = _PARENS_RE.sub(_paren_sub, s)

    # Collapse leftover separators and whitespace before asterisk + prep cleanup
    # so we see clean token boundaries.
    s = _SEPARATORS_RE.sub(" ", s).strip()

    # Asterisk cleanup — both attached ("Verkäufer*") and leading ("* IM VERKAUF").
    if ATTACHED_ASTERISK_PATTERN.search(s):
        log.append("asterisk:attached")
        s = ATTACHED_ASTERISK_PATTERN.sub("", s)
    if LEADING_ASTERISK_PATTERN.match(s):
        log.append("asterisk:leading")
        s = LEADING_ASTERISK_PATTERN.sub("", s)

    # Leading preposition strip — apply iteratively so "im Bereich Group" →
    # "Group" (two prepositions in sequence) collapses correctly.
    while True:
        m = LEADING_PREP_PATTERN.match(s)
        if not m:
            break
        log.append(f"prep:{m.group(0).strip()}")
        s = s[m.end():]

    s = _SEPARATORS_RE.sub(" ", s).strip()

    # Fallback: if the result has no content words (only prepositions /
    # punctuation residue), revert to the original title — bge-m3 will see
    # "Werkstudent" or whatever was originally there and cluster it with peers.
    if not _has_content_word(s):
        log.append("fallback:degenerate")
        s = title.strip()

    return s, log


__all__ = ["strip_title", "SENIORITY_PATTERNS", "GENDER_PATTERN"]
