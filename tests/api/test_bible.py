"""Bible API: translations, books, reference checks and passages."""

import pytest

from apps.core.translations import NKJV_NOTICE
from tests.bible_data import nkjv_stub_text
from tests.contracts import (
    BookContract,
    BookDetailContract,
    ReferenceCheckContract,
    ScriptureContract,
    TranslationContract,
    check,
)

pytestmark = pytest.mark.api

PASSAGE = "/api/bible/passage/"
CHECK = "/api/bible/references/check/"


class TestTranslations:
    def test_lists_all_three_with_loaded_counts(self, api):
        response = api.get("/api/bible/translations/")

        assert response.status_code == 200
        items = {t["code"]: check(TranslationContract, t) for t in response.json()}
        assert set(items) == {"KJV", "BSB", "NKJV"}
        assert items["KJV"].verse_count == 31102
        assert items["BSB"].verse_count == 31086  # BSB leaves 16 disputed verses empty
        assert 0 < items["NKJV"].verse_count <= 500
        assert items["NKJV"].is_default and items["BSB"].is_fallback
        assert items["NKJV"].copyright_notice == NKJV_NOTICE
        assert items["KJV"].copyright_notice == ""


class TestCuratedStories:
    def test_public_list_of_valid_children_stories(self, api):
        from services.bible.curated import CURATED_STORIES

        response = api.get("/api/bible/stories/")

        assert response.status_code == 200
        stories = response.json()
        assert [s["title"] for s in stories] == [title for title, _ in CURATED_STORIES]
        for story in stories:
            assert set(story) == {"title", "reference", "book", "testament"}
            assert story["testament"] in {"OT", "NT"}
            check_response = api.get(CHECK, params={"reference": story["reference"]})
            assert check_response.status_code == 200
            assert check_response.json()["reference"] == story["reference"]

    def test_daniel_in_the_lions_den_is_listed(self, api):
        stories = api.get("/api/bible/stories/").json()

        assert {
            "title": "Daniel in the Lions' Den",
            "reference": "Daniel 6",
            "book": "Daniel",
            "testament": "OT",
        } in stories


class TestBooks:
    def test_list_is_public_and_complete(self, api):
        books = api.get("/api/bible/books/").json()

        assert len(books) == 66
        for book in books:
            check(BookContract, book)
        assert books[26]["name"] == "Daniel" and books[26]["chapter_count"] == 12
        assert books[18]["ref_name"] == "Psalm"

    def test_detail_has_chapter_verse_counts(self, api):
        response = api.get("/api/bible/books/27/")

        assert response.status_code == 200
        daniel = check(BookDetailContract, response.json())
        assert len(daniel.chapters) == 12
        assert daniel.chapters[5].number == 6 and daniel.chapters[5].verse_count == 28

    def test_unknown_book_is_404(self, api):
        assert api.get("/api/bible/books/67/").status_code == 404


class TestReferenceCheck:
    @pytest.mark.parametrize(
        "typed, canonical, verses",
        [
            ("dan 6", "Daniel 6", 28),
            ("Daniel 6:10-23", "Daniel 6:10-23", 14),
            ("1 Jn 4:7,8", "1 John 4:7,8", 2),
            ("Genesis 6-9", "Genesis 6-9", 97),
        ],
    )
    def test_valid_reference(self, api, typed, canonical, verses):
        response = api.get(CHECK, params={"reference": typed})

        assert response.status_code == 200
        body = check(ReferenceCheckContract, response.json())
        assert body.reference == canonical
        assert body.verse_count == verses

    def test_no_length_limit_for_checks(self, api):
        response = api.get(CHECK, params={"reference": "Psalm 1-150"})

        assert response.status_code == 200
        assert response.json()["verse_count"] == 2461

    @pytest.mark.parametrize(
        "typed, message",
        [
            ("Daniel 13", "Daniel has 12 chapters."),
            ("Jude 2:1", "Jude has only 1 chapter."),
            ("Danial 6", "Did you mean Daniel?"),
            ("Daniel 6:29", "Daniel 6 has 28 verses."),
        ],
    )
    def test_invalid_reference_is_400_with_reason(self, api, typed, message):
        response = api.get(CHECK, params={"reference": typed})

        assert response.status_code == 400
        assert message in response.json()["reference"][0]

    def test_missing_reference_is_400(self, api):
        assert api.get(CHECK).status_code == 400


class TestPassage:
    def test_requires_authentication(self, api):
        assert api.get(PASSAGE, params={"reference": "John 3:16"}).status_code == 401

    def test_kjv_passage(self, auth_api):
        response = auth_api.get(PASSAGE, params={"reference": "Psalm 23", "translation": "KJV"})

        assert response.status_code == 200
        body = check(ScriptureContract, response.json())
        assert body.reference == "Psalm 23"
        assert body.translation == "KJV" and not body.fell_back
        assert [v.verse for v in body.verses] == [1, 2, 3, 4, 5, 6]
        assert body.verses[0].text == "A Psalm of David. The LORD is my shepherd; I shall not want."
        assert body.copyright_notice == ""

    def test_default_is_nkjv_for_curated_passage(self, auth_api):
        body = auth_api.get(PASSAGE, params={"reference": "Daniel 6:10"}).json()

        assert body["translation"] == "NKJV"
        assert body["verses"] == [
            {"chapter": 6, "verse": 10, "text": nkjv_stub_text("Daniel 6:10")}
        ]
        assert body["copyright_notice"] == NKJV_NOTICE

    def test_nkjv_falls_back_to_bsb_and_says_so(self, auth_api):
        body = auth_api.get(PASSAGE, params={"reference": "Luke 15:11-32"}).json()

        assert body["requested_translation"] == "NKJV"
        assert body["translation"] == "BSB"
        assert body["fell_back"] is True
        assert "isn't available" in body["note"]
        assert body["copyright_notice"] == ""
        assert len(body["verses"]) == 22

    def test_cross_chapter_passage(self, auth_api):
        body = auth_api.get(
            PASSAGE, params={"reference": "Daniel 5:30-6:3", "translation": "BSB"}
        ).json()

        assert [(v["chapter"], v["verse"]) for v in body["verses"]] == [
            (5, 30),
            (5, 31),
            (6, 1),
            (6, 2),
            (6, 3),
        ]

    @pytest.mark.parametrize(
        "params, field",
        [
            ({"reference": "Daniel 13"}, "reference"),
            ({"reference": "Psalm 119"}, None),  # 176 verses: allowed
            ({"reference": "Genesis 1-10"}, "reference"),  # 284 verses: too long
            ({"reference": "John 3:16", "translation": "NIV"}, "translation"),
        ],
        ids=["invalid-reference", "long-but-allowed", "too-long", "unsupported-translation"],
    )
    def test_validation(self, auth_api, params, field):
        response = auth_api.get(PASSAGE, params=params)

        if field is None:
            assert response.status_code == 200
        else:
            assert response.status_code == 400
            assert field in response.json()
