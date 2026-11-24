"""Database validation for the Bible knowledge source.

Checks that what is stored in PostgreSQL matches the versification exactly
(per book and per chapter), that the loader rejects bad files without touching
existing data, and that NKJV stays within its curated-passage limit.
"""

import pytest
from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Max

from apps.bible.models import Book, Chapter, Verse
from services.bible.books import BOOKS
from services.bible.loader import BibleLoadError, VerseRow, load_file, load_translation
from services.bible.passages import (
    PassageUnavailable,
    get_passage,
    loaded_verse_counts,
    resolve_passage,
)
from services.bible.versification import VERSE_COUNTS
from tests.bible_data import NKJV_STUB_PASSAGES, nkjv_stub_text

pytestmark = pytest.mark.db


@pytest.fixture(autouse=True)
def _bible(bible_data, db):
    return bible_data


class TestStoredVersification:
    def test_books_and_chapters_seeded(self):
        assert Book.objects.count() == 66
        assert Chapter.objects.count() == 1189
        assert list(Book.objects.values_list("name", flat=True)) == [b.name for b in BOOKS]

    def test_chapter_rows_match_versification(self):
        stored = {
            (c.book_id, c.number): c.verse_count
            for c in Chapter.objects.all().only("book", "number", "verse_count")
        }
        expected = {
            (book, chapter): count
            for book, counts in VERSE_COUNTS.items()
            for chapter, count in enumerate(counts, start=1)
        }
        assert stored == expected

    @pytest.mark.parametrize("translation", ["KJV", "BSB"])
    def test_verse_counts_per_book(self, translation):
        stored = dict(
            Verse.objects.filter(translation=translation)
            .values_list("book_id")
            .annotate(n=Count("id"))
            .values_list("book_id", "n")
        )
        assert stored == {b.number: b.total_verses for b in BOOKS}

    @pytest.mark.parametrize("translation", ["KJV", "BSB"])
    def test_highest_verse_per_chapter_raw_sql(self, translation):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT book_id, chapter, MAX(verse), COUNT(*) FROM bible_verse "
                "WHERE translation = %s GROUP BY book_id, chapter",
                [translation],
            )
            rows = cursor.fetchall()

        assert len(rows) == 1189
        for book, chapter, highest, count in rows:
            assert highest == count == VERSE_COUNTS[book][chapter - 1], (book, chapter)

    def test_totals(self, bible_data):
        assert bible_data == {"KJV": 31102, "BSB": 31102, "NKJV": 34}
        assert Verse.objects.filter(translation="KJV").aggregate(Max("verse"))["verse__max"] == 176


