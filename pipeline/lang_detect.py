r"""Production detector for `requires_languages` per job description.

Public API:
  render_paragraphs(html)        -> list[str]
    Paragraph-preserving rendering: replaces </p>, <br>, <h*> with newline
    boundaries before stripping the rest of the HTML, returns non-empty
    paragraphs.

  detect_paragraph_languages(paragraphs) -> list[(lang, prob, chars)]
    Runs langdetect per paragraph; returns a tuple per paragraph.

  find_language_mentions(text, primary_lang)
                              -> dict[lang_code, dict]
    For each target language with at least one name match in `text`,
    returns {'matches': [(span, snippet)...], 'suppressed': [(span, snippet,
    suppressor)...]}. A match is "suppressed" if a NICE_TO_HAVE modifier
    appears within ±SUPPRESS_WINDOW chars.

  requires_languages(description, primary_lang=None,
                     paragraph_substantive_pct=0.15,
                     paragraph_substantive_min=2)
                              -> set[str] | {'uncertain'}
    The combined detector. Returns a set of ISO 639-1 language codes the
    job requires from the candidate, or {'uncertain'} when the description
    is too short / empty / detect-error.

The detector is fully deterministic. No LLM calls. No API.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Iterable

from langdetect import DetectorFactory, detect_langs
from langdetect.lang_detect_exception import LangDetectException

from lang_vocabulary import (  # noqa: E402  — local module
    LANGUAGE_NAMES,
    NICE_TO_HAVE_MODIFIERS,
    UNIVERSAL_NICE_TO_HAVE_PATTERNS,
)

DetectorFactory.seed = 0  # deterministic langdetect

# Tuneable thresholds (calibrated in 4c against the 30 hand-labels).
SUPPRESS_WINDOW = 80
# Paragraph-level signal effectively DISABLED in v1 (set extreme thresholds).
# 4c validation showed paragraph-level over-fires on EN corporate boilerplate
# (the global "About Us / Apply for this job / Diversity statement" trailers
# common to European JDs), producing 6 FPs against the 30 hand-labels.
# Architectural decision: rely on primary_lang + keyword_pass (with modifier-
# aware suppression) only. Trade-off: misses cases like Kyndryl Case 27 where
# EN was inferred via "senior MNC + substantive non-boilerplate EN content"
# (rule 3) — but those inferences are candidate-side knowledge, not JD
# evidence. Per design-principles.md §4 (Don't be stricter than the source),
# the detector reflects what the JD actually says, not what we'd guess.
# Re-enable by passing kwargs to requires_languages() if a future use case
# requires it.
PARAGRAPH_SUBSTANTIVE_PCT_DEFAULT = 1.01  # never fires (>100% impossible)
PARAGRAPH_SUBSTANTIVE_MIN_DEFAULT = 999
UNCERTAIN_MIN_CHARS = 100
POLLUTED_THRESHOLD = 30_000  # findings.md §11


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

# Replace block-level boundaries with paragraph markers BEFORE stripping HTML.
_BLOCK_BOUNDARY = re.compile(
    r"</p\s*>|<br\s*/?>|</?h[1-6]\s*>|</li\s*>|</?div\s*>",
    re.IGNORECASE,
)
_HTML_TAG = re.compile(r"<[^>]+>")
_WS_RUN = re.compile(r"[ \t]+")


def render_paragraphs(html: str | None) -> list[str]:
    if not html:
        return []
    # Mark paragraph boundaries explicitly
    s = _BLOCK_BOUNDARY.sub("\n\n", html)
    # Strip remaining HTML
    s = _HTML_TAG.sub(" ", s)
    # Decode entities
    s = html_lib.unescape(s)
    # Split on paragraph markers and clean
    paragraphs = []
    for chunk in re.split(r"\n\s*\n+", s):
        cleaned = _WS_RUN.sub(" ", chunk).strip()
        if cleaned:
            paragraphs.append(cleaned)
    return paragraphs


def render_text(html: str | None) -> str:
    """Single-string render (paragraph breaks collapsed into spaces)."""
    return " ".join(render_paragraphs(html))


# ---------------------------------------------------------------------------
# Per-paragraph language detection
# ---------------------------------------------------------------------------

def detect_paragraph_languages(
    paragraphs: Iterable[str],
) -> list[tuple[str | None, float, int]]:
    """For each paragraph, return (primary_lang, primary_prob, chars).

    Paragraphs too short for langdetect (raises LangDetectException) get
    (None, 0.0, chars).
    """
    results = []
    for p in paragraphs:
        chars = len(p)
        try:
            vec = detect_langs(p)
            if vec:
                results.append((vec[0].lang, vec[0].prob, chars))
            else:
                results.append((None, 0.0, chars))
        except LangDetectException:
            results.append((None, 0.0, chars))
    return results


def aggregate_paragraph_langs(
    per_paragraph: list[tuple[str | None, float, int]],
    pct_threshold: float = PARAGRAPH_SUBSTANTIVE_PCT_DEFAULT,
    min_paragraphs: int = PARAGRAPH_SUBSTANTIVE_MIN_DEFAULT,
) -> set[str]:
    """A language is 'substantive' iff it primary-detects in at least
    `min_paragraphs` paragraphs AND covers at least `pct_threshold` of
    the document's char count. Both conditions must hold (avoids one-
    paragraph foreign D&I closer counting as multilingual)."""
    total_chars = sum(c for _, _, c in per_paragraph)
    if total_chars == 0:
        return set()
    by_lang_chars: dict[str, int] = {}
    by_lang_count: dict[str, int] = {}
    for lang, _prob, chars in per_paragraph:
        if lang is None:
            continue
        by_lang_chars[lang] = by_lang_chars.get(lang, 0) + chars
        by_lang_count[lang] = by_lang_count.get(lang, 0) + 1
    substantive = set()
    for lang in by_lang_chars:
        if (by_lang_count[lang] >= min_paragraphs
                and by_lang_chars[lang] / total_chars >= pct_threshold):
            substantive.add(lang)
    return substantive


# ---------------------------------------------------------------------------
# Keyword pass with modifier-aware suppression
# ---------------------------------------------------------------------------

def find_language_mentions(
    text: str,
    primary_lang: str | None,
) -> dict[str, dict]:
    """For each target language with at least one name-match in `text`,
    return matches and suppressions.

    Returns:
        {
          target_lang: {
            'matches':    [(start, end, snippet), ...],   # un-suppressed
            'suppressed': [(start, end, snippet, suppressor_pattern), ...],
          },
          ...
        }

    A match is suppressed if a NICE_TO_HAVE modifier from the source-
    language table (or universal table) appears within ±SUPPRESS_WINDOW
    chars of the language-name match.
    """
    out: dict[str, dict] = {}
    suppressors: list[re.Pattern] = list(UNIVERSAL_NICE_TO_HAVE_PATTERNS)
    if primary_lang and primary_lang in NICE_TO_HAVE_MODIFIERS:
        suppressors.extend(NICE_TO_HAVE_MODIFIERS[primary_lang])

    for target_lang, name_patterns in LANGUAGE_NAMES.items():
        for name_pat in name_patterns:
            for m in name_pat.finditer(text):
                start, end = m.span()
                # Build context window
                ctx_start = max(0, start - SUPPRESS_WINDOW)
                ctx_end = min(len(text), end + SUPPRESS_WINDOW)
                context = text[ctx_start:ctx_end]
                snippet_start = max(0, start - 30)
                snippet_end = min(len(text), end + 30)
                snippet = text[snippet_start:snippet_end].replace("\n", " ").strip()

                # Check if any suppressor fires in the window
                suppressed_by = None
                for s_pat in suppressors:
                    if s_pat.search(context):
                        suppressed_by = s_pat.pattern
                        break

                bucket = out.setdefault(
                    target_lang, {"matches": [], "suppressed": []}
                )
                if suppressed_by:
                    bucket["suppressed"].append((start, end, snippet, suppressed_by))
                else:
                    bucket["matches"].append((start, end, snippet))
    return out


# ---------------------------------------------------------------------------
# The combined detector
# ---------------------------------------------------------------------------

def requires_languages(
    description: str | None,
    primary_lang: str | None = None,
    paragraph_substantive_pct: float = PARAGRAPH_SUBSTANTIVE_PCT_DEFAULT,
    paragraph_substantive_min: int = PARAGRAPH_SUBSTANTIVE_MIN_DEFAULT,
) -> set[str]:
    """Return the set of languages this job requires from the candidate.

    Returns {'uncertain'} when the input is empty, polluted (>=30k chars),
    or otherwise undeterminable.

    Combines three signals:
      1. The JD's primary detection language (rule 1).
      2. Languages that are substantive at paragraph level (rule 1 refined).
      3. Languages explicitly mentioned in the JD via name-match,
         not suppressed by a nice-to-have modifier (rule 2).

    Per design-principles.md §4 ("Don't be stricter than the source"),
    suppressed mentions are NOT added.
    """
    paragraphs = render_paragraphs(description)
    full = " ".join(paragraphs)
    chars = len(full)

    if chars < UNCERTAIN_MIN_CHARS:
        return {"uncertain"}
    if chars >= POLLUTED_THRESHOLD:
        return {"uncertain"}

    # Determine primary_lang from full text if not provided
    if primary_lang is None:
        try:
            primary_lang = detect_langs(full)[0].lang
        except LangDetectException:
            return {"uncertain"}
        except IndexError:
            return {"uncertain"}

    result = {primary_lang}

    # Paragraph-level signal — skipped entirely when thresholds are
    # unreachable (>=1.0 pct or >=999 min). Saves ~30 langdetect calls per
    # record (~660k total skipped on the 22.5k corpus).
    if paragraph_substantive_pct < 1.0 and paragraph_substantive_min < 999:
        per_paragraph = detect_paragraph_languages(paragraphs)
        result |= aggregate_paragraph_langs(
            per_paragraph,
            pct_threshold=paragraph_substantive_pct,
            min_paragraphs=paragraph_substantive_min,
        )

    mentions = find_language_mentions(full, primary_lang)
    for lang, bucket in mentions.items():
        if bucket["matches"]:
            result.add(lang)

    return result


# ---------------------------------------------------------------------------
# CLI sanity prints
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    samples = [
        ("Pure German job",
         "Wir suchen einen Quality Assurance Spezialisten. "
         "Sehr gute Deutschkenntnisse erforderlich."),
        ("DE+EN required (Airbus pattern)",
         "Verhandlungssichere Deutsch- und Englischkenntnisse. "
         "Abgeschlossenes Staatsexamen."),
        ("DE with EN as 'wünschenswert' (should NOT add en)",
         "Sehr gute Deutschkenntnisse erforderlich. "
         "Wünschenswerte Zusatzkenntnisse: Sehr gute Englischkenntnisse."),
        ("Czech + basic English",
         "Hledáme parťáky do Wolt Marketu. "
         "Umíš plynule česky (B2/C1). Máš základy angličtiny."),
        ("EN-only MNC",
         "We are looking for a Senior Account Manager. "
         "Excellent communication skills in English. Based in Paris."),
        ("Empty stub",
         "Job Description"),
    ]
    for name, desc in samples:
        result = requires_languages(desc)
        print(f"  {name}: {sorted(result)}")
