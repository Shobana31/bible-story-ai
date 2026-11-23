from django.contrib import admin

from .models import ReadingPlan, ReadingPlanDay


class ReadingPlanDayInline(admin.TabularInline):
    model = ReadingPlanDay
    extra = 0


@admin.register(ReadingPlan)
class ReadingPlanAdmin(admin.ModelAdmin):
    list_display = ["title", "theme", "age_group", "owner", "created_at"]
    inlines = [ReadingPlanDayInline]
