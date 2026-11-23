"""AI generation endpoints are rate-limited per user; reads are not."""

import pytest
from rest_framework.throttling import ScopedRateThrottle

from tests.api.helpers import generate_story

pytestmark = pytest.mark.api

BODY = {"bible_reference": "Daniel 6", "age_group": "6-8"}


@pytest.fixture
def low_generate_limit(monkeypatch):
    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "generate", "2/hour")


def test_generate_is_throttled_after_limit(auth_api, low_generate_limit):
    assert auth_api.post("/api/stories/generate/", json=BODY).status_code == 201
    assert auth_api.post("/api/stories/generate/", json=BODY).status_code == 201

    response = auth_api.post("/api/stories/generate/", json=BODY)

    assert response.status_code == 429
    assert "Retry-After" in response.headers


def test_limit_is_per_user(auth_api, other_api, low_generate_limit):
    generate_story(auth_api)
    generate_story(auth_api)

    assert other_api.post("/api/stories/generate/", json=BODY).status_code == 201


def test_reads_are_not_throttled(auth_api, low_generate_limit):
    for _ in range(5):
        assert auth_api.get("/api/stories/").status_code == 200
