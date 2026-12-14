"""Phase 9 increment 3 merge — reconcile Claude + Codex labelling passes.

Reads:
- pipeline/data/phase9/sample_labelled.jsonl (Claude pass)
- pipeline/data/phase9/sample_labelled_codex.jsonl (Codex pass)
- pipeline/data/phase9/sample.jsonl (for url_host_class lookup on ats_gate fixes)

Writes:
- pipeline/data/phase9/sample_labelled_final.jsonl (merged, deduplicated)

Merge philosophy (per issue #51 thread): "Surface ambiguity, let candidate
judge." When the two LLMs disagree on an axis value, prefer the conservative
none_stated + ambiguity flag + captured phrasing over a confident claim.

Per-case merge rules:
- ats_gate_suspected disagreements: use the value that matches the rubric
  (briefing §6.1 step 4 — workday/named_ats → true).
- TravelPerk template (6 cases): "from anywhere in the world" was Claude=
  open_to_anywhere, Codex=none_stated. Merge to none_stated + add
  apply_gate_genuinely_ambiguous flag + keep Claude's phrasings.
- Citizenship cases (Kyndryl, Airbus VIE): use Claude's apply_gate framing
  (both LLMs flagged the ambiguity; apply_gate is the candidate-utility axis).
- Bosch Pflichtpraktikum: use Claude's none_stated (don't claim
  no_sponsorship from a conditional).
- Kion (id 29949873): use Codex's required_country_residency + flag
  (Czech "Bydliště Plzeň..." is a literal residency requirement Claude missed).
- All other disagreements: default to Claude's values.

Also dedupes the sampler duplicate (id 74521660 appears twice in sample.jsonl;
keep one copy).

Issue: #51.

Run from project root:
    python pipeline/phase9_merge.py
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
SAMPLE = ROOT / "pipeline" / "data" / "phase9" / "sample.jsonl"
CLAUDE = ROOT / "pipeline" / "data" / "phase9" / "sample_labelled.jsonl"
CODEX = ROOT / "pipeline" / "data" / "phase9" / "sample_labelled_codex.jsonl"
OUT = ROOT / "pipeline" / "data" / "phase9" / "sample_labelled_final.jsonl"

# Per-case merge overrides keyed by id
TRAVELPERK_IDS = {74661097, 70542579, 67338894, 70542519, 73991331, 73705169}
ATS_GATE_USE_CODEX = {66134658}  # only case where Claude got ats_gate wrong
KION_ID = 29949873


def load_jsonl(path: Path) -> dict[int, dict]:
    out = {}
    with path.open() as f:
        for line in f:
            r = json.loads(line)
            out[r["id"]] = r
    return out


def main():
    sample = load_jsonl(SAMPLE)
    claude = load_jsonl(CLAUDE)
    codex = load_jsonl(CODEX)

    print(f"Loaded: sample={len(sample)} unique ids, claude={len(claude)}, codex={len(codex)}")

    merged: list[dict] = []
    stats = Counter()

    # Iterate Claude's keys (they match Codex's; 231 unique ids)
    for jid in sorted(claude.keys()):
        c = claude[jid]
        x = codex[jid]
        s = sample[jid]

        rec = dict(c)  # start from Claude's labelling
        rec["labelling_method"] = "claude_codex_merge"
        rec["ai_model"] = "merged"

        # ats_gate_suspected: rubric-determined from url_host_class
        host = s["url_host_class"]
        rubric_ats = host in ("workday", "named_ats")
        if c["ats_gate_suspected"] != x["ats_gate_suspected"]:
            # Use whichever matches the rubric
            if jid in ATS_GATE_USE_CODEX:
                rec["ats_gate_suspected"] = x["ats_gate_suspected"]
                rec["ats_gate_reason"] = x["ats_gate_reason"]
                stats["ats_gate_corrected_to_codex"] += 1
            else:
                # Claude's value already in rec; just verify it matches rubric
                if str(rec["ats_gate_suspected"]).lower() == ("true" if rubric_ats else "false"):
                    stats["ats_gate_corrected_to_claude"] += 1
                else:
                    print(f"WARN: id={jid} ats_gate disagreement but neither matches rubric")

        # TravelPerk template — switch to conservative none_stated + flag
        if jid in TRAVELPERK_IDS:
            rec["apply_gate"] = "none_stated"
            # Keep Claude's phrasings (they captured the literal text)
            # Phrasings already in rec from Claude
            flags = list(rec.get("uncertainty_flags") or [])
            if "apply_gate_genuinely_ambiguous" not in flags:
                flags.append("apply_gate_genuinely_ambiguous")
            rec["uncertainty_flags"] = flags
            rec["labeller_notes"] = (
                "[MERGE] TravelPerk-template 'from anywhere in the world' phrasing — "
                "Claude labelled apply_gate=open_to_anywhere; Codex labelled none_stated. "
                "Merged to none_stated+ambig per 'surface ambiguity, let candidate judge' "
                "heuristic. Phrasing captured for analyst. "
                "Original Claude notes: " + (c.get("labeller_notes") or "")
            )
            stats["merge_travelperk"] += 1

        # Kion: take Codex's read (Czech "Bydliště..." literal residency requirement)
        elif jid == KION_ID:
            rec["apply_gate"] = x["apply_gate"]
            rec["phrasings"] = x.get("phrasings") or []
            rec["uncertainty_flags"] = x.get("uncertainty_flags") or []
            rec["labeller_notes"] = (
                "[MERGE] Codex caught Czech 'Bydliště Plzeň...' as a literal regional "
                "residency requirement; Claude labelled silent. Using Codex's "
                "required_country_residency+ambig per 'surface ambiguity' heuristic. "
                "Original Claude notes: " + (c.get("labeller_notes") or "")
            )
            stats["merge_kion"] += 1

        # Citizenship cases (Kyndryl, Airbus VIE): keep Claude's apply_gate framing
        # (both LLMs already flagged the ambiguity; no override needed beyond using Claude's value)
        elif jid in (50489504, 76587556):
            stats["merge_citizenship_keep_claude"] += 1

        # Bosch Pflichtpraktikum: keep Claude's none_stated + flag
        elif jid in (75670415, 73944874):
            stats["merge_pflichtpraktikum_keep_claude"] += 1

        # Parloa: keep Claude's none_stated + flag (approved at first-10 checkpoint)
        elif jid == 56833707:
            stats["merge_parloa_keep_claude"] += 1

        else:
            # No disagreement → keep Claude's row as-is (Claude == Codex here)
            stats["full_agreement"] += 1

        merged.append(rec)

    print(f"\nMerge stats: {dict(stats)}")

    # Aggregate post-merge distributions
    print("\n=== Final merged aggregates ===")
    for axis in ["apply_gate", "sponsorship", "relocation"]:
        c = Counter(r[axis] for r in merged)
        print(f"  {axis}:")
        for k, v in c.most_common():
            print(f"    {k}: {v} ({100*v/len(merged):.1f}%)")
    c = Counter(r["ats_gate_suspected"] for r in merged)
    print(f"  ats_gate_suspected: {dict(c)}")
    flags = Counter(f for r in merged for f in (r.get("uncertainty_flags") or []))
    print(f"  uncertainty_flags: {dict(flags)}")

    # Per-stratum non-silent counts
    print("\n=== Non-silent by stratum ===")
    per_stratum = defaultdict(lambda: {"total": 0, "non_silent": 0})
    for r in merged:
        s = r["stratum"]
        per_stratum[s]["total"] += 1
        if any(r[a] != "none_stated" for a in ["apply_gate", "sponsorship", "relocation"]):
            per_stratum[s]["non_silent"] += 1
    for s, d in sorted(per_stratum.items()):
        print(f"  {s}: {d['non_silent']}/{d['total']} = {100*d['non_silent']/d['total']:.1f}%")

    # Write final
    field_order = [
        "id", "stratum", "labelling_method", "ai_model",
        "apply_gate", "sponsorship", "relocation",
        "phrasings", "ats_gate_suspected", "ats_gate_reason",
        "labeller_notes", "uncertainty_flags",
    ]
    with OUT.open("w") as f:
        for rec in merged:
            row = {k: rec.get(k) for k in field_order}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"\nWritten: {OUT} ({len(merged)} rows)")


if __name__ == "__main__":
    main()
