from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response

from apps.core.throttling import GenerateThrottleMixin

from .models import ReadingPlan
from .serializers import ReadingPlanCreateSerializer, ReadingPlanSerializer
from .services import generate_reading_plan


@extend_schema_view(
    create=extend_schema(
        summary="Generate a reading plan",
        request=ReadingPlanCreateSerializer,
        responses={
            201: ReadingPlanSerializer,
            502: OpenApiResponse(description="AI provider failed or returned invalid output."),
        },
    )
)
@extend_schema(tags=["reading-plans"])
class ReadingPlanViewSet(
    GenerateThrottleMixin,
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """The signed-in user's reading plans. Creating one runs AI generation."""

    generate_actions = frozenset({"create"})

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ReadingPlan.objects.none()
        return (
            ReadingPlan.objects.filter(owner=self.request.user)
            .select_related("age_group")
            .prefetch_related("days")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return ReadingPlanCreateSerializer
        return ReadingPlanSerializer

    def create(self, request, *args, **kwargs):
        serializer = ReadingPlanCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = generate_reading_plan(user=request.user, data=serializer.validated_data)
        return Response(ReadingPlanSerializer(plan).data, status=status.HTTP_201_CREATED)
