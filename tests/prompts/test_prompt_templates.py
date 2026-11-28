"""Prompt templates render completely and carry the rules the model must follow."""

import json
import re

import pytest

from services.ai.prompting import (
    PROMPT_DIR,
    PROMPT_VERSIONS,
    WORKSHEET_ITEMS,
    build_prompt,
    min_story_words,
    story_words,
)
from services.ai.schemas import WORKSHEET_SCHEMAS, ReadingPlanOut, StoryDetailsOut

pytestmark = pytest.mark.unit

STORY_PAYLOAD = {
    "bible_reference": "Daniel 6",
    "age_group": "6-8",
    "age_label": "Ages 6-8 (early readers)",
    "max_sentence_words": 12,
    "age_guidance": "Short sentences and concrete language.",
    "reading_level": "beginner",
    "translation": "BSB",
    "output_type": "full_lesson",
    "passage_text": "It pleased Darius to set over the kingdom 120 satraps.",
    "story": "King Darius chose Daniel to help him lead the land.",
    "passage_numbered": "[6:1] It pleased Darius to set over the kingdom 120 satraps.",
}

STORY_FOR_WORKSHEET = {
    "title": "Daniel and the Lions",
    "bible_reference": "Daniel 6",
    "age_group": "6-8",
    "story": "Daniel prayed to God every day.",
    "moral_lesson": "Trust God.",
    "memory_verse_reference": "Daniel 6:10",
    "questions": [],
}


def instructions(text: str) -> str:
    """The prompt text above the embedded JSON schema."""
    return text.split("Reply with one JSON object")[0]


def unfilled(text: str) -> list[str]:
    """Leftover $placeholders (the schema's own $defs/$ref keys are not placeholders)."""
    return re.findall(r"\$(?!defs|ref)[A-Za-z_]+", text)


def story_prompt(**overrides):
    return build_prompt("story", {**STORY_PAYLOAD, **overrides}, StoryDetailsOut)


def story_text_prompt(**overrides):
    return build_prompt("story_text", {**STORY_PAYLOAD, **overrides}, None)


def test_every_version_has_a_template_file():
    files = {p.stem for p in PROMPT_DIR.glob("*.txt")}
    assert set(PROMPT_VERSIONS.values()) <= files


def test_old_versions_are_kept_for_traceability():
    """Saved items record their prompt version, so old templates must stay readable."""
    files = {p.stem for p in PROMPT_DIR.glob("*.txt")}
    assert {"story_text_v1", "story_v2"} <= files


class TestStoryTextPrompt:
    """Step 1: the story as plain text."""

    def test_contains_passage_and_age_rules(self):
        prompt = story_text_prompt()

        assert prompt.version == "story_text_v2"
        assert prompt.schema is None
        assert STORY_PAYLOAD["passage_text"] in prompt.user
        assert "at most 12 words" in prompt.user
        assert STORY_PAYLOAD["age_guidance"] in prompt.user
        assert "150 to 300 words" in prompt.user
        assert "story text only" in prompt.user
        assert unfilled(prompt.user) == []

    def test_explains_picture_language(self):
        user = story_text_prompt(bible_reference="Psalm 23").user
        assert "write it in two parts" in user
        assert "Only the sheep eat grass" in user

    @pytest.mark.parametrize("age, low, high", [("3-5", 100, 200), ("9-12", 250, 450)])
    def test_story_length_targets(self, age, low, high):
        assert f"{low} to {high} words" in story_text_prompt(age_group=age).user
        assert story_words(age) == (low, high)
        assert min_story_words(age) == int(low * 0.6)


