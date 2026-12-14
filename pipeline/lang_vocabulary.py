r"""Multilingual vocabulary tables for the requires_languages detector.

Two tables:
  LANGUAGE_NAMES — for each TARGET language code (the language we're looking
    for as a *candidate skill*), a list of regex patterns matching names of
    that language *as written in any source language*. Patterns use \b
    boundaries; inflected-language stems are written as `\bSTEM\w*\b` to
    catch case/declension variants.

  NICE_TO_HAVE_MODIFIERS_BY_SOURCE — for each SOURCE language code (the JD's
    own primary language), regex patterns indicating "this language is a
    plus / nice-to-have / not required". Used to *suppress* otherwise-default
    requirement signals.

Detector contract:
  - A language mention found in a JD is treated as DEFAULT-REQUIRED.
  - It is suppressed only if a nice-to-have modifier appears within ~80 chars.
  - The "default-required" framing avoids the explosion of "X required"
    phrasings across 21 languages — we just need one good "X is *only* a plus"
    list per source language to catch the false-positive pattern.

Per design-principles.md §4 ("Don't be stricter than the source"), we only
mark a language as required when the source supports it. The nice-to-have
suppression list is the load-bearing piece.

Confidence tiers per author's working knowledge:
  HIGH:    en, de, fr, es, it, pt, nl
  MEDIUM:  pl, cs, sk, hu, el, ro
  LOW:     sv, da, no, fi, sl, hr, bg, et

LOW-tier entries are seeded from general knowledge; expansion happens
empirically by running this vocabulary against samples of real JDs in each
language (see docs/investigation/lang_vocabulary_validation.md, generated
by pipeline/lang_vocabulary_validate.py).

Vocabulary review history:
  - v1: initial seeding by Claude Opus 4.7 (this session)
  - v2: cross-LLM review by ChatGPT (extensive §2 + §3 additions, Slovenian
        -ščina noun forms, Estonian compound forms, Scandinavian "merit not
        krav" idioms, fix of broken `portugues` row under `es` and Romanian
        `\brom[áa]n\w*\b` → `\brom[âăa]n\w*\b`, country-collision phrase-
        gating for fi/et) and Gemini (concise confirming review). Reviewer
        feedback integrated 2026-04-29.

DO NOT add bare quantifier patterns ("basic", "Grundkenntnisse", "nivel
básico", "podstawowe", etc.) to NICE_TO_HAVE_MODIFIERS_BY_SOURCE. They look
like suppressors but actually mean "language X is required at low CEFR
level" — a real requirement, not optionality. See DO_NOT_ADD list at the
bottom of this file for the full list and reasoning. Insight from ChatGPT
review.
"""
import re

# ---------------------------------------------------------------------------
# LANGUAGE_NAMES — names of each target language as written in any source
# language. Compiled at import for speed.
#
# Patterns are case-insensitive and Unicode-aware (handled at compile time).
# For inflected languages, `\bSTEM\w*\b` stems catch declined forms; for
# isolating languages, exact words are used.
#
# Country-name collision risks: bare patterns for `\bsuomi\b` (Finland),
# `\beesti\b` (Estonia), `\bfinland\w*\b` are NOT included — they match
# country references far more often than language references in real JDs.
# Phrase-gated alternatives like `\bsuomen\s+kiel\w*\b` and
# `\beesti\s+keel\w*\b` are used instead.
# ---------------------------------------------------------------------------

