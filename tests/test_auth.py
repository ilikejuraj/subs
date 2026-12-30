import pytest
from conftest import TEST_PASSPHRASE, Repository
from factories import make_subscription
from flask import Flask
from flask.testing import FlaskClient
from html_page import read_page


@pytest.mark.parametrize("path", ["/subscriptions/add", "/subscriptions/1", "/subscriptions/preview?service=Netflix"])
def test_private_routes_require_login(app: Flask, path: str) -> None:
    response = app.test_client().get(path)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_login_authenticates_and_logout_clears_session(app: Flask, repository: Repository) -> None:
    client = app.test_client()

    response = client.post("/login", data={"passphrase": TEST_PASSPHRASE})
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert client.get("/subscriptions/add").status_code == 200

    logout = client.post("/logout", follow_redirects=True)
    assert logout.request.path == "/"
    assert read_page(logout).find(id="notifications").text == "Logged out"
    assert client.get("/subscriptions/add").status_code == 302
    with client.session_transaction() as session:
        assert not session.get("authenticated")


def test_rejected_login_keeps_editor_private(app: Flask, repository: Repository) -> None:
    client = app.test_client()

    response = client.post("/login", data={"passphrase": "wrong"})

    assert response.status_code == 200
    page = read_page(response)
    assert page.find("p", id="passphrase-error").text == "Wrong passphrase. Try again."
    assert page.find("input", id="passphrase").value == ""
    assert client.get("/subscriptions/add").status_code == 302
    with client.session_transaction() as session:
        assert not session.get("authenticated")


@pytest.mark.parametrize("path", ["/login", "/logout", "/subscriptions/add", "/subscriptions/1/remove"])
def test_csrf_rejection_renders_error_without_changes(
    app: Flask, authenticated_client: FlaskClient, repository: Repository, path: str
) -> None:
    app.config["WTF_CSRF_ENABLED"] = True

    response = authenticated_client.post(path)

    assert response.status_code == 400
    assert "Your form has expired or could not be verified." in read_page(response).find("main").text
    with authenticated_client.session_transaction() as session:
        assert session.get("authenticated") is True
    repository.commit.assert_not_called()


def test_calendar_token_is_only_exposed_on_authenticated_dashboard(
    app: Flask, authenticated_client: FlaskClient
) -> None:
    token = app.config["CALENDAR_FEED_TOKEN"].encode()

    assert token not in app.test_client().get("/login").data
    assert token not in app.test_client().get("/").data
    assert token in authenticated_client.get("/").data


def test_invalid_calendar_token_is_public_but_hidden(app: Flask) -> None:
    assert app.test_client().get("/calendar/not-the-token.ics").status_code == 404


def test_valid_calendar_token_returns_feed_without_login(app: Flask, repository: Repository) -> None:
    token = app.config["CALENDAR_FEED_TOKEN"]

    response = app.test_client().get(f"/calendar/{token}.ics")

    assert response.status_code == 200
    assert response.content_type == "text/calendar; charset=utf-8"
    assert response.headers["Content-Disposition"] == "inline; filename=subscription.ics"
    assert response.data.startswith(b"BEGIN:VCALENDAR")


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/", 200),
        ("GET", "/?sort=cost", 200),
        ("GET", "/login", 302),
        ("GET", "/subscriptions/1", 200),
        ("GET", "/subscriptions/preview", 200),
        ("GET", "/subscriptions/999", 302),
        ("GET", "/nothing", 404),
        ("POST", "/subscriptions/add", 422),
        ("POST", "/subscriptions/1/remove", 302),
    ],
)
def test_browsers_never_store_an_answer_to_the_owner(
    authenticated_client: FlaskClient, repository: Repository, method: str, path: str, status: int
) -> None:
    repository.rows.append(make_subscription())

    response = authenticated_client.open(path, method=method)

    assert response.status_code == status
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("GET", "/", 200),
        ("GET", "/?sort=cost", 200),
        ("GET", "/login", 200),
        ("POST", "/login", 200),
        ("POST", "/logout", 302),
        ("GET", "/subscriptions/1", 302),
        ("GET", "/nothing", 404),
        ("GET", "/calendar/not-the-token.ics", 404),
    ],
)
def test_browsers_never_store_an_answer_to_a_guest(
    app: Flask, repository: Repository, method: str, path: str, status: int
) -> None:
    """A stored page with the login form still holds the passphrase."""
    response = app.test_client().open(path, method=method, data={"passphrase": "wrong"} if method == "POST" else None)

    assert response.status_code == status
    assert response.headers["Cache-Control"] == "no-store"


def test_browsers_never_store_an_error_page(
    app: Flask, repository: Repository, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.config["WTF_CSRF_ENABLED"] = True
    expired = app.test_client().post("/login")
    assert (expired.status_code, expired.headers["Cache-Control"]) == (400, "no-store")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    monkeypatch.setattr("subs.repositories.subscription.get_all_subscriptions", lambda: 1 / 0)
    broken = app.test_client().get("/")
    assert (broken.status_code, broken.headers["Cache-Control"]) == (500, "no-store")


@pytest.mark.parametrize("path", ["/", "/login", "/subscriptions/1", "/nothing", "/calendar/not-the-token.ics"])
def test_search_engines_index_nothing(app: Flask, repository: Repository, path: str) -> None:
    assert app.test_client().get(path).headers["X-Robots-Tag"] == "noindex"
