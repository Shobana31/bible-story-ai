from rest_framework import serializers

from apps.age_groups.models import AgeGroup, ReadingLevel
from apps.core.translations import Translation, copyright_notice
from services.bible.reference_format import is_well_formed_reference, normalize_reference

from .models import Question, Story


class StoryGenerateSerializer(serializers.Serializer):
    bible_reference = serializers.CharField(max_length=100)
    age_group = serializers.SlugRelatedField(slug_field="code", queryset=AgeGroup.objects.all())
    reading_level = serializers.ChoiceField(choices=ReadingLevel.choices, required=False)
    translation = serializers.ChoiceField(choices=Translation.choices, required=False)
    output_type = serializers.ChoiceField(
        choices=Story.OutputType.choices, default=Story.OutputType.STORY_AND_QUESTIONS
    )

    def validate_bible_reference(self, value: str) -> str:
        value = normalize_reference(value)
        if not is_well_formed_reference(value):
            raise serializers.ValidationError(
                "Enter a Bible reference such as 'Daniel 6' or 'Luke 15:11-32'."
            )
        return value


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "question_type", "prompt", "options", "answer", "order"]


class StoryListSerializer(serializers.ModelSerializer):
    age_group = serializers.SlugRelatedField(slug_field="code", read_only=True)

    class Meta:
        model = Story
        fields = [
            "id",
            "title",
            "bible_reference",
            "translation",
            "age_group",
            "reading_level",
            "output_type",
            "created_at",
        ]


class StorySerializer(StoryListSerializer):
    questions = QuestionSerializer(many=True, read_only=True)
    copyright_notice = serializers.SerializerMethodField()

    class Meta(StoryListSerializer.Meta):
        fields = [
            *StoryListSerializer.Meta.fields,
            "story_text",
            "moral_lesson",
            "memory_verse_reference",
            "memory_verse_text",
            "questions",
            "copyright_notice",
            "ai_request",
            "updated_at",
        ]

    def get_copyright_notice(self, obj: Story) -> str:
        return copyright_notice(obj.translation)
