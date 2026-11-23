"""Structured output contracts for AI generation.

Every model response must parse as JSON and validate against one of these
schemas before anything is saved. Scripture text is never part of the output:
the model returns references only, and verse text comes from the Bible database.
"""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class QuestionType(StrEnum):
    MCQ = "mcq"
    SHORT_ANSWER = "short_answer"
    TRUE_FALSE = "true_false"
    DISCUSSION = "discussion"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class QuestionOut(_Strict):
    type: QuestionType
    prompt: str = Field(min_length=3, max_length=500)
    options: list[str] = Field(default_factory=list, max_length=6)
    answer: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def check_answer(self) -> "QuestionOut":
        if self.type == QuestionType.MCQ:
            if len(self.options) < 2:
                raise ValueError("multiple-choice questions need at least 2 options")
            if len(set(self.options)) != len(self.options):
                raise ValueError("multiple-choice options must be unique")
            if self.answer not in self.options:
                raise ValueError("multiple-choice answer must be one of the options")
        if self.type == QuestionType.TRUE_FALSE and self.answer not in {"True", "False"}:
            raise ValueError("true/false answer must be 'True' or 'False'")
        if self.type == QuestionType.SHORT_ANSWER and not self.answer:
            raise ValueError("short-answer questions need an answer")
        return self


class StoryOut(_Strict):
    title: str = Field(min_length=3, max_length=200)
    age_group: str
    bible_reference: str
    story: str = Field(min_length=50)
    moral_lesson: str = Field(min_length=10)
    memory_verse_reference: str = Field(min_length=3, max_length=100)
    questions: list[QuestionOut] = Field(default_factory=list, max_length=20)


class WorksheetOut(_Strict):
    title: str = Field(min_length=3, max_length=200)
    instructions: str = Field(min_length=3, max_length=1000)
    items: list[dict[str, Any]] = Field(min_length=1, max_length=50)


class ReadingPlanDayOut(_Strict):
    day_number: int = Field(ge=1)
    bible_reference: str
    title: str = Field(min_length=3, max_length=200)
    focus: str = Field(min_length=3, max_length=1000)


class ReadingPlanOut(_Strict):
    title: str = Field(min_length=3, max_length=200)
    days: list[ReadingPlanDayOut] = Field(min_length=1, max_length=30)
