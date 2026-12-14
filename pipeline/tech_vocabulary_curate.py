"""Phase 4 increment 3c — curate tech_vocabulary.py from discovery aggregate.

Reads pipeline/data/tech_phase4/vocabulary_aggregated.json (1,039 distinct terms
discovered by Ollama llama3.1:8b on the v2 extended pool) and applies the
curation rules agreed during 3c planning. Output: Python source code for the
TECH_TERMS list and EXCLUDE_NAMES set.

The rules below are the auditable source of truth for the curation. To re-run
after corpus refresh or to adjust curation, edit the rule constants and re-run:

    python tech_vocabulary_curate.py

This writes generated code to:
    pipeline/data/tech_phase4/curate_output.py

Then patch the relevant sections of pipeline/tech_vocabulary.py manually
(replacing the existing TECH_TERMS list and EXCLUDE_NAMES set).

This script does NOT directly modify pipeline/tech_vocabulary.py — that file
contains hand-edited markers/headers/GO_PROXIMITY_TOKENS that are out of scope
for automated curation.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
AGG_JSON = Path(__file__).parent / "data" / "tech_phase4" / "vocabulary_aggregated.json"
OUT_PY = Path(__file__).parent / "data" / "tech_phase4" / "curate_output.py"

MIN_COUNT = 2  # filter out long-tail / one-off mentions

# --------------------------------------------------------------------------- #
#  CURATION RULES
# --------------------------------------------------------------------------- #

# Categories dropped entirely (not stack-filter material per design-principles §1)
DROP_CATEGORIES: set[str] = {
    "methodology_or_concept",  # Scrum, Kanban, MLOps, GitOps — process not product
    "communication_platform",   # Slack, Zoom — not stack-filter material
    # Other zero-count-after-filter categories drop automatically via MIN_COUNT.
}

# Off-enum LLM-invented categories with legit tech inside; reroute to enum members
RECAT_CATEGORIES: dict[str, str] = {
    "web_server": "devops_tool",
    "version_control": "devops_tool",
    "component_library": "library",
    "security_tool": "devops_tool",
    "testing_framework": "library",
    "testing_tool": "library",
    "low-code_platform": "enterprise_software",
    "ci_cd_tool": "devops_tool",
    "design_tool": "other",
    # ide / spreadsheet_software / routing_protocol / firewall / firewall_software
    # / presentation_software / word_processing_tool / tool — all count<2, drop via filter
}

# Per-term category corrections (lookup_key → new category).
# These trump the source category from discovery. Lookup_key is term-name lowercased.
TERM_RECATEGORIZATIONS: dict[str, str] = {
    # User-confirmed during 3c planning
    "salesforce": "enterprise_software",
    # AI coding tools — productivity dev tools, kept per user decision
    "cursor": "devops_tool",
    "github copilot": "devops_tool",
    "claude code": "devops_tool",
    "tabnine": "devops_tool",
    # AI/LLM agent libraries (LLM put them in 'other', they're libraries)
    "crewai": "library",
    "langgraph": "library",
    "langsmith": "library",
    # Real products misclassified
    "intellij": "other",        # developer tool — keep but no IDE category
    "unity": "framework",        # game engine
    "tempo": "devops_tool",      # Grafana ecosystem (logging/tracing)
    "mimir/prometheus": "devops_tool",
    "chatgpt": "cloud_service",  # AI service
    "saml": "other",             # auth protocol
    # Compliance frameworks — new compliance category per user decision
    "iso 27001": "compliance",
    "nist": "compliance",
    "sabsa": "compliance",
    "togaf": "compliance",
    "bsi it-grundschutz": "compliance",
    "owasp top": "compliance",
    "owasp asvs/masvs": "compliance",
    "cis": "compliance",
    "grc": "compliance",
}

# Specific term names to drop (lowercased keys). Reasons grouped.
DROP_NAMES: set[str] = {
    # ----- Generic concepts (not specific products)
    "ci/cd pipelines", "rest", "rest apis", "restful apis", "http/rest",
    "serverless applications", "serverless architecture",
    "ai", "ai tools", "generative ai", "large language models",
    "natural language understanding", "big data", "monorepo tools",
    "webhooks",
    "relational databases", "nosql databases", "non-relational databases",
    "relational databases / sql",
    "ki methoden",
    # ----- Architectural patterns (not tools)
    "dependency injection", "event-driven architecture", "data mesh",
    "zero trust", "prompt engineering",
    "mvvm", "mvi", "mvvm-c", "rbac",
    "ai agent context management", "conversational ai", "conversational design",
    "agile/scrum",
    # ----- Company / brand names (not their products)
    "hellofresh", "airbus", "bosch", "cisco", "rheinmetall", "autodesk",
    "microsoft",          # bare term too generic; specific MS products kept
    "google enterprise", "google compute", "amazon",
    "booking.com",
    # ----- Language requirements / school subjects
    "english", "englisch", "mathematik",
    # ----- Out-of-scope hardware (RF / electronic instruments)
    "oscilloscopes", "signal spectrum analyzers", "vector network analyzers",
    # ----- Learning platforms (not tech-stack)
    "datacamp", "linkedin learning",
    # ----- Per user decision (3c)
    "jvm",
    # ----- Typos / generic
    "sharepoints",        # actual product is SharePoint (kept separately if surfaced)
    "ms tools", "office", "ms office",
    "google ai", "azure ai", "aws ai",  # generic vendor-AI labels
    "cloud", "azure cloud", "aws cloud", "azure services",
    "google sheets",     # not stack-filter material
    "vcs", "git-scm",    # subsumed by Git
    # ----- ELK Stack — composite name; specific products (Elasticsearch, Kibana,
    # Logstash) are kept individually
    "elk stack",
    # ----- 'ISO' (bare) — malformed extraction; the proper canonical 'ISO 27001'
    # comes in via HAND_EXTENSION below.
    "iso",
    # ----- "Maestro" — ambiguous (UI testing tool? mobile orchestrator?), 2 mentions
    "maestro",
    # ----- "Anvil" — Kotlin DI framework but only 3 mentions; ambiguous (also a build tool)
    # kept; remove if proves to be noise
}

# Alias merges: canonical_name → list of source names (lowercased lookup keys).
# All listed sources merge into a single TECH_TERMS entry under the canonical name.
# The canonical name's regex pattern catches all variants.
ALIAS_MERGES: dict[str, list[str]] = {
    "Go": ["go", "golang"],
    "Azure": ["azure", "microsoft azure", "ms azure", "azure cloud"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Kubernetes": ["kubernetes", "k8s"],
    "PostgreSQL": ["postgresql", "postgres"],
    "Power BI": ["power bi", "powerbi"],
    "Kafka": ["kafka", "apache kafka"],
    "Spark": ["spark", "apache spark"],
    "Node": ["node", "nodejs", "node.js"],
    "AWS": ["aws", "amazon web services", "amazon web services (aws)"],
    "MS SQL Server": ["ms sql", "ms sql server", "sql server"],
    "Microsoft Dynamics": ["microsoft dynamics", "microsoft dynamics ax",
                            "dynamics", "dynamics 365"],
    # Note: Angular + AngularJS handled by the Angular pattern itself, not aliasing.
    # Same for React/React.js, Vue/Vue.js — single canonical, regex catches variants.
}

# Reverse-lookup: source_lookup_key → canonical_name (built from ALIAS_MERGES)
ALIAS_LOOKUP: dict[str, str] = {}
for canonical, sources in ALIAS_MERGES.items():
    for source in sources:
        ALIAS_LOOKUP[source] = canonical

# Per-term special-case patterns (lookup_key → list of regex patterns).
# Used when the auto-generated `(?i)\bTermName\b` is wrong for a term.
# Lookup keys are CANONICAL names (post-alias-merge) lowercased.
SPECIAL_PATTERNS: dict[str, list[str]] = {
    # Schema-illustration terms (preserved from 3a)
    "python":       [r"(?i)\bPython\b"],
    "java":         [r"(?i)\bJava\b(?!Script)"],
    ".net":         [r"(?i)\.NET\b", r"(?i)\bASP\.NET\b"],
    "c#":           [r"\bC#"],
    "c++":          [r"\bC\+\+"],
    "c/c++":        [r"\bC/C\+\+"],
    # AWS variants — case-sensitive
    "aws":          [r"\bAWS\b", r"(?i)\bAmazon\s+Web\s+Services\b"],
    # Vue — multi-form: explicit Vue.js / VueJS / Vue 2 / Vue 3 always valid;
    # bare \bVue\b matches but needs proximity validation by the matcher per
    # VUE_PROXIMITY_TOKENS in tech_vocabulary.py. Calibrated from validation
    # finding: 86% FP rate on bare Vue in FR text (en vue de, comptes à vue,
    # Vue d'Ensemble, hauteur de vue, point de vue). Same architecture as Go.
    "vue":          [
        r"(?i)\bVue\.js\b",
        r"(?i)\bVue[Jj][Ss]\b",
        r"\bVue\s+[23](?:\.\d+)*\b",
        r"\bVue\b",
    ],
    # PHP with version-suffix tolerance: "PHP", "PHP 8", "PHP 8.4" all match
    # and canonicalize to PHP. Validation finding: PHP version suffixes appear
    # in JD prose; canonicalizing keeps them all under the PHP entry.
    "php":          [r"(?i)\bPHP(?:\s*\d+(?:\.\d+)*)?\b"],
    # Microsoft Office multilingual aliases. Validation found German
    # "Microsoft-Office-365" (hyphenated), "MS-Office" (hyphenated), French
    # "Pack Office" / "outils bureautiques", Italian "pacchetto Microsoft Office".
    "microsoft office": [
        r"(?i)\bMicrosoft[-\s]+Office(?:[-\s]+\d+)?\b",
        r"(?i)\bMS[-\s]+Office\b",
        r"(?i)\bPack\s+Office\b",
        r"(?i)\bpacchetto\s+Microsoft\s+Office\b",
        r"(?i)\bOffice[-\s]+365\b",
    ],
    # PowerPoint with space-tolerant pattern (validation found "Power Point").
    "powerpoint":   [r"(?i)\bPower[-\s]?Point\b"],
    # Cloud-platform aliases
    "azure":        [r"(?i)\bAzure\b", r"(?i)\bMicrosoft\s+Azure\b", r"(?i)\bMS\s+Azure\b"],
    "gcp":          [r"\bGCP\b", r"(?i)\bGoogle\s+Cloud(?:\s+Platform)?\b"],
    # Kubernetes / k8s
    "kubernetes":   [r"(?i)\bKubernetes\b", r"\bk8s\b"],
    # PostgreSQL / Postgres
    "postgresql":   [r"(?i)\bPostgreSQL\b", r"(?i)\bPostgres\b"],
    # Power BI variants
    "power bi":     [r"(?i)\bPower\s*BI\b"],
    # Kafka variants
    "kafka":        [r"(?i)\bKafka\b", r"(?i)\bApache\s+Kafka\b"],
    "spark":        [r"(?i)\bSpark\b", r"(?i)\bApache\s+Spark\b"],
    # Node — strict to avoid 'node' as in 'node in graph'
    "node":         [r"(?i)\bNode(?:\.?js)?\b"],
    # MS SQL Server family
    "ms sql server": [r"(?i)\b(?:MS\s+)?SQL\s+Server\b", r"(?i)\bMS\s+SQL\b"],
    # Microsoft Dynamics family
    "microsoft dynamics": [r"(?i)\bMicrosoft\s+Dynamics(?:\s+(?:AX|365))?\b",
                           r"(?i)\bDynamics\s+365\b"],
    # Go — bare 'Go' requires proximity check; pattern matches Golang directly
    "go":           [r"\bGolang\b", r"\bGo\b"],   # matcher applies GO_PROXIMITY_TOKENS for bare Go
    # Spring family — the framework
    "spring":       [r"(?i)\bSpring\b(?!\s*Cloud)"],   # 'Spring Cloud' is separate
    "spring boot":  [r"(?i)\bSpring\s*Boot\b"],
    "spring cloud": [r"(?i)\bSpring\s*Cloud\b"],
    # Apache (web server, with ambiguity note in entry)
    "apache":       [r"(?i)\bApache\b(?!\s+(?:Kafka|Spark|Hadoop|Hive|HBase|Beam|Flink))"],
    # Visual Objects (legacy ERP language)
    "visual objects": [r"(?i)\bVisual\s+Objects\b"],
    # X++ (Microsoft Dynamics AX language)
    "x++":          [r"\bX\+\+"],
    # PL/SQL
    "pl/sql":       [r"(?i)\bPL/SQL\b"],
    # CSS / SCSS combined
    "css/scss":     [r"(?i)\bCSS/SCSS\b"],
    # Vector DB — generic, but only 1 mention so drops via MIN_COUNT
    # AWS S3 / S3
    "s3":           [r"(?i)\bS3\b", r"(?i)\bAWS\s+S3\b"],
    "aws s3":       [r"(?i)\bAWS\s+S3\b"],
    # Pub/Sub
    "pub/sub":      [r"(?i)\bPub/Sub\b"],
    # AWS SQS/SNS family
    "aws sqs/sns":  [r"(?i)\bAWS\s+SQS/SNS\b"],
    # React and Angular with .js suffix variants (Vue is handled above with
    # multi-pattern + proximity-required-bare; don't add a duplicate "vue" key
    # here — Python dict-literal duplicate keys silently overwrite).
    "react":        [r"(?i)\bReact(?:\.?js)?\b"],
    "angular":      [r"(?i)\bAngular(?:JS)?\b"],
}

# Per-term notes (lookup_key → note string). Auto-generated entries get a default
# "Discovery: N mentions" note unless overridden here.
SPECIAL_NOTES: dict[str, str] = {
    # Schema-illustration terms — preserve detailed regex documentation from 3a
    "python": "Simple word-boundary case. Highest-volume term in discovery (312 "
              "mentions across 780 records). No false-positive risk — 'python' as "
              "English vocabulary (the snake) is rare in JD prose and harmless.",
    "java": "NEGATIVE LOOKAHEAD `(?!Script)` is critical — without it, every "
            "'JavaScript' mention would also count as 'Java'. Classic regex gotcha; "
            "the lookahead consumes nothing but blocks the match when the next "
            "characters are 'Script'. Discovery: 113 mentions.",
    ".net": "Leading literal dot is the WORD-BOUNDARY trigger; \\b activates at "
            "the boundary between non-word ('.') and word ('N'). Two patterns: "
            "bare '.NET' (catches .NET / .NET Core / .NET 6) and 'ASP.NET' (catches "
            "ASP.NET / ASP.NET Web API). Discovery: 15 mentions.",
    "c#": "Pattern has \\b only on the LEFT — '#' is non-word, so a trailing \\b "
          "would never match. Case-sensitive (no IGNORECASE) since 'C#' is always "
          "uppercase-C in JD prose; lowercase would be a typo. Discovery: 30 mentions.",
    # Notable per-term notes (regex shape, ambiguity, alias logic)
    "aws": "Case-sensitive '\\bAWS\\b' (no IGNORECASE) — lowercase 'aws' would be "
           "an extraction error. Long-form 'Amazon Web Services' handled by second "
           "pattern. Discovery: 172+2 mentions.",
    "go": "Bare '\\bGo\\b' requires proximity validation by GO_PROXIMITY_TOKENS in "
          "the matcher (see Increment 5). 'Golang' (separate pattern) is unambiguous. "
          "Without proximity check, the verb 'go' would produce massive false positives. "
          "Discovery: 43+22 mentions (Go + Golang).",
    "kubernetes": "Alias 'k8s' merges into Kubernetes. Discovery: 170+5 mentions.",
    "postgresql": "Alias 'Postgres' merges into PostgreSQL. Discovery: 39+4 mentions.",
    "azure": "Aliases 'Microsoft Azure', 'MS Azure', 'Azure Cloud' merge. "
             "Discovery: 76+11+1+3 mentions.",
    "gcp": "Aliases 'Google Cloud', 'Google Cloud Platform' merge. "
           "Discovery: 36+4+7 mentions.",
    "kafka": "Alias 'Apache Kafka' merges. Discovery: 68+6 mentions.",
    "spark": "Alias 'Apache Spark' merges. Discovery: 13+3 mentions.",
    "power bi": "Alias 'PowerBI' merges (whitespace difference). Discovery: 22+7+3+1 mentions.",
    "node": "Aliases 'NodeJS', 'Node.js' merge via pattern. Discovery: 30+2+1 mentions.",
    "microsoft dynamics": "Family: Dynamics, Dynamics 365, Dynamics AX. "
                          "Discovery: 1+1+1 mentions.",
    "ms sql server": "Family: MS SQL, SQL Server, MS SQL Server. Discovery: 1+1+1 mentions.",
    "apache": "AMBIGUOUS — Apache Foundation makes Kafka/Spark/Hadoop/etc. (each a "
              "separate entry). Pattern uses negative lookahead to avoid matching "
              "those products. Bare 'Apache' typically refers to the web server. "
              "Kept per user decision; verify in Increment 4 validation.",
    "salesforce": "Re-categorized from cloud_platform → enterprise_software per "
                  "3c user decision (Salesforce is CRM/SaaS, not a cloud-compute platform).",
    "vue": "Multi-pattern entry. Vue.js / VueJS / Vue 2 / Vue 3 explicit forms "
           "always valid. Bare `\\bVue\\b` matches but needs proximity validation "
           "via VUE_PROXIMITY_TOKENS in tech_vocabulary.py — calibrated against the "
           "Phase 4 validation finding of 86% FP rate on bare Vue in French text "
           "(en vue de, comptes à vue, Vue d'Ensemble, hauteur de vue, point de vue). "
           "Same architecture as Go.",
    "php": "Version-tolerant pattern: matches PHP, PHP 8, PHP 8.4, PHP 7.4, etc. "
           "All canonicalize to PHP. Discovery: 13 mentions; validation surfaced "
           "version-suffix variants.",
    "microsoft office": "Multilingual aliases: 'Microsoft Office', 'Microsoft-Office-365' "
                        "(DE hyphenated), 'MS Office', 'MS-Office' (DE hyphenated), "
                        "'Pack Office' (FR), 'pacchetto Microsoft Office' (IT), "
                        "'Office 365'. All canonicalize to Microsoft Office. Validation "
                        "surfaced 47 office-productivity labels (15.4% of all labels) "
                        "across 5 languages.",
    "powerpoint": "Space-tolerant pattern: 'PowerPoint', 'Power Point', 'PowerPoint' "
                  "all match. Validation finding.",
    "cursor": "AI coding tool. Re-categorized from 'other' → devops_tool per 3c user "
              "decision (productivity tools indicating engineering culture).",
    "github copilot": "AI coding tool. Re-categorized from 'other' → devops_tool per "
                       "3c user decision.",
    "claude code": "AI coding tool. Re-categorized from 'other' → devops_tool per "
                    "3c user decision.",
}

# Hand-extension terms — small-shop European web-dev tech the corpus under-samples.
# Each entry justified by the discovery report's "Documented residual limitation".
HAND_EXTENSION: list[dict] = [
    # ===== PHP / Laravel ecosystem =====
    {"name": "Laravel", "category": "framework",
     "patterns": [r"(?i)\bLaravel\b"],
     "aliases": ["Laravel"],
     "notes": "Hand-extension. Discovery: 1 mention; corpus under-samples small-shop "
              "European PHP/Laravel work. See discovery report 'Documented residual "
              "limitation'. Required regardless of corpus frequency for any candidate "
              "filtering PHP work."},
    {"name": "Eloquent", "category": "library",
     "patterns": [r"(?i)\bEloquent\b"],
     "aliases": ["Eloquent"],
     "notes": "Hand-extension. Laravel's ORM. Discovery: 0 mentions."},
    {"name": "Composer", "category": "other",
     "patterns": [r"(?i)\bComposer(?!\s*(?:de|du|des|d['']))\b"],
     "aliases": ["Composer"],
     "notes": "Hand-extension. PHP package manager. Pattern excludes French "
              "'Composer de/du/des/d' (verb conjugation, e.g. 'composer une équipe'). "
              "Discovery: 0 mentions."},
    {"name": "Sanctum", "category": "library",
     "patterns": [r"(?i)\bSanctum\b"],
     "aliases": ["Sanctum"],
     "notes": "Hand-extension. Laravel's API auth library."},
    {"name": "Blade", "category": "library",
     "patterns": [r"(?i)\bBlade\b"],
     "aliases": ["Blade"],
     "notes": "Hand-extension. Laravel's templating engine. Possible false positives "
              "from generic 'blade' usage; if seen in validation, narrow pattern."},
    {"name": "Livewire", "category": "library",
     "patterns": [r"(?i)\bLivewire\b"],
     "aliases": ["Livewire"],
     "notes": "Hand-extension. Laravel's full-stack reactive framework."},
    {"name": "Symfony", "category": "framework",
     "patterns": [r"(?i)\bSymfony\b"],
     "aliases": ["Symfony"],
     "notes": "Hand-extension reinforcement. Discovery: 2 mentions; corpus under-samples."},
    {"name": "CodeIgniter", "category": "framework",
     "patterns": [r"(?i)\bCodeIgniter\b"],
     "aliases": ["CodeIgniter"],
     "notes": "Hand-extension. PHP framework."},
    {"name": "CakePHP", "category": "framework",
     "patterns": [r"(?i)\bCakePHP\b"],
     "aliases": ["CakePHP"],
     "notes": "Hand-extension. PHP framework."},
    # ===== Vue ecosystem =====
    {"name": "Pinia", "category": "library",
     "patterns": [r"(?i)\bPinia\b"],
     "aliases": ["Pinia"],
     "notes": "Hand-extension. Vue 3 state management. Discovery: 0 mentions."},
    {"name": "Vuex", "category": "library",
     "patterns": [r"(?i)\bVuex\b"],
     "aliases": ["Vuex"],
     "notes": "Hand-extension. Vue 2 state management."},
    {"name": "Nuxt", "category": "framework",
     "patterns": [r"(?i)\bNuxt(?:\.?js)?\b"],
     "aliases": ["Nuxt", "Nuxt.js"],
     "notes": "Hand-extension. Vue meta-framework."},
    {"name": "Inertia", "category": "library",
     "patterns": [r"(?i)\bInertia(?:\.js)?\b"],
     "aliases": ["Inertia", "Inertia.js"],
     "notes": "Hand-extension. Laravel/Rails ↔ Vue/React bridge."},
    # ===== CMS =====
    {"name": "WordPress", "category": "framework",
     "patterns": [r"(?i)\bWord[Pp]ress\b"],
     "aliases": ["WordPress", "Wordpress"],
     "notes": "Hand-extension. Most-popular CMS. Discovery: 0 mentions; corpus "
              "under-samples small-shop CMS work."},
    {"name": "Drupal", "category": "framework",
     "patterns": [r"(?i)\bDrupal\b"],
     "aliases": ["Drupal"],
     "notes": "Hand-extension. CMS."},
    # ===== Modern alt-frameworks =====
    {"name": "Astro", "category": "framework",
     "patterns": [r"(?i)\bAstro\b(?!\w)"],
     "aliases": ["Astro"],
     "notes": "Hand-extension. Web framework. Pattern excludes 'Astrobiology' / "
              "'Astronomy' compound words via negative lookahead."},
    {"name": "Remix", "category": "framework",
     "patterns": [r"(?i)\bRemix\b"],
     "aliases": ["Remix"],
     "notes": "Hand-extension. React-based meta-framework."},
    {"name": "SvelteKit", "category": "framework",
     "patterns": [r"(?i)\bSvelteKit\b"],
     "aliases": ["SvelteKit"],
     "notes": "Hand-extension. Svelte's meta-framework. (Svelte itself surfaces "
              "in discovery if present.)"},
    {"name": "Solid", "category": "framework",
     "patterns": [r"(?i)\bSolidJS\b", r"(?i)\bSolid\.js\b"],
     "aliases": ["Solid", "SolidJS", "Solid.js"],
     "notes": "Hand-extension. Reactive UI library. Pattern is strict (SolidJS or "
              "Solid.js) to avoid matching 'solid' as adjective."},
    # ===== Frontend tooling =====
    {"name": "Tailwind", "category": "library",
     "patterns": [r"(?i)\bTailwind(?:\s*CSS)?\b"],
     "aliases": ["Tailwind", "Tailwind CSS"],
     "notes": "Hand-extension. CSS framework. Discovery: 0 mentions; corpus "
              "under-samples modern frontend tooling."},
    {"name": "Bootstrap", "category": "library",
     "patterns": [r"(?i)\bBootstrap\b"],
     "aliases": ["Bootstrap"],
     "notes": "Hand-extension. CSS framework. Discovery: 0 mentions."},
    {"name": "htmx", "category": "library",
     "patterns": [r"(?i)\bhtmx\b"],
     "aliases": ["htmx"],
     "notes": "Hand-extension. HTML-over-the-wire library."},
    {"name": "Alpine", "category": "library",
     "patterns": [r"(?i)\bAlpine(?:\.js)?\b"],
     "aliases": ["Alpine", "Alpine.js"],
     "notes": "Hand-extension. Lightweight JS framework. Pattern includes Alpine.js "
              "variant. Note: 'Alpine' alone may collide with Alpine Linux — context "
              "is usually clear, but if validation surfaces false positives, narrow "
              "to 'Alpine.js' only."},
    # ===== ML tooling (junior) =====
    {"name": "Streamlit", "category": "library",
     "patterns": [r"(?i)\bStreamlit\b"],
     "aliases": ["Streamlit"],
     "notes": "Hand-extension reinforcement. Discovery: 1 mention. Junior-leaning ML "
              "rapid-prototyping framework."},
    {"name": "Gradio", "category": "library",
     "patterns": [r"(?i)\bGradio\b"],
     "aliases": ["Gradio"],
     "notes": "Hand-extension. ML demo framework. Discovery: 0 mentions."},
    {"name": "Hugging Face", "category": "library",
     "patterns": [r"(?i)\bHugging\s*Face\b"],
     "aliases": ["Hugging Face", "HuggingFace"],
     "notes": "Hand-extension. ML model hub. Discovery: 0 mentions."},
    {"name": "transformers", "category": "library",
     "patterns": [r"(?i)\btransformers\s+library\b", r"(?i)\bHF\s+transformers\b"],
     "aliases": ["transformers"],
     "notes": "Hand-extension. The HuggingFace transformers library — STRICT "
              "pattern (require 'library' or 'HF' qualifier) to avoid matching "
              "Transformer model architecture (which is concept, not stack)."},

    # ===== Compliance frameworks (per 3c user decision — kept as compliance category) =====
    # Discovery surfaced 4 with count>=2 (NIST, CIS, OWASP Top, OWASP ASVS/MASVS) —
    # those come in via TERM_RECATEGORIZATIONS. The 5 below had count=1 in discovery
    # and would otherwise be dropped by MIN_COUNT; hand-extending them per user.
    {"name": "ISO 27001", "category": "compliance",
     "patterns": [r"(?i)\bISO\s*27001\b"],
     "aliases": ["ISO 27001"],
     "notes": "Hand-extension. ISO/IEC 27001 information-security management standard. "
              "Discovery extracted as bare 'ISO' (count=2) — that bare term is in "
              "EXCLUDE_NAMES; this entry replaces it with the full canonical name."},
    {"name": "SABSA", "category": "compliance",
     "patterns": [r"(?i)\bSABSA\b"],
     "aliases": ["SABSA"],
     "notes": "Hand-extension. SABSA (Sherwood Applied Business Security Architecture) "
              "— security architecture methodology. Discovery: 1 mention; promoted to "
              "compliance category per user decision."},
    {"name": "TOGAF", "category": "compliance",
     "patterns": [r"(?i)\bTOGAF\b"],
     "aliases": ["TOGAF"],
     "notes": "Hand-extension. The Open Group Architecture Framework — enterprise "
              "architecture methodology. Discovery: 1 mention."},
    {"name": "BSI IT-Grundschutz", "category": "compliance",
     "patterns": [r"(?i)\bBSI\s+IT[- ]?Grundschutz\b"],
     "aliases": ["BSI IT-Grundschutz"],
     "notes": "Hand-extension. German federal information-security baseline standard. "
              "Discovery: 1 mention; relevant for any cybersecurity role at German "
              "government / regulated sectors."},
    {"name": "GRC", "category": "compliance",
     "patterns": [r"(?i)\bGRC\b"],
     "aliases": ["GRC"],
     "notes": "Hand-extension. Governance, Risk, Compliance. Discovery: 1 mention "
              "in enterprise_software; re-categorized to compliance per user decision."},

    # ===== Increment 5a additions (Phase 4 validation findings) =====
    # Surfaced during the 100-case held-out validation as recurring terms the
    # discovery vocabulary missed. Each justified empirically.

    # ----- Office productivity (15% of validation labels were office-productivity) -----
    {"name": "SharePoint", "category": "enterprise_software",
     "patterns": [r"(?i)\bShare[Pp]oint\b", r"(?i)\bSharpoint\b"],
     "aliases": ["SharePoint", "Sharpoint"],
     "notes": "5a addition. Validation found 4 mentions across DE/FR contexts. "
              "Pattern includes typo 'Sharpoint' surfaced in validation."},
    {"name": "Outlook", "category": "enterprise_software",
     "patterns": [r"(?i)\bOutlook\b"],
     "aliases": ["Outlook"],
     "notes": "5a addition. Office-productivity term surfaced in validation."},
    {"name": "OneDrive", "category": "enterprise_software",
     "patterns": [r"(?i)\bOne[-\s]?Drive\b"],
     "aliases": ["OneDrive", "One Drive"],
     "notes": "5a addition. FR validation surfaced 'One Drive' with space."},
    {"name": "Microsoft Teams", "category": "enterprise_software",
     "patterns": [r"(?i)\b(?:Microsoft\s+)?Teams\b"],
     "aliases": ["Microsoft Teams", "Teams", "MS Teams"],
     "notes": "5a addition. The bare 'Teams' pattern is potentially over-greedy "
              "(matches 'sales teams' / 'engineering teams' in casual prose). "
              "Validation showed it appearing in office-productivity stack lists "
              "with reasonable specificity. Monitor for FP rate; if elevated, "
              "tighten to require Microsoft / MS prefix."},

    # ----- Compliance frameworks (cross-domain breadth confirmed by validation) -----
    {"name": "GDPR", "category": "compliance",
     "patterns": [r"(?i)\bGDPR\b", r"(?i)\bDSGVO\b"],
     "aliases": ["GDPR", "DSGVO"],
     "notes": "5a addition. EU privacy regulation. DSGVO is German shorthand "
              "(Datenschutz-Grundverordnung). Validation surfaced both forms."},
    {"name": "Solvency II", "category": "compliance",
     "patterns": [r"(?i)\bSolvency\s*II\b"],
     "aliases": ["Solvency II"],
     "notes": "5a addition. EU insurance regulatory framework. Surfaced in "
              "Allianz actuarial JD (validation Case S2/Allianz)."},
    {"name": "EN 9100", "category": "compliance",
     "patterns": [r"(?i)\bEN\s*9100\b", r"(?i)\bAS\s*9100\b"],
     "aliases": ["EN 9100", "AS 9100"],
     "notes": "5a addition. Aerospace QMS standard (EU = EN 9100, US = AS 9100). "
              "Surfaced in Airbus quality JD (validation Case S2/Airbus)."},
    {"name": "NEN 3140", "category": "compliance",
     "patterns": [r"(?i)\bNEN\s*3140\b"],
     "aliases": ["NEN 3140"],
     "notes": "5a addition. Dutch electrical safety standard. Surfaced in NL "
              "validation cases."},
    {"name": "VCA", "category": "compliance",
     "patterns": [r"(?i)\bVCA\b"],
     "aliases": ["VCA"],
     "notes": "5a addition. Dutch contractor safety certification (Veiligheid, "
              "Gezondheid en Milieu Checklist Aannemers). Surfaced in NL "
              "validation cases. Pattern is bare \\bVCA\\b — monitor for FPs "
              "from acronym collisions."},
    {"name": "OEA", "category": "compliance",
     "patterns": [r"(?i)\b(?:OEA|AEO)\b"],
     "aliases": ["OEA", "AEO"],
     "notes": "5a addition. EU customs Authorized Economic Operator status "
              "(German: Operatore Economico Autorizzato). Surfaced in DHL "
              "logistics JD (validation Case S2/DHL)."},
    {"name": "DGLV", "category": "compliance",
     "patterns": [r"(?i)\bDGLV\b"],
     "aliases": ["DGLV"],
     "notes": "5a addition. Dutch civil aviation regulation. Surfaced in NL "
              "aviation validation case."},
]


# --------------------------------------------------------------------------- #
#  Curation execution
# --------------------------------------------------------------------------- #

def _make_default_pattern(name: str) -> list[str]:
    """Auto-generate a simple `(?i)\\b<name>\\b` pattern from the canonical name.
    Escapes regex special chars in the name itself.
    """
    escaped = re.escape(name)
    return [rf"(?i)\b{escaped}\b"]


def _get_category(term: dict, source_cat: str) -> str:
    """Determine the final category for a term, applying recategorization rules."""
    lookup = term["lookup_key"]
    if lookup in TERM_RECATEGORIZATIONS:
        return TERM_RECATEGORIZATIONS[lookup]
    if source_cat in RECAT_CATEGORIES:
        return RECAT_CATEGORIES[source_cat]
    return source_cat


def _is_dropped(term: dict, source_cat: str) -> bool:
    """Should this term be excluded from TECH_TERMS?

    Order of checks matters: explicit per-term recategorization rules take
    precedence over category-level drops, so terms like ISO 27001 (in the
    dropped methodology_or_concept category) can still be rerouted to
    'compliance' via TERM_RECATEGORIZATIONS.
    """
    # Explicit term-level recategorization wins over category-level drop
    if term["lookup_key"] in TERM_RECATEGORIZATIONS:
        # Still respect MIN_COUNT and DROP_NAMES
        if term["lookup_key"] in DROP_NAMES:
            return True
        if term["count"] < MIN_COUNT:
            return True
        return False
    # Otherwise apply standard drops
    if source_cat in DROP_CATEGORIES:
        return True
    if term["lookup_key"] in DROP_NAMES:
        return True
    if term["count"] < MIN_COUNT:
        return True
    return False


def curate(agg: dict) -> tuple[list[dict], list[str]]:
    """Apply all curation rules. Returns (curated_term_dicts, dropped_for_excludes)."""

    # First pass: collect all candidates that survive filters, building canonical entries
    # If a term is in ALIAS_LOOKUP, attribute its count to the canonical name.
    canonical_terms: dict[str, dict] = {}  # canonical_name → entry dict
    dropped_lookup_keys: list[str] = []

    for source_cat, terms in agg["by_category"].items():
        for term in terms:
            lookup = term["lookup_key"]

            # Drop check
            if _is_dropped(term, source_cat):
                dropped_lookup_keys.append(lookup)
                continue

            # Determine canonical name (alias-merge)
            if lookup in ALIAS_LOOKUP:
                canonical_name = ALIAS_LOOKUP[lookup]
            else:
                canonical_name = term["name"]
            canonical_lookup = canonical_name.lower()

            # Determine final category
            final_cat = _get_category(term, source_cat)

            # Initialize or update canonical entry
            if canonical_lookup not in canonical_terms:
                canonical_terms[canonical_lookup] = {
                    "name": canonical_name,
                    "category": final_cat,
                    "count": 0,
                    "aliases_seen": set(),
                    "_lookup": canonical_lookup,
                }
            entry = canonical_terms[canonical_lookup]
            entry["count"] += term["count"]
            entry["aliases_seen"].add(term["name"])
            # If multiple source terms map to same canonical with different categories,
            # the EXPLICIT TERM_RECATEGORIZATIONS or first-seen wins.
            if canonical_lookup in TERM_RECATEGORIZATIONS:
                entry["category"] = TERM_RECATEGORIZATIONS[canonical_lookup]

    # Build final term list
    curated: list[dict] = []
    for lookup, entry in canonical_terms.items():
        # Patterns: special-case override, else auto-generated
        if lookup in SPECIAL_PATTERNS:
            patterns = SPECIAL_PATTERNS[lookup]
        else:
            patterns = _make_default_pattern(entry["name"])

        # Notes: special override or default
        if lookup in SPECIAL_NOTES:
            notes = SPECIAL_NOTES[lookup]
        else:
            notes = f"Discovery: {entry['count']} mentions."

        curated.append({
            "name": entry["name"],
            "category": entry["category"],
            "patterns": patterns,
            "aliases": sorted(entry["aliases_seen"]),
            "notes": notes,
            "_count": entry["count"],
        })

    # Add hand-extension entries (no count from discovery)
    for he in HAND_EXTENSION:
        # Skip if hand-extension term already exists in curated (e.g., Symfony from discovery)
        existing = next((c for c in curated if c["name"].lower() == he["name"].lower()), None)
        if existing:
            # Reinforce: keep discovery entry, append hand-extension note
            existing["notes"] = (
                he["notes"] + " " + existing["notes"]
            )
            continue
        # Else, add it fresh
        curated.append({
            "name": he["name"],
            "category": he["category"],
            "patterns": he["patterns"],
            "aliases": he["aliases"],
            "notes": he["notes"],
            "_count": 0,  # hand-extension; no discovery count
        })

    # Sort: by category (in priority order), then count descending, then name ascending
    CAT_ORDER = [
        "language", "framework", "library", "database", "cloud_platform",
        "cloud_service", "devops_tool", "data_tool", "enterprise_software",
        "operating_system", "compliance", "other",
    ]
    cat_index = {c: i for i, c in enumerate(CAT_ORDER)}
    curated.sort(key=lambda x: (cat_index.get(x["category"], 99), -x["_count"], x["name"].lower()))

    return curated, dropped_lookup_keys


def _format_term(entry: dict) -> str:
    """Format a single TECH_TERMS entry as Python code."""
    lines = ["    {"]
    lines.append(f'        "name": {entry["name"]!r},')
    lines.append(f'        "category": {entry["category"]!r},')
    # patterns
    if len(entry["patterns"]) == 1:
        lines.append(f'        "patterns": [{entry["patterns"][0]!r}],')
    else:
        lines.append(f'        "patterns": [')
        for p in entry["patterns"]:
            lines.append(f'            {p!r},')
        lines.append(f'        ],')
    # aliases
    if entry["aliases"]:
        if len(entry["aliases"]) == 1:
            lines.append(f'        "aliases": [{entry["aliases"][0]!r}],')
        else:
            aliases_repr = ", ".join(repr(a) for a in entry["aliases"])
            lines.append(f'        "aliases": [{aliases_repr}],')
    else:
        lines.append(f'        "aliases": [],')
    # notes
    if entry["notes"]:
        # Wrap long notes
        notes = entry["notes"]
        if len(notes) > 80:
            # Multi-line note
            words = notes.split()
            wrapped = []
            cur = []
            for w in words:
                if cur and len(" ".join(cur + [w])) > 70:
                    wrapped.append(" ".join(cur))
                    cur = [w]
                else:
                    cur.append(w)
            if cur:
                wrapped.append(" ".join(cur))
            lines.append(f'        "notes": (')
            for i, line in enumerate(wrapped):
                if i < len(wrapped) - 1:
                    lines.append(f'            {line + " "!r}')
                else:
                    lines.append(f'            {line!r}')
            lines.append(f'        ),')
        else:
            lines.append(f'        "notes": {notes!r},')
    lines.append("    },")
    return "\n".join(lines)


def _format_curated(curated: list[dict]) -> str:
    """Format the full TECH_TERMS list as Python code, grouped by category headers."""
    lines = ["TECH_TERMS: list[dict] = ["]
    current_cat = None
    for entry in curated:
        if entry["category"] != current_cat:
            current_cat = entry["category"]
            lines.append("")
            lines.append(f'    # ----- {current_cat} -----')
        lines.append(_format_term(entry))
    lines.append("]")
    return "\n".join(lines)


def _format_excludes(dropped_lookup_keys: list[str]) -> str:
    """Format EXCLUDE_NAMES set as Python code."""
    # Use the DROP_NAMES set (the curation rule), not the full dropped_lookup_keys
    # (which includes count<2 noise we don't need to explicitly exclude).
    # The EXCLUDE_NAMES set is for runtime defensive filtering: if a future
    # extraction or matcher run produces one of these names, it's dropped.
    excludes_sorted = sorted(DROP_NAMES)
    lines = ["EXCLUDE_NAMES: set[str] = {"]
    for name in excludes_sorted:
        lines.append(f'    {name!r},')
    lines.append("}")
    return "\n".join(lines)


def _print_summary(curated: list[dict], total_input: int, dropped: list[str]) -> None:
    by_cat = defaultdict(list)
    for c in curated:
        by_cat[c["category"]].append(c)
    print(f"\n=== Curation summary ===")
    print(f"Input terms (count>=2 from agg):    eligible after MIN_COUNT")
    print(f"Final TECH_TERMS entries:           {len(curated)}")
    print(f"Dropped (categories + names + count<{MIN_COUNT}): {len(dropped)}")
    print()
    print(f"=== Breakdown by category ===")
    CAT_ORDER = [
        "language", "framework", "library", "database", "cloud_platform",
        "cloud_service", "devops_tool", "data_tool", "enterprise_software",
        "operating_system", "compliance", "other",
    ]
    for cat in CAT_ORDER:
        if cat in by_cat:
            terms = by_cat[cat]
            print(f"  {cat:<26} {len(terms):>3} entries")
    other_cats = set(by_cat) - set(CAT_ORDER)
    for cat in other_cats:
        print(f"  {cat:<26} {len(by_cat[cat]):>3} entries  (UNRECOGNIZED)")
    print()
    print(f"=== EXCLUDE_NAMES set: {len(DROP_NAMES)} entries ===")


def main() -> None:
    if not AGG_JSON.exists():
        raise SystemExit(f"vocab aggregate not found: {AGG_JSON}")
    agg = json.loads(AGG_JSON.read_text())

    curated, dropped = curate(agg)

    output = []
    output.append("# Auto-generated by tech_vocabulary_curate.py — DO NOT EDIT BY HAND")
    output.append("# Re-generate by editing curation rules in tech_vocabulary_curate.py")
    output.append("# and running: python tech_vocabulary_curate.py")
    output.append("")
    output.append(_format_curated(curated))
    output.append("")
    output.append("")
    output.append(_format_excludes(dropped))
    output.append("")

    OUT_PY.parent.mkdir(parents=True, exist_ok=True)
    OUT_PY.write_text("\n".join(output))
    print(f"Wrote {OUT_PY.relative_to(ROOT)}")
    _print_summary(curated, len(agg["by_category"]), dropped)


if __name__ == "__main__":
    main()
