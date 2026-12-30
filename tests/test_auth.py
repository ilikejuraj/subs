from collections.abc import Callable

import pytest
from conftest import TEST_PASSPHRASE, Repository
from factories import make_subscription
from flask import Flask
from flask.testing import FlaskClient
from html_page import read_page
from itsdangerous import TimestampSigner

from subs import create_app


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
    assert client.get_cookie("login") is None


def test_rejected_login_keeps_editor_private(app: Flask, repository: Repository) -> None:
    client = app.test_client()

    response = client.post("/login", data={"passphrase": "wrong"})

    assert response.status_code == 302  # A page would keep the mistyped passphrase, and Reload would send it again.
    assert response.headers["Location"] == "/login"
    page = read_page(client.get("/login"))
    assert page.find("p", id="passphrase-error").text == "Wrong passphrase. Try again."
    assert page.find("input", id="passphrase").value == ""
    assert "Wrong passphrase" not in client.get("/login").text
    assert client.get("/subscriptions/add").status_code == 302
    assert client.get_cookie("login") is None


@pytest.mark.parametrize("path", ["/login", "/subscriptions/add", "/subscriptions/1/remove"])
def test_csrf_rejection_renders_error_without_changes(
    app: Flask, authenticated_client: FlaskClient, repository: Repository, path: str
) -> None:
    app.config["WTF_CSRF_ENABLED"] = True

    response = authenticated_client.post(path)

    assert response.status_code == 400
    assert "Your form has expired or could not be verified." in read_page(response).find("main").text
    assert authenticated_client.get("/subscriptions/add").status_code == 200
    repository.commit.assert_not_called()


def test_logout_needs_no_token(app: Flask, authenticated_client: FlaskClient) -> None:
    app.config["WTF_CSRF_ENABLED"] = True

    _assert_logs_out(authenticated_client, {})


