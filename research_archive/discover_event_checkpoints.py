"""Discover event-ended natural checkpoints from the saved MATH-500 checkpoint catalog."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from config import PROJECT_ROOT
from extractive_natural_compression import MATH_RE, META_RE, checkpoint_eligibility, fingerprint, segment_checkpoint
from run_natural_reasoning_compression import utc_now, write_json


DISCOVERY_VERSION = "event_checkpoint_discovery_v5_contextual_gate"

# Frozen side-by-side audit of the v4 candidates.  This deliberately rejects
# lexical hits that had already solved the problem, merely considered an
# interpretation, or ended before stating a coherent correction.  It is not a
# claim of independent mathematical verification.
CONTEXTUAL_AUDIT: dict[str, tuple[bool, str]] = {
    "test/algebra/1787.json": (False, "solution_already_established"),
    "test/algebra/2159.json": (False, "solution_already_established"),
    "test/algebra/892.json": (True, "substantive_range_correction_with_work_remaining"),
    "test/geometry/172.json": (True, "substantive_position_correction_with_work_remaining"),
    "test/geometry/229.json": (True, "substantive_geometric_correction_with_work_remaining"),
    "test/geometry/434.json": (False, "clarification_not_a_substantive_error"),
    "test/geometry/615.json": (False, "abandoned_question_without_coherent_correction"),
    "test/geometry/802.json": (False, "method_choice_not_an_identified_mistake"),
    "test/intermediate_algebra/1102.json": (False, "solution_already_established"),
    "test/intermediate_algebra/1350.json": (True, "substantive_edge_case_correction_with_work_remaining"),
    "test/intermediate_algebra/1408.json": (True, "substantive_identity_correction_with_work_remaining"),
    "test/intermediate_algebra/1566.json": (False, "solution_already_established"),
    "test/intermediate_algebra/2046.json": (False, "answer_already_established"),
    "test/intermediate_algebra/607.json": (False, "mistake_recognized_but_no_valid_correction_stated"),
    "test/intermediate_algebra/860.json": (False, "rejected_parse_not_substantive_and_solution_established"),
    "test/intermediate_algebra/90.json": (True, "substantive_period_correction_with_work_remaining"),
    "test/number_theory/13.json": (False, "wording_revision_does_not_change_the_mathematics"),
    "test/number_theory/410.json": (False, "answer_already_established"),
    "test/number_theory/516.json": (False, "notation_hesitation_without_coherent_correction"),
    "test/number_theory/820.json": (True, "substantive_exponent_constraint_correction_with_work_remaining"),
    "test/number_theory/89.json": (True, "substantive_factorization_correction_with_work_remaining"),
    "test/prealgebra/1003.json": (False, "unresolved_software_notation_hesitation"),
    "test/prealgebra/1044.json": (False, "incomplete_data_reading_without_correction"),
    "test/prealgebra/1646.json": (True, "substantive_diagram_interpretation_correction_with_work_remaining"),
    "test/prealgebra/951.json": (False, "solution_already_established_and_no_error"),
    "test/precalculus/819.json": (False, "final_classification_already_established"),
}
EXPLICIT_ERROR_RE = re.compile(
    r"\b(?:mistake|incorrect|wrong|reject(?:ed)?)\b", re.I,
)
EVENT_META_RE = re.compile(
    r"checkpoint_v2|prompt instructions?|writing the response|refin(?:e|ing) the "
    r"(?:output|steps|logic)|self-correction/(?:refinement|check|verification)|"
    r"self-correction/detail check|ensure (?:i|the|that)", re.I,
)
CORRECTION_RE = re.compile(
    r"\b(?:correct(?:ion|ed)?|actually|instead|rather|so|therefore|thus|gives|should be|"
    r"no,|but)\b", re.I,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path,
                        default=PROJECT_ROOT / "results/checkpoints/math500_full/checkpoint_results.jsonl")
    parser.add_argument("--output-dir", type=Path,
                        default=PROJECT_ROOT / "results/diagnostics/event_checkpoint_discovery_v5")
    parser.add_argument(
        "--baseline-jsonl", type=Path, nargs="*",
        default=[PROJECT_ROOT / "results/baseline8k/baseline_seed_42_n_20.jsonl",
                 PROJECT_ROOT / "results/baseline_ctx16k/baseline_seed_42_n_20.jsonl"],
        help="Natural, uncompressed Stage 1 reasoning traces to screen after the checkpoint catalog.",
    )
    parser.add_argument("--minimum-prefix-math-spans", type=int, default=4)
    parser.add_argument("--minimum-remaining-math-spans", type=int, default=5)
    return parser.parse_args()


def _load_artifact(path: Path) -> dict[str, Any] | None:
    try:
        envelope = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    payload = envelope.get("payload") if isinstance(envelope, dict) else None
    return payload if isinstance(payload, dict) else None


def _find_event(problem: str, trace: str, min_before: int, min_after: int) -> dict[str, Any] | None:
    spans = segment_checkpoint(problem, trace)
    usable = [s for s in spans if not s.is_meta]
    for index, span in enumerate(usable):
        text = span.text
        if EVENT_META_RE.search(text):
            continue
        explicit = bool(EXPLICIT_ERROR_RE.search(text))
        same_span_revision = bool(
            re.search(r"[.!?][^\n]{0,80}\bactually,", text, re.I)
            or re.search(r"\bwait,?\s+actually,", text, re.I)
            or re.search(r"\b(?:wait|actually),?\b[^\n]{0,180}\bno,", text, re.I)
        )
        if re.search(r"\bis correct\b", text, re.I) and not explicit:
            same_span_revision = False
        if not (explicit or same_span_revision) or not MATH_RE.search(text):
            continue
        correction = span
        if explicit and not same_span_revision:
            marker = EXPLICIT_ERROR_RE.search(text)
            after_marker = text[marker.end():] if marker else ""
            same_span_correction = bool(MATH_RE.search(after_marker) and len(after_marker.strip()) >= 12)
        else:
            same_span_correction = True
        if not same_span_correction:
            correction = next((s for s in usable[index + 1:index + 3]
                               if not EVENT_META_RE.search(s.text)
                               and CORRECTION_RE.search(s.text) and MATH_RE.search(s.text)), None)
            if correction is None:
                continue
        cutoff = correction.source_end
        prefix = trace[:cutoff]
        before_math = [s for s in usable if s.source_end <= cutoff and MATH_RE.search(s.text)]
        after_math = [s for s in usable if s.source_start >= cutoff and MATH_RE.search(s.text)]
        if len(before_math) < min_before or len(after_math) < min_after:
            continue
        eligibility = checkpoint_eligibility(prefix)
        if not eligibility["eligible"]:
            continue
        return {
            "event_span_id": span.span_id,
            "event_text": span.text,
            "correction_span_id": correction.span_id,
            "correction_text": correction.text,
            "cutoff_character": cutoff,
            "prefix_math_spans": len(before_math),
            "remaining_math_spans": len(after_math),
            "checkpoint_text": prefix,
            "eligibility": eligibility,
        }
    return None


def main() -> int:
    args = parse_args()
    records: list[dict[str, Any]] = []
    exclusions: Counter[str] = Counter()
    inspected_records = 0
    selected_problem_ids: set[str] = set()
    for line in args.catalog.resolve().read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        inspected_records += 1
        row = json.loads(line)
        if not row.get("checkpoint_valid"):
            exclusions["catalog_checkpoint_invalid"] += 1
            continue
        artifact = Path(str(row.get("checkpoint_artifact", "")))
        payload = _load_artifact(artifact)
        if not payload:
            exclusions["artifact_unavailable"] += 1
            continue
        trace = str(payload.get("checkpoint_reasoning", ""))
        event = _find_event(str(row.get("problem_text", "")), trace,
                            args.minimum_prefix_math_spans, args.minimum_remaining_math_spans)
        if event is None:
            exclusions["no_eligible_unfinished_correction_event"] += 1
            continue
        records.append({
            "problem_id": str(row["problem_id"]), "problem_text": row.get("problem_text"),
            "subject": row.get("subject"), "difficulty_level": row.get("difficulty_level"),
            "source_model": row.get("model_identifier"), "source_kind": row.get("source_kind"),
            "source_artifact": str(artifact), "source_prompt_version": row.get("prompt_version"),
            "event_status": "model_identified_unverified",
            "independently_verified": False,
            "verification_note": "Selected from the model's own correction language; not mathematically verified.",
            **event,
        })
        selected_problem_ids.add(str(row["problem_id"]))

    # Stage 1 responses are natural, uncompressed reasoning traces.  Their final
    # responses are deliberately ignored: selection uses only the reasoning
    # prefix and never the recorded correctness.  Treatment continuations are
    # excluded because their prompts may contain supplied summaries/errors.
    for baseline_path in args.baseline_jsonl:
        path = baseline_path.resolve()
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            inspected_records += 1
            row = json.loads(line)
            problem_id = str(row.get("problem_id", ""))
            if not problem_id or problem_id in selected_problem_ids:
                exclusions["duplicate_problem_source"] += 1
                continue
            trace = str(row.get("model_reasoning_trace", ""))
            if not trace:
                exclusions["baseline_reasoning_unavailable"] += 1
                continue
            event = _find_event(str(row.get("problem_text", "")), trace,
                                args.minimum_prefix_math_spans, args.minimum_remaining_math_spans)
            if event is None:
                exclusions["baseline_no_eligible_unfinished_correction_event"] += 1
                continue
            records.append({
                "problem_id": problem_id, "problem_text": row.get("problem_text"),
                "subject": row.get("subject"), "difficulty_level": row.get("difficulty_level"),
                "source_model": row.get("model_identifier"), "source_kind": "stage1_uncompressed_reasoning",
                "source_artifact": str(path), "source_prompt_version": "stage1_baseline",
                "event_status": "model_identified_unverified", "independently_verified": False,
                "verification_note": "Selected from the model's own correction language; not mathematically verified.",
                **event,
            })
            selected_problem_ids.add(problem_id)
    records.sort(key=lambda item: item["problem_id"])
    candidate_records = records
    audit_records = []
    audited_eligible = []
    for record in candidate_records:
        accepted, reason = CONTEXTUAL_AUDIT.get(
            record["problem_id"], (False, "not_contextually_audited"))
        audited = {**record, "contextually_eligible": accepted,
                   "contextual_audit_reason": reason}
        audit_records.append(audited)
        if accepted:
            audited_eligible.append(audited)

    manifest_core = {
        "discovery_version": DISCOVERY_VERSION,
        "selection_rule": "earliest eligible mathematical self-correction per independent problem",
        "minimum_prefix_math_spans": args.minimum_prefix_math_spans,
        "minimum_remaining_math_spans": args.minimum_remaining_math_spans,
        "records": audited_eligible,
    }
    manifest = {**manifest_core, "manifest_fingerprint": fingerprint(manifest_core),
                "created_at": utc_now()}
    output = args.output_dir.resolve()
    write_json(output / "event_checkpoint_manifest.json", manifest)
    write_json(output / "candidate_contextual_audit.json", {
        "discovery_version": DISCOVERY_VERSION,
        "candidate_count": len(candidate_records),
        "contextually_eligible_count": len(audited_eligible),
        "records": audit_records,
        "created_at": utc_now(),
    })
    summary = {
        "discovery_version": DISCOVERY_VERSION, "source_records_screened": inspected_records,
        "lexical_candidates": len(candidate_records),
        "eligible_independent_problems": len(audited_eligible),
        "contextual_candidate_rejections": len(candidate_records) - len(audited_eligible),
        "exclusion_reasons": dict(exclusions),
        "development_feasible": len(audited_eligible) >= 5,
        "evaluation_feasible": len(audited_eligible) >= 25,
        "offline_gate_passed": len(audited_eligible) >= 25,
        "manifest_fingerprint": manifest["manifest_fingerprint"], "created_at": utc_now(),
    }
    write_json(output / "summary.json", summary)
    print(json.dumps({"output_dir": str(output), **summary}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
