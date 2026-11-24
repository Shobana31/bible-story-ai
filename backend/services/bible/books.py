"""The 66 books of the Protestant canon, with the names people type for them.

`name` is the book's title; `ref_name` is how it is written in a reference
("Psalm 23", not "Psalms 23"). Aliases are matched after normalisation (see
`normalize_book_name`), so "Dan.", "dan" and "DAN" are all the same alias.
"""

import difflib
import re
from dataclasses import dataclass

from .versification import VERSE_COUNTS


@dataclass(frozen=True)
class BookInfo:
    number: int
    name: str
    ref_name: str
    testament: str  # "OT" | "NT"
    aliases: tuple[str, ...]

    @property
    def chapter_count(self) -> int:
        return len(VERSE_COUNTS[self.number])

    def verse_count(self, chapter: int) -> int:
        """Verses in `chapter` (0 if the chapter does not exist)."""
        chapters = VERSE_COUNTS[self.number]
        return chapters[chapter - 1] if 1 <= chapter <= len(chapters) else 0

    @property
    def total_verses(self) -> int:
        return sum(VERSE_COUNTS[self.number])


_RAW: list[tuple[str, str, tuple[str, ...]]] = [
    # (name, ref_name, aliases)
    ("Genesis", "Genesis", ("gen", "ge", "gn")),
    ("Exodus", "Exodus", ("exod", "exo", "ex")),
    ("Leviticus", "Leviticus", ("lev", "le", "lv")),
    ("Numbers", "Numbers", ("num", "nu", "nm", "nb")),
    ("Deuteronomy", "Deuteronomy", ("deut", "deu", "dt")),
    ("Joshua", "Joshua", ("josh", "jos", "jsh")),
    ("Judges", "Judges", ("judg", "jdg", "jg", "jdgs")),
    ("Ruth", "Ruth", ("rth", "ru")),
    ("1 Samuel", "1 Samuel", ("1 sam", "1 sa", "1 sm", "1 s")),
    ("2 Samuel", "2 Samuel", ("2 sam", "2 sa", "2 sm", "2 s")),
    ("1 Kings", "1 Kings", ("1 kgs", "1 ki", "1 kin", "1 k")),
    ("2 Kings", "2 Kings", ("2 kgs", "2 ki", "2 kin", "2 k")),
    ("1 Chronicles", "1 Chronicles", ("1 chron", "1 chr", "1 ch")),
    ("2 Chronicles", "2 Chronicles", ("2 chron", "2 chr", "2 ch")),
    ("Ezra", "Ezra", ("ezr", "ez")),
    ("Nehemiah", "Nehemiah", ("neh", "ne")),
    ("Esther", "Esther", ("esth", "est", "es")),
    ("Job", "Job", ("jb",)),
    ("Psalms", "Psalm", ("psalm", "ps", "psa", "pss", "psm", "pslm")),
    ("Proverbs", "Proverbs", ("prov", "pro", "prv", "pr")),
    ("Ecclesiastes", "Ecclesiastes", ("eccles", "eccl", "ecc", "ec", "qoh")),
    (
        "Song of Solomon",
        "Song of Solomon",
        ("song of songs", "song", "sos", "so", "canticles", "cant", "song of sol"),
    ),
    ("Isaiah", "Isaiah", ("isa", "is")),
    ("Jeremiah", "Jeremiah", ("jer", "je", "jr")),
    ("Lamentations", "Lamentations", ("lam", "la")),
    ("Ezekiel", "Ezekiel", ("ezek", "eze", "ezk")),
    ("Daniel", "Daniel", ("dan", "da", "dn")),
    ("Hosea", "Hosea", ("hos", "ho")),
    ("Joel", "Joel", ("jl",)),
    ("Amos", "Amos", ("am",)),
    ("Obadiah", "Obadiah", ("obad", "ob")),
    ("Jonah", "Jonah", ("jnh", "jon")),
    ("Micah", "Micah", ("mic", "mc")),
    ("Nahum", "Nahum", ("nah", "na")),
    ("Habakkuk", "Habakkuk", ("hab", "hb")),
    ("Zephaniah", "Zephaniah", ("zeph", "zep", "zp")),
    ("Haggai", "Haggai", ("hag", "hg")),
    ("Zechariah", "Zechariah", ("zech", "zec", "zc")),
    ("Malachi", "Malachi", ("mal", "ml")),
    ("Matthew", "Matthew", ("matt", "mat", "mt")),
    ("Mark", "Mark", ("mrk", "mar", "mk", "mr")),
    ("Luke", "Luke", ("luk", "lk")),
    ("John", "John", ("joh", "jhn", "jn")),
    ("Acts", "Acts", ("act", "ac", "acts of the apostles")),
    ("Romans", "Romans", ("rom", "ro", "rm")),
    ("1 Corinthians", "1 Corinthians", ("1 cor", "1 co")),
    ("2 Corinthians", "2 Corinthians", ("2 cor", "2 co")),
    ("Galatians", "Galatians", ("gal", "ga")),
    ("Ephesians", "Ephesians", ("eph", "ephes")),
    ("Philippians", "Philippians", ("phil", "php", "pp")),
    ("Colossians", "Colossians", ("col", "co")),
    ("1 Thessalonians", "1 Thessalonians", ("1 thess", "1 thes", "1 th")),
    ("2 Thessalonians", "2 Thessalonians", ("2 thess", "2 thes", "2 th")),
    ("1 Timothy", "1 Timothy", ("1 tim", "1 ti")),
    ("2 Timothy", "2 Timothy", ("2 tim", "2 ti")),
    ("Titus", "Titus", ("tit", "ti")),
    ("Philemon", "Philemon", ("philem", "phm", "phlm")),
    ("Hebrews", "Hebrews", ("heb",)),
    ("James", "James", ("jas", "jm")),
    ("1 Peter", "1 Peter", ("1 pet", "1 pe", "1 pt", "1 p")),
    ("2 Peter", "2 Peter", ("2 pet", "2 pe", "2 pt", "2 p")),
    ("1 John", "1 John", ("1 jn", "1 jhn", "1 jo", "1 joh")),
    ("2 John", "2 John", ("2 jn", "2 jhn", "2 jo", "2 joh")),
    ("3 John", "3 John", ("3 jn", "3 jhn", "3 jo", "3 joh")),
    ("Jude", "Jude", ("jud", "jd")),
    ("Revelation", "Revelation", ("rev", "re", "rv", "revelations", "apocalypse")),
]

