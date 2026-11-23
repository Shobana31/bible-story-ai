from django.conf import settings
from django.db import models

from apps.age_groups.models import AgeGroup
from apps.core.translations import Translation


class ReadingPlan(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reading_plans"
    )
    ai_request = models.ForeignKey(
        "ai_requests.AIGenerationRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reading_plans",
    )
    title = models.CharField(max_length=200)
    theme = models.CharField(max_length=200)
    age_group = models.ForeignKey(AgeGroup, on_delete=models.PROTECT, related_name="reading_plans")
    translation = models.CharField(max_length=10, choices=Translation.choices)
    start_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return self.title


class ReadingPlanDay(models.Model):
    plan = models.ForeignKey(ReadingPlan, on_delete=models.CASCADE, related_name="days")
    day_number = models.PositiveSmallIntegerField()
    bible_reference = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    focus = models.TextField()

    class Meta:
        ordering = ["day_number"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "day_number"], name="unique_plan_day")
        ]

    def __str__(self) -> str:
        return f"Day {self.day_number}: {self.title}"
