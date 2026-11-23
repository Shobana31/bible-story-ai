from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ProviderResponse:
    """Raw model output (expected to be a JSON document) and the model that made it."""

    text: str
    model: str


class AIProvider(ABC):
    """Interface every AI backend implements (fake, Ollama, Foundry, Hugging Face).

    `task` is one of "story", "worksheet", "reading_plan". Real providers build
    a prompt from the task and payload (Phase 4); the fake one answers directly.
    """

    name: str

    @abstractmethod
    def generate(self, task: str, payload: dict[str, Any]) -> ProviderResponse: ...
