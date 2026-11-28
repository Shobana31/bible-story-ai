import dataclasses

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.age_groups.models import AgeGroup, ReadingLevel
from apps.bible.serializers import BibleReferenceField, ScriptureSerializer
from apps.core.translations import Translation, copyright_notice
from services.bible.passages import PassageUnavailable, get_passage

from .models import Question, Story


class StoryGenerateSerializer(serializers.Serializer):
    bible_reference = BibleReferenceField()
    age_group = serializers.SlugRelatedField(slug_field="code", queryset=AgeGroup.objects.all())
    reading_level = serializers.ChoiceField(choices=ReadingLevel.choices, required=False)
    translation = serializers.ChoiceField(choices=Translation.choices, required=False)
    output_type = serializers.ChoiceField(
        choices=Story.OutputType.choices, default=Story.OutputType.STORY_AND_QUESTIONS
    )


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ["id", "question_type", "prompt", "options", "answer", "order"]


class ActivitySerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["game", "craft", "drama", "song", "prayer"])
    title = serializers.CharField()
    instructions = serializers.CharField()
    materials = serializers.ListField(child=serializers.CharField())
    minutes = serializers.IntegerField()


class LessonStepSerializer(serializers.Serializer):
    title = serializers.CharField()
    minutes = serializers.IntegerField()
    description = serializers.CharField()


class LessonPlanSerializer(serializers.Serializer):
    objective = serializers.CharField()
    steps = LessonStepSerializer(many=True)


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
    scripture = serializers.SerializerMethodField()
    activities = ActivitySerializer(many=True, read_only=True)
    lesson_plan = LessonPlanSerializer(read_only=True, allow_null=True)

    class Meta(StoryListSerializer.Meta):
        fields = [
            *StoryListSerializer.Meta.fields,
            "requested_translation",
            "scripture",
            "story_text",
            "moral_lesson",
            "memory_verse_reference",
            "memory_verse_text",
            "questions",
            "activities",
            "lesson_plan",
            "copyright_notice",
            "ai_request",
            "updated_at",
        ]

    def get_copyright_notice(self, obj: Story) -> str:
        return copyright_notice(obj.translation)

    @extend_schema_field(ScriptureSerializer(allow_null=True))
    def get_scripture(self, obj: Story) -> dict | None:
        """The passage text from the Bible database, in the story's translation."""
        try:
            passage = get_passage(obj.bible_reference, obj.translation)
        except PassageUnavailable:
            return None
        if obj.requested_translation:
            passage = dataclasses.replace(passage, requested_translation=obj.requested_translation)
        return ScriptureSerializer(passage).data
