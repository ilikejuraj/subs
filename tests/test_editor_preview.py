from collections.abc import Callable
from datetime import date

import pytest
from conftest import Repository
from factories import make_subscription
from flask.testing import FlaskClient
from html_page import read_editor

VALUES = {
    "service": "Denník N",
    "start_date": "2026-01-31",
    "billing_interval": "1",
    "billing_period": "month",
    "billing_date_offset": "2",
}


@pytest.fixture(autouse=True)
def today(set_today: Callable[[date], None]) -> None:
    set_today(date(2026, 12, 29))


def _preview(client: FlaskClient, **overrides: str) -> dict[str, str | None]:
    response = client.get("/subscriptions/preview", query_string=VALUES | overrides)
    assert response.status_code == 200
    return response.get_json()


def test_preview_of_valid_values(authenticated_client: FlaskClient) -> None:
    assert _preview(authenticated_client) == {
        "letters": "DN",
        "next_charges": "31 Dec, 31 Jan, 28 Feb",
        "end_date": "2 January 2027",
    }


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"start_date": "2026-12-29"}, "29 Jan, 28 Feb, 29 Mar"),
        ({"start_date": "2027-02-01"}, "1 Feb, 1 Mar, 1 Apr"),
        ({"start_date": "2026-02-01", "billing_period": "year"}, "1 Feb 2027, 1 Feb 2028"),
        ({"billing_interval": "2", "billing_period": "week"}, "2 Jan, 16 Jan, 30 Jan"),
    ],
)
def test_preview_lists_the_next_charges(
    authenticated_client: FlaskClient, overrides: dict[str, str], expected: str
) -> None:
    assert _preview(authenticated_client, **overrides)["next_charges"] == expected


@pytest.mark.parametrize(
    ("overrides", "missing"),
    [
        ({"service": " "}, {"letters"}),
        ({"start_date": ""}, {"next_charges", "end_date"}),
        ({"start_date": "2026-1"}, {"next_charges", "end_date"}),
        ({"billing_interval": ""}, {"next_charges", "end_date"}),
        ({"billing_interval": "0"}, {"next_charges", "end_date"}),
        ({"billing_interval": "1.5"}, {"next_charges", "end_date"}),
        ({"billing_period": "mon"}, {"next_charges", "end_date"}),
        ({"billing_interval": "9000", "billing_period": "year"}, {"next_charges", "end_date"}),
        ({"billing_date_offset": "-"}, {"end_date"}),
        ({"billing_date_offset": "99999"}, {"end_date"}),
        ({"id": "x"}, set()),
        ({"id": "404"}, set()),
    ],
)
def test_preview_leaves_out_only_the_parts_that_are_not_valid(
    authenticated_client: FlaskClient, overrides: dict[str, str], missing: set[str]
) -> None:
    preview = _preview(authenticated_client, **overrides)

    assert {name for name, value in preview.items() if value is None} == missing


def test_preview_without_any_values(authenticated_client: FlaskClient) -> None:
    response = authenticated_client.get("/subscriptions/preview")

    assert response.status_code == 200
    assert response.get_json() == {"letters": None, "next_charges": None, "end_date": None}


def test_preview_keeps_the_end_date_of_a_cancelled_subscription(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    repository.rows += [
        make_subscription(id=1, active=False, end_date=date(2026, 12, 5)),
        make_subscription(id=2, service="Active"),
    ]

    assert _preview(authenticated_client, id="1")["end_date"] == "5 December 2026"
    assert _preview(authenticated_client, id="2")["end_date"] == "2 January 2027"


def test_editor_opens_with_the_same_preview(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.rows.append(make_subscription(service="Denník N"))

    editor = read_editor(authenticated_client.get("/subscriptions/1"))

    assert editor.attributes["data-preview"] == "/subscriptions/preview?id=1"
    assert editor.find("span", class_="icon").text == "DN"
    assert editor.find(data_next_charges="").text == "31 Dec, 31 Jan, 28 Feb"
    assert editor.find(data_end_date="").text == "2 January 2027"
