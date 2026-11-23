from django.contrib import admin

from .models import AgeGroup


@admin.register(AgeGroup)
class AgeGroupAdmin(admin.ModelAdmin):
    list_display = ["code", "label", "default_reading_level", "max_sentence_words"]
