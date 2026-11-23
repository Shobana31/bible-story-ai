import datetime as dt

from rest_framework import serializers

from apps.age_groups.models import AgeGroup
from apps.core.translations import Translation

from .models import ReadingPlan, ReadingPlanDay

MAX_DAYS = 30


class ReadingPlanCreateSerializer(serializers.Serializer):
    theme = serializers.CharField(max_length=200)
    age_group = serializers.SlugRelatedField(slug_field="code", queryset=AgeGroup.objects.all())
    days = serializers.IntegerField(min_value=1, max_value=MAX_DAYS)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    translation = serializers.ChoiceField(choices=Translation.choices, required=False)
    start_date = serializers.DateField(required=False, allow_null=True)

    def validate_theme(self, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise serializers.ValidationError("Theme must be at least 3 characters.")
        return value


class ReadingPlanDaySerializer(serializers.ModelSerializer):
    date = serializers.SerializerMethodField()

    class Meta:
        model = ReadingPlanDay
        fields = ["day_number", "date", "bible_reference", "title", "focus"]

    def get_date(self, obj: ReadingPlanDay) -> dt.date | None:
        start = obj.plan.start_date
        return start + dt.timedelta(days=obj.day_number - 1) if start else None


class ReadingPlanSerializer(serializers.ModelSerializer):
    age_group = serializers.SlugRelatedField(slug_field="code", read_only=True)
    days = ReadingPlanDaySerializer(many=True, read_only=True)

    class Meta:
        model = ReadingPlan
        fields = [
            "id",
            "title",
            "theme",
            "age_group",
            "translation",
            "start_date",
            "days",
            "ai_request",
            "created_at",
        ]
