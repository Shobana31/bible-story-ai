"""Worksheet PDF builders: content completeness (pypdf text extraction), answer keys,
page sizes, age-aware layout and robustness against edited content.

These render worksheets in memory from plain objects, so they need no database.
"""

import io
import re
from types import SimpleNamespace

import pytest
from pypdf import PdfReader

from apps.core.translations import NKJV_NOTICE
from services.pdf.builders import BUILDERS
from services.pdf.theme import PageSizeError, Theme
from services.pdf.word_search import build_word_search
from services.pdf.worksheet_pdf import _seed, build_worksheet_pdf

pytestmark = pytest.mark.unit

VERSE = "My God sent His angel and shut the lions' mouths, so that they have not hurt me."

CONTENT = {
    "fill_in_blanks": [
        {"sentence": "Daniel prayed _____ times a day.", "answer": "three"},
        {"sentence": "The king threw Daniel into the ___ den.", "answer": "lions"},
        {"sentence": "God sent an _____ to shut the lions' mouths.", "answer": "angel"},
    ],
    "match_following": [
        {"left": "Daniel", "right": "Prayed to God"},
        {"left": "King Darius", "right": "Made a law"},
        {"left": "Angel", "right": "Shut the lions' mouths"},
        {"left": "Lions", "right": "Could not hurt Daniel"},
    ],
    "multiple_choice": [
        {
            "prompt": "How often did Daniel pray?",
            "options": ["Once", "Twice", "Three times"],
            "answer": "Three times",
        },
        {
            "prompt": "Who shut the lions' mouths?",
            "options": ["An angel", "The king"],
            "answer": "An angel",
        },
    ],
    "true_false": [
        {"statement": "Daniel stopped praying.", "answer": "False"},
        {"statement": "God kept Daniel safe.", "answer": "True"},
    ],
    "word_search": [{"word": w} for w in ["DANIEL", "LIONS", "PRAYER", "KING", "ANGEL", "FAITH"]],
    "verse_tracing": [{"reference": "Daniel 6:22", "text": VERSE}],
    "handwriting": [{"text": "God is always with me."}, {"text": "Daniel was brave."}],
    "coloring": [
        {"scene": "Daniel praying by his window", "caption": "God hears me"},
        {"scene": "The lions sleeping", "caption": "God keeps me safe"},
    ],
}
WITH_ANSWERS = {"fill_in_blanks", "match_following", "multiple_choice", "true_false", "word_search"}
WITHOUT_ANSWERS = set(CONTENT) - WITH_ANSWERS


def worksheet(kind: str, content=None, *, ages="6-8", translation="NKJV", answer_key=True, pk=7):
    story = SimpleNamespace(
        bible_reference="Daniel 6", translation=translation, age_group=SimpleNamespace(code=ages)
    )
    return SimpleNamespace(
        pk=pk,
        worksheet_type=kind,
        title=f"Daniel and the Lions ({kind})",
        instructions="Read each one carefully.",
        content=CONTENT[kind] if content is None else content,
        include_answer_key=answer_key,
        story=story,
        get_worksheet_type_display=lambda: kind.replace("_", " ").title(),
    )


def pages(pdf: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(pdf))
    # Collapse whitespace: extraction can split words across lines.
    return [" ".join((page.extract_text() or "").split()) for page in reader.pages]


def text_of(pdf: bytes) -> str:
    return " ".join(pages(pdf))


def worksheet_pages(pdf: bytes) -> str:
    """Text of the pages before the answer key."""
    all_pages = pages(pdf)
    cut = next((n for n, p in enumerate(all_pages) if "Answer Key" in p), len(all_pages))
    return " ".join(all_pages[:cut])


def answer_key(pdf: bytes) -> str:
    all_pages = pages(pdf)
    start = next(n for n, p in enumerate(all_pages) if "Answer Key" in p)
    return " ".join(all_pages[start:])


