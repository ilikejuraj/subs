from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from conftest import Repository
from factories import make_subscription
from flask.testing import FlaskClient
from html_page import read_editor

from subs.services.icons import Icon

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


ICON = Icon(data_uri="data:image/png;base64,aWNvbg==", color="#c60711")
COLORS = {
    "background": "#c60711",
    "tone": "bright",
    "style": "--logo: #c60711; --logo-ink: #ffffff; --logo-soft: #f7dcde; --logo-line: #d64c54",
}


LOOK_UP = {"Look-Up-Icon": "1"}


def _preview(client: FlaskClient, headers: dict[str, str] | None = None, /, **overrides: str) -> dict[str, Any]:
    response = client.get("/subscriptions/preview", query_string=VALUES | overrides, headers=headers)
    assert response.status_code == 200
    return response.get_json()


def test_preview_of_valid_values(authenticated_client: FlaskClient) -> None:
    assert _preview(authenticated_client) == {
        "letters": "DN",
        "next_charges": "31 Dec, 31 Jan, 28 Feb",
        "end_date": "2 January 2027",
        "icon": None,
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

    assert {name for name in ("letters", "next_charges", "end_date") if preview[name] is None} == missing


def test_preview_without_any_values(authenticated_client: FlaskClient) -> None:
    response = authenticated_client.get("/subscriptions/preview")

    assert response.status_code == 200
    assert response.get_json() == {
        "letters": None,
        "next_charges": None,
        "end_date": None,
        "icon": _icon("Type a name to look for an icon."),
    }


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


def _icon(note: str, *, found: bool = False, fills_tile: bool = False) -> dict[str, Any]:
    if found:
        return {"note": note, "image": ICON.data_uri, "fills_tile": fills_tile, "colors": COLORS}
    return {"note": note, "image": None, "fills_tile": False, "colors": None}


@pytest.mark.parametrize(
    ("icon_field", "found_note", "missing_note"),
    [
        ("", "Icon found for Denník N.", "No icon found for this name, so it shows letters."),
        ("dennikn.sk", "Using the icon from dennikn.sk.", "That icon did not load, so letters are used."),
        ("https://dennikn.sk/", "Using the icon from dennikn.sk.", "That icon did not load, so letters are used."),
        ("https://a.sk/n.png", "Using your image link.", "That icon did not load, so letters are used."),
    ],
    ids=["name", "website", "address of a website", "image link"],
)
def test_preview_looks_up_the_icon_only_when_asked(
    authenticated_client: FlaskClient, repository: Repository, icon_field: str, found_note: str, missing_note: str
) -> None:
    repository.find_icon.return_value = ICON
    repository.rows.append(make_subscription())

    assert _preview(authenticated_client, id="1", image_url=icon_field)["icon"] is None
    # Another website can send a parameter, but no header.
    assert _preview(authenticated_client, id="1", image_url=icon_field, look_up_icon="1")["icon"] is None
    repository.find_icon.assert_not_called()

    found = _preview(authenticated_client, LOOK_UP, id="1", image_url=icon_field)
    repository.find_icon.assert_called_once_with("Denník N", icon_field or None)
    assert found["icon"] == _icon(found_note, found=True, fills_tile=icon_field != "")

    repository.find_icon.return_value = None
    missing = _preview(authenticated_client, LOOK_UP, id="1", image_url=icon_field)
    assert missing["icon"] == _icon(missing_note)


@pytest.mark.parametrize("headers", [{}, LOOK_UP], ids=["at once", "asked to look"])
def test_preview_knows_without_a_lookup(
    authenticated_client: FlaskClient, repository: Repository, headers: dict[str, str]
) -> None:
    repository.rows += [
        make_subscription(id=1, service="Saved", image_url=None, icon=ICON.data_uri, icon_color=ICON.color),
        make_subscription(id=2, service="Letters", image_url=None),
    ]

    def note(**values: str) -> dict[str, Any]:
        return _preview(authenticated_client, headers, **values)["icon"]

    assert note(id="1", service=" Saved ") == _icon("Icon found for Saved.", found=True)
    assert note(id="2", service="Letters") == _icon("No icon found for this name, so it shows letters.")
    assert note(service=" ", image_url=" ") == _icon("Type a name to look for an icon.")
    assert note(image_url="voyo") == _icon("Enter an image link or a website.")
    repository.find_icon.assert_not_called()


def test_editor_shows_the_stored_icon_and_its_colors(authenticated_client: FlaskClient, repository: Repository) -> None:
    repository.rows.append(make_subscription(icon=ICON.data_uri, icon_color=ICON.color))

    editor = read_editor(authenticated_client.get("/subscriptions/1"))

    assert (editor.attributes["data-logo"], editor.attributes["style"]) == (COLORS["tone"], COLORS["style"])
    assert editor.find("img").attributes["src"] == ICON.data_uri
    assert editor.find(data_icon_note="").text == "Using your image link."
    assert "data-icon-unknown" not in editor.attributes


def test_editor_does_not_show_an_icon_that_does_not_belong_to_the_typed_values(
    authenticated_client: FlaskClient, repository: Repository
) -> None:
    repository.rows.append(make_subscription(icon=ICON.data_uri, icon_color=ICON.color))

    response = authenticated_client.post("/subscriptions/1", data={"service": "Nebula", "active": "true"})

    assert response.status_code == 422
    editor = read_editor(response)
    assert editor.find("span", class_="icon").text == "N"
    assert editor.find_all("img") == []
    assert "data-logo" not in editor.attributes
    # The script looks for it, and without JavaScript saving does.
    assert "data-icon-unknown" in editor.attributes
    assert editor.find(data_icon_note="").text == "Subs looks for an icon when you save."
    repository.find_icon.assert_not_called()


def test_invalid_icon_field_is_explained_beside_the_icon(authenticated_client: FlaskClient) -> None:
    editor = read_editor(authenticated_client.post("/subscriptions/add", data={"image_url": "voyo"}))

    assert editor.find(data_icon_note="").text == "Enter an image link or a website."
    assert "data-icon-unknown" not in editor.attributes
