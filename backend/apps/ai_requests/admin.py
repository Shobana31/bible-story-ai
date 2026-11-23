from django.contrib import admin

from .models import AIGenerationRequest


@admin.register(AIGenerationRequest)
class AIGenerationRequestAdmin(admin.ModelAdmin):
    list_display = ["id", "request_type", "status", "provider", "latency_ms", "created_at"]
    list_filter = ["request_type", "status", "provider"]
    readonly_fields = [f.name for f in AIGenerationRequest._meta.fields]
