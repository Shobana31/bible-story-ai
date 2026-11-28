import re

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.throttling import GenerateThrottleMixin
from services.pdf.theme import PAGE_SIZES, PageSizeError
from services.pdf.worksheet_pdf import build_worksheet_pdf

from .models import Worksheet
from .serializers import WorksheetGenerateSerializer, WorksheetSerializer
from .services import generate_worksheet

AI_ERROR = OpenApiResponse(description="AI provider failed or returned invalid output.")


@extend_schema_view(
    partial_update=extend_schema(description="Edit a worksheet (preview/editor)."),
)
@extend_schema(tags=["worksheets"])
class WorksheetViewSet(
    GenerateThrottleMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """The signed-in user's worksheets."""

    serializer_class = WorksheetSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Worksheet.objects.none()
        qs = Worksheet.objects.filter(owner=self.request.user).select_related(
            "story", "story__age_group"
        )
        if worksheet_type := self.request.query_params.get("worksheet_type"):
            qs = qs.filter(worksheet_type=worksheet_type)
        if story_id := self.request.query_params.get("story"):
            qs = qs.filter(story_id=story_id) if story_id.isdigit() else qs.none()
        return qs

    def perform_content_negotiation(self, request, force=False):
        # The pdf action returns an HttpResponse itself, so clients may ask for
        # Accept: application/pdf. Forcing negotiation keeps that from being a 406;
        # errors (400/404) still come back as JSON.
        return super().perform_content_negotiation(request, force=force or self.action == "pdf")

    def get_serializer_class(self):
        if self.action == "generate":
            return WorksheetGenerateSerializer
        return WorksheetSerializer

    @extend_schema(
        request=WorksheetGenerateSerializer,
        responses={201: WorksheetSerializer, 502: AI_ERROR},
    )
    @action(detail=False, methods=["post"])
    def generate(self, request):
        """Generate a worksheet of the chosen type from one of your stories."""
        serializer = WorksheetGenerateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        worksheet = generate_worksheet(user=request.user, data=serializer.validated_data)
        return Response(WorksheetSerializer(worksheet).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=None,
        parameters=[
            OpenApiParameter(
                "page_size",
                str,
                enum=list(PAGE_SIZES),
                description="Paper size. Defaults to the server setting (Letter).",
            )
        ],
        responses={
            (200, "application/pdf"): OpenApiTypes.BINARY,
            400: OpenApiResponse(description="Unknown page size."),
        },
    )
    @action(detail=True, methods=["post"])
    def pdf(self, request, pk=None):
        """Render the worksheet as a printable PDF (downloaded as an attachment)."""
        worksheet = self.get_object()
        try:
            pdf_bytes = build_worksheet_pdf(worksheet, request.query_params.get("page_size"))
        except PageSizeError as err:
            raise ValidationError({"page_size": [str(err)]}) from err
        slug = re.sub(r"[^a-z0-9]+", "-", worksheet.worksheet_type.lower()).strip("-")
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="worksheet-{worksheet.pk}-{slug}.pdf"'
        )
        return response
