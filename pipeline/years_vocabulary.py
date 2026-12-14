"""Multilingual phrasebook for years-of-experience extraction (Phase 2).

Increment 1 scope: EN + DE patterns only. Increments 2+ add fr/es/it/nl/pl/cs/
hu/pt/ro based on what the EN+DE pilot scan reveals about coverage.

Per language we provide:
  year_pattern        compiled regex with named groups (lo, lo_plus, hi, hi_plus).
                      Matches "X years" / "X-Y years" / "X+ years" forms.
  umbrella_nouns      noun tokens; presence after the year-noun → umbrella.
                      ("experience", "Berufserfahrung", "Erfahrung").
  sub_preps           prepositions that introduce a tech/skill complement → sub.
                      ("with X", "in X", "of X" but not "of experience").
  split_connectors    connectors that explicitly split umbrella(left) + sub(right).
                      ("including", "of which", "davon", "darunter").
  required_markers    modifier keywords for required ("at least", "minimum",
                      "mindestens", "erforderlich").
  preferred_markers   modifier keywords for preferred ("ideally", "nice to have",
                      "wünschenswert", "von Vorteil"). Always present in the
                      lang_vocabulary NICE_TO_HAVE set; replicated here so the
                      years extractor stays free of language-detection deps.
  internship_markers  drop the year-match entirely if these appear nearby
                      ("internship", "Praktikum"). Per Phase 2 settled rule:
                      internships do not count as "years of experience".

The extractor (pipeline/years_extract.py) reads this module and dispatches by
the per-record `primary_lang` already computed in Phase 1.
"""
from __future__ import annotations

import re

# Window sizes (chars). Calibrated empirically; revisited in increment 4.
SUB_LOOKAHEAD = 30          # how far after the year-noun for a SUB_PREP
UMBRELLA_LOOKAHEAD = 35     # how far after the year-noun for an UMBRELLA_NOUN
UMBRELLA_LOOKBEHIND = 35    # how far before the year-number for an UMBRELLA_NOUN
SPLIT_LOOKBACK = 20         # how far before the year-noun for a SPLIT_CONNECTOR
MODIFIER_WINDOW = 80        # ± window for required/preferred classification
MODIFIER_CHAIN_GAP = 10     # max chars between adjacent pref→req markers for chain-scope rule
INTERNSHIP_WINDOW = 60      # ± window for internship drop
EXCLUDE_WINDOW = 25         # ± window for age/duration/tenure/cadence exclusion
UPPER_BOUND_LOOKBEHIND = 25 # chars before the digit for upper-bound markers (P11)
MAX_PLAUSIBLE_YEARS = 25    # hard upper bound; drops company-tenure tail (50/70/90)


