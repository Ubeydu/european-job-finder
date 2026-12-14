"""Phase 9 LLM fallback layer — Ollama Cloud client for the residue.

Second layer of the two-layer hybrid extractor planned in issue #57. The
keyword pass (pipeline/phase9_extract.py) handles records that match one of
the known templates; this module handles the records it doesn't — phrasings
not in our catalogue, narrative paragraphs, novel languages.

This file is the CLIENT only — it knows how to call Ollama Cloud and parse
the response. The MODEL choice is deferred to issue #57 increment 3 (the
bake-off), so this module takes `model` as a constructor argument and has
no hardcoded default. The corpus extractor (increment 4) will pass the
winning model name in.

Architecture / failure-mode contract:

  - **OLLAMA_API_KEY missing or invalid**: fail fast at startup, BEFORE any
    record is processed. Print a clear setup message and exit non-zero. Do
    not begin a run we can't finish.

  - **Per-record transient failure** (rate limit / network blip / read
    timeout / 5xx): up to BACKOFF_RETRIES exponential-backoff retries
    (2s → 4s → 8s). If all retries fail, classify() returns None.

  - **None means "defer this record"** — the corpus extractor does NOT
    write a row for that ID. The resume-by-id mechanism on the next
    invocation will see this ID is missing from the output JSONL and try
    again. NULL in the database is "we haven't reached this one yet";
    writing "none_stated" on a failure would be a positive claim and
    violate design-principles §3 (surface uncertainty honestly).

  - **Per-record permanent failure** (401/403 auth, 404 model-not-found,
    invalid JSON output, out-of-vocab axis value): raise / log loudly.
    These are not transient — silently retrying them wastes quota and hides
    a configuration bug.

Setup the user has to do once before this module is callable:

  1. Install the ollama Python library:
         source pipeline/venv/bin/activate
         pip install ollama
     (Already added to pipeline/requirements.txt by this increment.)

  2. Create an Ollama Cloud account:
         Visit https://ollama.com → sign up → settings → API keys → create

  3. Export the key in the shell that runs the script:
         export OLLAMA_API_KEY="sk-..."

  4. Verify by running the smoke test:
         python3 pipeline/phase9_extract_llm.py --model qwen3.5:35b

     Expected: a single API call on the Bosch UK Skilled-Worker record
     (id 71372335), the parsed JSON pretty-printed to stdout, and the
     line "PASS: classify() returned expected sponsorship=no_sponsorship_stated".

Per-call quota cost on free tier: one call ≈ a few seconds of GPU time.
The smoke test makes ONE call. Increment 3 (bake-off) makes 30-50 calls.
Increment 4 (full corpus) makes ~5-8k calls and may span multiple sessions
if quotas chunk it.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# ─── Hard dependency ─────────────────────────────────────────────────────
try:
    import ollama
except ImportError:
    sys.stderr.write(
        "ERROR: the `ollama` Python library is not installed.\n"
        "Activate the pipeline venv and install:\n"
        "    source pipeline/venv/bin/activate\n"
        "    pip install ollama\n"
        "(Already listed in pipeline/requirements.txt as of issue #57 increment 2.)\n"
    )
    sys.exit(1)

# ─── Local imports — reuse the keyword module's constants + helpers ─────
ROOT = Path(__file__).parent.parent
PIPELINE_DIR = Path(__file__).parent
PERJOB_DIR = ROOT / "research" / "filtered_crawl" / "per_job"
LABELS_PATH = PIPELINE_DIR / "data" / "phase9" / "sample_labelled_final.jsonl"

sys.path.insert(0, str(PIPELINE_DIR))
from phase9_extract import (  # noqa: E402
    APPLY_NONE, APPLY_COUNTRY, APPLY_EU, APPLY_ANY,
    SPONS_NONE, SPONS_YES, SPONS_NO,
    RELOC_NONE, RELOC_YES, RELOC_NO,
    ATS_GATE_HOSTS, ATS_GATE_REASON,
    EMPTY_THRESHOLD_CHARS, EMPTY_TAG,
)
from phase9_sample import classify_url_host, render_with_paragraphs  # noqa: E402

# ─── Closed value-space sets for output validation ──────────────────────
APPLY_VALUES = {APPLY_NONE, APPLY_COUNTRY, APPLY_EU, APPLY_ANY}
SPONS_VALUES = {SPONS_NONE, SPONS_YES, SPONS_NO}
RELOC_VALUES = {RELOC_NONE, RELOC_YES, RELOC_NO}

# ─── Markdown-fence stripper (for Gemma-style wrapped JSON output) ──────
import re as _re  # noqa: E402  (kept local-named so module re isn't shadowed)
_MARKDOWN_FENCE_RE = _re.compile(
    r"^\s*```(?:json|JSON|javascript|js)?\s*\n?(.*?)\n?```\s*$",
    _re.DOTALL,
)


def _strip_markdown_fences(content: str) -> str:
    """Return `content` with optional surrounding ```...``` fences removed.

    Matches both ```json\\n...\\n``` and bare ```...``` variants, plus
    case variants like ```JSON. Leaves bare JSON untouched, so callers can
    pipe model output through this unconditionally.
    """
    if not content:
        return content
    m = _MARKDOWN_FENCE_RE.match(content)
    if m:
        return m.group(1)
    return content


def _repair_trailing_bracket(content: str) -> str:
    """Fix a known gpt-oss:120b JSON-emission bug.

    Pattern: on certain German job descriptions (notably the Bosch DE
    Pflichtpraktikum template), the model occasionally emits an extra
    closing `]` before the final `}` — e.g. `...}]]}` instead of `...}]}`.
    Only the trailing-bracket count is wrong; the rest of the JSON parses
    cleanly once the stray bracket is dropped.

    Discovered during the issue #57 corpus run: 10 of ~15,300 LLM calls
    (0.07%) hit this. All 10 were the same template. Saves those records
    from the deferred-retry pile in one parser-side pass.

    Strategy: if content ends with `]]}` (with optional trailing whitespace)
    AND otherwise looks like our expected JSON shape (starts with `{`),
    drop one closing `]`. Conservative — only triggers on the exact
    observed bug shape.
    """
    if not content:
        return content
    stripped_tail = content.rstrip()
    if stripped_tail.endswith("]]}") and stripped_tail.lstrip().startswith("{"):
        # Drop exactly one of the trailing `]`.
        trailing_ws = content[len(stripped_tail):]
        return stripped_tail[:-3] + "]}" + trailing_ws
    return content

# ─── Backoff config ─────────────────────────────────────────────────────
BACKOFF_RETRIES = 3            # max retries on transient failure
BACKOFF_BASE_S = 2.0           # first retry waits BASE; next waits BASE*2; etc.
BACKOFF_MAX_S = 30.0           # cap any single sleep to this much
BACKOFF_JITTER_FRAC = 0.25     # ±25% random jitter to spread retries

# ─── Ollama Cloud config ────────────────────────────────────────────────
DEFAULT_HOST = "https://ollama.com"
DEFAULT_TEMPERATURE = 0.0      # deterministic for reproducibility
DEFAULT_NUM_CTX = 16384        # JD text + prompt; descriptions can be ~30k chars
DEFAULT_TIMEOUT_S = 120        # generous; some cloud models are slow on first call


# ─── Prompt — system message ────────────────────────────────────────────
# Eight compressed worked examples drawn from phase9_briefing.md §7. Each
# example shows a load-bearing JD excerpt + the labelled JSON output. The
# rubric value definitions are condensed from §4. Total prompt ≈ 3-4k tokens
# so there's room for descriptions up to ~10k chars before context limits
# bite (default num_ctx=16384).
SYSTEM_PROMPT = """You extract four structured fields from a job description (JD). The JD may be in any European language (English, German, French, Spanish, Dutch, Czech, Italian, Polish, etc.). Return JSON only — no commentary, no markdown fences.

THE FOUR FIELDS:

1. apply_gate — does the JD restrict who can submit an application based on the candidate's physical location AT THE TIME OF APPLICATION? Pick EXACTLY ONE:
   - "none_stated" (default; the JD says nothing about applicant location at apply-time)
   - "required_country_residency" (JD explicitly requires applicant to currently reside in a specific country, e.g. "must currently be living in Germany", "5 years continuous UK address history")
   - "required_eu_residency" (JD explicitly requires applicant to be an EU/EEA citizen or resident, e.g. "open only to EU citizens")
   - "open_to_anywhere" (JD explicitly welcomes applications from anywhere in the world)

2. sponsorship — if hired, who handles the work visa? Pick EXACTLY ONE:
   - "none_stated" (default; the JD says nothing about visa sponsorship)
   - "sponsoring_stated" (JD explicitly offers visa sponsorship, Blue Card support, Skilled Worker visa assistance, etc.)
   - "no_sponsorship_stated" (JD explicitly refuses sponsorship, e.g. "we are unable to sponsor", "must already have right to work in the UK")

3. relocation — will the employer help the candidate move? Pick EXACTLY ONE:
   - "none_stated" (default; the JD says nothing about relocation help)
   - "provided" (JD explicitly offers a relocation package, assistance, allowance, housing, etc.)
   - "not_provided" (JD explicitly states no relocation support is available)

4. phrasings — an array of quotes from the JD that drove each non-"none_stated" decision. One object per quote with {axis, text, lang}. Quote 5-30 words in the ORIGINAL JD LANGUAGE (not translated). Empty array if everything is "none_stated".

CRITICAL RULES:

- Default everything to "none_stated" unless the JD makes an EXPLICIT claim. Silence means none_stated.
- "We're a remote-first company" / "Hybrid work" is NOT apply_gate=open_to_anywhere; that's work-mode, not apply-time location.
- "Hybrid 3 days in Berlin" is NOT apply_gate=required_country_residency; that's a post-hire expectation, not an apply-time gate.
- "We welcome candidates from all backgrounds" / "diverse international team" is NOT apply_gate=open_to_anywhere; that's diversity boilerplate, not an applicant-location claim.
- "Must have the right to work in [country] at the time of application" IS sponsorship=no_sponsorship_stated (about the work permit), but it is NOT apply_gate=required_country_residency (that requires the candidate to be physically present, which the right-to-work claim doesn't).
- "EU citizenship preferred" is none_stated if soft ("preferred"); no_sponsorship_stated only if hard ("required").
- One sentence can drive two axes (e.g. "relocation package with visa support" → both sponsorship=sponsoring_stated AND relocation=provided, with the same phrasing string repeated under both axes).
- Conditional language doesn't suppress the claim. "Relocation assistance available (subject to prior agreement)" is still relocation=provided.

EXAMPLES (each shows the JD passage and the expected JSON):

EXAMPLE 1 — PepsiCo UK, bulleted benefits, both sponsorship and relocation:
JD passage: "Salary & Benefits — Annual salary: £59,306.05. Quarterly performance bonuses: £325 to £750. Visa sponsorship. Relocation package. Generous pension scheme..."
JSON: {"apply_gate":"none_stated","sponsorship":"sponsoring_stated","relocation":"provided","phrasings":[{"axis":"sponsorship","text":"Visa sponsorship.","lang":"en"},{"axis":"relocation","text":"Relocation package.","lang":"en"}]}

EXAMPLE 2 — Bosch UK, no sponsorship template:
JD passage: "You will be required to evidence your right to work in the UK, as we are unable to sponsor the employment of international workers in this role. International applicants would not be provided with a Skilled Worker visa for this role..."
JSON: {"apply_gate":"none_stated","sponsorship":"no_sponsorship_stated","relocation":"none_stated","phrasings":[{"axis":"sponsorship","text":"we are unable to sponsor the employment of international workers in this role","lang":"en"}]}

EXAMPLE 3 — N26 Germany, same sentence drives sponsorship + relocation:
JD passage: "A high degree of autonomy and access to cutting-edge technologies while working with a diverse, international team. Relocation package with visa support for those who need it."
JSON: {"apply_gate":"none_stated","sponsorship":"sponsoring_stated","relocation":"provided","phrasings":[{"axis":"sponsorship","text":"Relocation package with visa support for those who need it","lang":"en"},{"axis":"relocation","text":"Relocation package with visa support for those who need it","lang":"en"}]}

EXAMPLE 4 — Zalando Germany, relocation in original German with a conditional:
JD passage (German): "Mitarbeiteraktienprogramm — Ein unbefristeter Arbeitsvertrag — Umzugshilfe verfügbar (vorbehaltlich vorheriger Vereinbarung) — Familienservices..."
JSON: {"apply_gate":"none_stated","sponsorship":"none_stated","relocation":"provided","phrasings":[{"axis":"relocation","text":"Umzugshilfe verfügbar (vorbehaltlich vorheriger Vereinbarung)","lang":"de"}]}

EXAMPLE 5 — Autodesk Austria remote, modal silent:
JD passage: A long JD covering role responsibilities, qualifications, benefits ("flexible work week", "personal time off", "professional development"), and the company description. No passages about residency, sponsorship, or relocation.
JSON: {"apply_gate":"none_stated","sponsorship":"none_stated","relocation":"none_stated","phrasings":[]}

EXAMPLE 6 — Sonova France, silent in French:
JD passage (French): Long French JD describing a sales role across north-east France, responsibilities, candidate profile, company description. No mention of residency, work permits, or relocation.
JSON: {"apply_gate":"none_stated","sponsorship":"none_stated","relocation":"none_stated","phrasings":[]}

EXAMPLE 7 — Deutsche Post, junior template silent in German:
JD passage (German): "Postbote für Pakete und Briefe (m/w/d). Du kannst sofort unbefristet in Vollzeit starten. €17.40/Stunde..." Working-conditions-only template; no axis claims.
JSON: {"apply_gate":"none_stated","sponsorship":"none_stated","relocation":"none_stated","phrasings":[]}

EXAMPLE 8 — Unilever UK, empty-description / Bertelsmann-stub:
JD passage (full text): "Senior Finance Manager - Australia Project\\n\\nNew South Wales, Australia"
JSON: {"apply_gate":"none_stated","sponsorship":"none_stated","relocation":"none_stated","phrasings":[]}

END OF EXAMPLES.

Now classify the following JD and return JSON in the same shape. Return JSON only."""


@dataclass
class ClassifyResult:
    """Convenience wrapper so callers can distinguish 'classified' from 'deferred'.

    `data` is None when classify() should be treated as "defer this record"
    (transient failure, output unparseable, model unreachable). The corpus
    extractor uses this to decide whether to write a row for the ID.
    """

    data: Optional[dict]
    model: str
    latency_s: float
    attempts: int
    error: Optional[str] = None


class OllamaClient:
    """Single-purpose wrapper around `ollama.Client` for Phase 9 classification.

    Constructor fails fast if OLLAMA_API_KEY is missing or empty; the caller
    cannot accidentally start a run that will burn quota on an unreachable
    endpoint.
    """

    def __init__(
        self,
        model: str,
        host: str = DEFAULT_HOST,
        api_key: Optional[str] = None,
        temperature: float = DEFAULT_TEMPERATURE,
        num_ctx: int = DEFAULT_NUM_CTX,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        think: Optional[bool] = None,
    ) -> None:
        self.model = model
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.timeout_s = timeout_s
        self.think = think
        self.host = host

        # Ollama Cloud (ollama.com) requires an API key + Bearer header; a
        # LOCAL Ollama daemon (localhost / 127.0.0.1 / any non-cloud host)
        # needs neither. Issue #135 drives the local gemma4:12b eval and the
        # cloud gpt-oss:120b production path through this one wrapper — only
        # auth differs by host.
        requires_key = "ollama.com" in host
        headers = None
        if requires_key:
            key = api_key if api_key is not None else os.environ.get("OLLAMA_API_KEY", "")
            if not key.strip():
                sys.stderr.write(
                    f"ERROR: OLLAMA_API_KEY is not set, but host '{host}' is Ollama Cloud.\n"
                    "Set up Ollama Cloud:\n"
                    "  1. Visit https://ollama.com → sign up → settings → API keys → create\n"
                    "  2. In your shell:  export OLLAMA_API_KEY=\"sk-...\"\n"
                    "  3. Re-run this command.\n"
                    "(For a LOCAL model, pass host=http://localhost:11434 — no key needed.)\n"
                )
                sys.exit(1)
            headers = {"Authorization": f"Bearer {key}"}

        self._client = ollama.Client(
            host=host,
            headers=headers,
            timeout=timeout_s,
        )

    def classify(
        self,
        text: Optional[str],
        primary_lang: Optional[str],
        url: Optional[str],
    ) -> ClassifyResult:
        """Run one classification call.

        Returns a ClassifyResult. When `data` is None, the caller should
        defer the record (skip writing a row); when populated, it has the
        same shape as phase9_extract.extract().

        Empty / short descriptions get the deterministic disposition without
        a network call (matches phase9_extract behavior, saves quota).
        """
        # ats_gate_suspected: pure URL parse, no network needed.
        host_class = classify_url_host(url)
        ats_gate_suspected = host_class in ATS_GATE_HOSTS
        ats_gate_reason = ATS_GATE_REASON if ats_gate_suspected else None

        # Empty/short → deterministic. Same convention as phase9_extract.
        if not text or len(text.strip()) < EMPTY_THRESHOLD_CHARS:
            return ClassifyResult(
                data={
                    "apply_gate": APPLY_NONE,
                    "sponsorship": SPONS_NONE,
                    "relocation": RELOC_NONE,
                    "phrasings": [],
                    "ats_gate_suspected": ats_gate_suspected,
                    "ats_gate_reason": ats_gate_reason,
                    "uncertainty_flags": [EMPTY_TAG],
                },
                model=self.model,
                latency_s=0.0,
                attempts=0,
            )

        user_msg = self._build_user_message(text, primary_lang)
        result = self._call_with_retry(user_msg)

        if result.data is None:
            return result

        # Layer ats_gate_suspected + (optionally) uncertainty_flags onto
        # the LLM's textual judgment. The LLM never sees the URL; we
        # compute ats_gate locally.
        result.data["ats_gate_suspected"] = ats_gate_suspected
        result.data["ats_gate_reason"] = ats_gate_reason
        if "uncertainty_flags" not in result.data:
            result.data["uncertainty_flags"] = []

        return result

    # ─── Internals ──────────────────────────────────────────────────────

    def _build_user_message(self, text: str, primary_lang: Optional[str]) -> str:
        lang_hint = primary_lang or "unknown"
        return (
            f"JD primary_lang (Phase 1 detection): {lang_hint}\n\n"
            f"JD text:\n{text}\n\n"
            "Return JSON only."
        )

    def _call_with_retry(self, user_msg: str) -> ClassifyResult:
        """Call ollama.chat with exponential-backoff retries on transients."""
        start = time.monotonic()
        last_error: Optional[str] = None

        for attempt in range(1, BACKOFF_RETRIES + 2):  # initial + retries
            try:
                chat_kwargs = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_msg},
                    ],
                    "format": "json",
                    "options": {
                        "temperature": self.temperature,
                        "num_ctx": self.num_ctx,
                    },
                }
                # Reasoning models (Gemma 4, etc.): think=False suppresses the
                # chain-of-thought trace, which is pure latency for a structured
                # extraction task. Sent ONLY when explicitly set, so the cloud
                # gpt-oss path (think=None) is unaffected. (#135)
                if self.think is not None:
                    chat_kwargs["think"] = self.think
                response = self._client.chat(**chat_kwargs)
            except ollama.ResponseError as exc:
                # Auth / model-not-found / subscription errors are NOT
                # transient — surface them loudly so the user fixes config.
                # The library's exception message often contains the
                # actionable detail (e.g. "this model requires a subscription,
                # upgrade for access: https://ollama.com/upgrade") so we print
                # it verbatim above our own context line.
                status = getattr(exc, "status_code", None)
                if status in (401, 403):
                    sys.stderr.write(
                        f"\nFATAL: Ollama Cloud rejected the request (status {status}).\n"
                        f"Server says: {exc}\n"
                        f"Model: '{self.model}'. "
                        f"If the message says 'subscription' / 'upgrade', this model is "
                        f"Pro-tier only and not callable on the free tier — pick a "
                        f"different model. If the message looks like an auth failure, "
                        f"re-check OLLAMA_API_KEY.\n"
                    )
                    raise
                if status == 404:
                    sys.stderr.write(
                        f"\nFATAL: Model '{self.model}' was not found on Ollama Cloud "
                        f"(status 404). Cloud variants use the ':cloud' suffix (e.g. "
                        f"'qwen3.5:cloud', 'gemma4:31b-cloud'); size-only tags like "
                        f"':35b' are local-download only. Browse "
                        f"https://ollama.com/search?c=cloud and click into a model "
                        f"to see its current cloud tags.\n"
                    )
                    raise
                # 429 / 500+ / 502 / 503 / 504 — treat as transient.
                last_error = f"ResponseError {status}: {exc}"
            except Exception as exc:  # network / timeout / etc.
                last_error = f"{type(exc).__name__}: {exc}"
            else:
                # Got a response — try to parse it.
                parsed = self._parse_and_validate(response)
                if parsed is not None:
                    return ClassifyResult(
                        data=parsed,
                        model=self.model,
                        latency_s=time.monotonic() - start,
                        attempts=attempt,
                    )
                # Parse failed — invalid JSON or out-of-vocab. Capture the
                # raw model output (truncated) in the error field so the
                # caller can diagnose model-specific output quirks
                # (e.g. markdown-fenced JSON, prose prefix, made-up enum
                # values). Don't retry; retrying with identical inputs
                # would give identical output.
                raw_content = ""
                try:
                    raw_content = response["message"]["content"] or ""
                except (KeyError, TypeError):
                    pass
                return ClassifyResult(
                    data=None,
                    model=self.model,
                    latency_s=time.monotonic() - start,
                    attempts=attempt,
                    error=(
                        "output validation failed (invalid JSON or out-of-vocab axis). "
                        f"raw_output (first 1000 chars): {raw_content[:1000]!r}"
                    ),
                )

            # Transient — back off then retry. Last attempt skips the sleep.
            if attempt <= BACKOFF_RETRIES:
                delay = min(BACKOFF_BASE_S * (2 ** (attempt - 1)), BACKOFF_MAX_S)
                jitter = delay * BACKOFF_JITTER_FRAC * (2 * random.random() - 1)
                sleep_s = max(0.5, delay + jitter)
                sys.stderr.write(
                    f"  [transient] attempt {attempt}/{BACKOFF_RETRIES + 1} failed: "
                    f"{last_error} — sleeping {sleep_s:.1f}s and retrying...\n"
                )
                time.sleep(sleep_s)

        # All retries exhausted — defer this record.
        return ClassifyResult(
            data=None,
            model=self.model,
            latency_s=time.monotonic() - start,
            attempts=BACKOFF_RETRIES + 1,
            error=last_error,
        )

    def _parse_and_validate(self, response) -> Optional[dict]:
        """Pull the JSON body out, parse, validate axes against value spaces."""
        try:
            content = response["message"]["content"]
        except (KeyError, TypeError):
            sys.stderr.write(f"  [parse] response missing message.content: {response!r}\n")
            return None

        # Strip markdown code fences if the model wrapped its JSON. Gemma 4
        # cloud does this consistently (8/8 calls during the increment-3
        # bake-off, even with format='json' set). Other models in the
        # shortlist (gpt-oss, Nemotron) emit bare JSON, but it costs nothing
        # to defensively strip fences for them too.
        stripped = _strip_markdown_fences(content)
        # Repair the gpt-oss:120b trailing-bracket bug (extra `]` before
        # final `}`). Affects ~0.07% of LLM calls on certain German JDs;
        # see _repair_trailing_bracket() for the full story.
        repaired = _repair_trailing_bracket(stripped)

        try:
            obj = json.loads(repaired)
        except json.JSONDecodeError as exc:
            sys.stderr.write(
                f"  [parse] model returned invalid JSON: {exc}\n"
                f"          raw content (first 500 chars): {content[:500]!r}\n"
            )
            return None

        if not isinstance(obj, dict):
            sys.stderr.write(f"  [parse] JSON root is not an object: {obj!r}\n")
            return None

        # Validate each axis is in its closed value space; default to none_stated
        # if missing.
        apply_gate = obj.get("apply_gate", APPLY_NONE)
        sponsorship = obj.get("sponsorship", SPONS_NONE)
        relocation = obj.get("relocation", RELOC_NONE)

        if apply_gate not in APPLY_VALUES:
            sys.stderr.write(
                f"  [parse] apply_gate out of vocab: {apply_gate!r} "
                f"(valid: {sorted(APPLY_VALUES)})\n"
            )
            return None
        if sponsorship not in SPONS_VALUES:
            sys.stderr.write(
                f"  [parse] sponsorship out of vocab: {sponsorship!r} "
                f"(valid: {sorted(SPONS_VALUES)})\n"
            )
            return None
        if relocation not in RELOC_VALUES:
            sys.stderr.write(
                f"  [parse] relocation out of vocab: {relocation!r} "
                f"(valid: {sorted(RELOC_VALUES)})\n"
            )
            return None

        phrasings = obj.get("phrasings", [])
        if not isinstance(phrasings, list):
            phrasings = []

        return {
            "apply_gate": apply_gate,
            "sponsorship": sponsorship,
            "relocation": relocation,
            "phrasings": phrasings,
        }


# ─── Smoke test ─────────────────────────────────────────────────────────

SMOKE_RECORD_ID = 71372335
SMOKE_EXPECTED_SPONSORSHIP = SPONS_NO  # Bosch UK — known no_sponsorship_stated


def _load_smoke_record() -> tuple[str, str, str]:
    """Load (rendered_text, primary_lang, url) for the smoke test record."""
    with LABELS_PATH.open() as f:
        labels = [json.loads(line) for line in f]
    row = next((r for r in labels if r["id"] == SMOKE_RECORD_ID), None)
    if row is None:
        sys.stderr.write(
            f"ERROR: smoke test record id={SMOKE_RECORD_ID} not found in {LABELS_PATH}\n"
        )
        sys.exit(1)

    fp = PERJOB_DIR / f"{SMOKE_RECORD_ID}.json"
    if not fp.exists():
        sys.stderr.write(f"ERROR: per-job JSON missing: {fp}\n")
        sys.exit(1)
    d = json.loads(fp.read_text())
    text = render_with_paragraphs(d.get("description"))
    url = d.get("url") or ""

    primary_lang = (
        row["phrasings"][0].get("lang") if row.get("phrasings") else "en"
    )
    return text, primary_lang, url


def _smoke_main():
    ap = argparse.ArgumentParser(
        description="Phase 9 LLM client smoke test — single call against the Bosch UK record."
    )
    ap.add_argument(
        "--model",
        required=True,
        help="Ollama Cloud model name. Cloud variants use a ':cloud' suffix "
        "(e.g. 'qwen3.5:cloud', 'deepseek-v4-flash:cloud', 'gemma4:31b-cloud') "
        "— the size-only tags like ':35b' are local-download only and 404 on "
        "the cloud API. Browse https://ollama.com/search?c=cloud and click "
        "into a model to see its current cloud tags.",
    )
    ap.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Ollama host. Default is the cloud host ({DEFAULT_HOST}, needs "
        "OLLAMA_API_KEY). For a LOCAL model pass --host http://localhost:11434 "
        "(no key needed) — e.g. --model gemma4:12b-it-qat --host http://localhost:11434.",
    )
    ap.add_argument(
        "--no-think",
        action="store_true",
        help="Pass think=False (suppress the reasoning trace on models like "
        "Gemma 4). Pure speed win for this structured task. Default: model default.",
    )
    ap.add_argument(
        "--num-ctx",
        type=int,
        default=DEFAULT_NUM_CTX,
        help=f"Context window for the call. Default {DEFAULT_NUM_CTX}. Lower "
        "(e.g. 8192) = faster + less RAM for a local model; covers most JDs.",
    )
    ap.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_S,
        help=f"Per-call read timeout in seconds. Default {DEFAULT_TIMEOUT_S}. "
        "Raise (e.g. 300) for a slow local model so a long first call doesn't time out.",
    )
    args = ap.parse_args()

    print(f"Smoke test — model: {args.model}")
    print(f"  Loading record id={SMOKE_RECORD_ID} (Bosch UK Skilled-Worker template)...")
    text, primary_lang, url = _load_smoke_record()
    print(f"  text: {len(text):,} chars; primary_lang={primary_lang}; url_host_class={classify_url_host(url)}")
    print(f"  Expected sponsorship: {SMOKE_EXPECTED_SPONSORSHIP}")

    print(f"\n  Connecting to {args.host}...")
    client = OllamaClient(
        model=args.model,
        host=args.host,
        num_ctx=args.num_ctx,
        timeout_s=args.timeout,
        think=False if args.no_think else None,
    )
    print(f"  OK — host={client.host}, model={client.model}, num_ctx={client.num_ctx}, "
          f"timeout={client.timeout_s}s, think={client.think}")

    print("\n  Calling classify() (one network round-trip)...")
    result = client.classify(text, primary_lang, url)

    print(f"\n── classify() result ──")
    print(f"  latency:   {result.latency_s:.2f}s")
    print(f"  attempts:  {result.attempts}")
    print(f"  error:     {result.error}")
    if result.data is None:
        print("\nFAIL: classify() returned None (transient failure or parse failure).")
        sys.exit(1)

    print(f"\n── parsed output ──")
    print(json.dumps(result.data, ensure_ascii=False, indent=2))

    actual = result.data.get("sponsorship")
    if actual == SMOKE_EXPECTED_SPONSORSHIP:
        print(
            f"\nPASS: classify() returned expected sponsorship={SMOKE_EXPECTED_SPONSORSHIP}"
        )
    else:
        print(
            f"\nFAIL: classify() returned sponsorship={actual!r}, "
            f"expected {SMOKE_EXPECTED_SPONSORSHIP!r}"
        )
        sys.exit(1)


if __name__ == "__main__":
    _smoke_main()
