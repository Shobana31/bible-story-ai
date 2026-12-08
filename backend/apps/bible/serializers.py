from rest_framework import serializers

from apps.core.translations import Translation, copyright_notice
from services.bible.passages import MAX_PASSAGE_VERSES
from services.bible.references import InvalidReference, parse_reference

from .models import Book, Chapter


class BibleReferenceField(serializers.CharField):
    """Accepts any typed reference ('dan 6:10') and returns the canonical form ('Daniel 6:10')."""

    def __init__(self, *, max_verses: int | None = MAX_PASSAGE_VERSES, **kwargs):
        kwargs.setdefault("max_length", 100)
        kwargs.setdefault(
            "help_text", "A Bible reference, e.g. 'Daniel 6', 'Daniel 6:10-23' or 'Genesis 6-9'."
        )
        self.max_verses = max_verses
        super().__init__(**kwargs)

    def to_internal_value(self, data) -> str:
        value = super().to_internal_value(data)
        try:
            ref = parse_reference(value)
        except InvalidReference as err:
            raise serializers.ValidationError(str(err)) from err
        if self.max_verses and ref.verse_count > self.max_verses:
            raise serializers.ValidationError(
                f"{ref} has {ref.verse_count} verses; choose a passage of at most "
                f"{self.max_verses} verses."
            )
        return ref.canonical


class PassageVerseSerializer(serializers.Serializer):
    chapter = serializers.IntegerField()
    verse = serializers.IntegerField()
    text = serializers.CharField(allow_blank=True)


class ScriptureSerializer(serializers.Serializer):
    """A passage as stored in the database, kept apart from AI-written text."""

    reference = serializers.CharField(source="reference.canonical")
    translation = serializers.ChoiceField(choices=Translation.choices)
    requested_translation = serializers.ChoiceField(choices=Translation.choices)
    fell_back = serializers.BooleanField()
    note = serializers.CharField(allow_blank=True)
    copyright_notice = serializers.CharField(allow_blank=True)
    verses = PassageVerseSerializer(many=True)


class PassageQuerySerializer(serializers.Serializer):
    reference = BibleReferenceField()
    translation = serializers.ChoiceField(choices=Translation.choices, required=False)


class ReferenceQuerySerializer(serializers.Serializer):
    reference = BibleReferenceField(max_verses=None)


class ReferenceCheckSerializer(serializers.Serializer):
    reference = serializers.CharField(help_text="Canonical form of the reference.")
    book = serializers.CharField()
    testament = serializers.ChoiceField(choices=Book.Testament.choices)
    chapters = serializers.ListField(child=serializers.IntegerField())
    verse_count = serializers.IntegerField()


class TranslationSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=Translation.choices)
    name = serializers.CharField()
    verse_count = serializers.IntegerField(help_text="Verses with text loaded in the database.")
    is_default = serializers.BooleanField()
    is_fallback = serializers.BooleanField()
    copyright_notice = serializers.CharField(allow_blank=True)

    @staticmethod
    def build(code: str, verse_count: int, default: str, fallback: str) -> dict:
        return {
            "code": code,
            "name": Translation(code).label,
            "verse_count": verse_count,
            "is_default": code == default,
            "is_fallback": code == fallback,
            "copyright_notice": copyright_notice(code),
        }


class ChapterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chapter
        fields = ["number", "verse_count"]


class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ["number", "name", "ref_name", "testament", "chapter_count", "aliases"]


class BookDetailSerializer(BookSerializer):
    chapters = ChapterSerializer(many=True, read_only=True)

    class Meta(BookSerializer.Meta):
        fields = [*BookSerializer.Meta.fields, "chapters"]


class CuratedStorySerializer(serializers.Serializer):
    title = serializers.CharField()
    reference = serializers.CharField()
    book = serializers.CharField()
    testament = serializers.ChoiceField(choices=["OT", "NT"])