EN = {
    "code": "en",
    # "5 years" / "5+ years" / "3-5 years" / "3 to 5 years"
    # Lookbehind `(?<![\d,.])` skips the second digit in decimals like "3,5" /
    # "1.5 years" — would otherwise mis-extract as `5 years`.
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:to|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+years?\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bexperience\b",
        r"\bprofessional\s+experience\b",
        r"\bwork(?:ing)?\s+experience\b",
        r"\bof\s+experience\b",
        r"\bin\s+(?:the\s+)?(?:industry|field|role|profession)\b",
    ],
    "sub_preps": [
        r"\bwith\s+\w",
        r"\bin\s+(?!the\s+(?:industry|field|role|profession)\b)\w",
        r"\bof\s+(?!experience\b)\w",
        r"\busing\s+\w",
        r"\bon\s+\w",
    ],
    "split_connectors": [
        r"\bincluding\b",
        r"\bof\s+which\b",
        r"\bwith\s+at\s+least\b",
        r"\bamong\s+(?:them|which)\b",
    ],
    "required_markers": [
        r"\brequired\b", r"\bmust\s+have\b", r"\bminimum\b", r"\bmin\.?\s",
        r"\bat\s+least\b", r"\bmandatory\b", r"\bessential\b",
    ],
    "preferred_markers": [
        r"\bpreferred\b", r"\bideally\b", r"\bnice\s+to\s+have\b",
        r"\bplus\b", r"\bbonus\b", r"\bdesirable\b", r"\bdesired\b",
        r"\bwould\s+be\s+(?:great|nice|a\s+plus)\b",
    ],
    "internship_markers": [
        r"\binternship\b", r"\binterns?\b", r"\bplacement\b", r"\btrainee\b",
    ],
    # Phrases that, if present in EXCLUDE_WINDOW chars around the year-match,
    # disqualify the match. Calibration evidence in scan-v1 spot-checks:
    #   age       — "at least 18 years old", "of age"
    #   duration  — phrase-specific only ("X-year program/degree/training")
    #   tenure    — "we've been growing for 90 years" (company-tenure boast)
    #   cadence   — "every 2 years" (benefits boilerplate)
    "exclude_markers": [
        # age
        r"\bold\b", r"\bof\s+age\b", r"\bage\s+of\b",
        # duration (phrase-specific)
        r"\b\d+[- ]?year\s+(?:program|programme|degree|course|apprenticeship|study|training|contract)\b",
        r"\binternship\s+lasting\b", r"\blasting\s+\d+\s+years?\b",
        # tenure (company-self)
        r"\bwe(?:'ve|\s+have)\s+been\b", r"\bfor\s+(?:over\s+|more\s+than\s+)?\d",
        r"\bsince\s+\d{4}\b", r"\bfounded\b", r"\bcelebrat\w+\b",
        r"\b(?:our|its)\s+\d+(?:st|nd|rd|th)?\s+year\b",
        # cadence / benefits
        r"\bevery\b", r"\bonce\s+(?:every|per)\b", r"\bvesting\b",
        r"\bsabbatical\b", r"\bguarantee\b", r"\bwarranty\b",
    ],
    # P11 — phrases that mark the year-number as a CEILING (Maximum N) rather
    # than a floor (Minimum N). Detected in UPPER_BOUND_LOOKBEHIND chars
    # before the digit; flips aggregator semantics (min stays None, max=N).
    "upper_bound_markers": [
        r"\bmax(?:imum)?\b", r"\bup\s+to\b", r"\bno\s+more\s+than\b",
        r"\bat\s+most\b",
    ],
}

DE = {
    "code": "de",
    # "5 Jahre" / "5+ Jahre" / "5-7 Jahre" / "5-jährige" / "5jähriger"
    # The trailing alternation "Jahren?|jährig\w*" covers both noun and adjective forms.
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:bis|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"[\s-]*(?:Jahren?|jährig\w*)\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bberufserfahrung\b",
        r"\beinschlägige?r?\s+(?:berufs)?erfahrung\b",
        r"\barbeitserfahrung\b",
        r"\berfahrung\b",
        r"\bpraxiserfahrung\b",
        r"\bpraxis\b",
        r"\btätigkeit\b",
    ],
    "sub_preps": [
        r"\bmit\s+\w",
        r"\bin\s+(?!der\s+|dem\s+|den\s+)\w",
        r"\bbei\s+\w",
    ],
    "split_connectors": [
        r"\bdavon\b", r"\bdarunter\b", r"\bwobei\b",
        r"\beinschließlich\b",
    ],
    "required_markers": [
        r"\bmindestens\b", r"\berforderlich\b", r"\bvoraussetzung\b",
        r"\bmuss\b", r"\bnotwendig\b", r"\bzwingend\b",
    ],
    "preferred_markers": [
        r"\bwünschenswert\b", r"\bvorteilhaft\b", r"\bidealerweise\b",
        r"\bvon\s+vorteil\b", r"\bgerne\b", r"\bplus\b",
    ],
    "internship_markers": [
        r"\bpraktikum\b", r"\bpraktikant\w*\b", r"\bwerkstudent\w*\b",
        r"\btrainee\b",
    ],
    # See EN.exclude_markers comment. DE specifics:
    #   age       — "mindestens 18 Jahre alt", "ab 18 Jahren", "Jugendarbeitsschutz"
    #   duration  — "Studiendauer", "Regelstudiendauer", "X-jähriges Studium/Ausbildung"
    #               Bare "Studium"/"Ausbildung" is NOT a marker because legit JDs
    #               combine them with experience: "vergleichbare Ausbildung 2-3
    #               Jahre Berufserfahrung". Phrase-specific patterns only.
    #   tenure    — "wir sind seit", "über X Jahre Markterfahrung"
    #   cadence   — "alle 2 Jahre"
    "exclude_markers": [
        # age
        r"\balt\b", r"\bMindestalter\b", r"\bJugendarbeitsschutz\w*\b",
        r"\bab\s+\d{1,2}\s+Jahren?\b",
        # duration / training-program length (phrase-specific only)
        r"\b(?:Studien|Ausbildungs|Probe|Vertrags)dauer\b",
        r"\bRegelstudien?dauer\b",
        r"\bDauer\s+(?:von\s+)?\d+\s+Jahren?\b",
        # Compound-noun-tolerant: covers Berufsausbildung, Fachausbildung,
        # Hochschulstudium, etc. via the \w* prefix on each noun option (P2).
        r"\d+[\s-]?j(?:a|ä)hrig\w*\s+\w*(?:Studium|Ausbildung|Lehre|Programm|Praktikum|Trainee|Studiengang)\b",
        r"\b\w*(?:Studium|Ausbildung|Lehre)\s+(?:dauert|läuft)\s+\d+\s+Jahren?\b",
        # tenure (company-self)
        r"\bseit\s+(?:über\s+|mehr\s+als\s+)?\d", r"\bgegründet\b",
        r"\büber\s+\d+\s+Jahren?\s+(?:Erfahrung|Markterfahrung|im\s+Markt)\b",
        r"\bwir\s+sind\s+seit\b", r"\bfeier\w*\b",
        # cadence / benefits
        r"\balle\s+\d+\s+Jahre\b", r"\bjedes\s+\d+",
    ],
    "upper_bound_markers": [
        r"\bmaximal\b", r"\bmax\.?\b", r"\bhöchstens\b", r"\bbis\s+zu\b",
        r"\bnicht\s+mehr\s+als\b",
    ],
}


