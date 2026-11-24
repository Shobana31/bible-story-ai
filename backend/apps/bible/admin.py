from django.contrib import admin

from .models import Book, Chapter, Verse


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["number", "name", "testament", "chapter_count"]
    list_filter = ["testament"]
    search_fields = ["name"]


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ["book", "number", "verse_count"]
    list_filter = ["book__testament"]


@admin.register(Verse)
class VerseAdmin(admin.ModelAdmin):
    list_display = ["__str__", "translation", "text"]
    list_filter = ["translation", "book__testament"]
    search_fields = ["text"]
    list_select_related = ["book"]
