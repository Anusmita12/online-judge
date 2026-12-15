import pytest
from sqlalchemy import func, select

from app import models
from app.api import admin_test_cases

PROBLEM = {"title": "Sum", "statement": "Add two numbers.", "difficulty": "easy"}


@pytest.fixture
def admin(client, admin_headers):
    """Send a request as an admin."""

    def _send(method, url, **kwargs):
        return client.request(method, url, headers=admin_headers, **kwargs)

    return _send


@pytest.fixture
def problem_url(admin):
    problem_id = admin("POST", "/admin/problems", json=PROBLEM).json()["id"]
    return f"/admin/problems/{problem_id}"


@pytest.fixture
def add(admin, problem_url):
    """Add a test case and return the response."""

    def _add(**changes):
        body = {"input": "1 2\n", "expected_output": "3\n", **changes}
        return admin("POST", f"{problem_url}/test-cases", json=body)

    return _add


def publish(admin, problem_url, value=True):
    return admin("PATCH", problem_url, json={"is_published": value})


def test_new_test_case_is_hidden_by_default(add):
    response = add()
    assert response.status_code == 201
    assert response.json()["is_sample"] is False


def test_public_sees_samples_and_never_hidden_tests(client, admin, problem_url, add):
    add(input="SAMPLE-IN", expected_output="SAMPLE-OUT", is_sample=True)
    hidden = add(input="SECRET-IN", expected_output="SECRET-OUT").json()
    publish(admin, problem_url)

    response = client.get("/problems/sum")
    assert response.json()["samples"] == [{"input": "SAMPLE-IN", "expected_output": "SAMPLE-OUT"}]
    assert "SECRET" not in response.text
    assert "SECRET" not in client.get("/problems").text

    # Turning a hidden test into a sample shows it.
    admin("PATCH", f"{problem_url}/test-cases/{hidden['id']}", json={"is_sample": True})
    assert len(client.get("/problems/sum").json()["samples"]) == 2


def test_publishing_needs_a_test_case(admin, problem_url, add):
    assert publish(admin, problem_url).status_code == 409
    add()
    assert publish(admin, problem_url).status_code == 200


def test_last_test_case_of_a_published_problem_cannot_be_deleted(admin, problem_url, add):
    first, second = (f"{problem_url}/test-cases/{add().json()['id']}" for _ in range(2))
    publish(admin, problem_url)
    assert admin("DELETE", first).status_code == 204
    assert admin("DELETE", second).status_code == 409
    publish(admin, problem_url, False)
    assert admin("DELETE", second).status_code == 204


def test_list_has_previews_and_detail_has_everything(admin, problem_url, add):
    long_input = "9" * 5000
    test_id = add(input=long_input).json()["id"]
    [row] = admin("GET", f"{problem_url}/test-cases").json()
    assert row["input_preview"] == "9" * admin_test_cases.PREVIEW_CHARS
    assert row["input_length"] == 5000
    detail = admin("GET", f"{problem_url}/test-cases/{test_id}").json()
    assert detail["input"] == long_input


def test_update_changes_only_sent_fields(admin, problem_url, add):
    before = add().json()
    url = f"{problem_url}/test-cases/{before['id']}"
    after = admin("PATCH", url, json={"expected_output": "4"}).json()
    assert after == {**before, "expected_output": "4"}


def test_windows_newlines_are_converted(add):
    body = add(input="1\r\n2\r\n", expected_output="3\r\n").json()
    assert (body["input"], body["expected_output"]) == ("1\n2\n", "3\n")


def test_empty_input_is_allowed(add):
    assert add(input="").status_code == 201


@pytest.mark.parametrize(
    "change",
    [
        {"expected_output": ""},
        {"expected_output": " \n"},
        {"input": None},
        {"input": "x" * 1_000_001},
        {"input": "\x00"},  # Postgres can't store this character
        {"hidden": True},
    ],
)
def test_invalid_test_case_is_rejected(add, change):
    assert add(**change).status_code == 422


def test_number_of_test_cases_is_limited(add, monkeypatch):
    monkeypatch.setattr(admin_test_cases, "MAX_TEST_CASES", 2)
    assert [add().status_code for _ in range(3)] == [201, 201, 409]


def test_test_case_is_only_reachable_through_its_own_problem(admin, add):
    test_id = add().json()["id"]
    other = admin("POST", "/admin/problems", json={**PROBLEM, "title": "Other"}).json()["id"]
    url = f"/admin/problems/{other}/test-cases/{test_id}"
    assert admin("GET", url).status_code == 404
    assert admin("PATCH", url, json={"is_sample": True}).status_code == 404
    assert admin("DELETE", url).status_code == 404


def test_unknown_problem_is_404(admin):
    url = "/admin/problems/999999/test-cases"
    assert admin("GET", url).status_code == 404
    assert admin("POST", url, json={"expected_output": "1"}).status_code == 404


def test_deleting_a_problem_deletes_its_test_cases(admin, db, problem_url, add):
    add()
    assert admin("DELETE", problem_url).status_code == 204
    assert db.scalar(select(func.count()).select_from(models.TestCase)) == 0
