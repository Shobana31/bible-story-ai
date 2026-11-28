from rest_framework import serializers

from .models import AIGenerationRequest


class AIGenerationRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIGenerationRequest
        fields = [
            "id",
            "request_type",
            "status",
            "provider",
            "model_name",
            "prompt_version",
            "input_payload",
            "raw_output",
            "parsed_output",
            "error_message",
            "latency_ms",
            "attempts",
            "attempt_log",
            "prompt_tokens",
            "output_tokens",
            "created_at",
        ]
        read_only_fields = fields
