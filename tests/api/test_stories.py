"""Story generation, listing, ownership and AI failure handling."""

import pytest

from apps.core.translations import NKJV_NOTICE
from tests.api.helpers import generate_story, ids
from tests.bible_data import nkjv_stub_text
from tests.contracts import PageContract, StoryContract, StoryListItemContract, check

pytestmark = pytest.mark.api

GENERATE = "/api/stories/generate/"


class TestGenerate:
    def test_happy_path_matches_contract_and_input(self, auth_api):
        response = auth_api.post(GENERATE, json={"bible_reference": "Daniel 6", "age_group": "6-8"})

        assert response.status_code == 201
        story = check(StoryContract, response.json())
        assert story.bible_reference == "Daniel 6"
        assert story.age_group == "6-8"
        assert story.reading_level == "beginner"  # age group default
        assert story.output_type == "story_and_questions"  # default
        assert story.ai_request is not None
        assert [q.order for q in story.questions] == list(range(1, len(story.questions) + 1))

    def test_defaults_to_nkjv_with_copyright_notice(self, auth_api):
        story = generate_story(auth_api)

        assert story["translation"] == "NKJV"
        assert story["copyright_notice"] == NKJV_NOTICE

    @pytest.mark.parametrize("translation", ["KJV", "BSB"])
    def test_public_domain_translations_have_no_notice(self, auth_api, translation):
        story = generate_story(auth_api, translation=translation)

        assert story["translation"] == translation
        assert story["copyright_notice"] == ""

    def test_reference_whitespace_is_normalised(self, auth_api):
        story = generate_story(auth_api, bible_reference="  1   Samuel  17 ")

        assert story["bible_reference"] == "1 Samuel 17"

    @pytest.mark.parametrize(
        "reference",
        [
            "Daniel 6",
            "Daniel 6:10",
            "Daniel 6:10-23",
            "Genesis 6-9",
            "1 John 4:7,8",
            "Song of Solomon 2",
        ],
    )
    def test_accepts_reference_formats(self, auth_api, reference):
        assert generate_story(auth_api, bible_reference=reference)["bible_reference"] == reference

    def test_story_only_has_no_questions(self, auth_api):
        story = generate_story(auth_api, output_type="story_only")

        assert story["questions"] == []

    def test_story_and_questions_has_answerable_questions(self, auth_api):
        questions = generate_story(auth_api)["questions"]

        types = {q["question_type"] for q in questions}
        assert {"mcq", "true_false", "short_answer"} <= types
        assert "discussion" not in types

    def test_full_lesson_adds_discussion_questions(self, auth_api):
        questions = generate_story(auth_api, output_type="full_lesson")["questions"]

        assert any(q["question_type"] == "discussion" for q in questions)

    def test_mcq_answer_is_one_of_the_options(self, auth_api):
        for q in generate_story(auth_api)["questions"]:
            if q["question_type"] == "mcq":
                assert q["answer"] in q["options"]
                assert len(set(q["options"])) == len(q["options"])

    def test_explicit_reading_level_overrides_default(self, auth_api):
        story = generate_story(auth_api, age_group="9-12", reading_level="advanced")

        assert story["reading_level"] == "advanced"

    def test_memory_verse_is_a_reference_not_generated_text(self, auth_api):
        story = generate_story(auth_api, bible_reference="Daniel 6:10-23")

        assert story["memory_verse_reference"] == "Daniel 6:10"
        # Text comes from the Bible database (the NKJV test stand-in), not the model.
        assert story["memory_verse_text"] == nkjv_stub_text("Daniel 6:10")

    @pytest.mark.parametrize(
        "body, field",
        [
            ({"age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "", "age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "!!!", "age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "the lion story", "age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "Daniel", "age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "Daniel 6" + " 1" * 60, "age_group": "6-8"}, "bible_reference"),
            ({"bible_reference": "Daniel 6"}, "age_group"),
            ({"bible_reference": "Daniel 6", "age_group": "99-100"}, "age_group"),
            (
                {"bible_reference": "Daniel 6", "age_group": "6-8", "translation": "NIV"},
                "translation",
            ),
            (
                {"bible_reference": "Daniel 6", "age_group": "6-8", "reading_level": "expert"},
                "reading_level",
            ),
            (
                {"bible_reference": "Daniel 6", "age_group": "6-8", "output_type": "poem"},
                "output_type",
            ),
        ],
        ids=[
            "missing-reference",
            "empty-reference",
            "symbols-only",
            "ambiguous-description",
            "book-without-chapter",
            "too-long",
            "missing-age-group",
            "unknown-age-group",
            "unsupported-translation",
            "invalid-reading-level",
            "invalid-output-type",
        ],
    )
    def test_invalid_input_is_400(self, auth_api, body, field):
        response = auth_api.post(GENERATE, json=body)

        assert response.status_code == 400
        assert field in response.json()

    def test_requires_authentication(self, api):
        response = api.post(GENERATE, json={"bible_reference": "Daniel 6", "age_group": "6-8"})

        assert response.status_code == 401

    def test_get_is_not_allowed(self, auth_api):
        assert auth_api.get(GENERATE).status_code == 405


class TestAIFailures:
    """The fake 'broken' providers simulate a model misbehaving."""

    @pytest.mark.parametrize(
        "provider, message",
        [
            ("fake_invalid_json", "not valid JSON"),
            ("fake_schema_violation", "failed schema validation"),
        ],
    )
    def test_bad_model_output_is_502_and_nothing_saved(self, auth_api, settings, provider, message):
        settings.AI_PROVIDER = provider

        response = auth_api.post(GENERATE, json={"bible_reference": "Daniel 6", "age_group": "6-8"})

        assert response.status_code == 502
        body = response.json()
        assert message in body["detail"]
        assert isinstance(body["ai_request_id"], int)
        assert auth_api.get("/api/stories/").json()["count"] == 0

        audit = auth_api.get(f"/api/ai-requests/{body['ai_request_id']}/").json()
        assert audit["status"] == "invalid_output"
        assert audit["provider"] == provider
        assert audit["parsed_output"] is None


class TestListAndDetail:
    def test_list_is_paginated_and_newest_first(self, auth_api):
        first = generate_story(auth_api, bible_reference="Genesis 1")
        second = generate_story(auth_api, bible_reference="Luke 15")

        response = auth_api.get("/api/stories/")

        assert response.status_code == 200
        page = check(PageContract, response.json())
        assert page.count == 2
        assert ids(response.json()) == [second["id"], first["id"]]
        for item in page.results:
            check(StoryListItemContract, item)

    def test_users_only_see_their_own_stories(self, auth_api, other_api):
        mine = generate_story(auth_api)
        theirs = generate_story(other_api)

        assert ids(auth_api.get("/api/stories/").json()) == [mine["id"]]
        assert ids(other_api.get("/api/stories/").json()) == [theirs["id"]]

    @pytest.mark.parametrize(
        "query, expected_refs",
        [
            ("age_group=9-12", ["Luke 15"]),
            ("translation=BSB", ["Luke 15"]),
            ("search=daniel", ["Daniel 6"]),
            ("search=nothing-matches", []),
        ],
    )
    def test_filters(self, auth_api, query, expected_refs):
        generate_story(auth_api, bible_reference="Daniel 6", age_group="6-8")
        generate_story(auth_api, bible_reference="Luke 15", age_group="9-12", translation="BSB")

        results = auth_api.get(f"/api/stories/?{query}").json()["results"]

        assert [s["bible_reference"] for s in results] == expected_refs

    def test_detail(self, auth_api):
        story = generate_story(auth_api)

        response = auth_api.get(f"/api/stories/{story['id']}/")

        assert response.status_code == 200
        assert response.json() == story

    def test_other_users_story_is_404(self, auth_api, other_api):
        story = generate_story(other_api)

        assert auth_api.get(f"/api/stories/{story['id']}/").status_code == 404

    def test_unknown_story_is_404(self, auth_api):
        assert auth_api.get("/api/stories/999999/").status_code == 404

    def test_list_requires_authentication(self, api):
        assert api.get("/api/stories/").status_code == 401


class TestDelete:
    def test_delete_own_story(self, auth_api):
        story = generate_story(auth_api)

        assert auth_api.delete(f"/api/stories/{story['id']}/").status_code == 204
        assert auth_api.get(f"/api/stories/{story['id']}/").status_code == 404

    def test_cannot_delete_other_users_story(self, auth_api, other_api):
        story = generate_story(other_api)

        assert auth_api.delete(f"/api/stories/{story['id']}/").status_code == 404
        assert other_api.get(f"/api/stories/{story['id']}/").status_code == 200

    def test_stories_cannot_be_edited(self, auth_api):
        story = generate_story(auth_api)

        response = auth_api.patch(f"/api/stories/{story['id']}/", json={"title": "Changed"})

        assert response.status_code == 405
