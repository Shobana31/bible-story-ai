"""Response contracts for the public API.

`extra="forbid"` makes these strict: a renamed, removed or unexpected field
fails the contract test, so API drift is caught before the frontend breaks.
"""

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

Translation = Literal["KJV", "BSB", "NKJV"]
ReadingLevel = Literal["beginner", "intermediate", "advanced"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserContract(Contract):
    id: int
    email: str
    first_name: str
    last_name: str
    role: Literal["parent", "teacher"]
    date_joined: dt.datetime


class RegisterContract(Contract):
    id: int
    email: str
    first_name: str
    last_name: str
    role: Literal["parent", "teacher"]


class TokenPairContract(Contract):
    access: str
    refresh: str


class AgeGroupContract(Contract):
    code: str
    label: str
    min_age: int
    max_age: int
    default_reading_level: ReadingLevel
    max_sentence_words: int
    guidance: str


class QuestionContract(Contract):
    id: int
    question_type: Literal["mcq", "short_answer", "true_false", "discussion"]
    prompt: str
    options: list[str]
    answer: str
    order: int


class StoryListItemContract(Contract):
    id: int
    title: str
    bible_reference: str
    translation: Translation
    age_group: str
    reading_level: ReadingLevel
    output_type: Literal["story_only", "story_and_questions", "full_lesson"]
    created_at: dt.datetime


class StoryContract(StoryListItemContract):
    story_text: str
    moral_lesson: str
    memory_verse_reference: str
    memory_verse_text: str
    questions: list[QuestionContract]
    copyright_notice: str
    ai_request: int | None
    updated_at: dt.datetime


class WorksheetContract(Contract):
    id: int
    story: int
    story_title: str
    bible_reference: str
    translation: Translation
    worksheet_type: str
    title: str
    instructions: str
    content: list[dict[str, Any]]
    include_answer_key: bool
    copyright_notice: str
    ai_request: int | None
    created_at: dt.datetime
    updated_at: dt.datetime


class ReadingPlanDayContract(Contract):
    day_number: int
    date: dt.date | None
    bible_reference: str
    title: str
    focus: str


class ReadingPlanContract(Contract):
    id: int
    title: str
    theme: str
    age_group: str
    translation: Translation
    start_date: dt.date | None
    days: list[ReadingPlanDayContract]
    ai_request: int | None
    created_at: dt.datetime


class AIRequestContract(Contract):
    id: int
    request_type: Literal["story", "worksheet", "reading_plan", "chat"]
    status: Literal["pending", "succeeded", "failed", "invalid_output"]
    provider: str
    model_name: str
    prompt_version: str
    input_payload: dict[str, Any]
    raw_output: str
    parsed_output: dict[str, Any] | None
    error_message: str
    latency_ms: int | None
    created_at: dt.datetime


class PageContract(Contract):
    count: int
    next: str | None
    previous: str | None
    results: list[dict[str, Any]]


def check(contract: type[Contract], body: Any) -> Contract:
    """Validate a response body against a contract (raises on any mismatch)."""
    return contract.model_validate(body)
