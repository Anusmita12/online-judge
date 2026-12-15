import re

import pytest

from app.api.admin_problems import slugify
from app.main import create_app

SUM = {"title": "Two Sum", "statement": "Add **two** numbers.", "difficulty": "easy"}


@pytest.fixture
def create(client, admin_headers):
    """Create a problem as an admin and return the response. publish=True also gives it a
    test case and publishes it."""

    def _create(publish=False, **changes):
        response = client.post("/admin/problems", json={**SUM, **changes}, headers=admin_headers)
        if publish:
            url = f"/admin/problems/{response.json()['id']}"
            test = {"input": "1 2", "expected_output": "3"}
            client.post(f"{url}/test-cases", json=test, headers=admin_headers)
            published = client.patch(url, json={"is_published": True}, headers=admin_headers)
            assert published.status_code == 200
        return response

    return _create


def test_every_admin_route_rejects_visitors_and_normal_users(client, user_headers):
    # Reads the routes from the app's own API description, so new ones are covered too.
    paths = create_app().openapi()["paths"]
    routes = [(m, p) for p, methods in paths.items() if p.startswith("/admin") for m in methods]
    assert len(routes) >= 16
    for method, path in routes:
        url = re.sub(r"\{\w+\}", "1", path)
        assert client.request(method, url).status_code == 401, (method, path)
        response = client.request(method, url, headers=user_headers)
        assert response.status_code == 403, (method, path)


def test_create_uses_defaults_and_starts_as_draft(create):
    response = create()
    assert response.status_code == 201
    body = response.json()
    assert (body["slug"], body["is_published"]) == ("two-sum", False)
    assert (body["time_limit_ms"], body["memory_limit_mb"]) == (2000, 256)


def test_admin_list_is_newest_first_and_searchable(client, create, admin_headers):
    for title in ("Two Sum", "Graph", "Sum 100%"):
        create(title=title)

    def titles(**params):
        response = client.get("/admin/problems", params=params, headers=admin_headers)
        return [p["title"] for p in response.json()["items"]]

    assert titles() == ["Sum 100%", "Graph", "Two Sum"]
    assert titles(search="sum") == ["Sum 100%", "Two Sum"]


def test_drafts_are_hidden_until_published(client, create, admin_headers):
    create()
    assert client.get("/problems").json() == {"items": [], "total": 0}
    assert client.get("/problems/two-sum").status_code == 404
    assert client.get("/admin/problems", headers=admin_headers).json()["total"] == 1

    create(publish=True, title="Ready")
    assert client.get("/problems").json()["total"] == 1
    assert client.get("/problems/ready").json()["statement"] == SUM["statement"]


def test_public_responses_have_only_public_fields(client, create):
    create(publish=True)
    summary = client.get("/problems").json()["items"][0]
    basic = {"slug", "title", "difficulty", "tags"}
    assert set(summary) == basic | {"submissions", "accepted", "progress"}
    detail = client.get("/problems/two-sum").json()
    assert set(detail) == basic | {"statement", "time_limit_ms", "memory_limit_mb", "samples"}


def test_duplicate_slug_conflicts(create):
    create()
    assert create().status_code == 409
    assert create(slug="two-sum-again").status_code == 201


@pytest.mark.parametrize(
    "change",
    [
        {"title": "   "},
        {"title": "两数之和"},  # no slug can be made from it
        {"slug": "Not A Slug"},
        {"difficulty": "impossible"},
        {"tags": ["Has Capitals"]},
        {"tags": ["a", "b", "c", "d", "e", "f"]},
        {"time_limit_ms": 0},
        {"memory_limit_mb": 100_000},
        {"tittle": "typo"},
        {"is_published": True},  # new problems are always drafts
    ],
)
def test_invalid_problem_is_rejected(create, change):
    assert create(**change).status_code == 422


def test_update_changes_only_sent_fields(client, create, admin_headers):
    before = create().json()
    url = f"/admin/problems/{before['id']}"
    after = client.patch(url, json={"title": "New name"}, headers=admin_headers).json()
    changed = {key for key in before if before[key] != after[key]}
    assert changed - {"updated_at"} == {"title"}


@pytest.mark.parametrize("body", [{"title": None}, {"slug": "new-slug"}, {"time_limit_ms": -1}])
def test_invalid_update_is_rejected(client, create, admin_headers, body):
    url = f"/admin/problems/{create().json()['id']}"
    assert client.patch(url, json=body, headers=admin_headers).status_code == 422


def test_delete(client, create, admin_headers):
    url = f"/admin/problems/{create().json()['id']}"
    assert client.delete(url, headers=admin_headers).status_code == 204
    for method in ("GET", "DELETE"):
        assert client.request(method, url, headers=admin_headers).status_code == 404


def test_filter_search_and_pages(client, create):
    for title, difficulty in [("Two Sum", "easy"), ("Sum 100%", "hard"), ("Graph", "hard")]:
        create(title=title, difficulty=difficulty, publish=True)

    def titles(**params):
        return [p["title"] for p in client.get("/problems", params=params).json()["items"]]

    assert titles(difficulty="hard") == ["Sum 100%", "Graph"]
    assert titles(search="SUM") == ["Two Sum", "Sum 100%"]
    assert titles(search="%") == ["Sum 100%"]
    assert titles(search="sum", difficulty="hard") == ["Sum 100%"]
    assert titles(limit=2) + titles(limit=2, offset=2) == ["Two Sum", "Sum 100%", "Graph"]
    # total counts every match, not just this page
    assert client.get("/problems", params={"limit": 1}).json()["total"] == 3


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
def test_bad_page_values_are_rejected(client, params):
    assert client.get("/problems", params=params).status_code == 422


@pytest.mark.parametrize("params", [{"search": "\x00"}, {"offset": 10**30}])
def test_values_postgres_cannot_store_are_422_not_500(client, params):
    assert client.get("/problems", params=params).status_code == 422


@pytest.mark.parametrize(
    ("title", "slug"), [("Two Sum II!", "two-sum-ii"), ("  Café -- 3 ", "cafe-3"), ("两数", "")]
)
def test_slugify(title, slug):
    assert slugify(title) == slug
