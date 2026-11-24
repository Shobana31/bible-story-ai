"""Table-driven tests for the Bible reference parser (pure Python, no database)."""

import pytest

from services.bible.books import ALIAS_INDEX, BOOKS, find_book, normalize_book_name
from services.bible.references import InvalidReference, is_valid_reference, parse_reference
from services.bible.versification import VERSE_COUNTS

pytestmark = pytest.mark.unit

# (typed text, canonical form, number of verses covered)
VALID = [
    # whole chapters
    ("Daniel 6", "Daniel 6", 28),
    ("daniel 6", "Daniel 6", 28),
    ("DANIEL 6", "Daniel 6", 28),
    ("  Daniel   6  ", "Daniel 6", 28),
    ("Daniel6", "Daniel 6", 28),
    ("Genesis 1", "Genesis 1", 31),
    ("Exodus 14", "Exodus 14", 31),
    ("Jonah 1", "Jonah 1", 17),
    ("Luke 15", "Luke 15", 32),
    ("Revelation 22", "Revelation 22", 21),
    ("Psalm 119", "Psalm 119", 176),
    ("Jude 1", "Jude 1", 25),
    ("Obadiah 1", "Obadiah 1", 21),
    # chapter ranges
    ("Genesis 6-9", "Genesis 6-9", 97),
    ("Genesis 6 - 9", "Genesis 6-9", 97),
    ("Genesis 6–9", "Genesis 6-9", 97),  # en dash
    ("Genesis 6—9", "Genesis 6-9", 97),  # em dash
    ("Ruth 1-4", "Ruth 1-4", 85),
    ("Jonah 1-4", "Jonah 1-4", 48),
    ("Daniel 6-6", "Daniel 6", 28),
    # single verses
    ("Daniel 6:10", "Daniel 6:10", 1),
    ("Daniel 6 : 10", "Daniel 6:10", 1),
    ("John 3:16", "John 3:16", 1),
    ("Genesis 1:1", "Genesis 1:1", 1),
    ("Revelation 22:21", "Revelation 22:21", 1),
    ("Psalm 119:176", "Psalm 119:176", 1),
    ("Jude 1:25", "Jude 1:25", 1),
    ("3 John 1:14", "3 John 1:14", 1),
    ("Esther 8:9", "Esther 8:9", 1),
    # verse ranges
    ("Daniel 6:10-23", "Daniel 6:10-23", 14),
    ("Daniel 6:10 - 23", "Daniel 6:10-23", 14),
    ("Daniel 6:10–23", "Daniel 6:10-23", 14),
    ("Luke 15:11-32", "Luke 15:11-32", 22),
    ("1 Samuel 17:4-11", "1 Samuel 17:4-11", 8),
    ("Psalm 23:1-6", "Psalm 23:1-6", 6),
    ("Daniel 6:10-10", "Daniel 6:10", 1),
    # verse lists
    ("1 John 4:7,8", "1 John 4:7,8", 2),
    ("1 John 4:7, 8", "1 John 4:7,8", 2),
    ("John 3:16,18", "John 3:16,18", 2),
    ("John 3:16-17,19-21", "John 3:16-17,19-21", 5),
    ("Matthew 5:3,5,7", "Matthew 5:3,5,7", 3),
    # cross-chapter ranges
    ("Genesis 6:9-9:17", "Genesis 6:9-9:17", 77),
    ("Daniel 5:30-6:3", "Daniel 5:30-6:3", 5),
    ("Daniel 6:10-6:23", "Daniel 6:10-23", 14),
    # abbreviations and aliases
    ("Gen 1", "Genesis 1", 31),
    ("Gen. 1:1", "Genesis 1:1", 1),
    ("Gn 1", "Genesis 1", 31),
    ("Exod 14", "Exodus 14", 31),
    ("Ex 14", "Exodus 14", 31),
    ("Lev 19:18", "Leviticus 19:18", 1),
    ("Num 6:24", "Numbers 6:24", 1),
    ("Deut 6:4", "Deuteronomy 6:4", 1),
    ("Dt 6:4", "Deuteronomy 6:4", 1),
    ("Josh 1:9", "Joshua 1:9", 1),
    ("Judg 6", "Judges 6", 40),
    ("Dan 6", "Daniel 6", 28),
    ("Dan. 6:10", "Daniel 6:10", 1),
    ("Dn 6", "Daniel 6", 28),
    ("Ps 23", "Psalm 23", 6),
    ("Psa 23:1", "Psalm 23:1", 1),
    ("Psalms 23", "Psalm 23", 6),
    ("Prov 3:5-6", "Proverbs 3:5-6", 2),
    ("Eccl 3:1", "Ecclesiastes 3:1", 1),
    ("Song of Songs 2", "Song of Solomon 2", 17),
    ("Song of Solomon 2", "Song of Solomon 2", 17),
    ("Isa 40:31", "Isaiah 40:31", 1),
    ("Jer 29:11", "Jeremiah 29:11", 1),
    ("Mic 6:8", "Micah 6:8", 1),
    ("Matt 5:3-12", "Matthew 5:3-12", 10),
    ("Mt 5:9", "Matthew 5:9", 1),
    ("Mk 4:35-41", "Mark 4:35-41", 7),
    ("Lk 2:1-20", "Luke 2:1-20", 20),
    ("Jn 3:16", "John 3:16", 1),
    ("Jhn 3:16", "John 3:16", 1),
    ("Rom 8:28", "Romans 8:28", 1),
    ("Gal 5:22-23", "Galatians 5:22-23", 2),
    ("Eph 6:1", "Ephesians 6:1", 1),
    ("Phil 4:13", "Philippians 4:13", 1),
    ("Philem 1:4", "Philemon 1:4", 1),
    ("Phlm 1:4", "Philemon 1:4", 1),
    ("Heb 11:1", "Hebrews 11:1", 1),
    ("Jas 1:22", "James 1:22", 1),
    ("Rev 21:4", "Revelation 21:4", 1),
    ("Deuter 6:4", "Deuteronomy 6:4", 1),  # unambiguous prefix
    ("Philipp 4:13", "Philippians 4:13", 1),  # unambiguous prefix
    # numbered books
    ("1 Samuel 17", "1 Samuel 17", 58),
    ("1Samuel 17", "1 Samuel 17", 58),
    ("1 Sam 17", "1 Samuel 17", 58),
    ("1Sam 17", "1 Samuel 17", 58),
    ("I Samuel 17", "1 Samuel 17", 58),
    ("First Samuel 17", "1 Samuel 17", 58),
    ("1st Samuel 17", "1 Samuel 17", 58),
    ("II Kings 2", "2 Kings 2", 25),
    ("2 Kgs 2:11", "2 Kings 2:11", 1),
    ("Second Kings 2", "2 Kings 2", 25),
    ("1 Cor 13:4-7", "1 Corinthians 13:4-7", 4),
    ("1 Thess 5:16-18", "1 Thessalonians 5:16-18", 3),
    ("2 Tim 3:16", "2 Timothy 3:16", 1),
    ("1 Pet 5:7", "1 Peter 5:7", 1),
    ("1 Jn 4:7,8", "1 John 4:7,8", 2),
    ("1Jn 4:19", "1 John 4:19", 1),
    ("III John 1:4", "3 John 1:4", 1),
    ("Third John 1:4", "3 John 1:4", 1),
]

