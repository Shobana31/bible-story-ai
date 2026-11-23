from django.conf import settings
from django.db import models


class Worksheet(models.Model):
    class WorksheetType(models.TextChoices):
        FILL_IN_BLANKS = "fill_in_blanks", "Fill in the blanks"
        MATCH_FOLLOWING = "match_following", "Match the following"
        MULTIPLE_CHOICE = "multiple_choice", "Multiple choice"
        TRUE_FALSE = "true_false", "True or false"
        WORD_SEARCH = "word_search", "Word search"
        VERSE_TRACING = "verse_tracing", "Bible verse tracing"
        HANDWRITING = "handwriting", "Handwriting practice"
        COLORING = "coloring", "Coloring activity"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="worksheets"
    )
    story = models.ForeignKey("stories.Story", on_delete=models.CASCADE, related_name="worksheets")
    ai_request = models.ForeignKey(
        "ai_requests.AIGenerationRequest",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="worksheets",
    )
    worksheet_type = models.CharField(max_length=30, choices=WorksheetType.choices)
    title = models.CharField(max_length=200)
    instructions = models.TextField()
    content = models.JSONField(help_text="List of items; shape depends on worksheet_type.")
    include_answer_key = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "-created_at"])]

    def __str__(self) -> str:
        return self.title
