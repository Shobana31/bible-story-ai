from django.conf import settings
from django.db import models


class AIGenerationRequest(models.Model):
    """Audit record for every AI call: input, raw output, validation result.

    Lets any generated item be traced back to the prompt version, provider and
    model that produced it, and lets failures be inspected and replayed.
    """

    class RequestType(models.TextChoices):
        STORY_TEXT = "story_text", "Story text (step 1)"
        STORY = "story", "Story details (step 2)"
        WORKSHEET = "worksheet", "Worksheet"
        READING_PLAN = "reading_plan", "Reading plan"
        CHAT = "chat", "Chat"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Provider failed"
        INVALID_OUTPUT = "invalid_output", "Invalid output"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ai_requests"
    )
    request_type = models.CharField(max_length=20, choices=RequestType.choices)
    input_payload = models.JSONField()
    prompt_version = models.CharField(max_length=50)
    provider = models.CharField(max_length=50)
    model_name = models.CharField(max_length=100, blank=True)
    raw_output = models.TextField(blank=True)
    parsed_output = models.JSONField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=1, help_text="1 + repair attempts.")
    attempt_log = models.JSONField(
        default=list, blank=True, help_text="Error and raw output of each failed attempt."
    )
    prompt_tokens = models.PositiveIntegerField(null=True, blank=True)
    output_tokens = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["owner", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.request_type} #{self.pk} ({self.status})"