class TestEveryType:
    def test_there_is_a_builder_for_every_worksheet_type(self):
        from apps.worksheets.models import Worksheet

        assert set(BUILDERS) == set(Worksheet.WorksheetType.values) == set(CONTENT)

    @pytest.mark.parametrize("kind", list(CONTENT))
    def test_renders_a_pdf_with_header_and_footer(self, kind):
        pdf = build_worksheet_pdf(worksheet(kind))

        assert pdf.startswith(b"%PDF")
        first = pages(pdf)[0]
        assert f"Daniel and the Lions ({kind})" in first
        assert "Daniel 6 (NKJV) · Ages 6-8" in first
        assert "Name:" in first and "Date:" in first
        assert "Read each one carefully." in first
        assert "Bible Story AI · Page 1" in first

    @pytest.mark.parametrize("kind", list(CONTENT))
    @pytest.mark.parametrize(
        "size, expected", [("letter", (612, 792)), ("a4", (595, 842)), ("A4", (595, 842))]
    )
    def test_page_size(self, kind, size, expected):
        reader = PdfReader(io.BytesIO(build_worksheet_pdf(worksheet(kind), size)))

        for page in reader.pages:
            assert (round(page.mediabox.width), round(page.mediabox.height)) == expected

    def test_default_page_size_comes_from_settings(self, settings):
        settings.WORKSHEET_PAGE_SIZE = "a4"

        reader = PdfReader(io.BytesIO(build_worksheet_pdf(worksheet("true_false"))))

        assert round(reader.pages[0].mediabox.width) == 595

    def test_unknown_page_size_is_rejected(self):
        with pytest.raises(PageSizeError, match="letter, a4"):
            build_worksheet_pdf(worksheet("true_false"), "legal")

    @pytest.mark.parametrize("kind", sorted(WITH_ANSWERS))
    def test_answer_key_is_on_its_own_page(self, kind):
        all_pages = pages(build_worksheet_pdf(worksheet(kind)))

        assert "Answer Key" not in all_pages[0]
        assert any("Answer Key" in p for p in all_pages[1:])

    @pytest.mark.parametrize("kind", sorted(WITH_ANSWERS))
    def test_answer_key_can_be_left_out(self, kind):
        assert "Answer Key" not in text_of(build_worksheet_pdf(worksheet(kind, answer_key=False)))

    @pytest.mark.parametrize("kind", sorted(WITHOUT_ANSWERS))
    def test_types_without_answers_have_no_answer_key(self, kind):
        assert "Answer Key" not in text_of(build_worksheet_pdf(worksheet(kind)))

    @pytest.mark.parametrize("kind", list(CONTENT))
    def test_nkjv_notice_on_every_page(self, kind):
        for page in pages(build_worksheet_pdf(worksheet(kind))):
            assert " ".join(NKJV_NOTICE.split()) in page

    @pytest.mark.parametrize("kind", list(CONTENT))
    def test_public_domain_has_no_notice(self, kind):
        assert "Thomas Nelson" not in text_of(
            build_worksheet_pdf(worksheet(kind, translation="KJV"))
        )

    @pytest.mark.parametrize("kind", list(CONTENT))
    def test_markup_in_content_is_printed_literally(self, kind):
        nasty = "<b>Bold & <font>broken"
        items = [{key: nasty for key in item} for item in CONTENT[kind]]
        if kind == "word_search":
            items = CONTENT[kind]
        if kind == "true_false":
            items = [{"statement": nasty, "answer": "True"}]

        pdf = build_worksheet_pdf(worksheet(kind, items))

        if kind != "word_search":
            assert nasty in text_of(pdf)

    @pytest.mark.parametrize("kind", list(CONTENT))
    @pytest.mark.parametrize(
        "content",
        [
            [],
            [{}],
            [{"unexpected": "field"}],
            ["not an object", 42, None],
            [{"options": "not a list", "answer": None, "word": 12, "text": None}],
        ],
        ids=["empty", "empty-item", "unknown-keys", "not-objects", "wrong-types"],
    )
    def test_edited_or_malformed_content_still_renders(self, kind, content):
        assert build_worksheet_pdf(worksheet(kind, content)).startswith(b"%PDF")

    def test_unknown_type_falls_back_to_a_generic_layout(self):
        pdf = build_worksheet_pdf(worksheet("mystery", [{"clue": "Lions"}]))

        assert '"clue": "Lions"' in text_of(pdf)

    def test_long_worksheet_flows_over_several_pages(self):
        items = [
            {"sentence": f"Sentence number {n} has a ___ here.", "answer": f"word{n}"}
            for n in range(50)
        ]

        pdf = build_worksheet_pdf(worksheet("fill_in_blanks", items, ages="3-5"))

        assert len(pages(pdf)) > 2
        text = text_of(pdf)
        for n in range(50):
            assert f"Sentence number {n} has a" in text


class TestFillInBlanks:
    def test_sentences_blanks_and_word_bank(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("fill_in_blanks")))

        assert "Word bank" in text
        for n, item in enumerate(CONTENT["fill_in_blanks"], 1):
            before = item["sentence"].split("_")[0].strip()
            assert f"{n}. {before} ____________" in text
            assert item["answer"] in text

    def test_word_bank_is_shuffled_the_same_way_every_time(self):
        first = worksheet_pages(build_worksheet_pdf(worksheet("fill_in_blanks")))

        assert worksheet_pages(build_worksheet_pdf(worksheet("fill_in_blanks"))) == first

    def test_answer_key_lists_answers_in_order(self):
        key = answer_key(build_worksheet_pdf(worksheet("fill_in_blanks")))

        assert "1. three 2. lions 3. angel" in key


