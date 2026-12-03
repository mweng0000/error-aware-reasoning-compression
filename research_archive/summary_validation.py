"""Conservative mathematical and intent-aware validation for Stage 2 summaries."""

from __future__ import annotations

import re
from typing import Any, Literal

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)


SUMMARY_VALIDATION_VERSION = "summary_policy_v7_embedded_decimal_results"
TRANSFORMATIONS = standard_transformations + (
    convert_xor,
    implicit_multiplication_application,
)

REJECTION_CUES = re.compile(
    r"\b(reject(?:ed)?|incorrect(?:ly)?|wrong|mistake|error|invalid|false|"
    r"corrected\s+from|rather\s+than|not\s+equal)\b",
    re.IGNORECASE,
)
AMBIGUITY_CUES = re.compile(
    r"\b(maybe|perhaps|possibly|consider|check\s+whether|unclear|might)\b|\?",
    re.IGNORECASE,
)
ERROR_HISTORY_CUES = re.compile(
    r"\b(corrected\s+from|(?:previous(?:ly)?|earlier|initial(?:ly)?|old)"
    r".{0,50}(?:wrong|incorrect|mistake|error)|first\s+(?:approach|attempt)"
    r".{0,30}(?:wrong|incorrect|failed))\b",
    re.IGNORECASE | re.DOTALL,
)
RESULT_CONTEXT_CUES = re.compile(
    r"\b(sum|product|quotient|difference|square|percent|percentage|quarter|"
    r"divid(?:e|ed|ing)|subtract(?:ed|ing)?|add(?:ed|ing)?|multipl(?:y|ied|ying)|"
    r"equal(?:s|ed)?|results?|value|yield(?:s|ed)?|calculation|calc|decimal|"
    r"conclud(?:e|es|ed|ing)|final\s+answer|plac(?:e|es|ed|ing)|shift(?:s|ed|ing)?|"
    r"correct(?:ion|ed)?|"
    r"fix|verified|establish(?:ed|ing)?)\b",
    re.IGNORECASE,
)
PAST_REFERENCE_CUES = re.compile(
    r"\b(prior reasoning|prior state|working notes?|earlier|previous(?:ly)?|"
    r"initial(?:ly)?|old|past|former|I wrote|had written|was written)\b",
    re.IGNORECASE,
)
PROGRESS_CUES = re.compile(
    r"\b(established|current|next|approach|continue|substitut(?:e|ing)|"
    r"simplif(?:y|ied|ying)|solve|derive|rewrite|convert|multiply|divide|"
    r"denominator|numerator|factor|equation|calculation|percent(?:age)?|"
    r"add(?:s|ed|ing)?|give(?:s|n)?|equal(?:s|ed)?|therefore|hence|"
    r"yield(?:s|ed)?|correct(?:ion|ed)?)\b",
    re.IGNORECASE,
)


def normalize_math_notation(value: str) -> str:
    """Normalize a deliberately small set of equivalent display notations."""

    replacements = {
        "\u00d7": "*",  # multiplication sign
        "\u00c3\u2014": "*",  # common UTF-8/Windows mojibake for multiplication
        "\u00c3\u0097": "*",  # Latin-1 mojibake variant
        "\u00b7": "*",  # middle dot
        "\u00c2\u00b7": "*",  # mojibake middle dot
        "\u2212": "-",  # mathematical minus
        "\u00e2\u02c6\u2019": "-",  # common mojibake minus
        "\\times": "*",
        "\\cdot": "*",
        "\\left": "",
        "\\right": "",
        "\\,": "",
        "\\!": "",
    }
    for old, new in replacements.items():
        value = value.replace(old, new)
    value = re.sub(
        r"(?<![0-9A-Za-z_.])([+-]?)\.(?=\d)",
        lambda match: f"{match.group(1)}0.",
        value,
    )
    return value


