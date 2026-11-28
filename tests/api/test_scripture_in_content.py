"""Scripture in generated content comes from the Bible database, and every
reference (typed by users or returned by the AI) must exist."""

import pytest

from apps.core.translations import NKJV_NOTICE
from tests.api.helpers import generate_story, generate_worksheet
from tests.bible_data import nkjv_stub_text
from tests.contracts import StoryContract, check

pytestmark = pytest.mark.api

GENERATE = "/api/stories/generate/"


class TestStoryReferences:
    @pytest.mark.parametrize(
        "typed, canonical",
        [
            ("dan 6", "Daniel 6"),
            ("Dan. 6:10-23", "Daniel 6:10-23"),
            ("I Samuel 17", "1 Samuel 17"),
            ("Psalms 23", "Psalm 23"),
            ("1 Jn 4:7, 8", "1 John 4:7,8"),
        ],
    )
    def test_reference_is_stored_in_canonical_form(self, auth_api, typed, canonical):
        assert generate_story(auth_api, bible_reference=typed)["bible_reference"] == canonical

    @pytest.mark.parametrize(
        "reference, message",
        [
            ("Daniel 13", "Daniel has 12 chapters."),
            ("Jude 2:1", "Jude has only 1 chapter."),
            ("Daniel 6:29", "Daniel 6 has 28 verses."),
            ("Danial 6", "Did you mean Daniel?"),
            ("Genesis 1-10", "choose a passage of at most 200 verses"),
        ],
    )
    def test_references_that_do_not_exist_are_400(self, auth_api, reference, message):
        response = auth_api.post(GENERATE, json={"bible_reference": reference, "age_group": "6-8"})

        assert response.status_code == 400
        assert message in response.json()["bible_reference"][0]


class TestStoryScripture:
    def test_curated_nkjv_passage(self, auth_api):
        story = check(StoryContract, generate_story(auth_api, bible_reference="Daniel 6:10-12"))

        assert story.translation == story.requested_translation == "NKJV"
        assert story.copyright_notice == NKJV_NOTICE
        scripture = story.scripture
        assert scripture is not None and not scripture.fell_back
        assert [v.text for v in scripture.verses] == [
            nkjv_stub_text(f"Daniel 6:{n}") for n in (10, 11, 12)
        ]
        assert scripture.copyright_notice == NKJV_NOTICE

    def test_uncurated_passage_falls_back_to_bsb(self, auth_api):
        story = generate_story(auth_api, bible_reference="Luke 15:11-32")

        assert story["requested_translation"] == "NKJV"
        assert story["translation"] == "BSB"
        assert story["copyright_notice"] == ""
        assert story["scripture"]["fell_back"] is True
        assert "isn't available" in story["scripture"]["note"]
        assert story["memory_verse_reference"] == "Luke 15:11"
        assert story["memory_verse_text"].startswith("Then Jesus said")

    def test_scripture_is_separate_from_ai_text(self, auth_api):
        story = generate_story(auth_api, bible_reference="John 3:16", translation="KJV")

        verse = "For God so loved the world, that he gave his only begotten Son"
        assert story["scripture"]["verses"][0]["text"].startswith(verse)
        assert verse not in story["story_text"]  # the fake AI never sees or copies it

    def test_detail_returns_same_scripture(self, auth_api):
        story = generate_story(auth_api, bible_reference="Psalm 23", translation="BSB")

        detail = auth_api.get(f"/api/stories/{story['id']}/").json()

        assert detail["scripture"] == story["scripture"]
        assert len(detail["scripture"]["verses"]) == 6

    def test_passage_text_is_sent_to_the_ai(self, auth_api):
        story = generate_story(auth_api, bible_reference="Daniel 6:10", translation="KJV")

        audit = auth_api.get(f"/api/ai-requests/{story['ai_request']}/").json()
        assert audit["input_payload"]["passage_text"].startswith("Now when Daniel knew")
        assert audit["input_payload"]["translation"] == "KJV"


