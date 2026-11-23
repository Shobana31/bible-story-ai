"""Runs an AI generation and records it in the audit table.

Flow: create audit row -> call provider -> parse JSON -> validate schema ->
run task-specific checks -> mark succeeded. Any failure is recorded with a
status and message, then raised as GenerationError (never saved as content).
"""

import json
import time
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from apps.ai_requests.models import AIGenerationRequest
from services.ai.providers import get_provider

PROMPT_VERSIONS = {
    "story": "story_v0",
    "worksheet": "worksheet_v0",
    "reading_plan": "reading_plan_v0",
}

SchemaT = TypeVar("SchemaT", bound=BaseModel)
Check = Callable[[Any], list[str]]

Status = AIGenerationRequest.Status


class GenerationError(Exception):
    def __init__(self, message: str, ai_request: AIGenerationRequest):
        super().__init__(message)
        self.message = message
        self.ai_request = ai_request


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)


def _fail(req: AIGenerationRequest, status: str, message: str, start: float) -> GenerationError:
    req.status = status
    req.error_message = message[:5000]
    req.latency_ms = _elapsed_ms(start)
    req.save()
    return GenerationError(message, req)


def generate(
    *,
    user,
    task: str,
    payload: dict[str, Any],
    schema: type[SchemaT],
    checks: Check | None = None,
) -> tuple[SchemaT, AIGenerationRequest]:
    provider = get_provider()
    req = AIGenerationRequest.objects.create(
        owner=user,
        request_type=task,
        input_payload=payload,
        prompt_version=PROMPT_VERSIONS[task],
        provider=provider.name,
    )
    start = time.perf_counter()

    try:
        response = provider.generate(task, payload)
    except Exception as exc:  # noqa: BLE001 - any provider failure is recorded
        raise _fail(req, Status.FAILED, f"Provider error: {exc}", start) from exc

    req.model_name = response.model
    req.raw_output = response.text

    try:
        data = json.loads(response.text)
    except json.JSONDecodeError as exc:
        raise _fail(
            req, Status.INVALID_OUTPUT, f"Model output is not valid JSON: {exc.msg}", start
        ) from exc

    try:
        parsed = schema.model_validate(data)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or 'root'}: {err['msg']}"
            for err in exc.errors()
        )
        raise _fail(
            req,
            Status.INVALID_OUTPUT,
            f"Model output failed schema validation ({exc.error_count()} error(s)): {details}",
            start,
        ) from exc

    problems = checks(parsed) if checks else []
    if problems:
        raise _fail(
            req, Status.INVALID_OUTPUT, "Model output failed checks: " + "; ".join(problems), start
        )

    req.parsed_output = parsed.model_dump(mode="json")
    req.status = Status.SUCCEEDED
    req.latency_ms = _elapsed_ms(start)
    req.save()
    return parsed, req
