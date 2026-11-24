"""Fetch scripture text from the database, with translation fallback.

NKJV holds only curated story passages. When a passage is not fully loaded
in the requested translation, `resolve_passage` returns it in the fallback
translation (BSB) and marks the result so the UI can say so.
"""

from dataclasses import dataclass, field

from django.conf import settings
from django.db.models import Count, Q

from apps.bible.models import Verse
from apps.core.translations import Translation, copyright_notice

from .references import ParsedReference, parse_reference

# Longest passage one story or one API call may use (Genesis 6-9 is 97 verses).
MAX_PASSAGE_VERSES = 200


class PassageUnavailable(Exception):
    """The passage is not (fully) loaded in the translation asked for."""


@dataclass(frozen=True)
class PassageVerse:
    chapter: int
    verse: int
    text: str


@dataclass(frozen=True)
class Passage:
    reference: ParsedReference
    translation: str
    requested_translation: str
    verses: tuple[PassageVerse, ...] = field(repr=False)

    @property
    def fell_back(self) -> bool:
        return self.translation != self.requested_translation

    @property
    def text(self) -> str:
        """Verse texts joined with spaces; verses a translation omits are skipped."""
        return " ".join(v.text for v in self.verses if v.text)

    @property
    def copyright_notice(self) -> str:
        return copyright_notice(self.translation)

    @property
    def note(self) -> str:
        if not self.fell_back:
            return ""
        return (
            f"{self.requested_translation} text for {self.reference} isn't available, "
            f"so the {Translation(self.translation).label} ({self.translation}) is shown."
        )

    def subset(self, reference: ParsedReference) -> "Passage":
        """The part of this passage covered by `reference` (which must lie inside it)."""
        wanted = set(reference.verse_keys())
        return Passage(
            reference=reference,
            translation=self.translation,
            requested_translation=self.requested_translation,
            verses=tuple(v for v in self.verses if (v.chapter, v.verse) in wanted),
        )


def _segment_filter(ref: ParsedReference) -> Q:
    query = Q()
    for seg in ref.segments:
        if seg.start_chapter == seg.end_chapter:
            query |= Q(chapter=seg.start_chapter, verse__gte=seg.start_verse) & Q(
                verse__lte=seg.end_verse
            )
        else:
            query |= (
                Q(chapter=seg.start_chapter, verse__gte=seg.start_verse)
                | Q(chapter__gt=seg.start_chapter, chapter__lt=seg.end_chapter)
                | Q(chapter=seg.end_chapter, verse__lte=seg.end_verse)
            )
    return query


def get_passage(ref: ParsedReference | str, translation: str) -> Passage:
    """The passage in exactly this translation; PassageUnavailable if any verse is missing."""
    if isinstance(ref, str):
        ref = parse_reference(ref)
    rows = (
        Verse.objects.filter(translation=translation, book_id=ref.book.number)
        .filter(_segment_filter(ref))
        .order_by("chapter", "verse")
        .values_list("chapter", "verse", "text")
    )
    verses = tuple(PassageVerse(*row) for row in rows)
    if [(v.chapter, v.verse) for v in verses] != ref.verse_keys():
        raise PassageUnavailable(f"{ref} is not loaded in {translation}.")
    if not any(v.text for v in verses):
        raise PassageUnavailable(f"{ref} has no text in {translation}.")
    return Passage(
        reference=ref, translation=translation, requested_translation=translation, verses=verses
    )


def resolve_passage(ref: ParsedReference | str, requested: str | None = None) -> Passage:
    """The passage in `requested` (default translation), else in the fallback translation."""
    requested = requested or settings.DEFAULT_TRANSLATION
    try:
        return get_passage(ref, requested)
    except PassageUnavailable:
        fallback = settings.FALLBACK_TRANSLATION
        if fallback == requested:
            raise
        passage = get_passage(ref, fallback)
        return Passage(
            reference=passage.reference,
            translation=passage.translation,
            requested_translation=requested,
            verses=passage.verses,
        )


def loaded_verse_counts() -> dict[str, int]:
    """Non-empty verses loaded per translation, e.g. {'KJV': 31102, 'BSB': 31086, 'NKJV': 0}."""
    counts = dict(
        Verse.objects.exclude(text="")
        .values_list("translation")
        .annotate(n=Count("id"))
        .values_list("translation", "n")
    )
    return {code: counts.get(code, 0) for code in Translation.values}
