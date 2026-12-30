from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import Repository
from factories import make_subscription
from flask.testing import FlaskClient
from html_page import Element, read_page

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.enums.payment_method import PaymentMethod

TODAY = date(2026, 12, 29)


@pytest.fixture
def client(authenticated_client: FlaskClient, repository: Repository, set_today: Callable[[date], None]) -> FlaskClient:
    set_today(TODAY)
    repository.rows += [
        make_subscription(id=1, service="Netflix", start_date=date(2023, 1, 31), cost=Decimal("13.99"), image_url=None),
        make_subscription(
            id=2,
            service="Proton",
            category=Category.ESSENTIAL,
            start_date=date(2024, 1, 11),
            billing_period=BillingPeriod.YEAR,
            billing_date_offset=-7,
            cost=Decimal("47.88"),
            payment_method=PaymentMethod.MBANK_VISA,
        ),
        make_subscription(
            id=3,
            service="PlayStation Plus",
            start_date=date(2025, 4, 3),
            billing_interval=3,
            billing_date_offset=0,
            cost=Decimal("24.99"),
        ),
        make_subscription(id=4, service="Disney+", active=False, end_date=date(2027, 1, 12), cost=Decimal("9.99")),
        make_subscription(
            id=5,
            service="Adobe Creative Cloud",
            category=Category.PROFESSIONAL,
            active=False,
            end_date=date(2025, 11, 3),
            cost=Decimal("61.49"),
        ),
    ]
    repository.rows[0].billing_date_offset = 0
    return authenticated_client


def _list(page: Element) -> list[str]:
    """Headings, dates, and rows in the order on the page."""
    lines = []
    for section in page.find("div", class_="list").find_all("section"):
        lines.append(section.find("h2").text)
        for day in section.find_all("li", class_="day"):
            lines.append(day.find("time").text)
            lines += [_row(row) for row in day.find_all("a", class_="row")]
    return lines


def _row(row: Element) -> str:
    return " | ".join(
        row.find("span", class_=name).text for name in ("icon", "name", "category", "schedule", "payment", "cost")
    )


def test_page_sorted_by_date(client: FlaskClient) -> None:
    page = read_page(client.get("/"))

    header = page.find("header")
    assert header.find("h1").text == "In 2 days Thursday 31 December"
    assert [_row(row) for row in header.find_all("a", class_="row")] == [
        "N | Netflix | Entertainment | monthly | mBank MasterCard | 13.99€"
    ]
    assert _list(page) == [
        "Later this week 24.99€",
        "3 Sun",
        "PP | PlayStation Plus | Entertainment | every 3 months | mBank MasterCard | 24.99€",
        "January",
        "11 Mon",
        "P | Proton | Essential Access renews 4 Jan | yearly | mBank VISA | 47.88€",
        "12 Tue",
        "D | Disney+ | Entertainment, ends | monthly | mBank MasterCard | 9.99€",
        "Ended",
        "3 Nov 2025",
        "AC | Adobe Creative Cloud | Professional | monthly | mBank MasterCard | 61.49€",
    ]


def test_page_sorted_by_cost(client: FlaskClient) -> None:
    assert _list(read_page(client.get("/?sort=cost"))) == [
        "Cost per month",
        "31 Dec",
        "N | Netflix | Entertainment | monthly | mBank MasterCard | 13.99€",
        "3 Jan",
        "PP | PlayStation Plus | Entertainment | 24.99€ every 3 months | mBank MasterCard | 8.33€",
        "11 Jan",
        "P | Proton | Essential Access renews 4 Jan | 47.88€ yearly | mBank VISA | 3.99€",
        "Cancelled",
        "3 Nov 2025",
        "AC | Adobe Creative Cloud | Professional, ended | monthly | mBank MasterCard | 61.49€",
        "12 Jan",
        "D | Disney+ | Entertainment, ends | monthly | mBank MasterCard | 9.99€",
    ]