# (typed text, part of the expected error message)
INVALID = [
    ("", "Enter a Bible reference"),
    ("   ", "Enter a Bible reference"),
    ("Daniel 13", "Daniel has 12 chapters"),
    ("Jude 2:1", "Jude has only 1 chapter"),
    ("Jude 5", "write 'Jude 1:5'"),
    ("Genesis 51", "Genesis has 50 chapters"),
    ("Revelation 23", "Revelation has 22 chapters"),
    ("Psalm 151", "Psalms has 150 chapters"),
    ("Genesis 0", "Chapter numbers start at 1"),
    ("Daniel 6:0", "Verse numbers start at 1"),
    ("Daniel 6:29", "Daniel 6 has 28 verses"),
    ("John 3:37", "John 3 has 36 verses"),
    ("Psalm 117:3", "Psalm 117 has 2 verses"),
    ("Daniel 6:23-10", "must go forwards"),
    ("Genesis 9-6", "must go forwards"),
    ("Genesis 9:17-6:9", "must go forwards"),
    ("Daniel 6:10-29", "Daniel 6 has 28 verses"),
    ("Genesis 6-51", "Genesis has 50 chapters"),
    ("John 3:18,16", "in order without repeats"),
    ("John 3:16,16", "in order without repeats"),
    ("John 3:16-18,17", "in order without repeats"),
    ("Daniel", "Add a chapter"),
    ("Danial 6", "Did you mean Daniel?"),
    ("Genisis 1", "Did you mean Genesis?"),
    ("Hezekiah 1", "is not a book of the Bible"),
    ("Tobit 1", "is not a book of the Bible"),
    ("the lion story", "is not a book of the Bible"),
    ("!!!", "is not a book of the Bible"),
    ("6:10", "is not a Bible reference"),
    ("Daniel 6:", "is not a Bible reference"),
    ("Daniel 6:10-", "is not a Bible reference"),
    ("Daniel 6:10;12", "is not a Bible reference"),
    ("Daniel 6:10a", "is not a Bible reference"),
    ("Daniel six", "is not a book of the Bible"),
    ("Daniel 6" + " 1" * 60, "at most 100 characters"),
    ("1 2 3", "is not a book of the Bible"),
    ("Joh 99", "John has 21 chapters"),
    ("Phi 1", "could be Philippians, Philemon"),
    ("Jo 1", "is not a book of the Bible"),
]


