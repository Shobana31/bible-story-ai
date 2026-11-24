"""Seed Book and Chapter rows from the static versification."""

from services.bible.books import BOOKS
from services.bible.versification import VERSE_COUNTS


def seed_books(book_model, chapter_model) -> None:
    """Idempotent: safe to run on every migrate."""
    for info in BOOKS:
        book_model.objects.update_or_create(
            number=info.number,
            defaults={
                "name": info.name,
                "ref_name": info.ref_name,
                "testament": info.testament,
                "chapter_count": info.chapter_count,
                "aliases": list(info.aliases),
            },
        )
    existing = set(chapter_model.objects.values_list("book_id", "number"))
    chapter_model.objects.bulk_create(
        chapter_model(book_id=number, number=chapter, verse_count=count)
        for number, counts in VERSE_COUNTS.items()
        for chapter, count in enumerate(counts, start=1)
        if (number, chapter) not in existing
    )