class TestVerseText:
    @pytest.mark.parametrize(
        "translation, reference, starts_with",
        [
            ("KJV", "Genesis 1:1", "In the beginning God created the heaven and the earth."),
            ("BSB", "Genesis 1:1", "In the beginning God created the heavens and the earth."),
            ("KJV", "John 3:16", "For God so loved the world"),
            ("BSB", "John 3:16", "For God so loved the world"),
            ("KJV", "Daniel 6:10", "Now when Daniel knew that the writing was signed"),
            ("BSB", "Revelation 22:21", "The grace of the Lord Jesus be with all the saints."),
        ],
    )
    def test_spot_checks(self, translation, reference, starts_with):
        assert get_passage(reference, translation).text.startswith(starts_with)

    def test_kjv_translator_brackets_are_removed(self):
        assert not Verse.objects.filter(translation="KJV", text__contains="[").exists()
        assert get_passage("Psalm 23:1", "KJV").text == (
            "A Psalm of David. The LORD is my shepherd; I shall not want."
        )

    def test_no_stray_whitespace(self):
        assert not Verse.objects.filter(text__regex=r"(^\s|\s$|\s\s)").exists()

    def test_bsb_omitted_verses_are_kept_empty_and_skipped(self):
        empty = Verse.objects.get(translation="BSB", book__name="Matthew", chapter=17, verse=21)
        assert empty.text == ""
        passage = get_passage("Matthew 17:20-22", "BSB")
        assert len(passage.verses) == 3
        assert "  " not in passage.text

    def test_unique_constraint(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            Verse.objects.create(translation="KJV", book_id=1, chapter=1, verse=1, text="dup")


class TestNkjv:
    def test_only_curated_passages_are_stored(self):
        stored = Verse.objects.filter(translation="NKJV")
        assert 0 < stored.count() <= settings.NKJV_MAX_VERSES
        assert set(stored.values_list("book__name", flat=True)) == {"Daniel", "Psalms"}

    def test_curated_passage_is_served_in_nkjv(self):
        passage = resolve_passage("Daniel 6:10", "NKJV")
        assert passage.translation == "NKJV" and not passage.fell_back
        assert passage.text == nkjv_stub_text("Daniel 6:10")
        assert "Thomas Nelson" in passage.copyright_notice

    def test_other_passages_fall_back_to_bsb(self):
        passage = resolve_passage("Luke 15:11-32", "NKJV")
        assert passage.translation == "BSB"
        assert passage.requested_translation == "NKJV"
        assert passage.fell_back
        assert "NKJV text for Luke 15:11-32 isn't available" in passage.note
        assert passage.copyright_notice == ""

    def test_partly_loaded_passage_falls_back_as_a_whole(self):
        # Daniel 6 is curated, Daniel 7 is not: never mix translations in one passage.
        passage = resolve_passage("Daniel 6:28-7:1", "NKJV")
        assert passage.translation == "BSB"

    def test_get_passage_does_not_fall_back(self):
        with pytest.raises(PassageUnavailable):
            get_passage("Luke 15", "NKJV")

    def test_loaded_counts(self):
        assert loaded_verse_counts() == {"KJV": 31102, "BSB": 31086, "NKJV": 34}
        assert len(NKJV_STUB_PASSAGES) == 2


class TestLoaderRejectsBadFiles:
    """Every check runs before writing, so existing verses are never touched."""

    def _write(self, tmp_path, lines):
        path = tmp_path / "bible.txt"
        path.write_text("Header line\n" + "\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_unknown_book(self, tmp_path):
        path = self._write(tmp_path, ["Hezekiah 1:1\tNot a book."])
        with pytest.raises(BibleLoadError, match="not a book of the Bible"):
            load_file("NKJV", path)

    def test_verse_outside_versification(self, tmp_path):
        path = self._write(tmp_path, ["Daniel 13:1\tNo such chapter."])
        with pytest.raises(BibleLoadError, match="does not exist"):
            load_file("NKJV", path)

    def test_duplicate_verse(self, tmp_path):
        path = self._write(tmp_path, ["Daniel 6:1\tOne.", "Daniel 6:1\tAgain."])
        with pytest.raises(BibleLoadError, match="appears twice"):
            load_file("NKJV", path)

    def test_incomplete_full_translation(self, tmp_path):
        path = self._write(tmp_path, ["Genesis 1:1\tIn the beginning."])
        with pytest.raises(BibleLoadError, match="must contain all 31102 verses"):
            load_file("KJV", path)
        assert Verse.objects.filter(translation="KJV").count() == 31102

    def test_nkjv_over_the_500_verse_limit(self):
        rows = [
            VerseRow(1, chapter, verse, "text")
            for chapter, count in enumerate(VERSE_COUNTS[1], start=1)
            for verse in range(1, count + 1)
        ][:501]
        with pytest.raises(BibleLoadError, match="limited to 500 verses"):
            load_translation("NKJV", rows)
        assert Verse.objects.filter(translation="NKJV").count() == 34

    def test_unknown_translation(self):
        with pytest.raises(BibleLoadError, match="Unknown translation"):
            load_translation("NIV", [VerseRow(1, 1, 1, "text")])

    def test_missing_file(self, tmp_path):
        with pytest.raises(BibleLoadError, match="not found"):
            load_file("KJV", tmp_path / "missing.txt")
