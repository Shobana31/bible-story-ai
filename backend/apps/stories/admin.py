from django.contrib import admin

from .models import Question, Story


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ["title", "bible_reference", "translation", "age_group", "owner", "created_at"]
    list_filter = ["translation", "age_group", "output_type"]
    search_fields = ["title", "bible_reference"]
    inlines = [QuestionInline]