def test_page_sorted_by_name(client: FlaskClient) -> None:
    lines = _list(read_page(client.get("/?sort=name")))

    assert [line.split(" | ")[1] if "|" in line else line for line in lines] == [
        "Active",
        "31 Dec",
        "Netflix",
        "3 Jan",
        "PlayStation Plus",
        "11 Jan",
        "Proton",
        "Cancelled",
        "3 Nov 2025",
        "Adobe Creative Cloud",
        "12 Jan",
        "Disney+",
    ]


@pytest.mark.parametrize(("query", "selected"), [("", "Date"), ("?sort=cost", "Cost"), ("?sort=name", "Name")])
def test_sort_links_mark_the_current_order(client: FlaskClient, query: str, selected: str) -> None:
    links = read_page(client.get(f"/{query}")).find("div", class_="sort").find_all("a")

    assert [link.attributes["href"] for link in links] == ["/?sort=date", "/?sort=cost", "/?sort=name"]
    assert [link.text for link in links if link.attributes.get("aria-current") == "true"] == [selected]


def test_unknown_sort_means_date_order(client: FlaskClient) -> None:
    by_date = read_page(client.get("/"))
    unknown = read_page(client.get("/?sort=<script>"))

    assert _list(unknown) == _list(by_date)
    assert unknown.find("a", aria_current="true").text == "Date"


def test_totals_shares_and_next_12_months(client: FlaskClient) -> None:
    page = read_page(client.get("/"))

    assert page.find("div", class_="sum").text == "26.31€ a month 315.72€ a year"
    assert [item.text for item in page.find("ul", class_="shares").find_all("li")] == [
        "Essential 15% 3.99€",
        "Entertainment 85% 22.32€",
    ]
    months = [item.text for item in page.find("ol", class_="months").find_all("li")]
    assert months[:4] == ["Jan 86.86€", "Feb 13.99€", "Mar 13.99€", "Apr 38.98€"]
    assert len(months) == 12


def test_access_note_belongs_to_the_shown_charge(client: FlaskClient, set_today: Callable[[date], None]) -> None:
    """The access date of 11 January has passed on the 5th, and the next access date is a year later."""
    set_today(date(2027, 1, 5))

    assert "Access renewed 4 Jan" in read_page(client.get("/")).find("header").text


def test_cancelled_row_can_end_close_to_the_last_possible_date(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    repository.rows.append(make_subscription(active=False, end_date=date(9999, 12, 30), billing_date_offset=10))

    assert _list(read_page(authenticated_client.get("/"))) == [
        "Later",
        "30 Dec 9999",
        "N | Netflix | Entertainment, ends | monthly | mBank MasterCard | 12.90€",
    ]


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2027, 1, 31), "Today Sunday 31 January"), (date(2027, 1, 30), "Tomorrow Sunday 31 January")],
)
def test_header_counts_the_days(
    authenticated_client: FlaskClient,
    repository: Repository,
    set_today: Callable[[date], None],
    today: date,
    expected: str,
) -> None:
    set_today(today)
    repository.rows.append(make_subscription(billing_date_offset=0))

    page = read_page(authenticated_client.get("/"))

    assert page.find("h1").text == expected
    assert _list(page) == []


def test_page_without_active_subscriptions(authenticated_client: FlaskClient) -> None:
    page = read_page(authenticated_client.get("/"))

    assert page.find("h1").text == "Nothing due"
    assert page.find("p", class_="none").text == "Add a subscription to see its next charge here."
    assert page.find("div", class_="sum").text == "0.00€ a month 0.00€ a year"


def test_row_shows_the_stored_icon_or_letters(client: FlaskClient, repository: Repository) -> None:
    by_name, by_field, without_copy = repository.rows[:3]
    by_name.icon = "data:image/svg+xml;base64,bmFtZQ=="
    by_field.icon = "data:image/png;base64,ZmllbGQ="
    without_copy.image_url = "https://cdn.example.com/missing.png"

    page = read_page(client.get("/?sort=name"))
    tiles = {
        row.attributes["data-subscription-id"]: row.find("span", class_="icon")
        for row in page.find("main").find_all("a", class_="row")
    }

    assert [image.attributes["src"] for image in page.find_all("img")] == [by_name.icon, by_name.icon, by_field.icon]
    assert (tiles["1"].text, tiles["1"].find("img").attributes["src"]) == ("", by_name.icon)
    # An icon from a catalog has a margin, and one from the icon field fills the tile.
    assert tiles["1"].attributes["class"] == "icon"
    assert tiles["2"].attributes["class"] == "icon full"
    assert (tiles["3"].text, tiles["3"].find_all("img")) == ("PP", [])


