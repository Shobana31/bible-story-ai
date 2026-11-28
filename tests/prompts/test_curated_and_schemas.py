"""Static data and schemas the prompts rely on."""

import pytest
from pydantic import ValidationError

from services.ai.generator import InvalidOutput, parse_json
from services.ai.schemas import WORKSHEET_SCHEMAS, LessonPlanOut, StoryOut
from services.bible.curated import CURATED_STORIES
from services.bible.passages import MAX_PASSAGE_VERSES
from services.bible.references import parse_reference

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("title, reference", CURATED_STORIES)
def test_curated_references_exist_and_fit(title, reference):
    ref = parse_reference(reference)
    assert ref.canonical == reference
    assert ref.verse_count <= MAX_PASSAGE_VERSES


class TestParseJson:
    def test_plain_json(self):
        assert parse_json('{"a": 1}') == {"a": 1}

    def test_code_fence_is_tolerated(self):
        assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}

    def test_invalid_json_lists_a_problem(self):
        with pytest.raises(InvalidOutput) as err:
            parse_json("Sure! {not json")
        assert "not valid JSON" in err.value.problems[0]


class TestWorksheetItemSchemas:
    def _ws(self, kind, items):
        return WORKSHEET_SCHEMAS[kind].model_validate(
            {"title": "A title", "instructions": "Do it.", "items": items}
        )

    def test_wrong_item_shape_is_rejected(self):
        with pytest.raises(ValidationError):
            self._ws("true_false", [{"left": "a", "right": "b"}] * 2)

    def test_fill_in_blank_needs_a_blank(self):
        with pytest.raises(ValidationError):
            self._ws("fill_in_blanks", [{"sentence": "No blank here.", "answer": "x"}] * 3)

    def test_mcq_answer_must_be_an_option(self):
        with pytest.raises(ValidationError):
            self._ws("multiple_choice", [{"prompt": "Who?", "options": ["A", "B"], "answer": "C"}])

    def test_word_search_letters_only(self):
        with pytest.raises(ValidationError):
            self._ws("word_search", [{"word": "lion's den"}] * 4)

    def test_valid_true_false(self):
        ws = self._ws("true_false", [{"statement": "God is good.", "answer": "True"}] * 2)
        assert len(ws.items) == 2


def test_lesson_plan_needs_two_steps():
    with pytest.raises(ValidationError):
        LessonPlanOut.model_validate(
            {
                "objective": "Learn to trust God.",
                "steps": [{"title": "One", "minutes": 5, "description": "Only one step."}],
            }
        )


def test_story_activities_default_empty():
    story = StoryOut.model_validate(
        {
            "title": "Title",
            "age_group": "6-8",
            "bible_reference": "Daniel 6",
            "story": "x " * 60,
            "moral_lesson": "Trust God always.",
            "memory_verse_reference": "Daniel 6:10",
        }
    )
    assert story.activities == [] and story.lesson_plan is None
