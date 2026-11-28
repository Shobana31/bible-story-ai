"""Worksheet generation, editing, ownership and PDF download."""

import io

import pytest
from pypdf import PdfReader

from apps.core.translations import NKJV_NOTICE
from tests.api.helpers import WORKSHEET_TYPES, generate_story, generate_worksheet, ids
from tests.bible_data import nkjv_stub_text
from tests.contracts import WorksheetContract, check

pytestmark = pytest.mark.api

GENERATE = "/api/worksheets/generate/"


def pdf_text(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    # Collapse whitespace: text extraction can split words across lines.
    return " ".join(" ".join(page.extract_text() or "" for page in reader.pages).split())


@pytest.fixture
def story(auth_api) -> dict:
    return generate_story(auth_api, output_type="full_lesson")


class TestGenerate:
    @pytest.mark.parametrize("worksheet_type", WORKSHEET_TYPES)
    def test_every_type_can_be_generated(self, auth_api, story, worksheet_type):
        response = auth_api.post(
            GENERATE, json={"story": story["id"], "worksheet_type": worksheet_type}
        )

        assert response.status_code == 201, response.text
        worksheet = check(WorksheetContract, response.json())
        assert worksheet.worksheet_type == worksheet_type
        assert worksheet.story == story["id"]
        assert worksheet.content, "worksheet has no items"
        assert worksheet.translation == story["translation"]

    def test_multiple_choice_reuses_story_questions(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "multiple_choice")

        story_mcqs = [q["prompt"] for q in story["questions"] if q["question_type"] == "mcq"]
        assert [item["prompt"] for item in worksheet["content"]] == story_mcqs

    def test_verse_tracing_text_comes_from_the_bible_database(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "verse_tracing")

        assert worksheet["content"] == [
            {"reference": story["memory_verse_reference"], "text": story["memory_verse_text"]}
        ]
        assert story["memory_verse_text"] == nkjv_stub_text(story["memory_verse_reference"])

    def test_other_users_story_is_rejected(self, auth_api, other_api):
        their_story = generate_story(other_api)

        response = auth_api.post(
            GENERATE, json={"story": their_story["id"], "worksheet_type": "true_false"}
        )

        assert response.status_code == 400
        assert "story" in response.json()

    @pytest.mark.parametrize(
        "body, field",
        [
            ({"worksheet_type": "true_false"}, "story"),
            ({"story": 999999, "worksheet_type": "true_false"}, "story"),
            ({"story": "abc", "worksheet_type": "true_false"}, "story"),
            ({"worksheet_type": "crossword"}, "worksheet_type"),
        ],
        ids=["missing-story", "unknown-story", "non-numeric-story", "unknown-type"],
    )
    def test_invalid_input_is_400(self, auth_api, story, body, field):
        body = {"story": story["id"], **body} if field != "story" else body
        response = auth_api.post(GENERATE, json=body)

        assert response.status_code == 400
        assert field in response.json()


class TestListEditDelete:
    def test_list_filters_and_ownership(self, auth_api, other_api, story):
        mcq = generate_worksheet(auth_api, story["id"], "multiple_choice")
        tf = generate_worksheet(auth_api, story["id"], "true_false")
        generate_worksheet(other_api, generate_story(other_api)["id"], "true_false")

        assert ids(auth_api.get("/api/worksheets/").json()) == [tf["id"], mcq["id"]]
        filtered = auth_api.get("/api/worksheets/?worksheet_type=true_false").json()
        assert ids(filtered) == [tf["id"]]
        assert ids(auth_api.get(f"/api/worksheets/?story={story['id']}").json()) == [
            tf["id"],
            mcq["id"],
        ]

    def test_edit_title_instructions_and_content(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")
        new_content = [{"statement": "Daniel prayed to God.", "answer": "True"}]

        response = auth_api.patch(
            f"/api/worksheets/{worksheet['id']}/",
            json={"title": "My Quiz", "instructions": "Circle one.", "content": new_content},
        )

        assert response.status_code == 200
        assert response.json()["title"] == "My Quiz"
        assert response.json()["content"] == new_content

    def test_type_and_story_are_read_only(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")

        response = auth_api.patch(
            f"/api/worksheets/{worksheet['id']}/",
            json={"worksheet_type": "coloring", "story": 999},
        )

        assert response.status_code == 200
        assert response.json()["worksheet_type"] == "true_false"
        assert response.json()["story"] == story["id"]

    @pytest.mark.parametrize(
        "content",
        [[], "not a list", [1, 2], [{"x": 1}] * 51],
        ids=["empty", "string", "non-objects", "too-many"],
    )
    def test_invalid_content_is_400(self, auth_api, story, content):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")

        response = auth_api.patch(f"/api/worksheets/{worksheet['id']}/", json={"content": content})

        assert response.status_code == 400
        assert "content" in response.json()

    def test_other_users_worksheet_is_404(self, auth_api, other_api):
        theirs = generate_worksheet(other_api, generate_story(other_api)["id"])

        assert auth_api.get(f"/api/worksheets/{theirs['id']}/").status_code == 404
        assert (
            auth_api.patch(f"/api/worksheets/{theirs['id']}/", json={"title": "x"}).status_code
            == 404
        )
        assert auth_api.delete(f"/api/worksheets/{theirs['id']}/").status_code == 404

    def test_deleting_story_deletes_its_worksheets(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"])

        auth_api.delete(f"/api/stories/{story['id']}/")

        assert auth_api.get(f"/api/worksheets/{worksheet['id']}/").status_code == 404


class TestPdf:
    @pytest.mark.parametrize("worksheet_type", WORKSHEET_TYPES)
    def test_every_type_renders_a_pdf(self, auth_api, story, worksheet_type):
        worksheet = generate_worksheet(auth_api, story["id"], worksheet_type)

        response = auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/")

        assert response.status_code == 200
        assert response.headers["Content-Type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert f"worksheet-{worksheet['id']}-" in response.headers["Content-Disposition"]
        assert worksheet["title"] in pdf_text(response.content)

    @pytest.mark.parametrize(
        "page_size, width", [(None, 612), ("letter", 612), ("a4", 595), ("A4", 595)]
    )
    def test_page_size(self, auth_api, story, page_size, width):
        worksheet = generate_worksheet(auth_api, story["id"], "word_search")
        params = {"page_size": page_size} if page_size else None

        response = auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/", params=params)

        assert response.status_code == 200
        page = PdfReader(io.BytesIO(response.content)).pages[0]
        assert round(page.mediabox.width) == width

    @pytest.mark.parametrize(
        "accept",
        ["application/pdf", "application/json", "*/*", "application/json, application/pdf"],
    )
    def test_any_reasonable_accept_header_gets_the_pdf(self, auth_api, story, accept):
        worksheet = generate_worksheet(auth_api, story["id"])

        response = auth_api.post(
            f"/api/worksheets/{worksheet['id']}/pdf/", headers={"Accept": accept}
        )

        assert response.status_code == 200, response.text
        assert response.content.startswith(b"%PDF")

    def test_errors_are_json_even_when_asking_for_a_pdf(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"])

        response = auth_api.post(
            f"/api/worksheets/{worksheet['id']}/pdf/",
            params={"page_size": "legal"},
            headers={"Accept": "application/pdf"},
        )

        assert response.status_code == 400
        assert response.headers["Content-Type"].startswith("application/json")
        assert "page_size" in response.json()

    def test_unknown_page_size_is_400(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"])

        response = auth_api.post(
            f"/api/worksheets/{worksheet['id']}/pdf/", params={"page_size": "legal"}
        )

        assert response.status_code == 400
        assert "page_size" in response.json()

    def test_pdf_contains_items_and_answer_key(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")

        text = pdf_text(auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/").content)

        for item in worksheet["content"]:
            assert item["statement"] in text
        assert "Answer Key" in text

    def test_answer_key_can_be_left_out(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")
        auth_api.patch(f"/api/worksheets/{worksheet['id']}/", json={"include_answer_key": False})

        text = pdf_text(auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/").content)

        assert "Answer Key" not in text

    def test_nkjv_pdf_carries_copyright_notice(self, auth_api, story):
        assert story["translation"] == "NKJV"
        worksheet = generate_worksheet(auth_api, story["id"])

        text = pdf_text(auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/").content)

        assert "New King James Version" in text
        assert "Thomas Nelson" in text

    def test_public_domain_pdf_has_no_notice(self, auth_api):
        bsb_story = generate_story(auth_api, translation="BSB")
        worksheet = generate_worksheet(auth_api, bsb_story["id"])

        text = pdf_text(auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/").content)

        assert "Thomas Nelson" not in text
        assert NKJV_NOTICE not in text

    def test_markup_in_edited_text_is_rendered_safely(self, auth_api, story):
        worksheet = generate_worksheet(auth_api, story["id"], "true_false")
        auth_api.patch(
            f"/api/worksheets/{worksheet['id']}/",
            json={
                "title": "<b>Unclosed & <font>tags",
                "content": [{"statement": "<i>x", "answer": "True"}],
            },
        )

        response = auth_api.post(f"/api/worksheets/{worksheet['id']}/pdf/")

        assert response.status_code == 200
        assert "<b>Unclosed & <font>tags" in pdf_text(response.content)

    def test_other_users_pdf_is_404(self, auth_api, other_api):
        theirs = generate_worksheet(other_api, generate_story(other_api)["id"])

        assert auth_api.post(f"/api/worksheets/{theirs['id']}/pdf/").status_code == 404
