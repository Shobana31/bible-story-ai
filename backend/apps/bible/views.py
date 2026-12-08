from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.core.exceptions import BibleTextUnavailable
from apps.core.translations import Translation
from services.bible.curated import CURATED_STORIES
from services.bible.passages import PassageUnavailable, loaded_verse_counts, resolve_passage
from services.bible.references import parse_reference

from .models import Book
from .serializers import (
    BookDetailSerializer,
    BookSerializer,
    CuratedStorySerializer,
    PassageQuerySerializer,
    ReferenceCheckSerializer,
    ReferenceQuerySerializer,
    ScriptureSerializer,
    TranslationSerializer,
)

REFERENCE_PARAM = OpenApiParameter(
    "reference", str, required=True, description="e.g. 'Daniel 6:10-23', 'dan 6', '1 Jn 4:7,8'"
)


@extend_schema(tags=["bible"])
class BookViewSet(viewsets.ReadOnlyModelViewSet):
    """The 66 books with their chapters and verse counts (public)."""

    queryset = Book.objects.all()
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        if self.action == "retrieve":
            return Book.objects.prefetch_related("chapters")
        return Book.objects.all()

    def get_serializer_class(self):
        return BookDetailSerializer if self.action == "retrieve" else BookSerializer


@extend_schema(tags=["bible"], responses=CuratedStorySerializer(many=True))
@api_view(["GET"])
@permission_classes([AllowAny])
def curated_stories(request):
    """Well-known Bible stories that suit children, for the story picker (public)."""
    data = []
    for title, reference in CURATED_STORIES:
        ref = parse_reference(reference)
        data.append(
            {
                "title": title,
                "reference": ref.canonical,
                "book": ref.book.name,
                "testament": ref.book.testament,
            }
        )
    return Response(CuratedStorySerializer(data, many=True).data)


@extend_schema(tags=["bible"], responses=TranslationSerializer(many=True))
@api_view(["GET"])
@permission_classes([AllowAny])
def translations(request):
    """Supported translations, which one is the default and how many verses are loaded."""
    counts = loaded_verse_counts()
    data = [
        TranslationSerializer.build(
            code, counts[code], settings.DEFAULT_TRANSLATION, settings.FALLBACK_TRANSLATION
        )
        for code in Translation.values
    ]
    return Response(TranslationSerializer(data, many=True).data)


@extend_schema(
    tags=["bible"],
    parameters=[REFERENCE_PARAM],
    responses={200: ReferenceCheckSerializer, 400: OpenApiResponse(description="Invalid")},
)
@api_view(["GET"])
@permission_classes([AllowAny])
def check_reference(request):
    """Check that a reference exists and get its canonical form (no scripture text)."""
    query = ReferenceQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    ref = parse_reference(query.validated_data["reference"])
    data = {
        "reference": ref.canonical,
        "book": ref.book.name,
        "testament": ref.book.testament,
        "chapters": ref.chapters,
        "verse_count": ref.verse_count,
    }
    return Response(ReferenceCheckSerializer(data).data)


@extend_schema(
    tags=["bible"],
    parameters=[
        REFERENCE_PARAM,
        OpenApiParameter("translation", str, enum=Translation.values, description="Default NKJV"),
    ],
    responses={
        200: ScriptureSerializer,
        400: OpenApiResponse(description="Invalid reference or translation"),
        503: OpenApiResponse(description="Bible text not loaded"),
    },
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def passage(request):
    """Scripture text for a reference, falling back to BSB if NKJV text isn't loaded."""
    query = PassageQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    try:
        result = resolve_passage(
            query.validated_data["reference"], query.validated_data.get("translation")
        )
    except PassageUnavailable as err:
        raise BibleTextUnavailable(str(err)) from err
    return Response(ScriptureSerializer(result).data)
