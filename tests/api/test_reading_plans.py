import pytest

from tests.api.helpers import ids
from tests.contracts import ReadingPlanContract, check

pytestmark = pytest.mark.api

PLANS = "/api/reading-plans/"


def create_plan(client, **overrides) -> dict:
    body = {"theme": "Courage", "age_group": "6-8", "days": 5, **overrides}
    response = client.post(PLANS, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_plan(auth_api):
    plan = check(ReadingPlanContract, create_plan(auth_api, days=7))

    assert plan.theme == "Courage"
    assert plan.translation == "NKJV"
    assert [d.day_number for d in plan.days] == list(range(1, 8))
    assert all(d.date is None for d in plan.days)
    assert plan.title  # generated when not supplied


def test_custom_title_and_dates(auth_api):
    plan = create_plan(auth_api, title="Summer Club", start_date="2026-12-01", days=3)

    assert plan["title"] == "Summer Club"
    assert [d["date"] for d in plan["days"]] == ["2026-12-01", "2026-12-02", "2026-12-03"]


def test_each_day_has_a_reference(auth_api):
    for day in create_plan(auth_api, days=12)["days"]:
        assert day["bible_reference"]
        assert day["title"]


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"days": 0}, "days"),
        ({"days": 31}, "days"),
        ({"days": "many"}, "days"),
        ({"theme": "  "}, "theme"),
        ({"theme": "ab"}, "theme"),
        ({"age_group": "13-18"}, "age_group"),
        ({"translation": "ESV"}, "translation"),
        ({"start_date": "next week"}, "start_date"),
    ],
)
def test_invalid_input_is_400(auth_api, overrides, field):
    body = {"theme": "Courage", "age_group": "6-8", "days": 5, **overrides}

    response = auth_api.post(PLANS, json=body)

    assert response.status_code == 400
    assert field in response.json()


def test_ownership_list_detail_delete(auth_api, other_api):
    mine = create_plan(auth_api)
    theirs = create_plan(other_api)

    assert ids(auth_api.get(PLANS).json()) == [mine["id"]]
    assert auth_api.get(f"{PLANS}{theirs['id']}/").status_code == 404
    assert auth_api.delete(f"{PLANS}{theirs['id']}/").status_code == 404
    assert auth_api.delete(f"{PLANS}{mine['id']}/").status_code == 204
    assert auth_api.get(PLANS).json()["count"] == 0


def test_requires_authentication(api):
    assert (
        api.post(PLANS, json={"theme": "Courage", "age_group": "6-8", "days": 3}).status_code == 401
    )


def test_ai_failure_is_502(auth_api, settings):
    settings.AI_PROVIDER = "fake_invalid_json"

    response = auth_api.post(PLANS, json={"theme": "Courage", "age_group": "6-8", "days": 3})

    assert response.status_code == 502
    assert auth_api.get(PLANS).json()["count"] == 0
