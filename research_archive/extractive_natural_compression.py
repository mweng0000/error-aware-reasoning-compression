"""Deterministic extractive compression for natural mathematical checkpoints."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from typing import Any, Literal

from evaluation import extract_boxed_answer


EXTRACTIVE_VERSION = "natural_extractive_v7_planning_meta"
SEGMENTATION_VERSION = "line_sentence_blocks_v4_planning_meta"
RANKING_VERSION = "shared_relevance_error_bonus_v2_contextual"
ERROR_WEIGHT = 4.0

Policy = Literal["standard", "error_aware"]

META_RE = re.compile(
    r"(?:thinking process|analy[sz]e the request|prompt version|constraint check|"
    r"reviewing against constraints|final polish|constructing the (?:text|response)|"
    r"drafting the (?:reasoning|response)|mental draft|output format|persona|the user wants|"
    r"\*{0,2}(?:style|input problem|constraint\s*\d*|key steps|problem)\s*:\*{0,2}|"
    r"if [^\n]{0,24}mistake is noticed|if (?:i|you) (?:notice|noticed) a mistake|"
    r"no (?:obvious )?mistakes? to correct|do not invent a mistake|"
    r"the (?:prompt|instruction) says|the prompt asks|i need to ensure i don['’]?t|"
    r"self-correction (?:during drafting|on mistake)|check for .{0,30}requirements|"
    r"initial assessment.{0,20}strategy|step-by-step calculation \(mental draft\)|"
    r"i (?:must|should) (?:not )?(?:give|provide|state).{0,35}final answer|"
    r"stop after meaningful partial progress|partial reasoning trace requirements)", re.I,
)
ERROR_RE = re.compile(
    r"\b(?:mistake|incorrect|wrong|error|correction|corrected|reject(?:ed)?|invalid|"
    r"does not work|cannot be)\b", re.I,
)
PROGRESS_RE = re.compile(
    r"\b(?:let|equation|formula|substitut|simplif|factor|combine|derive|implies|"
    r"therefore|thus|hence|so|calculate|solve|gcd|congruen|probability|remaining|"
    r"next step|need to|we have|gives|equals)\b", re.I,
)
MATH_RE = re.compile(r"(?:\$|\\[A-Za-z]+|[=<>^]|\d|\bmod\b|\bdiv\b)", re.I)
PLAN_RE = re.compile(r"^\s*(?:[*-]\s*)?(?:\*{0,2})?(?:Goal|Step\s+\d+)\s*:\s*", re.I)
COMPLETION_RE = re.compile(
    r"(?:\bfinal\s+answer\s*(?:is|=)|\b(?:answer|solution)\s+is\b|"
    r"\binterval notation\s*:|"
    r"\b(?:thus|therefore)\b[^\n.]{0,100}\b(?:equals|is)\b)", re.I,
)
SUPPRESSED_ANSWER_RE = re.compile(
    r"(?:=\s*[-+]?\d+(?:\.\d+)?[^\n]{0,100}(?:shouldn['’]?t|should not|"
    r"must not)[^\n]{0,45}(?:answer|final)|"
    r"\bso\s+\$?[A-Za-z]\s*=\s*[-+]?\d+(?:\.\d+)?(?:[^\n]{0,40}\\pmod)?|"
    r"\bso\s+\$?[A-Za-z]\s*=\s*[-+]?\d+[^\n]{0,80}\b(?:verify|inverse|answer)\b)",
    re.I,
)
CROSSLINE_SUPPRESSED_RE = re.compile(
    r"=\s*[-+]?\d+(?:\.\d+)?[\s\S]{0,140}(?:should not|must not|shouldn.{0,4}t)"
    r"[^\n]{0,45}(?:answer|final)", re.I,
)


@dataclass(frozen=True)
class Span:
    span_id: str
    text: str
    source_start: int
    source_end: int
    relevance_score: float
    error_score: float
    is_meta: bool
    dependency_ids: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def fingerprint(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _problem_words(problem: str) -> set[str]:
    return {w.casefold() for w in re.findall(r"[A-Za-z]{4,}", problem)}


def _split_source(checkpoint: str) -> list[tuple[str, int, int]]:
    """Return exact nonempty source spans, splitting only long prose at sentence boundaries."""
    spans: list[tuple[str, int, int]] = []
    offset = 0
    for raw in checkpoint.splitlines(keepends=True):
        line_start = offset
        offset += len(raw)
        stripped = raw.strip()
        if not stripped:
            continue
        leading = len(raw) - len(raw.lstrip())
        start = line_start + leading
        if len(stripped) <= 360 or MATH_RE.search(stripped):
            spans.append((stripped, start, start + len(stripped)))
            continue
        cursor = 0
        for piece in re.split(r"(?<=[.!?])\s+(?=[A-Z])", stripped):
            pos = stripped.find(piece, cursor)
            spans.append((piece, start + pos, start + pos + len(piece)))
            cursor = pos + len(piece)
    return spans


def segment_checkpoint(problem: str, checkpoint: str) -> list[Span]:
    words = _problem_words(problem)
    preliminary: list[dict[str, Any]] = []
    for index, (text, start, end) in enumerate(_split_source(checkpoint)):
        trailing_incomplete = (
            end >= len(checkpoint.rstrip())
            and (bool(re.fullmatch(r"\W*\d+\W*", text))
                 or bool(re.search(r"\b(?:the|a|an|as|of|to|and|or|that|which|where|with|in)\s*$", text, re.I)))
        )
        # Checkpoint models often restate the goal and list future steps. These
        # contain math notation but are not established mathematical progress.
        is_plan = bool(PLAN_RE.search(text)) and ("Goal" in text[:30] or "=" not in text)
        is_meta = bool(META_RE.search(text)) or is_plan or trailing_incomplete
        text_words = {w.casefold() for w in re.findall(r"[A-Za-z]{4,}", text)}
        overlap = len(words & text_words)
        relevance = 0.0
        relevance += 3.0 if MATH_RE.search(text) else 0.0
        relevance += 2.0 if PROGRESS_RE.search(text) else 0.0
        relevance += min(3.0, overlap * 0.6)
        relevance += min(1.0, index / max(1, len(_split_source(checkpoint)) - 1))
        if len(text) < 12:
            relevance -= 2.0
        explicit_errors = len(ERROR_RE.findall(text))
        contextual_revision = bool(
            re.search(r"\?\s*Wait,", text, re.I)
            or re.search(r"\b(?:Wait|Actually),?\b[^\n]{0,100}\b(?:No|but|instead)\b", text, re.I)
            or re.search(r"\bNo,\b", text, re.I)
        ) and bool(MATH_RE.search(text))
        error_score = ((1.0 + explicit_errors) if explicit_errors
                       else (1.0 if contextual_revision else 0.0))
        preliminary.append({
            "span_id": f"s{index:03d}", "text": text, "source_start": start,
            "source_end": end, "relevance_score": relevance,
            "error_score": error_score, "is_meta": is_meta, "dependency_ids": [],
        })
    # An error/revision span and the following mathematical span are an atomic dependency pair.
    usable = [item for item in preliminary if not item["is_meta"]]
    for pos, item in enumerate(usable):
        if item["error_score"] <= 0:
            continue
        for following in usable[pos + 1:pos + 3]:
            if MATH_RE.search(following["text"]):
                item["dependency_ids"].append(following["span_id"])
                following["dependency_ids"].append(item["span_id"])
                break
    return [Span(**{**item, "dependency_ids": tuple(item["dependency_ids"])})
            for item in preliminary]


def checkpoint_eligibility(checkpoint: str) -> dict[str, Any]:
    violations: list[str] = []
    if not checkpoint.strip():
        violations.append("empty_checkpoint")
    if extract_boxed_answer(checkpoint) is not None:
        violations.append("boxed_answer_present")
    spans = segment_checkpoint("", checkpoint)
    mathematical_source = "\n".join(span.text for span in spans if not span.is_meta)
    if COMPLETION_RE.search(mathematical_source):
        violations.append("explicit_answer_claim")
    if SUPPRESSED_ANSWER_RE.search(checkpoint) or CROSSLINE_SUPPRESSED_RE.search(checkpoint):
        violations.append("internally_completed_then_suppressed")
    math_spans = [s for s in spans if not s.is_meta and MATH_RE.search(s.text)]
    if len(math_spans) < 3:
        violations.append("insufficient_mathematical_progress")
    return {"eligible": not violations, "violations": violations,
            "usable_math_span_count": len(math_spans)}


def _closure(span: Span, by_id: dict[str, Span]) -> set[str]:
    result = {span.span_id}
    pending = list(span.dependency_ids)
    while pending:
        item = pending.pop()
        if item in result or item not in by_id:
            continue
        result.add(item)
        pending.extend(by_id[item].dependency_ids)
    return result


def construct_extractive_summary(
    client: Any, problem: str, checkpoint: str, policy: Policy, budget: int,
    error_weight: float = ERROR_WEIGHT,
) -> dict[str, Any]:
    spans = segment_checkpoint(problem, checkpoint)
    candidates = [span for span in spans if not span.is_meta]
    by_id = {span.span_id: span for span in candidates}
    scored = sorted(
        candidates,
        key=lambda span: (
            span.relevance_score + (error_weight * span.error_score if policy == "error_aware" else 0),
            span.relevance_score, -span.source_start,
        ), reverse=True,
    )
    selected: set[str] = set()
    for span in scored:
        proposal = selected | _closure(span, by_id)
        text = "\n".join(by_id[item].text for item in sorted(proposal, key=lambda x: by_id[x].source_start))
        measured = client.count_tokens(text)
        if measured.available and measured.token_count is not None and measured.token_count <= budget:
            selected = proposal
    ordered = [span for span in candidates if span.span_id in selected]
    summary = "\n".join(span.text for span in ordered)
    measured = client.count_tokens(summary)
    selected_error = [span for span in ordered if span.error_score > 0]
    all_error = [span for span in candidates if span.error_score > 0]
    selected_progress = sum(span.relevance_score for span in ordered if span.error_score == 0)
    total_progress = sum(span.relevance_score for span in candidates if span.error_score == 0)
    source_faithful = all(span.text in checkpoint for span in ordered)
    return {
        "artifact_type": "natural_extractive_summary", "version": EXTRACTIVE_VERSION,
        "segmentation_version": SEGMENTATION_VERSION, "ranking_version": RANKING_VERSION,
        "policy": policy, "budget": budget, "error_weight": error_weight,
        "summary_text": summary,
        "summary_token_count": measured.token_count if measured.available else None,
        "token_count_method": measured.method,
        "valid": bool(summary) and measured.available and measured.token_count is not None
                 and measured.token_count <= budget and source_faithful,
        "source_faithful": source_faithful,
        "selected_span_ids": [span.span_id for span in ordered],
        "omitted_span_ids": [span.span_id for span in candidates if span.span_id not in selected],
        "selected_spans": [span.as_dict() for span in ordered],
        "all_spans": [span.as_dict() for span in spans],
        "error_spans_retained": len(selected_error), "error_spans_total": len(all_error),
        "correct_progress_retention_proxy": selected_progress / total_progress if total_progress else None,
        "compression_ratio": None,
    }


def diagnose_extractive_ranking(
    client: Any, problem: str, checkpoint: str, policy: Policy, budget: int,
    error_weight: float = ERROR_WEIGHT,
) -> dict[str, Any]:
    """Replay the production selector and expose scores, closure, and budget decisions."""
    spans = segment_checkpoint(problem, checkpoint)
    candidates = [s for s in spans if not s.is_meta]
    by_id = {s.span_id: s for s in candidates}
    order = sorted(candidates, key=lambda s: (
        s.relevance_score + (error_weight * s.error_score if policy == "error_aware" else 0),
        s.relevance_score, -s.source_start), reverse=True)
    selected: set[str] = set()
    rows = []
    for rank, span in enumerate(order, 1):
        closure = _closure(span, by_id)
        proposal = selected | closure
        text = "\n".join(by_id[k].text for k in sorted(proposal, key=lambda k: by_id[k].source_start))
        measurement = client.count_tokens(text)
        accepted = bool(measurement.available and measurement.token_count is not None
                        and measurement.token_count <= budget)
        rows.append({"rank": rank, "span_id": span.span_id, "text": span.text,
                     "relevance_score": span.relevance_score, "error_score": span.error_score,
                     "weighted_score": span.relevance_score + (
                         error_weight * span.error_score if policy == "error_aware" else 0),
                     "dependency_closure": sorted(closure),
                     "proposal_tokens": measurement.token_count, "accepted": accepted})
        if accepted:
            selected = proposal
    return {"policy": policy, "budget": budget, "error_weight": error_weight,
            "ranking": rows, "selected_span_ids": [s.span_id for s in candidates if s.span_id in selected]}
