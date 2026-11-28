"""Admin-only users API: role-based access, privacy, filters and counts."""

import pytest
from django.contrib.auth import get_user_model

from tests.api.helpers import generate_story, generate_worksheet
from tests.contracts import AdminUserContract, PageContract, check

pytestmark = pytest.mark.api

USERS = "/api/users/"
PRIVATE_FIELDS = {"password", "is_superuser", "user_permissions", "groups", "username"}


class TestAccess:
    def test_anonymous_is_401(self, api):
        assert api.get(USERS).status_code == 401

    def test_parent_or_teacher_is_403(self, auth_api):
        response = auth_api.get(USERS)

        assert response.status_code == 403
        assert "permission" in response.json()["detail"].lower()

    def test_detail_is_403_for_normal_users_too(self, auth_api, other_api):
        other_id = other_api.get("/api/auth/me/").json()["id"]

        assert auth_api.get(f"{USERS}{other_id}/").status_code == 403

    def test_staff_can_list(self, admin_api):
        response = admin_api.get(USERS)

        assert response.status_code == 200
        check(PageContract, response.json())

    def test_deactivated_staff_loses_access(self, admin_api):
        get_user_model().objects.filter(email=admin_api.email).update(is_active=False)

        assert admin_api.get(USERS).status_code == 401

    @pytest.mark.parametrize("method", ["post", "patch", "delete"])
    def test_read_only(self, admin_api, method):
        me = admin_api.get("/api/auth/me/").json()["id"]
        path = USERS if method == "post" else f"{USERS}{me}/"

        response = getattr(admin_api, method)(path, json={"role": "parent"})

        assert response.status_code == 405


class TestContent:
    def test_lists_every_user_with_strict_contract(self, admin_api, auth_api, other_api):
        page = admin_api.get(USERS).json()

        assert page["count"] == 3
        users = [check(AdminUserContract, u) for u in page["results"]]
        assert {u.email for u in users} == {admin_api.email, auth_api.email, other_api.email}

    def test_never_exposes_private_fields(self, admin_api, auth_api):
        for user in admin_api.get(USERS).json()["results"]:
            assert PRIVATE_FIELDS.isdisjoint(user)
            assert not any("pbkdf2" in str(value) for value in user.values())

    def test_newest_first(self, admin_api, auth_api, other_api):
        emails = [u["email"] for u in admin_api.get(USERS).json()["results"]]

        assert emails == [other_api.email, auth_api.email, admin_api.email]

    def test_counts_reflect_each_users_content(self, admin_api, auth_api, other_api):
        story = generate_story(auth_api)
        generate_story(auth_api, bible_reference="Jonah 1")
        generate_worksheet(auth_api, story["id"])
        auth_api.post("/api/reading-plans/", json={"theme": "Hope", "age_group": "6-8", "days": 2})

        users = {u["email"]: u for u in admin_api.get(USERS).json()["results"]}

        grace = users[auth_api.email]
        assert (grace["story_count"], grace["worksheet_count"], grace["reading_plan_count"]) == (
            2,
            1,
            1,
        )
        other = users[other_api.email]
        assert (other["story_count"], other["worksheet_count"]) == (0, 0)

    def test_detail(self, admin_api, auth_api):
        grace_id = auth_api.get("/api/auth/me/").json()["id"]

        user = check(AdminUserContract, admin_api.get(f"{USERS}{grace_id}/").json())

        assert user.email == auth_api.email
        assert user.role == "teacher" and user.is_staff is False

    def test_unknown_user_is_404(self, admin_api):
        assert admin_api.get(f"{USERS}999999/").status_code == 404

    def test_last_login_is_not_set_by_jwt_login(self, admin_api):
        # JWT login does not update last_login (simplejwt default); documents the behaviour.
        me = admin_api.get(USERS).json()["results"][0]
        assert me["last_login"] is None


class TestFilters:
    @pytest.fixture
    def people(self, admin_api, make_user):
        make_user(email="mary.parent@example.test", first_name="Mary", role="parent")
        make_user(email="tom.teacher@example.test", first_name="Tom", role="teacher")
        return admin_api

    @pytest.mark.parametrize(
        "query, expected",
        [
            ("role=parent", {"mary.parent@example.test"}),
            ("search=TOM", {"tom.teacher@example.test"}),
            ("search=mary.parent@", {"mary.parent@example.test"}),
            ("search=nobody", set()),
        ],
    )
    def test_filter_and_search(self, people, query, expected):
        results = people.get(f"{USERS}?{query}").json()["results"]

        assert {u["email"] for u in results} == expected

    def test_is_staff_filter(self, people):
        staff = people.get(f"{USERS}?is_staff=true").json()["results"]
        others = people.get(f"{USERS}?is_staff=false").json()["results"]

        assert [u["email"] for u in staff] == [people.email]
        assert len(others) == 2

    def test_is_active_filter(self, people):
        get_user_model().objects.filter(email="tom.teacher@example.test").update(is_active=False)

        inactive = people.get(f"{USERS}?is_active=false").json()["results"]

        assert [u["email"] for u in inactive] == ["tom.teacher@example.test"]

    def test_pagination(self, admin_api, make_user):
        for n in range(21):
            make_user(email=f"bulk-{n:02d}@example.test")

        first = admin_api.get(USERS).json()
        second = admin_api.get(first["next"].replace(admin_api.base_url, "")).json()

        assert first["count"] == 22
        assert len(first["results"]) == 20 and len(second["results"]) == 2
