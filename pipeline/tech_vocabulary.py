"""Phase 4 — Tech-stack vocabulary (production patterns).

Single source of truth for the tech-stack heuristic matcher (Increment 5) and
the future app's tech filter UI. Mirrors the file shape of `lang_vocabulary.py`
and `years_vocabulary.py`: multiple constant tables, no runtime logic.

Tables in this file:
  - TECH_TERMS              — canonical tech names with regex patterns + aliases
  - REQUIRED_MARKERS        — multilingual phrases that signal "required" modality (3b)
  - NICE_TO_HAVE_MARKERS    — multilingual phrases that signal "nice-to-have" (3b)
  - REQUIRED_HEADERS        — multilingual section headers ("Required:", "Erforderlich:") (3b)
  - NICE_TO_HAVE_HEADERS    — multilingual section headers ("Nice to have:", "Plus:") (3b)
  - STACK_LIST_PRECEDERS    — prefixes ("Tech stack:", "We use:") that flip default modality (3b)
  - EXCLUDE_NAMES           — string-match exclusions (3c)
  - GO_PROXIMITY_TOKENS     — set of stack tokens that validate bare "Go" as the language

Build status:
  - 3a (this commit): structure + 4 schema-illustration entries + Go-proximity logic
  - 3b (next): EN/DE/FR modality markers + section headers
  - 3c (after): full TECH_TERMS curation from discovery aggregate + hand-extension

# How TECH_TERMS is composed (per design-principles §7 persona-agnostic design)

The vocabulary is built from two sources, each with its own justification:

  1. **Discovery-surfaced terms (~250-300 entries)** — terms with `count >= 2`
     from the Phase 4a aggregated output (`pipeline/data/tech_phase4/
     vocabulary_aggregated.json`, 1,039 distinct terms surfaced via Ollama
     llama3.1:8b on the 780-record v2 extended pool). Justification: empirical;
     the data shows these are real tech mentions in the corpus.

  2. **Hand-extension terms (~20-30 entries)** — small-shop European web-dev
     tech that the role-tagged corpus structurally under-samples (the role
     classifier favours senior MNC titles; small-shop PHP/CMS/junior-frontend
     work is mostly in local-language JDs the heuristic missed). Justification:
     documented corpus bias in `docs/investigation/tech_phase4_discovery.md`
     "Documented residual limitation" section; mitigates the discovery gap so
     candidates filtering on small-shop tech still get coverage.

Neither source is privileged for any specific candidate persona. The hand-
extension list addresses a corpus-shape limitation, not a developer profile —
a junior PHP candidate in Berlin and a senior cloud architect in Lisbon both
need the vocabulary to recognize the tech in JDs they're considering.

# Modality classification rules (mirrors Phase 2's calibrated classifier)

  1. Section header sets the *baseline* modality for the bullet/comma list that
     follows, until the next section break or a 2-line gap.
  2. Within the section, parenthesized post-window qualifiers ("(plus)") override
     the section default.
  3. Otherwise: nearest-marker proximity within ±80 chars of the term.
  4. In a bare stack list (preceded by "Tech stack:" / "We use:"), default to
     "required" unless a nice-to-have marker is in proximity.

The classifier itself lives in pipeline/tech_extract.py (Increment 5).
"""
from __future__ import annotations

# --------------------------------------------------------------------------- #
#  TECH_TERMS — canonical patterns
# --------------------------------------------------------------------------- #
#
# Each entry is a dict. Field shapes:
#   name (str): canonical display name (used in UI). e.g. "Python", "Kafka", ".NET".
#   category (str): one of {language, framework, library, database,
#                            cloud_platform, cloud_service, devops_tool, data_tool,
#                            enterprise_software, operating_system, other}.
#                   Methodologies (Scrum, MLOps, Agile etc.) are deliberately
#                   excluded — they are not stack-filter material.
#   patterns (list[str]): list of regex patterns. Per-pattern case sensitivity:
#                          add `(?i)` inline at the start of a pattern for
#                          case-insensitive matching; omit it for case-sensitive.
#                          Word boundaries (\b) are critical for short names.
#   aliases (list[str]): synonym names the LLM produced for this term during
#                         discovery. Used for normalization in the discovery
#                         aggregator; not used by the runtime matcher.
#   requires_proximity (bool, optional): if True, the bare-name pattern only
#                          counts as a match when another stack token is within
#                          ±50 chars (see GO_PROXIMITY_TOKENS for the 'Go' case).
#   notes (str, optional): free-form notes about pattern design or false-positive
#                           handling. Intended to document non-obvious regex
#                           decisions for future maintainers, NOT to flag terms
#                           as priority for any specific candidate.
#
# Schema-illustration entries below (4) are present in 3a to demonstrate distinct
# regex shapes the matcher must handle:
#   - simple word-boundary case            → Python
#   - name-collision (negative lookahead)  → Java (avoid matching JavaScript)
#   - leading non-word character            → .NET (literal leading dot)
#   - trailing non-word character           → C# (no right-side word boundary)
#
# 3c will populate TECH_TERMS in full from the discovery aggregate (~250-300
# entries after alias-merge and curation) plus the hand-extension list (~20-30
# small-shop web-dev terms). The four entries below will remain — they're
# representative members of the final vocabulary, not placeholders.

