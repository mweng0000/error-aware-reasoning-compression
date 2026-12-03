"""Phase 5 final-answer pass/fail grading; conceptual errors are reviewed elsewhere."""
from __future__ import annotations

import re
from pathlib import Path

from evaluation import evaluate_answer, extract_boxed_answer

VERSION = "phase5_binary_answer_v2"
REVIEW_PATH = Path(__file__).with_name("unknown_review_v1.json")
UNITS = {
    "hour": r"\bhours?\b", "hours": r"\bhours?\b",
    "minute": r"\bminutes?\b", "minutes": r"\bminutes?\b",
    "km": r"\bkm\b|\bkilomet(?:er|re)s?\b",
    "kilometers": r"\bkm\b|\bkilometers?\b",
    "miles": r"\bmiles?\b",
    "points": r"\bpoints?\b|\bscores?\b",
    "square units": r"\barea\b|\bsquare units\b",
}


def _clean(value: str) -> str:
    value = value.strip().strip("* ").strip()
    if value.startswith("$") and value.endswith("$"):
        value = value[1:-1].strip()
    value = value.rstrip(". ").strip()
    mixed = re.fullmatch(r"([+-]?)(\d+)\s+(\d+)\s*/\s*(\d+)", value)
    if mixed and 0 < int(mixed.group(3)) < int(mixed.group(4)):
        sign, whole, numerator, denominator = mixed.groups()
        return f"{sign}({whole}+{numerator}/{denominator})"
    return value


def _strip_appropriate_unit(candidate: str, question: str) -> str:
    for unit, requested_pattern in UNITS.items():
        suffix = r"\s+(?:\\text\{\s*" + re.escape(unit) + r"\s*\}|" + re.escape(unit) + r")\s*$"
        if re.search(requested_pattern, question, re.IGNORECASE) and re.search(suffix, candidate, re.IGNORECASE):
            return re.sub(suffix, "", candidate, flags=re.IGNORECASE)
    return candidate


def extract_final(text: str) -> tuple[str | None, str | None]:
    """Use a final marker or a terminal standalone expression, never reference matching."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    markers = re.compile(r"(?i)^(?:\*\*)?final answer(?:\*\*)?\s*(?::|=|is)\s*(.+)$")
    for line in reversed(lines):
        match = markers.match(line)
        if match:
            candidate = _clean(match.group(1))
            nested_box = extract_boxed_answer(candidate)
            if nested_box is not None:
                candidate = nested_box
            return (candidate or None), "final_answer_line"
    boxed = extract_boxed_answer(text)
    if boxed is not None:
        index = text.rfind("\\boxed{") + len("\\boxed{")
        depth = 1
        while index < len(text) and depth:
            depth += (text[index] == "{") - (text[index] == "}")
            index += 1
        later = text[index:]
        if re.search(r"(?i)\b(?:wait|wrong|incorrect|reconsider|not the answer)\b", later):
            return None, "boxed_answer_later_questioned"
        return boxed, "boxed"
    prose = list(re.finditer(r"(?i)\b(?:so\s+)?the answer is\s+(\$[^$]+\$|"
                            r"[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:/\d+)?(?:\s*\\text\{[^{}]+\})?)",
                            text))
    if prose:
        candidates = {_clean(match.group(1)) for match in prose}
        if len(candidates) == 1:
            return candidates.pop(), "explicit_answer_prose"
        return None, "ambiguous_explicit_answers"
    if lines:
        last = _clean(lines[-1])
        if re.fullmatch(r"[+\-]?(?:\d+(?:\.\d+)?|\.\d+)(?:/\d+)?(?:\s*\\text\{\s*hours?\s*\})?", last):
            return last, "terminal_expression"
        if re.fullmatch(r"[\d+\-*/^().{}\\\sA-Za-z]+", last) and ("\\frac{" in last or "\\sqrt{" in last):
            return last, "terminal_expression"
    return None, None


def grade_response(response: dict | None, reference: str, question: str = "",
                   reviewed: dict | None = None) -> dict:
    if response is None:
        return {"score": "FAIL", "failure_category": "inference_failure",
                "final_answer": None, "method": None}
    truncated = bool(response.get("truncated"))
    text = response.get("final_content") or ""
    if reviewed is not None:
        evidence = reviewed["evidence"]
        if evidence not in text:
            raise ValueError("Reviewed final-answer excerpt is absent from the saved response")
        candidate, method = reviewed["answer"], "reviewed_unboxed_excerpt"
    else:
        candidate, method = extract_final(text)
    if truncated and reviewed is None and method == "terminal_expression":
        # A bare number at the token boundary may be a working value.
        candidate = None
    if candidate is None:
        category = ("extraction_or_parsing_failure" if method in {"ambiguous_explicit_answers", "boxed_answer_later_questioned"} else
                    "truncated_without_correct_final_answer" if truncated else "missing_final_answer")
        return {"score": "FAIL", "failure_category": category,
                "final_answer": None, "method": method}
    # Strip only an appropriate terminal unit that is grounded in the question.
    candidate_for_math = _strip_appropriate_unit(_clean(candidate), question)
    if candidate_for_math == candidate and re.search(
        r"(?i)\s+(?:\\text\{\s*(?:hours?|minutes?|km|kilometers?|miles?|points?|square units)\s*\}|"
        r"hours?|minutes?|km|kilometers?|miles?|points?|square units)\s*$", candidate
    ):
        return {"score": "FAIL", "failure_category": "extraction_or_parsing_failure",
                "final_answer": candidate, "method": method,
                "parser_note": "unit is not grounded in the question"}
    symbolic = evaluate_answer("\\boxed{" + candidate_for_math + "}", reference)
    if symbolic.correctness == "correct":
        score, category = "PASS", None
    elif symbolic.correctness == "incorrect":
        score, category = "FAIL", "incorrect_mathematical_answer"
    else:
        score, category = "FAIL", "extraction_or_parsing_failure"
    return {"score": score, "failure_category": category,
            "final_answer": candidate, "method": method,
            "equivalence_method": symbolic.evaluation_method,
            "parser_note": symbolic.unknown_reason}
