"""Smoke test for pipeline/tech_vocabulary.py.

Verifies the marker / header / preceder regex tables behave as designed:
  - POSITIVE cases — phrase should match the indicated table for the given language
  - NEGATIVE cases — phrase should NOT match the indicated table (catches over-greedy regexes)
  - GO_PROXIMITY    — verifies the bare-Go ambiguity gate behaves correctly

This is NOT a calibration suite (those use hand-labelled corpora and live in
`docs/investigation/`); it's a regression check for refactors. Run after any
edit to tech_vocabulary.py:

    python tech_vocabulary_smoke.py

Exit code 0 if all pass, 1 if any fail. Failures print expected-vs-actual.

To add new cases: append to the appropriate list below. Self-explanatory format:
   ('phrase to test', 'lang', 'TABLE_NAME', match_expected_bool, 'why this case matters')
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import tech_vocabulary as v
import tech_extract  # for the #119 companion-reconciliation end-to-end cases

# (phrase, lang, table_name, should_match, comment)
CASES: list[tuple[str, str, str, bool, str]] = [
    # ============== POSITIVE CASES ==============

    # --- REQUIRED_MARKERS / EN ---
    ("5+ years of experience with Python", "en", "REQUIRED_MARKERS", True,
     "year-quantified experience phrase"),
    ("strong knowledge of Kubernetes", "en", "REQUIRED_MARKERS", True,
     "strong-knowledge phrase"),
    ("proficient in TypeScript", "en", "REQUIRED_MARKERS", True,
     "proficiency phrase"),
    ("expertise in cloud architecture", "en", "REQUIRED_MARKERS", True,
     "expertise phrase"),
    ("you must have hands-on experience", "en", "REQUIRED_MARKERS", True,
     "you-must possession"),
    ("demonstrated experience in agile teams", "en", "REQUIRED_MARKERS", True,
     "demonstrated-experience"),

    # --- NICE_TO_HAVE_MARKERS / EN ---
    ("Docker is a plus", "en", "NICE_TO_HAVE_MARKERS", True,
     "is-a-plus phrase"),
    ("exposure to GraphQL", "en", "NICE_TO_HAVE_MARKERS", True,
     "exposure-to phrase"),
    ("Familiarity with AWS would be beneficial", "en", "NICE_TO_HAVE_MARKERS", True,
     "familiarity-with phrase"),
    ("ideally you have Kubernetes experience", "en", "NICE_TO_HAVE_MARKERS", True,
     "ideally-prefix"),
    ("bonus points for Rust", "en", "NICE_TO_HAVE_MARKERS", True,
     "bonus-points phrase"),
    ("if you have Terraform experience", "en", "NICE_TO_HAVE_MARKERS", True,
     "if-you-have conditional"),

    # --- REQUIRED_HEADERS / EN ---
    ("Required:", "en", "REQUIRED_HEADERS", True, "Required: bare header"),
    ("Your profile:", "en", "REQUIRED_HEADERS", True, "Your profile header (DE-MNC convention in EN)"),
    ("What you'll bring:", "en", "REQUIRED_HEADERS", True, "What-you'll-bring header"),
    ("Must-have skills", "en", "REQUIRED_HEADERS", True, "Must-have header"),
    ("Minimum requirements", "en", "REQUIRED_HEADERS", True, "Minimum-requirements header"),

    # --- NICE_TO_HAVE_HEADERS / EN ---
    ("Nice to have:", "en", "NICE_TO_HAVE_HEADERS", True, "Nice-to-have header"),
    ("Bonus skills:", "en", "NICE_TO_HAVE_HEADERS", True, "Bonus-skills header"),
    ("Pluses", "en", "NICE_TO_HAVE_HEADERS", True, "Plural Pluses"),
    ("What sets you apart:", "en", "NICE_TO_HAVE_HEADERS", True, "What-sets-you-apart header"),

    # --- STACK_LIST_PRECEDERS / EN ---
    ("Tech stack:", "en", "STACK_LIST_PRECEDERS", True, "Tech-stack preceder"),
    ("We use:", "en", "STACK_LIST_PRECEDERS", True, "We-use preceder"),
    ("Our stack:", "en", "STACK_LIST_PRECEDERS", True, "Our-stack preceder"),
    ("Languages and tools:", "en", "STACK_LIST_PRECEDERS", True, "Languages-and-tools preceder"),

    # --- REQUIRED_MARKERS / DE ---
    ("fundierte Kenntnisse in Python", "de", "REQUIRED_MARKERS", True,
     "fundierte-Kenntnisse phrase"),
    ("Sie verfügen über mehrjährige Erfahrung", "de", "REQUIRED_MARKERS", True,
     "Sie-verfügen-über phrase"),
    ("Erfahrung mit Kubernetes ist erforderlich", "de", "REQUIRED_MARKERS", True,
     "ist-erforderlich phrase"),
    ("ausgeprägte Kenntnisse in DevOps", "de", "REQUIRED_MARKERS", True,
     "ausgeprägte-Kenntnisse phrase"),
    ("Sie beherrschen die Tools", "de", "REQUIRED_MARKERS", True,
     "Sie-beherrschen possession"),
    ("zwingend erforderlich", "de", "REQUIRED_MARKERS", True,
     "zwingend-erforderlich phrase"),

    # --- NICE_TO_HAVE_MARKERS / DE ---
    ("Docker wäre ein Plus", "de", "NICE_TO_HAVE_MARKERS", True,
     "wäre-ein-Plus phrase"),
    ("Idealerweise Erfahrung mit AWS", "de", "NICE_TO_HAVE_MARKERS", True,
     "idealerweise-prefix"),
    ("Wünschenswert sind Kenntnisse in Go", "de", "NICE_TO_HAVE_MARKERS", True,
     "wünschenswert-prefix"),
    ("Erfahrung mit Kafka von Vorteil", "de", "NICE_TO_HAVE_MARKERS", True,
     "von-Vorteil suffix"),
    ("erste Erfahrungen mit React", "de", "NICE_TO_HAVE_MARKERS", True,
     "erste-Erfahrungen entry-level"),

    # --- REQUIRED_HEADERS / DE ---
    ("Anforderungen:", "de", "REQUIRED_HEADERS", True, "Anforderungen header"),
    ("Ihr Profil:", "de", "REQUIRED_HEADERS", True, "Ihr-Profil header"),
    ("Sie bringen mit:", "de", "REQUIRED_HEADERS", True, "Sie-bringen-mit header"),
    ("Was Sie mitbringen:", "de", "REQUIRED_HEADERS", True, "Was-Sie-mitbringen header"),
    ("Voraussetzungen:", "de", "REQUIRED_HEADERS", True, "Voraussetzungen header"),

    # --- NICE_TO_HAVE_HEADERS / DE ---
    ("Wünschenswert:", "de", "NICE_TO_HAVE_HEADERS", True, "Wünschenswert header"),
    ("Was Sie auszeichnet:", "de", "NICE_TO_HAVE_HEADERS", True, "Was-Sie-auszeichnet header"),
    ("Pluspunkte:", "de", "NICE_TO_HAVE_HEADERS", True, "Pluspunkte header"),
    ("Von Vorteil:", "de", "NICE_TO_HAVE_HEADERS", True, "Von-Vorteil header"),

    # --- STACK_LIST_PRECEDERS / DE ---
    ("Tech-Stack:", "de", "STACK_LIST_PRECEDERS", True, "Tech-Stack preceder"),
    ("Wir arbeiten mit:", "de", "STACK_LIST_PRECEDERS", True, "Wir-arbeiten-mit preceder"),
    ("Unser Stack:", "de", "STACK_LIST_PRECEDERS", True, "Unser-Stack preceder"),
    ("Technologien:", "de", "STACK_LIST_PRECEDERS", True, "Technologien preceder"),

    # --- REQUIRED_MARKERS / FR ---
    ("Maîtrise de Python", "fr", "REQUIRED_MARKERS", True,
     "Maîtrise-de phrase"),
    ("Vous maîtrisez TypeScript", "fr", "REQUIRED_MARKERS", True,
     "Vous-maîtrisez phrase"),
    ("5 ans d'expérience en Python", "fr", "REQUIRED_MARKERS", True,
     "year-quantified expérience"),
    ("expertise en architecture cloud", "fr", "REQUIRED_MARKERS", True,
     "expertise-en phrase"),
    ("expérience confirmée sur AWS", "fr", "REQUIRED_MARKERS", True,
     "expérience-confirmée phrase"),

    # --- NICE_TO_HAVE_MARKERS / FR ---
    ("Docker est un plus", "fr", "NICE_TO_HAVE_MARKERS", True,
     "un-plus phrase"),
    ("Idéalement, expérience avec AWS", "fr", "NICE_TO_HAVE_MARKERS", True,
     "idéalement-prefix"),
    ("Connaissance de Go appréciée", "fr", "NICE_TO_HAVE_MARKERS", True,
     "appréciée suffix"),
    ("Kafka serait un atout", "fr", "NICE_TO_HAVE_MARKERS", True,
     "serait-un-atout phrase"),

    # --- REQUIRED_HEADERS / FR ---
    ("Profil recherché:", "fr", "REQUIRED_HEADERS", True, "Profil-recherché header"),
    ("Vos compétences:", "fr", "REQUIRED_HEADERS", True, "Vos-compétences header"),
    ("Indispensable:", "fr", "REQUIRED_HEADERS", True, "Indispensable header"),
    ("Vous avez:", "fr", "REQUIRED_HEADERS", True, "Vous-avez header"),

    # --- NICE_TO_HAVE_HEADERS / FR ---
    ("Atouts:", "fr", "NICE_TO_HAVE_HEADERS", True, "Atouts header"),
    ("Optionnel:", "fr", "NICE_TO_HAVE_HEADERS", True, "Optionnel header"),
    ("Idéalement:", "fr", "NICE_TO_HAVE_HEADERS", True, "Idéalement header"),

    # --- STACK_LIST_PRECEDERS / FR ---
    ("Stack technique:", "fr", "STACK_LIST_PRECEDERS", True, "Stack-technique preceder"),
    ("Notre stack:", "fr", "STACK_LIST_PRECEDERS", True, "Notre-stack preceder"),
    ("Nous utilisons:", "fr", "STACK_LIST_PRECEDERS", True, "Nous-utilisons preceder"),

    # ============== NEGATIVE CASES ==============
    # These verify the regexes are NOT over-greedy.
    # If any of these match, we have a false-positive risk.

    # Python alone — no marker; NEUTRAL phrase shouldn't trigger any modality
    ("Python", "en", "REQUIRED_MARKERS", False,
     "bare term — no modality signal in surrounding prose"),
    ("Python", "en", "NICE_TO_HAVE_MARKERS", False,
     "bare term — no modality signal in surrounding prose"),

    # 'Stack' as a casual word should NOT match STACK_LIST_PRECEDERS
    # (the regex requires colon/dash/em-dash for bare 'Stack')
    ("Stack Overflow is a website", "en", "STACK_LIST_PRECEDERS", False,
     "bare 'Stack' followed by content (not a colon) shouldn't match preceder"),
    ("a stack of papers", "en", "STACK_LIST_PRECEDERS", False,
     "casual 'stack' usage shouldn't match"),

    # 'about' shouldn't match REQUIRED_HEADERS even though 'About you' does
    ("about Python development", "en", "REQUIRED_HEADERS", False,
     "casual 'about' shouldn't match Profile-style 'About you' header"),

    # Casual 'plus' usage shouldn't always trigger nice-to-have
    # (the pattern is strict: `is/are/would be a plus`)
    ("Python plus Java", "en", "NICE_TO_HAVE_MARKERS", False,
     "casual 'plus' as connector shouldn't match `is a plus` pattern"),

    # 'Sie haben' alone (without strong qualifier) should NOT match REQUIRED_MARKERS
    # (the pattern requires fundierte/tiefe/sehr gute/etc. qualifier)
    ("Sie haben Hunger", "de", "REQUIRED_MARKERS", False,
     "bare Sie-haben shouldn't match (requires strong-knowledge qualifier)"),

    # 'go to the office' shouldn't match GO_PROXIMITY tokens
    # (handled in Go-proximity test below, but check that no Go-related
    # marker triggers either)
    ("we go to the office daily", "en", "REQUIRED_MARKERS", False,
     "casual 'go' verb usage shouldn't match"),
]


def _matches_any(text: str, patterns: list[str]) -> str | None:
    for p in patterns:
        if re.search(p, text):
            return p
    return None


def _run_marker_cases() -> tuple[int, int, list[tuple]]:
    passed = 0
    failed = 0
    failures: list[tuple] = []
    for phrase, lang, table_name, expected, comment in CASES:
        table = getattr(v, table_name)
        patterns = table.get(lang, [])
        matched = _matches_any(phrase, patterns)
        actual_match = matched is not None
        ok = actual_match == expected
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append((phrase, lang, table_name, expected, actual_match, matched, comment))
    return passed, failed, failures


def _run_go_proximity_cases() -> tuple[int, int, list[tuple]]:
    """Verify GO_PROXIMITY_TOKENS works as designed.

    Bare 'Go' validates as language ONLY if a stack token is within ±50 chars.
    Cases:
      - 'Go and Python in our stack'           → Go validated (Python within 50 chars)
      - 'go to the office'                     → Go NOT validated (no token nearby)
      - 'Go (1+ years), Kubernetes (advanced)' → Go validated (Kubernetes within 50 chars)
    """
    cases: list[tuple[str, bool, str]] = [
        ("Go and Python in our stack",     True,  "Go + Python in same line"),
        ("go to the office",               False, "casual go-verb, no stack tokens nearby"),
        ("Go (1+ years), Kubernetes",      True,  "Go + Kubernetes within window"),
        ("Go for a walk",                  False, "casual Go in idiom, no stack tokens"),
        ("Use Java, Go, and Rust",         True,  "Go in stack list with Java + Rust"),
        ("Don't go in there",              False, "lowercase verb usage"),
    ]

    passed = 0
    failed = 0
    failures: list[tuple] = []
    for text, expected_validates, comment in cases:
        # Find each \bGo\b match position; check ±50 chars for any stack token
        matches = list(re.finditer(r"\bGo\b", text))
        validated = False
        for m in matches:
            start, end = m.start(), m.end()
            window = text[max(0, start - 50):end + 50]
            for token in v.GO_PROXIMITY_TOKENS:
                if re.search(rf"\b{re.escape(token)}\b", window):
                    validated = True
                    break
            if validated:
                break
        ok = validated == expected_validates
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append((text, expected_validates, validated, comment))
    return passed, failed, failures


def _run_short_name_proximity_cases() -> tuple[int, int, list[tuple]]:
    """Verify C / R / Combine bare-pattern proximity guards (Phase 4d).

    Each term's bare \\b<NAME>\\b match must be validated against its
    own proximity-token set within ±50 chars; bare matches without a
    nearby stack token are dropped.
    """
    # (term_name, text, expected_validates, comment)
    cases: list[tuple[str, str, bool, str]] = [
        # --- C (case-insensitive bare 'C') ---
        ("C", "Python, C, Java in our stack",        True,  "C in language stack list with Python+Java"),
        ("C", "embedded C firmware experience",      True,  "C with 'embedded' + 'firmware' nearby"),
        ("C", "Linux kernel drivers in C",           True,  "C with Linux+kernel context"),
        ("C", "Section C of the contract",           False, "Section C — legal-doc enumeration"),
        ("C", "Class C driver license required",     False, "Class C — driving license, no stack context"),
        ("C", "see Annex C for details",             False, "Annex C — document reference"),

        # --- R (case-insensitive bare 'R') ---
        ("R", "R and Python for analytics",          True,  "R + Python + analytics"),
        ("R", "statistical modeling in R",           True,  "R + statistical + modeling"),
        ("R", "R, SQL, Tableau experience",          True,  "R in data stack list"),
        ("R", "R&D department at our HQ",            False, "R&D — initialism, no stats context"),
        ("R", "Annex R to the agreement",            False, "Annex R — doc reference"),
        ("R", "rated R for restricted",              False, "rating letter, no stats context"),

        # --- Combine (case-insensitive bare 'Combine') ---
        ("Combine", "Swift Combine for reactive flows",     True,  "Combine + Swift"),
        ("Combine", "iOS development with Combine and SwiftUI", True, "Combine + iOS + SwiftUI"),
        ("Combine", "Xcode, Combine, MVVM patterns",        True,  "Combine in Apple stack list"),
        ("Combine", "we combine multiple data sources",     False, "verb 'combine' in prose"),
        ("Combine", "Combine your skills with our team",    False, "imperative verb"),
        ("Combine", "RxJava and reactive streams",          False, "non-Apple reactive context — should not validate Combine"),
    ]

    passed = 0
    failed = 0
    failures: list[tuple] = []
    for term_name, text, expected_validates, comment in cases:
        token_set = v.PROXIMITY_REQUIRED_BARE.get(term_name, set())
        # Match the bare term using same pattern shape the matcher uses
        bare_pattern = rf"(?i)\b{re.escape(term_name)}\b"
        validated = False
        for m in re.finditer(bare_pattern, text):
            start, end = m.start(), m.end()
            window = text[max(0, start - 50):end + 50]
            for token in token_set:
                if re.search(rf"\b{re.escape(token)}\b", window):
                    validated = True
                    break
            if validated:
                break
        ok = validated == expected_validates
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append((term_name, text, expected_validates, validated, comment))
    return passed, failed, failures


def _run_suffix_tightened_cases() -> tuple[int, int, list[tuple]]:
    """Verify Next / Express / Three patterns require .js or JS suffix (Phase 4d).

    Bare 'Next' / 'Express' / 'Three' patterns were dropped to eliminate
    corpus-scale FPs. The term should match ONLY when '.js' or 'JS' suffix
    is present.
    """
    # (term_name, text, expected_match, comment)
    cases: list[tuple[str, str, bool, str]] = [
        # --- Next.js ---
        ("Next.js", "Next.js for the frontend",   True,  "Next.js framework"),
        ("Next.js", "we use NextJS in production", True,  "NextJS form"),
        ("Next.js", "next year we plan to ship",  False, "'next' adjective"),
        ("Next.js", "next steps for onboarding",  False, "'next' adjective"),
        ("Next.js", "what's next?",               False, "bare 'next' in prose"),

        # --- Express.js ---
        ("Express.js", "Node.js with Express.js",        True,  "Express.js"),
        ("Express.js", "ExpressJS REST API",             True,  "ExpressJS form"),
        ("Express.js", "express delivery available",     False, "adjective 'express'"),
        ("Express.js", "we express our gratitude",       False, "verb 'express'"),
        ("Express.js", "American Express card",          False, "Brand 'Express'"),

        # --- Three.js ---
        ("Three.js", "Three.js for 3D scenes",  True,  "Three.js"),
        ("Three.js", "ThreeJS WebGL renderer",  True,  "ThreeJS form"),
        ("Three.js", "three days a week",       False, "number word"),
        ("Three.js", "Three months experience", False, "number word capitalized"),
        ("Three.js", "third or fourth",         False, "different ordinal — should not match"),
    ]

    # Compile each term's pattern once
    pattern_for: dict[str, re.Pattern] = {}
    for term_name in ("Next.js", "Express.js", "Three.js"):
        entry = next((t for t in v.TECH_TERMS if t["name"] == term_name), None)
        if entry is None:
            continue
        pattern_for[term_name] = re.compile(entry["patterns"][0])

    passed = 0
    failed = 0
    failures: list[tuple] = []
    for term_name, text, expected_match, comment in cases:
        pat = pattern_for.get(term_name)
        if pat is None:
            failed += 1
            failures.append((term_name, text, expected_match, False, f"term {term_name} missing from TECH_TERMS"))
            continue
        actual_match = pat.search(text) is not None
        ok = actual_match == expected_match
        if ok:
            passed += 1
        else:
            failed += 1
            failures.append((term_name, text, expected_match, actual_match, comment))
    return passed, failed, failures


def _extracted_names(result: dict) -> set[str]:
    names: set[str] = set()
    for bucket in ("required", "nice_to_have", "mentioned"):
        for entry in result.get(bucket, []):
            names.add(entry["name"])
    return names


def _run_common_word_guard_cases() -> tuple[int, int, list[tuple]]:
    """Verify the #119 common-word guards end-to-end via extract() (both mechanisms).

    Covers the 6 whole-listing terms (React/Spring/iOS/Compose/Chef/Tempo — companion
    anywhere / title-bypass / explicit-form) AND the 3 ±50-proximity terms
    (Harness/Glue/Vault — a companion must sit within ~50 chars of the term, else the
    verb/metaphor is dropped even when a companion exists elsewhere in the JD).

    Each case: (term, text, title, expected_present, comment).
    """
    cases: list[tuple[str, str, str, bool, str]] = [
        # React
        ("React", "We need a React developer fluent in Redux and TypeScript", "Frontend Engineer", True, "companion Redux/TypeScript"),
        ("React", "You will react to customer issues and resolve them quickly", "Customer Service Officer", False, "verb, no companion, not in title"),
        ("React", "Lead engineer owning our React platform end to end", "React Developer", True, "title-bypass (React in title)"),
        ("React", "We build everything with React.js in this team", "Engineer", True, "explicit React.js bypass"),
        # Spring (title_bypass OFF)
        ("Spring", "Backend role building services in Java and Spring Boot", "Backend Engineer", True, "companion Java/Spring Boot"),
        ("Spring", "You are always supported with Spring Health, our wellbeing partner", "Customer Care Agent", False, "Spring Health benefit, no companion"),
        ("Spring", "Join our Spring 2026 graduate programme this season", "Spring Intern", False, "season; title-bypass OFF -> 'Spring' in title does not rescue"),
        # iOS
        ("iOS", "Build delightful iOS apps with Swift and SwiftUI", "Mobile Engineer", True, "companion Swift/SwiftUI"),
        ("iOS", "Manage FlySmart on iOS and other digital projects", "AWS Cloud Specialist", False, "platform mention, no Apple-dev companion, not in title"),
        ("iOS", "We are looking for a talented iOS Engineer to own product features", "iOS Engineer", True, "title-bypass (iOS in body + title, no companion)"),
        # Chef (title_bypass OFF)
        ("Chef", "Infrastructure as code managed with Chef and Ansible", "DevOps Engineer", True, "companion Ansible"),
        ("Chef", "As Chef you lead the kitchen brigade and design the menu", "Chef de Cuisine", False, "cook; title-bypass OFF -> 'Chef' in title does not rescue"),
        # Harness
        ("Harness", "Build CD pipelines with Harness and Jenkins", "Platform Engineer", True, "companion Jenkins"),
        ("Harness", "Design the wiring harness for the aircraft avionics", "Electrical Engineer", False, "wire harness, no CI/CD companion"),
        # Tempo
        ("Tempo", "Observability stack with Grafana Tempo and Loki", "Site Reliability Engineer", True, "companion Grafana/Loki"),
        ("Tempo", "Offriamo un contratto a tempo indeterminato, full time", "Operatore di Sportello", False, "Italian 'tempo'=contract, no companion"),
        # Glue
        ("Glue", "Build ETL jobs with AWS Glue, S3 and Redshift", "Data Engineer", True, "companion AWS/S3/Redshift"),
        ("Glue", "You are the glue that holds the teams together", "Program Manager", False, "metaphor, no companion"),
        # Vault
        ("Vault", "Secrets management with Vault and Terraform", "DevOps Engineer", True, "companion Terraform"),
        ("Vault", "Oversee physical security of the bank vault and branch", "Security Officer", False, "bank vault, no companion"),
        # Compose
        ("Compose", "Local development orchestrated with Docker Compose", "Backend Engineer", True, "companion Docker"),
        ("Compose", "Compose engaging marketing emails and newsletters", "Marketing Manager", False, "verb 'compose', no companion"),
        # Harness/Glue/Vault ±50 mechanism: companion present but FAR (>50 chars) from the
        # term → DROP (whole-listing would wrongly keep these; ±50 correctly drops them)
        ("Harness", "We harness the full power of our cloud platform to deliver value to millions, running it all on Kubernetes.", "Engineering Manager", False, "verb 'harness' >50 chars from Kubernetes -> drop"),
        ("Glue", "The team is the glue that binds everyone together here, and totally separately we run big data jobs on Amazon Web Services.", "Manager", False, "metaphor 'glue' >50 chars from AWS -> drop"),
        ("Vault", "Our culture is a vault of shared knowledge and trust, while our infrastructure is fully managed with Terraform.", "Manager", False, "metaphor 'vault' >50 chars from Terraform -> drop"),
    ]
    passed = failed = 0
    failures: list[tuple] = []
    for term, text, title, expected, comment in cases:
        actual = term in _extracted_names(tech_extract.extract(text, "en", title))
        if actual == expected:
            passed += 1
        else:
            failed += 1
            failures.append((term, text, title, expected, actual, comment))
    return passed, failed, failures


def main() -> int:
    print("=" * 80)
    print(f"tech_vocabulary.py smoke test — {len(CASES)} marker cases + 6 Go-proximity cases + 18 short-name proximity cases + 15 suffix-tightened cases + 25 common-word guard cases")
    print("=" * 80)

    m_pass, m_fail, m_failures = _run_marker_cases()
    print(f"\nMarker / header / preceder cases: {m_pass}/{m_pass + m_fail} passed")
    if m_failures:
        print("\nFAILURES:")
        for phrase, lang, table, expected, actual, matched_pat, comment in m_failures:
            exp_word = "MATCH" if expected else "NO MATCH"
            act_word = "MATCH" if actual else "NO MATCH"
            print(f"  [{lang}/{table}] {phrase!r}")
            print(f"      expected: {exp_word}, got: {act_word}  ({comment})")
            if matched_pat:
                print(f"      matched pattern: {matched_pat!r}")

    g_pass, g_fail, g_failures = _run_go_proximity_cases()
    print(f"\nGo-proximity cases: {g_pass}/{g_pass + g_fail} passed")
    if g_failures:
        print("\nFAILURES:")
        for text, expected, actual, comment in g_failures:
            exp_word = "VALIDATE" if expected else "REJECT"
            act_word = "VALIDATED" if actual else "REJECTED"
            print(f"  text: {text!r}")
            print(f"      expected: {exp_word}, got: {act_word}  ({comment})")

    sp_pass, sp_fail, sp_failures = _run_short_name_proximity_cases()
    print(f"\nShort-name proximity cases (C/R/Combine): {sp_pass}/{sp_pass + sp_fail} passed")
    if sp_failures:
        print("\nFAILURES:")
        for term_name, text, expected, actual, comment in sp_failures:
            exp_word = "VALIDATE" if expected else "REJECT"
            act_word = "VALIDATED" if actual else "REJECTED"
            print(f"  [{term_name}] text: {text!r}")
            print(f"      expected: {exp_word}, got: {act_word}  ({comment})")

    st_pass, st_fail, st_failures = _run_suffix_tightened_cases()
    print(f"\nSuffix-tightened cases (Next/Express/Three): {st_pass}/{st_pass + st_fail} passed")
    if st_failures:
        print("\nFAILURES:")
        for term_name, text, expected, actual, comment in st_failures:
            exp_word = "MATCH" if expected else "NO MATCH"
            act_word = "MATCH" if actual else "NO MATCH"
            print(f"  [{term_name}] text: {text!r}")
            print(f"      expected: {exp_word}, got: {act_word}  ({comment})")

    cr_pass, cr_fail, cr_failures = _run_common_word_guard_cases()
    print(f"\nCommon-word guard cases (6 whole-listing + 3 ±50 proximity): {cr_pass}/{cr_pass + cr_fail} passed")
    if cr_failures:
        print("\nFAILURES:")
        for term_name, text, title, expected, actual, comment in cr_failures:
            exp_word = "PRESENT" if expected else "DROPPED"
            act_word = "PRESENT" if actual else "DROPPED"
            print(f"  [{term_name}] text: {text!r}  title: {title!r}")
            print(f"      expected: {exp_word}, got: {act_word}  ({comment})")

    total_pass = m_pass + g_pass + sp_pass + st_pass + cr_pass
    total = total_pass + m_fail + g_fail + sp_fail + st_fail + cr_fail
    print()
    print("=" * 80)
    total_fail = m_fail + g_fail + sp_fail + st_fail + cr_fail
    if total_fail == 0:
        print(f"ALL {total} CASES PASSED.")
        return 0
    else:
        print(f"FAILED: {total_fail}/{total} cases failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
