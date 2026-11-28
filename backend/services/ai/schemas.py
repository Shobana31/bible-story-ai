"""Structured output contracts for AI generation.

Every model response must parse as JSON and validate against one of these
schemas before anything is saved. Scripture text is never part of the output:
the model returns references only, and verse text comes from the Bible database.
"""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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


class ActivityKind(StrEnum):
    GAME = "game"
    CRAFT = "craft"
    DRAMA = "drama"
    SONG = "song"
    PRAYER = "prayer"


class ActivityOut(_Strict):
    """A game or activity idea for teachers and parents."""

    kind: ActivityKind
    title: str = Field(min_length=3, max_length=120)
    instructions: str = Field(min_length=10, max_length=1500)
    materials: list[str] = Field(default_factory=list, max_length=12)
    minutes: int = Field(ge=1, le=60)


class LessonStepOut(_Strict):
    title: str = Field(min_length=3, max_length=120)
    minutes: int = Field(ge=1, le=60)
    description: str = Field(min_length=10, max_length=1500)


class LessonPlanOut(_Strict):
    objective: str = Field(min_length=10, max_length=500)
    steps: list[LessonStepOut] = Field(min_length=2, max_length=10)

    @property
    def total_minutes(self) -> int:
        return sum(step.minutes for step in self.steps)


class StoryDetailsOut(_Strict):
    """Step 2 of story generation: everything except the story text."""

    title: str = Field(min_length=3, max_length=200)
    age_group: str
    bible_reference: str
    moral_lesson: str = Field(min_length=10)
    memory_verse_reference: str = Field(min_length=3, max_length=100)
    questions: list[QuestionOut] = Field(default_factory=list, max_length=20)
    # Full lessons only
    activities: list[ActivityOut] = Field(default_factory=list, max_length=6)
    lesson_plan: LessonPlanOut | None = None


class StoryOut(StoryDetailsOut):
    """A complete story: the step 1 text plus the step 2 details."""

    story: str = Field(min_length=50)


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


# --- per-type worksheet items ---------------------------------------------
# Passed to the model as the output schema so each item has the right shape.
class FillInBlankItem(_Strict):
    # Checked in Python, not with a JSON-schema `pattern` (Ollama only accepts anchored ones).
    sentence: str = Field(min_length=5, max_length=300)
    answer: str = Field(min_length=1, max_length=60)

    @field_validator("sentence")
    @classmethod
    def needs_a_blank(cls, value: str) -> str:
        if "___" not in value:
            raise ValueError('sentence must contain a blank like "_____"')
        return value


class MatchItem(_Strict):
    left: str = Field(min_length=1, max_length=120)
    right: str = Field(min_length=1, max_length=120)


class MultipleChoiceItem(_Strict):
    prompt: str = Field(min_length=3, max_length=300)
    options: list[str] = Field(min_length=2, max_length=5)
    answer: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def check_answer(self) -> "MultipleChoiceItem":
        if len(set(self.options)) != len(self.options):
            raise ValueError("options must be unique")
        if self.answer not in self.options:
            raise ValueError("answer must be one of the options")
        return self


class TrueFalseItem(_Strict):
    statement: str = Field(min_length=3, max_length=300)
    answer: Literal["True", "False"]


class WordSearchItem(_Strict):
    word: str = Field(min_length=3, max_length=12, pattern=r"^[A-Za-z]+$")


class VerseTracingItem(_Strict):
    reference: str = Field(min_length=3, max_length=100)
    # Ignored: the verse text is always replaced with the text from the Bible database.
    # (No max_length: Ollama's grammar fails on very large length limits.)
    text: str = ""


class HandwritingItem(_Strict):
    text: str = Field(min_length=3, max_length=200)


class ColoringItem(_Strict):
    scene: str = Field(min_length=5, max_length=300)
    caption: str = Field(min_length=3, max_length=200)


def _worksheet_model(name: str, item: type[BaseModel], min_items: int, max_items: int):
    return type(
        name,
        (WorksheetOut,),
        {
            "__annotations__": {"items": list[item]},
            "items": Field(min_length=min_items, max_length=max_items),
            "__module__": __name__,
        },
    )


WORKSHEET_SCHEMAS: dict[str, type[WorksheetOut]] = {
    "fill_in_blanks": _worksheet_model("FillInBlanksOut", FillInBlankItem, 3, 12),
    "match_following": _worksheet_model("MatchFollowingOut", MatchItem, 3, 10),
    "multiple_choice": _worksheet_model("MultipleChoiceOut", MultipleChoiceItem, 1, 12),
    "true_false": _worksheet_model("TrueFalseOut", TrueFalseItem, 2, 12),
    "word_search": _worksheet_model("WordSearchOut", WordSearchItem, 4, 15),
    "verse_tracing": _worksheet_model("VerseTracingOut", VerseTracingItem, 1, 3),
    "handwriting": _worksheet_model("HandwritingOut", HandwritingItem, 2, 8),
    "coloring": _worksheet_model("ColoringOut", ColoringItem, 1, 3),
}