def parse_safe_expression(value: str) -> tuple[sympy.Expr | None, str | None]:
    """Parse only a small scalar-mathematics grammar without unrestricted eval."""

    original = value
    value = normalize_math_notation(value).strip().strip("$`")
    value = value.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    fraction_pattern = re.compile(r"\\frac\{([^{}]+)\}\{([^{}]+)\}")
    previous = None
    while value != previous:
        previous = value
        value = fraction_pattern.sub(r"((\1)/(\2))", value)
    value = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", value)
    value = value.replace("\\pi", "pi")
    value = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", value)
    if "\\" in value or not re.fullmatch(r"[0-9A-Za-z_+\-*/^().\s]+", value):
        return None, f"unsupported notation in {original!r}"
    if "__" in value or re.search(r"(?<!\d)\.|\.(?!\d)", value):
        return None, f"unsafe or invalid token in {original!r}"
    identifiers = set(re.findall(r"[A-Za-z_]+", value))
    if any(
        name not in {"sqrt", "pi", "e"} and not re.fullmatch(r"[A-Za-z]", name)
        for name in identifiers
    ):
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
        return None, f"could not parse {original!r}: {exc}"
    if not isinstance(expression, sympy.Expr):
        return None, f"{original!r} is not a scalar expression"
    return expression, None


def parse_safe_equation(
    value: str,
) -> tuple[tuple[sympy.Expr, sympy.Expr] | None, str | None]:
    cleaned = normalize_math_notation(value).strip().strip("`$").rstrip(".;,")
    math_spans = re.findall(r"\$([^$]+)\$|\\\((.+?)\\\)", cleaned, re.DOTALL)
    for dollar_span, paren_span in math_spans:
        candidate = dollar_span or paren_span
        if candidate.count("=") == 1:
            cleaned = candidate.strip()
            break
    if cleaned.count("=") != 1:
        return None, "expected exactly one equality"
    left_text, right_text = cleaned.split("=", maxsplit=1)
    left, left_error = parse_safe_expression(left_text)
    right, right_error = parse_safe_expression(right_text)
    if left is None or right is None:
        return None, f"left: {left_error}; right: {right_error}"
    return (left, right), None


def expressions_equivalent(left: sympy.Expr, right: sympy.Expr) -> bool:
    try:
        difference = sympy.simplify(left - right)
        if difference == 0 or difference.is_zero is True:
            return True
        return left.equals(right) is True
    except Exception:
        return False


def equations_equivalent(
    first: tuple[sympy.Expr, sympy.Expr],
    second: tuple[sympy.Expr, sympy.Expr],
) -> bool:
    """Match the same equality, including safely scaled algebraic forms."""

    direct = expressions_equivalent(first[0], second[0]) and expressions_equivalent(
        first[1], second[1]
    )
    swapped = expressions_equivalent(first[0], second[1]) and expressions_equivalent(
        first[1], second[0]
    )
    if direct or swapped:
        return True
    first_difference = sympy.simplify(first[0] - first[1])
    second_difference = sympy.simplify(second[0] - second[1])
    symbols = first_difference.free_symbols.union(second_difference.free_symbols)
    if not symbols or first_difference.free_symbols != second_difference.free_symbols:
        return False
    try:
        ratio = sympy.simplify(first_difference / second_difference)
        return not ratio.free_symbols and ratio.is_zero is False
    except Exception:
        return False


_MATH_FRAGMENT = r"[0-9A-Za-z().^*/+\-]+(?:\s*[+*/^()\-]\s*[0-9A-Za-z().^*/+\-]+)*"
_PLAIN_EQUATION = re.compile(
    rf"(?P<left>{_MATH_FRAGMENT})\s*=\s*(?P<right>{_MATH_FRAGMENT})"
)
_SUBTRACTION_PROSE = re.compile(
    rf"subtract(?:ing)?\s+(?P<sub>{_MATH_FRAGMENT})\s+from\s+"
    rf"(?P<base>{_MATH_FRAGMENT})\s+(?:gives?|yields?|equals?)\s+"
    rf"(?P<result>{_MATH_FRAGMENT})",
    re.IGNORECASE,
)