_LANGUAGE_NAMES_RAW: dict[str, list[str]] = {
    # ===== HIGH CONFIDENCE =====
    "en": [  # English
        r"\bEnglish\b",                 # en
        r"\bEnglisch\w*\b",             # de — stem covers Englischkenntnisse, englische, etc.
        r"\banglais\w*\b",              # fr — anglais, anglaise
        r"\bingl[éeè]s\w*\b",           # es: inglés / pt: inglês
        r"\binglese\b",                 # it
        r"\bEngels\b",                  # nl
        r"\bangielsk\w*\b",             # pl — angielski, angielskiego, etc.
        r"\banglick\w*\b",              # cs/sk adjective — anglický, anglického
        r"\banglič\w*\b",               # cs/sk noun — angličtina, angličtiny, angličtinu [v3 fix — 4b validation revealed adjective stem missed noun]
        r"\bangol\w*\b",                # hu — angol, angolul
        r"\bαγγλικ\w*\b",                   # el — αγγλικά
        r"\benglez\w*\b",               # ro — engleză
        r"\bengelsk\w*\b",              # sv/da/no — engelska/engelsk
        r"\benglant\w*\b",              # fi — englanti
        r"\benglann\w*\b",              # fi genitive — englannin (in 'englannin kielen taito') [v2]
        r"\banglešč\w*\b",              # sl noun — angleščina
        r"\banglešk\w*\b",              # sl adjective — angleški/angleškega [v2]
        r"\bengleski\b",                # hr nominative
        r"\benglesk\w*\b",              # hr/sl inflections — engleskog, engleskim [v2]
        r"\bанглийск\w*\b",                 # bg
        r"\binglise\b",                 # et
        r"\bingliskeel\w*\b",           # et compound — ingliskeelne [v2]
    ],
    "de": [  # German
        r"\bGerman\b",                  # en
        r"\bDeutsch\w*\b",              # de — Deutschkenntnisse, deutsche, etc.
        r"\ballemand\w*\b",             # fr
        r"\balem[aá]n\w*\b",            # es/pt
        r"\btedesc\w*\b",               # it
        r"\bDuits\b",                   # nl
        r"\bniemieck\w*\b",             # pl
        r"\bněmč\w*\b",                 # cs — němčina, německý
        r"\bnemč\w*\b",                 # sk — nemčina
        r"\bnémet\w*\b",                # hu
        r"\bγερμανικ\w*\b",                 # el
        r"\bgerman[ăa]\w*\b",           # ro
        r"\btysk\w*\b",                 # sv/da/no
        r"\bsaks\w*\b",                 # fi/et — saksa, saksan (n.b. country/person FP risk; phrase-gated alts below)
        r"\bsaksan\s+kiel\w*\b",        # fi phrase-gated — "saksan kieli" (German language) [v2]
        r"\bsaksa\s+keel\w*\b",         # et phrase — "saksa keel" [v2]
        r"\bsaksakeel\w*\b",            # et compound — saksakeelne [v2]
        r"\bnemšč\w*\b",                # sl noun — nemščina
        r"\bnemšk\w*\b",                # sl adjective — nemški/nemškega [v2]
        r"\bnjemačk\w*\b",              # hr
        r"\bнемск\w*\b",                    # bg
    ],
    "fr": [  # French
        r"\bFrench\b",                  # en
        r"\bFranzös\w*\b",              # de — Französisch
        r"\bfran[çc]ais\w*\b",          # fr (self) — français, française
        r"\bfranc[éeèê]s\w*\b",         # es/pt — francés, francês, francesa, francese (covers ê) [v2 expanded]
        r"\bfrancese\b",                # it
        r"\bFrans\b",                   # nl
        r"\bfrancusk\w*\b",             # pl
        r"\bfrancouz\w*\b",             # cs
        r"\bfrancúz\w*\b",              # sk
        r"\bfrancia\b",                 # hu (n.b. shares with country name; FP risk noted)
        r"\bγαλλικ\w*\b",                   # el
        r"\bfrancez[ăa]\b",             # ro
        r"\bfransk\w*\b",               # sv/da/no
        r"\bransk\w*\b",                # fi (n.b. matches Ranska/Ranskan country forms too)
        r"\bfrancošč\w*\b",             # sl noun — francoščina
        r"\bfrancosk\w*\b",             # sl adjective — francoski/francoskega [v2]
        r"\bprantsuse\b",               # et — prantsuse keel [v2]
        r"\bprantsuse\s+keel\w*\b",     # et phrase-gated [v2]
        r"\bprantsuskeel\w*\b",         # et compound — prantsuskeelne [v2]
        r"\bfrancusk\w*\b",             # hr
        r"\bфренск\w*\b",                   # bg
    ],
    "es": [  # Spanish
        r"\bSpanish\b",                 # en
        r"\bSpanisch\w*\b",             # de
        r"\bespagnol\w*\b",             # fr
        r"\bespañol\w*\b",              # es (self)
        r"\bespanhol\w*\b",             # pt — Spanish in Portuguese (replaces broken portugues row) [v2 fix]
        r"\bspagnol\w*\b",              # it
        r"\bspaans\b",                  # nl
        r"\bhiszpańsk\w*\b",            # pl
        r"\bšpanělšt\w*\b",             # cs — španělština
        r"\bšpanielč\w*\b",             # sk
        r"\bšpanielsk\w*\b",            # sk adjective — španielsky/španielskeho [v2]
        r"\bspanyol\w*\b",              # hu
        r"\bισπανικ\w*\b",                  # el
        r"\bspaniol[ăa]\b",             # ro
        r"\bspansk\w*\b",               # sv/da/no
        r"\bespanjo\w*\b",              # fi older entry; below adds proper genitive/phrase forms
        r"\bespanjan\s+kiel\w*\b",      # fi phrase — "espanjan kieli" [v2]
        r"\bespanjankiel\w*\b",         # fi compound — espanjankielinen [v2]
        r"\bhispaania\s+keel\w*\b",     # et phrase-gated — "hispaania keel" [v2]
        r"\bhispaaniakeel\w*\b",        # et compound — hispaaniakeelne [v2]
        r"\bšpansč\w*\b",               # sl noun — španščina
        r"\bšpansk\w*\b",               # sl adjective — španski/španskega [v2]
        r"\bšpanjolsk\w*\b",            # hr
        r"\bиспанск\w*\b",                  # bg
    ],
    "it": [  # Italian
        r"\bItalian\b",                 # en
        r"\bItalienisch\w*\b",          # de
        r"\bitalien\b",                 # fr masculine (n.b. de noun for country/origin — moderate FP)
        r"\bitalienne\b",               # fr feminine
        r"\bitaliano\b",                # es/it/pt — italiano
        r"\bitalian[oaie]s?\b",         # it/es/pt/ro variants — italiana/italiani/italiane/italianos [v2; FP risk]
        r"\bItaliaans\b",               # nl
        r"\bwłosk\w*\b",                # pl
        r"\bitalšt\w*\b",               # cs — italština
        r"\btaliansk\w*\b",             # sk — taliančina
        r"\bolasz\w*\b",                # hu
        r"\bιταλικ\w*\b",                   # el
        r"\bitalian[ăa]\b",             # ro
        r"\bitaliensk\w*\b",            # sv/da/no
        r"\bitalian\s+kiel\w*\b",       # fi phrase — "italian kieli" [v2]
        r"\bitalijansk\w*\b",           # sl adjective — italijanski/italijanskega [v2]
        r"\bitalijanšč\w*\b",           # sl noun — italijanščina
        r"\bitaalia\s+keel\w*\b",       # et phrase — "itaalia keel" [v2]
        r"\bitaaliakeel\w*\b",          # et compound — itaaliakeelne [v2]
        r"\btalijansk\w*\b",            # hr
        r"\bиталианск\w*\b",                # bg
    ],
    "pt": [  # Portuguese
        r"\bPortuguese\b",              # en
        r"\bPortugiesisch\w*\b",        # de
        r"\bportugais\w*\b",            # fr
        r"\bportugu[êéeè]s\w*\b",       # es/pt — portugués/portuguesa, português/portuguesa
        r"\bportoghese\b",              # it
        r"\bPortugees\b",               # nl
        r"\bportugalsk\w*\b",           # pl/cs/sk
        r"\bportugál\w*\b",             # hu
        r"\bπορτογαλικ\w*\b",               # el
        r"\bportughez\w*\b",            # ro — portugheză
        r"\bportugisisk\w*\b",          # sv/da
        r"\bportugisk\w*\b",            # no
        r"\bportugali\w*\b",            # fi/et (n.b. country FP — phrase-gated alts below)
        r"\bportugalin\s+kiel\w*\b",    # fi phrase-gated — "portugalin kieli" [v2]
        r"\bportugalikeel\w*\b",        # et compound — portugalikeelne [v2]
        r"\bportugalšč\w*\b",           # sl noun — portugalščina [v2]
        r"\bпортугалск\w*\b",               # bg [v2]
    ],
    "nl": [  # Dutch
        r"\bDutch\b",                   # en
        r"\bNederlands\w*\b",           # nl (self)
        r"\bnederlandsk\w*\b",          # da/no — nederlandsk [v2]
        r"\bniederländisch\w*\b",       # de
        r"\bnéerlandais\w*\b",          # fr
        r"\bneerland[éeè]s\w*\b",       # es
        r"\bolandese\b",                # it
        r"\bholand[éeè]s\w*\b",         # pt — also es common form
        r"\bniderland\w*\b",            # pl/sk — niderlandzki
        r"\bnizozem\w*\b",              # cs/sl/hr
        r"\bholland\w*\b",              # hu (n.b. high country FP — colloquial)
        r"\bολλανδικ\w*\b",                 # el
        r"\bolandez[ăa]\b",             # ro
        r"\bnederländsk\w*\b",          # sv
        r"\bhollandsk\w*\b",            # da/no
        r"\bhollanti\w*\b",             # fi (n.b. country FP — phrase-gated alt below)
        r"\bhollann\w*\b",              # fi genitive — hollannin [v2]
        r"\bhollannin\s+kiel\w*\b",     # fi phrase-gated — "hollannin kieli" [v2]
        r"\bhollandi\s+keel\w*\b",      # et phrase — "hollandi keel" [v2]
        r"\bhollandikeel\w*\b",         # et compound [v2]
        r"\bхоландск\w*\b",                 # bg
        r"\bнидерландск\w*\b",              # bg [v2]
    ],
    # ===== MEDIUM CONFIDENCE =====
    "pl": [  # Polish
        r"\bPolish\b",                  # en
        r"\bPolnisch\w*\b",             # de
        r"\bpolonais\w*\b",             # fr
        r"\bpolaco\w*\b",               # es/pt
        r"\bpolacco\b",                 # it
        r"\bpolski\w*\b",               # pl (self) (n.b. adjective FP risk)
        r"\bpools\b",                   # nl
        r"\bpolšt\w*\b",                # cs — polština
        r"\bpoľšt\w*\b",                # sk
        r"\blengyel\w*\b",              # hu
        r"\bπολωνικ\w*\b",                  # el
        r"\bpolonez[ăa]\b",             # ro
        r"\bpolsk\w*\b",                # sv/da/no
        r"\bpuola\w*\b",                # fi
        r"\bpoljsk\w*\b",               # sl/hr — poljski/poljskega [v2]
        r"\bpoola\w*\b",                # et — poola keel [v2]
        r"\bpoolakeel\w*\b",            # et compound [v2]
        r"\bполск\w*\b",                    # bg
    ],
    "cs": [  # Czech
        r"\bCzech\b",                   # en
        r"\btschechisch\w*\b",          # de
        r"\btchèque\b",                 # fr
        r"\bcheco\w*\b",                # es/pt
        r"\bceco\b",                    # it
        r"\bTsjechisch\b",              # nl
        r"\bczesk\w*\b",                # pl
        r"\bčešt\w*\b",                 # cs (self) — čeština, češtin-
        r"\bčeš\w*\b",                  # sk
        r"\bcseh\w*\b",                 # hu
        r"\bτσέχικ\w*\b",                   # el
        r"\bceh[ăa]\b",                 # ro
        r"\btjeck\w*\b",                # sv/da/no
        r"\btsjekk\w*\b",               # no — tsjekkisk [v2]
        r"\btšekk\w*\b",                # fi
        r"\btšehhi\w*\b",               # et — tšehhi keel [v2]
        r"\btšehhikeel\w*\b",           # et compound [v2]
        r"\bчешк\w*\b",                     # bg
    ],
    "sk": [  # Slovak
        r"\bSlovak\b",                  # en
        r"\bSlowakisch\w*\b",           # de
        r"\bslovaque\b",                # fr
        r"\beslovaco\w*\b",             # es/pt
        r"\bslovacco\b",                # it
        r"\bSlowaaks\b",                # nl
        r"\bsłowack\w*\b",              # pl
        r"\bslovenšt\w*\b",             # cs
        r"\bsloven[čs]\w*\b",           # sk (self) — slovenčina, slovensk- (n.b. KNOWN sl/sk overlap)
        r"\bszlovák\w*\b",              # hu
        r"\bσλοβακικ\w*\b",                 # el
        r"\bslovac[ăa]\b",              # ro
        r"\bslovak\w*\b",               # sv/da/no (n.b. sl/sk overlap)
        r"\bslovakk\w*\b",              # fi
        r"\bslovaki\s+keel\w*\b",       # et phrase [v2]
        r"\bslovakikeel\w*\b",          # et compound [v2]
        r"\bslovašč\w*\b",              # sl noun — slovaščina [v2]
        r"\bslovašk\w*\b",              # sl adjective — slovaški/slovaškega [v2]
        r"\bslovačk\w*\b",              # hr — slovački/slovačkog [v2]
        r"\bсловашк\w*\b",                  # bg
    ],
    "hu": [  # Hungarian
        r"\bHungarian\b",               # en
        r"\bUngarisch\w*\b",            # de
        r"\bhongrois\w*\b",             # fr
        r"\bhúngaro\w*\b",              # es
        r"\bungherese\b",               # it
        r"\bHongaars\b",                # nl
        r"\bwęgiersk\w*\b",             # pl
        r"\bmaďar\w*\b",                # cs/sk
        r"\bmagyar\w*\b",               # hu (self) (n.b. nationality/culture FP — acceptable in language-skill contexts)
        r"\bουγγρικ\w*\b",                  # el
        r"\bmaghiar[ăa]\b",             # ro
        r"\bungar[ăa]\w*\b",            # ro feminine — ungară [v2]
        r"\bungersk\w*\b",              # sv
        r"\bungarsk\w*\b",              # da/no
        r"\bunkari\w*\b",               # fi
        r"\bungari\s+keel\w*\b",        # et phrase [v2]
        r"\bungarikeel\w*\b",           # et compound [v2]
        r"\bmađarsk\w*\b",              # hr — mađarski [v2]
        r"\bmadžaršč\w*\b",             # sl noun — madžarščina [v2]
        r"\bmadžarsk\w*\b",             # sl adjective — madžarski [v2]
        r"\bунгарск\w*\b",                  # bg
    ],
    "el": [  # Greek
        r"\bGreek\b",                   # en
        r"\bGriechisch\w*\b",           # de
        r"\bgrec\w*\b",                 # fr (n.b. Romanian feminine 'greacă' has different stem; covered below)
        r"\bgriego\w*\b",               # es
        r"\bgreco\b",                   # it
        r"\bGrieks\b",                  # nl
        r"\bgreck\w*\b",                # pl
        r"\břečt\w*\b",                 # cs
        r"\bgréčt\w*\b",                # sk
        r"\bgörög\w*\b",                # hu
        r"\bελληνικ\w*\b",                  # el (self)
        r"\bgrek\w*\b",                 # sv/da/no — grekiska/gresk
        r"\bgresk\w*\b",                # da/no — gresk variant [v2]
        r"\bgreac[ăa]\w*\b",            # ro feminine — greacă [v2]
        r"\bkreikk\w*\b",               # fi
        r"\bkreik\w*\b",                # fi shorter [v2]
        r"\bkreeka\w*\b",               # et — kreeka keel [v2]
        r"\bgršč\w*\b",                 # sl noun — grščina [v2]
        r"\bgrčk\w*\b",                 # hr — grčki/grčkog [v2]
        r"\bгръцк\w*\b",                    # bg
    ],
    "ro": [  # Romanian
        r"\bRomanian\b",                # en
        r"\bRumänisch\w*\b",            # de
        r"\broumain\w*\b",              # fr
        r"\brumano\w*\b",               # es
        r"\brumeno\b",                  # it
        r"\bRoemeens\b",                # nl
        r"\brumuńsk\w*\b",              # pl
        r"\brumun\w*\b",                # cs/sk
        r"\brom[âăa]n\w*\b",            # hu / ro (self) — român, română (FIX: was [áa] using Hungarian á; correct ro is â/ă) [v2 fix]
        r"\brumunjsk\w*\b",             # hr — rumunjski [v2]
        r"\brumunsk\w*\b",              # sl/hr/related adjective variants [v2]
        r"\bromunšč\w*\b",              # sl noun — romunščina [v2]
        r"\bρουμανικ\w*\b",                 # el
        r"\brum[äaeæ]nsk\w*\b",         # sv/da/no — rumensk/rumænsk/rumänsk [v2 expanded; was 'rum[äaä]nsk' typo]
        r"\brumeenia\s+keel\w*\b",      # et phrase-gated [v2]
        r"\brumeeniakeel\w*\b",         # et compound [v2]
        r"\bрумънск\w*\b",                  # bg [v2]
    ],
    # ===== LOW CONFIDENCE — seed only; expand empirically =====
    "sv": [  # Swedish
        r"\bSwedish\b",                 # en
        r"\bSchwedisch\w*\b",           # de
        r"\bsuédois\w*\b",              # fr
        r"\bsueco\w*\b",                # es
        r"\bsvedese\b",                 # it
        r"\bZweeds\b",                  # nl
        r"\bszwedzk\w*\b",              # pl
        r"\bšvédšt\w*\b",               # cs
        r"\bšvéd\w*\b",                 # sk — švédčina/švédsky [v2]
        r"\bsvensk\w*\b",               # sv (self) /da /no
        r"\bsvéd\w*\b",                 # hu
        r"\bσουηδικ\w*\b",                  # el
        r"\bsuedez[ăa]\w*\b",           # ro — suedeză [v2]
        r"\bruotsi\w*\b",               # fi
        r"\brootsi\w*\b",               # et — rootsi keel [v2]
        r"\brootsikeel\w*\b",           # et compound [v2]
        r"\bšvedščin\w*\b",             # sl noun
        r"\bšvedsk\w*\b",               # sl/hr adjective [v2]
        r"\bшведск\w*\b",                   # bg
    ],
    "da": [  # Danish
        r"\bDanish\b",                  # en
        r"\bDänisch\w*\b",              # de
        r"\bdanois\w*\b",               # fr
        r"\bdanés\w*\b",                # es
        r"\bdinamarqu[êe]s\w*\b",       # pt — dinamarquês/dinamarquesa [v2]
        r"\bdanese\b",                  # it
        r"\bDeens\b",                   # nl
        r"\bduńsk\w*\b",                # pl
        r"\bdánšt\w*\b",                # cs
        r"\bdansk\w*\b",                # da (self) /no /sv
        r"\bdán\w*\b",                  # hu
        r"\bδανικ\w*\b",                    # el
        r"\bdanez[ăa]\w*\b",            # ro — daneză [v2]
        r"\btansk\w*\b",                # fi
        r"\btaani\w*\b",                # et — taani keel [v2]
        r"\btaanikeel\w*\b",            # et compound [v2]
        r"\bdanšč\w*\b",                # sl noun — danščina [v2]
        r"\bдатск\w*\b",                    # bg
    ],
    "no": [  # Norwegian
        r"\bNorwegian\b",               # en
        r"\bNorwegisch\w*\b",           # de
        r"\bnorvégien\w*\b",            # fr
        r"\bnoruego\w*\b",              # es
        r"\bnorvegese\b",               # it
        r"\bNoors\b",                   # nl
        r"\bnorwesk\w*\b",              # pl
        r"\bnoršt\w*\b",                # cs — norština [v2]
        r"\bnór\w*\b",                  # sk — nórčina/nórsky [v2]
        r"\bnorsk\w*\b",                # no (self) /da /sv
        r"\bnorvég\w*\b",               # hu
        r"\bνορβηγικ\w*\b",                 # el
        r"\bnorvegian[ăa]\w*\b",        # ro — norvegiană [v2]
        r"\bnorja\w*\b",                # fi — norja
        r"\bnorra\s+keel\w*\b",         # et phrase — norra keel [v2]
        r"\bnorrakeel\w*\b",            # et compound [v2]
        r"\bnorvešč\w*\b",              # sl noun — norveščina [v2]
        r"\bnorvešk\w*\b",              # sl/hr adjective — norveški [v2]
        r"\bнорвежк\w*\b",                  # bg
    ],
    "fi": [  # Finnish
        r"\bFinnish\b",                 # en
        r"\bFinnisch\w*\b",             # de
        r"\bfinnois\w*\b",              # fr
        r"\bfinland[éeè]s\w*\b",        # es
        # NOTE: bare \bfinland\w*\b removed — too high country FP. Phrase-gated alts below.
        r"\bFins\b",                    # nl masculine
        r"\bfinse\b",                   # nl adjective — finse [v2]
        r"\bfińsk\w*\b",                # pl
        r"\bfinšt\w*\b",                # cs
        r"\bfínšt\w*\b",                # sk
        r"\bfinn\w*\b",                 # hu
        r"\bφινλανδικ\w*\b",                # el
        r"\bfinlandez[ăa]\w*\b",        # ro — finlandeză [v2]
        # NOTE: bare \bsuom\w*\b removed (suomi is the Finland country); phrase-gated alts below.
        r"\bsuomen\s+kiel\w*\b",        # fi phrase — "Finnish language" (genitive) [v2 phrase-gating]
        r"\bsoome\b",                   # et — bare token (et is sufficiently disambiguating)
        r"\bsoome\s+keel\w*\b",         # et phrase — soome keel [v2]
        r"\bsoomekeel\w*\b",            # et compound — soomekeelne [v2]
        r"\bfinsk\w*\b",                # sv/da/no/hr — finsk/finski/finska [v2]
        r"\bfinšč\w*\b",                # sl noun — finščina [v2]
        r"\bфинск\w*\b",                    # bg [v2 — was финландск\w* alone; финск\w* covers фински]
        r"\bфинландск\w*\b",                # bg country form (kept; lower precision)
    ],
    "sl": [  # Slovenian
        r"\bSlovenian\b",               # en
        r"\bSlowenisch\w*\b",           # de
        r"\bslov[èé]ne\w*\b",           # fr
        r"\besloveno\w*\b",             # es
        r"\bsloveno\b",                 # it
        r"\bsloweens\b",                # nl
        r"\bsłoweńsk\w*\b",             # pl
        r"\bslovinšt\w*\b",             # cs
        r"\bslovinsk\w*\b",             # cs/sk/hr adjective variants — slovinčina/slovinský [v2]
        r"\bslovinčin\w*\b",            # sk — slovinčina [v2]
        r"\bslovinšč\w*\b",             # sk
        r"\bszlovén\w*\b",              # hu
        r"\bσλοβενικ\w*\b",                 # el
        # NOTE: bare \bsloven\w*\b NOT included — fundamentally collides with Slovak forms.
        # Slovenian/Slovak inseparable mechanically without forcing 'šč' marker.
        r"\bsloveen\w*\b",              # fi/et — sloveeni/sloveeni keel [v2]
        r"\bsloveenikeel\w*\b",         # et compound [v2]
        r"\bсловенск\w*\b",                 # bg [v2]
    ],
    "hr": [  # Croatian
        r"\bCroatian\b",                # en
        r"\bKroatisch\w*\b",            # de — also matches nl Kroatisch
        r"\bcroate\b",                  # fr
        r"\bcroata\b",                  # es/pt/it
        r"\bchorwack\w*\b",             # pl
        r"\bchorvátšt\w*\b",            # cs
        r"\bchorvát\w*\b",              # cs/sk broader — chorvátčina/chorvátsky [v2]
        r"\bhorv[áa]t\w*\b",            # hu
        r"\bκροατικ\w*\b",                  # el
        r"\bcroat[ăa]\b",               # ro
        r"\bhrvatsk\w*\b",              # hr (self)
        r"\bhrvašč\w*\b",               # sl noun — hrvaščina [v2]
        r"\bhrvašk\w*\b",               # sl adjective — hrvaški/hrvaškega [v2]
        r"\bkroati\w*\b",               # fi
        r"\bhorvaadi\s+keel\w*\b",      # et phrase — horvaadi keel [v2]
        r"\bhorvaadikeel\w*\b",         # et compound [v2]
        r"\bkroatisk\b",                # sv/da/no — kroatisk [v2]
        r"\bхърватск\w*\b",                 # bg
    ],
    "bg": [  # Bulgarian
        r"\bBulgarian\b",               # en
        r"\bBulgarisch\w*\b",           # de
        r"\bbulgare\b",                 # fr
        r"\bbúlgaro\w*\b",              # es
        r"\bbulgaro\b",                 # it
        r"\bBulgaars\b",                # nl
        r"\bbułgarsk\w*\b",             # pl
        r"\bbulharšt\w*\b",             # cs
        r"\bbolg[áa]r\w*\b",            # hu
        r"\bβουλγαρικ\w*\b",                # el
        r"\bbulgar[ăa]\b",              # ro
        r"\bbulgarisk\w*\b",            # sv/da/no
        # NOTE: bare \bbulgaria\w*\b removed — high country FP for fi/et.
        r"\bbulgaaria\s+keel\w*\b",     # et phrase-gated [v2]
        r"\bbulgaaria?keel\w*\b",       # et compound tolerance [v2]
        r"\bbolgaršč\w*\b",             # sl noun — bolgarščina [v2]
        r"\bbolgarsk\w*\b",             # sl adjective — bolgarski [v2]
        r"\bbugarsk\w*\b",              # hr — bugarski [v2]
        r"български",                   # bg (self) — exact form
        r"\bбългарск\w*\b",                 # bg adjective inflections (n.b. adjective FP risk noted by ChatGPT) [v2]
    ],
    "et": [  # Estonian
        r"\bEstonian\b",                # en
        r"\bEstnisch\w*\b",             # de
        r"\bestonien\w*\b",             # fr
        r"\bestonio\w*\b",              # es
        r"\bestone\b",                  # it
        r"\bEstisch\b",                 # nl
        r"\bestońsk\w*\b",              # pl
        r"\bestonšt\w*\b",              # cs
        r"\best[óo]n\w*\b",             # sk/pt-ish — estón-/eston- [v2]
        r"\bésztü?l?\w*\b",             # hu — észt
        r"\bεσθονικ\w*\b",                  # el
        r"\beston[ăa]\b",               # ro
        r"\bestnisk\w*\b",              # sv
        r"\bestisk\w*\b",               # da/no — estisk [v2]
        # NOTE: bare \beesti\b removed — too high country FP. Phrase-gated alts below.
        r"\beesti\s+keel\w*\b",         # et phrase — eesti keel [v2 phrase-gating]
        r"\beestikeel\w*\b",            # et compound — eestikeelne [v2]
        r"\bvironkiel\w*\b",            # fi compound — vironkieli/vironkielinen
        r"\bviron\b",                   # fi genitive — viron (in 'viron kieli') [v2]
        r"\bviron\s+kiel\w*\b",         # fi phrase-gated [v2]
        r"\bestonsk\w*\b",              # sl/hr — estonski [v2]
        r"\bestonšč\w*\b",              # sl noun — estonščina [v2]
        r"\bестонск\w*\b",                  # bg [v2]
    ],
}