TECH_TERMS: list[dict] = [

    # ----- language -----
    {
        "name": 'Python',
        "category": 'language',
        "patterns": ['(?i)\\bPython\\b'],
        "aliases": ['Python'],
        "notes": (
            'Simple word-boundary case. Highest-volume term in discovery (312 '
            "mentions across 780 records). No false-positive risk — 'python' as "
            'English vocabulary (the snake) is rare in JD prose and harmless.'
        ),
    },
    {
        "name": 'Java',
        "category": 'language',
        "patterns": ['(?i)\\bJava\\b(?!Script)'],
        "aliases": ['Java'],
        "notes": (
            'NEGATIVE LOOKAHEAD `(?!Script)` is critical — without it, every '
            "'JavaScript' mention would also count as 'Java'. Classic regex gotcha; "
            'the lookahead consumes nothing but blocks the match when the next '
            "characters are 'Script'. Discovery: 113 mentions."
        ),
    },
    {
        "name": 'SQL',
        "category": 'language',
        "patterns": ['(?i)\\bSQL\\b'],
        "aliases": ['SQL'],
        "notes": 'Discovery: 111 mentions.',
    },
    {
        "name": 'TypeScript',
        "category": 'language',
        "patterns": ['(?i)\\bTypeScript\\b'],
        "aliases": ['TypeScript'],
        "notes": 'Discovery: 74 mentions.',
    },
    {
        "name": 'Go',
        "category": 'language',
        "patterns": [
            '\\bGolang\\b',
            '\\bGo\\b',
        ],
        "aliases": ['Go', 'Golang'],
        "notes": (
            "Bare '\\bGo\\b' requires proximity validation by GO_PROXIMITY_TOKENS in "
            "the matcher (see Increment 5). 'Golang' (separate pattern) is "
            "unambiguous. Without proximity check, the verb 'go' would produce "
            'massive false positives. Discovery: 43+22 mentions (Go + Golang).'
        ),
    },
    {
        "name": 'JavaScript',
        "category": 'language',
        "patterns": ['(?i)\\bJavaScript\\b'],
        "aliases": ['JavaScript'],
        "notes": 'Discovery: 53 mentions.',
    },
    {
        "name": 'Kotlin',
        "category": 'language',
        "patterns": ['(?i)\\bKotlin\\b'],
        "aliases": ['Kotlin'],
        "notes": 'Discovery: 46 mentions.',
    },
    {
        "name": 'Node',
        "category": 'language',
        "patterns": ['(?i)\\bNode(?:\\.?js)?\\b'],
        "aliases": ['Node', 'NodeJS'],
        "notes": "Aliases 'NodeJS', 'Node.js' merge via pattern. Discovery: 30+2+1 mentions.",
    },
    {
        "name": 'C++',
        "category": 'language',
        "patterns": ['\\bC\\+\\+'],
        "aliases": ['C++'],
        "notes": 'Discovery: 35 mentions.',
    },
    {
        "name": 'C#',
        "category": 'language',
        "patterns": ['\\bC#'],
        "aliases": ['C#'],
        "notes": (
            "Pattern has \\b only on the LEFT — '#' is non-word, so a trailing \\b "
            "would never match. Case-sensitive (no IGNORECASE) since 'C#' is always "
            'uppercase-C in JD prose; lowercase would be a typo. Discovery: 30 '
            'mentions.'
        ),
    },
    {
        "name": 'Bash',
        "category": 'language',
        "patterns": ['(?i)\\bBash\\b'],
        "aliases": ['Bash'],
        "notes": 'Discovery: 22 mentions.',
    },
    {
        "name": 'Ruby',
        "category": 'language',
        "patterns": ['(?i)\\bRuby\\b'],
        "aliases": ['Ruby'],
        "notes": 'Discovery: 17 mentions.',
    },
    {
        "name": 'Scala',
        "category": 'language',
        "patterns": ['(?i)\\bScala\\b'],
        "aliases": ['Scala'],
        "notes": 'Discovery: 17 mentions.',
    },
    {
        "name": 'PowerShell',
        "category": 'language',
        "patterns": ['(?i)\\bPowerShell\\b'],
        "aliases": ['PowerShell'],
        "notes": 'Discovery: 16 mentions.',
    },
    {
        "name": 'Swift',
        "category": 'language',
        "patterns": ['(?i)\\bSwift\\b'],
        "aliases": ['Swift'],
        "notes": 'Discovery: 14 mentions.',
    },
    {
        "name": 'PHP',
        "category": 'language',
        "patterns": ['(?i)\\bPHP(?:\\s*\\d+(?:\\.\\d+)*)?\\b'],
        "aliases": ['PHP'],
        "notes": (
            'Version-tolerant pattern: matches PHP, PHP 8, PHP 8.4, PHP 7.4, etc. '
            'All canonicalize to PHP. Discovery: 13 mentions; validation surfaced '
            'version-suffix variants.'
        ),
    },
    {
        "name": 'C',
        "category": 'language',
        "patterns": ['(?i)\\bC\\b'],
        "aliases": ['C'],
        "notes": (
            "Bare '\\bC\\b' requires proximity validation by C_PROXIMITY_TOKENS "
            "in tech_extract.py — calibrated against Phase 4 full-corpus FPs "
            "(Section C, Class C license, etc.). Disambiguating siblings (C++, "
            "C#, C/C++, Objective-C) match their own patterns. Discovery: 12 mentions."
        ),
    },
    {
        "name": 'R',
        "category": 'language',
        "patterns": ['(?i)\\bR\\b'],
        "aliases": ['R'],
        "notes": (
            "Bare '\\bR\\b' requires proximity validation by R_PROXIMITY_TOKENS "
            "in tech_extract.py — calibrated against Phase 4 full-corpus FPs "
            "(R&D, initialisms, etc.). Discovery: 11 mentions."
        ),
    },
    {
        "name": 'Rust',
        "category": 'language',
        "patterns": ['(?i)\\bRust\\b'],
        "aliases": ['Rust'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'MATLAB',
        "category": 'language',
        "patterns": ['(?i)\\bMATLAB\\b'],
        "aliases": ['MATLAB'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Groovy',
        "category": 'language',
        "patterns": ['(?i)\\bGroovy\\b'],
        "aliases": ['Groovy'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'SAS',
        "category": 'language',
        "patterns": ['(?i)\\bSAS\\b'],
        "aliases": ['SAS'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'C/C++',
        "category": 'language',
        "patterns": ['\\bC/C\\+\\+'],
        "aliases": ['C/C++'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'PL/SQL',
        "category": 'language',
        "patterns": ['(?i)\\bPL/SQL\\b'],
        "aliases": ['PL/SQL'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'YAML',
        "category": 'language',
        "patterns": ['(?i)\\bYAML\\b'],
        "aliases": ['YAML'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Kotlin Multiplatform',
        "category": 'language',
        "patterns": ['(?i)\\bKotlin\\ Multiplatform\\b'],
        "aliases": ['Kotlin Multiplatform'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Shell',
        "category": 'language',
        "patterns": ['(?i)\\bShell\\b'],
        "aliases": ['Shell'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'VBA',
        "category": 'language',
        "patterns": ['(?i)\\bVBA\\b'],
        "aliases": ['VBA'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- framework -----
    {
        "name": 'React',
        "category": 'framework',
        "patterns": ['(?i)\\bReact(?:\\.?js)?\\b'],
        "aliases": ['React'],
        "notes": 'Discovery: 64 mentions.',
    },
    {
        "name": 'Spring Boot',
        "category": 'framework',
        "patterns": ['(?i)\\bSpring\\s*Boot\\b'],
        "aliases": ['Spring Boot'],
        "notes": 'Discovery: 34 mentions.',
    },
    {
        "name": 'Angular',
        "category": 'framework',
        "patterns": ['(?i)\\bAngular(?:JS)?\\b'],
        "aliases": ['Angular'],
        "notes": 'Discovery: 32 mentions.',
    },
    {
        "name": 'Spring',
        "category": 'framework',
        "patterns": ['(?i)\\bSpring\\b(?!\\s*Cloud)'],
        "aliases": ['Spring'],
        "notes": 'Discovery: 23 mentions.',
    },
    {
        "name": '.NET',
        "category": 'framework',
        "patterns": [
            '(?i)\\.NET\\b',
            '(?i)\\bASP\\.NET\\b',
        ],
        "aliases": ['.NET'],
        "notes": (
            'Leading literal dot is the WORD-BOUNDARY trigger; \\b activates at the '
            "boundary between non-word ('.') and word ('N'). Two patterns: bare "
            "'.NET' (catches .NET / .NET Core / .NET 6) and 'ASP.NET' (catches "
            'ASP.NET / ASP.NET Web API). Discovery: 15 mentions.'
        ),
    },
    {
        "name": 'iOS',
        "category": 'framework',
        "patterns": ['(?i)\\biOS\\b'],
        "aliases": ['iOS'],
        "notes": 'Discovery: 11 mentions.',
    },
    {
        "name": 'Vue',
        "category": 'framework',
        "patterns": [
            '(?i)\\bVue\\.js\\b',
            '(?i)\\bVue[Jj][Ss]\\b',
            '\\bVue\\s+[23](?:\\.\\d+)*\\b',
            '\\bVue\\b',
        ],
        "aliases": ['Vue'],
        "notes": (
            'Multi-pattern entry. Vue.js / VueJS / Vue 2 / Vue 3 explicit forms '
            'always valid. Bare `\\bVue\\b` matches but needs proximity validation '
            'via VUE_PROXIMITY_TOKENS in tech_vocabulary.py — calibrated against '
            'the Phase 4 validation finding of 86% FP rate on bare Vue in French '
            "text (en vue de, comptes à vue, Vue d'Ensemble, hauteur de vue, point "
            'de vue). Same architecture as Go.'
        ),
    },
    {
        "name": 'Compose',
        "category": 'framework',
        "patterns": ['(?i)\\bCompose\\b'],
        "aliases": ['Compose'],
        "notes": 'Discovery: 9 mentions.',
    },
    {
        "name": 'Spring Cloud',
        "category": 'framework',
        "patterns": ['(?i)\\bSpring\\s*Cloud\\b'],
        "aliases": ['Spring Cloud'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Django',
        "category": 'framework',
        "patterns": ['(?i)\\bDjango\\b'],
        "aliases": ['Django'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Backstage',
        "category": 'framework',
        "patterns": ['(?i)\\bBackstage\\b'],
        "aliases": ['Backstage'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'FastAPI',
        "category": 'framework',
        "patterns": ['(?i)\\bFastAPI\\b'],
        "aliases": ['FastAPI'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Jetpack Compose',
        "category": 'framework',
        "patterns": ['(?i)\\bJetpack\\ Compose\\b'],
        "aliases": ['Jetpack Compose'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Next.js',
        "category": 'framework',
        "patterns": ['(?i)\\bNext\\.js\\b|\\bNextJS\\b'],
        "aliases": ['Next.js', 'NextJS'],
        "notes": (
            "Vercel's React framework. Pattern requires explicit '.js' or 'JS' "
            "suffix — bare '\\bNext\\b' was dropped in Phase 4d to eliminate "
            "corpus-scale FPs ('next year', 'next step'). Discovery: 4 mentions."
        ),
    },
    {
        "name": 'Ruby on Rails',
        "category": 'framework',
        "patterns": ['(?i)\\bRuby\\ on\\ Rails\\b'],
        "aliases": ['Ruby on Rails'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'SwiftUI',
        "category": 'framework',
        "patterns": ['(?i)\\bSwiftUI\\b'],
        "aliases": ['SwiftUI'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'ASP.NET Web API',
        "category": 'framework',
        "patterns": ['(?i)\\bASP\\.NET\\ Web\\ API\\b'],
        "aliases": ['ASP.NET Web API'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Flask',
        "category": 'framework',
        "patterns": ['(?i)\\bFlask\\b'],
        "aliases": ['Flask'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'AngularJS',
        "category": 'framework',
        "patterns": ['(?i)\\bAngularJS\\b'],
        "aliases": ['AngularJS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Axon Framework',
        "category": 'framework',
        "patterns": ['(?i)\\bAxon\\ Framework\\b'],
        "aliases": ['Axon Framework'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Express.js',
        "category": 'framework',
        "patterns": ['(?i)\\bExpress\\.js\\b|\\bExpressJS\\b'],
        "aliases": ['Express.js', 'ExpressJS'],
        "notes": (
            "Node.js web framework. Pattern requires explicit '.js' or 'JS' "
            "suffix — bare '\\bExpress\\b' was dropped in Phase 4d to eliminate "
            "corpus-scale FPs ('express delivery', 'express service'). "
            "Discovery: 2 mentions."
        ),
    },
    {
        "name": 'Magento2',
        "category": 'framework',
        "patterns": ['(?i)\\bMagento2\\b'],
        "aliases": ['Magento2'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Quarkus',
        "category": 'framework',
        "patterns": ['(?i)\\bQuarkus\\b'],
        "aliases": ['Quarkus'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'React Native',
        "category": 'framework',
        "patterns": ['(?i)\\bReact\\ Native\\b'],
        "aliases": ['React Native'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Shopify',
        "category": 'framework',
        "patterns": ['(?i)\\bShopify\\b'],
        "aliases": ['Shopify'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Symfony',
        "category": 'framework',
        "patterns": ['(?i)\\bSymfony\\b'],
        "aliases": ['Symfony'],
        "notes": (
            'Hand-extension reinforcement. Discovery: 2 mentions; corpus '
            'under-samples. Discovery: 2 mentions.'
        ),
    },
    {
        "name": 'Unity',
        "category": 'framework',
        "patterns": ['(?i)\\bUnity\\b'],
        "aliases": ['Unity'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'WooCommerce',
        "category": 'framework',
        "patterns": ['(?i)\\bWooCommerce\\b'],
        "aliases": ['WooCommerce'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Astro',
        "category": 'framework',
        "patterns": ['(?i)\\bAstro\\b(?!\\w)'],
        "aliases": ['Astro'],
        "notes": (
            "Hand-extension. Web framework. Pattern excludes 'Astrobiology' / "
            "'Astronomy' compound words via negative lookahead."
        ),
    },
    {
        "name": 'CakePHP',
        "category": 'framework',
        "patterns": ['(?i)\\bCakePHP\\b'],
        "aliases": ['CakePHP'],
        "notes": 'Hand-extension. PHP framework.',
    },
    {
        "name": 'CodeIgniter',
        "category": 'framework',
        "patterns": ['(?i)\\bCodeIgniter\\b'],
        "aliases": ['CodeIgniter'],
        "notes": 'Hand-extension. PHP framework.',
    },
    {
        "name": 'Drupal',
        "category": 'framework',
        "patterns": ['(?i)\\bDrupal\\b'],
        "aliases": ['Drupal'],
        "notes": 'Hand-extension. CMS.',
    },
    {
        "name": 'Laravel',
        "category": 'framework',
        "patterns": ['(?i)\\bLaravel\\b'],
        "aliases": ['Laravel'],
        "notes": (
            'Hand-extension. Discovery: 1 mention; corpus under-samples small-shop '
            "European PHP/Laravel work. See discovery report 'Documented residual "
            "limitation'. Required regardless of corpus frequency for any candidate "
            'filtering PHP work.'
        ),
    },
    {
        "name": 'Nuxt',
        "category": 'framework',
        "patterns": ['(?i)\\bNuxt(?:\\.?js)?\\b'],
        "aliases": ['Nuxt', 'Nuxt.js'],
        "notes": 'Hand-extension. Vue meta-framework.',
    },
    {
        "name": 'Remix',
        "category": 'framework',
        "patterns": ['(?i)\\bRemix\\b'],
        "aliases": ['Remix'],
        "notes": 'Hand-extension. React-based meta-framework.',
    },
    {
        "name": 'Solid',
        "category": 'framework',
        "patterns": [
            '(?i)\\bSolidJS\\b',
            '(?i)\\bSolid\\.js\\b',
        ],
        "aliases": ['Solid', 'SolidJS', 'Solid.js'],
        "notes": (
            'Hand-extension. Reactive UI library. Pattern is strict (SolidJS or '
            "Solid.js) to avoid matching 'solid' as adjective."
        ),
    },
    {
        "name": 'SvelteKit',
        "category": 'framework',
        "patterns": ['(?i)\\bSvelteKit\\b'],
        "aliases": ['SvelteKit'],
        "notes": (
            "Hand-extension. Svelte's meta-framework. (Svelte itself surfaces in "
            'discovery if present.)'
        ),
    },
    {
        "name": 'WordPress',
        "category": 'framework',
        "patterns": ['(?i)\\bWord[Pp]ress\\b'],
        "aliases": ['WordPress', 'Wordpress'],
        "notes": (
            'Hand-extension. Most-popular CMS. Discovery: 0 mentions; corpus '
            'under-samples small-shop CMS work.'
        ),
    },

    # ----- library -----
    {
        "name": 'PyTorch',
        "category": 'library',
        "patterns": ['(?i)\\bPyTorch\\b'],
        "aliases": ['PyTorch'],
        "notes": 'Discovery: 33 mentions.',
    },
    {
        "name": 'dbt',
        "category": 'library',
        "patterns": ['(?i)\\bdbt\\b'],
        "aliases": ['dbt'],
        "notes": 'Discovery: 30 mentions.',
    },
    {
        "name": 'TensorFlow',
        "category": 'library',
        "patterns": ['(?i)\\bTensorFlow\\b'],
        "aliases": ['TensorFlow'],
        "notes": 'Discovery: 28 mentions.',
    },
    {
        "name": 'PySpark',
        "category": 'library',
        "patterns": ['(?i)\\bPySpark\\b'],
        "aliases": ['PySpark'],
        "notes": 'Discovery: 24 mentions.',
    },
    {
        "name": 'HTML',
        "category": 'library',
        "patterns": ['(?i)\\bHTML\\b'],
        "aliases": ['HTML'],
        "notes": 'Discovery: 17 mentions.',
    },
    {
        "name": 'scikit-learn',
        "category": 'library',
        "patterns": ['(?i)\\bscikit\\-learn\\b'],
        "aliases": ['scikit-learn'],
        "notes": 'Discovery: 16 mentions.',
    },
    {
        "name": 'Jest',
        "category": 'library',
        "patterns": ['(?i)\\bJest\\b'],
        "aliases": ['Jest'],
        "notes": 'Discovery: 15 mentions.',
    },
    {
        "name": 'Pandas',
        "category": 'library',
        "patterns": ['(?i)\\bPandas\\b'],
        "aliases": ['Pandas'],
        "notes": 'Discovery: 14 mentions.',
    },
    {
        "name": 'CSS',
        "category": 'library',
        "patterns": ['(?i)\\bCSS\\b'],
        "aliases": ['CSS'],
        "notes": 'Discovery: 11 mentions.',
    },
    {
        "name": 'LangChain',
        "category": 'library',
        "patterns": ['(?i)\\bLangChain\\b'],
        "aliases": ['LangChain'],
        "notes": 'Discovery: 10 mentions.',
    },
    {
        "name": 'UIKit',
        "category": 'library',
        "patterns": ['(?i)\\bUIKit\\b'],
        "aliases": ['UIKit'],
        "notes": 'Discovery: 9 mentions.',
    },
    {
        "name": 'Cypress',
        "category": 'library',
        "patterns": ['(?i)\\bCypress\\b'],
        "aliases": ['Cypress'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'Keras',
        "category": 'library',
        "patterns": ['(?i)\\bKeras\\b'],
        "aliases": ['Keras'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'NumPy',
        "category": 'library',
        "patterns": ['(?i)\\bNumPy\\b'],
        "aliases": ['NumPy'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'HTML5',
        "category": 'library',
        "patterns": ['(?i)\\bHTML5\\b'],
        "aliases": ['HTML5'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'LlamaIndex',
        "category": 'library',
        "patterns": ['(?i)\\bLlamaIndex\\b'],
        "aliases": ['LlamaIndex'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'Coroutines',
        "category": 'library',
        "patterns": ['(?i)\\bCoroutines\\b'],
        "aliases": ['Coroutines'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'JUnit',
        "category": 'library',
        "patterns": ['(?i)\\bJUnit\\b'],
        "aliases": ['JUnit'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Jupyter',
        "category": 'library',
        "patterns": ['(?i)\\bJupyter\\b'],
        "aliases": ['Jupyter'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Redux',
        "category": 'library',
        "patterns": ['(?i)\\bRedux\\b'],
        "aliases": ['Redux'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Selenium',
        "category": 'library',
        "patterns": ['(?i)\\bSelenium\\b'],
        "aliases": ['Selenium'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'CrewAI',
        "category": 'library',
        "patterns": ['(?i)\\bCrewAI\\b'],
        "aliases": ['CrewAI'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Hibernate',
        "category": 'library',
        "patterns": ['(?i)\\bHibernate\\b'],
        "aliases": ['Hibernate'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'LangGraph',
        "category": 'library',
        "patterns": ['(?i)\\bLangGraph\\b'],
        "aliases": ['LangGraph'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'RAG',
        "category": 'library',
        "patterns": ['(?i)\\bRAG\\b'],
        "aliases": ['RAG'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'XGBoost',
        "category": 'library',
        "patterns": ['(?i)\\bXGBoost\\b'],
        "aliases": ['XGBoost'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Auto Layout',
        "category": 'library',
        "patterns": ['(?i)\\bAuto\\ Layout\\b'],
        "aliases": ['Auto Layout'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Combine',
        "category": 'library',
        "patterns": ['(?i)\\bCombine\\b'],
        "aliases": ['Combine'],
        "notes": (
            "Apple's reactive framework. Bare '\\bCombine\\b' requires proximity "
            "validation by COMBINE_PROXIMITY_TOKENS in tech_extract.py — "
            "calibrated against Phase 4 full-corpus FPs (the English verb "
            "'combine'). Discovery: 4 mentions."
        ),
    },
    {
        "name": 'Dagger',
        "category": 'library',
        "patterns": ['(?i)\\bDagger\\b'],
        "aliases": ['Dagger'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Matplotlib',
        "category": 'library',
        "patterns": ['(?i)\\bMatplotlib\\b'],
        "aliases": ['Matplotlib'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'RxJava',
        "category": 'library',
        "patterns": ['(?i)\\bRxJava\\b'],
        "aliases": ['RxJava'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Storybook',
        "category": 'library',
        "patterns": ['(?i)\\bStorybook\\b'],
        "aliases": ['Storybook'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Anvil',
        "category": 'library',
        "patterns": ['(?i)\\bAnvil\\b'],
        "aliases": ['Anvil'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'CSS3',
        "category": 'library',
        "patterns": ['(?i)\\bCSS3\\b'],
        "aliases": ['CSS3'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Entity Framework Core',
        "category": 'library',
        "patterns": ['(?i)\\bEntity\\ Framework\\ Core\\b'],
        "aliases": ['Entity Framework Core'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'jOOQ',
        "category": 'library',
        "patterns": ['(?i)\\bjOOQ\\b'],
        "aliases": ['jOOQ'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Koin',
        "category": 'library',
        "patterns": ['(?i)\\bKoin\\b'],
        "aliases": ['Koin'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'LightGBM',
        "category": 'library',
        "patterns": ['(?i)\\bLightGBM\\b'],
        "aliases": ['LightGBM'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Qt',
        "category": 'library',
        "patterns": ['(?i)\\bQt\\b'],
        "aliases": ['Qt'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'ReactiveSwift',
        "category": 'library',
        "patterns": ['(?i)\\bReactiveSwift\\b'],
        "aliases": ['ReactiveSwift'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'RxJava2',
        "category": 'library',
        "patterns": ['(?i)\\bRxJava2\\b'],
        "aliases": ['RxJava2'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'RxJS',
        "category": 'library',
        "patterns": ['(?i)\\bRxJS\\b'],
        "aliases": ['RxJS'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'SciPy',
        "category": 'library',
        "patterns": ['(?i)\\bSciPy\\b'],
        "aliases": ['SciPy'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Vert.x',
        "category": 'library',
        "patterns": ['(?i)\\bVert\\.x\\b'],
        "aliases": ['Vert.x'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'WebSockets',
        "category": 'library',
        "patterns": ['(?i)\\bWebSockets\\b'],
        "aliases": ['WebSockets'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'XML',
        "category": 'library',
        "patterns": ['(?i)\\bXML\\b'],
        "aliases": ['XML'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Cadence SKILL',
        "category": 'library',
        "patterns": ['(?i)\\bCadence\\ SKILL\\b'],
        "aliases": ['Cadence SKILL'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Compose HTML',
        "category": 'library',
        "patterns": ['(?i)\\bCompose\\ HTML\\b'],
        "aliases": ['Compose HTML'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Immutables',
        "category": 'library',
        "patterns": ['(?i)\\bImmutables\\b'],
        "aliases": ['Immutables'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'iOS SDK',
        "category": 'library',
        "patterns": ['(?i)\\biOS\\ SDK\\b'],
        "aliases": ['iOS SDK'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Jax/RS',
        "category": 'library',
        "patterns": ['(?i)\\bJax/RS\\b'],
        "aliases": ['Jax/RS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Ktor',
        "category": 'library',
        "patterns": ['(?i)\\bKtor\\b'],
        "aliases": ['Ktor'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'LangSmith',
        "category": 'library',
        "patterns": ['(?i)\\bLangSmith\\b'],
        "aliases": ['LangSmith'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Mobx',
        "category": 'library',
        "patterns": ['(?i)\\bMobx\\b'],
        "aliases": ['Mobx'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Mockito',
        "category": 'library',
        "patterns": ['(?i)\\bMockito\\b'],
        "aliases": ['Mockito'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'MSW',
        "category": 'library',
        "patterns": ['(?i)\\bMSW\\b'],
        "aliases": ['MSW'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'OpenTelemetry',
        "category": 'library',
        "patterns": ['(?i)\\b(?:OpenTelemetry|Open\\s+Telemetry)\\b'],
        "aliases": ['OpenTelemetry', 'Open Telemetry'],
        "notes": (
            'Discovery: 2 mentions in original v2. The 2026-05-09 drift run (#47 '
            'Task 1) surfaced 2 more records using the space-separated form '
            '"Open Telemetry"; pattern extended + alias added 2026-05-11.'
        ),
    },
    {
        "name": 'Pydantic',
        "category": 'library',
        "patterns": ['(?i)\\bPydantic\\b'],
        "aliases": ['Pydantic'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Radar',
        "category": 'library',
        "patterns": ['(?i)\\bRadar\\b'],
        "aliases": ['Radar'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'React Testing Library',
        "category": 'library',
        "patterns": ['(?i)\\bReact\\ Testing\\ Library\\b'],
        "aliases": ['React Testing Library'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Reactor',
        "category": 'library',
        "patterns": ['(?i)\\bReactor\\b'],
        "aliases": ['Reactor'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'ROS',
        "category": 'library',
        "patterns": ['(?i)\\bROS\\b'],
        "aliases": ['ROS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SCSS',
        "category": 'library',
        "patterns": ['(?i)\\bSCSS\\b'],
        "aliases": ['SCSS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Seaborn',
        "category": 'library',
        "patterns": ['(?i)\\bSeaborn\\b'],
        "aliases": ['Seaborn'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Spark Streaming',
        "category": 'library',
        "patterns": ['(?i)\\bSpark\\ Streaming\\b'],
        "aliases": ['Spark Streaming'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Spark Structured Streaming',
        "category": 'library',
        "patterns": ['(?i)\\bSpark\\ Structured\\ Streaming\\b'],
        "aliases": ['Spark Structured Streaming'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Spring Data',
        "category": 'library',
        "patterns": ['(?i)\\bSpring\\ Data\\b'],
        "aliases": ['Spring Data'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Styled Components',
        "category": 'library',
        "patterns": ['(?i)\\bStyled\\ Components\\b'],
        "aliases": ['Styled Components'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Three.js',
        "category": 'library',
        "patterns": ['(?i)\\bThree\\.js\\b|\\bThreeJS\\b'],
        "aliases": ['Three.js', 'ThreeJS'],
        "notes": (
            "3D graphics library. Pattern requires explicit '.js' or 'JS' "
            "suffix — bare '\\bThree\\b' was dropped in Phase 4d to eliminate "
            "corpus-scale FPs (the number word 'three'). Discovery: 2 mentions."
        ),
    },
    {
        "name": 'Alpine',
        "category": 'library',
        "patterns": ['(?i)\\bAlpine(?:\\.js)?\\b'],
        "aliases": ['Alpine', 'Alpine.js'],
        "notes": (
            'Hand-extension. Lightweight JS framework. Pattern includes Alpine.js '
            "variant. Note: 'Alpine' alone may collide with Alpine Linux — context "
            'is usually clear, but if validation surfaces false positives, narrow '
            "to 'Alpine.js' only."
        ),
    },
    {
        "name": 'Blade',
        "category": 'library',
        "patterns": ['(?i)\\bBlade\\b'],
        "aliases": ['Blade'],
        "notes": (
            "Hand-extension. Laravel's templating engine. Possible false positives "
            "from generic 'blade' usage; if seen in validation, narrow pattern."
        ),
    },
    {
        "name": 'Bootstrap',
        "category": 'library',
        "patterns": ['(?i)\\bBootstrap\\b'],
        "aliases": ['Bootstrap'],
        "notes": 'Hand-extension. CSS framework. Discovery: 0 mentions.',
    },
    {
        "name": 'Eloquent',
        "category": 'library',
        "patterns": ['(?i)\\bEloquent\\b'],
        "aliases": ['Eloquent'],
        "notes": "Hand-extension. Laravel's ORM. Discovery: 0 mentions.",
    },
    {
        "name": 'Gradio',
        "category": 'library',
        "patterns": ['(?i)\\bGradio\\b'],
        "aliases": ['Gradio'],
        "notes": 'Hand-extension. ML demo framework. Discovery: 0 mentions.',
    },
    {
        "name": 'htmx',
        "category": 'library',
        "patterns": ['(?i)\\bhtmx\\b'],
        "aliases": ['htmx'],
        "notes": 'Hand-extension. HTML-over-the-wire library.',
    },
    {
        "name": 'Hugging Face',
        "category": 'library',
        "patterns": ['(?i)\\bHugging\\s*Face\\b'],
        "aliases": ['Hugging Face', 'HuggingFace'],
        "notes": 'Hand-extension. ML model hub. Discovery: 0 mentions.',
    },
    {
        "name": 'Inertia',
        "category": 'library',
        "patterns": ['(?i)\\bInertia(?:\\.js)?\\b'],
        "aliases": ['Inertia', 'Inertia.js'],
        "notes": 'Hand-extension. Laravel/Rails ↔ Vue/React bridge.',
    },
    {
        "name": 'Livewire',
        "category": 'library',
        "patterns": ['(?i)\\bLivewire\\b'],
        "aliases": ['Livewire'],
        "notes": "Hand-extension. Laravel's full-stack reactive framework.",
    },
    {
        "name": 'Pinia',
        "category": 'library',
        "patterns": ['(?i)\\bPinia\\b'],
        "aliases": ['Pinia'],
        "notes": 'Hand-extension. Vue 3 state management. Discovery: 0 mentions.',
    },
    {
        "name": 'Sanctum',
        "category": 'library',
        "patterns": ['(?i)\\bSanctum\\b'],
        "aliases": ['Sanctum'],
        "notes": "Hand-extension. Laravel's API auth library.",
    },
    {
        "name": 'Streamlit',
        "category": 'library',
        "patterns": ['(?i)\\bStreamlit\\b'],
        "aliases": ['Streamlit'],
        "notes": (
            'Hand-extension reinforcement. Discovery: 1 mention. Junior-leaning ML '
            'rapid-prototyping framework.'
        ),
    },
    {
        "name": 'Tailwind',
        "category": 'library',
        "patterns": ['(?i)\\bTailwind(?:\\s*CSS)?\\b'],
        "aliases": ['Tailwind', 'Tailwind CSS'],
        "notes": (
            'Hand-extension. CSS framework. Discovery: 0 mentions; corpus '
            'under-samples modern frontend tooling.'
        ),
    },
    {
        "name": 'transformers',
        "category": 'library',
        "patterns": [
            '(?i)\\btransformers\\s+library\\b',
            '(?i)\\bHF\\s+transformers\\b',
        ],
        "aliases": ['transformers'],
        "notes": (
            'Hand-extension. The HuggingFace transformers library — STRICT pattern '
            "(require 'library' or 'HF' qualifier) to avoid matching Transformer "
            'model architecture (which is concept, not stack).'
        ),
    },
    {
        "name": 'Vuex',
        "category": 'library',
        "patterns": ['(?i)\\bVuex\\b'],
        "aliases": ['Vuex'],
        "notes": 'Hand-extension. Vue 2 state management.',
    },

    # ----- database -----
    {
        "name": 'PostgreSQL',
        "category": 'database',
        "patterns": [
            '(?i)\\bPostgreSQL\\b',
            '(?i)\\bPostgres\\b',
        ],
        "aliases": ['PostgreSQL', 'Postgres'],
        "notes": "Alias 'Postgres' merges into PostgreSQL. Discovery: 39+4 mentions.",
    },
    {
        "name": 'MongoDB',
        "category": 'database',
        "patterns": ['(?i)\\bMongoDB\\b'],
        "aliases": ['MongoDB'],
        "notes": 'Discovery: 26 mentions.',
    },
    {
        "name": 'Redis',
        "category": 'database',
        "patterns": ['(?i)\\bRedis\\b'],
        "aliases": ['Redis'],
        "notes": 'Discovery: 25 mentions.',
    },
    {
        "name": 'MySQL',
        "category": 'database',
        "patterns": ['(?i)\\bMySQL\\b'],
        "aliases": ['MySQL'],
        "notes": 'Discovery: 24 mentions.',
    },
    {
        "name": 'BigQuery',
        "category": 'database',
        "patterns": ['(?i)\\bBigQuery\\b'],
        "aliases": ['BigQuery'],
        "notes": 'Discovery: 15 mentions.',
    },
    {
        "name": 'Oracle',
        "category": 'database',
        "patterns": ['(?i)\\bOracle\\b'],
        "aliases": ['Oracle'],
        "notes": 'Discovery: 12 mentions.',
    },
    {
        "name": 'DynamoDB',
        "category": 'database',
        "patterns": ['(?i)\\bDynamoDB\\b'],
        "aliases": ['DynamoDB'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'Vitess',
        "category": 'database',
        "patterns": ['(?i)\\bVitess\\b'],
        "aliases": ['Vitess'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'NoSQL',
        "category": 'database',
        "patterns": ['(?i)\\bNoSQL\\b'],
        "aliases": ['NoSQL'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'MS SQL Server',
        "category": 'database',
        "patterns": [
            '(?i)\\b(?:MS\\s+)?SQL\\s+Server\\b',
            '(?i)\\bMS\\s+SQL\\b',
        ],
        "aliases": ['MS SQL', 'SQL Server'],
        "notes": 'Family: MS SQL, SQL Server, MS SQL Server. Discovery: 1+1+1 mentions.',
    },
    {
        "name": 'Cosmos DB',
        "category": 'database',
        "patterns": ['(?i)\\bCosmos\\ DB\\b'],
        "aliases": ['Cosmos DB'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'InfluxDB',
        "category": 'database',
        "patterns": ['(?i)\\bInfluxDB\\b'],
        "aliases": ['InfluxDB'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Azure SQL',
        "category": 'database',
        "patterns": ['(?i)\\bAzure\\ SQL\\b'],
        "aliases": ['Azure SQL'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Cassandra',
        "category": 'database',
        "patterns": ['(?i)\\bCassandra\\b'],
        "aliases": ['Cassandra'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Entity Framework',
        "category": 'database',
        "patterns": ['(?i)\\bEntity\\ Framework\\b'],
        "aliases": ['Entity Framework'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Oracle SQL',
        "category": 'database',
        "patterns": ['(?i)\\bOracle\\ SQL\\b'],
        "aliases": ['Oracle SQL'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'RDS',
        "category": 'database',
        "patterns": ['(?i)\\bRDS\\b'],
        "aliases": ['RDS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SAP HANA',
        "category": 'database',
        "patterns": ['(?i)\\bSAP\\ HANA\\b'],
        "aliases": ['SAP HANA'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- cloud_platform -----
    {
        "name": 'AWS',
        "category": 'cloud_platform',
        "patterns": [
            '\\bAWS\\b',
            '(?i)\\bAmazon\\s+Web\\s+Services\\b',
        ],
        "aliases": ['AWS', 'Amazon Web Services', 'Amazon Web Services (AWS)'],
        "notes": (
            "Case-sensitive '\\bAWS\\b' (no IGNORECASE) — lowercase 'aws' would be an "
            "extraction error. Long-form 'Amazon Web Services' handled by second "
            'pattern. Discovery: 172+2 mentions.'
        ),
    },
    {
        "name": 'Azure',
        "category": 'cloud_platform',
        "patterns": [
            '(?i)\\bAzure\\b',
            '(?i)\\bMicrosoft\\s+Azure\\b',
            '(?i)\\bMS\\s+Azure\\b',
        ],
        "aliases": ['Azure', 'Microsoft Azure'],
        "notes": (
            "Aliases 'Microsoft Azure', 'MS Azure', 'Azure Cloud' merge. Discovery: "
            '76+11+1+3 mentions.'
        ),
    },
    {
        "name": 'GCP',
        "category": 'cloud_platform',
        "patterns": [
            '\\bGCP\\b',
            '(?i)\\bGoogle\\s+Cloud(?:\\s+Platform)?\\b',
        ],
        "aliases": ['GCP', 'Google Cloud', 'Google Cloud Platform'],
        "notes": (
            "Aliases 'Google Cloud', 'Google Cloud Platform' merge. Discovery: "
            '36+4+7 mentions.'
        ),
    },
    {
        "name": 'OpenShift',
        "category": 'cloud_platform',
        "patterns": ['(?i)\\bOpenShift\\b'],
        "aliases": ['OpenShift'],
        "notes": 'Discovery: 12 mentions.',
    },
    {
        "name": 'Cloud providers',
        "category": 'cloud_platform',
        "patterns": ['(?i)\\bCloud\\ providers\\b'],
        "aliases": ['Cloud providers'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Oracle Cloud Infrastructure (OCI)',
        "category": 'cloud_platform',
        "patterns": ['(?i)\\bOracle\\ Cloud\\ Infrastructure\\ \\(OCI\\)\\b'],
        "aliases": ['Oracle Cloud Infrastructure (OCI)'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- cloud_service -----
    {
        "name": 'S3',
        "category": 'cloud_service',
        "patterns": [
            '(?i)\\bS3\\b',
            '(?i)\\bAWS\\s+S3\\b',
        ],
        "aliases": ['S3'],
        "notes": 'Discovery: 10 mentions.',
    },
    {
        "name": 'Azure Databricks',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAzure\\ Databricks\\b'],
        "aliases": ['Azure Databricks'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'OpenAI',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bOpenAI\\b'],
        "aliases": ['OpenAI'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'CloudFlare',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bCloudFlare\\b'],
        "aliases": ['CloudFlare'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'CloudWatch',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bCloudWatch\\b'],
        "aliases": ['CloudWatch'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'SQS',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bSQS\\b'],
        "aliases": ['SQS'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'API Gateway',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAPI\\ Gateway\\b'],
        "aliases": ['API Gateway'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'AWS S3',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAWS\\s+S3\\b'],
        "aliases": ['AWS S3'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Glue',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bGlue\\b'],
        "aliases": ['Glue'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Lambda',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bLambda\\b'],
        "aliases": ['Lambda'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Twilio',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bTwilio\\b'],
        "aliases": ['Twilio'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'ADLS Gen2',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bADLS\\ Gen2\\b'],
        "aliases": ['ADLS Gen2'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'AKS',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAKS\\b'],
        "aliases": ['AKS'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'AWS SQS/SNS',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAWS\\s+SQS/SNS\\b'],
        "aliases": ['AWS SQS/SNS'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Bitbucket',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bBitbucket\\b'],
        "aliases": ['Bitbucket'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'ChatGPT',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bChatGPT\\b'],
        "aliases": ['ChatGPT'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Cloud Run',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bCloud\\ Run\\b'],
        "aliases": ['Cloud Run'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'EC2',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bEC2\\b'],
        "aliases": ['EC2'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'OAuth2',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bOAuth2\\b'],
        "aliases": ['OAuth2'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'SNS',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bSNS\\b'],
        "aliases": ['SNS'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Adobe Analytics',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAdobe\\ Analytics\\b'],
        "aliases": ['Adobe Analytics'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure AD',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAzure\\ AD\\b'],
        "aliases": ['Azure AD'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure Functions',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAzure\\ Functions\\b'],
        "aliases": ['Azure Functions'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure Machine Learning',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bAzure\\ Machine\\ Learning\\b'],
        "aliases": ['Azure Machine Learning'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Cloud Functions',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bCloud\\ Functions\\b'],
        "aliases": ['Cloud Functions'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Kinesis',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bKinesis\\b'],
        "aliases": ['Kinesis'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Microsoft Teams',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bMicrosoft\\ Teams\\b'],
        "aliases": ['Microsoft Teams'],
        "notes": (
            "5a addition. The bare 'Teams' pattern is potentially over-greedy "
            "(matches 'sales teams' / 'engineering teams' in casual prose). "
            'Validation showed it appearing in office-productivity stack lists with '
            'reasonable specificity. Monitor for FP rate; if elevated, tighten to '
            'require Microsoft / MS prefix. Discovery: 2 mentions.'
        ),
    },
    {
        "name": 'Pendo',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bPendo\\b'],
        "aliases": ['Pendo'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Pub/Sub',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bPub/Sub\\b'],
        "aliases": ['Pub/Sub'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Sentry',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bSentry\\b'],
        "aliases": ['Sentry'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Spring Cloud Config',
        "category": 'cloud_service',
        "patterns": ['(?i)\\bSpring\\ Cloud\\ Config\\b'],
        "aliases": ['Spring Cloud Config'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- devops_tool -----
    {
        "name": 'Kubernetes',
        "category": 'devops_tool',
        "patterns": [
            '(?i)\\bKubernetes\\b',
            '\\bk8s\\b',
        ],
        "aliases": ['Kubernetes', 'k8s'],
        "notes": "Alias 'k8s' merges into Kubernetes. Discovery: 170+5 mentions.",
    },
    {
        "name": 'Docker',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bDocker\\b'],
        "aliases": ['Docker'],
        "notes": 'Discovery: 125 mentions.',
    },
    {
        "name": 'Terraform',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bTerraform\\b'],
        "aliases": ['Terraform'],
        "notes": 'Discovery: 92 mentions.',
    },
    {
        "name": 'Git',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGit\\b'],
        "aliases": ['Git'],
        "notes": 'Discovery: 57 mentions.',
    },
    {
        "name": 'Jenkins',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bJenkins\\b'],
        "aliases": ['Jenkins'],
        "notes": 'Discovery: 41 mentions.',
    },
    {
        "name": 'GitHub Actions',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitHub\\ Actions\\b'],
        "aliases": ['GitHub Actions'],
        "notes": 'Discovery: 28 mentions.',
    },
    {
        "name": 'Airflow',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAirflow\\b'],
        "aliases": ['Airflow'],
        "notes": 'Discovery: 24 mentions.',
    },
    {
        "name": 'GitHub',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitHub\\b'],
        "aliases": ['GitHub'],
        "notes": 'Discovery: 24 mentions.',
    },
    {
        "name": 'Ansible',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAnsible\\b'],
        "aliases": ['Ansible'],
        "notes": 'Discovery: 21 mentions.',
    },
    {
        "name": 'Spark',
        "category": 'devops_tool',
        "patterns": [
            '(?i)\\bSpark\\b',
            '(?i)\\bApache\\s+Spark\\b',
        ],
        "aliases": ['Apache Spark', 'Spark'],
        "notes": "Alias 'Apache Spark' merges. Discovery: 13+3 mentions.",
    },
    {
        "name": 'Azure DevOps',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAzure\\ DevOps\\b'],
        "aliases": ['Azure DevOps'],
        "notes": 'Discovery: 15 mentions.',
    },
    {
        "name": 'CI/CD',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bCI/CD\\b'],
        "aliases": ['CI/CD'],
        "notes": 'Discovery: 14 mentions.',
    },
    {
        "name": 'Cursor',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bCursor\\b'],
        "aliases": ['Cursor'],
        "notes": (
            "AI coding tool. Re-categorized from 'other' → devops_tool per 3c user "
            'decision (productivity tools indicating engineering culture).'
        ),
    },
    {
        "name": 'Helm',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bHelm\\b'],
        "aliases": ['Helm'],
        "notes": 'Discovery: 12 mentions.',
    },
    {
        "name": 'Claude Code',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bClaude\\ Code\\b'],
        "aliases": ['Claude Code'],
        "notes": "AI coding tool. Re-categorized from 'other' → devops_tool per 3c user decision.",
    },
    {
        "name": 'GitHub Copilot',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitHub\\ Copilot\\b'],
        "aliases": ['GitHub Copilot'],
        "notes": "AI coding tool. Re-categorized from 'other' → devops_tool per 3c user decision.",
    },
    {
        "name": 'GitLab',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitLab\\b'],
        "aliases": ['GitLab'],
        "notes": 'Discovery: 10 mentions.',
    },
    {
        "name": 'ArgoCD',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bArgoCD\\b'],
        "aliases": ['ArgoCD'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'Azure Data Factory',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAzure\\ Data\\ Factory\\b'],
        "aliases": ['Azure Data Factory'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'MLflow',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bMLflow\\b'],
        "aliases": ['MLflow'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'Artifactory',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bArtifactory\\b'],
        "aliases": ['Artifactory'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'CloudFormation',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bCloudFormation\\b'],
        "aliases": ['CloudFormation'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'Temporal',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bTemporal\\b'],
        "aliases": ['Temporal'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'ARM',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bARM\\b'],
        "aliases": ['ARM'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'GitLab CI',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitLab\\ CI\\b'],
        "aliases": ['GitLab CI'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Maven',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bMaven\\b'],
        "aliases": ['Maven'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Metaflow',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bMetaflow\\b'],
        "aliases": ['Metaflow'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'AutoGen',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAutoGen\\b'],
        "aliases": ['AutoGen'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Chef',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bChef\\b'],
        "aliases": ['Chef'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Gradle',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGradle\\b'],
        "aliases": ['Gradle'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Istio',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bIstio\\b'],
        "aliases": ['Istio'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Power Automate',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bPower\\ Automate\\b'],
        "aliases": ['Power Automate'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Webpack',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bWebpack\\b'],
        "aliases": ['Webpack'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Argo CD',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bArgo\\ CD\\b'],
        "aliases": ['Argo CD'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Mimir/Prometheus',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bMimir/Prometheus\\b'],
        "aliases": ['Mimir/Prometheus'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'OutSystems',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bOutSystems\\b'],
        "aliases": ['OutSystems'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'SIEM',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSIEM\\b'],
        "aliases": ['SIEM'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Teleport',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bTeleport\\b'],
        "aliases": ['Teleport'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Tempo',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bTempo\\b'],
        "aliases": ['Tempo'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Visual Studio',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bVisual\\ Studio\\b'],
        "aliases": ['Visual Studio'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Azure Monitor',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bAzure\\ Monitor\\b'],
        "aliases": ['Azure Monitor'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Google Apps Script',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGoogle\\ Apps\\ Script\\b'],
        "aliases": ['Google Apps Script'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Hadoop',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bHadoop\\b'],
        "aliases": ['Hadoop'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Harness',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bHarness\\b'],
        "aliases": ['Harness'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'JFrog',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bJFrog\\b'],
        "aliases": ['JFrog'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'PagerDuty',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bPagerDuty\\b'],
        "aliases": ['PagerDuty'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Splunk',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSplunk\\b'],
        "aliases": ['Splunk'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'VMware',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bVMware\\b'],
        "aliases": ['VMware'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Wiz',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bWiz\\b'],
        "aliases": ['Wiz'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Apache',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bApache\\b(?!\\s+(?:Kafka|Spark|Hadoop|Hive|HBase|Beam|Flink))'],
        "aliases": ['Apache'],
        "notes": (
            'AMBIGUOUS — Apache Foundation makes Kafka/Spark/Hadoop/etc. (each a '
            'separate entry). Pattern uses negative lookahead to avoid matching '
            "those products. Bare 'Apache' typically refers to the web server. Kept "
            'per user decision; verify in Increment 4 validation.'
        ),
    },
    {
        "name": 'Argo',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bArgo\\b'],
        "aliases": ['Argo'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Cloud Formation',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bCloud\\ Formation\\b'],
        "aliases": ['Cloud Formation'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Cloudflare Workers',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bCloudflare\\ Workers\\b'],
        "aliases": ['Cloudflare Workers'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Control-M',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bControl\\-M\\b'],
        "aliases": ['Control-M'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'EPLAN',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bEPLAN\\b'],
        "aliases": ['EPLAN'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'GitLab CI/CD',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bGitLab\\ CI/CD\\b'],
        "aliases": ['GitLab CI/CD'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Infrastructure as Code (Terraform)',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bInfrastructure\\ as\\ Code\\ \\(Terraform\\)\\b'],
        "aliases": ['Infrastructure as Code (Terraform)'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Instana',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bInstana\\b'],
        "aliases": ['Instana'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Intune',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bIntune\\b'],
        "aliases": ['Intune'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Kafka Connect',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bKafka\\ Connect\\b'],
        "aliases": ['Kafka Connect'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'MQTT',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bMQTT\\b'],
        "aliases": ['MQTT'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'n8n',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bn8n\\b'],
        "aliases": ['n8n'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'OpenTofu/Terraform',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bOpenTofu/Terraform\\b'],
        "aliases": ['OpenTofu/Terraform'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'pnpm',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bpnpm\\b'],
        "aliases": ['pnpm'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Prefect',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bPrefect\\b'],
        "aliases": ['Prefect'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Puppet',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bPuppet\\b'],
        "aliases": ['Puppet'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SCCM',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSCCM\\b'],
        "aliases": ['SCCM'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Slurm',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSlurm\\b'],
        "aliases": ['Slurm'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SOAR',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSOAR\\b'],
        "aliases": ['SOAR'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Spinnaker',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bSpinnaker\\b'],
        "aliases": ['Spinnaker'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Vault',
        "category": 'devops_tool',
        "patterns": ['(?i)\\bVault\\b'],
        "aliases": ['Vault'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- data_tool -----
    {
        "name": 'Kafka',
        "category": 'data_tool',
        "patterns": [
            '(?i)\\bKafka\\b',
            '(?i)\\bApache\\s+Kafka\\b',
        ],
        "aliases": ['Apache Kafka', 'Kafka'],
        "notes": "Alias 'Apache Kafka' merges. Discovery: 68+6 mentions.",
    },
    {
        "name": 'Grafana',
        "category": 'data_tool',
        "patterns": ['(?i)\\bGrafana\\b'],
        "aliases": ['Grafana'],
        "notes": 'Discovery: 47 mentions.',
    },
    {
        "name": 'Power BI',
        "category": 'data_tool',
        "patterns": ['(?i)\\bPower\\s*BI\\b'],
        "aliases": ['Power BI', 'PowerBI'],
        "notes": "Alias 'PowerBI' merges (whitespace difference). Discovery: 22+7+3+1 mentions.",
    },
    {
        "name": 'Databricks',
        "category": 'data_tool',
        "patterns": ['(?i)\\bDatabricks\\b'],
        "aliases": ['Databricks'],
        "notes": 'Discovery: 41 mentions.',
    },
    {
        "name": 'Snowflake',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSnowflake\\b'],
        "aliases": ['Snowflake'],
        "notes": 'Discovery: 34 mentions.',
    },
    {
        "name": 'Prometheus',
        "category": 'data_tool',
        "patterns": ['(?i)\\bPrometheus\\b'],
        "aliases": ['Prometheus'],
        "notes": 'Discovery: 29 mentions.',
    },
    {
        "name": 'Datadog',
        "category": 'data_tool',
        "patterns": ['(?i)\\bDatadog\\b'],
        "aliases": ['Datadog'],
        "notes": 'Discovery: 26 mentions.',
    },
    {
        "name": 'Tableau',
        "category": 'data_tool',
        "patterns": ['(?i)\\bTableau\\b'],
        "aliases": ['Tableau'],
        "notes": 'Discovery: 22 mentions.',
    },
    {
        "name": 'Excel',
        "category": 'data_tool',
        "patterns": ['(?i)\\bExcel\\b'],
        "aliases": ['Excel'],
        "notes": 'Discovery: 18 mentions.',
    },
    {
        "name": 'Elasticsearch',
        "category": 'data_tool',
        "patterns": ['(?i)\\bElasticsearch\\b'],
        "aliases": ['Elasticsearch'],
        "notes": 'Discovery: 17 mentions.',
    },
    {
        "name": 'Looker',
        "category": 'data_tool',
        "patterns": ['(?i)\\bLooker\\b'],
        "aliases": ['Looker'],
        "notes": 'Discovery: 16 mentions.',
    },
    {
        "name": 'GraphQL',
        "category": 'data_tool',
        "patterns": ['(?i)\\bGraphQL\\b'],
        "aliases": ['GraphQL'],
        "notes": 'Discovery: 15 mentions.',
    },
    {
        "name": 'RabbitMQ',
        "category": 'data_tool',
        "patterns": ['(?i)\\bRabbitMQ\\b'],
        "aliases": ['RabbitMQ'],
        "notes": 'Discovery: 11 mentions.',
    },
    {
        "name": 'LLMs',
        "category": 'data_tool',
        "patterns": ['(?i)\\bLLMs\\b'],
        "aliases": ['LLMs'],
        "notes": 'Discovery: 9 mentions.',
    },
    {
        "name": 'Dynatrace',
        "category": 'data_tool',
        "patterns": ['(?i)\\bDynatrace\\b'],
        "aliases": ['Dynatrace'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'PowerPoint',
        "category": 'data_tool',
        "patterns": ['(?i)\\bPower[-\\s]?Point\\b'],
        "aliases": ['PowerPoint'],
        "notes": (
            "Space-tolerant pattern: 'PowerPoint', 'Power Point', 'PowerPoint' all "
            'match. Validation finding.'
        ),
    },
    {
        "name": 'SonarQube',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSonarQube\\b'],
        "aliases": ['SonarQube'],
        "notes": 'Discovery: 8 mentions.',
    },
    {
        "name": 'Kibana',
        "category": 'data_tool',
        "patterns": ['(?i)\\bKibana\\b'],
        "aliases": ['Kibana'],
        "notes": 'Discovery: 7 mentions.',
    },
    {
        "name": 'Loki',
        "category": 'data_tool',
        "patterns": ['(?i)\\bLoki\\b'],
        "aliases": ['Loki'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Redshift',
        "category": 'data_tool',
        "patterns": ['(?i)\\bRedshift\\b'],
        "aliases": ['Redshift'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Segment',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSegment\\b'],
        "aliases": ['Segment'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Flink',
        "category": 'data_tool',
        "patterns": ['(?i)\\bFlink\\b'],
        "aliases": ['Flink'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Playwright',
        "category": 'data_tool',
        "patterns": ['(?i)\\bPlaywright\\b'],
        "aliases": ['Playwright'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'Vespa',
        "category": 'data_tool',
        "patterns": ['(?i)\\bVespa\\b'],
        "aliases": ['Vespa'],
        "notes": 'Discovery: 5 mentions.',
    },
    {
        "name": 'ELK',
        "category": 'data_tool',
        "patterns": ['(?i)\\bELK\\b'],
        "aliases": ['ELK'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Google Analytics',
        "category": 'data_tool',
        "patterns": ['(?i)\\bGoogle\\ Analytics\\b'],
        "aliases": ['Google Analytics'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Looker Studio',
        "category": 'data_tool',
        "patterns": ['(?i)\\bLooker\\ Studio\\b'],
        "aliases": ['Looker Studio'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'New Relic',
        "category": 'data_tool',
        "patterns": ['(?i)\\bNew\\ Relic\\b'],
        "aliases": ['New Relic'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'SageMaker',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSageMaker\\b'],
        "aliases": ['SageMaker'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Vertex AI',
        "category": 'data_tool',
        "patterns": ['(?i)\\bVertex\\ AI\\b'],
        "aliases": ['Vertex AI'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Agentic AI',
        "category": 'data_tool',
        "patterns": ['(?i)\\bAgentic\\ AI\\b'],
        "aliases": ['Agentic AI'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Burp Suite',
        "category": 'data_tool',
        "patterns": ['(?i)\\bBurp\\ Suite\\b'],
        "aliases": ['Burp Suite'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Claude',
        "category": 'data_tool',
        "patterns": ['(?i)\\bClaude\\b'],
        "aliases": ['Claude'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Copilot',
        "category": 'data_tool',
        "patterns": ['(?i)\\bCopilot\\b'],
        "aliases": ['Copilot'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Delta Lake',
        "category": 'data_tool',
        "patterns": ['(?i)\\bDelta\\ Lake\\b'],
        "aliases": ['Delta Lake'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'JSON',
        "category": 'data_tool',
        "patterns": ['(?i)\\bJSON\\b'],
        "aliases": ['JSON'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Memcached',
        "category": 'data_tool',
        "patterns": ['(?i)\\bMemcached\\b'],
        "aliases": ['Memcached'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Alteryx',
        "category": 'data_tool',
        "patterns": ['(?i)\\bAlteryx\\b'],
        "aliases": ['Alteryx'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Apache Airflow',
        "category": 'data_tool',
        "patterns": ['(?i)\\bApache\\ Airflow\\b'],
        "aliases": ['Apache Airflow'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure Data Lake',
        "category": 'data_tool',
        "patterns": ['(?i)\\bAzure\\ Data\\ Lake\\b'],
        "aliases": ['Azure Data Lake'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure ML',
        "category": 'data_tool',
        "patterns": ['(?i)\\bAzure\\ ML\\b'],
        "aliases": ['Azure ML'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Azure Synapse Analytics',
        "category": 'data_tool',
        "patterns": ['(?i)\\bAzure\\ Synapse\\ Analytics\\b'],
        "aliases": ['Azure Synapse Analytics'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Big Query',
        "category": 'data_tool',
        "patterns": ['(?i)\\bBig\\ Query\\b'],
        "aliases": ['Big Query'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Cloud Code',
        "category": 'data_tool',
        "patterns": ['(?i)\\bCloud\\ Code\\b'],
        "aliases": ['Cloud Code'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'EFK',
        "category": 'data_tool',
        "patterns": ['(?i)\\bEFK\\b'],
        "aliases": ['EFK'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Elastic',
        "category": 'data_tool',
        "patterns": ['(?i)\\bElastic\\b'],
        "aliases": ['Elastic'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Event Hubs/Service Bus',
        "category": 'data_tool',
        "patterns": ['(?i)\\bEvent\\ Hubs/Service\\ Bus\\b'],
        "aliases": ['Event Hubs/Service Bus'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Gemini',
        "category": 'data_tool',
        "patterns": ['(?i)\\bGemini\\b'],
        "aliases": ['Gemini'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'GraphQL API',
        "category": 'data_tool',
        "patterns": ['(?i)\\bGraphQL\\ API\\b'],
        "aliases": ['GraphQL API'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'HPLC',
        "category": 'data_tool',
        "patterns": ['(?i)\\bHPLC\\b'],
        "aliases": ['HPLC'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Iceberg',
        "category": 'data_tool',
        "patterns": ['(?i)\\bIceberg\\b'],
        "aliases": ['Iceberg'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'JMP',
        "category": 'data_tool',
        "patterns": ['(?i)\\bJMP\\b'],
        "aliases": ['JMP'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'pgvector',
        "category": 'data_tool',
        "patterns": ['(?i)\\bpgvector\\b'],
        "aliases": ['pgvector'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Sonar',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSonar\\b'],
        "aliases": ['Sonar'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Synapse',
        "category": 'data_tool',
        "patterns": ['(?i)\\bSynapse\\b'],
        "aliases": ['Synapse'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Tecton',
        "category": 'data_tool',
        "patterns": ['(?i)\\bTecton\\b'],
        "aliases": ['Tecton'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'XDR',
        "category": 'data_tool',
        "patterns": ['(?i)\\bXDR\\b'],
        "aliases": ['XDR'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- enterprise_software -----
    {
        "name": 'Jira',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bJira\\b'],
        "aliases": ['Jira'],
        "notes": 'Discovery: 33 mentions.',
    },
    {
        "name": 'SAP',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bSAP\\b'],
        "aliases": ['SAP'],
        "notes": 'Discovery: 17 mentions.',
    },
    {
        "name": 'Confluence',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bConfluence\\b'],
        "aliases": ['Confluence'],
        "notes": 'Discovery: 14 mentions.',
    },
    {
        "name": 'ServiceNow',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bServiceNow\\b'],
        "aliases": ['ServiceNow'],
        "notes": 'Discovery: 11 mentions.',
    },
    {
        "name": 'Contentful',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bContentful\\b'],
        "aliases": ['Contentful'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'IAM',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bIAM\\b'],
        "aliases": ['IAM'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'Keycloak',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bKeycloak\\b'],
        "aliases": ['Keycloak'],
        "notes": 'Discovery: 6 mentions.',
    },
    {
        "name": 'CrossEngage/Spotler Activate Pro',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bCrossEngage/Spotler\\ Activate\\ Pro\\b'],
        "aliases": ['CrossEngage/Spotler Activate Pro'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'Microsoft Office',
        "category": 'enterprise_software',
        "patterns": [
            '(?i)\\bMicrosoft[-\\s]+Office(?:[-\\s]+\\d+)?\\b',
            '(?i)\\bMS[-\\s]+Office\\b',
            '(?i)\\bPack\\s+Office\\b',
            '(?i)\\bpacchetto\\s+Microsoft\\s+Office\\b',
            '(?i)\\bOffice[-\\s]+365\\b',
        ],
        "aliases": ['Microsoft Office'],
        "notes": (
            "Multilingual aliases: 'Microsoft Office', 'Microsoft-Office-365' (DE "
            "hyphenated), 'MS Office', 'MS-Office' (DE hyphenated), 'Pack Office' "
            "(FR), 'pacchetto Microsoft Office' (IT), 'Office 365'. All "
            'canonicalize to Microsoft Office. Validation surfaced 47 '
            'office-productivity labels (15.4% of all labels) across 5 languages.'
        ),
    },
    {
        "name": 'OIDC',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bOIDC\\b'],
        "aliases": ['OIDC'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Revit',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bRevit\\b'],
        "aliases": ['Revit'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'Salesforce',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bSalesforce\\b'],
        "aliases": ['Salesforce'],
        "notes": (
            'Re-categorized from cloud_platform → enterprise_software per 3c user '
            'decision (Salesforce is CRM/SaaS, not a cloud-compute platform).'
        ),
    },
    {
        "name": 'AA360',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bAA360\\b'],
        "aliases": ['AA360'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Archer',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bArcher\\b'],
        "aliases": ['Archer'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Ariba/SAP',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bAriba/SAP\\b'],
        "aliases": ['Ariba/SAP'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'AutoCAD',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bAutoCAD\\b'],
        "aliases": ['AutoCAD'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Celonis',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bCelonis\\b'],
        "aliases": ['Celonis'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'DocuSign',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bDocuSign\\b'],
        "aliases": ['DocuSign'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Garden',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bGarden\\b'],
        "aliases": ['Garden'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Labview',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bLabview\\b'],
        "aliases": ['Labview'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'NetSuite',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bNetSuite\\b'],
        "aliases": ['NetSuite'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Onit',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bOnit\\b'],
        "aliases": ['Onit'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Orca',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bOrca\\b'],
        "aliases": ['Orca'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Power Platform',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bPower\\ Platform\\b'],
        "aliases": ['Power Platform'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Prisma Cloud',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bPrisma\\ Cloud\\b'],
        "aliases": ['Prisma Cloud'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SAP BW',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bSAP\\ BW\\b'],
        "aliases": ['SAP BW'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Tenable',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bTenable\\b'],
        "aliases": ['Tenable'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Zendesk',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bZendesk\\b'],
        "aliases": ['Zendesk'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'OneDrive',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bOne[-\\s]?Drive\\b'],
        "aliases": ['OneDrive', 'One Drive'],
        "notes": "5a addition. FR validation surfaced 'One Drive' with space.",
    },
    {
        "name": 'Outlook',
        "category": 'enterprise_software',
        "patterns": ['(?i)\\bOutlook\\b'],
        "aliases": ['Outlook'],
        "notes": '5a addition. Office-productivity term surfaced in validation.',
    },
    {
        "name": 'SharePoint',
        "category": 'enterprise_software',
        "patterns": [
            '(?i)\\bShare[Pp]oint\\b',
            '(?i)\\bSharpoint\\b',
        ],
        "aliases": ['SharePoint', 'Sharpoint'],
        "notes": (
            '5a addition. Validation found 4 mentions across DE/FR contexts. '
            "Pattern includes typo 'Sharpoint' surfaced in validation."
        ),
    },

    # ----- operating_system -----
    {
        "name": 'Linux',
        "category": 'operating_system',
        "patterns": ['(?i)\\bLinux\\b'],
        "aliases": ['Linux'],
        "notes": 'Discovery: 44 mentions.',
    },
    {
        "name": 'Windows',
        "category": 'operating_system',
        "patterns": ['(?i)\\bWindows\\b'],
        "aliases": ['Windows'],
        "notes": 'Discovery: 10 mentions.',
    },
    {
        "name": 'Android',
        "category": 'operating_system',
        "patterns": ['(?i)\\bAndroid\\b'],
        "aliases": ['Android'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'UNIX',
        "category": 'operating_system',
        "patterns": ['(?i)\\bUNIX\\b'],
        "aliases": ['UNIX'],
        "notes": 'Discovery: 3 mentions.',
    },
    {
        "name": 'z/OS',
        "category": 'operating_system',
        "patterns": ['(?i)\\bz/OS\\b'],
        "aliases": ['z/OS'],
        "notes": 'Discovery: 2 mentions.',
    },

    # ----- compliance -----
    {
        "name": 'NIST',
        "category": 'compliance',
        "patterns": ['(?i)\\bNIST\\b'],
        "aliases": ['NIST'],
        "notes": 'Discovery: 4 mentions.',
    },
    {
        "name": 'CIS',
        "category": 'compliance',
        "patterns": ['(?i)\\bCIS\\b'],
        "aliases": ['CIS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'OWASP ASVS/MASVS',
        "category": 'compliance',
        "patterns": ['(?i)\\bOWASP\\ ASVS/MASVS\\b'],
        "aliases": ['OWASP ASVS/MASVS'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'OWASP Top',
        "category": 'compliance',
        "patterns": ['(?i)\\bOWASP\\ Top\\b'],
        "aliases": ['OWASP Top'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'BSI IT-Grundschutz',
        "category": 'compliance',
        "patterns": ['(?i)\\bBSI\\s+IT[- ]?Grundschutz\\b'],
        "aliases": ['BSI IT-Grundschutz'],
        "notes": (
            'Hand-extension. German federal information-security baseline standard. '
            'Discovery: 1 mention; relevant for any cybersecurity role at German '
            'government / regulated sectors.'
        ),
    },
    {
        "name": 'DGLV',
        "category": 'compliance',
        "patterns": ['(?i)\\bDGLV\\b'],
        "aliases": ['DGLV'],
        "notes": (
            '5a addition. Dutch civil aviation regulation. Surfaced in NL aviation '
            'validation case.'
        ),
    },
    {
        "name": 'EN 9100',
        "category": 'compliance',
        "patterns": [
            '(?i)\\bEN\\s*9100\\b',
            '(?i)\\bAS\\s*9100\\b',
        ],
        "aliases": ['EN 9100', 'AS 9100'],
        "notes": (
            '5a addition. Aerospace QMS standard (EU = EN 9100, US = AS 9100). '
            'Surfaced in Airbus quality JD (validation Case S2/Airbus).'
        ),
    },
    {
        "name": 'GDPR',
        "category": 'compliance',
        "patterns": [
            '(?i)\\bGDPR\\b',
            '(?i)\\bDSGVO\\b',
        ],
        "aliases": ['GDPR', 'DSGVO'],
        "notes": (
            '5a addition. EU privacy regulation. DSGVO is German shorthand '
            '(Datenschutz-Grundverordnung). Validation surfaced both forms.'
        ),
    },
    {
        "name": 'GRC',
        "category": 'compliance',
        "patterns": ['(?i)\\bGRC\\b'],
        "aliases": ['GRC'],
        "notes": (
            'Hand-extension. Governance, Risk, Compliance. Discovery: 1 mention in '
            'enterprise_software; re-categorized to compliance per user decision.'
        ),
    },
    {
        "name": 'ISO 27001',
        "category": 'compliance',
        "patterns": ['(?i)\\bISO\\s*27001\\b'],
        "aliases": ['ISO 27001'],
        "notes": (
            'Hand-extension. ISO/IEC 27001 information-security management '
            "standard. Discovery extracted as bare 'ISO' (count=2) — that bare term "
            'is in EXCLUDE_NAMES; this entry replaces it with the full canonical '
            'name.'
        ),
    },
    {
        "name": 'NEN 3140',
        "category": 'compliance',
        "patterns": ['(?i)\\bNEN\\s*3140\\b'],
        "aliases": ['NEN 3140'],
        "notes": '5a addition. Dutch electrical safety standard. Surfaced in NL validation cases.',
    },
    {
        "name": 'OEA',
        "category": 'compliance',
        "patterns": ['(?i)\\b(?:OEA|AEO)\\b'],
        "aliases": ['OEA', 'AEO'],
        "notes": (
            '5a addition. EU customs Authorized Economic Operator status (German: '
            'Operatore Economico Autorizzato). Surfaced in DHL logistics JD '
            '(validation Case S2/DHL).'
        ),
    },
    {
        "name": 'SABSA',
        "category": 'compliance',
        "patterns": ['(?i)\\bSABSA\\b'],
        "aliases": ['SABSA'],
        "notes": (
            'Hand-extension. SABSA (Sherwood Applied Business Security '
            'Architecture) — security architecture methodology. Discovery: 1 '
            'mention; promoted to compliance category per user decision.'
        ),
    },
    {
        "name": 'Solvency II',
        "category": 'compliance',
        "patterns": ['(?i)\\bSolvency\\s*II\\b'],
        "aliases": ['Solvency II'],
        "notes": (
            '5a addition. EU insurance regulatory framework. Surfaced in Allianz '
            'actuarial JD (validation Case S2/Allianz).'
        ),
    },
    {
        "name": 'TOGAF',
        "category": 'compliance',
        "patterns": ['(?i)\\bTOGAF\\b'],
        "aliases": ['TOGAF'],
        "notes": (
            'Hand-extension. The Open Group Architecture Framework — enterprise '
            'architecture methodology. Discovery: 1 mention.'
        ),
    },
    {
        "name": 'VCA',
        "category": 'compliance',
        "patterns": ['(?i)\\bVCA\\b'],
        "aliases": ['VCA'],
        "notes": (
            '5a addition. Dutch contractor safety certification (Veiligheid, '
            'Gezondheid en Milieu Checklist Aannemers). Surfaced in NL validation '
            'cases. Pattern is bare \\bVCA\\b — monitor for FPs from acronym '
            'collisions.'
        ),
    },

    # ----- other -----
    {
        "name": 'Figma',
        "category": 'other',
        "patterns": ['(?i)\\bFigma\\b'],
        "aliases": ['Figma'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'IntelliJ',
        "category": 'other',
        "patterns": ['(?i)\\bIntelliJ\\b'],
        "aliases": ['IntelliJ'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'SAML',
        "category": 'other',
        "patterns": ['(?i)\\bSAML\\b'],
        "aliases": ['SAML'],
        "notes": 'Discovery: 2 mentions.',
    },
    {
        "name": 'Composer',
        "category": 'other',
        "patterns": ["(?i)\\bComposer(?!\\s*(?:de|du|des|d['']))\\b"],
        "aliases": ['Composer'],
        "notes": (
            "Hand-extension. PHP package manager. Pattern excludes French 'Composer "
            "de/du/des/d' (verb conjugation, e.g. 'composer une équipe'). "
            'Discovery: 0 mentions.'
        ),
    },
]


# --------------------------------------------------------------------------- #
#  GO_PROXIMITY_TOKENS — bare 'Go' false-positive mitigation
# --------------------------------------------------------------------------- #
#
# The verb 'go' is far more common in JD prose than the language. Phase 4
# discovery mostly avoids this because the LLM uses semantic context, but the
# regex matcher (Increment 5) needs a syntactic guardrail.
#
# Rule: a bare \bGo\b match (case-sensitive 'Go') is validated as the language
# only if at least one of these stack tokens appears within ±50 chars of the
# match. Bare 'Go' WITHOUT proximity context is dropped.
#
# 'Golang' (separate term, no ambiguity) does not require the proximity check.
#
# Token list is intentionally broad — any common stack mention is a strong
# enough signal that 'Go' refers to the language. False positives from this
# proximity check are rare and self-suppress in aggregation.

GO_PROXIMITY_TOKENS: set[str] = {
    # Other languages co-mentioned in stack lists
    "Python", "Java", "Rust", "Kotlin", "TypeScript", "JavaScript", "Ruby",
    "Scala", "Swift", "C++", "C#",
    # DevOps / infra (commonly co-listed with Go)
    "Kubernetes", "Docker", "Terraform", "gRPC", "Helm", "Jenkins",
    # Cloud
    "AWS", "Azure", "GCP",
    # Data infra
    "Kafka", "Redis", "PostgreSQL", "Elasticsearch",
    # Web frameworks (Go web frameworks)
    "Gin", "Echo", "Fiber",
}


# --------------------------------------------------------------------------- #
#  VUE_PROXIMITY_TOKENS — bare 'Vue' false-positive mitigation
# --------------------------------------------------------------------------- #
#
# Mirrors GO_PROXIMITY_TOKENS for the bare-Vue case.
#
# Calibrated against the Phase 4 100-case validation
# (pipeline/data/tech_phase4/validation_cases_labelled.jsonl). The bare \bVue\b
# pattern had an 86% false-positive rate on French JD text — matching:
#   - "en vue de [verb]"     ("with a view to ...") — most common (~15 occurrences)
#   - "Vue d'Ensemble"        ("Overview") — Foot Locker template ×3
#   - "comptes à vue"         ("sight accounts") — Allianz banking
#   - "hauteur de vue"        ("high-level perspective") — AUTO1 ×2
#   - "point de vue"          ("perspective")
#
# Rule: a bare \bVue\b match is validated as the framework only when at least
# one of these stack tokens appears within ±50 chars of the match. The explicit
# forms (Vue.js, VueJS, Vue 2, Vue 3) bypass this check — they have unambiguous
# tech context already.
#
# Token list calibrated from the Vue ecosystem terms (which co-occur with Vue
# in stack lists) plus general frontend stack indicators.

VUE_PROXIMITY_TOKENS: set[str] = {
    # Vue ecosystem (strongest signal — co-occurs naturally with Vue)
    "Pinia", "Vuex", "Nuxt", "Inertia", "Vite", "Vuetify", "Quasar",
    # Frontend co-listed languages / frameworks
    "JavaScript", "TypeScript", "React", "Angular", "Svelte",
    "HTML", "CSS", "SCSS", "Tailwind", "Bootstrap",
    # Build / runtime co-mentions
    "Node", "Webpack", "npm", "yarn", "pnpm",
    # Frontend stack qualifiers (descriptive strings that typically appear
    # near Vue mentions in a real JD's stack list)
    "frontend", "front-end", "Single Page Application", "SPA",
    "composition API", "Options API",
}


# --------------------------------------------------------------------------- #
#  C_PROXIMITY_TOKENS — bare 'C' false-positive mitigation
# --------------------------------------------------------------------------- #
#
# Phase 4d follow-up. The bare \bC\b pattern matches at corpus scale on
# non-language uses: "Section C", "Class C license", "Table C", "Annex C",
# enumerations like "(a) ... (b) ... (c) ...", grade letters, etc. Phase 4
# full-corpus run reported 1,205 required-modality counts for 'C' — implausibly
# high (Python at 789).
#
# Rule: a bare \bC\b match (case-insensitive — though the pattern preserves the
# (?i) flag from the term entry) is validated as the language only when at
# least one of these stack tokens appears within ±50 chars of the match.
# Disambiguating sibling terms (C++, C#, C/C++, Objective-C) match their own
# patterns and bypass this check.
#
# Token list draws from contexts where C the language is genuinely co-listed:
# embedded/firmware, kernel/driver work, real-time systems, microcontroller
# families, low-level systems languages.

C_PROXIMITY_TOKENS: set[str] = {
    # Sibling C-family languages (strongest co-listing signal)
    "C++", "C#", "Objective-C",
    # Mainstream languages co-listed with C in JD stack lists
    # (Python/Java cover the most common pattern: "Python, C, Java")
    "Python", "Java", "JavaScript", "TypeScript",
    # Other systems / low-level languages co-listed in stack lists
    "Rust", "Go", "Assembly", "Ada", "Fortran", "Zig",
    # Embedded / firmware / RTOS context
    "embedded", "firmware", "microcontroller", "RTOS", "FreeRTOS",
    "bare-metal", "real-time", "MISRA",
    # Microcontroller / SoC families
    "ARM", "Cortex", "STM32", "ESP32", "AVR", "RISC-V", "PIC",
    # OS / kernel context — bare "driver" intentionally excluded
    # (matches "driver license", "delivery driver" too often). The
    # kernel/Linux/POSIX/firmware tokens cover the device-driver domain.
    "Linux", "kernel", "POSIX",
    # Build / toolchain co-mentions
    "GCC", "Clang", "Make", "CMake",
    # Domains where C remains canonical
    "compiler", "operating system",
}


# --------------------------------------------------------------------------- #
#  R_PROXIMITY_TOKENS — bare 'R' false-positive mitigation
# --------------------------------------------------------------------------- #
#
# Phase 4d follow-up. The bare \bR\b pattern matches "R&D", various
# initialisms, "R = ..." formulae, "Annex R", etc. Phase 4 full-corpus run
# reported 1,042 required-modality counts.
#
# Rule: validated as the language only when at least one stats / data-science
# stack token appears within ±50 chars. Token list reflects R's actual usage
# context: statistics, data analysis, BI, visualization.

R_PROXIMITY_TOKENS: set[str] = {
    # Co-listed languages in data-stack lists (strongest signal)
    "Python", "SQL", "SAS", "SPSS", "Stata", "Julia", "MATLAB",
    # R ecosystem
    "RStudio", "R Studio", "tidyverse", "dplyr", "ggplot2", "Shiny",
    # Stats / data-science adjacent vocab
    "statistics", "statistical", "regression", "machine learning",
    "data science", "data analysis", "analytics", "modeling", "modelling",
    "biostatistics", "econometrics", "forecasting",
    # Data tooling co-mentioned with R
    "Pandas", "NumPy", "Jupyter", "Tableau", "Power BI", "Looker",
    # Database / data-platform co-mentions
    "PostgreSQL", "Snowflake", "BigQuery", "Databricks",
}


# --------------------------------------------------------------------------- #
#  COMBINE_PROXIMITY_TOKENS — bare 'Combine' false-positive mitigation
# --------------------------------------------------------------------------- #
#
# Phase 4d follow-up. The bare \bCombine\b pattern matches the English verb
# "combine" (and its inflected forms via case-insensitive match) and the
# corresponding verb form in mixed-language JDs. Phase 4 full-corpus run
# reported 514 required-modality counts; the genuine framework reference
# (Apple's Combine) is iOS-specific and rare outside Apple-platform JDs.
#
# Rule: validated as the framework only when at least one Apple/iOS stack
# token appears within ±50 chars. Token list focuses on the Swift/iOS
# ecosystem where Combine is canonical; non-iOS reactive-programming tokens
# are deliberately excluded (they don't disambiguate from the verb).

COMBINE_PROXIMITY_TOKENS: set[str] = {
    # Apple platform languages
    "Swift", "Objective-C",
    # Apple frameworks where Combine is co-mentioned
    "SwiftUI", "UIKit", "Cocoa", "AppKit", "WatchKit", "TVOS",
    # Apple platforms / IDEs
    "iOS", "iPadOS", "macOS", "watchOS", "tvOS", "Xcode",
    # Reactive-programming siblings (specifically the iOS-flavoured ones —
    # generic "RxJS" / "RxJava" intentionally excluded as they don't
    # disambiguate Combine from the verb)
    "RxSwift", "ReactiveSwift",
    # Common Apple-stack architectural patterns co-mentioned with Combine
    "MVVM", "async/await",
}


# --------------------------------------------------------------------------- #
#  HARNESS / GLUE / VAULT — ±50 proximity tokens (#119, moved from whole-listing)
# --------------------------------------------------------------------------- #
#
# These three were first tried on the whole-listing companion mechanism but FAILED
# on precision: their common-word/verb meaning CO-OCCURS with the tech companions
# in the same JD ("we harness cutting-edge technology" in a Kubernetes JD; "the
# glue of L'Oréal: the people" in an AWS JD; "Data Vault patterns" in a Terraform
# JD), so the whole-listing check kept the verb/metaphor. But the REAL platform
# always appears INSIDE a tool list — companion within a few chars
# ("Spinnaker/Harness", "S3, Glue, Athena", "Terraform, Vault") — so the narrow
# ±50 window (the Go/Vue mechanism) is the right tool. Token sets are widened
# beyond the strict CI-CD/AWS/HashiCorp core with the brand-specific neighbours
# that co-list with the real platform (JFrog/Artifactory for Harness; Amazon Web
# Services/Athena for Glue; HashiCorp/OpenBao for Vault) — the verb/metaphor cases
# don't have those nearby, so no FP cost. See findings.md §17 (#119).

HARNESS_PROXIMITY_TOKENS: set[str] = {
    "CI/CD", "Jenkins", "Argo", "Argo CD", "ArgoCD", "Spinnaker", "GitLab CI",
    "GitLab CI/CD", "GitHub Actions", "Azure DevOps", "Kubernetes", "Helm",
    # widened: brand-specific neighbours that co-list with the Harness platform
    "JFrog", "Artifactory", "CloudBees",
}

GLUE_PROXIMITY_TOKENS: set[str] = {
    "AWS", "S3", "AWS S3", "Redshift", "EC2", "Lambda", "Kinesis", "Spark",
    "PySpark", "Databricks", "Azure Databricks", "Delta Lake",
    # widened: spelled-out AWS + AWS-data neighbours that co-list with Glue
    "Amazon Web Services", "Athena", "EMR", "Step Functions",
}

VAULT_PROXIMITY_TOKENS: set[str] = {
    "Terraform", "OpenTofu/Terraform", "Kubernetes", "Keycloak", "IAM",
    "OIDC", "OAuth2", "Helm",
    # widened: HashiCorp-ecosystem neighbours that co-list with HashiCorp Vault
    "HashiCorp", "OpenBao", "Packer", "Consul", "Nomad",
}


# Mapping for the matcher: which canonical names require proximity validation
# on bare matches, and which token set to use. Used by Increment 5's matcher
# (pipeline/tech_extract.py).
PROXIMITY_REQUIRED_BARE: dict[str, set[str]] = {
    "Go": GO_PROXIMITY_TOKENS,
    "Vue": VUE_PROXIMITY_TOKENS,
    "C": C_PROXIMITY_TOKENS,
    "R": R_PROXIMITY_TOKENS,
    "Combine": COMBINE_PROXIMITY_TOKENS,
    # #119 — moved from whole-listing to ±50 (verb/metaphor co-occurs with companions)
    "Harness": HARNESS_PROXIMITY_TOKENS,
    "Glue": GLUE_PROXIMITY_TOKENS,
    "Vault": VAULT_PROXIMITY_TOKENS,
}


# --------------------------------------------------------------------------- #
#  COMPANION_REQUIRED_TERMS — whole-listing companion reconciliation (#119)
# --------------------------------------------------------------------------- #
#
# A SECOND false-positive class, distinct from the ±50-char PROXIMITY_REQUIRED_BARE
# guard above. These six terms (React, Spring, iOS, Compose, Chef, Tempo) are common
# English / German / French / Italian words OR job-title role-names where the
# ±50-char window FAILS: the term is the JOB TITLE and the stack is described
# paragraphs away. Empirical #119 finding — the ±50 window kept only 11 of 46 real
# iOS jobs (it dropped listings literally titled "iOS Engineer") and lost ~5 real
# React jobs. So for these terms we reconcile at WHOLE-LISTING scope instead:
#
#   Keep an ambiguous term's tag iff ANY of:
#     (companion)  the listing also extracted >=1 companion tech term, OR
#     (title)      title_bypass is True AND the term word appears in the job title, OR
#     (explicit)   an unambiguous spelling appears (React.js / Reactjs).
#
# title_bypass is OFF where the term word is itself a common TITLE word:
#   - "Chef de chantier / cuisine / projet" (cook / team-lead) — 95% of bare "Chef"
#     was cooks/leads; companion-only (Ansible/Puppet/Terraform) isolates the real
#     Chef config-management jobs.
#   - "Spring 2026 internship" / the season — companion-only (Java/Spring Boot/...)
#     gives 0 false negatives; "Spring Health" (a benefits vendor) is correctly dropped.
#
# Why these and NOT Go/Vue: Go/Vue are PROMISCUOUS common words with product-name
# collisions ("Vinted Go", French "Vue d'Ensemble"); for them the NARROW ±50 window
# is correct and whole-listing would RE-ADMIT those FPs (#119 measured this). Role-name
# terms are the opposite shape, hence the opposite mechanism. (Harness, Glue and Vault
# were initially here too, but turned out to share the Go/Vue shape — their verb/metaphor
# co-occurs with companions whole-listing — so they were moved to PROXIMITY_REQUIRED_BARE
# above.) Calibrated against the live corpus with every KEPT and dropped set audited
# (findings.md §17 #119 subsection). Segment, Unity, and Excel could NOT be separated
# cleanly with the current vocabulary and are deferred to a follow-up. Consumed by
# tech_extract._apply_companion_reconciliation().

REACT_COMPANIONS: set[str] = {
    "JavaScript", "TypeScript", "Node", "Angular", "AngularJS", "Vue", "Vuex",
    "Solid", "SvelteKit", "Next.js", "Nuxt", "Remix", "Astro", "Redux", "Mobx",
    "Pinia", "HTML", "HTML5", "CSS", "CSS3", "SCSS", "Tailwind", "Bootstrap",
    "Styled Components", "Webpack", "Jest", "Cypress", "Playwright", "Storybook",
    "GraphQL", "GraphQL API", "React Native", "Three.js", "htmx", "Inertia",
    "MSW", "React Testing Library", "Express.js", "WebSockets",
}

SPRING_COMPANIONS: set[str] = {  # Java / JVM ecosystem
    "Java", "Kotlin", "Kotlin Multiplatform", "Groovy", "Scala", "Spring Boot",
    "Spring Cloud", "Spring Data", "Spring Cloud Config", "Hibernate", "Maven",
    "Gradle", "JUnit", "Mockito", "jOOQ", "Reactor", "Quarkus", "Vert.x",
    "Axon Framework", "Koin", "Immutables", "Jax/RS", "RxJava", "RxJava2",
}

# Apple-dev ecosystem. NO "Android" / "mobile" — those mark device-management /
# release-manager / cross-platform roles, not iOS development (the "iOS & Android"
# Release-Manager FP in #119). Title bypass catches "iOS Engineer" titles whose
# Swift/Xcode mention sits beyond any window.
IOS_COMPANIONS: set[str] = {
    "Swift", "SwiftUI", "UIKit", "Combine", "ReactiveSwift", "Auto Layout",
    "iOS SDK", "Kotlin Multiplatform", "React Native",
}

COMPOSE_COMPANIONS: set[str] = {  # Docker Compose OR Jetpack Compose (vs the verb "compose")
    "Docker", "Kubernetes", "Kotlin", "Android", "Jetpack Compose", "Compose HTML",
    "Coroutines", "Koin", "Ktor", "Gradle",
}

CHEF_COMPANIONS: set[str] = {  # config-management / IaC (title_bypass OFF — "Chef de cuisine")
    "Ansible", "Puppet", "Terraform", "OpenTofu/Terraform",
    "Infrastructure as Code (Terraform)", "CI/CD", "Ruby", "CloudFormation",
    "Cloud Formation",
}

TEMPO_COMPANIONS: set[str] = {  # Grafana Tempo (drops Italian "tempo" = time / contract type)
    "Grafana", "Loki", "Prometheus", "Mimir/Prometheus", "OpenTelemetry",
    "Datadog", "New Relic", "Dynatrace", "Instana",
}

COMPANION_REQUIRED_TERMS: dict[str, dict] = {
    "React":   {"companions": REACT_COMPANIONS,   "title_bypass": True,  "explicit_pattern": r"(?i)\bReact\.js\b|\bReactjs\b"},
    "Spring":  {"companions": SPRING_COMPANIONS,  "title_bypass": False, "explicit_pattern": None},
    "iOS":     {"companions": IOS_COMPANIONS,     "title_bypass": True,  "explicit_pattern": None},
    "Compose": {"companions": COMPOSE_COMPANIONS, "title_bypass": True,  "explicit_pattern": None},
    "Chef":    {"companions": CHEF_COMPANIONS,    "title_bypass": False, "explicit_pattern": None},
    "Tempo":   {"companions": TEMPO_COMPANIONS,   "title_bypass": True,  "explicit_pattern": None},
}


# --------------------------------------------------------------------------- #
#  Modality markers
# --------------------------------------------------------------------------- #
#
# Per Q-B in the increment plan: EN+DE+FR coverage for v1. Other languages
# (ES/IT/NL/PL/CS/HU/PT/RO) deferred to Phase 4d if validation surfaces recall
# gaps. Per design-principles §13 — empirical calibration drives expansion.
#
# Multi-language phrasebook structure mirrors `years_vocabulary.py`. All patterns
# are case-insensitive (inline `(?i)`) and word-boundary-anchored where the
# token is naturally word-shaped. Patterns grouped by semantic role within each
# language for easier auditing.
#
# Pattern-design principle: cast wide for recall. Phase 2 calibration showed
# that the modality classifier's three position-aware rules (header > parenthesized
# > nearest-marker proximity) handle ambiguity well; the markers themselves can
# err toward inclusion. False-positive risk is mitigated by the matcher's
# proximity window (±80 chars from the tech term) and by precedence rules.
#
# Marker semantics:
#   REQUIRED_MARKERS    — phrases that mark a tech term as REQUIRED when found
#                          in the term's proximity window.
#   NICE_TO_HAVE_MARKERS — phrases that mark a tech term as NICE-TO-HAVE.
#   REQUIRED_HEADERS    — section headers that set REQUIRED as the section default
#                          for the bullet/comma list that follows.
#   NICE_TO_HAVE_HEADERS — section headers that set NICE-TO-HAVE as the section
#                          default for the following list.
#   STACK_LIST_PRECEDERS — prefixes that introduce a bare stack list ("Tech stack:");
#                           the matcher defaults bare mentions in such lists to
#                           REQUIRED unless a nice-to-have marker is in proximity.

REQUIRED_MARKERS: dict[str, list[str]] = {
    "en": [
        # Direct must-have phrases
        r"(?i)\bmust\s+have\b",
        r"(?i)\bmust\s+be\s+(?:able\s+to|proficient|familiar|experienced|comfortable)\b",
        r"(?i)\brequired\b",
        r"(?i)\bessential\b",
        r"(?i)\bmandatory\b",
        r"(?i)\bindispensable\b",
        r"(?i)\bcritical\s+skills?\b",
        # Proficiency phrases
        r"(?i)\bproficien(?:t|cy)\s+(?:in|with)\b",
        r"(?i)\bfluen(?:t|cy)\s+(?:in|with)\b",
        r"(?i)\bexpert\s+(?:in|with|knowledge\s+of)\b",
        r"(?i)\bexpertise\s+(?:in|with)\b",
        # Strong-knowledge phrases
        r"(?i)\b(?:strong|solid|deep|extensive|thorough|in[- ]?depth|advanced)\s+"
        r"(?:knowledge|experience|understanding|background)\s+(?:of|with|in)\b",
        # Demonstrated / proven
        r"(?i)\b(?:demonstrated|proven|verifiable|verified)\s+(?:experience|track\s+record|expertise)\b",
        # Possession phrasing
        r"(?i)\byou\s+(?:must|need|should|will)\s+have\b",
        r"(?i)\byou\s+have\s+(?:strong|solid|deep|extensive|advanced)\b",
        # Year-quantified experience
        r"(?i)\b\d+\+?\s+years?\s+(?:of\s+)?(?:professional\s+)?experience\s+(?:with|in|using)\b",
    ],
    "de": [
        # Direct erforderlich-style
        r"(?i)\berforderlich\b",
        r"(?i)\bvoraussetzung(?:en)?\b",
        r"(?i)\bvorausgesetzt\b",
        r"(?i)\bzwingend\b",
        r"(?i)\bnotwendig\b",
        r"(?i)\bunabdingbar\b",
        r"(?i)\bunbedingt\b",
        # Strong-knowledge phrases (German loves these)
        r"(?i)\bfundierte\s+\w+\b",        # fundierte Kenntnisse / fundiertes Wissen
        r"(?i)\bfundiertes?\s+\w+\b",
        r"(?i)\btief(?:greifend)?e?\s+\w+\b",   # tiefe / tiefgreifende
        r"(?i)\bausgeprägte\w*\s+\w+\b",   # ausgeprägte Kenntnisse
        r"(?i)\bsehr\s+gute\s+\w+\b",      # sehr gute Kenntnisse
        r"(?i)\bnachweisliche?\s+\w+\b",
        r"(?i)\bumfassende?\s+\w+\b",
        # Skill-confidence phrasing
        r"(?i)\bsicher\s+(?:in|im\s+umgang\s+mit)\b",
        r"(?i)\bsouverän\s+(?:in|im)\b",
        r"(?i)\bversier(?:t|theit)\s+(?:in|im)\b",
        # Possession phrasing
        r"(?i)\bbringen\s+sie\s+mit\b",
        r"(?i)\bsie\s+verfügen\s+über\b",
        r"(?i)\bsie\s+beherrschen\b",
        r"(?i)\bsie\s+haben\s+(?:fundierte|tiefe|sehr\s+gute|nachweisliche|umfassende)\b",
        # Year-quantified experience
        r"(?i)\bmehrjährig\w+\s+\w+\b",
        r"(?i)\b\d+\+?\s+jahre?\s+(?:berufs)?erfahrung\s+(?:mit|in)\b",
    ],
    "fr": [
        # Direct mandatory phrasing
        r"(?i)\bobligatoire\w*\b",
        r"(?i)\bexig[ée]\w*\b",
        r"(?i)\bindispensable\w*\b",
        r"(?i)\brequis\w*\b",
        r"(?i)\bimpératif\w*\b",
        r"(?i)\bnécessaire\w*\b",
        # Mastery phrasing
        r"(?i)\bmaîtris\w+\s+(?:de|des|du|d')\b",
        r"(?i)\bvous\s+maîtris\w+\b",
        r"(?i)\bbonne\s+maîtrise\s+(?:de|des|du)\b",
        r"(?i)\bexcellente\s+maîtrise\b",
        # Experience-qualified
        r"(?i)\bexpérience\s+(?:confirm[ée]e|solide|significative|approfondie|professionnelle\s+confirmée)\b",
        r"(?i)\bexpertise\s+(?:en|sur|dans)\b",
        r"(?i)\bsolide\s+expérience\b",
        # Possession phrasing
        r"(?i)\bvous\s+(?:avez|disposez|possédez)\s+(?:une\s+)?(?:expérience|expertise|maîtrise|connaissance)\b",
        # Year-quantified experience
        r"(?i)\b\d+\+?\s+(?:ans?|années?)\s+d['']?expérience\s+(?:en|sur|avec|dans)\b",
    ],
}

NICE_TO_HAVE_MARKERS: dict[str, list[str]] = {
    "en": [
        # Direct plus / nice-to-have
        r"(?i)\b(?:is|are|would\s+be)\s+a\s+plus\b",
        r"(?i)\bnice[- ]to[- ]have\b",
        r"(?i)\bbonus\s+(?:points?|skills?)?\b",
        r"(?i)\b(?:is|are|would\s+be)\s+(?:a\s+)?bonus\b",
        # Soft preference
        r"(?i)\bideally\b",
        r"(?i)\bpreferably\b",
        r"(?i)\bpreferred\b",
        r"(?i)\bdesirable\b",
        r"(?i)\bdesired\b",
        r"(?i)\badvantageous\b",
        r"(?i)\b(?:is|are|would\s+be)\s+(?:advantageous|beneficial|appreciated|valued|helpful|welcomed?)\b",
        # Exposure / familiarity (typically nice-to-have)
        r"(?i)\bexposure\s+to\b",
        r"(?i)\bfamiliarity\s+with\b",
        r"(?i)\bfamiliar\s+with\b",
        r"(?i)\bsome\s+experience\s+(?:with|in|of)\b",
        # Conditional possession
        r"(?i)\bif\s+you\s+have\b",
        r"(?i)\bbonus\s+if\s+you\b",
    ],
    "de": [
        # Direct nice-to-have
        r"(?i)\bwünschenswert\b",
        r"(?i)\bvon\s+vorteil\b",
        r"(?i)\bvorteilhaft\b",
        r"(?i)\bnice[- ]to[- ]have\b",
        # Ideal / preferred
        r"(?i)\bidealerweise\b",
        r"(?i)\bbevorzugt\b",
        # "Plus / Pluspunkt" forms
        r"(?i)\bein\s+plus\b",
        r"(?i)\b(?:wäre|wären)\s+(?:ein\s+plus|von\s+vorteil|wünschenswert|vorteilhaft)\b",
        r"(?i)\bpluspunkte?\b",
        # Soft / introductory
        r"(?i)\b(?:erste|grundlegende)\s+(?:erfahrungen?|kenntnisse?)\b",
        r"(?i)\bdarüber\s+hinaus\b",
        r"(?i)\bzusätzlich\b",
        # Pleasant phrasing ("we'd be glad if...")
        r"(?i)\bfreuen\s+wir\s+uns\b",
        r"(?i)\bwäre\s+toll\b",
        r"(?i)\bwäre\s+schön\b",
        # Conditional possession
        r"(?i)\bsofern\s+sie\b",
        r"(?i)\bfalls\s+sie\b",
    ],
    "fr": [
        # Direct plus / atout
        r"(?i)\bun\s+(?:plus|atout)\b",
        r"(?i)\bserait?\s+un\s+(?:plus|atout)\b",
        r"(?i)\b(?:atout|atouts)\b",
        # Apprecié / souhaité
        r"(?i)\bappréci[ée]\w*\b",
        r"(?i)\bsouhait[ée]\w*\b",
        r"(?i)\bsouhaitable\b",
        # Ideal / preferred
        r"(?i)\bidéalement\b",
        r"(?i)\bde\s+préférence\b",
        # "Would be appreciated" forms
        r"(?i)\bserait?\s+(?:apprécié|un\s+plus|un\s+atout|bienvenu)\w*\b",
        # Bonus / complement
        r"(?i)\bbonus\b",
        r"(?i)\ben\s+plus\b",
        r"(?i)\bcomplémentaire\b",
        # Soft introductory
        r"(?i)\b(?:premières?|première)\s+(?:expériences?|connaissances?)\b",
    ],
}

REQUIRED_HEADERS: dict[str, list[str]] = {
    "en": [
        # Direct must-have headers
        r"(?i)\b(?:Required|Requirements?|Must[- ]have|Must[- ]haves?|Mandatory|Essential)\b\s*[:\-—]?",
        r"(?i)\b(?:Hard|Minimum|Key|Core)\s+(?:requirements?|qualifications?|skills?)\b\s*[:\-—]?",
        # Profile-style headers ("Your profile" is a German MNC convention but
        # also appears in English JDs from German companies)
        r"(?i)\bYour\s+profile\b\s*[:\-—]?",
        r"(?i)\bAbout\s+you\b\s*[:\-—]?",
        # NOTE: "We are looking for / need / require / expect" was previously
        # here but removed in 5b — it matches JD intro prose ("We are looking
        # for a Senior X to join our Y team") far more often than an actual
        # section header. Removed to fix false-positive section detection.
        # "What you'll bring" family
        r"(?i)\bWhat\s+(?:you['']?ll\s+bring|you\s+(?:bring|have|need|will\s+have))\b\s*[:\-—]?",
        # Skills-required forms
        r"(?i)\bSkills?\s+(?:required|needed)\b\s*[:\-—]?",
        r"(?i)\bQualifications?\b\s*[:\-—]?",
        r"(?i)\bMust\s+have\s+skills?\b\s*[:\-—]?",
    ],
    "de": [
        # Direct anforderungen / voraussetzungen
        r"(?i)\b(?:Anforderungen|Voraussetzungen|Pflichtanforderungen|Mindestanforderungen)\b\s*[:\-—]?",
        r"(?i)\b(?:Erforderlich|Notwendig)\b\s*[:\-—]?",
        # Profile-style (very common in DE JDs)
        r"(?i)\bIhr\s+Profil\b\s*[:\-—]?",
        r"(?i)\bIhre\s+(?:Qualifikationen?|Fähigkeiten|Kompetenzen)\b\s*[:\-—]?",
        # "You bring with you" — der DE staple
        r"(?i)\b(?:Sie|Du)\s+bringen?\s+mit\b\s*[:\-—]?",
        r"(?i)\bWas\s+(?:Sie|Du)\s+mitbringen?\b\s*[:\-—]?",
        r"(?i)\bDas\s+bringen?\s+(?:Sie|Du)\s+mit\b\s*[:\-—]?",
        # Possession / haben
        r"(?i)\b(?:Sie|Du)\s+(?:haben|hast)\b\s*[:\-—]?",
        r"(?i)\b(?:Sie|Du)\s+verfügen?\s+über\b\s*[:\-—]?",
        # What we expect
        r"(?i)\bWas\s+wir\s+erwarten\b\s*[:\-—]?",
        r"(?i)\bUnsere\s+Anforderungen\b\s*[:\-—]?",
        # Profile-shape names
        r"(?i)\bAnforderungsprofil\b\s*[:\-—]?",
        r"(?i)\bQualifikationsprofil\b\s*[:\-—]?",
    ],
    "fr": [
        # Direct profile / requirements
        r"(?i)\bProfil\s+(?:recherché|requis|souhaité)\b\s*[:\-—]?",
        r"(?i)\bVotre\s+profil\b\s*[:\-—]?",
        r"(?i)\bCompétences?\s+(?:requises?|obligatoires?|nécessaires?)\b\s*[:\-—]?",
        r"(?i)\bVos\s+compétences\b\s*[:\-—]?",
        # Direct mandatory flags
        r"(?i)\b(?:Indispensable|Obligatoire|Exigences|Prérequis)\b\s*[:\-—]?",
        # "You have" / "You are"
        r"(?i)\bVous\s+(?:avez|êtes|maîtrisez|disposez|possédez)\b\s*[:\-—]?",
        # Description shape
        r"(?i)\bLe\s+(?:candidat|profil)\s+(?:idéal\s+)?(?:doit|aura)\b\s*[:\-—]?",
        # Mission / role context
        r"(?i)\bCe\s+que\s+vous\s+(?:apportez|maîtrisez)\b\s*[:\-—]?",
    ],
}

NICE_TO_HAVE_HEADERS: dict[str, list[str]] = {
    "en": [
        # Direct nice-to-have / plus
        r"(?i)\bNice[- ]to[- ]have\b\s*[:\-—]?",
        r"(?i)\b(?:Pluses?|Pluses\.|Bonus(?:es)?|Bonus\s+points?|Optional)\b\s*[:\-—]?",
        r"(?i)\bDesirable\s+(?:skills?)?\b\s*[:\-—]?",
        # Soft / additional
        r"(?i)\b(?:Preferred|Ideally|Additional)\s+(?:skills?|qualifications?|experience)?\b\s*[:\-—]?",
        r"(?i)\b(?:Bonus|Extra)\s+skills?\b\s*[:\-—]?",
        # "What sets you apart" family
        r"(?i)\bWhat\s+sets\s+you\s+apart\b\s*[:\-—]?",
        r"(?i)\bIt['']?s\s+a\s+plus\s+if\b\s*[:\-—]?",
    ],
    "de": [
        # Direct nice-to-have / wünschenswert
        r"(?i)\bWünschenswert\b\s*[:\-—]?",
        r"(?i)\bVon\s+Vorteil\b\s*[:\-—]?",
        r"(?i)\bVorteilhaft\b\s*[:\-—]?",
        r"(?i)\bIdealerweise\b\s*[:\-—]?",
        # "Plus / Pluspunkte"
        r"(?i)\bPluspunkte?\b\s*[:\-—]?",
        r"(?i)\bEin\s+Plus\b\s*[:\-—]?",
        # Bonus / Optional
        r"(?i)\bBonus\b\s*[:\-—]?",
        r"(?i)\bOptional\b\s*[:\-—]?",
        r"(?i)\bNice[- ]to[- ]have\b\s*[:\-—]?",
        # "Was Sie auszeichnet" / "Was uns freut"
        r"(?i)\bWas\s+(?:Sie|Dich|Euch)\s+auszeichnet\b\s*[:\-—]?",
        r"(?i)\bWas\s+(?:uns|wir)\s+(?:freut|begeistern\s+würde)\b\s*[:\-—]?",
        # Additional skills
        r"(?i)\bZusätzliche\s+(?:Skills|Kenntnisse|Qualifikationen)\b\s*[:\-—]?",
    ],
    "fr": [
        # Direct atouts / plus
        r"(?i)\bAtouts?\b\s*[:\-—]?",
        r"(?i)\bPlus\s*[:\-—]?",   # bare "Plus:" header
        r"(?i)\bEn\s+plus\b\s*[:\-—]?",
        # Optional / Souhaité
        r"(?i)\b(?:Optionnel|Souhaité|Idéalement)\b\s*[:\-—]?",
        r"(?i)\bBonus\b\s*[:\-—]?",
        r"(?i)\bNice[- ]to[- ]have\b\s*[:\-—]?",
        # Additional skills
        r"(?i)\bCompétences?\s+(?:supplémentaires?|complémentaires?|appréciées?)\b\s*[:\-—]?",
    ],
}

STACK_LIST_PRECEDERS: dict[str, list[str]] = {
    "en": [
        r"(?i)\b(?:Tech|Technology|Technical)\s+stack\b\s*[:\-—]?",
        r"(?i)\bStack\b\s*[:\-—]",      # bare "Stack:" with mandatory colon to avoid matching "stack overflow"
        r"(?i)\bTechnologies\b\s*[:\-—]",
        r"(?i)\bTools\b\s*[:\-—]",
        r"(?i)\bToolkit\b\s*[:\-—]?",
        r"(?i)\bOur\s+stack\b\s*[:\-—]?",
        r"(?i)\bWe\s+(?:use|work\s+with|build\s+with)\b\s*[:\-—]?",
        r"(?i)\bLanguages\s+and\s+tools\b\s*[:\-—]?",
        r"(?i)\bSkills\s+and\s+tools\b\s*[:\-—]?",
    ],
    "de": [
        r"(?i)\bTech[- ]?Stack\b\s*[:\-—]?",
        r"(?i)\bTechnologie[- ]?Stack\b\s*[:\-—]?",
        r"(?i)\bStack\b\s*[:\-—]",
        r"(?i)\bTechnologien\b\s*[:\-—]",
        r"(?i)\bTools\b\s*[:\-—]",
        r"(?i)\bWerkzeuge\b\s*[:\-—]",
        r"(?i)\bUnser\s+Stack\b\s*[:\-—]?",
        r"(?i)\bUnsere\s+Technologien\b\s*[:\-—]?",
        r"(?i)\bWir\s+(?:verwenden|arbeiten\s+mit|nutzen|bauen\s+mit)\b\s*[:\-—]?",
    ],
    "fr": [
        r"(?i)\bStack\s+(?:technique|technologique)\b\s*[:\-—]?",
        r"(?i)\bStack\b\s*[:\-—]",
        r"(?i)\bTechnologies\b\s*[:\-—]",
        r"(?i)\bOutils\b\s*[:\-—]",
        r"(?i)\bNotre\s+stack\b\s*[:\-—]?",
        r"(?i)\bEnvironnement\s+technique\b\s*[:\-—]?",
        r"(?i)\bNous\s+(?:utilisons|travaillons\s+avec|déployons)\b\s*[:\-—]?",
    ],
}


# --------------------------------------------------------------------------- #
#  Exclusions — STUB (filled in 3c)
# --------------------------------------------------------------------------- #
#
# Names that look tech-ish but should never count as tech-stack matches.
# Populated from discovery noise patterns (company names, methodologies,
# generic concepts, learning platforms, etc.).

EXCLUDE_NAMES: set[str] = {
    'agile/scrum',
    'ai',
    'ai agent context management',
    'ai tools',
    'airbus',
    'amazon',
    'autodesk',
    'aws ai',
    'aws cloud',
    'azure ai',
    'azure cloud',
    'azure services',
    'big data',
    'booking.com',
    'bosch',
    'ci/cd pipelines',
    'cisco',
    'cloud',
    'conversational ai',
    'conversational design',
    'data mesh',
    'datacamp',
    'dependency injection',
    'elk stack',
    'englisch',
    'english',
    'event-driven architecture',
    'generative ai',
    'git-scm',
    'google ai',
    'google compute',
    'google enterprise',
    'google sheets',
    'hellofresh',
    'http/rest',
    'iso',
    'jvm',
    'ki methoden',
    'large language models',
    'linkedin learning',
    'maestro',
    'mathematik',
    'microsoft',
    'monorepo tools',
    'ms office',
    'ms tools',
    'mvi',
    'mvvm',
    'mvvm-c',
    'natural language understanding',
    'non-relational databases',
    'nosql databases',
    'office',
    'oscilloscopes',
    'prompt engineering',
    'rbac',
    'relational databases',
    'relational databases / sql',
    'rest',
    'rest apis',
    'restful apis',
    'rheinmetall',
    'serverless applications',
    'serverless architecture',
    'sharepoints',
    'signal spectrum analyzers',
    'vcs',
    'vector network analyzers',
    'webhooks',
    'zero trust',
}
