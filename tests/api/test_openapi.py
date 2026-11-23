import pytest

pytestmark = pytest.mark.api

EXPECTED_ENDPOINTS = {
    ("post", "/api/auth/register/"),
    ("post", "/api/auth/login/"),
    ("post", "/api/auth/refresh/"),
    ("get", "/api/auth/me/"),
    ("patch", "/api/auth/me/"),
    ("get", "/api/age-groups/"),
    ("get", "/api/age-groups/{code}/"),
    ("post", "/api/stories/generate/"),
    ("get", "/api/stories/"),
    ("get", "/api/stories/{id}/"),
    ("delete", "/api/stories/{id}/"),
    ("post", "/api/worksheets/generate/"),
    ("get", "/api/worksheets/"),
    ("get", "/api/worksheets/{id}/"),
    ("patch", "/api/worksheets/{id}/"),
    ("delete", "/api/worksheets/{id}/"),
    ("post", "/api/worksheets/{id}/pdf/"),
    ("post", "/api/reading-plans/"),
    ("get", "/api/reading-plans/"),
    ("get", "/api/reading-plans/{id}/"),
    ("delete", "/api/reading-plans/{id}/"),
    ("get", "/api/ai-requests/"),
    ("get", "/api/ai-requests/{id}/"),
}


def test_schema_documents_every_endpoint(api):
    response = api.get("/api/schema/", headers={"Accept": "application/vnd.oai.openapi+json"})

    assert response.status_code == 200
    paths = response.json()["paths"]
    documented = {(method, path) for path, ops in paths.items() for method in ops}
    assert EXPECTED_ENDPOINTS <= documented, EXPECTED_ENDPOINTS - documented


def test_swagger_ui_is_served(api):
    assert api.get("/api/docs/", headers={"Accept": "text/html"}).status_code == 200
