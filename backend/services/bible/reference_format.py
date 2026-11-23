"""Lightweight format check for Bible references.

Phase 2 only checks that a reference is *shaped* like one (book + chapter,
optional verses). Phase 3 replaces this with a parser that validates against
the stored books, chapters and verses.
"""

import re

REFERENCE_PATTERN = re.compile(
    r"""^
    (?P<book>(?:[1-3]\s?)?[A-Za-z]+(?:\s[A-Za-z]+)*)   # Daniel, 1 Samuel, Song of Solomon
    \s+
    (?P<chapter>\d{1,3})
    (?:
        -(?P<end_chapter>\d{1,3})                      # Genesis 6-9
      | :(?P<verse>\d{1,3})(?:-(?P<end_verse>\d{1,3}))? # Daniel 6:10, Daniel 6:10-23
        (?:,\s?\d{1,3})*                               # 1 John 4:7,8
    )?
    $""",
    re.VERBOSE,
)


def normalize_reference(text: str) -> str:
    """Trim and collapse internal whitespace."""
    return " ".join(text.split())


def is_well_formed_reference(text: str) -> bool:
    return bool(REFERENCE_PATTERN.match(normalize_reference(text)))


def first_verse_of(reference: str) -> str:
    """'Daniel 6' -> 'Daniel 6:1'; 'Daniel 6:10-23' -> 'Daniel 6:10'."""
    match = REFERENCE_PATTERN.match(normalize_reference(reference))
    if not match:
        return reference
    verse = match.group("verse") or "1"
    return f"{match.group('book')} {match.group('chapter')}:{verse}"
