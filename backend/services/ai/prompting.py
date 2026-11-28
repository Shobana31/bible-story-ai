"""Versioned prompt templates.

Templates live in `services/ai/prompts/<task>_v<N>.txt` and use `$name`
placeholders (string.Template), so JSON braces in them need no escaping.
The version recorded in the audit table is the template file name, e.g.
"story_v3", so every saved item can be traced to the exact prompt text.
"""

import json
from dataclasses import dataclass, field, replace
from functools import cache
from pathlib import Path
from string import Template
from typing import Any

from pydantic import BaseModel

from apps.core.translations import Translation
from services.bible.curated import CURATED_STORIES

PROMPT_DIR = Path(__file__).parent / "prompts"

PROMPT_VERSIONS: dict[str, str] = {
    "system": "system_v2",
    "story_text": "story_text_v2",
    "story": "story_v3",
    "worksheet": "worksheet_v1",
    "reading_plan": "reading_plan_v1",
    "repair": "repair_v2",
}


@cache
def load_template(version: str) -> Template:
    return Template((PROMPT_DIR / f"{version}.txt").read_text(encoding="utf-8"))


def render(version: str, **values: Any) -> str:
    """Fill a template; a missing value raises KeyError (no silent '$name' left behind)."""
    return load_template(version).substitute(**values).strip()


def schema_text(schema: type[BaseModel]) -> str:
    return json.dumps(schema.model_json_schema(), separators=(",", ":"))


@dataclass(frozen=True)
class Prompt:
    """Everything a provider needs for one call."""

    task: str
    version: str
    system: str
    user: str
    schema: type[BaseModel] | None  # None: the reply is plain text
    payload: dict[str, Any] = field(repr=False)
    attempt: int = 1
    previous_output: str = field(default="", repr=False)
    repair_request: str = field(default="", repr=False)

    @property
    def is_repair(self) -> bool:
        return self.attempt > 1

    @property
    def messages(self) -> list[dict[str, str]]:
        messages = [
            {"role": "system", "content": self.system},
            {"role": "user", "content": self.user},
        ]
        if self.is_repair:
            messages += [
                {"role": "assistant", "content": self.previous_output},
                {"role": "user", "content": self.repair_request},
            ]
        return messages

    def for_repair(self, previous_output: str, problems: list[str]) -> "Prompt":
        request = render(
            PROMPT_VERSIONS["repair"],
            problems="\n".join(f"- {p}" for p in problems),
            previous_output=previous_output[:6000],
            format_hint=(
                "Reply with the story text only."
                if self.schema is None
                else "Reply with one corrected JSON object only, matching the schema."
            ),
        )
        return replace(
            self,
            attempt=self.attempt + 1,
            previous_output=previous_output,
            repair_request=request,
        )


# --- per-task wording -----------------------------------------------------
# Target story length in words, per age group. The story check rejects
# anything under MIN_STORY_WORDS_RATIO of the lower bound (repair retry).
STORY_WORDS: dict[str, tuple[int, int]] = {
    "3-5": (100, 200),
    "6-8": (150, 300),
    "9-12": (250, 450),
}
DEFAULT_STORY_WORDS = (200, 400)
MIN_STORY_WORDS_RATIO = 0.6


def story_words(age_group: str) -> tuple[int, int]:
    return STORY_WORDS.get(age_group, DEFAULT_STORY_WORDS)


def min_story_words(age_group: str) -> int:
    return int(story_words(age_group)[0] * MIN_STORY_WORDS_RATIO)


QUESTIONS_RULES = (
    '- "questions": 4 to 6 comprehension questions about the story, including at least one '
    '"mcq" (2 to 4 "options"; "answer" copied exactly from "options"), one "true_false" '
    '("options": [], "answer": "True" or "False") and one "short_answer" ("options": [], '
    'a short "answer").'
)

OUTPUT_INSTRUCTIONS = {
    "story_only": (
        '- "questions": an empty list [].\n- "activities": an empty list [].\n'
        '- "lesson_plan": null.'
    ),
    "story_and_questions": (
        f'{QUESTIONS_RULES} No "discussion" questions.\n'
        '- "activities": an empty list [].\n- "lesson_plan": null.'
    ),
    "full_lesson": (
        f'{QUESTIONS_RULES} Then add 2 or 3 "discussion" questions for the teacher to ask '
        '("options": [], "answer": "").\n'
        '- "activities": 2 or 3 game or activity ideas that fit the story. Each has "kind" '
        '(game, craft, drama, song or prayer), "title", "instructions" a teacher can follow, '
        '"materials" (a list, can be empty) and "minutes".\n'
        '- "lesson_plan": an "objective" (what children will learn) and 4 to 6 "steps" '
        '(each with "title", "minutes" and "description") for a 30 to 45 minute lesson, '
        "for example: welcome, story time, questions, activity, closing prayer."
    ),
}

