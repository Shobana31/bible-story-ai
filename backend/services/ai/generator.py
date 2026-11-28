"""Runs an AI generation and records it in the audit table.

Flow per attempt: call provider -> parse JSON -> validate schema -> run
task-specific checks. If an attempt fails validation, the model gets one
repair attempt (settings.AI_MAX_REPAIR_ATTEMPTS) with the problems listed.
If that also fails, the failure is recorded and raised as GenerationError;
nothing unvalidated is ever saved as content.
"""

import json
import re
import time
from collections.abc import Callable
from typing import Any, TypeVar

from django.conf import settings
from pydantic import BaseModel, ValidationError

from apps.ai_requests.models import AIGenerationRequest
from services.ai.prompting import PROMPT_VERSIONS, Prompt, build_prompt
from services.ai.providers import get_provider

SchemaT = TypeVar("SchemaT", bound=BaseModel)
Check = Callable[[Any], list[str]]

Status = AIGenerationRequest.Status

__all__ = ["PROMPT_VERSIONS", "GenerationError", "generate"]


class GenerationError(Exception):
    def __init__(self, message: str, ai_request: AIGenerationRequest):
        super().__init__(message)
        self.message = message
        self.ai_request = ai_request


class InvalidOutput(Exception):
    """One attempt's output could not be used; `problems` go into the repair prompt."""

    def __init__(self, summary: str, problems: list[str]):
        super().__init__(summary)
        self.summary = summary
        self.problems = problems


_CODE_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def parse_json(text: str) -> Any:
    """Parse model output as JSON, tolerating a ```json fence around it."""
    match = _CODE_FENCE.match(text)
    try:
        return json.loads(match.group(1) if match else text)
    except json.JSONDecodeError as exc:
        raise InvalidOutput(
            f"Model output is not valid JSON: {exc.msg}",
            [f"The reply was not valid JSON ({exc.msg} at character {exc.pos})."],
        ) from exc


def validate(schema: type[SchemaT], data: Any, checks: Check | None) -> SchemaT:
    try:
        parsed = schema.model_validate(data)
    except ValidationError as exc:
        problems = [
            f"{'.'.join(str(p) for p in err['loc']) or 'root'}: {err['msg']}"
            for err in exc.errors()
        ]
        raise InvalidOutput(
            f"Model output failed schema validation ({exc.error_count()} error(s)): "
            + "; ".join(problems),
            problems,
        ) from exc
    problems = checks(parsed) if checks else []
    if problems:
        raise InvalidOutput("Model output failed checks: " + "; ".join(problems), problems)
    return parsed


def clean_text(text: str) -> str:
    """Plain-text replies: drop a surrounding code fence or quotes and outer whitespace."""
    text = text.strip()
    match = re.match(r"^```[a-z]*\s*(.*?)\s*```$", text, re.DOTALL)
    if match:
        text = match.group(1)
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1]
    return text.strip()


def validate_text(text: str, checks: Check | None) -> str:
    text = clean_text(text)
    if not text:
        raise InvalidOutput("Model output is empty", ["The reply was empty."])
    problems = checks(text) if checks else []
    if problems:
        raise InvalidOutput("Model output failed checks: " + "; ".join(problems), problems)
    return text


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _add_tokens(req: AIGenerationRequest, response) -> None:
    if response.prompt_tokens is not None:
        req.prompt_tokens = (req.prompt_tokens or 0) + response.prompt_tokens
    if response.output_tokens is not None:
        req.output_tokens = (req.output_tokens or 0) + response.output_tokens


def generate(
    *,
    user,
    task: str,
    payload: dict[str, Any],
    schema: type[SchemaT] | None,
    checks: Check | None = None,
) -> tuple[SchemaT | str, AIGenerationRequest]:
    """Run one generation. With `schema=None` the reply is plain text and a str is returned."""
    provider = get_provider()
    prompt: Prompt = build_prompt(task, payload, schema)
    req = AIGenerationRequest.objects.create(
        owner=user,
        request_type=task,
        input_payload=payload,
        prompt_version=prompt.version,
        provider=provider.name,
        attempts=0,
        attempt_log=[],
    )
    start = time.perf_counter()
    max_attempts = 1 + max(0, settings.AI_MAX_REPAIR_ATTEMPTS)

    while True:
        req.attempts += 1
        try:
            response = provider.generate(prompt)
        except Exception as exc:  # noqa: BLE001 - any provider failure is recorded
            req.status = Status.FAILED
            req.error_message = f"Provider error: {exc}"[:5000]
            req.latency_ms = _elapsed_ms(start)
            req.save()
            raise GenerationError(req.error_message, req) from exc

        req.model_name = response.model
        req.raw_output = response.text
        _add_tokens(req, response)

        try:
            if schema is None:
                parsed = validate_text(response.text, checks)
            else:
                parsed = validate(schema, parse_json(response.text), checks)
        except InvalidOutput as invalid:
            req.attempt_log.append(
                {
                    "attempt": req.attempts,
                    "error": invalid.summary[:2000],
                    "output": response.text[:5000],
                }
            )
            if req.attempts >= max_attempts:
                req.status = Status.INVALID_OUTPUT
                req.error_message = invalid.summary[:5000]
                req.latency_ms = _elapsed_ms(start)
                req.save()
                raise GenerationError(invalid.summary, req) from invalid
            prompt = prompt.for_repair(response.text, invalid.problems)
            continue

        req.parsed_output = {"text": parsed} if schema is None else parsed.model_dump(mode="json")
        req.status = Status.SUCCEEDED
        req.latency_ms = _elapsed_ms(start)
        req.save()
        return parsed, req