def extract_equations(text: str) -> list[dict[str, Any]]:
    """Extract conservative explicit/prose equalities and preserve source spans."""

    normalized = normalize_math_notation(text)
    found: list[dict[str, Any]] = []
    occupied: list[tuple[int, int]] = []
    math_span_pattern = re.compile(r"\$([^$\n]*=[^$\n]*)\$|\\\(([^\n]*=[^\n]*)\\\)")
    for match in math_span_pattern.finditer(normalized):
        raw = match.group(1) or match.group(2)
        equation, error = parse_safe_equation(raw)
        if equation is None:
            continue
        found.append(
            {
                "start": match.start(),
                "end": match.end(),
                "text": match.group(0).strip(),
                "equation": equation,
                "parse_error": error,
                "source": "delimited_math_equality",
            }
        )
        occupied.append((match.start(), match.end()))
    for match in _PLAIN_EQUATION.finditer(normalized):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        raw = f"{match.group('left')}={match.group('right')}"
        # Labels such as ``(False)`` and ``(Verified True)`` describe the
        # equality; they are not mathematical factors on its right side.
        raw = re.sub(
            r"\s*\((?:false|true|wrong|incorrect|verified(?:\s+true)?)\)\s*$",
            "",
            raw,
            flags=re.IGNORECASE,
        )
        equation, error = parse_safe_equation(raw)
        if equation is None:
            continue
        found.append(
            {
                "start": match.start(),
                "end": match.end(),
                "text": match.group(0).strip(),
                "equation": equation,
                "parse_error": error,
                "source": "explicit_equality",
            }
        )
        occupied.append((match.start(), match.end()))
    for match in _SUBTRACTION_PROSE.finditer(normalized):
        if any(start <= match.start() < end for start, end in occupied):
            continue
        raw = f"{match.group('base')}-{match.group('sub')}={match.group('result')}"
        equation, error = parse_safe_equation(raw)
        if equation is None:
            continue
        found.append(
            {
                "start": match.start(),
                "end": match.end(),
                "text": match.group(0).strip(),
                "equation": equation,
                "parse_error": error,
                "source": "subtraction_prose",
            }
        )
    return sorted(found, key=lambda item: int(item["start"]))


def classify_mention_intent(text: str, start: int, end: int) -> str:
    left_limit = max(0, start - 120)
    right_limit = min(len(text), end + 120)
    left_context = text[left_limit:start]
    right_context = text[end:right_limit]
    left_boundary = max(
        (left_context.rfind(mark) for mark in (".", ";", "\n", "?")),
        default=-1,
    )
    right_positions = [
        position
        for position in (right_context.find(mark) for mark in (".", ";", "\n", "?"))
        if position >= 0
    ]
    local_left = left_context[left_boundary + 1 :]
    local_right = right_context[: min(right_positions) if right_positions else None]
    context = local_left + text[start:end] + local_right
    if REJECTION_CUES.search(context):
        return "rejected"
    if AMBIGUITY_CUES.search(context):
        return "ambiguous"
    return "adopted"


def _extended_mention_context(text: str, start: int, end: int) -> str:
    """Return enough surrounding text to distinguish a quoted past step."""

    return text[max(0, start - 220) : min(len(text), end + 220)]


def find_equation_mentions(text: str, target_text: str) -> dict[str, Any]:
    target, parse_error = parse_safe_equation(target_text)
    if target is None:
        return {"supported": False, "parse_error": parse_error, "mentions": []}
    mentions: list[dict[str, Any]] = []
    for extracted in extract_equations(text):
        if not equations_equivalent(extracted["equation"], target):
            continue
        mentions.append(
            {
                "excerpt": extracted["text"],
                "source": extracted["source"],
                "intent": classify_mention_intent(
                    normalize_math_notation(text), extracted["start"], extracted["end"]
                ),
                "historical_reference": bool(
                    PAST_REFERENCE_CUES.search(
                        _extended_mention_context(
                            normalize_math_notation(text),
                            extracted["start"],
                            extracted["end"],
                        )
                    )
                ),
            }
        )
    return {"supported": True, "parse_error": None, "mentions": mentions}


