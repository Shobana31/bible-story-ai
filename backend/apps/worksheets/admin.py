from django.contrib import admin

from .models import Worksheet


@admin.register(Worksheet)
class WorksheetAdmin(admin.ModelAdmin):
    list_display = ["title", "worksheet_type", "story", "owner", "created_at"]
    list_filter = ["worksheet_type"]
