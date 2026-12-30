from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from secrets import token_hex
from types import SimpleNamespace

import pytest
from conftest import Repository
from dateutil.relativedelta import relativedelta
from factories import make_subscription, subscription_input
from flask import Flask
from flask.testing import FlaskClient
from html_page import Element, read_editor, read_page
from sqlalchemy.exc import IntegrityError
from werkzeug.test import TestResponse

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.enums.payment_method import PaymentMethod
from subs.services.icons import Icon
from subs.services.subscription import local_today

NEW_ICON = Icon(data_uri="data:image/png;base64,bmV3", color="#00ff00")


def _form_data(**overrides: str) -> dict[str, str]:
    return {
        "service": "Netflix",
        "start_date": "2026-01-31",
        "category": "Entertainment",
        "billing_period": "month",
        "billing_interval": "1",
        "billing_date_offset": "2",
        "payment_method": "mBank MasterCard",
        "cost": "12.90",
        "image_url": "https://cdn.example.com/netflix.png",
    } | overrides


def _saved_form(client: FlaskClient, subscription_id: int = 1) -> dict[str, str]:
    """What the editor of a saved subscription holds, including its locked fields."""
    editor = read_editor(client.get(f"/subscriptions/{subscription_id}"))
    editor.find("fieldset", id="billing-details").attributes.pop("disabled", None)
    return editor.submitted_values()


def _error(response: TestResponse, field: str) -> str:
    assert response.status_code == 422
    editor = read_editor(response)
    message = editor.find("p", id=f"{field}-error")
    controls = [item for item in editor.find_all(name=field) if item.attributes.get("type") != "hidden"]
    assert controls
    if field in {"active", "category"}:
        assert {control.attributes["type"] for control in controls} == {"radio"}
    else:
        for control in controls:
            assert control.attributes.get("aria-invalid") == "true"
            assert message.attributes["id"] in control.attributes.get("aria-describedby", "").split()
    return message.text


def _assert_details_locked(response: TestResponse, *, locked: bool) -> None:
    editor = read_editor(response)
    details = editor.find("fieldset", id="billing-details")
    for name in (
        "category",
        "start_date",
        "billing_period",
        "billing_interval",
        "billing_date_offset",
        "payment_method",
        "cost",
    ):
        assert {control.disabled for control in details.find_all(name=name)} == {locked}
    for name in ("service", "image_url", "active"):
        assert {control.disabled for control in editor.find_all(name=name)} == {False}


def test_create_saves_normalized_values(authenticated_client: FlaskClient, repository: Repository) -> None:
    response = authenticated_client.post(
        "/subscriptions/add",
        data=_form_data(
            service="  Netflix  ",
            category="Professional",
            billing_date_offset="-5",
            cost="0",
            url="https://posted.example.com",
            image_url="  ",
        ),
        follow_redirects=True,
    )

    assert [item.status_code for item in response.history] == [302]
    assert response.status_code == 200
    assert read_page(response).find(id="notifications").text == "Netflix added"
    (saved,) = repository.rows
    expected = subscription_input() | {
        "category": Category.PROFESSIONAL,
        "billing_date_offset": -5,
        "cost": Decimal(0),
        "url": None,
        "image_url": None,
    }
    assert {name: getattr(saved, name) for name in expected} == expected
    assert saved.active is True
    assert saved.end_date is None
    repository.commit.assert_called_once_with()


def test_edit_saves_all_fields_and_reloads_editor(authenticated_client: FlaskClient, repository: Repository) -> None:
    saved = make_subscription()
    repository.rows.append(saved)
    data = _form_data(
        service="Nebula",
        start_date="2024-02-29",
        category="Professional",
        billing_period="year",
        billing_interval="2",
        billing_date_offset="-5",
        payment_method="mBank VISA",
        cost="8.10",
        image_url="https://nebula.example.com/logo.png",
        active="true",
    )

    response = authenticated_client.post(
        "/subscriptions/1", data=data | {"id": "99", "end_date": "1900-01-01"}, follow_redirects=True
    )

    assert [item.status_code for item in response.history] == [302]
    assert response.status_code == 200
    assert read_page(response).find(id="notifications").text == "Nebula saved"
    expected = {
        "service": "Nebula",
        "start_date": date(2024, 2, 29),
        "category": Category.PROFESSIONAL,
        "billing_period": BillingPeriod.YEAR,
        "billing_interval": 2,
        "billing_date_offset": -5,
        "payment_method": PaymentMethod.MBANK_VISA,
        "cost": Decimal("8.10"),
        "image_url": data["image_url"],
        "active": True,
        "id": 1,
        "end_date": None,
    }
    assert {name: getattr(saved, name) for name in expected} == expected
    repository.commit.assert_called_once_with()

    editor = read_editor(authenticated_client.get("/subscriptions/1"))
    assert editor.submitted_values() == data
    # The form posts to the editor's own address, so a reload after an error still works.
    assert editor.attributes["action"] == "/subscriptions/1"
    assert editor.find("button", formaction="/subscriptions/1/remove")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("service", "   "),
        ("start_date", "2026-02-31"),
        ("cost", "sNaN"),
        ("image_url", "ftp://example.com"),
    ],
)
def test_invalid_create_returns_field_error_without_saving(
    authenticated_client: FlaskClient, repository: Repository, field: str, value: str
) -> None:
    response = authenticated_client.post("/subscriptions/add", data=_form_data(**{field: value}))

    assert _error(response, field)
    assert read_editor(response).submitted_values() == _form_data(**{field: value.strip()})
    assert repository.rows == []
    repository.commit.assert_not_called()