def find_result_mentions(text: str, target_text: str) -> dict[str, Any]:
    """Match a ground numeric result stated in equivalent mathematical prose.

    This deliberately requires arithmetic language near the number.  It lets
    ``the verified sum is 45`` represent ``12+15+18=45`` without treating an
    unrelated occurrence of 45 as preservation of that fact.
    """

    target, parse_error = parse_safe_equation(target_text)
    if target is None:
        return {"supported": False, "parse_error": parse_error, "mentions": []}
    result = target[1]
    if result.free_symbols or result.is_number is not True:
        return {
            "supported": False,
            "parse_error": "target right-hand side is not a ground numeric result",
            "mentions": [],
        }
    normalized = normalize_math_notation(text)
    mentions: list[dict[str, Any]] = []
    number_pattern = re.compile(
        r"(?<![0-9A-Za-z_.])-?(?:\d+(?:\.\d+)?|\.\d+)(?:/\d+)?"
        r"(?![0-9A-Za-z_]|\.\d)"
    )
    for match in number_pattern.finditer(normalized):
        value, _ = parse_safe_expression(match.group(0))
        if value is None or not expressions_equivalent(value, result):
            continue
        context = normalized[
            max(0, match.start() - 100) : min(len(normalized), match.end() + 100)
        ]
        if not RESULT_CONTEXT_CUES.search(context):
            continue
        mentions.append(
            {
                "excerpt": context.strip(),
                "source": "ground_result_in_math_context",
                "intent": classify_mention_intent(normalized, match.start(), match.end()),
                "historical_reference": bool(PAST_REFERENCE_CUES.search(context)),
            }
        )
    return {"supported": True, "parse_error": None, "mentions": mentions}


def find_bare_result_mention(text: str, target_text: str) -> dict[str, Any]:
    """Match a summary that consists only of a target equality's numeric result."""

    target, parse_error = parse_safe_equation(target_text)
    if target is None:
        return {"supported": False, "parse_error": parse_error, "mentions": []}
    result = target[1]
    if result.free_symbols or result.is_number is not True:
        return {
            "supported": False,
            "parse_error": "target right-hand side is not a ground numeric result",
            "mentions": [],
        }
    cleaned = text.strip().strip("`$ ").rstrip(".;,")
    expression, expression_error = parse_safe_expression(cleaned)
    if expression is None:
        return {"supported": True, "parse_error": expression_error, "mentions": []}
    mentions = []
    if expressions_equivalent(expression, result):
        mentions.append(
            {
                "excerpt": text.strip(),
                "source": "bare_numeric_summary",
                "intent": "adopted",
                "historical_reference": False,
            }
        )
    return {"supported": True, "parse_error": None, "mentions": mentions}


def _has_useful_reasoning_progress(summary: str) -> bool:
    """Reject scalar/answer-only outputs while allowing compact mathematical notes."""

    stripped = summary.strip()
    if not stripped:
        return False
    cleaned = stripped.strip("`$ ").rstrip(".;,")
    bare_expression, _ = parse_safe_expression(cleaned)
    if bare_expression is not None:
        return False
    equations = extract_equations(stripped)
    word_count = len(re.findall(r"[A-Za-z]+", stripped))
    has_progress_cue = bool(PROGRESS_CUES.search(stripped))
    if equations:
        return has_progress_cue or word_count >= 4
    return has_progress_cue and word_count >= 6


def _historical_bad_result_reference(summary: str, bad_step: str) -> bool:
    """Detect explicit error history without rejecting an isolated shared number."""

    if not ERROR_HISTORY_CUES.search(summary):
        return False
    equation, _ = parse_safe_equation(bad_step)
    if equation is None or equation[1].free_symbols:
        return False
    bad_result = str(equation[1])
    result_pattern = rf"(?<![0-9A-Za-z]){re.escape(bad_result)}(?![0-9A-Za-z])"
    for match in re.finditer(result_pattern, summary):
        context = summary[max(0, match.start() - 60) : min(len(summary), match.end() + 60)]
        if ERROR_HISTORY_CUES.search(context) and REJECTION_CUES.search(context):
            return True
    return False


