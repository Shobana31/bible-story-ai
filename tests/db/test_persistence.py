"""Database validation: what the API reports is what PostgreSQL stores.

Creates data through the HTTP API, then inspects the database directly (ORM
and raw SQL) to confirm rows, relationships and cascades.
"""

import pytest
from django.db import connection

from apps.ai_requests.models import AIGenerationRequest
from apps.bible.models import Verse
from apps.stories.models import Question, Story
from apps.worksheets.models import Worksheet
from tests.api.helpers import generate_story, generate_worksheet

pytestmark = pytest.mark.db


def test_story_rows_match_api_response(auth_api):
    api_story = generate_story(auth_api, output_type="full_lesson")

    story = Story.objects.select_related("owner", "age_group", "ai_request").get(pk=api_story["id"])
    assert story.owner.email == auth_api.email
    assert story.age_group.code == api_story["age_group"]
    assert story.story_text == api_story["story_text"]
    assert story.questions.count() == len(api_story["questions"])
    assert story.ai_request.status == AIGenerationRequest.Status.SUCCEEDED
    assert story.ai_request.parsed_output["title"] == story.title


def test_questions_are_stored_in_order_raw_sql(auth_api):
    api_story = generate_story(auth_api)

    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT "order", question_type FROM stories_question '
            'WHERE story_id = %s ORDER BY "order"',
            [api_story["id"]],
        )
        rows = cursor.fetchall()

    assert rows == [(q["order"], q["question_type"]) for q in api_story["questions"]]


def test_failed_generation_leaves_audit_row_but_no_content(auth_api, settings):
    settings.AI_PROVIDER = "fake_invalid_json"

    response = auth_api.post(
        "/api/stories/generate/", json={"bible_reference": "Daniel 6", "age_group": "6-8"}
    )

    assert response.status_code == 502
    assert Story.objects.count() == 0
    record = AIGenerationRequest.objects.get(pk=response.json()["ai_request_id"])
    assert record.status == AIGenerationRequest.Status.INVALID_OUTPUT
    assert record.raw_output.startswith("Sure!")
    assert record.parsed_output is None


def test_deleting_story_cascades_but_keeps_audit_trail(auth_api):
    api_story = generate_story(auth_api)
    generate_worksheet(auth_api, api_story["id"])
    ai_request_id = api_story["ai_request"]

    auth_api.delete(f"/api/stories/{api_story['id']}/")

    assert not Story.objects.filter(pk=api_story["id"]).exists()
    assert not Question.objects.filter(story_id=api_story["id"]).exists()
    assert not Worksheet.objects.filter(story_id=api_story["id"]).exists()
    assert AIGenerationRequest.objects.filter(pk=ai_request_id).exists()


def test_memory_verse_text_matches_verse_table_not_ai_output(auth_api):
    api_story = generate_story(auth_api, bible_reference="Luke 15", translation="KJV")

    story = Story.objects.get(pk=api_story["id"])
    verse = Verse.objects.get(translation="KJV", book__name="Luke", chapter=15, verse=1)
    assert story.memory_verse_reference == "Luke 15:1"
    assert story.memory_verse_text == verse.text
    assert "memory_verse_text" not in story.ai_request.parsed_output
