"""Repair retry, provider errors and the full-lesson outputs, end to end over HTTP."""

import pytest

from tests.api.helpers import generate_story
from tests.contracts import AIRequestContract, StoryContract, check

pytestmark = pytest.mark.api

GENERATE = "/api/stories/generate/"
BODY = {"bible_reference": "Daniel 6", "age_group": "6-8"}


def audit(client, response) -> AIRequestContract:
    ai_id = response.json().get("ai_request_id") or response.json().get("ai_request")
    return check(AIRequestContract, client.get(f"/api/ai-requests/{ai_id}/").json())


class TestRepairRetry:
    def test_broken_first_reply_is_repaired(self, auth_api, settings):
        settings.AI_PROVIDER = "fake_repairable"

        response = auth_api.post(GENERATE, json=BODY)

        assert response.status_code == 201, response.text
        record = audit(auth_api, response)
        assert record.status == "succeeded"
        assert record.attempts == 2
        assert len(record.attempt_log) == 1
        assert record.attempt_log[0]["attempt"] == 1
        assert "not valid JSON" in record.attempt_log[0]["error"]
        assert record.attempt_log[0]["output"].startswith("```json")

    @pytest.mark.parametrize(
        "provider, message",
        [
            ("fake_invalid_json", "not valid JSON"),
            ("fake_schema_violation", "failed schema validation"),
            ("fake_bad_reference", "failed checks"),
        ],
    )
    def test_gives_up_after_one_repair(self, auth_api, settings, provider, message):
        settings.AI_PROVIDER = provider

        response = auth_api.post(GENERATE, json=BODY)

        assert response.status_code == 502
        record = audit(auth_api, response)
        assert record.status == "invalid_output"
        assert record.attempts == 2
        assert len(record.attempt_log) == 2
        assert message in record.error_message
        assert auth_api.get("/api/stories/").json()["count"] == 0

    def test_repairs_can_be_turned_off(self, auth_api, settings):
        settings.AI_PROVIDER = "fake_repairable"
        settings.AI_MAX_REPAIR_ATTEMPTS = 0

        response = auth_api.post(GENERATE, json=BODY)

        assert response.status_code == 502
        assert audit(auth_api, response).attempts == 1

    def test_too_short_story_is_rejected_after_repair(self, auth_api, monkeypatch):
        from services.ai.providers.fake import FakeProvider

        monkeypatch.setattr(FakeProvider, "_story_text", lambda self, p: "Daniel prayed. " * 20)

        response = auth_api.post(GENERATE, json=BODY)

        assert response.status_code == 502
        record = audit(auth_api, response)
        assert record.request_type == "story_text"
        assert record.attempts == 2
        assert "story is 40 words" in record.error_message


class TestTwoStepStory:
    def test_text_then_details_are_both_audited(self, auth_api):
        story = generate_story(auth_api)

        details = check(
            AIRequestContract, auth_api.get(f"/api/ai-requests/{story['ai_request']}/").json()
        )
        assert details.request_type == "story"
        assert details.prompt_version == "story_v3"
        text_id = details.input_payload["story_text_request"]
        text = check(AIRequestContract, auth_api.get(f"/api/ai-requests/{text_id}/").json())
        assert text.request_type == "story_text"
        assert text.prompt_version == "story_text_v2"
        assert text.parsed_output == {"text": story["story_text"]}
        assert details.input_payload["story"] == story["story_text"]

    def test_details_step_sees_numbered_verses(self, auth_api):
        story = generate_story(auth_api, bible_reference="Psalm 23", translation="KJV")

        payload = auth_api.get(f"/api/ai-requests/{story['ai_request']}/").json()["input_payload"]
        assert payload["passage_numbered"].startswith("[23:1] A Psalm of David.")
        assert payload["passage_numbered"].count("\n") == 5


class TestProviderErrors:
    def test_ollama_not_running_is_a_clean_502(self, auth_api, settings):
        settings.AI_PROVIDER = "ollama"
        settings.OLLAMA_BASE_URL = "http://127.0.0.1:9"  # nothing listens here

        response = auth_api.post(GENERATE, json=BODY)

        assert response.status_code == 502
        assert "Ollama is not reachable" in response.json()["detail"]
        record = audit(auth_api, response)
        assert record.status == "failed"
        assert record.attempts == 1
        assert record.provider == "ollama"


class TestLessonOutputs:
    def test_full_lesson_has_activities_and_plan(self, auth_api):
        story = check(StoryContract, generate_story(auth_api, output_type="full_lesson"))

        assert len(story.activities) >= 1
        assert story.lesson_plan is not None
        assert len(story.lesson_plan.steps) >= 2
        assert all(step.minutes > 0 for step in story.lesson_plan.steps)

    @pytest.mark.parametrize("output_type", ["story_only", "story_and_questions"])
    def test_other_types_have_none(self, auth_api, output_type):
        story = generate_story(auth_api, output_type=output_type)

        assert story["activities"] == []
        assert story["lesson_plan"] is None

    def test_full_lesson_without_activities_is_rejected(self, auth_api, monkeypatch):
        from services.ai.providers.fake import FakeProvider

        original = FakeProvider._story
        monkeypatch.setattr(
            FakeProvider, "_story", lambda self, p: {**original(self, p), "activities": []}
        )

        response = auth_api.post(GENERATE, json={**BODY, "output_type": "full_lesson"})

        assert response.status_code == 502
        assert "at least one activity" in audit(auth_api, response).error_message

    def test_age_group_rules_reach_the_ai(self, auth_api):
        story = generate_story(auth_api, age_group="3-5")

        payload = auth_api.get(f"/api/ai-requests/{story['ai_request']}/").json()["input_payload"]
        assert payload["max_sentence_words"] == 8
        assert "Very short sentences" in payload["age_guidance"]