BOOKS: tuple[BookInfo, ...] = tuple(
    BookInfo(
        number=n,
        name=name,
        ref_name=ref_name,
        testament="OT" if n <= 39 else "NT",
        aliases=aliases,
    )
    for n, (name, ref_name, aliases) in enumerate(_RAW, start=1)
)
BOOKS_BY_NUMBER: dict[int, BookInfo] = {b.number: b for b in BOOKS}

_ORDINALS = {
    "i": "1",
    "ii": "2",
    "iii": "3",
    "1st": "1",
    "2nd": "2",
    "3rd": "3",
    "first": "1",
    "second": "2",
    "third": "3",
}


def normalize_book_name(text: str) -> str:
    """'I Sam.' -> '1 sam'; '1Jn' -> '1 jn'; 'Song  of Songs' -> 'song of songs'."""
    words = text.lower().replace(".", " ").split()
    if len(words) > 1 and words[0] in _ORDINALS:
        words[0] = _ORDINALS[words[0]]
    return re.sub(r"^([123])(?=[a-z])", r"\1 ", " ".join(words))


def _build_alias_index() -> dict[str, BookInfo]:
    index: dict[str, BookInfo] = {}
    for book in BOOKS:
        for alias in (book.name, book.ref_name, *book.aliases):
            key = normalize_book_name(alias)
            existing = index.get(key)
            if existing and existing is not book:
                raise ValueError(f"Alias '{alias}' used by {existing.name} and {book.name}")
            index[key] = book
    return index


ALIAS_INDEX: dict[str, BookInfo] = _build_alias_index()


class BookLookupError(ValueError):
    pass


def find_book(text: str) -> BookInfo:
    """Resolve a typed book name; also accepts an unambiguous prefix ('Deut', 'Philip')."""
    key = normalize_book_name(text)
    if not key:
        raise BookLookupError("Enter a book name.")
    if key in ALIAS_INDEX:
        return ALIAS_INDEX[key]

    if len(key.replace(" ", "")) >= 3:
        matches = {
            book.number: book
            for alias, book in ALIAS_INDEX.items()
            if alias.startswith(key) and len(alias) > len(key)
        }
        if len(matches) == 1:
            return next(iter(matches.values()))
        if len(matches) > 1:
            names = ", ".join(b.name for b in sorted(matches.values(), key=lambda b: b.number))
            raise BookLookupError(f"'{text.strip()}' could be {names}. Use the full book name.")

    close = difflib.get_close_matches(key, [normalize_book_name(b.name) for b in BOOKS], n=1)
    hint = ""
    if close:
        hint = f" Did you mean {ALIAS_INDEX[close[0]].name}?"
    raise BookLookupError(f"'{text.strip()}' is not a book of the Bible.{hint}")