FR = {
    "code": "fr",
    # "5 ans" / "5+ ans" / "3 à 5 ans" / "5 années"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:à|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+(?:ans|années?)\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bexpérience\s+(?:professionnelle|pro\.|de\s+travail)\b",
        r"\bexpérience\b",
        r"\bd['’]expérience\b",
    ],
    "sub_preps": [
        r"\bavec\s+\w", r"\bdans\s+(?!le\s+|la\s+|les\s+|l['’])\w",
        r"\bsur\s+\w", r"\bde\s+(?!l['’]expérience\b)\w",
    ],
    "split_connectors": [
        r"\bdont\b", r"\by\s+compris\b", r"\bincluant\b",
    ],
    "required_markers": [
        r"\brequis\w*\b", r"\bobligatoire\b", r"\bminimum\b",
        r"\bau\s+moins\b", r"\bnécessaire\b", r"\bexigée?\b",
    ],
    "preferred_markers": [
        r"\bpréféré\w*\b", r"\bidéalement\b", r"\bun\s+plus\b",
        r"\bsouhaitable\b", r"\bsouhaité\w*\b", r"\bapprécié\w*\b",
        r"\bbonus\b",
        # P5 — noun-phrase variant of `idéalement` (Allianz Patrimoine FR
        # template, v1 Case 7 + v2 Cases 25, 27)
        r"\bdans\s+l['’]idéal\b",
    ],
    "internship_markers": [
        r"\bstage\b", r"\bstagiaire\b", r"\balternance\b", r"\balternant\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bâge\b", r"\bâgé\w*\b", r"\bavoir\s+\d+\s+ans\b",
        # duration
        r"\bdurée\s+(?:de\s+|du\s+)?\d+\s+ans?\b",
        r"\bcontrat\s+de\s+\d+\s+ans?\b",
        r"\bformation\s+(?:de\s+|sur\s+)?\d+\s+ans?\b",
        # tenure
        r"\bdepuis\s+(?:plus\s+de\s+)?\d", r"\bfondée?\b",
        r"\bcélèbr\w+\b", r"\bplus\s+de\s+\d+\s+ans\s+d['’]existence\b",
        # cadence
        r"\btous\s+les\s+\d+\s+ans\b", r"\bchaque\s+\d+",
        r"\bgarantie\b",
    ],
    "upper_bound_markers": [
        r"\bmaximum\b", r"\bmax\.?\b", r"\bjusqu['’]à\b",
        r"\bau\s+plus\b", r"\bpas\s+plus\s+de\b",
    ],
}

