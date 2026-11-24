"""Bible text for the test database.

KJV and BSB are the real public-domain files from backend/data/bibles/.
NKJV is copyrighted and never in the repo, so tests use a clearly fake
stand-in covering only a few curated passages. That is enough to test the
NKJV path (copyright notice, curated-only storage) and the BSB fallback.
"""

from apps.bible.models import Book, Chapter
from apps.bible.seed import seed_books
from services.bible.loader import VerseRow, load_file, load_translation
from services.bible.references import parse_reference

NKJV_STUB_PASSAGES = ["Daniel 6", "Psalm 23"]


def nkjv_stub_text(reference: str) -> str:
    return f"[NKJV test text for {reference}]"


def nkjv_stub_rows() -> list[VerseRow]:
    rows = []
    for passage in NKJV_STUB_PASSAGES:
        ref = parse_reference(passage)
        for chapter, verse in ref.verse_keys():
            label = f"{ref.book.ref_name} {chapter}:{verse}"
            rows.append(VerseRow(ref.book.number, chapter, verse, nkjv_stub_text(label)))
    return rows


def load_test_bibles() -> dict[str, int]:
    seed_books(Book, Chapter)  # in case an earlier test's flush emptied them
    return {
        "KJV": load_file("KJV"),
        "BSB": load_file("BSB"),
        "NKJV": load_translation("NKJV", nkjv_stub_rows()),
    }