# ---------------------------------------------------------------------------
# NICE_TO_HAVE_MODIFIERS_BY_SOURCE — patterns indicating "X is a plus, not
# required". A language mention found in proximity (~80 chars) to one of
# these is suppressed from requires_languages.
#
# This is the LOAD-BEARING list (per design-principles.md §4) — the audit
# of our 30 hand-labels found 4 false-positive patterns that all live here:
# wünschenswert, valorable, would be a plus, advantageous.
#
# v2 — extensive ChatGPT additions for Scandinavian/Slavic "is a merit / not
# a requirement" idioms grounded in real JD scraping evidence (Swedish
# 'meriterande men inte ett krav', Danish 'en fordel, men ikke et krav',
# Finnish 'katsotaan eduksi, mutta ei ole välttämätöntä', Slovenian
# 'prednost, ni pa nujno', Croatian 'prednost, ali nije uvjet', Bulgarian
# 'предимство, но не е задължително', Estonian 'tuleb kasuks').
# ---------------------------------------------------------------------------

NICE_TO_HAVE_MODIFIERS_BY_SOURCE: dict[str, list[str]] = {
    # ===== HIGH CONFIDENCE =====
    "en": [
        r"\bplus\b",
        r"\badvantageous\b",
        r"\bnice[\s-]to[\s-]have\b",
        r"\bnice to have\b",
        r"\bgood[\s-]to[\s-]have\b",
        r"\ba\s+plus\b",
        r"\bvalued\b",
        r"\bwelcome\b",
        r"\bbeneficial\b",
        r"\bpreferred\b",
        r"\bdesirable\b",
        r"\basset\b",
        r"\bbonus\b",
        r"\boptional\b",
        r"\bappreciated\b",
        r"\bideally\b",
        # v2 ChatGPT — negation and explicit "not required" patterns
        r"\bnot\s+(?:required|mandatory|essential|a\s+must)\b",
        r"\bno\s+(?:need|requirement)\s+(?:to\s+know|for)\b",
        r"\b(?:would\s+be|is|are)\s+(?:an?\s+)?(?:advantage|asset|bonus|plus)\b",
        r"\b(?:considered|seen)\s+as\s+(?:an?\s+)?(?:advantage|asset|plus)\b",
        r"\bdesirable\s+but\s+not\s+(?:essential|required|mandatory)\b",
        r"\bpreferred\s+but\s+not\s+(?:required|mandatory|essential)\b",
        r"\bfluency\s+(?:is\s+)?not\s+(?:required|essential|mandatory)\b",
    ],
    "de": [
        r"\bwünschenswert\w*\b",
        r"\bvon Vorteil\b",
        r"\bidealerweise\b",
        r"\bplus\b",
        r"\bbonus\b",
        r"\bwillkommen\b",
        r"\bnice[\s-]to[\s-]have\b",
        r"\bgerne gesehen\b",
        r"\bvorteilhaft\b",
        # v2 ChatGPT — German negation patterns
        r"\bnicht\s+(?:erforderlich|notwendig|zwingend|vorausgesetzt)\b",
        r"\bkein(?:e|en|er|es)?\s+(?:Muss|Pflicht|Voraussetzung|Erfordernis)\b",
        r"\b(?:wäre|ist)\s+(?:ein\s+)?(?:Plus|Vorteil)\b",
        r"\bvon\s+Vorteil,\s*(?:aber\s*)?nicht\s+(?:erforderlich|zwingend)\b",
        r"\bgern[e]?\s+gesehen\b",
        r"\boptional\b",
    ],
    "fr": [
        r"\bsouhait[éeè]\w*\b",
        r"\bappréci[éeè]\w*\b",
        r"\batout\b",
        r"\bun plus\b",
        r"\bbonus\b",
        r"\bid[éeè]alement\b",
        r"\bbienvenu\w*\b",
        r"\bplus\b",
        # v2 ChatGPT — French negation / "would be" patterns
        r"\bnon\s+(?:requis|obligatoire|exig[ée]s?|indispensable)\b",
        r"\bpas\s+(?:obligatoire|indispensable|nécessaire|requis)\b",
        r"\bserait\s+(?:un\s+)?(?:atout|plus)\b",
        r"\bconstitue(?:rait)?\s+(?:un\s+)?(?:atout|plus)\b",
        r"\batouts?\b",
        r"\bappr[ée]ciable\b",
        r"\boptionnel\w*\b",
    ],
    "es": [
        r"\bvalorable\b",
        r"\bplus\b",
        r"\bdeseable\b",
        r"\bbonus\b",
        r"\bbienvenid\w*\b",
        r"\bse valor\w*\b",          # "se valorará / se valora"
        r"\bidealmente\b",
        r"\bpreferentemente\b",
        # v2 ChatGPT — Spanish negation / "será plus" patterns
        r"\bno\s+(?:es\s+)?(?:obligatori[oa]|imprescindible|requerid[oa]|necesari[oa])\b",
        r"\bno\s+se\s+requiere\b",
        r"\bser[áa]\s+(?:un\s+)?(?:plus|valorad[oa]|ventaja)\b",
        r"\bse\s+valorar[áa]\s+positivamente\b",
        r"\bse\s+tendr[áa]\s+en\s+cuenta\b",
        r"\bvalorable\s+pero\s+no\s+(?:imprescindible|obligatori[oa])\b",
        r"\bpreferible\b",
    ],
    "it": [
        r"\bpreferibile\b",
        r"\bgradit\w*\b",
        r"\bplus\b",
        r"\bapprezzat\w*\b",
        r"\bcostituisce un plus\b",
        r"\bbenvenuto\b",
        r"\bidealmente\b",
        # v2 ChatGPT — Italian negation / "costituisce un plus" patterns
        r"\bnon\s+(?:richiest[oa]|obbligatori[oa]|necessari[oa]|indispensabile)\b",
        r"\bnon\s+(?:è|e')\s+(?:un\s+)?(?:requisito|obbligo)\b",
        r"\bcostituis(?:ce|cono)\s+(?:un\s+)?(?:plus|vantaggio)\b",
        r"\brappresenta\s+(?:un\s+)?(?:plus|vantaggio)\b",
        r"\bsar[àa]\s+(?:considerat[oa]\s+)?(?:un\s+)?(?:plus|vantaggio)\b",
        r"\bpreferibilmente\b",
        r"\bnon\s+vincolante\b",
    ],
    "pt": [
        r"\bpreferenc\w*\b",
        r"\bplus\b",
        r"\bdesej[áa]vel\b",
        r"\bvalorizad\w*\b",
        r"\bbem[\s-]vind\w*\b",
        r"\bidealmente\b",
        # v2 ChatGPT — Portuguese negation / "será valorizado" patterns
        r"\bn[ãa]o\s+(?:é\s+)?(?:obrigat[óo]ri[oa]|necess[áa]ri[oa]|essencial|mandat[óo]ri[oa]|requerid[oa])\b",
        r"\bn[ãa]o\s+ser[áa]\s+(?:um\s+)?(?:requisito|crit[ée]rio\s+obrigat[óo]rio)\b",
        r"\bser[áa]\s+(?:uma?\s+)?(?:mais[-\s]?valia|vantagem|diferencial|plus)\b",
        r"\bconstitui\s+(?:uma?\s+)?(?:vantagem|mais[-\s]?valia)\b",
        r"\bvalorizamos\b",
        r"\bser[áa]\s+valorizad\w*\b",
    ],
    "nl": [
        r"\bplus\b",
        r"\bpre\b",
        r"\bpr[ée]\b",                  # accented Dutch/Flemish 'pré' [v2]
        r"\bbonus\b",
        r"\bwenselijk\b",
        r"\baan(?:bevolen|gemoedigd)\b",
        r"\bidealiter\b",
        # v2 ChatGPT — Dutch "is een plus / mooi meegenomen" patterns
        r"\bis\s+(?:een\s+)?(?:plus|pré|pre|voordeel)\b",
        r"\b(?:niet\s+vereist|geen\s+vereiste|niet\s+verplicht|geen\s+must)\b",
        r"\bniet\s+noodzakelijk\b",
        r"\bstrekt\s+tot\s+aanbeveling\b",
        r"\bmooi\s+meegenomen\b",
        r"\bbij\s+voorkeur\b",
        r"\bgewenst\b",
    ],
    # ===== MEDIUM CONFIDENCE =====
    "pl": [
        r"\bmile widzian\w*\b",
        r"\batut\w*\b",
        r"\bplus\b",
        r"\bpreferowan\w*\b",
        r"\bdodatkow\w* atut\b",
        r"\bbonus\b",
        # v2 ChatGPT — Polish negation / "będzie atutem" patterns
        r"\bnie\s+(?:jest\s+)?(?:wymagan[eaey]|konieczn[eyae])\b",
        r"\bbrak\s+wymogu\b",
        r"\bbędzie\s+(?:dodatkowym\s+)?atutem\b",
        r"\bstanowi\s+(?:dodatkowy\s+)?atut\b",
        r"\bdodatkowym\s+atutem\b",
        r"\bpreferencyjn\w*\b",
    ],
    "cs": [
        r"\bvítan\w*\b",
        r"\bvýhodou\b",
        r"\bplus\b",
        r"\bbonus\b",
        r"\bideální\b",
        # v2 ChatGPT — Czech negation / "není podmínkou" patterns
        r"\bnen[ií]\s+(?:podm[ií]nkou|nutn[ée]|vyžadov[aá]n[ao]?)\b",
        r"\bnen[ií]\s+nutnost[ií]\b",
        r"\bvýhodou\s+(?:je|bude)\b",
        r"\bpovažujeme\s+za\s+výhodu\b",
        r"\buvítáme\b",
        r"\bvítáme\b",                  # Gemini v2 — bare "vítáme" (we welcome)
        r"\bpreferov[aá]n[ao]?\b",
    ],
    "sk": [
        r"\bvítan\w*\b",
        r"\bvýhod\w*\b",
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Slovak negation / "výhodou je" patterns
        r"\bnie\s+je\s+(?:podmienkou|nutn[ée]|povinn[ée]|vyžadovan[áaé]?)\b",
        r"\bnie\s+je\s+potrebn[ée]\b",
        r"\bvýhodou\s+(?:je|bude)\b",
        r"\bpovažujeme\s+za\s+výhodu\b",
        r"\buvítame\b",
        r"\bpreferovan[éeá]\b",
    ],
    "hu": [
        r"\belőny\w*\b",
        r"\bpluss?z\b",
        r"\bbonusz\b",
        r"\bideál\w*\b",
        r"\bkívánatos\b",
        # v2 ChatGPT — Hungarian negation / "előny, de nem feltétel"
        r"\bnem\s+(?:elvárás|követelmény|feltétel|szükséges|kötelező)\b",
        r"\belőnyt\s+jelent\b",
        r"\belőny,\s*de\s+nem\s+(?:feltétel|elvárás|kötelező)\b",
        r"\belőnyben\s+részesül\b",
        r"\bpluszt\s+jelent\b",
    ],
    "el": [
        r"\bεπιθυμητ\w*",
        r"\bπλεονέκτημα\b",
        r"\bπλεονεκτικ\w*",
        r"\bμπόνους\b",
        # v2 ChatGPT — Greek negation / "θα θεωρηθεί πλεονέκτημα"
        r"δεν\s+(?:απαιτείται|είναι\s+(?:απαραίτητο|υποχρεωτικό|προαπαιτούμενο))",
        r"θα\s+(?:θεωρηθεί|αποτελέσει)\s+(?:πλεον[έε]κτημα|επιπλέον\s+προσόν)",
        r"επιπλέον\s+προσόν",
        r"\bπροαιρετικ\w*\b",
    ],
    "ro": [
        r"\bavantaj\w*\b",
        r"\bplus\b",
        r"\bpreferabil\b",
        r"\bbonus\b",
        r"\bideal\b",
        # v2 ChatGPT — Romanian negation / "constituie un avantaj"
        r"\bnu\s+(?:este\s+)?(?:obligatoriu|necesar[ăa]?|cerut[ăa])\b",
        r"\bnu\s+este\s+nevoie\b",
        r"\bnu\s+constituie\s+(?:o\s+)?cerin[țt][ăa]\b",
        r"\bconstituie\s+(?:un\s+)?avantaj\b",
        r"\breprezint[ăa]\s+(?:un\s+)?avantaj\b",
        r"\bse\s+consider[ăa]\s+(?:un\s+)?avantaj\b",
        r"\bar\s+fi\s+(?:un\s+)?plus\b",
    ],
    # ===== LOW CONFIDENCE — heavily expanded by v2 review =====
    "sv": [
        r"\bmeriterande\b",
        r"\bfördel\w*\b",                # n.b. ChatGPT flagged: prefer phrase-gated forms below
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Swedish "ej krav / meriterande men inte ett krav"
        r"\binte\s+(?:ett\s+)?krav\b",
        r"\bej\s+(?:ett\s+)?krav\b",
        r"\bmeriterande\s+men\s+inte\s+(?:ett\s+)?krav\b",
        r"\b(?:ses|ser\s+vi)\s+som\s+meriterande\b",
        r"\bdet\s+är\s+meriterande\b",
        r"\bönskvärt\b",
        r"\bvärdefullt\s+men\s+inte\s+(?:ett\s+)?krav\b",
        r"\ben\s+fördel\s+men\s+inte\s+(?:ett\s+)?krav\b",
        r"\bfördelaktigt\b",
        r"\bmerit\b",                    # Gemini v2 — bare "merit" (Swedish)
    ],
    "da": [
        r"\bfordel\w*\b",                # n.b. phrase-gated forms below preferred
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Danish "ikke et krav / en fordel men ikke et krav"
        r"\bikke\s+(?:et\s+)?krav\b",
        r"\bikke\s+nødvendigt\b",
        r"\ben\s+fordel(?:,?\s+men\s+ikke\s+et\s+krav)?\b",
        r"\bfordel\s+men\s+ikke\s+et\s+krav\b",
        r"\bønskeligt\b",
        r"\bforetrukket\b",
        r"\bvil\s+være\s+en\s+fordel\b",
        r"\bses\s+som\s+en\s+fordel\b",
    ],
    "no": [
        r"\bfordel\w*\b",
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Norwegian "ikke et krav / en fordel"
        r"\bikke\s+(?:et\s+)?krav\b",
        r"\bikke\s+nødvendig\b",
        r"\ben\s+fordel(?:,?\s+men\s+ikke\s+et\s+krav)?\b",
        r"\bønskelig\b",
        r"\bforetrukket\b",
        r"\bvil\s+være\s+en\s+fordel\b",
        r"\bses\s+på\s+som\s+en\s+fordel\b",
    ],
    "fi": [
        r"\beduksi\b",
        r"\bplussa\b",
        r"\bplussaa\b",                  # v2 — partitive case (more common than nominative in JDs)
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Finnish "katsotaan eduksi / ei ole välttämätöntä"
        r"\bkatsotaan\s+eduksi\b",
        r"\beduksi,\s*mutta\s+ei\s+ole\s+välttämätöntä\b",
        r"\bei\s+ole\s+(?:välttämätöntä|pakollista|edellytys|vaatimus)\b",
        r"\bei\s+edellytetä\b",
        r"\bei\s+vaadita\b",
        r"\btoivottavaa\b",
        r"\bhyödyksi\b",
        r"\barvostamme\b",               # Gemini v2 — "we appreciate"
        r"\bsuositeltava\b",             # Gemini v2 — "recommended"
    ],
    "sl": [
        r"\bprednost\b",
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Slovenian "ni pa nujno / je prednost"
        r"\bni\s+(?:pogoj|obvezen|obvezno|zahtevan[ao]?)\b",
        r"\bni\s+pa\s+nujno\b",
        r"\bprednost(?:,?\s+ni\s+pa\s+nujno)?\b",
        r"\bje\s+prednost\b",
        r"\bzaželen[ao]?\b",
        r"\bzaželeno\s+je\b",
        r"\bdobrodošl[ao]\b",
        r"\bse\s+šteje\s+kot\s+prednost\b",
        r"\bželeno\b",                   # Gemini v2 — "desired"
    ],
    "hr": [
        r"\bprednost\b",
        r"\bplus\b",
        r"\bbonus\b",
        # v2 ChatGPT — Croatian "nije uvjet / prednost je"
        r"\bnije\s+(?:uvjet|uslov|obvezno|obavezan|nužno|potrebno)\b",
        r"\bali\s+nije\s+uvjet\b",
        r"\bprednost(?:,?\s+ali\s+nije\s+uvjet)?\b",
        r"\bprednost\s+je\b",
        r"\bpoželjno\b",
        r"\bpoželjn[ao]\b",
        r"\bsmatrat\s+će\s+se\s+prednošću\b",
        r"\bse\s+smatra\s+prednošću\b",
    ],
    "bg": [
        r"\bпредимство\b",
        r"\bплюс\b",
        r"\bбонус\b",
        # v2 ChatGPT — Bulgarian "не е задължително / се счита за предимство"
        r"не\s+е\s+(?:задължителн\w*|изискван\w*|необходим\w*)",
        r"не\s+се\s+изисква",
        r"(?:ще\s+се\s+)?счита\s+за\s+предимство",
        r"се\s+счита\s+за\s+предимство",
        r"предимство,\s*но\s+не\s+е\s+задължителн\w*",
        r"за\s+предпочитане",
        r"\bпожелателн\w*\b",
    ],
    "et": [
        r"\beelis\w*\b",
        r"\bplus\b",
        r"\bboonus\b",
        # v2 ChatGPT — Estonian "tuleb kasuks / ei ole nõutav"
        r"\btuleb\s+kasuks\b",
        r"\bei\s+ole\s+(?:nõutav|kohustuslik|vajalik)\b",
        r"\bei\s+nõuta\b",
        r"\bei\s+pea\s+oskama\b",
        r"\beeliseks\b",
        r"\bon\s+eeliseks\b",
        r"\bannab\s+eelise\b",
        r"\bsoovituslik\b",
        r"\bsoovitav\b",
    ],
}