ES = {
    "code": "es",
    # "5 años" / "5+ años" / "3 a 5 años"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:a|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+años?\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bexperiencia\s+(?:profesional|laboral)\b",
        r"\bexperiencia\b",
        r"\bde\s+experiencia\b",
    ],
    "sub_preps": [
        r"\bcon\s+\w", r"\ben\s+(?!el\s+|la\s+|los\s+|las\s+)\w",
        r"\bcomo\s+\w",
    ],
    "split_connectors": [
        r"\bincluyendo\b", r"\bde\s+los\s+(?:cuales|que)\b",
    ],
    "required_markers": [
        r"\brequerid\w*\b", r"\bobligatori\w*\b", r"\bmínim\w*\b",
        r"\bal\s+menos\b", r"\bnecesari\w*\b", r"\bimprescindible\b",
        r"\bindispensable\b",
    ],
    "preferred_markers": [
        r"\bpreferid\w*\b", r"\bidealmente\b", r"\bdeseable\b",
        r"\bvalorable\b", r"\bse\s+valorará\b", r"\bun\s+plus\b",
    ],
    "internship_markers": [
        r"\bbecari\w*\b", r"\bpráctic\w*\b", r"\bpasantía\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bedad\b", r"\bmayor\s+de\s+\d+\s+años?\b",
        r"\btener\s+\d+\s+años?\b",
        # duration
        r"\bduración\s+(?:de\s+)?\d+\s+años?\b",
        r"\bcontrato\s+de\s+\d+\s+años?\b",
        r"\bformación\s+de\s+\d+\s+años?\b",
        # tenure
        r"\bdesde\s+(?:hace\s+)?\d", r"\bfundad\w*\b",
        r"\bmás\s+de\s+\d+\s+años?\s+(?:en\s+el\s+mercado|de\s+experiencia\s+como\s+empresa)\b",
        # cadence
        r"\bcada\s+\d+\s+años?\b", r"\bgarantía\b",
    ],
    "upper_bound_markers": [
        r"\bmáximo\b", r"\bmáx\.?\b", r"\bhasta\b",
        r"\bno\s+más\s+de\b", r"\ba\s+lo\s+sumo\b",
    ],
}

IT = {
    "code": "it",
    # "5 anni" / "5+ anni" / "3 a 5 anni"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:a|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+anni?\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\besperienza\s+(?:professionale|lavorativa)\b",
        r"\besperienza\b",
        r"\bdi\s+esperienza\b",
    ],
    "sub_preps": [
        r"\bcon\s+\w", r"\bin\s+(?!il\s+|la\s+|i\s+|gli\s+|le\s+)\w",
        r"\bcome\s+\w", r"\bsu\s+\w",
    ],
    "split_connectors": [
        r"\bdi\s+cui\b", r"\bcompreso\b", r"\binclusi\w*\b",
    ],
    "required_markers": [
        r"\brichiest\w*\b", r"\bobbligatori\w*\b", r"\bminim\w*\b",
        r"\balmeno\b", r"\bnecessari\w*\b", r"\bessenziale\b",
        r"\bindispensabile\b",
    ],
    "preferred_markers": [
        r"\bpreferibilmente\b", r"\bidealmente\b", r"\bgradit\w*\b",
        r"\bcostituirà\s+un\s+plus\b", r"\bplus\b",
    ],
    "internship_markers": [
        r"\btirocini\w*\b", r"\bstage\b", r"\bapprendistat\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\betà\b", r"\bavere\s+\d+\s+anni\b", r"\bdi\s+età\b",
        # duration
        r"\bdurata\s+(?:di\s+)?\d+\s+anni\b",
        r"\bcontratto\s+(?:di\s+|della\s+durata\s+di\s+)\d+\s+anni\b",
        r"\bformazione\s+di\s+\d+\s+anni\b",
        # tenure
        r"\bda\s+(?:oltre\s+|più\s+di\s+)?\d+\s+anni\b", r"\bfondat\w*\b",
        # cadence
        r"\bogni\s+\d+\s+anni\b", r"\bgaranzia\b",
    ],
    "upper_bound_markers": [
        r"\bmassimo\b", r"\bmax\.?\b", r"\bfino\s+a\b",
        r"\bnon\s+(?:più|oltre)\s+di\b", r"\bal\s+massimo\b",
    ],
}

