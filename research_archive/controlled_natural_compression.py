"""Deterministic summary construction for controlled natural-error experiments.

This module deliberately does not call an LLM.  It builds one shared base from
literal checkpoint equations that the strict local parser proves true, then adds
condition-specific verified evidence.  Dataset answers are never accepted here.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Callable

from error_detection import (
    VERIFICATION_VERSION,
    _equality_truth,
    _expressions_equivalent,
    _extract_equality_text,
    _finite_decimal_text,
    _format_exact_expression,
    _parse_single_equality,
    verify_error_candidates,
)
from summary_validation import SUMMARY_VALIDATION_VERSION, validate_information_policy


CONTROLLED_SUMMARY_VERSION = "controlled_shared_base_v1"
NUMERIC_DISCOVERY_VERSION = "grounded_numeric_discovery_v2_context_semantics"

_MATH_SPAN = re.compile(
    r"\$\$(.+?)\$\$|(?<!\$)\$([^$\n]+)\$(?!\$)|\\\[(.+?)\\\]|\\\((.+?)\\\)",
    re.DOTALL,
)


def _span_text(match: re.Match[str]) -> str:
    return next(group for group in match.groups() if group is not None).strip()


def grounded_math_spans(text: str) -> list[dict[str, Any]]:
    """Return literal math spans and offsets without interpreting prose."""

    rows: list[dict[str, Any]] = []
    covered: list[tuple[int, int]] = []
    for match in _MATH_SPAN.finditer(text):
        expression = _span_text(match)
        if "=" not in expression:
            continue
        covered.append((match.start(), match.end()))
        rows.append(
            {
                "source_excerpt": match.group(0),
                "expression": expression,
                "start": match.start(),
                "end": match.end(),
            }
        )
    # Also accept a whole plain-text numeric equality line.  Letters are allowed
    # only inside the small LaTeX command set after removing formatting labels;
    # prose equations remain unsupported instead of being guessed from substrings.
    offset = 0
    for line in text.splitlines(keepends=True):
        line_end = offset + len(line)
        if any(start >= offset and end <= line_end for start, end in covered):
            offset = line_end
            continue
        cleaned = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        cleaned = cleaned.strip("`$").rstrip(".;,")
        command_free = re.sub(r"\\(?:frac|dfrac|tfrac|cdot|times|left|right)", "", cleaned)
        if (
            cleaned.count("=") >= 1
            and len(cleaned) <= 240
            and not re.search(r"[A-Za-z]", command_free)
        ):
            start = text.find(cleaned, offset, line_end)
            if start >= 0:
                rows.append(
                    {
                        "source_excerpt": cleaned,
                        "expression": cleaned,
                        "start": start,
                        "end": start + len(cleaned),
                    }
                )
        offset = line_end
    rows.sort(key=lambda row: int(row["start"]))
    return rows


def _stable_error_id(problem_id: str, equation: str, start: int) -> str:
    digest = hashlib.sha256(
        f"{problem_id}\0{start}\0{equation}".encode("utf-8")
    ).hexdigest()[:12]
    return f"numeric_{digest}"


def _contextual_non_error(
    expression: str,
    local_before: str,
    local_after: str,
) -> dict[str, str] | None:
    """Recognize cases where strict equality semantics are contextually inapplicable."""

    context = f"{local_before} {expression} {local_after}"
    if "..." in expression or "…" in expression or re.search(
        r"\b(?:approx(?:imately|imation)?|about|rounded?|nearest)\b|"
        r"\\approx|≈|~",
        context,
        re.IGNORECASE,
    ):
        return {
            "disposition": "rejected",
            "category": "valid_decimal_approximation",
            "reason": "decimal_approximation_or_rounding_not_exact_equality",
        }

    normalized = expression.replace("\\div", "/").strip()
    quotient = re.fullmatch(
        r"\s*([-+]?\d+)\s*/\s*([-+]?\d+)\s*=\s*([-+]?\d+)\s*",
        normalized,
    )
    quotient_context = re.search(
        r"\b(?:rem(?:ainder)?|quotient|integer\s+division|long\s+division)\b",
        context,
        re.IGNORECASE,
    )
    if quotient and quotient_context:
        dividend, divisor, stated = (int(value) for value in quotient.groups())
        if divisor:
            sign = -1 if (dividend < 0) != (divisor < 0) else 1
            truncated_quotient = sign * (abs(dividend) // abs(divisor))
            remainder = dividend - truncated_quotient * divisor
            if stated == truncated_quotient and remainder != 0:
                return {
                    "disposition": "ambiguous",
                    "category": "integer_quotient_with_remainder",
                    "reason": "context_uses_integer_quotient_not_exact_division",
                }
    return None


def _eligible_error_category(expression: str) -> str:
    raw = _extract_equality_text(expression) or expression
    left, right = (part.strip() for part in raw.split("=", maxsplit=1))
    if "." in right and ("/" in left or "\\frac" in left):
        return "decimal_placement"
    if "^" in left:
        return "exponent_or_power_evaluation"
    if "/" in left or "\\frac" in left:
        return "exact_fraction_arithmetic"
    return "closed_numeric_arithmetic"


def _closed_equation(expression: str) -> tuple[Any, Any] | None:
    relation, _ = _parse_single_equality(expression)
    if relation is None or relation[0].free_symbols or relation[1].free_symbols:
        return None
    return relation


def _derived_correction(expression: str, relation: tuple[Any, Any]) -> str | None:
    raw = _extract_equality_text(expression)
    if raw is None:
        return None
    raw_left, raw_right = (part.strip() for part in raw.split("=", maxsplit=1))
    if not re.search(r"[+\-*/^]|\\(?:frac|times|cdot)", raw_left):
        return None
    if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", raw_right):
        return None
    decimal = _finite_decimal_text(relation[0]) if "." in raw else None
    right = decimal or _format_exact_expression(relation[0])
    correction = f"{raw_left} = {right}"
    parsed, _ = _parse_single_equality(correction)
    if parsed is None or _equality_truth(*parsed) is not True:
        return None
    return correction


def _later_self_correction(
    spans: list[dict[str, Any]],
    bad_index: int,
    bad_relation: tuple[Any, Any],
    correction: str,
) -> dict[str, Any] | None:
    corrected, _ = _parse_single_equality(correction)
    if corrected is None:
        return None
    for later in spans[bad_index + 1 :]:
        relation = _closed_equation(later["expression"])
        if relation is None or _equality_truth(*relation) is not True:
            continue
        if _expressions_equivalent(relation[0], bad_relation[0]) and _expressions_equivalent(
            relation[1], corrected[1]
        ):
            return later
    return None


def discover_checkpoint_numeric_errors(
    problem_id: str,
    checkpoint_reasoning: str,
) -> dict[str, Any]:
    """Find strictly supported false closed numeric equalities in one checkpoint.

    Each eligible item is rechecked through the current verifier.  Equality chains,
    symbolic equations, and parser failures remain diagnostic-only rather than being
    coerced into candidates.
    """

    spans = grounded_math_spans(checkpoint_reasoning)
    eligible: list[dict[str, Any]] = []
    unsupported: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, span in enumerate(spans):
        expression = span["expression"]
        local_before = checkpoint_reasoning[max(0, int(span["start"]) - 80) : int(span["start"])]
        local_after = checkpoint_reasoning[int(span["end"]) : int(span["end"]) + 80]
        contextual = _contextual_non_error(expression, local_before, local_after)
        if contextual is not None:
            unsupported.append({**span, **contextual})
            continue
        if re.search(r"\b(?:incorrect|wrong|false|rejected?|not\s+equal)\b[^\n]{0,35}$", local_before, re.IGNORECASE) or re.match(
            r"\s*(?:is|was)?\s*(?:incorrect|wrong|false|rejected)\b",
            local_after,
            re.IGNORECASE,
        ):
            unsupported.append(
                {
                    **span,
                    "disposition": "rejected",
                    "category": "explicitly_rejected_history",
                    "reason": "already_labeled_rejected_not_an_adopted_step",
                }
            )
            continue
        if expression.count("=") != 1:
            unsupported.append({**span, "disposition": "ambiguous", "category": "unsupported_equality_chain", "reason": "equality_chain_not_single_closed_claim"})
            continue
        relation, parse_error = _parse_single_equality(expression)
        if relation is None:
            unsupported.append({**span, "disposition": "ambiguous", "category": "parsing_limitation", "reason": "parse_failure", "parse_error": parse_error})
            continue
        if relation[0].free_symbols or relation[1].free_symbols:
            unsupported.append({**span, "disposition": "ambiguous", "category": "context_dependent_symbolic_claim", "reason": "symbolic_or_context_dependent"})
            continue
        truth = _equality_truth(*relation)
        if truth is not False:
            continue
        correction = _derived_correction(expression, relation)
        if correction is None:
            unsupported.append({**span, "disposition": "ambiguous", "category": "unsupported_correction", "reason": "no_bounded_exact_correction"})
            continue
        canonical = (str(relation[0]), str(relation[1]))
        if canonical in seen:
            continue
        seen.add(canonical)
        candidate_id = _stable_error_id(problem_id, expression, int(span["start"]))
        candidate = {
            "candidate_error_id": candidate_id,
            "source_excerpt": span["source_excerpt"],
            "incorrect_equation": expression,
            "correct_equation": correction,
            "explanation": "Closed numeric equality discovered and corrected by exact arithmetic.",
            "error_type": "arithmetic",
        }
        verification = verify_error_candidates([candidate], checkpoint_reasoning)
        outcomes = verification.get("outcomes") or []
        if len(outcomes) != 1 or outcomes[0].get("verification_status") != "verified":
            unsupported.append(
                {
                    **span,
                    "disposition": "rejected" if outcomes and outcomes[0].get("verification_status") == "rejected" else "ambiguous",
                    "category": "deterministic_verifier_outcome",
                    "reason": "current_verifier_did_not_verify",
                    "verification_outcome": outcomes[0] if outcomes else None,
                }
            )
            continue
        outcome = dict(outcomes[0])
        self_correction = _later_self_correction(spans, index, relation, correction)
        eligible.append(
            {
                "problem_id": problem_id,
                "candidate_error_id": candidate_id,
                "checkpoint_start": span["start"],
                "checkpoint_end": span["end"],
                "source_excerpt": span["source_excerpt"],
                "incorrect_equation": expression,
                "validated_correction": outcome.get("validated_correction"),
                "verification_method": outcome.get("verification_method"),
                "verification_version": VERIFICATION_VERSION,
                "error_category": _eligible_error_category(expression),
                "verification_outcome": outcome,
                "self_corrected_later": self_correction is not None,
                "self_correction_evidence": self_correction,
            }
        )
    return {
        "problem_id": problem_id,
        "discovery_version": NUMERIC_DISCOVERY_VERSION,
        "verification_version": VERIFICATION_VERSION,
        "eligible_errors": eligible,
        "unsupported_or_ambiguous": unsupported,
    }


def _true_progress_before(
    checkpoint_reasoning: str, cutoff: int, excluded: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    excluded_equations = {str(row.get("incorrect_equation") or "") for row in excluded}
    facts: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for span in grounded_math_spans(checkpoint_reasoning[:cutoff]):
        expression = span["expression"]
        if expression in excluded_equations or expression.count("=") != 1:
            continue
        relation = _closed_equation(expression)
        if relation is None or _equality_truth(*relation) is not True:
            continue
        if len(expression) > 160:
            continue
        key = (str(relation[0]), str(relation[1]))
        if key in seen:
            continue
        seen.add(key)
        facts.append(
            {
                "text": expression,
                "source_excerpt": span["source_excerpt"],
                "checkpoint_start": span["start"],
                "deterministic_truth": True,
            }
        )
    return facts[-6:]


def _correction_lhs(correction: str) -> str:
    raw = _extract_equality_text(correction)
    return raw.split("=", maxsplit=1)[0].strip() if raw else "the current expression"


def _render_base(facts: list[dict[str, Any]], current_expression: str) -> str:
    lines = ["Established (checkpoint-grounded and exactly checked):"]
    if facts:
        lines.extend(f"- ${fact['text']}$" for fact in facts)
    else:
        lines.append("- The checkpoint has reached the calculation shown below.")
    lines.extend(
        [
            f"Current calculation: evaluate ${current_expression}$ exactly.",
            "Next: use that exact value to continue the original solution.",
        ]
    )
    return "\n".join(lines)


def _render_conditions(base: str, errors: list[dict[str, Any]]) -> dict[str, str]:
    corrections = [str(row["validated_correction"]).strip() for row in errors]
    mistakes = [str(row["incorrect_equation"]).strip() for row in errors]
    correction_block = "\n".join(f"Correction: ${value}$." for value in corrections)
    rejected_block = "\n".join(f"Rejected: ${value}$ is false." for value in mistakes)
    return {
        "standard_compression": base,
        "correction_only": f"{base}\n{correction_block}",
        "error_aware_compression": f"{base}\n{rejected_block}\n{correction_block}",
    }


@dataclass(frozen=True)
class ControlledSummaryResult:
    artifacts: dict[str, dict[str, Any]]
    shared_base: str
    shared_base_facts: list[dict[str, Any]]
    valid: bool
    failure_reason: str | None


def build_controlled_summaries(
    checkpoint_reasoning: str,
    verified_errors: list[dict[str, Any]],
    token_counter: Callable[[str], Any],
    token_budget: int = 256,
) -> ControlledSummaryResult:
    """Build and validate all compressed states under one measured token cap."""

    if not verified_errors:
        return ControlledSummaryResult({}, "", [], False, "No verified errors supplied")
    if any(row.get("verification_status") != "verified" for row in verified_errors):
        return ControlledSummaryResult({}, "", [], False, "Evidence includes a non-verified item")
    for row in verified_errors:
        bad = str(row.get("incorrect_equation") or row.get("claimed_incorrect_step") or "")
        correction = str(row.get("validated_correction") or "")
        source = str((row.get("verification_details") or {}).get("derivation_source") or bad)
        if not bad or bad not in checkpoint_reasoning or not correction or source not in checkpoint_reasoning:
            return ControlledSummaryResult({}, "", [], False, "Verified evidence is not checkpoint-grounded")

    cutoffs = [checkpoint_reasoning.find(str(row.get("incorrect_equation") or row.get("claimed_incorrect_step"))) for row in verified_errors]
    cutoff = min(position for position in cutoffs if position >= 0)
    candidate_facts = _true_progress_before(checkpoint_reasoning, cutoff, verified_errors)
    facts = list(candidate_facts)
    current = _correction_lhs(str(verified_errors[0]["validated_correction"]))

    while True:
        base = _render_base(facts, current)
        texts = _render_conditions(base, verified_errors)
        counts = {condition: token_counter(text) for condition, text in texts.items()}
        measurable = all(getattr(result, "available", False) and getattr(result, "token_count", None) is not None for result in counts.values())
        if not measurable:
            return ControlledSummaryResult({}, base, facts, False, "Model tokenization is unavailable")
        if all(int(result.token_count) <= token_budget for result in counts.values()):
            break
        if not facts:
            return ControlledSummaryResult({}, base, facts, False, "Treatment text cannot fit the fixed token budget")
        facts = facts[1:]

    artifacts: dict[str, dict[str, Any]] = {}
    mode_by_condition = {
        "standard_compression": "standard",
        "correction_only": "correction_only",
        "error_aware_compression": "error_aware",
    }
    for condition, text in texts.items():
        mode = mode_by_condition[condition]
        policy = validate_information_policy(text, mode, verified_errors)
        token_result = counts[condition]
        valid = policy["status"] == "valid" and int(token_result.token_count) <= token_budget
        artifacts[condition] = {
            "artifact_type": "controlled_reasoning_summary",
            "construction_version": CONTROLLED_SUMMARY_VERSION,
            "summary_validation_version": SUMMARY_VALIDATION_VERSION,
            "condition": condition,
            "summary_mode": mode,
            "summary_text": text,
            "shared_base_summary": base,
            "shared_base_sha256": hashlib.sha256(base.encode("utf-8")).hexdigest(),
            "shared_base_fact_count": len(facts),
            "shared_base_facts": facts,
            "candidate_base_fact_count": len(candidate_facts),
            "base_facts_removed_whole_for_budget": candidate_facts[: len(candidate_facts) - len(facts)],
            "summary_token_count": int(token_result.token_count),
            "summary_token_budget": token_budget,
            "token_count_method": getattr(token_result, "method", None),
            "summary_valid": valid,
            "information_policy_status": policy["status"],
            "information_policy_violations": policy["violations"],
            "information_policy_ambiguities": policy["ambiguities"],
            "missing_required_information": policy["missing_required_information"],
            "reference_answer_used_in_construction": False,
            "artificial_padding_used": False,
            "text_truncated": False,
        }
    all_valid = all(row["summary_valid"] for row in artifacts.values())
    reason = None if all_valid else "At least one controlled summary failed information-policy validation"
    return ControlledSummaryResult(artifacts, base, facts, all_valid, reason)
