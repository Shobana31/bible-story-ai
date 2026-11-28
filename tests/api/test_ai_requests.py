"""The AI audit trail: every generation is recorded, per user."""

import pytest

from tests.api.helpers import generate_story, generate_worksheet
from tests.contracts import AIRequestContract, PageContract, check

pytestmark = pytest.mark.api

AUDIT = "/api/ai-requests/"


def test_successful_generation_is_recorded(auth_api):
    story = generate_story(auth_api)

    page = check(PageContract, auth_api.get(AUDIT).json())

    assert page.count == 2  # step 1 (story text) and step 2 (details)
    record = check(AIRequestContract, page.results[0])
    assert record.id == story["ai_request"]
    assert record.request_type == "story"
    assert record.status == "succeeded"
    assert record.provider == "fake"
    assert record.prompt_version == "story_v3"
    assert record.attempts == 1
    assert record.attempt_log == []
    assert record.latency_ms is not None
    assert record.input_payload["bible_reference"] == "Daniel 6"
    assert record.parsed_output["title"] == story["title"]
    assert record.error_message == ""


def test_each_generation_type_is_recorded(auth_api):
    story = generate_story(auth_api)
    generate_worksheet(auth_api, story["id"])
    auth_api.post("/api/reading-plans/", json={"theme": "Faith", "age_group": "3-5", "days": 2})

    types = {r["request_type"] for r in auth_api.get(AUDIT).json()["results"]}

    assert types == {"story_text", "story", "worksheet", "reading_plan"}


def test_filter_by_status_and_type(auth_api, settings):
    generate_story(auth_api)
    settings.AI_PROVIDER = "fake_schema_violation"
    auth_api.post("/api/stories/generate/", json={"bible_reference": "Jonah 1", "age_group": "6-8"})

    failed = auth_api.get(f"{AUDIT}?status=invalid_output").json()
    stories = auth_api.get(f"{AUDIT}?request_type=story").json()

    assert failed["count"] == 1
    assert "schema validation" in failed["results"][0]["error_message"]
    assert stories["count"] == 2


def test_users_cannot_see_each_others_audit_records(auth_api, other_api):
    theirs = generate_story(other_api)

    assert auth_api.get(AUDIT).json()["count"] == 0
    assert auth_api.get(f"{AUDIT}{theirs['ai_request']}/").status_code == 404


def test_audit_trail_is_read_only(auth_api):
    story = generate_story(auth_api)

    assert auth_api.delete(f"{AUDIT}{story['ai_request']}/").status_code == 405
    assert auth_api.post(AUDIT, json={}).status_code == 405
