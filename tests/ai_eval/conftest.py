"""Real-model evaluation (marked `ai_eval`, excluded from the default run).

    backend/.venv/bin/pytest -m ai_eval              # uses OLLAMA_MODEL (qwen2.5:7b)

Skips cleanly when Ollama is not running or the model is not installed.
Writes reports/ai_eval/<model>.json and prints a summary table.
"""

import json
import re
import time
from pathlib import Path

import pytest
import requests
from django.conf import settings as django_settings

REPORT_DIR = Path(__file__).resolve().parents[2] / "reports" / "ai_eval"
RESULTS: list[dict] = []


@pytest.fixture(scope="session")
def ollama_model() -> str:
    base = django_settings.OLLAMA_BASE_URL.rstrip("/")
    model = django_settings.OLLAMA_MODEL
    try:
        tags = requests.get(f"{base}/api/tags", timeout=3).json()
    except requests.RequestException:
        pytest.skip(f"Ollama is not running at {base}")
    if model not in {m["name"] for m in tags.get("models", [])}:
        pytest.skip(f"Ollama model {model} is not installed (ollama pull {model})")
    return model


@pytest.fixture
def real_ai(settings, ollama_model):
    settings.AI_PROVIDER = "ollama"  # each test uses a new user, so the 60/hour limit is fine
    return ollama_model


def sentence_lengths(text: str) -> list[int]:
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    return [len(re.findall(r"[A-Za-z0-9']+", s)) for s in sentences]


def record(**result) -> None:
    RESULTS.append({"recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"), **result})


def pytest_terminal_summary(terminalreporter):
    if not RESULTS:
        return
    model = django_settings.OLLAMA_MODEL
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{model.replace(':', '_').replace('/', '_')}.json"
    path.write_text(json.dumps({"model": model, "results": RESULTS}, indent=2))

    tr = terminalreporter
    tr.section(f"AI evaluation: {model}")
    tr.write_line(f"{'case':42} {'ok':4} {'tries':5} {'secs':>6} {'words':>6} {'fit%':>5}")
    for r in RESULTS:
        tr.write_line(
            f"{r['case'][:42]:42} {'yes' if r['ok'] else 'NO':4} {r.get('attempts', '-')!s:5} "
            f"{r.get('seconds', 0):6.1f} {r.get('words', '-')!s:>6} "
            f"{r.get('sentence_fit_pct', '-')!s:>5}"
        )
    ok = sum(r["ok"] for r in RESULTS)
    first = sum(r["ok"] and r.get("attempts") == 1 for r in RESULTS)
    secs = [r["seconds"] for r in RESULTS if "seconds" in r]
    tr.write_line(
        f"valid: {ok}/{len(RESULTS)}, first try: {first}/{len(RESULTS)}, "
        f"average {sum(secs) / max(len(secs), 1):.1f}s. Report: {path}"
    )
