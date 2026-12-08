from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("books", views.BookViewSet, basename="book")

urlpatterns = [
    path("stories/", views.curated_stories, name="bible-curated-stories"),
    path("translations/", views.translations, name="bible-translations"),
    path("references/check/", views.check_reference, name="bible-reference-check"),
    path("passage/", views.passage, name="bible-passage"),
    *router.urls,
]
