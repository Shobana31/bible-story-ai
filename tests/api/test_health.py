"""Phase 1 smoke tests: backend is up, talks to PostgreSQL, and exposes docs."""

import pytest


@pytest.mark.smoke
@pytest.mark.django_db
def test_health_in_process(client):
    response = client.get("/api/health/")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["default_translation"] in {"KJV", "BSB", "NKJV"}


@pytest.mark.smoke
def test_openapi_schema_is_served(client):
    response = client.get("/api/schema/")

    assert response.status_code == 200
    assert b"Bible Story AI API" in response.content


@pytest.mark.smoke
@pytest.mark.live
def test_health_live(external_api):
    response = external_api.get("/api/health/")

    assert response.status_code == 200
    assert response.json()["database"] == "ok"