# ---------------------------------------------------------------------------
# Universal exclusions (apply regardless of source language)
# ---------------------------------------------------------------------------
UNIVERSAL_NICE_TO_HAVE = [
    r"\bplus\b",
    r"\bbonus\b",
    r"\bnice[\s-]to[\s-]have\b",
]


# ---------------------------------------------------------------------------
# DO_NOT_ADD_STANDALONE_QUANTIFIER_SUPPRESSORS — bare quantifier patterns
# that LOOK like "language is optional" but actually mean "language is
# REQUIRED at low CEFR level" (e.g. "basic English" = English required at
# A2, not optional).
#
# Insight from ChatGPT v2 review. These are documented here as a cautionary
# list, NOT included in the suppression tables. If validation in 4a-ii
# discovers concrete cases where a JD uses one of these phrases as a
# *genuine* opt-out signal (e.g. "basic English would be a plus, but not
# required"), gate it as a phrase like "basic ... but not required" and
# add to NICE_TO_HAVE_MODIFIERS_BY_SOURCE; do NOT add the bare quantifier.
# ---------------------------------------------------------------------------
DO_NOT_ADD_STANDALONE_QUANTIFIER_SUPPRESSORS: dict[str, list[str]] = {
    "en": [r"\bbasic\b", r"\brudimentary\b", r"\belementary\b"],
    "de": [r"\bGrundkenntnisse\b", r"\bBasiskenntnisse\b"],
    "fr": [r"\bnotions\b", r"\bniveau\s+de\s+base\b"],
    "es": [r"\bnivel\s+b[áa]sico\b", r"\bconocimientos\s+b[áa]sicos\b"],
    "it": [r"\blivello\s+base\b", r"\bconoscenza\s+base\b"],
    "pt": [r"\bnível\s+b[áa]sico\b", r"\bconhecimentos\s+b[áa]sicos\b"],
    "nl": [r"\bbasiskennis\b"],
    "pl": [r"\bpodstawow[ae]\b"],
    "cs": [r"\bzákladní\s+znalost\b"],
    "sk": [r"\bzákladn[áé]\s+znalosť\b"],
    "hu": [r"\balapfok\w*\b"],
    "el": [r"\bβασικ\w*\b"],
    "ro": [r"\bnivel\s+de\s+baz[ăa]\b"],
    "sv": [r"\bgrundläggande\b"],
    "da": [r"\bgrundlæggende\b"],
    "no": [r"\bgrunnleggende\b"],
    "fi": [r"\bperustaso\w*\b", r"\balkeet\b"],
    "sl": [r"\bosnovn\w*\b"],
    "hr": [r"\bosnovn\w*\b"],
    "bg": [r"\bосновн\w*\b"],
    "et": [r"\balgtasem\w*\b", r"\bpõhitasem\w*\b"],
}


