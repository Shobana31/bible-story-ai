from django.db.models import Q
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.throttling import GenerateThrottleMixin
from apps.core.translations import Translation

from .models import Story
from .serializers import StoryGenerateSerializer, StoryListSerializer, StorySerializer
from .services import generate_story

AI_ERROR = OpenApiResponse(description="AI provider failed or returned invalid output.")


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("age_group", OpenApiTypes.STR, description='e.g. "6-8"'),
            OpenApiParameter("translation", OpenApiTypes.STR, enum=Translation.values),
            OpenApiParameter("search", OpenApiTypes.STR, description="Title or reference"),
        ]
    )
)
@extend_schema(tags=["stories"])
class StoryViewSet(
    GenerateThrottleMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """The signed-in user's generated stories."""

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Story.objects.none()
        qs = (
            Story.objects.filter(owner=self.request.user)
            .select_related("age_group")
            .prefetch_related("questions")
        )
        params = self.request.query_params
        if age_group := params.get("age_group"):
            qs = qs.filter(age_group__code=age_group)
        if translation := params.get("translation"):
            qs = qs.filter(translation=translation)
        if search := params.get("search"):
            qs = qs.filter(Q(title__icontains=search) | Q(bible_reference__icontains=search))
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return StoryListSerializer
        if self.action == "generate":
            return StoryGenerateSerializer
        return StorySerializer

    @extend_schema(
        request=StoryGenerateSerializer,
        responses={201: StorySerializer, 502: AI_ERROR},
    )
    @action(detail=False, methods=["post"])
    def generate(self, request):
        """Generate a story (and questions) for a Bible passage and age group."""
        serializer = StoryGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        story = generate_story(user=request.user, data=serializer.validated_data)
        return Response(StorySerializer(story).data, status=status.HTTP_201_CREATED)
