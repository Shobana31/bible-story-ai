from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, viewsets
from rest_framework.permissions import AllowAny, IsAdminUser

from .serializers import AdminUserSerializer, RegisterSerializer, UserSerializer

User = get_user_model()


@extend_schema(tags=["auth"])
class RegisterView(generics.CreateAPIView):
    """Create a parent or teacher account."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes: list = []


@extend_schema(tags=["auth"])
class MeView(generics.RetrieveUpdateAPIView):
    """Read or update the signed-in user's profile."""

    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("role", str, enum=User.Role.values),
            OpenApiParameter("is_active", bool),
            OpenApiParameter("is_staff", bool),
            OpenApiParameter("search", str, description="Email, first or last name"),
        ]
    )
)
@extend_schema(tags=["users (admin)"])
class AdminUserViewSet(viewsets.ReadOnlyModelViewSet):
    """All users, for staff only (`is_staff`). Parents and teachers get 403."""

    serializer_class = AdminUserSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        qs = User.objects.annotate(
            story_count=Count("stories", distinct=True),
            worksheet_count=Count("worksheets", distinct=True),
            reading_plan_count=Count("reading_plans", distinct=True),
        ).order_by("-date_joined", "-id")
        params = self.request.query_params
        if role := params.get("role"):
            qs = qs.filter(role=role)
        for flag in ("is_active", "is_staff"):
            value = params.get(flag)
            if value is not None:
                qs = qs.filter(**{flag: value.lower() in {"1", "true", "yes"}})
        if search := params.get("search"):
            qs = qs.filter(
                Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        return qs
