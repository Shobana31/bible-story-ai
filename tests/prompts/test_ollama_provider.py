"""Ollama provider with the HTTP layer mocked (no Ollama needed)."""

import re

import pytest
import requests

from services.ai.prompting import build_prompt
from services.ai.providers import ProviderError
from services.ai.providers import ollama as ollama_module
from services.ai.providers.ollama import OllamaProvider
from services.ai.schemas import StoryDetailsOut
from tests.prompts.test_prompt_templates import STORY_PAYLOAD

pytestmark = pytest.mark.unit


class FakeResponse:
    def __init__(self, status_code=200, body=None, text=""):
        self.status_code = status_code
        self._body = body
        self.text = text

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


@pytest.fixture
def prompt():
    return build_prompt("story", STORY_PAYLOAD, StoryDetailsOut)


@pytest.fixture
def post(monkeypatch):
    calls = []

    def install(result):
        def fake_post(url, json=None, timeout=None):
            calls.append({"url": url, "json": json, "timeout": timeout})
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(ollama_module.requests, "post", fake_post)
        return calls

    return install


def provider():
    return OllamaProvider(base_url="http://ollama.test:11434/", model="qwen2.5:7b", timeout=30)


def test_request_body(post, prompt, settings):
    settings.OLLAMA_TEMPERATURE = 0.5
    calls = post(FakeResponse(body={"model": "qwen2.5:7b", "message": {"content": "{}"}}))

    provider().generate(prompt)

    call = calls[0]
    assert call["url"] == "http://ollama.test:11434/api/chat"
    assert call["timeout"] == 30
    body = call["json"]
    assert body["model"] == "qwen2.5:7b"
    assert body["stream"] is False
    assert body["format"] == StoryDetailsOut.model_json_schema()
    assert body["messages"] == prompt.messages
    assert body["options"]["temperature"] == 0.5


def test_plain_text_prompt_sends_no_format(post):
    calls = post(FakeResponse(body={"message": {"content": "Once upon a time."}}))

    provider().generate(build_prompt("story_text", STORY_PAYLOAD, None))

    assert "format" not in calls[0]["json"]


def test_returns_text_model_and_tokens(post, prompt):
    post(
        FakeResponse(
            body={
                "model": "qwen2.5:7b",
                "message": {"content": '{"title": "x"}'},
                "prompt_eval_count": 2100,
                "eval_count": 640,
            }
        )
    )

    response = provider().generate(prompt)

    assert response.text == '{"title": "x"}'
    assert response.model == "qwen2.5:7b"
    assert (response.prompt_tokens, response.output_tokens) == (2100, 640)


def test_repair_attempt_sends_four_messages(post, prompt):
    calls = post(FakeResponse(body={"message": {"content": "{}"}}))

    provider().generate(prompt.for_repair("{oops", ["not JSON"]))

    assert [m["role"] for m in calls[0]["json"]["messages"]] == [
        "system",
        "user",
        "assistant",
        "user",
    ]


@pytest.mark.parametrize(
    "result, message",
    [
        (requests.ConnectionError("refused"), "not reachable at http://ollama.test:11434"),
        (requests.Timeout("slow"), "did not answer within 30 seconds"),
        (FakeResponse(404, text="model not found"), "Run `ollama pull qwen2.5:7b`"),
        (FakeResponse(500, text="boom"), "HTTP 500: boom"),
        (FakeResponse(200, body=None), "unexpected response"),
        (FakeResponse(200, body={"done": True}), "unexpected response"),
    ],
    ids=["not-running", "timeout", "model-missing", "server-error", "not-json", "no-message"],
)
def test_errors_are_friendly(post, prompt, result, message):
    post(result)

    with pytest.raises(ProviderError, match=re.escape(message)):
        provider().generate(prompt)
