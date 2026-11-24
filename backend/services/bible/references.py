"""Bible reference parser and validator.

Turns what people (or the AI) type into a checked, canonical reference:

    parse_reference("dan 6:10-23")   -> Daniel 6:10-23
    parse_reference("Genesis 6-9")   -> Genesis 6-9
    parse_reference("1 Jn 4:7,8")    -> 1 John 4:7,8
    parse_reference("Daniel 13")     -> InvalidReference("Daniel has 12 chapters.")

Validation uses the static versification (no database needed), which is the
same numbering the loaded KJV/BSB/NKJV verses use.
"""

import re
from dataclasses import dataclass

from .books import BookInfo, BookLookupError, find_book

MAX_REFERENCE_LENGTH = 100


class InvalidReference(ValueError):
    """The text is not a valid Bible reference. `str(err)` is user-facing."""


@dataclass(frozen=True)
class Segment:
    """A continuous run of verses, inclusive at both ends."""

    start_chapter: int
    start_verse: int
    end_chapter: int
    end_verse: int


@dataclass(frozen=True)
class ParsedReference:
    book: BookInfo
    segments: tuple[Segment, ...]
    canonical: str

    def __str__(self) -> str:
        return self.canonical

    def verse_keys(self) -> list[tuple[int, int]]:
        """Every (chapter, verse) the reference covers, in order."""
        keys: list[tuple[int, int]] = []
        for seg in self.segments:
            for chapter in range(seg.start_chapter, seg.end_chapter + 1):
                first = seg.start_verse if chapter == seg.start_chapter else 1
                last = (
                    seg.end_verse if chapter == seg.end_chapter else self.book.verse_count(chapter)
                )
                keys.extend((chapter, verse) for verse in range(first, last + 1))
        return keys

    @property
    def verse_count(self) -> int:
        return len(self.verse_keys())

    @property
    def chapters(self) -> list[int]:
        return sorted({chapter for chapter, _ in self.verse_keys()})

    def first_verse(self) -> "ParsedReference":
        chapter, verse = self.verse_keys()[0]
        return parse_reference(f"{self.book.ref_name} {chapter}:{verse}")

    def contains(self, other: "ParsedReference") -> bool:
        return other.book.number == self.book.number and set(other.verse_keys()) <= set(
            self.verse_keys()
        )


_SPLIT = re.compile(r"^(?P<book>(?:[1-3]\s*)?[^\d]+?)\s*(?P<rest>\d.*)?$")
_CHAPTERS = re.compile(r"^(\d{1,3})(?:-(\d{1,3}))?$")
_CROSS_CHAPTER = re.compile(r"^(\d{1,3}):(\d{1,3})-(\d{1,3}):(\d{1,3})$")
_VERSES = re.compile(r"^(\d{1,3}):(\d{1,3}(?:-\d{1,3})?(?:,\d{1,3}(?:-\d{1,3})?)*)$")

FORMAT_HINT = "Use a reference such as 'Daniel 6', 'Daniel 6:10-23' or 'Genesis 6-9'."


def _clean(text: str) -> str:
    text = " ".join(str(text).split())
    text = re.sub(r"[‐-―−]", "-", text)  # en/em dashes, minus sign
    return re.sub(r"\s*([:,\-])\s*", r"\1", text)


def _check_chapter(book: BookInfo, chapter: int) -> None:
    if chapter < 1:
        raise InvalidReference("Chapter numbers start at 1.")
    if chapter > book.chapter_count:
        if book.chapter_count == 1:
            raise InvalidReference(
                f"{book.name} has only 1 chapter. For a verse, write '{book.ref_name} 1:{chapter}'."
            )
        raise InvalidReference(f"{book.name} has {book.chapter_count} chapters.")


def _check_verse(book: BookInfo, chapter: int, verse: int) -> None:
    count = book.verse_count(chapter)
    if verse < 1:
        raise InvalidReference("Verse numbers start at 1.")
    if verse > count:
        raise InvalidReference(f"{book.ref_name} {chapter} has {count} verses.")


def parse_reference(text: str) -> ParsedReference:
    """Parse and validate `text`; raise InvalidReference with a friendly message if invalid."""
    if text is None or not str(text).strip():
        raise InvalidReference(f"Enter a Bible reference. {FORMAT_HINT}")
    if len(str(text)) > MAX_REFERENCE_LENGTH:
        raise InvalidReference(f"A reference can be at most {MAX_REFERENCE_LENGTH} characters.")

    cleaned = _clean(text)
    match = _SPLIT.match(cleaned)
    if not match:
        raise InvalidReference(f"'{cleaned}' is not a Bible reference. {FORMAT_HINT}")
    try:
        book = find_book(match.group("book"))
    except BookLookupError as err:
        raise InvalidReference(str(err)) from err

    rest = match.group("rest")
    if not rest:
        raise InvalidReference(f"Add a chapter, for example '{book.ref_name} 1'.")

    segments: list[Segment]
    if m := _CHAPTERS.match(rest):
        first = int(m.group(1))
        last = int(m.group(2) or first)
        _check_chapter(book, first)
        _check_chapter(book, last)
        if last < first:
            raise InvalidReference("A chapter range must go forwards, e.g. 'Genesis 6-9'.")
        segments = [Segment(first, 1, last, book.verse_count(last))]
        canonical = f"{book.ref_name} {first}" + (f"-{last}" if last != first else "")
    elif m := _CROSS_CHAPTER.match(rest):
        c1, v1, c2, v2 = (int(g) for g in m.groups())
        _check_chapter(book, c1)
        _check_chapter(book, c2)
        _check_verse(book, c1, v1)
        _check_verse(book, c2, v2)
        if (c2, v2) <= (c1, v1):
            raise InvalidReference("A verse range must go forwards, e.g. 'Genesis 6:9-9:17'.")
        segments = [Segment(c1, v1, c2, v2)]
        canonical = (
            f"{book.ref_name} {c1}:{v1}-{v2}"
            if c1 == c2
            else f"{book.ref_name} {c1}:{v1}-{c2}:{v2}"
        )
    elif m := _VERSES.match(rest):
        chapter = int(m.group(1))
        _check_chapter(book, chapter)
        segments, parts = [], []
        for piece in m.group(2).split(","):
            start, _, end = piece.partition("-")
            v1, v2 = int(start), int(end or start)
            _check_verse(book, chapter, v1)
            _check_verse(book, chapter, v2)
            if v2 < v1:
                raise InvalidReference("A verse range must go forwards, e.g. 'Daniel 6:10-23'.")
            if segments and v1 <= segments[-1].end_verse:
                raise InvalidReference("List verses in order without repeats, e.g. 'John 3:16,18'.")
            segments.append(Segment(chapter, v1, chapter, v2))
            parts.append(f"{v1}-{v2}" if v2 != v1 else f"{v1}")
        canonical = f"{book.ref_name} {chapter}:{','.join(parts)}"
    else:
        raise InvalidReference(f"'{cleaned}' is not a Bible reference. {FORMAT_HINT}")

    return ParsedReference(book=book, segments=tuple(segments), canonical=canonical)


def is_valid_reference(text: str) -> bool:
    try:
        parse_reference(text)
    except InvalidReference:
        return False
    return True
