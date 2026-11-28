"""Local models through Ollama (https://ollama.com), for development.

Uses the /api/chat endpoint with `format` set to the output JSON schema, so
the model is constrained to schema-shaped JSON (Ollama structured outputs).
"""

import requests
from django.conf import settings

from services.ai.prompting import Prompt

from .base import AIProvider, ProviderError, ProviderResponse


class OllamaProvider(AIProvider):
    name = "ollama"

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT

    def request_body(self, prompt: Prompt) -> dict:
        body = {
            "model": self.model,
            "messages": prompt.messages,
            "stream": False,
            "keep_alive": "15m",
            "options": {
                "temperature": settings.OLLAMA_TEMPERATURE,
                "num_ctx": settings.OLLAMA_NUM_CTX,
            },
        }
        if prompt.schema is not None:
            # Structured outputs: Ollama constrains the reply to this JSON schema.
            body["format"] = prompt.schema.model_json_schema()
        return body

    def generate(self, prompt: Prompt) -> ProviderResponse:
        url = f"{self.base_url}/api/chat"
        try:
            response = requests.post(url, json=self.request_body(prompt), timeout=self.timeout)
        except requests.ConnectionError as err:
            raise ProviderError(
                f"Ollama is not reachable at {self.base_url}. Start it with `ollama serve`."
            ) from err
        except requests.Timeout as err:
            raise ProviderError(
                f"Ollama did not answer within {self.timeout:.0f} seconds."
            ) from err

        if response.status_code == 404:
            raise ProviderError(
                f"Ollama model '{self.model}' is not installed. Run `ollama pull {self.model}`."
            )
        if response.status_code != 200:
            raise ProviderError(
                f"Ollama returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            body = response.json()
            text = body["message"]["content"]
        except (ValueError, KeyError, TypeError) as err:
            raise ProviderError("Ollama returned an unexpected response.") from err

        return ProviderResponse(
            text=text,
            model=body.get("model", self.model),
            prompt_tokens=body.get("prompt_eval_count"),
            output_tokens=body.get("eval_count"),
        )
