"""Phase 9 keyword extractor — apply_gate / sponsorship / relocation / ATS gate.

First layer of the two-layer hybrid extractor planned in issue #57. Reads the
rendered text of a single job description plus the listing's primary language
and apply URL, and returns the four Phase 9 axis values. Each axis is either
a sentinel string (`none_stated` / `sponsoring_stated` / etc.) when a
high-precision pattern fires, or `None` when no pattern fires — the caller
(the corpus extractor) decides whether to invoke the LLM fallback on the
None axes.

Pattern provenance: every regex below is derived from at least one verbatim
phrasing in `pipeline/data/phase9/sample_labelled_final.jsonl`, the 231-row
labelled set produced by issue #51. Speculation is excluded per
design-principles §13 (empirical, human-validated calibration). New patterns
are added during the calibration loop (issue #57 increment 6), driven by
disagreements the validator surfaces.

Architectural notes:
  - Negative-claim patterns (`unable to sponsor`) run BEFORE positive ones
    (`visa sponsorship`) so a JD reading "unable to provide visa sponsorship"
    lands `no_sponsorship_stated`, not `sponsoring_stated`. First-match-wins
    per axis.
  - Templates the recon labelled as `*_genuinely_ambiguous` (TravelPerk's
    "from anywhere in the world" for the apply_gate axis; the Isar Aerospace
    § 13 SÜG security-clearance template; the Bosch DE Pflichtpraktikum
    "ggf. Aufenthaltserlaubnis" hedge) intentionally have NO pattern here.
    Those records reach the LLM layer and the candidate sees the model's
    judgment.
  - `ats_gate_suspected` is pure URL parsing; the existing classify_url_host
    lives in phase9_sample.py and is imported here (single source of truth).

Run the smoke test from the project root (or pipeline/), with the pipeline
venv active:

    python3 pipeline/phase9_extract.py

The smoke test loads the 231-row labelled set, renders each per-job JSON,
runs extract() against it, and prints per-axis hit/miss/false-positive
counts plus any disagreements. No network, no LLM, no DB writes.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent.parent
PIPELINE_DIR = Path(__file__).parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LABELS_PATH = PIPELINE_DIR / "data" / "phase9" / "sample_labelled_final.jsonl"

# Import classify_url_host + render_with_paragraphs from the sampler module so
# we keep a single source of truth (the recon's multilingual subdomain token
# list + the rendering pipeline both live there).
sys.path.insert(0, str(PIPELINE_DIR))
from phase9_sample import classify_url_host, render_with_paragraphs  # noqa: E402

# ─── Axis sentinels ──────────────────────────────────────────────────────
APPLY_NONE = "none_stated"
APPLY_COUNTRY = "required_country_residency"
APPLY_EU = "required_eu_residency"
APPLY_ANY = "open_to_anywhere"

SPONS_NONE = "none_stated"
SPONS_YES = "sponsoring_stated"
SPONS_NO = "no_sponsorship_stated"

RELOC_NONE = "none_stated"
RELOC_YES = "provided"
RELOC_NO = "not_provided"

# ─── ATS gate ────────────────────────────────────────────────────────────
ATS_GATE_HOSTS = {"workday", "named_ats"}
ATS_GATE_REASON = (
    "Workday- or named-ATS-hosted apply form; standard work-authorization "
    "question at intake is near-universal on these platforms."
)

# ─── Empty / polluted disposition ────────────────────────────────────────
# Rendered-text-length floor below which we don't run patterns. Aligns with
# phase9_briefing §5 (empty_description uncertainty flag).
EMPTY_THRESHOLD_CHARS = 100
EMPTY_TAG = "empty_description"

# Phrasing snippet width on either side of a regex match. ±100 chars matches
# the labelled-set's 5–30-word snippet convention loosely.
SNIPPET_CONTEXT = 100


# ─── Pattern model ───────────────────────────────────────────────────────
@dataclass(frozen=True)
class Pattern:
    """One template-or-anchor pattern.

    `axis` + `value` set the primary axis if the regex hits. `secondary_axes`
    handles multi-axis-in-one-sentence cases (e.g. N26's "relocation package
    with visa support" drives both `sponsorship: sponsoring_stated` AND
    `relocation: provided`).

    `primary_lang` gates which JDs the pattern applies to. None = any
    language (used for tokens that are language-agnostic in our corpus
    like "Relocation-Package" which appears in EN-tagged bilingual DE JDs).
    """

    name: str
    regex: re.Pattern
    axis: str
    value: str
    primary_lang: Optional[str] = None
    secondary_axes: tuple[tuple[str, str], ...] = field(default_factory=tuple)


# ─── SPONSORSHIP: no_sponsorship_stated ──────────────────────────────────
# These patterns run FIRST in ALL_PATTERNS so negative claims override
# positive ones at the record level. Calibration source: Bosch UK template
# (recon §3.2, 4 phrasings across 2 records) + HelloFresh UK template
# (recon §3.3, 2 phrasings across 2 records).
SPONS_NO_PATTERNS: list[Pattern] = [
    Pattern(
        name="unable_to_sponsor",
        regex=re.compile(
            r"\bunable\s+to\s+sponsor(?:\s+the\s+employment)?", re.IGNORECASE
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        name="unable_to_provide_sponsorship",
        regex=re.compile(
            r"\bunable\s+to\s+provide\s+(?:visa\s+)?sponsorship", re.IGNORECASE
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        name="not_provided_with_skilled_worker_visa",
        regex=re.compile(
            r"\bwould\s+not\s+be\s+provided\s+with\s+a\s+(?:Skilled\s+Worker|work)\s+visa",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        name="cannot_sponsor",
        regex=re.compile(
            r"\b(?:cannot|can\s+not|can't)\s+sponsor\b", re.IGNORECASE
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        # Requires the sponsorship noun. The unqualified bare form
        # ("we don't provide ___") FPs on benefit-list negations like
        # "we don't provide possibilities to work remotely" (id 76195651
        # surfaced this during the increment-1 smoke test). The "we do not
        # sponsor" verb form isn't in the labelled set, so no pattern for it
        # (design-principles §13 — patterns land with evidence).
        name="do_not_offer_sponsorship",
        regex=re.compile(
            r"\bwe\s+(?:do\s+not|don't)\s+(?:offer|provide)\s+(?:visa\s+sponsorship|sponsorship)\b",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        name="must_have_right_to_work",
        regex=re.compile(
            r"\bmust\s+(?:already\s+)?have\s+(?:the\s+)?(?:legal\s+|valid\s+)?right\s+to\s+work\s+in\s+(?:the\s+)?(?:UK|U\.?K\.?|United\s+Kingdom|Germany|Ireland|France|Netherlands|Spain|Italy|EU|EEA)\b",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
    Pattern(
        name="independent_right_to_work",
        regex=re.compile(
            r"\bindependent\s+right\s+to\s+work\s+in\s+(?:the\s+)?(?:UK|U\.?K\.?|United\s+Kingdom)\b",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_NO,
        primary_lang="en",
    ),
]


# ─── SPONSORSHIP: sponsoring_stated ──────────────────────────────────────
# Calibration source: PepsiCo UK (recon §4.2, terse bullet) +
# N26 template (recon §3.5, 2-3 records, drives sponsorship + relocation).
SPONS_YES_PATTERNS: list[Pattern] = [
    # N26 template — same sentence triggers sponsorship + relocation.
    Pattern(
        name="n26_relocation_with_visa_support",
        regex=re.compile(
            r"\b(?:a\s+)?relocation\s+package\s+with\s+visa\s+support", re.IGNORECASE
        ),
        axis="sponsorship",
        value=SPONS_YES,
        primary_lang="en",
        secondary_axes=(("relocation", RELOC_YES),),
    ),
    # "Visa sponsorship." as a terse bullet (PepsiCo). Line-anchored to avoid
    # firing inside negative context like "we do not offer visa sponsorship".
    Pattern(
        name="visa_sponsorship_bullet",
        regex=re.compile(
            r"(?:^|\n)\s*(?:[•*\-]\s*)?Visa\s+sponsorship\s*[\.\n]", re.IGNORECASE
        ),
        axis="sponsorship",
        value=SPONS_YES,
        primary_lang="en",
    ),
    Pattern(
        name="visa_sponsorship_available",
        regex=re.compile(
            r"\bvisa\s+sponsorship\s+(?:is\s+)?(?:available|offered|provided|included)\b",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_YES,
        primary_lang="en",
    ),
    Pattern(
        name="we_offer_visa_sponsorship",
        regex=re.compile(
            r"\bwe\s+(?:offer|provide|support|sponsor)\s+(?:visa\s+sponsorship|visas|international\s+hires)",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_YES,
        primary_lang="en",
    ),
    # German Blue Card / Skilled Worker visa support — language-agnostic
    # since the bilingual EN/DE JDs use this phrasing in either language.
    Pattern(
        name="blue_card_support",
        regex=re.compile(
            r"\bBlue\s+Card\s+(?:support|sponsorship|assistance|application)",
            re.IGNORECASE,
        ),
        axis="sponsorship",
        value=SPONS_YES,
        primary_lang=None,
    ),
]


# ─── RELOCATION: provided ────────────────────────────────────────────────
# Calibration source: TravelPerk × 6, Raisin × 3, BASF Madrid × 2, N26 × 2,
# plus EN singletons (PepsiCo, Henkel, HelloFresh DE, Delivery Hero), DE
# (Zalando × 2, TravelPerk DE), ES (AUTO1 × 3). Per recon §3 + §4.3.
RELOC_YES_PATTERNS: list[Pattern] = [
    # TravelPerk template — fires RELOCATION ONLY (not apply_gate, which the
    # recon's cross-LLM disagreement landed as ambiguous).
    Pattern(
        name="relocation_anywhere_world",
        regex=re.compile(
            r"\brelocation\s+from\s+anywhere\s+in\s+the\s+world", re.IGNORECASE
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    # Raisin template
    Pattern(
        name="raisin_moving_from_another_country",
        regex=re.compile(
            r"\bmoving\s+from\s+another\s+country(?:\s+or\s+city)?", re.IGNORECASE
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    # Generic EN relocation-benefit phrases
    Pattern(
        name="relocation_package",
        regex=re.compile(r"\brelocation\s+package\b", re.IGNORECASE),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    Pattern(
        name="relocation_benefit",
        regex=re.compile(
            r"\brelocation\s+(?:assistance|support|allowance|aid|bonus|help)\b",
            re.IGNORECASE,
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    # Delivery Hero / HelloFresh DE city-specific support
    Pattern(
        name="city_relocation_support",
        regex=re.compile(
            r"\b(?:Berlin|Munich|Madrid|Paris|Amsterdam|London|Dublin|Lisbon)\s+relocation\s+(?:support|assistance|hub)",
            re.IGNORECASE,
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    Pattern(
        name="relocation_hub",
        regex=re.compile(r"\brelocation\s+hub\b", re.IGNORECASE),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="en",
    ),
    # DE — Zalando, TravelPerk DE bilingual hits. Language-agnostic because
    # the corpus has EN-tagged JDs with German benefit-section snippets and
    # DE-tagged JDs with English compound nouns ("Relocation-Package").
    Pattern(
        name="de_umzugshilfe",
        regex=re.compile(
            r"\bUmzugs(?:hilfe|pauschale|kostenzuschuss|unterst[üu]tzung|paket)\b",
            re.IGNORECASE,
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang=None,
    ),
    Pattern(
        name="de_relocation_compound",
        regex=re.compile(
            r"\bRelocation[\s\-](?:Package|Support|Paket|Hilfe)\b", re.IGNORECASE
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang=None,
    ),
    # ES — AUTO1 cluster (3 distinct phrasings, single JD, all labelled
    # relocation:provided per recon §4.3).
    Pattern(
        name="es_alojamiento_incluido",
        regex=re.compile(r"\bAlojamiento\s+incluido\b", re.IGNORECASE),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="es",
    ),
    Pattern(
        name="es_ayuda_traslado",
        regex=re.compile(
            r"\bayuda\s+(?:econ[óo]mica\s+)?(?:para\s+(?:el\s+)?)?(?:traslado|reubicaci[óo]n|mudanza)\b",
            re.IGNORECASE,
        ),
        axis="relocation",
        value=RELOC_YES,
        primary_lang="es",
    ),
]


# ─── APPLY_GATE: required_country_residency ──────────────────────────────
# Calibration source: Accenture UK (recon §4.1, EN), Kyndryl NL (NL passport
# = citizenship gate mapped to residency per rubric gap), Kion Group (CS
# Bydliště residence requirement).
APPLY_COUNTRY_PATTERNS: list[Pattern] = [
    # Accenture UK 5-year address-history requirement (narrow + verbatim).
    Pattern(
        name="continuous_address_history",
        regex=re.compile(
            r"\b\d+\s+years?\s+continuous\s+(?:UK\s+|U\.?K\.?\s+|United\s+Kingdom\s+|Germany\s+|German\s+)?address\s+history\b",
            re.IGNORECASE,
        ),
        axis="apply_gate",
        value=APPLY_COUNTRY,
        primary_lang="en",
    ),
    # Generic explicit residency requirement.
    Pattern(
        name="must_reside_in_country",
        regex=re.compile(
            r"\b(?:must|are\s+required\s+to)\s+(?:currently\s+)?(?:reside|be\s+based|live)\s+in\s+(?:the\s+)?(?:UK|U\.?K\.?|United\s+Kingdom|Germany|Ireland|France|Netherlands|Spain|Italy)\b",
            re.IGNORECASE,
        ),
        axis="apply_gate",
        value=APPLY_COUNTRY,
        primary_lang="en",
    ),
    Pattern(
        name="applicants_must_be_resident",
        regex=re.compile(
            r"\bapplicants?\s+must\s+(?:be\s+|currently\s+be\s+)?(?:UK|U\.?K\.?|German|Irish|French|Dutch|Spanish|Italian|EU|EEA)\s+residents?\b",
            re.IGNORECASE,
        ),
        axis="apply_gate",
        value=APPLY_COUNTRY,
        primary_lang="en",
    ),
    # NL — Kyndryl Defensie: Dutch passport requirement.
    Pattern(
        name="nl_nederlands_paspoort",
        regex=re.compile(r"\bNederlands\s+paspoort\b", re.IGNORECASE),
        axis="apply_gate",
        value=APPLY_COUNTRY,
        primary_lang="nl",
    ),
    # CS — Kion Group: "Bydliště [city]" (residence in [city]).
    Pattern(
        name="cs_bydliste",
        regex=re.compile(r"\bBydlišt[ěe]\s+[A-ZÀ-ſ]\w+", re.IGNORECASE),
        axis="apply_gate",
        value=APPLY_COUNTRY,
        primary_lang="cs",
    ),
]


# ─── APPLY_GATE: required_eu_residency ───────────────────────────────────
# Calibration source: Airbus VIE Germany (recon §4.1, EU-only program).
APPLY_EU_PATTERNS: list[Pattern] = [
    Pattern(
        name="eu_citizens_only",
        regex=re.compile(
            r"\bcitizens?\s+of\s+(?:the\s+)?European\s+Union\b", re.IGNORECASE
        ),
        axis="apply_gate",
        value=APPLY_EU,
        primary_lang="en",
    ),
    Pattern(
        name="must_be_eu_citizen",
        regex=re.compile(
            r"\b(?:must\s+be|are\s+required\s+to\s+be)\s+(?:an?\s+)?EU\s+(?:citizen|national)\b",
            re.IGNORECASE,
        ),
        axis="apply_gate",
        value=APPLY_EU,
        primary_lang="en",
    ),
]


# ─── APPLY_GATE: open_to_anywhere ────────────────────────────────────────
# Empty by design: the labelled set has zero clean open_to_anywhere positives.
# The TravelPerk "anywhere in the world" template was labelled
# `apply_gate: none_stated + apply_gate_genuinely_ambiguous` per the
# cross-LLM-merge heuristic (recon §3.1, §6.2). Such records go through to
# the LLM layer; no keyword pattern fires.
APPLY_ANYWHERE_PATTERNS: list[Pattern] = []


# Aggregate. Order matters: SPONS_NO before SPONS_YES so negative claims
# win at the record level. First-match-wins per axis within extract().
ALL_PATTERNS: list[Pattern] = (
    SPONS_NO_PATTERNS
    + SPONS_YES_PATTERNS
    + RELOC_YES_PATTERNS
    + APPLY_COUNTRY_PATTERNS
    + APPLY_EU_PATTERNS
    + APPLY_ANYWHERE_PATTERNS
)


def extract(text: Optional[str], primary_lang: Optional[str], url: Optional[str]) -> dict:
    """Run the Phase 9 keyword extractor against one record.

    Args:
        text: Rendered description text (plain text, paragraph-broken). Pass
            None or empty string for polluted / missing records.
        primary_lang: ISO 639-1 language code from Phase 1 (e.g. "en", "de").
            Used to gate language-specific patterns; None is treated as
            language-agnostic.
        url: The listing's apply URL. Used only for ats_gate_suspected; the
            three text axes ignore it.

    Returns a dict with the same shape as the labelled-set rows minus the
    labeller-meta fields (no `labeller_notes`, `labelling_method`, etc.):

        {
          "apply_gate":          str | None,    # None = no pattern fired
          "sponsorship":         str | None,
          "relocation":          str | None,
          "phrasings":           list[dict],    # one per match, with snippet
          "ats_gate_suspected":  bool,
          "ats_gate_reason":     str | None,
          "uncertainty_flags":   list[str],
        }

    A `None` axis value means "keyword layer did not commit; LLM should
    decide." A sentinel string (`none_stated`, `sponsoring_stated`, etc.)
    means the keyword layer is confident. The corpus extractor uses the
    presence of any `None` to decide whether to invoke the LLM.

    On empty / very short descriptions, all three text axes are set to
    `none_stated` directly + `empty_description` is added to
    `uncertainty_flags` (matches the labelled-set convention for the
    Bertelsmann-stub / Douglas-stub edge cases — see phase9_briefing §5).
    """
    out: dict = {
        "apply_gate": None,
        "sponsorship": None,
        "relocation": None,
        "phrasings": [],
        "ats_gate_suspected": False,
        "ats_gate_reason": None,
        "uncertainty_flags": [],
    }

    # ats_gate_suspected: pure URL parse, independent of description text.
    host_class = classify_url_host(url)
    if host_class in ATS_GATE_HOSTS:
        out["ats_gate_suspected"] = True
        out["ats_gate_reason"] = ATS_GATE_REASON

    # Empty / short text — set all three axes to none_stated + flag.
    if not text or len(text.strip()) < EMPTY_THRESHOLD_CHARS:
        out["uncertainty_flags"].append(EMPTY_TAG)
        out["apply_gate"] = APPLY_NONE
        out["sponsorship"] = SPONS_NONE
        out["relocation"] = RELOC_NONE
        return out

    # Run patterns. First-match-wins per axis. Multi-axis patterns
    # (e.g. N26) set their primary + secondary axes in one pass.
    for pat in ALL_PATTERNS:
        # Language gating: skip if pattern declares a primary_lang and the
        # JD's primary_lang differs. None = language-agnostic.
        if pat.primary_lang is not None and primary_lang is not None:
            if pat.primary_lang != primary_lang:
                continue

        m = pat.regex.search(text)
        if m is None:
            continue

        snippet = _extract_snippet(text, m.start(), m.end(), SNIPPET_CONTEXT)

        if out[pat.axis] is None:
            out[pat.axis] = pat.value
            out["phrasings"].append(
                {
                    "axis": pat.axis,
                    "value": pat.value,
                    "text": snippet,
                    "lang": primary_lang or "unknown",
                    "matched_pattern": pat.name,
                }
            )

        for sec_axis, sec_value in pat.secondary_axes:
            if out[sec_axis] is None:
                out[sec_axis] = sec_value
                out["phrasings"].append(
                    {
                        "axis": sec_axis,
                        "value": sec_value,
                        "text": snippet,
                        "lang": primary_lang or "unknown",
                        "matched_pattern": pat.name,
                    }
                )

    return out


def _extract_snippet(text: str, start: int, end: int, context: int) -> str:
    """Pull ±context chars around a match span. Strips leading/trailing WS."""
    a = max(0, start - context)
    b = min(len(text), end + context)
    return text[a:b].strip()


# ─── Smoke test ──────────────────────────────────────────────────────────

def _load_labelled_set() -> list[dict]:
    """Load all 231 rows from sample_labelled_final.jsonl."""
    rows = []
    with LABELS_PATH.open() as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def _load_perjob(jid: int) -> tuple[str, str]:
    """One read of per-job JSON; returns (rendered_text, apply_url).

    Empty strings for both if file missing or unparseable. Mirrors the same
    shape used by phase9_extract_corpus._render_perjob and phase9_bakeoff
    so the smoke test doesn't double-read each file.
    """
    fp = PERJOB_DIR / f"{jid}.json"
    if not fp.exists():
        return "", ""
    try:
        d = json.loads(fp.read_text())
    except Exception:
        return "", ""
    return render_with_paragraphs(d.get("description")), (d.get("url") or "")


def _smoke_main():
    """Run extract() over all 231 labelled rows; report agreement vs labels.

    Per-axis tallies:
      - TP : labelled non-`none_stated` AND extractor fired same value
      - FN : labelled non-`none_stated` AND extractor did NOT fire (left None)
      - FP : labelled `none_stated` AND extractor fired non-`none_stated`
      - TN : labelled `none_stated` AND extractor did NOT fire (left None)

    A high keyword-pass precision target means FP should be 0 across all
    axes. Recall (TP / (TP+FN)) is allowed to be low — the LLM layer's job
    is to recover the misses.
    """
    rows = _load_labelled_set()
    print(f"Loaded {len(rows)} labelled rows from {LABELS_PATH}")

    axes = ("apply_gate", "sponsorship", "relocation")
    tally = {ax: {"TP": 0, "FN": 0, "FP": 0, "TN": 0} for ax in axes}
    disagreements: list[dict] = []
    missing_perjob = 0

    for row in rows:
        jid = row["id"]
        text, url = _load_perjob(jid)
        if not text:
            missing_perjob += 1
        primary_lang = row.get("primary_lang") if "primary_lang" in row else None
        # Labelled set doesn't carry primary_lang; pull it from the
        # phrasings (most phrasings carry their own lang) or fall back to None.
        if primary_lang is None and row.get("phrasings"):
            primary_lang = row["phrasings"][0].get("lang")

        result = extract(text, primary_lang, url)

        for ax in axes:
            label_val = row.get(ax)
            extr_val = result.get(ax)
            label_positive = label_val and label_val != "none_stated"
            extr_positive = extr_val and extr_val != "none_stated"

            if label_positive and extr_positive and label_val == extr_val:
                tally[ax]["TP"] += 1
            elif label_positive and not extr_positive:
                tally[ax]["FN"] += 1
                disagreements.append(
                    {
                        "id": jid,
                        "axis": ax,
                        "label": label_val,
                        "extracted": extr_val,
                        "kind": "FN",
                    }
                )
            elif not label_positive and extr_positive:
                tally[ax]["FP"] += 1
                disagreements.append(
                    {
                        "id": jid,
                        "axis": ax,
                        "label": label_val,
                        "extracted": extr_val,
                        "kind": "FP",
                        "matched_pattern": next(
                            (
                                p["matched_pattern"]
                                for p in result["phrasings"]
                                if p["axis"] == ax
                            ),
                            None,
                        ),
                    }
                )
            elif label_positive and extr_positive and label_val != extr_val:
                # Both fired but disagree on the value (e.g. one labels
                # `required_country_residency` and extractor said
                # `required_eu_residency`). Count as FP (wrong value).
                tally[ax]["FP"] += 1
                disagreements.append(
                    {
                        "id": jid,
                        "axis": ax,
                        "label": label_val,
                        "extracted": extr_val,
                        "kind": "VALUE_MISMATCH",
                    }
                )
            else:
                tally[ax]["TN"] += 1

    print(f"\nPer-job JSONs missing on disk: {missing_perjob}")
    print("\n── Per-axis tally (TP / FN / FP / TN) ──")
    for ax in axes:
        t = tally[ax]
        total = sum(t.values())
        precision = (
            t["TP"] / (t["TP"] + t["FP"]) if (t["TP"] + t["FP"]) > 0 else None
        )
        recall = (
            t["TP"] / (t["TP"] + t["FN"]) if (t["TP"] + t["FN"]) > 0 else None
        )
        prec_s = f"{precision:.1%}" if precision is not None else "—"
        rec_s = f"{recall:.1%}" if recall is not None else "—"
        print(
            f"  {ax:<14} TP={t['TP']:>3}  FN={t['FN']:>3}  "
            f"FP={t['FP']:>3}  TN={t['TN']:>3}  total={total}  "
            f"precision={prec_s}  recall={rec_s}"
        )

    if disagreements:
        print(f"\n── Disagreements ({len(disagreements)}) ──")
        for d in disagreements:
            kind = d["kind"]
            extra = (
                f"  pattern={d.get('matched_pattern')}"
                if kind == "FP" and d.get("matched_pattern")
                else ""
            )
            print(
                f"  [{kind:>4}] id={d['id']:>8} axis={d['axis']:<14} "
                f"label={d['label']!s:<30} extracted={d['extracted']!s}{extra}"
            )

    # Exit nonzero on any FP (the precision-bar gate) so CI / smoke runs fail loudly.
    total_fp = sum(t["FP"] for t in tally.values())
    if total_fp > 0:
        print(f"\nFAIL: {total_fp} false positives across all axes.")
        sys.exit(1)
    print("\nPASS: zero false positives across all axes.")


if __name__ == "__main__":
    _smoke_main()
