from django.conf import settings
from django.db import connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

HealthSerializer = inline_serializer(
    name="Health",
    fields={
        "status": serializers.ChoiceField(choices=["ok", "degraded"]),
        "database": serializers.ChoiceField(choices=["ok", "unavailable"]),
        "default_translation": serializers.CharField(),
        "ai_provider": serializers.CharField(),
    },
)


@extend_schema(responses={200: HealthSerializer, 503: HealthSerializer}, tags=["health"])
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Liveness/readiness check used by smoke tests, Docker and CI."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        database = "ok"
    except Exception:  # noqa: BLE001 - report any DB failure as unhealthy
        database = "unavailable"

    healthy = database == "ok"
    return Response(
        {
            "status": "ok" if healthy else "degraded",
            "database": database,
            "default_translation": settings.DEFAULT_TRANSLATION,
            "ai_provider": settings.AI_PROVIDER,
        },
        status=200 if healthy else 503,
    )