# ---------------------------------------------------------------------------
# Compiled-regex caches — built lazily on first use of each function.
# ---------------------------------------------------------------------------

def _compile_lang_names() -> dict[str, list[re.Pattern]]:
    return {
        code: [re.compile(p, re.IGNORECASE | re.UNICODE) for p in pats]
        for code, pats in _LANGUAGE_NAMES_RAW.items()
    }


def _compile_modifiers(table: dict[str, list[str]]) -> dict[str, list[re.Pattern]]:
    return {
        code: [re.compile(p, re.IGNORECASE | re.UNICODE) for p in pats]
        for code, pats in table.items()
    }


LANGUAGE_NAMES = _compile_lang_names()
NICE_TO_HAVE_MODIFIERS = _compile_modifiers(NICE_TO_HAVE_MODIFIERS_BY_SOURCE)
UNIVERSAL_NICE_TO_HAVE_PATTERNS = [
    re.compile(p, re.IGNORECASE | re.UNICODE) for p in UNIVERSAL_NICE_TO_HAVE
]


# ---------------------------------------------------------------------------
# Confidence tier metadata (for validation reports)
# ---------------------------------------------------------------------------
CONFIDENCE_TIER: dict[str, str] = {
    "en": "HIGH", "de": "HIGH", "fr": "HIGH", "es": "HIGH", "it": "HIGH",
    "pt": "HIGH", "nl": "HIGH",
    "pl": "MEDIUM", "cs": "MEDIUM", "sk": "MEDIUM", "hu": "MEDIUM",
    "el": "MEDIUM", "ro": "MEDIUM",
    "sv": "LOW", "da": "LOW", "no": "LOW", "fi": "LOW",
    "sl": "LOW", "hr": "LOW", "bg": "LOW", "et": "LOW",
}


