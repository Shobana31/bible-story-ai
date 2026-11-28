from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.ai.prompting import Prompt


@dataclass(frozen=True)
class ProviderResponse:
    """Raw model output (expected to be a JSON document) and what it cost."""

    text: str
    model: str
    prompt_tokens: int | None = None
    output_tokens: int | None = None


class ProviderError(Exception):
    """The provider could not produce an answer (not running, timeout, HTTP error).

    `str(err)` is safe to show and store: it never contains credentials.
    """


class AIProvider(ABC):
    """Interface every AI backend implements: generate(prompt) -> raw JSON text.

    The prompt carries the system and user messages, the pydantic output
    schema (real providers pass it as a JSON schema so the model is
    constrained to it) and, for the fake providers, the original task payload.
    """

    name: str

    @abstractmethod
    def generate(self, prompt: "Prompt") -> ProviderResponse: ...