WORKSHEET_ITEMS = {
    "fill_in_blanks": (
        '4 to 8 sentences from the story, each with one key word replaced by "_____" '
        '(5 underscores) in "sentence", and the missing word in "answer".'
    ),
    "match_following": (
        '4 to 6 pairs to match, each with "left" (a person, place or thing from the story) and '
        '"right" (what matches it).'
    ),
    "multiple_choice": (
        '4 to 6 questions, each with "prompt", 3 or 4 "options" and the "answer" copied exactly '
        'from "options". You may reuse the existing multiple-choice questions.'
    ),
    "true_false": (
        '4 to 8 statements about the story in "statement", with "answer" "True" or "False". '
        "Include both true and false statements."
    ),
    "word_search": (
        '6 to 10 single words from the story in "word": letters only, 3 to 12 letters, no spaces.'
    ),
    "verse_tracing": (
        'exactly one item: {"reference": "$memory_verse_reference", "text": ""}. Leave "text" '
        "empty; the app fills in the verse from its Bible database."
    ),
    "handwriting": (
        '3 to 5 short sentences from the story or its lesson for the child to copy, in "text".'
    ),
    "coloring": (
        '1 or 2 scenes to draw and color: "scene" describes the picture, "caption" is a short '
        "line printed under it."
    ),
}

WORKSHEET_LABELS = {
    "fill_in_blanks": "Fill in the Blanks",
    "match_following": "Match the Following",
    "multiple_choice": "Multiple Choice",
    "true_false": "True or False",
    "word_search": "Word Search",
    "verse_tracing": "Bible Verse Tracing",
    "handwriting": "Handwriting Practice",
    "coloring": "Coloring",
}


def _system() -> str:
    return render(PROMPT_VERSIONS["system"])


def _story_values(payload: dict[str, Any]) -> dict[str, Any]:
    low, high = story_words(payload["age_group"])
    return {
        "bible_reference": payload["bible_reference"],
        "translation_name": Translation(payload["translation"]).label,
        "age_group": payload["age_group"],
        "age_label": payload["age_label"],
        "reading_level": payload["reading_level"],
        "max_sentence_words": payload["max_sentence_words"],
        "age_guidance": payload["age_guidance"],
        "min_words": low,
        "max_words": high,
    }


def story_text_prompt(payload: dict[str, Any], schema: None = None) -> Prompt:
    """Step 1: the story itself, as plain text (models write longer, better prose unconstrained)."""
    user = render(
        PROMPT_VERSIONS["story_text"],
        passage_text=payload["passage_text"],
        **_story_values(payload),
    )
    return Prompt("story_text", PROMPT_VERSIONS["story_text"], _system(), user, None, payload)


def story_prompt(payload: dict[str, Any], schema: type[BaseModel]) -> Prompt:
    """Step 2: title, questions, memory verse, activities and lesson plan for the story."""
    values = _story_values(payload)
    user = render(
        PROMPT_VERSIONS["story"],
        story=payload["story"],
        passage_numbered=payload["passage_numbered"],
        output_instructions=OUTPUT_INSTRUCTIONS[payload["output_type"]],
        schema=schema_text(schema),
        **{k: values[k] for k in ("bible_reference", "age_group", "age_label")},
    )
    return Prompt("story", PROMPT_VERSIONS["story"], _system(), user, schema, payload)


def worksheet_prompt(payload: dict[str, Any], schema: type[BaseModel]) -> Prompt:
    story = payload["story"]
    kind = payload["worksheet_type"]
    items = Template(WORKSHEET_ITEMS[kind]).substitute(
        memory_verse_reference=story["memory_verse_reference"]
    )
    user = render(
        PROMPT_VERSIONS["worksheet"],
        worksheet_label=WORKSHEET_LABELS[kind],
        title=story["title"],
        bible_reference=story["bible_reference"],
        age_group=story["age_group"],
        story=story["story"],
        moral_lesson=story["moral_lesson"],
        memory_verse_reference=story["memory_verse_reference"],
        questions=json.dumps(story["questions"], ensure_ascii=False),
        item_instructions=items,
        schema=schema_text(schema),
    )
    return Prompt("worksheet", PROMPT_VERSIONS["worksheet"], _system(), user, schema, payload)


def reading_plan_prompt(payload: dict[str, Any], schema: type[BaseModel]) -> Prompt:
    title = payload.get("title") or ""
    user = render(
        PROMPT_VERSIONS["reading_plan"],
        days=payload["days"],
        theme=payload["theme"],
        age_label=payload["age_label"],
        age_guidance=payload["age_guidance"],
        title_line=f'Use the title "{title}".' if title else "",
        suggested_passages="\n".join(f"- {name}: {ref}" for name, ref in CURATED_STORIES),
        schema=schema_text(schema),
    )
    return Prompt("reading_plan", PROMPT_VERSIONS["reading_plan"], _system(), user, schema, payload)


BUILDERS = {
    "story_text": story_text_prompt,
    "story": story_prompt,
    "worksheet": worksheet_prompt,
    "reading_plan": reading_plan_prompt,
}


def build_prompt(task: str, payload: dict[str, Any], schema: type[BaseModel] | None) -> Prompt:
    return BUILDERS[task](payload, schema)
