from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import AIProvider, ProviderError, ProviderResponse
from .fake import (
    FakeBadReferenceProvider,
    FakeInvalidJsonProvider,
    FakeProvider,
    FakeRepairableProvider,
    FakeSchemaViolationProvider,
)
from .ollama import OllamaProvider

_PROVIDERS: dict[str, type[AIProvider]] = {
    provider.name: provider
    for provider in (
        FakeProvider,
        FakeInvalidJsonProvider,
        FakeSchemaViolationProvider,
        FakeBadReferenceProvider,
        FakeRepairableProvider,
        OllamaProvider,
    )
}

# Cloud providers come later (the user chose Ollama first).
_PLANNED = {"foundry", "huggingface"}


def get_provider(name: str | None = None) -> AIProvider:
    """Provider named by settings.AI_PROVIDER (read on every call)."""
    name = name or settings.AI_PROVIDER
    if name in _PROVIDERS:
        return _PROVIDERS[name]()
    if name in _PLANNED:
        raise ImproperlyConfigured(f"AI provider '{name}' is not implemented yet.")
    raise ImproperlyConfigured(f"Unknown AI provider '{name}'.")


__all__ = ["AIProvider", "ProviderError", "ProviderResponse", "get_provider"]
