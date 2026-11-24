"""Scripture storage: books, chapters and verse text per translation.

Book and Chapter rows hold the versification (seeded by migration from
`services.bible`). Verse rows hold the actual text, loaded with
`manage.py load_bible`. Scripture lives only here, never in AI output.
"""

from django.db import models

from apps.core.translations import Translation


class Book(models.Model):
    class Testament(models.TextChoices):
        OLD = "OT", "Old Testament"
        NEW = "NT", "New Testament"

    number = models.PositiveSmallIntegerField(primary_key=True)  # 1 = Genesis ... 66
    name = models.CharField(max_length=40, unique=True)
    ref_name = models.CharField(max_length=40, help_text="Name used in references, e.g. 'Psalm'.")
    testament = models.CharField(max_length=2, choices=Testament.choices)
    chapter_count = models.PositiveSmallIntegerField()
    aliases = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["number"]

    def __str__(self) -> str:
        return self.name


class Chapter(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="chapters")
    number = models.PositiveSmallIntegerField()
    verse_count = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["book", "number"]
        constraints = [
            models.UniqueConstraint(fields=["book", "number"], name="unique_book_chapter")
        ]

    def __str__(self) -> str:
        return f"{self.book.ref_name} {self.number}"


class Verse(models.Model):
    translation = models.CharField(max_length=10, choices=Translation.choices)
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="verses")
    chapter = models.PositiveSmallIntegerField()
    verse = models.PositiveSmallIntegerField()
    text = models.TextField(
        blank=True, help_text="Empty when a translation omits the verse (e.g. BSB Matthew 17:21)."
    )

    class Meta:
        ordering = ["translation", "book", "chapter", "verse"]
        constraints = [
            models.UniqueConstraint(
                fields=["translation", "book", "chapter", "verse"], name="unique_verse"
            )
        ]

    def __str__(self) -> str:
        return f"{self.book.ref_name} {self.chapter}:{self.verse} ({self.translation})"
