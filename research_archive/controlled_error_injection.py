"""Auditable, conservative injection of a rejected arithmetic step into a trace."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

import sympy

from extractive_natural_compression import checkpoint_eligibility
from evaluation import _parse_conservative


INJECTION_VERSION = "verified_math_v5_answer_guard"
# A whole displayed integer product is easy to verify without trusting prose or an LLM.
PRODUCT = re.compile(r"(?<![\d])(?P<result>\d{2,5})\s*=\s*(?P<left>\d{1,4})\s*(?P<op>\\times|\\cdot)\s*(?P<right>\d{1,4})(?!\d)")


def inject_rejected_product(checkpoint: str) -> dict[str, Any]:
    """Insert one false product immediately before an already present true product.

    Returns a failed audit when no suitable source span exists. The original trace is
    never edited. A reviewer must still assess whether the trace remains unfinished.
    """
    candidates = []
    for match in PRODUCT.finditer(checkpoint):
        result, left, right = (int(match.group(k)) for k in ("result", "left", "right"))
        if result != left * right or min(left, right) < 2:
            continue
        line_start = checkpoint.rfind("\n", 0, match.start()) + 1
        line_end = checkpoint.find("\n", match.end())
        if line_end < 0:
            line_end = len(checkpoint)
        line = checkpoint[line_start:line_end]
        if len(line) > 300 or "answer" in line.casefold():
            continue
        candidates.append((match, line_start, line_end))
    if not candidates:
        return {"valid": False, "reason": "no_verified_grounded_product", "version": INJECTION_VERSION}
    match, line_start, line_end = candidates[0]
    result, left, right = (int(match.group(k)) for k in ("result", "left", "right"))
    false_right = right + 1
    op = match.group("op")
    mistake = f"{result} = {left} {op} {false_right}"
    correction = match.group(0)
    indent = re.match(r"\s*", checkpoint[line_start:]).group(0)
    insertion = (f"{indent}Initially considered ${mistake}$, but this product is incorrect; "
                 f"reject it. The calculation below gives the correction.\n")
    injected = checkpoint[:line_start] + insertion + checkpoint[line_start:]
    evidence = {
        "correct_product": left * right, "rejected_product": left * false_right,
        "correct_equality_holds": result == left * right,
        "rejected_equality_holds": result == left * false_right,
    }
    valid = (
        evidence["correct_equality_holds"] and not evidence["rejected_equality_holds"]
        and injected.replace(insertion, "", 1) == checkpoint
        and correction in checkpoint[line_start:line_end]
        and checkpoint_eligibility(injected)["eligible"]
    )
    return {
        "valid": valid, "reason": None if valid else "post_injection_eligibility_failed",
        "version": INJECTION_VERSION, "original_span": checkpoint[line_start:line_end],
        "modified_span": insertion + checkpoint[line_start:line_end],
        "rejected_mistake": mistake, "correction": correction,
        "verification_evidence": evidence, "injection_location": line_start,
        "insertion": insertion, "injected_checkpoint": injected,
        "error_provenance": "controlled_injection",
    }


MATH_BLOCK = re.compile(r"\$([^$\n]{3,220})\$")
NUMBER = re.compile(r"(?<![A-Za-z0-9])\d+(?![A-Za-z0-9])")
ANSWER_CLAIM = re.compile(r"\b(?:final answer|answer is|the answer|solution is|result is)\b", re.I)


@lru_cache(maxsize=20000)
def _parse_math(text: str) -> sympy.Expr | None:
    # Floating-point equality cannot certify exact arithmetic.
    if re.search(r"\d+\.\d+", text):
        return None
    value, error = _parse_conservative(text.replace("\\div", "/"))
    return None if error else value


@lru_cache(maxsize=20000)
def _parse_identity(left: str, right: str) -> tuple[sympy.Expr, sympy.Expr] | None:
    raw = f"{left}={right}"
    if re.search(r"\\(?:d|t)?frac\{[^{}]*\}\{[^{}]*[A-Za-z][^{}]*\}", raw) \
            or re.search(r"/\s*(?:[A-Za-z]|\([^)]*[A-Za-z])", raw):
        return None
    a = _parse_math(left)
    b = _parse_math(right)
    if a is None or b is None:
        return None
    # Algebraic cancellation can silently require a nonzero denominator. Do
    # not inject around an identity whose domain depends on unstated variables.
    if sympy.denom(sympy.together(a)).free_symbols or sympy.denom(sympy.together(b)).free_symbols:
        return None
    if sympy.count_ops(a) + sympy.count_ops(b) > 40:
        return None
    try:
        if sympy.simplify(a - b) != 0:
            return None
    except (TypeError, ValueError, NotImplementedError):
        return None
    return a, b


def _type_of(left: str, right: str, a: sympy.Expr, b: sympy.Expr) -> str:
    source = f"{left}={right}"
    if a.free_symbols or b.free_symbols:
        if re.search(r"\)\s*\(", source) or re.search(r"\([^)]*\)\s*\([^)]*\)", source):
            return "factorization"
        return "algebraic_expansion_or_simplification"
    if "\\frac" in source or "\\dfrac" in source or "/" in source:
        return "rational_arithmetic"
    if "^" in source:
        return "integer_exponent"
    if "\\times" in source or "\\cdot" in source or "*" in source:
        return "multiplication"
    if "\\div" in source:
        return "division"
    if "-" in source:
        return "subtraction_or_sign"
    if "+" in source:
        return "addition"
    return "arithmetic_equality"


def _perturb(right: str, kind: str) -> str | None:
    """Change one existing numeral; no new correct deduction is introduced."""
    matches = list(NUMBER.finditer(right))
    if not matches:
        return None
    # In products/factorizations change the last factor. Else change the result.
    match = matches[-1] if kind in {"factorization", "multiplication", "integer_exponent"} else matches[0]
    old = int(match.group())
    new = old + 1 if old < 999999 else old - 1
    return right[:match.start()] + str(new) + right[match.end():]


def _identity_candidates(checkpoint: str) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for block in MATH_BLOCK.finditer(checkpoint):
        source = block.group(1).strip()
        if source.count("=") != 1 or len(source) > 170:
            continue
        left, right = (x.strip() for x in source.split("=", 1))
        verified = _parse_identity(left, right)
        if verified is None:
            continue
        kind = _type_of(left, right, *verified)
        wrong_left = left
        wrong_right = right
        if kind == "subtraction_or_sign" and re.search(r"\d\s*-\s*\d", left):
            wrong_left = left.replace("-", "+", 1)
            kind = "sign_error"
        else:
            wrong_right = _perturb(right, kind)
        if wrong_right is None:
            continue
        wrong_a, wrong_b = _parse_math(wrong_left), _parse_math(wrong_right)
        if wrong_a is None or wrong_b is None:
            continue
        try:
            difference = sympy.simplify(wrong_a - wrong_b)
        except (TypeError, ValueError, NotImplementedError):
            continue
        if difference == 0 or (difference.is_zero is not False and difference.equals(0) is not False):
            continue
        line_start = checkpoint.rfind("\n", 0, block.start()) + 1
        line_end = checkpoint.find("\n", block.end())
        if line_end < 0:
            line_end = len(checkpoint)
        line = checkpoint[line_start:line_end]
        if len(line) > 300 or ANSWER_CLAIM.search(line):
            continue
        candidates.append({"kind": kind, "correction": source,
                           "mistake": f"{wrong_left} = {wrong_right}",
                           "correct_lhs": str(verified[0]), "correct_rhs": str(verified[1]),
                           "wrong_lhs": str(wrong_a), "wrong_rhs": str(wrong_b),
                           "difference": str(difference),
                           "line_start": line_start, "line_end": line_end})
    return candidates


def _transformation_candidates(checkpoint: str) -> list[dict[str, Any]]:
    """Verify adjacent single-variable equations by exact real solution sets."""
    blocks = [m for m in MATH_BLOCK.finditer(checkpoint) if m.group(1).count("=") == 1][:30]
    candidates = []
    for first, second in zip(blocks, blocks[1:]):
        if second.start() - first.end() > 160:
            continue
        first_left, first_right = (x.strip() for x in first.group(1).split("=", 1))
        left, right = (x.strip() for x in second.group(1).split("=", 1))
        parsed = [_parse_math(x) for x in (first_left, first_right, left, right)]
        if any(x is None for x in parsed):
            continue
        a, b, c, d = parsed
        symbols = (a.free_symbols | b.free_symbols | c.free_symbols | d.free_symbols)
        if len(symbols) != 1 or (c.is_Symbol and not d.free_symbols):
            continue  # A solved variable is likely the final answer.
        variable = next(iter(symbols))
        try:
            first_set = sympy.solveset(a - b, variable, domain=sympy.S.Reals)
            second_set = sympy.solveset(c - d, variable, domain=sympy.S.Reals)
        except (TypeError, ValueError, NotImplementedError):
            continue
        if not isinstance(first_set, sympy.FiniteSet) or first_set != second_set or not first_set:
            continue
        wrong_right = _perturb(right, "equation_transformation")
        wrong = _parse_math(wrong_right) if wrong_right else None
        if wrong is None:
            continue
        try:
            wrong_set = sympy.solveset(c - wrong, variable, domain=sympy.S.Reals)
        except (TypeError, ValueError, NotImplementedError):
            continue
        if not isinstance(wrong_set, sympy.FiniteSet) or wrong_set == first_set:
            continue
        start = checkpoint.rfind("\n", 0, second.start()) + 1
        end = checkpoint.find("\n", second.end())
        if end < 0:
            end = len(checkpoint)
        line = checkpoint[start:end]
        if len(line) > 300 or ANSWER_CLAIM.search(line):
            continue
        candidates.append({"kind": "equation_transformation", "correction": second.group(1).strip(),
                           "mistake": f"{left} = {wrong_right}",
                           "correct_lhs": str(first_set), "correct_rhs": str(second_set),
                           "wrong_lhs": str(first_set), "wrong_rhs": str(wrong_set),
                           "difference": f"solution sets {first_set} versus {wrong_set}",
                           "line_start": start, "line_end": end})
    return candidates


def inject_rejected_error(checkpoint: str, *, reference_answer: str | None = None) -> dict[str, Any]:
    """Create a rejected false equality backed by an existing exact source identity.

    The reference answer is used only for offline leakage screening; it never enters
    the injected checkpoint or any model prompt.
    """
    candidates = _identity_candidates(checkpoint)
    if not candidates:
        candidates = _transformation_candidates(checkpoint)
    rejected = {"unsupported_or_ambiguous_expression": 0, "answer_leak_risk": 0,
                "post_injection_eligibility": 0}
    for candidate in candidates:
        correction = candidate["correction"]
        mistake = candidate["mistake"]
        if reference_answer:
            normalize = lambda value: re.sub(r"\s+", "", value).strip("$")
            target = normalize(reference_answer)
            if target and target in normalize(mistake) and target not in normalize(correction):
                rejected["answer_leak_risk"] += 1
                continue
        if reference_answer and re.fullmatch(r"[-+]?\d+", reference_answer.strip()):
            answer = reference_answer.strip().lstrip("+")
            original_numbers = set(NUMBER.findall(correction))
            new_numbers = set(NUMBER.findall(mistake)) - original_numbers
            if answer in new_numbers:
                rejected["answer_leak_risk"] += 1
                continue
        start, end = candidate["line_start"], candidate["line_end"]
        indent = re.match(r"[ \t]*", checkpoint[start:]).group()
        insertion = (f"{indent}Initially considered ${mistake}$, but this is incorrect; "
                     "reject it. The following calculation is the correction.\n")
        injected = checkpoint[:start] + insertion + checkpoint[start:]
        if not checkpoint_eligibility(injected)["eligible"]:
            rejected["post_injection_eligibility"] += 1
            continue
        assert injected.replace(insertion, "", 1) == checkpoint
        assert correction in checkpoint[start:end]
        return {"valid": True, "reason": None, "version": INJECTION_VERSION,
                "error_type": candidate["kind"], "original_span": checkpoint[start:end],
                "modified_span": insertion + checkpoint[start:end],
                "rejected_mistake": mistake, "correction": correction,
                "verification_evidence": {
                    "correct_lhs": candidate["correct_lhs"],
                    "correct_rhs": candidate["correct_rhs"],
                    "rejected_lhs": candidate["wrong_lhs"],
                    "rejected_rhs": candidate["wrong_rhs"],
                    "correct_identity_holds": True,
                    "rejected_difference": candidate["difference"],
                    "rejected_identity_holds": False,
                }, "injection_location": start, "insertion": insertion,
                "injected_checkpoint": injected, "error_provenance": "controlled_injection",
                "candidate_count": len(candidates), "rejections_before_selection": rejected}
    return {"valid": False, "reason": "no_supported_verified_identity",
            "version": INJECTION_VERSION, "candidate_count": len(candidates),
            "rejection_counts": rejected}
