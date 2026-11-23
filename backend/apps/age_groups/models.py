from django.db import models


class ReadingLevel(models.TextChoices):
    BEGINNER = "beginner", "Beginner"
    INTERMEDIATE = "intermediate", "Intermediate"
    ADVANCED = "advanced", "Advanced"


class AgeGroup(models.Model):
    """Audience definition that drives language rules for AI generation."""

    code = models.CharField(max_length=10, unique=True, help_text='e.g. "6-8"')
    label = models.CharField(max_length=60)
    min_age = models.PositiveSmallIntegerField()
    max_age = models.PositiveSmallIntegerField()
    default_reading_level = models.CharField(max_length=20, choices=ReadingLevel.choices)
    max_sentence_words = models.PositiveSmallIntegerField(
        help_text="Upper bound on sentence length used by prompts and AI evaluation."
    )
    guidance = models.TextField(blank=True, help_text="Language and content guidance.")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "min_age"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(min_age__lte=models.F("max_age")),
                name="age_group_min_lte_max",
            )
        ]

    def __str__(self) -> str:
        return self.label
