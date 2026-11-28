from django.conf import settings
from django.db import models

from apps.age_groups.models import AgeGroup, ReadingLevel
from apps.core.translations import Translation


class Story(models.Model):
    """An AI-written children's retelling of a Bible passage.

    Holds AI text only. Scripture (e.g. the memory verse text) is filled from the
    Bible database, never from model output.
    """

    class OutputType(models.TextChoices):
        STORY_ONLY = "story_only", "Story only"
        STORY_AND_QUESTIONS = "story_and_questions", "Story and questions"
        FULL_LESSON = "full_lesson", "Full lesson (with discussion questions)"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stories"
    )
    ai_request = models.ForeignKey(
        "ai_requests.AIGenerationRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stories",
    )
    title = models.CharField(max_length=200)
    bible_reference = models.CharField(max_length=100)
    translation = models.CharField(
        max_length=10,
        choices=Translation.choices,
        help_text="Translation the scripture is shown in (may be the fallback).",
    )
    requested_translation = models.CharField(max_length=10, choices=Translation.choices, blank=True)
    age_group = models.ForeignKey(AgeGroup, on_delete=models.PROTECT, related_name="stories")
    reading_level = models.CharField(max_length=20, choices=ReadingLevel.choices)
    output_type = models.CharField(max_length=30, choices=OutputType.choices)
    story_text = models.TextField()
    moral_lesson = models.TextField()
    memory_verse_reference = models.CharField(max_length=100, blank=True)
    memory_verse_text = models.TextField(
        blank=True, help_text="Filled from the Bible database, never from AI output."
    )
    activities = models.JSONField(
        default=list, blank=True, help_text="Game/activity ideas (full lessons only)."
    )
    lesson_plan = models.JSONField(
        null=True, blank=True, help_text="Objective and timed steps (full lessons only)."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "stories"
        indexes = [models.Index(fields=["owner", "-created_at"])]

    def __str__(self) -> str:
        return self.title


class Question(models.Model):
    class QuestionType(models.TextChoices):
        MCQ = "mcq", "Multiple choice"
        SHORT_ANSWER = "short_answer", "Short answer"
        TRUE_FALSE = "true_false", "True or false"
        DISCUSSION = "discussion", "Discussion"

    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name="questions")
    question_type = models.CharField(max_length=20, choices=QuestionType.choices)
    prompt = models.TextField()
    options = models.JSONField(default=list, blank=True)
    answer = models.TextField(blank=True)
    order = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(fields=["story", "order"], name="unique_question_order")
        ]

    def __str__(self) -> str:
        return self.prompt[:60]
