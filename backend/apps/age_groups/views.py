from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from .models import AgeGroup
from .serializers import AgeGroupSerializer


@extend_schema(tags=["age-groups"])
class AgeGroupViewSet(viewsets.ReadOnlyModelViewSet):
    """Public list of supported age groups (small, so not paginated)."""

    queryset = AgeGroup.objects.all()
    serializer_class = AgeGroupSerializer
    permission_classes = [AllowAny]
    pagination_class = None
    lookup_field = "code"
    lookup_value_regex = r"[0-9]+-[0-9]+"
