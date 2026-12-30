from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal

import pytest
from conftest import TEST_PASSPHRASE, Repository
from factories import make_subscription
from flask import Flask
from flask.testing import FlaskClient
from html_page import Element, read_page
from itsdangerous import TimestampSigner
from werkzeug.test import TestResponse

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.enums.payment_method import PaymentMethod
from subs.models.subscription import Subscription

PUBLIC_ENDPOINTS = {"subscriptions.index", "auth.login", "auth.logout", "calendar.ical"}
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE")

# Per charge, per month, and the sums by category, by month, and of "Later this week".
AMOUNTS_OF_THE_OWNER = (
    *("40.17", "643.21", "17.83", "29.47", "51.97"),
    *("53.60", "77.26", "69.64", "200.50", "2,406.05"),
    *("158.79", "784.17", "140.96"),
)
AMOUNTS_PER_YEAR = ("482.04", "927.16", "353.64", "623.64")
OTHER_PRIVATE_VALUES = ("€", "mBank", "MasterCard", "VISA", "/calendar/")
# The editor has these, and the list of the owner does not.
START_DATES_AND_LINKS = ("2019", "2020", "2021", "2022", "2018", "example.com")


def _subscriptions() -> list[Subscription]:
    return [
        make_subscription(
            id=1,
            service="Alpha",
            start_date=date(2019, 1, 31),
            billing_date_offset=-3,
            cost=Decimal("40.17"),
            image_url=None,
        ),
        make_subscription(
            id=2,
            service="Beta",
            category=Category.ESSENTIAL,
            start_date=date(2022, 2, 11),
            billing_period=BillingPeriod.YEAR,
            cost=Decimal("643.21"),
            payment_method=PaymentMethod.MBANK_VISA,
        ),
        make_subscription(
            id=3,
            service="Gamma",
            category=Category.PROFESSIONAL,
            start_date=date(2020, 1, 3),
            billing_period=BillingPeriod.WEEK,
            billing_date_offset=0,
            cost=Decimal("17.83"),
        ),
        make_subscription(
            id=4,
            service="Delta",
            start_date=date(2021, 3, 31),
            billing_date_offset=0,
            cost=Decimal("29.47"),
            icon="data:image/png;base64,REVMVEE=",
            icon_color="#c60711",
        ),
        make_subscription(
            id=5,
            service="Omega",
            start_date=date(2018, 6, 12),
            active=False,
            end_date=date(2027, 1, 12),
            cost=Decimal("51.97"),
        ),
    ]


@pytest.fixture
def filled(repository: Repository, set_today: Callable[[date], None]) -> Repository:
    set_today(date(2026, 12, 29))
    repository.rows += _subscriptions()
    return repository


def _spellings(amounts: tuple[str, ...]) -> set[str]:
    plain = {amount.replace(",", "") for amount in amounts}
    return {*amounts, *plain, *(amount.replace(".", ",") for amount in plain)}


def _answers_to_a_guest(client: FlaskClient) -> Iterator[TestResponse]:
    for path in ("/", "/?sort=cost", "/?sort=name", "/login"):
        yield client.get(path)
    for data in ({"passphrase": "wrong"}, {}):
        yield client.post("/login", data=data, follow_redirects=True)
    for path in ("/subscriptions/1", "/subscriptions/add", "/subscriptions/preview?id=1"):
        yield client.get(path, follow_redirects=True)
    for path in ("/subscriptions/1", "/subscriptions/add", "/subscriptions/1/remove", "/logout"):
        yield client.post(path, data={"cost": "1"}, follow_redirects=True)


def _sent(response: TestResponse) -> str:
    """Everything that reaches the browser, with the redirects on the way."""
    return "\n".join(f"{answer.headers}\n{answer.get_data(as_text=True)}" for answer in (*response.history, response))


def test_guest_receives_no_private_value(app: Flask, filled: Repository, monkeypatch: pytest.MonkeyPatch) -> None:
    # A signed cookie contains the second, and in some seconds it contains a value such as VISA by chance.
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: 1798502400)
    private_values = {
        *_spellings(AMOUNTS_OF_THE_OWNER + AMOUNTS_PER_YEAR),
        *OTHER_PRIVATE_VALUES,
        *START_DATES_AND_LINKS,
        app.config["CALENDAR_FEED_TOKEN"],
    }

    for response in _answers_to_a_guest(app.test_client()):
        sent = _sent(response)
        assert response.status_code == 200
        assert all(row.service in sent for row in filled.rows)
        assert [value for value in private_values if value in sent] == [], response.request.path


