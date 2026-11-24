"""Load Bible text files into the Verse table.

File format (the openbible.com / bereanbible.com layout), UTF-8, one verse
per line, with any header lines skipped:

    Genesis 1:1<TAB>In the beginning God created the heavens and the earth.

KJV and BSB must be complete (all 31,102 verses). NKJV is a private file of
curated story passages and may hold at most settings.NKJV_MAX_VERSES verses.
Every line is checked against the versification before anything is written,
and the translation is replaced in one transaction.
"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.db import transaction

from apps.bible.models import Verse
from apps.core.translations import Translation

from .books import BOOKS_BY_NUMBER, BookLookupError, find_book
from .versification import VERSE_COUNTS

FULL_TRANSLATIONS = {Translation.KJV.value, Translation.BSB.value}
TOTAL_VERSES = sum(sum(counts) for counts in VERSE_COUNTS.values())
_LINE = re.compile(r"^(?P<book>\S.*?) (?P<chapter>\d+):(?P<verse>\d+)\t(?P<text>.*)$")


class BibleLoadError(ValueError):
    pass


@dataclass(frozen=True)
class VerseRow:
    book: int
    chapter: int
    verse: int
    text: str


def clean_text(translation: str, text: str) -> str:
    text = " ".join(text.split())
    if translation == Translation.KJV:
        # This KJV edition marks words added by the translators with [brackets]
        # (printed in italics in paper Bibles); children see plain text.
        text = text.replace("[", "").replace("]", "")
    return text


def read_bible_file(path: Path, translation: str) -> Iterator[VerseRow]:
    with open(path, encoding="utf-8-sig") as handle:
        for line_number, raw in enumerate(handle, start=1):
            match = _LINE.match(raw.rstrip("\r\n"))
            if not match:
                continue  # title / header lines
            try:
                book = find_book(match.group("book"))
            except BookLookupError as err:
                raise BibleLoadError(f"{path.name} line {line_number}: {err}") from err
            yield VerseRow(
                book=book.number,
                chapter=int(match.group("chapter")),
                verse=int(match.group("verse")),
                text=clean_text(translation, match.group("text")),
            )


def validate_rows(translation: str, rows: Iterable[VerseRow]) -> list[VerseRow]:
    if translation not in Translation.values:
        raise BibleLoadError(f"Unknown translation '{translation}'.")
    rows = list(rows)
    seen: set[tuple[int, int, int]] = set()
    for row in rows:
        book = BOOKS_BY_NUMBER[row.book]
        if not 1 <= row.verse <= book.verse_count(row.chapter):
            raise BibleLoadError(
                f"{book.ref_name} {row.chapter}:{row.verse} does not exist in the versification."
            )
        key = (row.book, row.chapter, row.verse)
        if key in seen:
            raise BibleLoadError(f"{book.ref_name} {row.chapter}:{row.verse} appears twice.")
        seen.add(key)

    if translation in FULL_TRANSLATIONS and len(seen) != TOTAL_VERSES:
        raise BibleLoadError(
            f"{translation} must contain all {TOTAL_VERSES} verses; found {len(seen)}."
        )
    if translation == Translation.NKJV and len(rows) > settings.NKJV_MAX_VERSES:
        raise BibleLoadError(
            f"NKJV is limited to {settings.NKJV_MAX_VERSES} verses (curated story passages "
            f"only); the file has {len(rows)}."
        )
    if not any(row.text for row in rows):
        raise BibleLoadError(f"No verse text found for {translation}.")
    return rows


def load_translation(translation: str, rows: Iterable[VerseRow]) -> int:
    """Validate, then replace every verse of `translation`. Returns the number of verses."""
    rows = validate_rows(translation, rows)
    with transaction.atomic():
        Verse.objects.filter(translation=translation).delete()
        Verse.objects.bulk_create(
            (
                Verse(
                    translation=translation,
                    book_id=row.book,
                    chapter=row.chapter,
                    verse=row.verse,
                    text=row.text,
                )
                for row in rows
            ),
            batch_size=5000,
        )
    return len(rows)


def default_source(translation: str) -> Path:
    if translation == Translation.NKJV:
        return Path(settings.NKJV_FILE)
    return Path(settings.BIBLE_DATA_DIR) / f"{translation.lower()}.txt"


def load_file(translation: str, path: Path | None = None) -> int:
    path = Path(path) if path else default_source(translation)
    if not path.exists():
        raise BibleLoadError(f"{path} not found.")
    return load_translation(translation, read_bible_file(path, translation))
