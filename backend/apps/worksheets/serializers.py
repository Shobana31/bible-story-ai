from rest_framework import serializers

from apps.core.translations import copyright_notice
from apps.stories.models import Story

from .models import Worksheet


class WorksheetGenerateSerializer(serializers.Serializer):
    story = serializers.PrimaryKeyRelatedField(queryset=Story.objects.none())
    worksheet_type = serializers.ChoiceField(choices=Worksheet.WorksheetType.choices)
    include_answer_key = serializers.BooleanField(default=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            # Only the user's own stories are valid; others look like unknown ids.
            self.fields["story"].queryset = Story.objects.filter(owner=request.user)


class WorksheetSerializer(serializers.ModelSerializer):
    story_title = serializers.CharField(source="story.title", read_only=True)
    bible_reference = serializers.CharField(source="story.bible_reference", read_only=True)
    translation = serializers.CharField(source="story.translation", read_only=True)
    copyright_notice = serializers.SerializerMethodField()

    class Meta:
        model = Worksheet
        fields = [
            "id",
            "story",
            "story_title",
            "bible_reference",
            "translation",
            "worksheet_type",
            "title",
            "instructions",
            "content",
            "include_answer_key",
            "copyright_notice",
            "ai_request",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "story", "worksheet_type", "ai_request", "created_at"]

    def get_copyright_notice(self, obj: Worksheet) -> str:
        return copyright_notice(obj.story.translation)

    def validate_content(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError("Content must be a non-empty list of items.")
        if not all(isinstance(item, dict) for item in value):
            raise serializers.ValidationError("Each content item must be an object.")
        if len(value) > 50:
            raise serializers.ValidationError("A worksheet can have at most 50 items.")
        return value