def test_owner_receives_the_same_private_values(
    app: Flask, authenticated_client: FlaskClient, filled: Repository
) -> None:
    sent = "".join(_sent(authenticated_client.get(path)) for path in ("/", "/?sort=cost"))

    expected = (*AMOUNTS_OF_THE_OWNER, *OTHER_PRIVATE_VALUES, app.config["CALENDAR_FEED_TOKEN"])
    assert [value for value in expected if value not in sent] == []


def test_guest_page_does_not_depend_on_private_values(
    app: Flask, filled: Repository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole percents, the order by cost, and the next dates stay the same. Everything else is different."""
    now = TimestampSigner("key").get_timestamp()
    monkeypatch.setattr(TimestampSigner, "get_timestamp", lambda _self: now)  # cookies contain the second
    before = [_sent(response) for response in _answers_to_a_guest(app.test_client())]

    for row, cost, start_date in zip(
        filled.rows,
        ("40.31", "642.08", "17.95", "29.62", "60.00"),
        (date(2020, 1, 31), date(2023, 2, 11), date(2020, 1, 10), date(2021, 5, 31), date(2017, 6, 1)),
        strict=True,
    ):
        row.cost = Decimal(cost)
        row.start_date = start_date
        row.payment_method = PaymentMethod.MBANK_VISA if row.id != 2 else PaymentMethod.MBANK_MASTERCARD
        row.image_url = row.image_url and "https://other.example.org/icon.png"

    assert [_sent(response) for response in _answers_to_a_guest(app.test_client())] == before


def test_guest_cannot_use_any_other_address(app: Flask, filled: Repository) -> None:
    before = [{**vars(row)} for row in filled.rows]
    private_rules = [rule for rule in app.url_map.iter_rules() if rule.endpoint not in PUBLIC_ENDPOINTS]
    assert private_rules

    for rule in private_rules:
        address = rule.rule.replace("<int:subscription_id>", "1")
        for method in METHODS:
            response = app.test_client().open(address, method=method, data={"cost": "1", "active": "false"})
            if response.status_code != 405 or method in (rule.methods or ()):
                assert (response.status_code, response.headers.get("Location")) == (302, "/login"), (method, address)

    filled.commit.assert_not_called()
    assert [vars(row) for row in filled.rows] == before


def test_logging_out_hides_the_private_values_again(app: Flask, filled: Repository) -> None:
    client = app.test_client()
    client.post("/login", data={"passphrase": TEST_PASSPHRASE})
    assert "40.17€" in client.get("/").text

    client.post("/logout")

    assert "€" not in client.get("/").text


@pytest.mark.parametrize("path", ["/", "/login"])
def test_shared_caches_keep_guests_and_the_owner_apart(app: Flask, filled: Repository, path: str) -> None:
    client = app.test_client()
    assert client.get(path).headers["Vary"] == "Cookie"

    client.post("/login", data={"passphrase": TEST_PASSPHRASE})

    assert client.get(path).headers["Vary"] == "Cookie"


def _list(page: Element) -> list[str]:
    """Headings, dates, and rows in the order on the page."""
    lines = []
    for section in page.find("div", class_="list").find_all("section"):
        lines.append(section.find("h2").text)
        for day in section.find_all("li", class_="day"):
            lines.append(day.find("time").text)
            lines += [row.text for row in day.find_all(class_="row")]
    return lines


def test_guest_page_sorted_by_date(app: Flask, filled: Repository) -> None:
    page = read_page(app.test_client().get("/"))

    header = page.find("header")
    assert header.find("h1").text == "In 2 days Thursday 31 December"
    assert [row.text for row in header.find_all(class_="row")] == [
        "Alpha Entertainment Access renewed 28 Dec monthly",
        "Delta Entertainment monthly",
    ]
    assert page.find("div", class_="sum").text == "4 active 1 cancelled"
    assert _list(page) == [
        "Later this week",
        "1 Fri",
        "Gamma Professional weekly",
        "January",
        "12 Tue",
        "Omega Entertainment, ends monthly",
        "Later",
        "11 Feb",
        "Beta Essential Access renews 13 Feb yearly",
    ]


def test_guest_page_sorted_by_cost(app: Flask, filled: Repository) -> None:
    page = read_page(app.test_client().get("/?sort=cost"))

    assert _list(page) == [
        "Share of cost",
        "1 Jan",
        "Gamma Professional 39%",
        "11 Feb",
        "Beta Essential Access renews 13 Feb 27%",
        "31 Dec",
        "Alpha Entertainment Access renewed 28 Dec 20%",
        "31 Dec",
        "Delta Entertainment 15%",
        "Cancelled",
        "12 Jan",
        "Omega Entertainment, ends monthly",
    ]


def test_guest_sees_shares_by_category_and_the_number_of_charges_by_month(app: Flask, filled: Repository) -> None:
    side = read_page(app.test_client().get("/")).find("div", class_="side")

    assert [heading.text for heading in side.find_all("h2")] == ["Spending by category", "Charges by month"]
    assert [item.text for item in side.find("ul", class_="shares").find_all("li")] == [
        "Essential 27%",
        "Entertainment 35%",
        "Professional 39%",
    ]
    months = side.find("ol", class_="months").find_all("li")
    assert [month.text for month in months] == [
        *("Jan 7", "Feb 7", "Mar 6", "Apr 7", "May 6", "Jun 6"),
        *("Jul 7", "Aug 6", "Sep 6", "Oct 7", "Nov 6", "Dec 7"),
    ]
    february = months[1].find("span", class_="bar")
    assert february.attributes["style"] == "width: 100.0%"
    assert [(part.attributes["data-category"], part.attributes["style"]) for part in february.find_all("i")] == [
        ("Essential", "flex: 0.1429"),
        ("Entertainment", "flex: 0.2857"),
        ("Professional", "flex: 0.5714"),
    ]


def test_guest_page_has_no_control_except_sorting_and_login(app: Flask, filled: Repository) -> None:
    page = read_page(app.test_client().get("/"))

    assert [link.attributes["href"] for link in page.find_all("a") if "hidden" not in link.attributes] == [
        *("/login", "/?sort=date", "/?sort=cost", "/?sort=name"),
        *("https://jurajpovinec.com", "https://github.com/ilikejuraj/subs"),
    ]
    assert page.find_all("dialog") == []
    (form,) = page.find_all("form")
    assert (form.attributes["action"], "hidden" in form.attributes) == ("/login", True)


def test_guest_page_without_subscriptions(app: Flask, repository: Repository) -> None:
    page = read_page(app.test_client().get("/"))

    assert page.find("h1").text == "Nothing due"
    assert page.find("p", class_="none").text == "There is no active subscription."
    assert page.find("div", class_="sum").text == "0 active 0 cancelled"


def test_guest_page_of_free_subscriptions(app: Flask, repository: Repository) -> None:
    repository.rows.append(make_subscription(cost=Decimal(0)))

    page = read_page(app.test_client().get("/?sort=cost"))
    assert "Netflix Entertainment" in _list(page)[2]
    assert page.find_all("ul", class_="shares") == []
    months = page.find("ol", class_="months").find_all("li")
    assert [month.text.split()[1] for month in months] == ["1"] * 12


@pytest.mark.parametrize("passphrase", [None, "", "wrong"])
def test_login_address_is_the_guest_page_with_the_form_open(
    app: Flask, filled: Repository, passphrase: str | None
) -> None:
    client = app.test_client()
    if passphrase is None:
        response = client.get("/login")
    else:
        response = client.post("/login", data={"passphrase": passphrase}, follow_redirects=True)

    page = read_page(response)
    assert "hidden" not in page.find("form").attributes
    assert "autofocus" in page.find("input", id="passphrase").attributes
    assert [link.text for link in page.find_all("a", class_="plain") if "hidden" not in link.attributes] == ["Cancel"]
    assert page.find("div", class_="sum").text == "4 active 1 cancelled"
    assert [error.text for error in page.find_all("p", class_="error")] == {
        None: [],
        "": ["Enter the passphrase."],
        "wrong": ["Wrong passphrase. Try again."],
    }[passphrase]