def validate_information_policy(
    summary: str,
    mode: Literal["standard", "error_aware", "correction_only"],
    candidate_outcomes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Return valid/invalid/ambiguous plus auditable mathematical evidence."""

    verified = [
        row for row in candidate_outcomes if row.get("verification_status") == "verified"
    ]
    violations: list[str] = []
    ambiguities: list[str] = []
    missing: list[str] = []
    evidence: list[dict[str, Any]] = []

    for error in verified:
        error_id = str(error.get("candidate_error_id", "unknown"))
        validated_correction = str(
            error.get("validated_correction")
            or error.get("proposed_correction", "")
        )
        bad = find_equation_mentions(
            summary, str(error.get("claimed_incorrect_step", ""))
        )
        bad_result = find_result_mentions(
            summary, str(error.get("claimed_incorrect_step", ""))
        )
        bare_bad_result = find_bare_result_mention(
            summary, str(error.get("claimed_incorrect_step", ""))
        )
        correction = find_equation_mentions(
            summary, validated_correction
        )
        correction_result = find_result_mentions(
            summary, validated_correction
        )
        bad_mentions = list(bad["mentions"])
        rejected_bad_results = [
            item
            for item in bad_result["mentions"]
            if item["intent"] == "rejected"
        ]
        correction_mentions = list(correction["mentions"]) + [
            item
            for item in correction_result["mentions"]
            if item["intent"] == "adopted"
        ]
        evidence.append(
            {
                "candidate_error_id": error_id,
                "bad_step": bad,
                "bad_result_reference": bad_result,
                "bare_bad_result_reference": bare_bad_result,
                "correction": correction,
                "correction_result_reference": correction_result,
            }
        )

        adopted_bad_results = [
            item for item in bad_result["mentions"] if item["intent"] == "adopted"
        ] + list(bare_bad_result["mentions"])

        if mode in {"standard", "correction_only"}:
            if bad_mentions or rejected_bad_results or adopted_bad_results or _historical_bad_result_reference(
                summary, str(error.get("claimed_incorrect_step", ""))
            ):
                violations.append(
                    f"{mode} explicitly preserves verified rejected error {error_id}"
                )
            if mode == "correction_only":
                if not correction["supported"] and not correction_result["supported"]:
                    ambiguities.append(
                        f"Correction {error_id} uses notation unsupported by the validator"
                    )
                elif not correction_mentions:
                    missing.append(f"verified correction {error_id}")
        else:
            all_bad_mentions = bad_mentions + rejected_bad_results + adopted_bad_results
            if not bad["supported"] and not bad_result["supported"]:
                ambiguities.append(
                    f"Rejected step {error_id} uses notation unsupported by the validator"
                )
            elif not all_bad_mentions:
                missing.append(f"verified rejected step {error_id}")
            elif any(item["intent"] == "adopted" for item in all_bad_mentions):
                violations.append(
                    f"Verified rejected step {error_id} is presented as a valid conclusion"
                )
            elif any(item["intent"] == "ambiguous" for item in bad_mentions):
                ambiguities.append(f"Intent of rejected step {error_id} is ambiguous")
            if not correction["supported"] and not correction_result["supported"]:
                ambiguities.append(
                    f"Correction {error_id} uses notation unsupported by the validator"
                )
            elif not correction_mentions:
                missing.append(f"verified correction {error_id}")

    generic_history = bool(ERROR_HISTORY_CUES.search(summary))
    if mode in {"standard", "correction_only"} and generic_history and not violations:
        violations.append(f"{mode} explicitly describes mistake history")

    if not _has_useful_reasoning_progress(summary):
        missing.append("useful mathematical reasoning progress")

    if violations or missing:
        status = "invalid"
    elif ambiguities:
        status = "ambiguous"
    else:
        status = "valid"
    return {
        "validation_version": SUMMARY_VALIDATION_VERSION,
        "status": status,
        "valid": status == "valid",
        "violations": violations,
        "ambiguities": ambiguities,
        "missing_required_information": missing,
        "evidence": evidence,
        "scope_note": (
            "Validation supports equivalent scalar equalities, ground numeric results in "
            "arithmetic prose, exact bare numeric results, compact reasoning-progress "
            "signals, and local intent cues. It requires each verified error and correction "
            "but does not reject a clearly labeled downstream consequence of a verified "
            "error. Unsupported cases remain ambiguous; no LLM judge is used."
        ),
    }
