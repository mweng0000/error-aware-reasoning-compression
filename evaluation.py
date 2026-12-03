"""Conservative final-answer evaluation and aggregate metric calculation."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from statistics import mean
from typing import Any, Iterable

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)


TRANSFORMATIONS = standard_transformations + (convert_xor, implicit_multiplication_application)
UNSUPPORTED_PATTERN = re.compile(r"[{},]|\\(?:begin|end|text|mathrm|operatorname|left|right)")
EVALUATION_VERSION = "answer_evaluation_v3_mixed_fraction_hour_suffix"
COMPLETE_MIXED_FRACTION = re.compile(
    r"\s*([+-]?)\s*(\d+)\s*\\frac\{\s*(\d+)\s*\}\{\s*(\d+)\s*\}\s*"
)


@dataclass(frozen=True)
class EvaluationResult:
    extracted_answer: str | None
    correctness: str
    evaluation_method: str | None
    unknown_reason: str | None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_boxed_answer(text: str) -> str | None:
    """Return the last balanced ``\boxed{...}`` value, including nested braces."""

    marker = "\\boxed{"
    answers: list[str] = []
    search_from = 0
    while True:
        start = text.find(marker, search_from)
        if start < 0:
            break
        content_start = start + len(marker)
        depth = 1
        index = content_start
        while index < len(text) and depth:
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
            index += 1
        if depth == 0:
            candidate = text[content_start : index - 1].strip()
            if candidate:
                answers.append(candidate)
            search_from = index
        else:
            break
    return answers[-1] if answers else None


def evaluate_answer(
    final_response: str,
    reference_answer: str,
    truncated: bool = False,
) -> EvaluationResult:
    extracted = extract_boxed_answer(final_response)
    if extracted is None:
        reason = "Generation reached the token limit before a boxed answer was found" if truncated else (
            "No complete boxed answer was found in the final response"
        )
        return EvaluationResult(None, "unknown", None, reason)

    candidate_normalized = _normalize_text(extracted)
    reference_normalized = _normalize_text(str(reference_answer))
    if candidate_normalized == reference_normalized:
        return EvaluationResult(extracted, "correct", "normalized_exact_match", None)

    candidate_expression, candidate_error = _parse_conservative(extracted)
    reference_expression, reference_error = _parse_conservative(str(reference_answer))
    if candidate_expression is None or reference_expression is None:
        details = "; ".join(item for item in (candidate_error, reference_error) if item)
        return EvaluationResult(
            extracted,
            "unknown",
            None,
            f"Conservative symbolic parser could not grade the answer: {details}",
        )

    try:
        difference = sympy.simplify(candidate_expression - reference_expression)
        if difference == 0:
            return EvaluationResult(extracted, "correct", "sympy_equivalence", None)
        if difference.is_zero is False:
            return EvaluationResult(extracted, "incorrect", "sympy_inequivalence", None)
        equals = candidate_expression.equals(reference_expression)
        if equals is True:
            return EvaluationResult(extracted, "correct", "sympy_equivalence", None)
        if equals is False:
            return EvaluationResult(extracted, "incorrect", "sympy_inequivalence", None)
    except Exception as exc:
        return EvaluationResult(
            extracted, "unknown", None, f"Symbolic comparison failed: {exc}"
        )

    return EvaluationResult(
        extracted,
        "unknown",
        None,
        "SymPy could not establish equivalence or inequivalence",
    )


def _normalize_text(value: str) -> str:
    value = value.strip().strip("$")
    value = _strip_allowed_hour_suffix(value)
    value = _normalize_omitted_leading_zero_decimals(value)
    value = value.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    value = _normalize_complete_mixed_fraction(value)
    value = value.replace("\\,", "").replace("\\!", "")
    value = re.sub(r"\s+", "", value)
    return value.casefold()


def _normalize_omitted_leading_zero_decimals(value: str) -> str:
    """Normalize valid decimal literals such as .5 and -.5 without repairing junk."""

    return re.sub(
        r"(?<![0-9A-Za-z_.])([+-]?)\.(?=\d)",
        lambda match: f"{match.group(1)}0.",
        value,
    )


def _strip_simple_assignment(value: str) -> str:
    parts = value.split("=")
    if len(parts) == 2 and re.fullmatch(r"\s*[A-Za-z][A-Za-z0-9_]*\s*", parts[0]):
        return parts[1]
    return value


def _replace_latex_fractions(value: str) -> str:
    pattern = re.compile(r"\\frac\{([^{}]+)\}\{([^{}]+)\}")
    previous = None
    while value != previous:
        previous = value
        value = pattern.sub(r"((\1)/(\2))", value)
    return value


def _strip_allowed_hour_suffix(value: str) -> str:
    """Remove only a terminal hour unit; unrelated text remains ungradable."""

    match = re.fullmatch(r"\s*(.*?)\s*\\text\{\s*hours?\s*\}\s*", value)
    return match.group(1) if match else value


def _normalize_complete_mixed_fraction(value: str) -> str:
    """Interpret only a complete proper mixed numeral as whole plus fraction."""

    match = COMPLETE_MIXED_FRACTION.fullmatch(value)
    if not match:
        return value
    sign, whole, numerator, denominator = match.groups()
    if not 0 < int(numerator) < int(denominator):
        return value
    return f"{sign}({whole}+({numerator})/({denominator}))"


def _parse_conservative(value: str) -> tuple[sympy.Expr | None, str | None]:
    original = value
    value = value.strip().strip("$")
    value = _strip_simple_assignment(value)
    value = _strip_allowed_hour_suffix(value)
    value = _normalize_omitted_leading_zero_decimals(value)
    value = value.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    mixed = COMPLETE_MIXED_FRACTION.fullmatch(value)
    if mixed and not 0 < int(mixed.group(3)) < int(mixed.group(4)):
        return None, f"invalid mixed numeral in {original!r}"
    value = _normalize_complete_mixed_fraction(value)
    value = _replace_latex_fractions(value)
    value = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", value)
    value = value.replace("\\cdot", "*").replace("\\times", "*")
    value = value.replace("\\pi", "pi").replace("\\%", "/100")
    value = value.replace("%", "/100").replace("−", "-")
    value = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", value)
    value = value.replace("\\,", "").replace("\\!", "")
    if UNSUPPORTED_PATTERN.search(value) or "\\" in value:
        return None, f"unsupported notation in {original!r}"
    # parse_expr ultimately evaluates a transformed Python expression. Model
    # output is untrusted, so admit only a deliberately small math grammar and
    # provide a restricted global namespace below.
    if not re.fullmatch(r"[0-9A-Za-z_+\-*/^().\s]+", value):
        return None, f"unsupported characters in {original!r}"
    if "__" in value or re.search(r"(?<!\d)\.|\.(?!\d)", value):
        return None, f"unsafe or invalid token in {original!r}"
    identifiers = set(re.findall(r"[A-Za-z_]+", value))
    allowed_names = {"sqrt", "pi", "e"}
    if any(name not in allowed_names and not re.fullmatch(r"[A-Za-z]", name) for name in identifiers):
        return None, f"unsupported identifier in {original!r}"
    try:
        expression = parse_expr(
            value,
            transformations=TRANSFORMATIONS,
            local_dict={"pi": sympy.pi, "e": sympy.E},
            global_dict={
                "Integer": sympy.Integer,
                "Float": sympy.Float,
                "Symbol": sympy.Symbol,
                "sqrt": sympy.sqrt,
                "pi": sympy.pi,
                "E": sympy.E,
            },
            evaluate=True,
        )
    except Exception as exc:
        # A parser failure makes the answer ungradable; it must not stop the run.
        return None, f"could not parse {original!r}: {exc}"
    if not isinstance(expression, sympy.Expr):
        return None, f"{original!r} did not parse as a scalar expression"
    return expression, None


def aggregate_metrics(records: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Calculate metrics solely from records already saved to JSONL."""

    rows = list(records)
    counts = {status: 0 for status in ("correct", "incorrect", "unknown")}
    for row in rows:
        status = row.get("correctness", "unknown")
        counts[status if status in counts else "unknown"] += 1
    definitively_graded = counts["correct"] + counts["incorrect"]

    completion_tokens = _numeric_values(rows, "completion_tokens")
    reasoning_lengths = _numeric_values(rows, "reasoning_char_count")
    inference_times = _numeric_values(rows, "request_elapsed_seconds")
    item_times = _numeric_values(rows, "item_wall_clock_seconds")

    return {
        "total_attempted_problems": len(rows),
        "correct_answers": counts["correct"],
        "incorrect_answers": counts["incorrect"],
        "unknown_evaluations": counts["unknown"],
        "api_failures": sum(row.get("run_status") == "api_failure" for row in rows),
        "accuracy_over_definitively_graded": (
            counts["correct"] / definitively_graded if definitively_graded else None
        ),
        "conservative_accuracy_unknown_as_not_correct": (
            counts["correct"] / len(rows) if rows else None
        ),
        "average_generated_tokens": _safe_mean(completion_tokens),
        "average_reasoning_length": _safe_mean(reasoning_lengths),
        "reasoning_length_unit": "characters",
        "average_inference_time_seconds": _safe_mean(inference_times),
        "total_experiment_wall_clock_seconds": sum(item_times),
        "metrics_notes": {
            "averages": "Averages omit missing measurements.",
            "total_experiment_wall_clock": (
                "Sum of per-problem orchestration wall time, preserving meaning across resumed runs."
            ),
        },
    }


def _numeric_values(records: list[dict[str, Any]], key: str) -> list[float]:
    return [float(row[key]) for row in records if isinstance(row.get(key), (int, float))]


def _safe_mean(values: list[float]) -> float | None:
    return mean(values) if values else None
