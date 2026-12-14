# ChatGPT review prompt — multilingual language-requirement vocabulary

**Use:** Open ChatGPT in your browser. Upload the file `pipeline/lang_vocabulary.py` along with this prompt. Paste the prompt as your message. Save ChatGPT's reply (or a download/copy of it) and paste it back into the Claude session for me to integrate.

---

## Prompt to paste into ChatGPT

You are an expert in European language morphology and recruitment-text conventions. I'm building a deterministic detector for the question *"which languages does this job posting require from a candidate?"* — runtime is plain Python regex, no LLM, applied to ~22,000 European job descriptions.

I've attached `lang_vocabulary.py`, which contains two regex tables for 21 EU/EEA/CH/UK official languages:

1. `_LANGUAGE_NAMES_RAW` — for each TARGET language code, regex patterns matching the language's *name* as written across any source language. Inflected languages use `\bSTEM\w*\b` stems to catch declined forms.
2. `NICE_TO_HAVE_MODIFIERS_BY_SOURCE` — per SOURCE language code (the JD's primary language), regex patterns indicating "this language is a plus / advantageous / not strictly required". A language mention found within ~80 chars of a nice-to-have modifier is suppressed from the required set.

The detector logic is: **a language mention is treated as DEFAULT-REQUIRED unless suppressed by a nearby nice-to-have modifier.** I deliberately do not enumerate "required" modifiers — the default-required framing avoids the explosion of "X required" phrasings across 21 languages. The nice-to-have suppression list is the load-bearing piece.

The author's confidence tiers:
- HIGH: en, de, fr, es, it, pt, nl
- MEDIUM: pl, cs, sk, hu, el, ro
- LOW: sv, da, no, fi, sl, hr, bg, et

LOW-tier entries are seeded from general knowledge and may have gaps. The author specifically wants you to find them.

### Please produce a structured review with these four sections:

**§1 — Errors and false-positive risks.** For each language code (1 line per language max if no issues), call out:
- Patterns that match too eagerly (e.g., a stem that overlaps with unrelated common words in that language)
- Patterns where the inflectional stem `\w*` would over-match
- Patterns that conflate two different languages (e.g., the file already flags Slovak/Slovenian overlap on `\bsloven`)

**§2 — Missing language-name patterns.** For each target language, list any common ways a JD in any source language refers to that target language that are NOT covered. Focus especially on:
- LOW-tier source languages (sv/da/no/fi/sl/hr/bg/et) referring to other languages — these are most likely to have gaps
- Common JD phrasings like "X language", "knowledge of X", "fluent in X" — the patterns we actually need to match the language *name* portion of those

**§3 — Missing nice-to-have modifiers.** For each source language code, list any common JD phrases that mean "X is a plus / nice-to-have / not required" but aren't yet in the table. Examples in HIGH-tier languages I might have missed are also welcome. Specifically check:
- LOW-tier source languages — do you know real "X is preferred / X is appreciated" phrasings?
- Phrases that include negation: "not required but...", "no obligation to know..." etc.
- Phrases with quantifiers: "basic level only", "rudimentary"

**§4 — Confidence-tier reassessment.** For each language, give a one-line judgment:
- "Looks solid" — no obvious gaps
- "Add patterns: [list]" — vocabulary-expansion needed
- "Risky pattern: [pattern] — [reason]" — false-positive risk

### Output format

For each section, return a Python-importable dict or list, keyed by ISO 639-1 code, that I can merge with my tables. Wrap each section in a fenced code block. Example:

```python
# §2 additions to LANGUAGE_NAMES
ADDITIONS_LANGUAGE_NAMES = {
    "en": [
        r"\b...\b",  # comment explaining the pattern
    ],
    ...
}
```

### Constraints

- Do **not** rewrite my existing patterns unless you flag them as broken first. Add to them.
- If you suggest a pattern with high false-positive risk, say so explicitly.
- Be honest if you don't know a language well enough to add. Better to say "no additions for `et`, vocabulary outside my confidence" than to invent.
- No need to verify the HIGH-tier languages exhaustively unless you spot something concrete.
- Keep regex compatible with Python's `re` module (`re.IGNORECASE | re.UNICODE`).

Thank you. Begin with §1.
