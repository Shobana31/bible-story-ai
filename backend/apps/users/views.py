from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .serializers import RegisterSerializer, UserSerializer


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