NL = {
    "code": "nl",
    # "5 jaar" / "5+ jaar" / "3-5 jaar"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:tot|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+jaar\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bwerkervaring\b", r"\bberoepservaring\b", r"\bervaring\b",
    ],
    "sub_preps": [
        r"\bmet\s+\w", r"\bin\s+(?!de\s+|het\s+)\w", r"\bals\s+\w",
    ],
    "split_connectors": [
        r"\bwaarvan\b", r"\binclusief\b",
    ],
    "required_markers": [
        r"\bvereist\b", r"\bverplicht\b", r"\bminimaal\b", r"\bminstens\b",
        r"\bnodig\b", r"\bnoodzakelijk\b",
    ],
    "preferred_markers": [
        r"\bbij\s+voorkeur\b", r"\bideaal\b", r"\been\s+plus\b",
        r"\bgewenst\b", r"\bpré\b", r"\bpre\b",
    ],
    "internship_markers": [
        r"\bstage\b", r"\bstagiair\w*\b", r"\bleerling\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\boud\b", r"\bleeftijd\b", r"\bminstens\s+\d+\s+jaar\s+oud\b",
        # duration
        r"\bduur\s+(?:van\s+)?\d+\s+jaar\b",
        r"\bcontract\s+(?:van\s+|voor\s+)\d+\s+jaar\b",
        r"\bopleiding\s+van\s+\d+\s+jaar\b",
        # tenure
        r"\bal\s+\d+\s+jaar\s+(?:actief|bestaand)\b", r"\bopgericht\b",
        r"\bsinds\s+\d", r"\bvieren?\s+wij\b",
        # cadence
        r"\belke\s+\d+\s+jaar\b", r"\bgarantie\b",
    ],
    "upper_bound_markers": [
        r"\bmaximaal\b", r"\bmax\.?\b", r"\bhoogstens\b",
        r"\btot\s+(?:maximaal\s+)?\d", r"\bniet\s+meer\s+dan\b",
    ],
}

PL = {
    "code": "pl",
    # "5 lat" / "5+ lat" / "3-5 lat"; also "X-letni" adjectival form
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:do|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"[\s-]*(?:lat|lata|roku|lat\w*|letni\w*)\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bdoświadczeni\w+\s+(?:zawodowe\w*|w\s+pracy)\b",
        r"\bdoświadczeni\w+\b",
        r"\bstaż\b",  # work tenure
    ],
    "sub_preps": [
        r"\bz\s+\w", r"\bw\s+(?!firmie\b|tym\b)\w", r"\bjako\s+\w",
    ],
    "split_connectors": [
        r"\bw\s+tym\b", r"\bz\s+czego\b",
    ],
    "required_markers": [
        r"\bwymagan\w*\b", r"\bobowiązkow\w*\b", r"\bminimum\b",
        r"\bco\s+najmniej\b", r"\bniezbędn\w*\b", r"\bkonieczn\w*\b",
    ],
    "preferred_markers": [
        r"\bmile\s+widzian\w*\b", r"\bidealnie\b", r"\bplus\b",
        r"\bdodatkowy\s+atut\b",
    ],
    "internship_markers": [
        r"\bstaż\w*\b", r"\bpraktyk\w*\b", r"\bpraktykant\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bukończone\s+\d+\s+lat\b", r"\bwiek\b",
        # duration
        r"\bczas\s+trwania\b", r"\bumowa\s+na\s+\d+\s+lat\b",
        # tenure
        r"\bod\s+\d+\s+lat\b", r"\bzałożon\w*\b",
        # cadence
        r"\bco\s+\d+\s+lat\b", r"\bgwarancj\w*\b",
    ],
    "upper_bound_markers": [
        r"\bmaksymalnie\b", r"\bmaks\.?\b", r"\bmax\.?\b",
        r"\bdo\s+\d", r"\bnie\s+więcej\s+niż\b",
    ],
}