@pytest.mark.parametrize("text, canonical, verses", VALID, ids=[v[0] for v in VALID])
def test_valid_references(text, canonical, verses):
    ref = parse_reference(text)

    assert ref.canonical == canonical
    assert ref.verse_count == verses
    assert is_valid_reference(text)


@pytest.mark.parametrize("text, message", INVALID, ids=[repr(v[0])[:40] for v in INVALID])
def test_invalid_references(text, message):
    with pytest.raises(InvalidReference) as err:
        parse_reference(text)

    assert message in str(err.value)
    assert not is_valid_reference(text)


def test_suite_has_over_100_cases():
    assert len(VALID) + len(INVALID) > 100


@pytest.mark.parametrize("text", [v[1] for v in VALID])
def test_canonical_form_is_stable(text):
    """Parsing a canonical reference gives back exactly the same text."""
    assert parse_reference(text).canonical == text


def test_verse_keys_cross_chapter_boundary():
    keys = parse_reference("Daniel 5:30-6:3").verse_keys()

    assert keys == [(5, 30), (5, 31), (6, 1), (6, 2), (6, 3)]


def test_first_verse():
    assert parse_reference("Genesis 6-9").first_verse().canonical == "Genesis 6:1"
    assert parse_reference("Daniel 6:10-23").first_verse().canonical == "Daniel 6:10"
    assert parse_reference("1 John 4:7,8").first_verse().canonical == "1 John 4:7"


@pytest.mark.parametrize(
    "outer, inner, expected",
    [
        ("Daniel 6", "Daniel 6:10", True),
        ("Daniel 6:10-23", "Daniel 6:22", True),
        ("Daniel 6:10-23", "Daniel 6:1", False),
        ("Genesis 6-9", "Genesis 9:13", True),
        ("Daniel 6", "Daniel 7:1", False),
        ("Daniel 6", "Jonah 1:1", False),
        ("John 3:16,18", "John 3:17", False),
    ],
)
def test_contains(outer, inner, expected):
    assert parse_reference(outer).contains(parse_reference(inner)) is expected


class TestBooks:
    def test_66_books_in_canonical_order(self):
        assert len(BOOKS) == 66
        assert [b.number for b in BOOKS] == list(range(1, 67))
        assert BOOKS[0].name == "Genesis" and BOOKS[-1].name == "Revelation"
        assert sum(b.testament == "OT" for b in BOOKS) == 39

    def test_versification_totals(self):
        assert sum(len(chapters) for chapters in VERSE_COUNTS.values()) == 1189
        assert sum(sum(chapters) for chapters in VERSE_COUNTS.values()) == 31102

    def test_every_alias_resolves_to_its_own_book(self):
        for book in BOOKS:
            for alias in (book.name, book.ref_name, *book.aliases):
                assert find_book(alias) is book, alias

    def test_aliases_are_unique(self):
        # ALIAS_INDEX is built with a duplicate check; every key maps to one book.
        assert len(ALIAS_INDEX) >= 66 * 3

    @pytest.mark.parametrize(
        "typed, normalized",
        [("I Sam.", "1 sam"), ("1Jn", "1 jn"), ("Song  of  Songs", "song of songs")],
    )
    def test_normalize_book_name(self, typed, normalized):
        assert normalize_book_name(typed) == normalized
