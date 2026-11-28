from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from apps.age_groups.views import AgeGroupViewSet
from apps.ai_requests.views import AIGenerationRequestViewSet
from apps.core.views import health
from apps.reading_plans.views import ReadingPlanViewSet
from apps.stories.views import StoryViewSet
from apps.users.views import AdminUserViewSet
from apps.worksheets.views import WorksheetViewSet

router = SimpleRouter()
router.register("age-groups", AgeGroupViewSet, basename="age-group")
router.register("stories", StoryViewSet, basename="story")
router.register("worksheets", WorksheetViewSet, basename="worksheet")
router.register("reading-plans", ReadingPlanViewSet, basename="reading-plan")
router.register("ai-requests", AIGenerationRequestViewSet, basename="ai-request")
router.register("users", AdminUserViewSet, basename="user")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/auth/", include("apps.users.urls")),
    path("api/bible/", include("apps.bible.urls")),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]
