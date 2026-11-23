import pytest

from tests.contracts import AgeGroupContract, check

pytestmark = pytest.mark.api


def test_list_is_public_and_ordered(api):
    response = api.get("/api/age-groups/")

    assert response.status_code == 200
    groups = [check(AgeGroupContract, g) for g in response.json()]
    assert [g.code for g in groups] == ["3-5", "6-8", "9-12"]
    assert all(g.min_age <= g.max_age for g in groups)


def test_sentence_limits_grow_with_age(api):
    groups = api.get("/api/age-groups/").json()

    limits = [g["max_sentence_words"] for g in groups]
    assert limits == sorted(limits)


def test_detail_by_code(api):
    response = api.get("/api/age-groups/6-8/")

    assert response.status_code == 200
    assert response.json()["default_reading_level"] == "beginner"


@pytest.mark.parametrize("code", ["99-100", "teens", "6"])
def test_unknown_code_is_404(api, code):
    assert api.get(f"/api/age-groups/{code}/").status_code == 404


def test_age_groups_are_read_only(auth_api):
    response = auth_api.post("/api/age-groups/", json={"code": "1-2"})

    assert response.status_code == 405