class TestStoryDetailsPrompt:
    """Step 2: JSON details for the story written in step 1."""

    def test_contains_story_numbered_passage_and_exact_values(self):
        prompt = story_prompt()

        assert prompt.version == "story_v3"
        assert STORY_PAYLOAD["story"] in prompt.user
        assert "[6:1] It pleased Darius" in prompt.user
        assert '"age_group": exactly "6-8"' in prompt.user
        assert '"bible_reference": exactly "Daniel 6"' in prompt.user
        # The format example must not be a verse from this passage (models copy examples).
        assert '"Daniel 6:1"' not in prompt.user
        assert "often not the first verse" in prompt.user
        assert '"John 3:16"' in prompt.user

    def test_no_unfilled_placeholders(self):
        for output_type in ("story_only", "story_and_questions", "full_lesson"):
            assert unfilled(story_prompt(output_type=output_type).user) == []

    @pytest.mark.parametrize(
        "output_type, present, absent",
        [
            ("story_only", ['"questions": an empty list'], ['"discussion"']),
            ("story_and_questions", ['"mcq"', 'No "discussion"'], ['"lesson_plan": an']),
            ("full_lesson", ['"discussion"', '"activities": 2 or 3', '"lesson_plan": an'], []),
        ],
    )
    def test_output_type_instructions(self, output_type, present, absent):
        user = instructions(story_prompt(output_type=output_type).user)
        for text in present:
            assert text in user
        for text in absent:
            assert text not in user

    def test_schema_is_embedded(self):
        prompt = story_prompt()
        schema = json.dumps(StoryDetailsOut.model_json_schema(), separators=(",", ":"))
        assert schema in prompt.user
        assert prompt.schema is StoryDetailsOut
        assert '"story"' not in json.dumps(StoryDetailsOut.model_json_schema()["properties"])

    def test_system_prompt_forbids_writing_scripture(self):
        system = story_prompt().system
        assert "Never write out or quote Bible verses" in system
        assert "exactly the format each request asks for" in system


class TestRepairPrompt:
    def test_repair_adds_previous_output_and_problems(self):
        prompt = story_prompt().for_repair("{bad json", ["The reply was not valid JSON."])

        assert prompt.attempt == 2 and prompt.is_repair
        roles = [m["role"] for m in prompt.messages]
        assert roles == ["system", "user", "assistant", "user"]
        assert prompt.messages[2]["content"] == "{bad json"
        assert "- The reply was not valid JSON." in prompt.messages[3]["content"]

    def test_repair_hint_matches_the_format(self):
        json_repair = story_prompt().for_repair("{}", ["x"]).repair_request
        text_repair = story_text_prompt().for_repair("Short.", ["too short"]).repair_request
        assert "JSON object" in json_repair
        assert "story text only" in text_repair

    def test_first_attempt_has_two_messages(self):
        assert [m["role"] for m in story_prompt().messages] == ["system", "user"]


class TestWorksheetPrompt:
    @pytest.mark.parametrize("kind", list(WORKSHEET_SCHEMAS))
    def test_every_type_renders(self, kind):
        payload = {"worksheet_type": kind, "story": STORY_FOR_WORKSHEET}

        prompt = build_prompt("worksheet", payload, WORKSHEET_SCHEMAS[kind])

        assert prompt.version == "worksheet_v1"
        assert unfilled(prompt.user) == []
        assert STORY_FOR_WORKSHEET["story"] in prompt.user
        assert prompt.schema is WORKSHEET_SCHEMAS[kind]

    def test_verse_tracing_names_the_memory_verse(self):
        prompt = build_prompt(
            "worksheet",
            {"worksheet_type": "verse_tracing", "story": STORY_FOR_WORKSHEET},
            WORKSHEET_SCHEMAS["verse_tracing"],
        )
        assert '{"reference": "Daniel 6:10", "text": ""}' in prompt.user

    def test_item_instructions_cover_every_type(self):
        assert set(WORKSHEET_ITEMS) == set(WORKSHEET_SCHEMAS)


class TestReadingPlanPrompt:
    def test_renders_with_curated_suggestions(self):
        payload = {
            "theme": "Courage",
            "age_group": "6-8",
            "age_label": "Ages 6-8",
            "age_guidance": "Short sentences.",
            "days": 5,
            "title": "",
        }
        prompt = build_prompt("reading_plan", payload, ReadingPlanOut)

        assert "exactly 5 entries" in prompt.user
        assert "- Daniel in the Lions' Den: Daniel 6" in prompt.user
        assert unfilled(prompt.user) == []