def test_invalid_edit_preserves_entered_and_saved_values(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    saved = make_subscription(active=False, end_date=date(2026, 3, 2))
    repository.rows.append(saved)
    before = dict(vars(saved))
    data = _form_data(service="Unsaved", active="true", cost="sNaN", image_url="https://unsaved.example.com")

    response = authenticated_client.post("/subscriptions/1", data=data)

    assert _error(response, "cost") == "Enter an amount, like 9.99."
    _assert_details_locked(response, locked=False)
    editor = read_editor(response)
    assert editor.submitted_values() == data
    assert editor.find(data_end_date="").text == "2 March 2026"
    # Choosing Cancelled again loads the saved details from this address.
    assert "data-saved-as-cancelled" in editor.attributes
    assert editor.attributes["action"] == "/subscriptions/1"
    assert _saved_form(authenticated_client) == _form_data(active="false")
    assert vars(saved) == before
    repository.commit.assert_not_called()


def test_invalid_status_is_rejected(authenticated_client: FlaskClient, repository: Repository) -> None:
    saved = make_subscription()
    repository.rows.append(saved)

    response = authenticated_client.post("/subscriptions/1", data=_form_data(active="paused"))

    assert _error(response, "active")
    assert saved.active is True
    repository.commit.assert_not_called()


@pytest.mark.parametrize("path", ["/subscriptions/add", "/subscriptions/1"])
def test_duplicate_name_is_rejected_including_cancelled_records(
    authenticated_client: FlaskClient, repository: Repository, path: str
) -> None:
    saved = make_subscription()
    duplicate = make_subscription(id=2, service="Nebula", active=False, end_date=date(2026, 3, 2))
    repository.rows.extend([saved, duplicate])
    before = [dict(vars(row)) for row in repository.rows]

    response = authenticated_client.post(path, data=_form_data(service=" nebula ", active="true"))

    assert _error(response, "service") == "nebula is already on your list."
    assert [vars(row) for row in repository.rows] == before
    repository.commit.assert_not_called()


def test_cancel_uses_submitted_schedule(app: Flask, authenticated_client: FlaskClient, repository: Repository) -> None:
    saved = make_subscription()
    repository.rows.append(saved)
    today = local_today(app.config["TIMEZONE"])

    response = authenticated_client.post(
        "/subscriptions/1",
        data=_form_data(active="false", start_date=today.isoformat(), billing_date_offset="5"),
    )

    assert response.status_code == 302
    assert saved.active is False
    assert saved.start_date == today
    assert saved.billing_date_offset == 5
    assert saved.end_date == today + relativedelta(months=1) + timedelta(days=5)
    repository.commit.assert_called_once_with()


def test_reactivate_clears_expiration(authenticated_client: FlaskClient, repository: Repository) -> None:
    saved = make_subscription(active=False, end_date=date(2026, 3, 2))
    repository.rows.append(saved)

    response = authenticated_client.post("/subscriptions/1", data=_form_data(active="true", cost="15"))

    assert response.status_code == 302
    assert saved.active is True
    assert saved.end_date is None
    assert saved.cost == Decimal(15)
    repository.commit.assert_called_once_with()


def test_reactivate_without_javascript_keeps_locked_details(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    saved = make_subscription(active=False, end_date=date(2026, 3, 2), category=Category.ESSENTIAL)
    repository.rows.append(saved)
    before = dict(vars(saved))

    submitted = read_editor(authenticated_client.get("/subscriptions/1")).submitted_values() | {"active": "true"}
    response = authenticated_client.post("/subscriptions/1", data=submitted)

    assert set(submitted) == {"service", "image_url", "active"}
    assert response.status_code == 302
    assert vars(saved) == before | {"active": True, "end_date": None}


def test_cancelling_saves_a_changed_cost_and_keeps_the_category(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    saved = make_subscription(category=Category.ESSENTIAL)
    repository.rows.append(saved)

    submitted = read_editor(authenticated_client.get("/subscriptions/1")).submitted_values()
    response = authenticated_client.post("/subscriptions/1", data=submitted | {"active": "false", "cost": "11,50"})

    assert response.status_code == 302
    assert (saved.active, saved.cost, saved.category) == (False, Decimal("11.50"), Category.ESSENTIAL)


@pytest.mark.parametrize("forged", [False, True], ids=["omitted", "forged"])
def test_cancelled_edit_preserves_protected_values(
    authenticated_client: FlaskClient, repository: Repository, forged: bool
) -> None:
    saved = make_subscription(
        start_date=date(2026, 1, 15), billing_date_offset=-5, active=False, end_date=date(2026, 9, 15)
    )
    repository.rows.append(saved)
    before = dict(vars(saved))
    data = {"service": "Renamed", "image_url": "", "active": "false"}
    if forged:
        data = (
            _form_data(
                start_date="invalid",
                category="invalid",
                billing_period="invalid",
                billing_interval="0",
                billing_date_offset="invalid",
                payment_method="invalid",
                cost="sNaN",
                end_date="1900-01-01",
            )
            | data
        )

    response = authenticated_client.post("/subscriptions/1", data=data)

    assert response.status_code == 302
    assert vars(saved) == before | {"service": "Renamed", "image_url": None}
    repository.commit.assert_called_once_with()


@pytest.mark.parametrize("active", [True, False], ids=["active", "cancelled"])
def test_posted_link_is_ignored_and_saved_link_is_kept(
    authenticated_client: FlaskClient, repository: Repository, active: bool
) -> None:
    link = "https://saved.example.com/account"
    saved = make_subscription(url=link, active=active, end_date=None if active else date(2026, 3, 2))
    repository.rows.append(saved)

    response = authenticated_client.post(
        "/subscriptions/1",
        data=_form_data(
            service="Renamed",
            image_url="https://changed.example.com/logo.png",
            url="https://changed.example.com",
            active="true" if active else "false",
        ),
    )

    assert response.status_code == 302
    assert (saved.service, saved.image_url) == ("Renamed", "https://changed.example.com/logo.png")
    assert saved.url == link
    repository.commit.assert_called_once_with()
    assert link not in authenticated_client.get("/subscriptions/1").get_data(as_text=True)


def test_invalid_cancelled_edit_preserves_errors_and_locked_saved_details(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    saved = make_subscription(active=False, end_date=date(2026, 3, 2))
    repository.rows.append(saved)
    before = dict(vars(saved))

    response = authenticated_client.post(
        "/subscriptions/1",
        data={"service": "Unsaved", "active": "false", "image_url": "ftp://invalid.example.com"},
    )

    assert _error(response, "image_url") == "Enter an image link or a website."
    _assert_details_locked(response, locked=True)
    editor = read_editor(response)
    assert editor.submitted_values() == {
        "service": "Unsaved",
        "active": "false",
        "image_url": "ftp://invalid.example.com",
    }
    assert editor.find(name="cost").value == "12.90"
    assert editor.find(data_end_date="").text == "2 March 2026"
    assert vars(saved) == before
    repository.commit.assert_not_called()


def test_invalid_cancellation_retains_pending_details(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    saved = make_subscription()
    repository.rows.append(saved)
    before = dict(vars(saved))

    data = _form_data(active="false", start_date="2026-01-15", billing_interval="3", cost="sNaN")
    response = authenticated_client.post("/subscriptions/1", data=data)

    assert _error(response, "cost") == "Enter an amount, like 9.99."
    _assert_details_locked(response, locked=True)
    editor = read_editor(response)
    details = editor.find("fieldset", id="billing-details")
    assert [details.find(name=name).value for name in ("start_date", "billing_interval", "cost")] == [
        "2026-01-15",
        "3",
        "sNaN",
    ]
    # Without JavaScript the locked fields would be missing from the next attempt.
    assert editor.submitted_values() == data
    assert vars(saved) == before
    repository.commit.assert_not_called()


@pytest.mark.parametrize("active", [True, False])
def test_direct_editor_link_locks_only_cancelled_details(
    authenticated_client: FlaskClient, repository: Repository, active: bool
) -> None:
    repository.rows.append(make_subscription(active=active, end_date=None if active else date(2026, 3, 2)))

    response = authenticated_client.get("/subscriptions/1")

    assert response.status_code == 200
    _assert_details_locked(response, locked=not active)


def test_delete_is_post_only_and_removes_record(authenticated_client: FlaskClient, repository: Repository) -> None:
    saved = make_subscription()
    repository.rows.append(saved)

    assert authenticated_client.get("/subscriptions/1/remove").status_code == 405
    assert authenticated_client.delete("/subscriptions/1/remove").status_code == 405
    assert repository.rows == [saved]
    response = authenticated_client.post("/subscriptions/1/remove", follow_redirects=True)

    assert [item.status_code for item in response.history] == [302]
    assert response.status_code == 200
    assert read_page(response).find(id="notifications").text == "Netflix deleted"
    assert repository.rows == []
    repository.commit.assert_called_once_with()


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/subscriptions/404"), ("POST", "/subscriptions/404"), ("POST", "/subscriptions/404/remove")],
)
def test_missing_record_redirects_with_error(
    authenticated_client: FlaskClient, repository: Repository, method: str, path: str
) -> None:
    response = authenticated_client.open(path, method=method, follow_redirects=True)

    assert [item.status_code for item in response.history] == [302]
    assert response.status_code == 200
    notification = read_page(response).find(id="notifications").find("p", class_="bad")
    assert notification.text == "That subscription could not be found."
    repository.commit.assert_not_called()


class _UniqueViolation(Exception):
    diag = SimpleNamespace(constraint_name="subscriptions_service_key")


@pytest.mark.parametrize(
    ("path", "cause", "message"),
    [
        ("/subscriptions/add", _UniqueViolation(), b"Changed is already on your list."),
        ("/subscriptions/1", Exception("check"), b"violates a database constraint"),
    ],
)
def test_failed_commit_rolls_back_and_returns_useful_error(
    authenticated_client: FlaskClient, repository: Repository, path: str, cause: Exception, message: bytes
) -> None:
    repository.rows.append(make_subscription())
    repository.commit.side_effect = IntegrityError("WRITE", {}, cause)

    response = authenticated_client.post(path, data=_form_data(service="Changed", active="true"))

    assert response.status_code == 422
    assert message in response.data
    repository.commit.assert_called_once_with()
    repository.rollback.assert_called_once_with()


def test_add_without_javascript(
    authenticated_client: FlaskClient, repository: Repository, set_today: Callable[[date], None]
) -> None:
    set_today(date(2026, 12, 29))
    editor = read_editor(authenticated_client.get("/subscriptions/add"))

    assert editor.find("h2").text == "New subscription"
    assert editor.find_all(name="active") == []
    submitted = editor.submitted_values()
    assert submitted == _form_data(service="", cost="", image_url="", start_date="2026-12-29", billing_date_offset="0")

    response = authenticated_client.post(
        editor.attributes["action"], data=submitted | {"service": "Radio", "cost": "9.99"}
    )
    assert response.status_code == 302
    (saved,) = repository.rows
    assert (saved.service, saved.cost, saved.start_date) == ("Radio", Decimal("9.99"), date(2026, 12, 29))


def test_delete_asks_inside_the_editor(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.rows.append(make_subscription())

    def visible(path: str) -> str:
        return read_editor(authenticated_client.get(path)).text

    question = "Delete Netflix? You can't undo this."
    assert question not in visible("/subscriptions/1")
    assert "Delete subscription" in visible("/subscriptions/1")
    assert question in visible("/subscriptions/1?delete=1")
    link = read_editor(authenticated_client.get("/subscriptions/1")).find("a", class_="delete")
    assert link.attributes["href"] == "/subscriptions/1?delete=1"


def test_create_stores_a_copy_of_the_icon(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.find_icon.return_value = NEW_ICON

    authenticated_client.post("/subscriptions/add", data=_form_data(image_url=" voyo.sk "))

    repository.find_icon.assert_called_once_with("Netflix", "voyo.sk")
    (saved,) = repository.rows
    assert (saved.image_url, saved.icon, saved.icon_color) == ("voyo.sk", NEW_ICON.data_uri, NEW_ICON.color)


@pytest.mark.parametrize("found", [NEW_ICON, None], ids=["found", "not found"])
@pytest.mark.parametrize("active", ["true", "false"])
@pytest.mark.parametrize(
    "change", [{"service": "Nebula"}, {"image_url": "nebula.tv"}, {"image_url": ""}], ids=["name", "field", "no field"]
)
def test_new_name_or_icon_field_replaces_the_icon(
    authenticated_client: FlaskClient,
    repository: Repository,
    change: dict[str, str],
    active: str,
    found: Icon | None,
) -> None:
    saved = make_subscription(
        active=active == "true",
        end_date=None if active == "true" else date(2026, 3, 2),
        icon="data:image/png;base64,b2xk",
        icon_color="#ff0000",
    )
    repository.rows.append(saved)
    repository.find_icon.return_value = found

    response = authenticated_client.post("/subscriptions/1", data=_form_data(active=active) | change)

    assert response.status_code == 302
    repository.find_icon.assert_called_once_with(saved.service, saved.image_url)
    assert (saved.icon, saved.icon_color) == ((found.data_uri, found.color) if found else (None, None))
    repository.commit.assert_called_once_with()


@pytest.mark.parametrize("active", ["true", "false"])
def test_other_changes_keep_the_icon_without_a_lookup(
    authenticated_client: FlaskClient, repository: Repository, active: str
) -> None:
    saved = make_subscription(icon="data:image/png;base64,b2xk", icon_color="#ff0000")
    repository.rows.append(saved)
    repository.find_icon.return_value = NEW_ICON

    authenticated_client.post("/subscriptions/1", data=_form_data(active=active, cost="15", service=" Netflix "))

    repository.commit.assert_called_once_with()
    repository.find_icon.assert_not_called()
    assert (saved.cost, saved.icon, saved.icon_color) == (Decimal(15), "data:image/png;base64,b2xk", "#ff0000")


def test_rejected_form_starts_no_lookup(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.rows.append(make_subscription(service="Nebula"))

    assert authenticated_client.post("/subscriptions/add", data=_form_data(service="nebula")).status_code == 422
    assert authenticated_client.post("/subscriptions/add", data=_form_data(cost="")).status_code == 422
    repository.find_icon.assert_not_called()


@pytest.mark.parametrize("value", ["voyo.sk", "www.Voyo.sk", "HTTPS://example.com/a.png", "http://localhost:8000/a"])
def test_icon_field_takes_a_website_or_an_image_link(
    authenticated_client: FlaskClient, repository: Repository, value: str
) -> None:
    assert authenticated_client.post("/subscriptions/add", data=_form_data(image_url=value)).status_code == 302
    assert repository.rows[0].image_url == value


@pytest.mark.parametrize(
    "value", ["voyo", "voyo.sk/tv", "voyo sk", "https://", "https://a b", "//voyo.sk", "voyo.sk\n#"]
)
def test_icon_field_refuses_anything_else(
    authenticated_client: FlaskClient, repository: Repository, value: str
) -> None:
    response = authenticated_client.post("/subscriptions/add", data=_form_data(image_url=value))

    assert _error(response, "image_url") == "Enter an image link or a website."
    assert repository.rows == []


def test_notification_has_the_color_and_the_icon_of_its_service(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    repository.rows.append(make_subscription(id=1, service="Nebula", icon="data:image/png;base64,b2xk"))
    # The cookie is compressed, so only random data shows that the icon is not in it.
    large_icon = Icon(data_uri="data:image/png;base64," + token_hex(100_000), color="#c60711")
    repository.find_icon.return_value = large_icon
    name = "ž" * 16 + " " + "ď" * 15

    def toast(response: TestResponse) -> Element:
        # Browsers drop a cookie that is larger than 4096 bytes, and the login with it.
        assert len(response.history[0].headers["Set-Cookie"]) < 1000
        return read_page(response).find(id="notifications").find("p", class_="toast")

    added = toast(authenticated_client.post("/subscriptions/add", data=_form_data(service=name), follow_redirects=True))
    assert added.text == f"{name} added"
    assert added.attributes["data-logo"] == "bright"
    assert added.attributes["style"].startswith("--logo: #c60711; ")
    assert added.find("span", class_="icon").attributes["class"] == "icon full"
    assert added.find("img").attributes["src"] == large_icon.data_uri

    # The image is deleted with its subscription.
    deleted = toast(authenticated_client.post("/subscriptions/2/remove", follow_redirects=True))
    assert deleted.text == f"{name} deleted"
    assert deleted.attributes["style"].startswith("--logo: #c60711; ")
    assert deleted.find("span", class_="icon").text == "ŽĎ"
    assert deleted.find_all("img") == []


@pytest.mark.parametrize("path", ["/subscriptions/404", "/logout"])
def test_notification_without_a_service_has_no_icon(
    authenticated_client: FlaskClient, repository: Repository, path: str
) -> None:
    repository.rows.append(make_subscription(icon=NEW_ICON.data_uri, icon_color=NEW_ICON.color))

    toast = read_page(authenticated_client.post(path, follow_redirects=True)).find("p", class_="toast")

    assert toast.find_all("span") == []
    assert set(toast.attributes) == {"class"}