CS = {
    "code": "cs",
    # "5 let" / "5+ let" / "3-5 let"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:až|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+(?:let|leta|roku|let\w*)\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bzkušenost\w*\s+(?:v\s+oboru|na\s+podobné\s+pozici)\b",
        r"\bpraxe\b", r"\bzkušenost\w*\b",
    ],
    "sub_preps": [
        r"\bs\s+\w", r"\bv\s+(?!oboru\b)\w", r"\bjako\s+\w",
    ],
    "split_connectors": [
        r"\bz\s+toho\b", r"\bvčetně\b",
    ],
    "required_markers": [
        r"\bpožadován\w*\b", r"\bpovinn\w*\b", r"\bminimáln\w*\b",
        r"\balespoň\b", r"\bnezbytn\w*\b",
    ],
    "preferred_markers": [
        r"\bvýhodou\b", r"\bideálně\b", r"\bvítán\w*\b",
    ],
    "internship_markers": [
        r"\bstáž\w*\b", r"\bstážist\w*\b", r"\bpraxant\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bvěk\b", r"\bstar\w+\s+\d+\s+let\b",
        # duration / tenure
        r"\bdoba\s+trvání\b", r"\bsmlouva\s+na\s+\d+\s+let\b",
        r"\bod\s+\d+\s+let\b", r"\bzaložen\w*\b",
        # company-tenure boast (P14 — v2 cases 78, 81-84: E.ON CS template
        # + DHL Pohořelice "(už/již) déle/více/méně než N let" intro paragraphs)
        r"\b(?:už\s+|již\s+)?(?:déle|více|méně)\s+než\s+\d+\s+let\b",
        # future time horizon (P13 — v2 case 77 Linde/Kion: "V horizontu N let
        # se můžete zapojit..." reads as a post-hire timeline, not a
        # year-of-experience requirement)
        r"\bv\s+horizontu\s+\d+\s+let\b",
        # cadence
        r"\bkaždý\s+\d+\s+let\b", r"\bzáruka\b",
    ],
    "upper_bound_markers": [
        r"\bmaximálně\b", r"\bmax\.?\b", r"\bnejvýše\b",
        r"\bdo\s+\d", r"\bne\s+více\s+než\b",
    ],
}

HU = {
    "code": "hu",
    # "5 év" / "5+ év" / "3-5 év"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+(?:év|éves|évi)\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\b(?:szakmai|munkahelyi|munka)\s+tapasztalat\w*\b",
        r"\btapasztalat\w*\b", r"\bgyakorlat\w*\b",
    ],
    "sub_preps": [
        r"\b\w+(?:val|vel)\b", r"\bmint\s+\w",
    ],
    "split_connectors": [
        r"\bbeleértve\b", r"\bamelyből\b",
    ],
    "required_markers": [
        r"\bszükséges\b", r"\bkötelező\b", r"\bminimum\b",
        r"\blegalább\b", r"\bnélkülözhetetlen\b",
    ],
    "preferred_markers": [
        r"\belőny\b", r"\belőnyt\s+jelent\b", r"\bideálisan\b",
    ],
    "internship_markers": [
        r"\bgyakornok\w*\b", r"\bszakmai\s+gyakorlat\b",
    ],
    "exclude_markers": [
        # age
        r"\béletkor\b", r"\bbetöltött\s+\d+\b",
        # duration / tenure
        r"\bidőtartam\w*\b", r"\b\d+\s+éves\s+szerződés\b",
        r"\b\d+\s+éve\s+(?:alapított|működő|piacon)\b",
        # company-tenure boast (P14 — v2 cases 89, 90: Bosch Hungary
        # Miskolc recruitment template "több mint N éves múlt/múlttal")
        r"\btöbb\s+mint\s+\d+\s+éves\s+(?:múlt|múlttal)\b",
        # cadence
        r"\bminden\s+\d+\s+év\b", r"\bgarancia\b",
    ],
    "upper_bound_markers": [
        r"\bmaximum\b", r"\bmax\.?\b", r"\blegfeljebb\b",
        r"\bnem\s+több\s+mint\b",
    ],
}

