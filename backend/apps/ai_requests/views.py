from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import viewsets

from .models import AIGenerationRequest
from .serializers import AIGenerationRequestSerializer


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("status", OpenApiTypes.STR, enum=AIGenerationRequest.Status.values),
            OpenApiParameter(
                "request_type", OpenApiTypes.STR, enum=AIGenerationRequest.RequestType.values
            ),
        ]
    )
)
@extend_schema(tags=["ai-requests"])
class AIGenerationRequestViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only audit trail of the signed-in user's AI generation calls."""

    serializer_class = AIGenerationRequestSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AIGenerationRequest.objects.none()
        qs = AIGenerationRequest.objects.filter(owner=self.request.user)
        for field in ("status", "request_type"):
            value = self.request.query_params.get(field)
            if value:
                qs = qs.filter(**{field: value})
        return qs