def test_logout_works_from_a_page_that_is_older_than_its_token(
    app: Flask, repository: Repository, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = app.test_client()
    now, hour = TimestampSigner("key").get_timestamp(), 60 * 60
    with monkeypatch.context() as clock:
        clock.setattr(TimestampSigner, "get_timestamp", lambda _self: now - 2 * hour)
        client.post("/login", data={"passphrase": TEST_PASSPHRASE})
        app.config["WTF_CSRF_ENABLED"] = True
        csrf_token = read_page(client.get("/subscriptions/add")).find("input", id="csrf_token").value
    form = {"csrf_token": csrf_token}
    assert client.post("/subscriptions/add", data=form).status_code == 400

    _assert_logs_out(client, form)


def _assert_logs_out(client: FlaskClient, form: dict[str, str]) -> None:
    assert client.get("/subscriptions/add").status_code == 200

    response = client.post("/logout", data=form)

    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    assert client.get_cookie("login") is None
    assert client.get("/subscriptions/add").headers["Location"] == "/login"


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
        ("POST", "/login", 302),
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


def _save_slowly(client: FlaskClient, repository: Repository, meanwhile: Callable[[], object]) -> None:
    """Save a subscription and do something else while the lookup of its icon runs. The answer to the save comes last."""

    def look_up(*_args: object) -> None:
        meanwhile()

    repository.find_icon.side_effect = look_up
    form = {
        "service": "Netflix",
        "start_date": "2026-01-31",
        "category": "Entertainment",
        "billing_period": "month",
        "billing_interval": "1",
        "billing_date_offset": "0",
        "payment_method": "mBank MasterCard",
        "cost": "12.90",
    }
    response = client.post("/subscriptions/add", data=form)

    assert response.status_code == 302
    assert "session=" in response.headers["Set-Cookie"]
    repository.find_icon.assert_called_once()


def test_answer_to_a_slow_save_does_not_undo_a_logout(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    client = authenticated_client

    _save_slowly(client, repository, lambda: client.post("/logout"))

    assert "€" not in client.get("/").text
    assert client.get("/subscriptions/1").headers["Location"] == "/login"


def test_answer_to_a_slow_save_does_not_undo_a_later_login(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    client = authenticated_client

    def log_out_and_in() -> None:
        client.post("/logout")
        client.post("/login", data={"passphrase": TEST_PASSPHRASE})

    _save_slowly(client, repository, log_out_and_in)

    assert "12.90€" in client.get("/").text
    client.post("/logout")
    assert "€" not in client.get("/").text


def test_only_a_login_and_a_logout_write_the_login_cookie(app: Flask, repository: Repository) -> None:
    client = app.test_client()

    login = client.post("/login", data={"passphrase": TEST_PASSPHRASE})
    assert [cookie for cookie in login.headers.getlist("Set-Cookie") if cookie.startswith("login=")]

    for rule in app.url_map.iter_rules():
        if rule.endpoint == "auth.logout":
            continue
        for method in rule.methods or ():
            repository.rows[:] = [make_subscription()]
            address = rule.rule.replace("<int:subscription_id>", "1").replace(
                "<token>", app.config["CALENDAR_FEED_TOKEN"]
            )
            response = client.open(address, method=method)
            assert "login=" not in "".join(response.headers.getlist("Set-Cookie")), (method, address)

    logout = client.post("/logout")
    assert [cookie for cookie in logout.headers.getlist("Set-Cookie") if cookie.startswith("login=;")]


def test_login_needs_an_unchanged_login_cookie(app: Flask, authenticated_client: FlaskClient) -> None:
    client = authenticated_client
    app.config["WTF_CSRF_ENABLED"] = True
    guest = app.test_client()
    csrf_token = read_page(guest.get("/login")).find("input", id="csrf_token").value
    login, session_of_a_guest = client.get_cookie("login"), guest.get_cookie("session")
    assert login and session_of_a_guest
    assert client.get("/subscriptions/add").status_code == 200

    for value in ("", "owner", login.value[:-1], f"x{login.value}", session_of_a_guest.value, csrf_token):
        client.set_cookie("login", value)
        assert client.get("/subscriptions/add").status_code == 302, value

    client.delete_cookie("login")
    assert client.get("/subscriptions/add").status_code == 302


def test_login_ends_after_31_days(app: Flask, repository: Repository, monkeypatch: pytest.MonkeyPatch) -> None:
    client = app.test_client()
    client.post("/login", data={"passphrase": TEST_PASSPHRASE})
    now, day = TimestampSigner("key").get_timestamp(), 24 * 60 * 60

    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: now + 30 * day)
    assert client.get("/subscriptions/add").status_code == 200
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: now + 32 * day)
    assert client.get("/subscriptions/add").status_code == 302


@pytest.mark.parametrize(("environment", "secure"), [("test", False), ("production", True)])
def test_login_cookie_has_the_flags_of_the_session_cookie(
    app_config: dict[str, object], repository: Repository, environment: str, secure: bool
) -> None:
    client = create_app(app_config | {"APP_ENV": environment}).test_client()
    expected = {"HttpOnly", "Path=/", "SameSite=Lax"} | ({"Secure"} if secure else set())

    for path in ("/login", "/logout"):
        cookies = client.post(path, data={"passphrase": TEST_PASSPHRASE}).headers.getlist("Set-Cookie")
        flags = {
            cookie.split("=")[0]: {
                flag for flag in cookie.split("; ")[1:] if not flag.startswith(("Expires", "Max-Age"))
            }
            for cookie in cookies
        }
        assert flags == {"session": expected, "login": expected}


@pytest.mark.parametrize("path", ["/", "/login", "/subscriptions/1", "/nothing", "/calendar/not-the-token.ics"])
def test_search_engines_index_nothing(app: Flask, repository: Repository, path: str) -> None:
    assert app.test_client().get(path).headers["X-Robots-Tag"] == "noindex"
