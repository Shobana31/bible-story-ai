from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import AIProvider, ProviderResponse
from .fake import (
    FakeBadReferenceProvider,
    FakeInvalidJsonProvider,
    FakeProvider,
    FakeSchemaViolationProvider,
)

_PROVIDERS: dict[str, type[AIProvider]] = {
    FakeProvider.name: FakeProvider,
    FakeInvalidJsonProvider.name: FakeInvalidJsonProvider,
    FakeSchemaViolationProvider.name: FakeSchemaViolationProvider,
    FakeBadReferenceProvider.name: FakeBadReferenceProvider,
}

# Real providers are added in Phase 4.
_PLANNED = {"ollama", "foundry", "huggingface"}


def get_provider(name: str | None = None) -> AIProvider:
    """Provider named by settings.AI_PROVIDER (read on every call)."""
    name = name or settings.AI_PROVIDER
    if name in _PROVIDERS:
        return _PROVIDERS[name]()
    if name in _PLANNED:
        raise ImproperlyConfigured(f"AI provider '{name}' is not implemented yet (Phase 4).")
    raise ImproperlyConfigured(f"Unknown AI provider '{name}'.")


__all__ = ["AIProvider", "ProviderResponse", "get_provider"]
