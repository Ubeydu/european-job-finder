"""Phase 2 — years-of-experience extraction from a job description.

Public API:
  render_text(html)              -> str
  extract_years(html, primary_lang) -> dict

The extractor:
  1. Renders the HTML description to plain text.
  2. Picks the language pattern set (EN or DE in increment 1; uncertain → no extraction).
  3. Runs the year-number regex; for each match builds a context window.
  4. Classifies each match: umbrella vs sub, required vs preferred; drops internships.
  5. For the years-filter signal, takes MAX over (required) matches' value_lo
     — multiple year-statements in a JD bind as AND requirements (the
     candidate must clear all stated bars), so the largest stated floor is
     the binding one. The match with the largest value_lo defines both
     `min` and `max` (the same match's value_hi). Calibration evidence:
     EN borderline cases 21/23/26 — taking min over umbrellas was strictly
     looser than the source ("don't be stricter than the source" cuts both
     ways: it also means don't be looser).
  6. `role_specific` becomes informational only — True iff the binding
     match was sub-classified rather than umbrella. Does not change the
     value of `min`/`max`.
  7. Returns the structured shape agreed in docs/analysis-plan.md §2.

Polluted records (per findings.md §11) and empty descriptions are handled by
the caller; this function assumes a non-empty rendered text and only short-
circuits on missing inputs.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Optional

from years_vocabulary import (
    LANGS,
    SUB_LOOKAHEAD,
    UMBRELLA_LOOKAHEAD,
    UMBRELLA_LOOKBEHIND,
    SPLIT_LOOKBACK,
    MODIFIER_WINDOW,
    MODIFIER_CHAIN_GAP,
    INTERNSHIP_WINDOW,
    EXCLUDE_WINDOW,
    UPPER_BOUND_LOOKBEHIND,
    MAX_PLAUSIBLE_YEARS,
)

_HTML_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def _collect_marker_hits(text: str, win_start: int, win_end: int,
                         patterns: list, klass: str) -> list[tuple]:
    """Find every (start, end, klass) marker hit in text[win_start:win_end].

    Positions are absolute (offsets into the full text), to make distance
    comparisons across pre/post windows trivial in `_classify_modality`.
    """
    hits: list[tuple] = []
    chunk = text[win_start:win_end]
    for p in patterns:
        for mm in re.finditer(p, chunk, re.IGNORECASE):
            hits.append((win_start + mm.start(), win_start + mm.end(), klass))
    return hits


def _classify_modality(text: str, year_start: int, year_end: int,
                       lang: dict) -> str:
    """Position-aware modality classifier (replaces the prior global-flag rule).

    Rules in priority order:
      1. **Parenthesized post-match qualifier (sentence-scope)** — a marker
         hit immediately wrapped in `(...)` in the post-match window
         overrides everything. HR convention: "...mínima de 4 anos
         (preferencial)" / "Experiencia 3 años (Esencial)" — the
         parenthesized qualifier scopes over the whole preceding clause,
         not just the nearest token.
      2. **Proximity** — among all pref/req marker hits in the ±MODIFIER_WINDOW
         around the year-number, the closest by absolute distance to the
         year-match wins as the base modality.
      3. **Chain-scope override** — when the closest is a *required* marker
         in the pre-window, AND a *preferred* marker hit lies immediately
         before it (within MODIFIER_CHAIN_GAP chars, with no other marker
         between), the pref qualifier scopes over the req → preferred wins.
         Captures "ideally at-least N years" / "dans l'idéal au moins N ans"
         constructions where the pref-then-req chain reads as one preferred
         clause.

    Default (no markers in window): required. Unqualified year-statements in
    JDs are HR-default-required (existing v1+v2 calibration).
    """
    win_start = max(0, year_start - MODIFIER_WINDOW)
    win_end = min(len(text), year_end + MODIFIER_WINDOW)

    pref_hits = _collect_marker_hits(text, win_start, win_end,
                                     lang["preferred_markers"], "pref")
    req_hits = _collect_marker_hits(text, win_start, win_end,
                                    lang["required_markers"], "req")

    if not pref_hits and not req_hits:
        return "required"

    # Rule 1 — parenthesized post-window qualifier wins.
    # Pref-parenthesized → preferred; req-parenthesized → required.
    # Check pref first: a parenthesized pref overrides any nearer req.
    for hits, decision in ((pref_hits, "preferred"), (req_hits, "required")):
        for h_start, h_end, _ in hits:
            if h_start < year_end:
                continue  # post-match only
            ch_before = text[h_start - 1] if h_start > 0 else ""
            ch_after = text[h_end] if h_end < len(text) else ""
            if ch_before == "(" and ch_after == ")":
                return decision

    # Rule 2 — closest marker by absolute distance to the year-match.
    def _dist(h: tuple) -> int:
        h_start, h_end, _ = h
        if h_end <= year_start:
            return year_start - h_end       # pre-window
        if h_start >= year_end:
            return h_start - year_end       # post-window
        return 0                            # overlapping (rare)

    all_hits = sorted(pref_hits + req_hits, key=lambda h: h[0])
    closest = min(all_hits, key=_dist)

    # Rule 3 — chain-scope when closest is a pre-window req with an
    # immediately-preceding pref (no other marker between, and no
    # sentence-boundary separating them).
    if closest[2] == "req" and closest[1] <= year_start:
        for ph in pref_hits:
            ph_start, ph_end, _ = ph
            if ph_end > closest[0]:
                continue  # pref must come before the req
            gap = closest[0] - ph_end
            if gap < 0 or gap > MODIFIER_CHAIN_GAP:
                continue
            # Sentence boundary breaks the chain: a period, semicolon,
            # bullet marker, or newline between pref and req means the
            # pref qualifies the prior clause, not the following req.
            between_text = text[ph_end:closest[0]]
            if re.search(r"[.;\n•·]", between_text):
                continue
            # No other marker between pref end and req start
            blockers = [h for h in all_hits
                        if h[0] >= ph_end and h[1] <= closest[0]]
            if not blockers:
                return "preferred"
        return "required"

    return "preferred" if closest[2] == "pref" else "required"


def render_text(html: str | None) -> str:
    """Strip HTML tags, collapse whitespace, unescape entities."""
    if not html:
        return ""
    return _WS.sub(" ", html_lib.unescape(_HTML_TAG.sub(" ", html))).strip()


def is_internship_title(title: str | None, primary_lang: str | None) -> bool:
    """Check whether a job title contains an internship/apprenticeship keyword.

    Used by the scan layer for a title-side internship override (Case 95 PT
    `Estágio Extracurricular...`, Case 60 NL `MBO Stage...`): some listings
    have titles that clearly mark the role as internship even when the
    listing-API `seniority` enum wasn't set to `internship`. The title is the
    second-most-reliable internship signal after the listing seniority itself.

    Re-uses the language's existing `internship_markers` regex list, so
    keyword coverage stays in sync with the description-side internship
    drop in `_classify_match`.
    """
    if not title or not primary_lang:
        return False
    lang = LANGS.get(primary_lang)
    if not lang:
        return False
    return any(re.search(p, title, re.IGNORECASE)
               for p in lang["internship_markers"])


def _classify_match(text: str, m: re.Match, lang: dict) -> dict:
    """Classify a single year-match. Returns {kind, modality, internship,
    excluded, upper_bound}.

    `excluded=True` means the surrounding context indicates the number is NOT
    a candidate-experience requirement (age, training-program duration,
    company-tenure boast, benefits cadence). Caller should drop the match.
    `upper_bound=True` means the number is a CEILING (Maximum N), not a floor;
    the aggregator handles these in a separate path (P11 / findings.md §15).
    """
    start, end = m.span()

    look_behind_split = text[max(0, start - SPLIT_LOOKBACK):start]
    look_ahead_sub = text[end:end + SUB_LOOKAHEAD]
    look_ahead_umb = text[end:end + UMBRELLA_LOOKAHEAD]
    look_behind_umb = text[max(0, start - UMBRELLA_LOOKBEHIND):start]
    intern_window = text[max(0, start - INTERNSHIP_WINDOW):end + INTERNSHIP_WINDOW]
    exclude_window = text[max(0, start - EXCLUDE_WINDOW):end + EXCLUDE_WINDOW]
    upper_window = text[max(0, start - UPPER_BOUND_LOOKBEHIND):start]

    excluded = any(re.search(p, exclude_window, re.IGNORECASE)
                   for p in lang.get("exclude_markers", []))

    upper_bound = any(re.search(p, upper_window, re.IGNORECASE)
                      for p in lang.get("upper_bound_markers", []))

    intern = any(re.search(p, intern_window, re.IGNORECASE)
                 for p in lang["internship_markers"])

    split_before = any(re.search(p, look_behind_split, re.IGNORECASE)
                       for p in lang["split_connectors"])

    sub_after = any(re.search(p, look_ahead_sub, re.IGNORECASE)
                    for p in lang["sub_preps"])

    umbrella_after = any(re.search(p, look_ahead_umb, re.IGNORECASE)
                         for p in lang["umbrella_nouns"])

    umbrella_before = any(re.search(p, look_behind_umb, re.IGNORECASE)
                          for p in lang["umbrella_nouns"])

    if split_before:
        kind = "sub"
    elif umbrella_after or umbrella_before:
        kind = "umbrella"
    elif sub_after:
        kind = "sub"
    else:
        # Bare "X years" with nothing distinctive nearby → umbrella by default.
        # HR shorthand: "X years" inside a role posting reads as
        # "X years of this kind of work" (Principle 14).
        kind = "umbrella"

    modality = _classify_modality(text, start, end, lang)

    return {
        "kind": kind, "modality": modality,
        "internship": intern, "excluded": excluded,
        "upper_bound": upper_bound,
    }


def extract_years(description_html: str | None, primary_lang: Optional[str]) -> dict:
    """Extract the years-of-experience requirement from a job description.

    Returns:
        {
          "min": int | None,
          "max": int | None,
          "role_specific": bool,
          "lang_used": str | None,
          "all_matches": [
              {"value_lo": int, "value_hi": int|None,
               "kind": "umbrella"|"sub",
               "modality": "required"|"preferred",
               "upper_bound": bool,
               "context": str},
              ...
          ],
        }

    P11 — upper-bound semantics: matches preceded by a ceiling marker
    ("Maximaal N jaar" / "Maximum N years" / etc., per
    `LANG.upper_bound_markers`) are aggregated separately. The tightest
    ceiling becomes `max`; if no floor matches exist, `min` stays None
    (the JD didn't state a floor — `min=null` honours
    design-principles §4 "don't be stricter than the source").
    """
    out: dict = {
        "min": None,
        "max": None,
        "role_specific": False,
        "lang_used": None,
        "all_matches": [],
    }

    if not description_html or not primary_lang:
        return out

    lang = LANGS.get(primary_lang)
    if not lang:
        return out

    out["lang_used"] = lang["code"]
    text = render_text(description_html)
    if not text:
        return out

    matches: list[dict] = []
    for m in lang["year_pattern"].finditer(text):
        lo = int(m.group("lo"))
        hi_raw = m.group("hi")
        hi = int(hi_raw) if hi_raw else None

        # Hard upper bound — no real JD requires 30+ years. Backstops the
        # company-tenure tail (50/70/90 years) when exclude_markers miss.
        if lo > MAX_PLAUSIBLE_YEARS:
            continue

        signals = _classify_match(text, m, lang)
        if signals["internship"] or signals["excluded"]:
            continue

        cstart = max(0, m.start() - 40)
        cend = min(len(text), m.end() + 40)
        matches.append({
            "value_lo": lo,
            "value_hi": hi,
            "kind": signals["kind"],
            "modality": signals["modality"],
            "upper_bound": signals["upper_bound"],
            "context": text[cstart:cend],
        })

    out["all_matches"] = matches

    required = [x for x in matches if x["modality"] == "required"]
    floors   = [x for x in required if not x["upper_bound"]]
    ceilings = [x for x in required if     x["upper_bound"]]

    if floors:
        # Take the match with the largest value_lo as binding. Tie-breaker:
        # prefer the one with a defined value_hi (range over open bound).
        def _binding_key(m: dict) -> tuple:
            hi = m.get("value_hi")
            return (m["value_lo"], hi if hi is not None else -1)

        binding = max(floors, key=_binding_key)
        out["min"] = binding["value_lo"]
        out["max"] = binding["value_hi"]
        out["role_specific"] = (binding["kind"] == "sub")

    if ceilings:
        # Tightest ceiling wins (smallest cap = most restrictive AND-stack).
        # When mixed with a floor, the ceiling overrides max if it's stricter
        # than the floor's value_hi (or fills it in if value_hi is None).
        tightest = min(ceilings, key=lambda m: m["value_lo"])
        cap = tightest["value_lo"]
        if out["max"] is None or cap < out["max"]:
            out["max"] = cap
        # Ceiling-only: min stays None.

    return out