if __name__ == "__main__":
    # Quick sanity prints
    total_name_patterns = sum(len(v) for v in _LANGUAGE_NAMES_RAW.values())
    total_modifier_patterns = sum(len(v) for v in NICE_TO_HAVE_MODIFIERS_BY_SOURCE.values())
    print(f"LANGUAGE_NAMES:    {len(_LANGUAGE_NAMES_RAW)} target langs, "
          f"{total_name_patterns} total name patterns "
          f"(avg {total_name_patterns / len(_LANGUAGE_NAMES_RAW):.1f} per lang)")
    print(f"NICE_TO_HAVE:      {len(NICE_TO_HAVE_MODIFIERS_BY_SOURCE)} source langs, "
          f"{total_modifier_patterns} total modifier patterns "
          f"(avg {total_modifier_patterns / len(NICE_TO_HAVE_MODIFIERS_BY_SOURCE):.1f} per lang)")
    by_tier = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for tier in CONFIDENCE_TIER.values():
        by_tier[tier] += 1
    print(f"Confidence tiers:  {by_tier}")
    do_not_add_count = sum(len(v) for v in DO_NOT_ADD_STANDALONE_QUANTIFIER_SUPPRESSORS.values())
    print(f"DO NOT add (docs): {do_not_add_count} quantifier suppressor patterns "
          "(deliberately excluded; would suppress real low-CEFR requirements)")
