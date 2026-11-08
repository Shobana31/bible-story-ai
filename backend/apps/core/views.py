from django.conf import settings
from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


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