PT = {
    "code": "pt",
    # "5 anos" / "5+ anos" / "3 a 5 anos"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:a|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+anos?\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bexperiência\s+(?:profissional|de\s+trabalho)\b",
        r"\bexperiência\b", r"\bde\s+experiência\b",
    ],
    "sub_preps": [
        r"\bcom\s+\w", r"\bem\s+(?!o\s+|a\s+|os\s+|as\s+)\w", r"\bcomo\s+\w",
    ],
    "split_connectors": [
        r"\bdos\s+quais\b", r"\bincluindo\b",
    ],
    "required_markers": [
        r"\bnecessário\w*\b", r"\bobrigatóri\w*\b", r"\bmínim\w*\b",
        r"\bpelo\s+menos\b", r"\bessencial\b", r"\bimprescindível\b",
    ],
    "preferred_markers": [
        r"\bpreferid\w*\b", r"\bidealmente\b", r"\bdesejável\b",
        r"\bvalorizad\w*\b", r"\bbónus\b",
        # P16 — different stem from `preferid\w*`; covers
        # `(preferencial)` / `preferenciais` qualifier (v2 Case 93,
        # Allianz Portugal Técnico Subscrição)
        r"\bpreferenci\w*\b",
    ],
    "internship_markers": [
        r"\bestágio\w*\b", r"\bestagiári\w*\b", r"\baprendiz\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bidade\b", r"\bter\s+\d+\s+anos\b",
        # duration / tenure
        r"\bduração\s+(?:de\s+)?\d+\s+anos\b",
        r"\bcontrato\s+(?:de\s+)?\d+\s+anos\b",
        r"\bdesde\s+\d", r"\bfundad\w*\b",
        # cadence
        r"\bcada\s+\d+\s+anos\b", r"\bgarantia\b",
    ],
    "upper_bound_markers": [
        r"\bmáximo\b", r"\bmáx\.?\b", r"\baté\b",
        r"\bno\s+máximo\b", r"\bnão\s+mais\s+(?:de|que)\b",
    ],
}

RO = {
    "code": "ro",
    # "5 ani" / "5+ ani" / "3-5 ani"
    "year_pattern": re.compile(
        r"(?<![\d,.])\b(?P<lo>\d{1,2})(?P<lo_plus>\+)?"
        r"(?:\s*(?:la|-|–|—)\s*(?P<hi>\d{1,2})(?P<hi_plus>\+)?)?"
        r"\s+ani\b",
        re.IGNORECASE,
    ),
    "umbrella_nouns": [
        r"\bexperiență\s+(?:profesională|de\s+muncă|în\s+domeniu)\b",
        r"\bexperiență\b", r"\bde\s+experiență\b",
    ],
    "sub_preps": [
        r"\bcu\s+\w", r"\bîn\s+(?!domeniu\b)\w", r"\bca\s+\w",
    ],
    "split_connectors": [
        r"\bdintre\s+care\b", r"\binclusiv\b",
    ],
    "required_markers": [
        r"\bnecesar\w*\b", r"\bobligatori\w*\b", r"\bminim\b",
        r"\bcel\s+puțin\b", r"\bindispensabil\b",
    ],
    "preferred_markers": [
        r"\bpreferabil\b", r"\bideal\b", r"\bun\s+plus\b",
        r"\breprezintă\s+un\s+avantaj\b",
    ],
    "internship_markers": [
        r"\bstagiu\w*\b", r"\bstagiar\w*\b", r"\bpracticant\w*\b",
    ],
    "exclude_markers": [
        # age
        r"\bvârst\w*\b", r"\bîmplinit\w*\s+\d+\s+ani\b",
        # duration / tenure
        r"\bdurat\w*\s+(?:de\s+)?\d+\s+ani\b",
        r"\bcontract\s+(?:de\s+|pe\s+)\d+\s+ani\b",
        r"\bde\s+\d+\s+ani\s+(?:pe\s+piață|fondat\w*)\b",
        # cadence
        r"\bla\s+fiecare\s+\d+\s+ani\b", r"\bgaranți\w*\b",
    ],
    "upper_bound_markers": [
        r"\bmaxim\b", r"\bmax\.?\b", r"\bpână\s+la\b",
        r"\bcel\s+mult\b", r"\bnu\s+mai\s+mult\s+de\b",
    ],
}


LANGS = {
    "en": EN, "de": DE, "fr": FR, "es": ES, "it": IT,
    "nl": NL, "pl": PL, "cs": CS, "hu": HU, "pt": PT, "ro": RO,
}


def get_lang(code: str | None) -> dict | None:
    """Return the language pattern dict, or None if not supported in this increment."""
    if not code:
        return None
    return LANGS.get(code)