class TestMatchFollowing:
    def test_every_pair_is_on_the_sheet(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("match_following")))

        for n, item in enumerate(CONTENT["match_following"], 1):
            assert f"{n}. {item['left']}" in text
            assert item["right"] in text

    def test_right_column_is_shuffled_and_no_pair_starts_matched(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("match_following")))

        for n, item in enumerate(CONTENT["match_following"]):
            assert f"{'ABCD'[n]}. {item['right']}" not in text

    def test_answer_key_letters_point_at_the_right_answers(self):
        pdf = build_worksheet_pdf(worksheet("match_following"))
        text, key = worksheet_pages(pdf), answer_key(pdf)

        for n, item in enumerate(CONTENT["match_following"], 1):
            match = re.search(
                rf"{n}\. ([A-D])\. {re.escape(item['right'])} \(for {re.escape(item['left'])}\)",
                key,
            )
            assert match, f"answer {n} missing from: {key}"
            assert f"{match.group(1)}. {item['right']}" in text


class TestMultipleChoice:
    def test_prompts_and_lettered_options(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("multiple_choice")))

        assert "1. How often did Daniel pray? (a) Once (b) Twice (c) Three times" in text
        assert "2. Who shut the lions' mouths? (a) An angel (b) The king" in text

    def test_answer_key_gives_letter_and_answer(self):
        key = answer_key(build_worksheet_pdf(worksheet("multiple_choice")))

        assert "1. (c) Three times" in key
        assert "2. (a) An angel" in key


class TestTrueFalse:
    def test_statements_with_true_and_false_choices(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("true_false")))

        assert "1. Daniel stopped praying. True False" in text
        assert "2. God kept Daniel safe. True False" in text

    def test_answer_key(self):
        assert "1. False 2. True" in answer_key(build_worksheet_pdf(worksheet("true_false")))


class TestWordSearch:
    def test_grid_and_word_list(self):
        ws = worksheet("word_search")
        puzzle = build_word_search([i["word"] for i in ws.content], "6-8", _seed(ws, ws.content))

        text = worksheet_pages(build_worksheet_pdf(ws))

        assert "Find these words:" in text
        for word in puzzle.words:
            assert f"[ ] {word}" in text
        letters = re.sub(
            r"[^A-Z]", "", text.split("Read each one carefully.")[1].split("Find these words")[0]
        )
        assert letters == "".join("".join(row) for row in puzzle.grid)

    def test_answer_key_gives_every_word_position(self):
        ws = worksheet("word_search")
        puzzle = build_word_search([i["word"] for i in ws.content], "6-8", _seed(ws, ws.content))

        key = answer_key(build_worksheet_pdf(ws))

        for p in puzzle.placements:
            assert f"{p.word}: row {p.row + 1}, column {p.col + 1}," in key

    def test_editing_the_words_gives_a_new_grid(self):
        ws = worksheet("word_search")
        edited = worksheet("word_search", [*ws.content, {"word": "DOVE"}])

        assert _seed(ws, ws.content) != _seed(edited, edited.content)
        assert "[ ] DOVE" in text_of(build_worksheet_pdf(edited))


class TestVerseTracing:
    def test_scripture_block_then_tracing_rows(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("verse_tracing")))

        assert f"Daniel 6:22 {VERSE}" in text  # the scripture block
        assert "Trace the verse:" in text
        assert "Now write it yourself:" in text
        # Shown once to read and once more as dotted letters to trace.
        assert text.count("angel and") >= 2

    def test_missing_verse_text_gives_writing_lines_not_an_error(self):
        pdf = build_worksheet_pdf(
            worksheet("verse_tracing", [{"reference": "Daniel 6:22", "text": ""}])
        )

        assert "Verse text unavailable" in text_of(pdf)


class TestHandwriting:
    def test_each_line_is_shown_and_traced(self):
        text = worksheet_pages(build_worksheet_pdf(worksheet("handwriting")))

        for n, item in enumerate(CONTENT["handwriting"], 1):
            assert f"{n}. Copy: {item['text']}" in text
            assert text.count(item["text"]) >= 3  # label, model row, trace row


class TestColoring:
    def test_one_page_per_picture_with_scene_and_caption(self):
        all_pages = pages(build_worksheet_pdf(worksheet("coloring")))

        assert len(all_pages) == 2
        for page, item in zip(all_pages, CONTENT["coloring"], strict=True):
            assert f"Draw and color: {item['scene']}" in page
            assert item["caption"] in page


class TestAgeGroups:
    def test_younger_children_get_bigger_text(self):
        small, middle, older = (Theme.for_age_group(a) for a in ("3-5", "6-8", "9-12"))

        assert small.body_size > middle.body_size > older.body_size
        assert small.trace_size > middle.trace_size > older.trace_size

    def test_unknown_age_group_uses_the_middle_theme(self):
        assert Theme.for_age_group("99") == Theme.for_age_group("6-8")

    def test_bigger_text_needs_more_pages(self):
        items = [{"text": f"Line {n}: God is good all the time."} for n in range(8)]

        young = len(pages(build_worksheet_pdf(worksheet("handwriting", items, ages="3-5"))))
        older = len(pages(build_worksheet_pdf(worksheet("handwriting", items, ages="9-12"))))

        assert young > older
