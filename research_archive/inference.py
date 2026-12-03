"""Client for a llama.cpp OpenAI-compatible chat-completions server."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Any, Callable

import requests

from config import GenerationConfig


class InferenceError(RuntimeError):
    """A server, transport, or response-validation failure."""

    def __init__(
        self,
        message: str,
        elapsed_seconds: float | None = None,
        raw_response: Any = None,
    ) -> None:
        super().__init__(message)
        self.elapsed_seconds = elapsed_seconds
        self.raw_response = raw_response


@dataclass(frozen=True)
class InferenceResult:
    reasoning_content: str | None
    final_content: str
    reasoning_present: bool
    reasoning_status: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    elapsed_seconds: float
    model_id: str
    finish_reason: str | None
    truncated: bool
    raw_response: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TokenCountResult:
    """Result of an optional model-tokenizer request."""

    token_count: int | None
    available: bool
    method: str
    error: str | None
    elapsed_seconds: float | None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ThinkingModeConfig:
    """One explicit per-request strategy for controlling model thinking."""

    name: str
    extra_body: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "extra_body": self.extra_body}


PRIMARY_AUXILIARY_THINKING_MODE = ThinkingModeConfig(
    name="qwen_chat_template_enable_thinking_false",
    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
)
FALLBACK_AUXILIARY_THINKING_MODE = ThinkingModeConfig(
    name="qwen_disable_thinking_plus_llama_reasoning_none",
    extra_body={
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "none",
    },
)
DEFAULT_AUXILIARY_THINKING_MODES = (
    PRIMARY_AUXILIARY_THINKING_MODE,
    FALLBACK_AUXILIARY_THINKING_MODE,
)


@dataclass(frozen=True)
class AuxiliaryAttemptResult:
    attempt_index: int
    thinking_mode: ThinkingModeConfig
    request_options: dict[str, Any]
    inference: InferenceResult | None
    validation_passed: bool
    validation_failure_reason: str | None
    validation_details: dict[str, Any]
    api_error: str | None = None
    api_error_elapsed_seconds: float | None = None
    api_error_raw_response: Any = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "attempt_index": self.attempt_index,
            "thinking_mode": self.thinking_mode.as_dict(),
            "request_options": self.request_options,
            "inference": self.inference.as_dict() if self.inference else None,
            "validation_passed": self.validation_passed,
            "validation_failure_reason": self.validation_failure_reason,
            "validation_details": self.validation_details,
            "api_error": self.api_error,
            "api_error_elapsed_seconds": self.api_error_elapsed_seconds,
            "api_error_raw_response": self.api_error_raw_response,
        }


@dataclass(frozen=True)
class AuxiliaryInferenceResult:
    selected: InferenceResult | None
    selected_attempt_index: int | None
    attempts: tuple[AuxiliaryAttemptResult, ...]
    failure_reason: str | None

    @property
    def succeeded(self) -> bool:
        return self.selected is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            "succeeded": self.succeeded,
            "selected_attempt_index": self.selected_attempt_index,
            "fallback_attempted": len(self.attempts) > 1,
            "fallback_succeeded": self.selected_attempt_index == 1,
            "failure_reason": self.failure_reason,
            "attempts": [attempt.as_dict() for attempt in self.attempts],
        }


AuxiliaryValidator = Callable[
    [InferenceResult], tuple[bool, str | None, dict[str, Any]]
]


class LlamaCppClient:
    """Small synchronous client; callers intentionally issue one request at a time."""

    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.session = requests.Session()

    def discover_model(self, requested_model_id: str | None = None) -> str:
        """Check server availability and return a loaded model ID."""

        url = f"{self.base_url}/v1/models"
        try:
            response = self.session.get(url, timeout=self.timeout_seconds)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            raise InferenceError(f"Could not reach llama.cpp at {url}: {exc}") from exc
        except ValueError as exc:
            raise InferenceError("The /v1/models response was not valid JSON") from exc

        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list) or not data:
            raise InferenceError("The /v1/models response did not contain a loaded model")
        model_ids = [item.get("id") for item in data if isinstance(item, dict)]
        model_ids = [item for item in model_ids if isinstance(item, str) and item]
        if not model_ids:
            raise InferenceError("No valid model ID was present in /v1/models")
        if requested_model_id is not None:
            if requested_model_id not in model_ids:
                raise InferenceError(
                    f"Requested model {requested_model_id!r} is not loaded; available: {model_ids}"
                )
            return requested_model_id
        return model_ids[0]

    def solve(
        self,
        problem: str,
        model_id: str,
        generation: GenerationConfig,
    ) -> InferenceResult:
        prompt = (
            "Solve the following mathematics problem. Show your reasoning carefully. "
            "Put only your final answer inside \\boxed{} in the final response.\n\n"
            f"Problem:\n{problem}"
        )
        return self.chat(
            messages=[{"role": "user", "content": prompt}],
            model_id=model_id,
            generation=generation,
        )

    def chat(
        self,
        messages: list[dict[str, str]],
        model_id: str,
        generation: GenerationConfig,
        extra_body: dict[str, Any] | None = None,
    ) -> InferenceResult:
        """Make one non-streaming chat request and validate its common fields."""

        body: dict[str, Any] = {
            "model": model_id,
            "messages": messages,
            **generation.as_dict(),
        }
        if extra_body:
            protected = {
                "model",
                "messages",
                "temperature",
                "max_tokens",
                "stream",
                "seed",
                "thinking_budget_tokens",
            }
            overlap = protected.intersection(extra_body)
            if overlap:
                raise ValueError(f"extra_body cannot override protected fields: {sorted(overlap)}")
            body.update(extra_body)
        url = f"{self.base_url}/v1/chat/completions"
        started = perf_counter()
        try:
            response = self.session.post(url, json=body, timeout=self.timeout_seconds)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            elapsed = perf_counter() - started
            error_response: Any = None
            if exc.response is not None:
                try:
                    error_response = exc.response.json()
                except ValueError:
                    error_response = exc.response.text
            raise InferenceError(
                f"Chat-completions request failed: {exc}", elapsed, error_response
            ) from exc
        except ValueError as exc:
            elapsed = perf_counter() - started
            raise InferenceError(
                "Chat-completions response was not valid JSON",
                elapsed,
                response.text,
            ) from exc
        elapsed = perf_counter() - started

        try:
            choices = payload["choices"]
            if not isinstance(choices, list) or not choices:
                raise KeyError("choices")
            choice = choices[0]
            message = choice["message"]
            final_content = message.get("content")
            if not isinstance(final_content, str):
                raise TypeError("message.content must be a string")
            raw_reasoning = message.get("reasoning_content")
            if raw_reasoning is not None and not isinstance(raw_reasoning, str):
                raise TypeError("message.reasoning_content must be a string or null")
        except (KeyError, IndexError, TypeError) as exc:
            raise InferenceError(
                f"Malformed chat-completions response: {exc}", elapsed, payload
            ) from exc

        reasoning_present = isinstance(raw_reasoning, str) and bool(raw_reasoning.strip())
        if "reasoning_content" not in message:
            reasoning_status = "field_absent"
        elif raw_reasoning is None:
            reasoning_status = "null"
        elif not raw_reasoning.strip():
            reasoning_status = "empty"
        else:
            reasoning_status = "present"

        usage = payload.get("usage", {})
        if not isinstance(usage, dict):
            usage = {}
        finish_reason = choice.get("finish_reason")
        finish_reason = str(finish_reason) if finish_reason is not None else None
        truncated = finish_reason in {"length", "max_tokens"}

        return InferenceResult(
            reasoning_content=raw_reasoning,
            final_content=final_content,
            reasoning_present=reasoning_present,
            reasoning_status=reasoning_status,
            prompt_tokens=_optional_int(usage.get("prompt_tokens")),
            completion_tokens=_optional_int(usage.get("completion_tokens")),
            total_tokens=_optional_int(usage.get("total_tokens")),
            elapsed_seconds=elapsed,
            model_id=str(payload.get("model") or model_id),
            finish_reason=finish_reason,
            truncated=truncated,
            raw_response=payload,
        )

    def auxiliary_chat(
        self,
        messages: list[dict[str, str]],
        model_id: str,
        generation: GenerationConfig,
        validator: AuxiliaryValidator,
        common_extra_body: dict[str, Any] | None = None,
        thinking_modes: tuple[ThinkingModeConfig, ...] = DEFAULT_AUXILIARY_THINKING_MODES,
    ) -> AuxiliaryInferenceResult:
        """Try one primary non-thinking request and at most one explicit fallback.

        A response is accepted only when thinking was actually absent, content was
        nonempty and untruncated, and the operation-specific validator accepts it.
        Every attempted request and raw API response is retained.
        """

        if not thinking_modes:
            raise ValueError("At least one auxiliary thinking mode is required")
        if len(thinking_modes) > 2:
            raise ValueError("Auxiliary inference permits only one fallback attempt")

        attempts: list[AuxiliaryAttemptResult] = []
        for index, mode in enumerate(thinking_modes):
            request_options = _merge_request_options(
                mode.extra_body, common_extra_body or {}
            )
            try:
                inference = self.chat(
                    messages=messages,
                    model_id=model_id,
                    generation=generation,
                    extra_body=request_options,
                )
            except InferenceError as exc:
                attempts.append(
                    AuxiliaryAttemptResult(
                        attempt_index=index,
                        thinking_mode=mode,
                        request_options=request_options,
                        inference=None,
                        validation_passed=False,
                        validation_failure_reason="Auxiliary API request failed",
                        validation_details={},
                        api_error=str(exc),
                        api_error_elapsed_seconds=exc.elapsed_seconds,
                        api_error_raw_response=exc.raw_response,
                    )
                )
                continue

            generic_failures: list[str] = []
            if inference.reasoning_present:
                generic_failures.append(
                    "Requested non-thinking mode produced nonempty reasoning_content"
                )
            if not inference.final_content.strip():
                generic_failures.append("Auxiliary response content is empty")
            if inference.truncated:
                generic_failures.append("Auxiliary response was truncated")

            operation_valid, operation_failure, details = validator(inference)
            if operation_failure and not operation_valid:
                generic_failures.append(operation_failure)
            passed = not generic_failures and operation_valid
            failure_reason = "; ".join(generic_failures) if generic_failures else None
            attempt = AuxiliaryAttemptResult(
                attempt_index=index,
                thinking_mode=mode,
                request_options=request_options,
                inference=inference,
                validation_passed=passed,
                validation_failure_reason=failure_reason,
                validation_details=details,
            )
            attempts.append(attempt)
            if passed:
                return AuxiliaryInferenceResult(
                    selected=inference,
                    selected_attempt_index=index,
                    attempts=tuple(attempts),
                    failure_reason=None,
                )

        reasons = [
            attempt.api_error or attempt.validation_failure_reason
            for attempt in attempts
            if attempt.api_error or attempt.validation_failure_reason
        ]
        return AuxiliaryInferenceResult(
            selected=None,
            selected_attempt_index=None,
            attempts=tuple(attempts),
            failure_reason=" | ".join(str(reason) for reason in reasons),
        )

    def count_tokens(self, text: str) -> TokenCountResult:
        """Ask llama.cpp's tokenizer endpoint for an exact model-token count.

        Tokenization support differs between server builds. Failure is returned as
        data so an experiment can continue without pretending a proxy count is
        exact.
        """

        url = f"{self.base_url}/tokenize"
        started = perf_counter()
        try:
            response = self.session.post(
                url,
                json={"content": text, "add_special": False},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as exc:
            return TokenCountResult(
                token_count=None,
                available=False,
                method="llama_cpp_tokenize_endpoint",
                error=str(exc),
                elapsed_seconds=perf_counter() - started,
            )

        tokens: Any = payload.get("tokens") if isinstance(payload, dict) else None
        if isinstance(tokens, list):
            count = len(tokens)
        elif isinstance(payload, dict) and isinstance(payload.get("count"), int):
            count = int(payload["count"])
        else:
            return TokenCountResult(
                token_count=None,
                available=False,
                method="llama_cpp_tokenize_endpoint",
                error="Tokenizer response did not contain a token list or integer count",
                elapsed_seconds=perf_counter() - started,
            )
        return TokenCountResult(
            token_count=count,
            available=True,
            method="llama_cpp_tokenize_endpoint",
            error=None,
            elapsed_seconds=perf_counter() - started,
        )


def _optional_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _merge_request_options(
    thinking_options: dict[str, Any], common_options: dict[str, Any]
) -> dict[str, Any]:
    overlap = thinking_options.keys() & common_options.keys()
    if overlap:
        raise ValueError(
            f"Thinking and common auxiliary options overlap: {sorted(overlap)}"
        )
    return {**thinking_options, **common_options}