def test_browser_icons_are_files_that_vercel_serves(client: FlaskClient) -> None:
    page = read_page(client.get("/"))
    links = page.find_all("link", rel="icon") + page.find_all("link", rel="apple-touch-icon")

    assert len(links) == 3
    for link in links:
        assert (Path(__file__).parents[1] / "public" / link.attributes["href"].removeprefix("/")).is_file()


def test_every_subscription_shows_the_color_of_its_category(client: FlaskClient, repository: Repository) -> None:
    page = read_page(client.get("/"))
    marks = {
        row.attributes["data-subscription-id"]: row.find("i", class_="mark").attributes["data-category"]
        for row in page.find_all("a", class_="row")
    }

    assert marks == {str(row.id): row.category.value for row in repository.rows}


def _header_colors(page: Element) -> tuple[str | None, str | None, list[str]]:
    header = page.find("header").attributes
    toolbar = [meta.attributes["content"] for meta in page.find_all("meta", name="theme-color")]
    return header.get("data-logo"), header.get("style"), toolbar


def test_header_takes_the_color_of_the_most_expensive_service_of_the_day(
    client: FlaskClient, repository: Repository
) -> None:
    repository.rows[0].icon_color = "#c60711"
    cheaper = make_subscription(
        id=6, service="A", start_date=date(2023, 1, 31), cost=Decimal(1), icon_color="#1ed760", billing_date_offset=0
    )
    repository.rows.append(cheaper)

    assert _header_colors(read_page(client.get("/"))) == (
        "bright",
        "--logo: #c60711; --logo-ink: #ffffff; --logo-soft: #f7dcde; --logo-line: #d64c54",
        ["#c60711", "#c60711"],
    )


def test_header_of_a_very_dark_logo_is_near_white_in_dark_mode(client: FlaskClient, repository: Repository) -> None:
    repository.rows[0].icon_color = "#1a1d29"

    tone, style, toolbar = _header_colors(read_page(client.get("/")))

    assert (tone, toolbar) == ("dark", ["#1a1d29", "#f2f2f2"])
    assert style is not None
    assert style.startswith("--logo: #1a1d29; ")


@pytest.mark.parametrize("path", ["/", "/logout"])
def test_header_without_an_icon_keeps_the_default_colors(client: FlaskClient, path: str) -> None:
    response = client.get(path) if path == "/" else client.post(path, follow_redirects=True)

    assert _header_colors(read_page(response)) == (None, None, ["#000000", "#f2f2f2"])


def test_amounts_are_exact_until_they_are_shown(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.rows.extend(
        make_subscription(id=index, service=f"Annual {index}", billing_period=BillingPeriod.YEAR, cost=Decimal("19.99"))
        for index in range(1, 7)
    )
    # This individual amount is exactly on a half-cent boundary too.
    repository.rows.append(
        make_subscription(
            id=7,
            service="Half cent",
            category=Category.PROFESSIONAL,
            billing_period=BillingPeriod.YEAR,
            cost=Decimal("0.06"),
        )
    )

    page = read_page(authenticated_client.get("/?sort=cost"))

    # Six rounded amounts of 1.67€ would add up to 10.02€.
    assert [item.text for item in page.find("ul", class_="shares").find_all("li")] == [
        "Entertainment 100% 10.00€",
        "Professional 0% 0.01€",
    ]
    assert page.find("div", class_="sum").text == "10.00€ a month 120.00€ a year"
    half_cent = next(line for line in _list(page) if "Half cent" in line)
    assert "0.06€ yearly" in half_cent
    assert half_cent.endswith("| 0.01€")