class TestAiReferenceValidation:
    """The fake_bad_reference provider returns well-formed JSON citing verses that don't exist."""

    @pytest.fixture(autouse=True)
    def bad_reference_ai(self, settings):
        settings.AI_PROVIDER = "fake_bad_reference"

    def test_story_with_invalid_memory_verse_is_rejected(self, auth_api):
        response = auth_api.post(GENERATE, json={"bible_reference": "Daniel 6", "age_group": "6-8"})

        assert response.status_code == 502
        audit = auth_api.get(f"/api/ai-requests/{response.json()['ai_request_id']}/").json()
        assert audit["status"] == "invalid_output"
        assert "Daniel has 12 chapters" in audit["error_message"]
        assert auth_api.get("/api/stories/").json()["count"] == 0

    def test_reading_plan_with_invalid_reference_is_rejected(self, auth_api):
        response = auth_api.post(
            "/api/reading-plans/", json={"theme": "Courage", "age_group": "6-8", "days": 3}
        )

        assert response.status_code == 502
        audit = auth_api.get(f"/api/ai-requests/{response.json()['ai_request_id']}/").json()
        assert "Jude has only 1 chapter" in audit["error_message"]

    def test_verse_tracing_with_invalid_reference_is_rejected(self, auth_api, settings):
        settings.AI_PROVIDER = "fake"
        story = generate_story(auth_api)
        settings.AI_PROVIDER = "fake_bad_reference"

        response = auth_api.post(
            "/api/worksheets/generate/",
            json={"story": story["id"], "worksheet_type": "verse_tracing"},
        )

        assert response.status_code == 502
        assert auth_api.get("/api/worksheets/").json()["count"] == 0


class TestMemoryVerseRules:
    """Cross-checks on the memory verse, driven through a patched fake provider."""

    @pytest.fixture
    def memory_verse(self, monkeypatch):
        from services.ai.providers.fake import FakeProvider

        def use(reference: str):
            original = FakeProvider._story

            def patched(self, payload):
                return {**original(self, payload), "memory_verse_reference": reference}

            monkeypatch.setattr(FakeProvider, "_story", patched)

        return use

    @pytest.mark.parametrize(
        "reference, problem",
        [
            ("Daniel 7:1", "is not inside Daniel 6"),
            ("Jonah 1:1", "is not inside Daniel 6"),
            ("Daniel 6:1-4", "max 3"),
            ("not a verse", "is invalid"),
        ],
    )
    def test_rejected(self, auth_api, memory_verse, reference, problem):
        memory_verse(reference)

        response = auth_api.post(GENERATE, json={"bible_reference": "Daniel 6", "age_group": "6-8"})

        assert response.status_code == 502
        audit = auth_api.get(f"/api/ai-requests/{response.json()['ai_request_id']}/").json()
        assert problem in audit["error_message"]

    def test_omitted_bsb_verse_cannot_be_the_memory_verse(self, auth_api, memory_verse):
        memory_verse("Matthew 17:21")  # BSB leaves this verse empty

        response = auth_api.post(
            GENERATE,
            json={"bible_reference": "Matthew 17", "age_group": "9-12", "translation": "BSB"},
        )

        assert response.status_code == 502

    def test_short_range_is_accepted_and_text_joined(self, auth_api, memory_verse):
        memory_verse("dan 6:22-23")

        story = generate_story(auth_api, translation="KJV")

        assert story["memory_verse_reference"] == "Daniel 6:22-23"
        assert story["memory_verse_text"].startswith("My God hath sent his angel")
        assert "Then was the king exceeding glad" in story["memory_verse_text"]


class TestWorksheetScripture:
    def test_verse_tracing_uses_story_translation(self, auth_api):
        story = generate_story(auth_api, bible_reference="Luke 15", translation="KJV")

        worksheet = generate_worksheet(auth_api, story["id"], "verse_tracing")

        assert worksheet["content"][0]["reference"] == "Luke 15:1"
        assert worksheet["content"][0]["text"].startswith(
            "Then drew near unto him all the publicans"
        )

    def test_verse_tracing_pdf_prints_the_verse(self, auth_api):
        from tests.api.test_worksheets import pdf_text

        story = generate_story(auth_api, bible_reference="Psalm 23", translation="KJV")
        worksheet = generate_worksheet(auth_api, story["id"], "verse_tracing")

        text = pdf_text(auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/").content)

        assert "The LORD is my shepherd" in text


class TestReadingPlanReferences:
    def test_days_are_stored_in_canonical_form(self, auth_api):
        plan = auth_api.post(
            "/api/reading-plans/", json={"theme": "Courage", "age_group": "6-8", "days": 15}
        ).json()

        refs = [d["bible_reference"] for d in plan["days"]]
        assert "Daniel 6" in refs and "1 Samuel 17" in refs
