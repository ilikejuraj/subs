import socket
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, time, tzinfo
from typing import Any, Self
from unittest.mock import Mock

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from subs import create_app
from subs.extensions import db
from subs.models.subscription import Subscription
from subs.repositories import subscription as subscription_repository
from subs.services import calendar as calendar_service
from subs.services import icons
from subs.services import subscription as subscription_service

TEST_PASSPHRASE = "correct horse battery staple"
TEST_PASSPHRASE_HASH = generate_password_hash(TEST_PASSPHRASE, method="pbkdf2:sha256:1")


@pytest.fixture(scope="session", autouse=True)
def _contacted_hosts() -> Iterator[list[str]]:
    """Cut the tests off from the network, except for servers on this computer."""
    contacted: list[str] = []
    find_address = socket.getaddrinfo

    def find_local_address(host: str, *args: Any, **kwargs: Any) -> list[Any]:
        if host != "127.0.0.1":
            contacted.append(host)
            raise OSError("The tests have no network")
        return find_address(host, *args, **kwargs)

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(socket, "getaddrinfo", find_local_address)
        yield contacted


@pytest.fixture(autouse=True)
def _no_network(_contacted_hosts: list[str]) -> Iterator[None]:
    """The code under test expects connection errors, so a blocked request must fail the test here."""
    yield
    contacted = _contacted_hosts.copy()
    _contacted_hosts.clear()
    assert not contacted, "The test tried to reach another host"


@pytest.fixture
def app_config() -> dict[str, object]:
    return {
        "TESTING": True,
        "APP_ENV": "test",
        "DATABASE_URL": ("postgresql+psycopg://test:test@localhost/subscriptions_test"),
        "SECRET_KEY": "test-secret-key-that-is-at-least-32-characters",
        "PASSPHRASE_HASH": TEST_PASSPHRASE_HASH,
        "CALENDAR_FEED_TOKEN": "test-calendar-token-that-is-32-characters",
        "TIMEZONE": "Europe/Bratislava",
        "WTF_CSRF_ENABLED": False,
    }


@pytest.fixture
def app(app_config: dict[str, object]) -> Iterator[Flask]:
    application = create_app(app_config)
    with application.app_context():
        yield application


@dataclass
class Repository:
    rows: list[Subscription] = field(default_factory=list)
    commit: Mock = field(default_factory=Mock)
    rollback: Mock = field(default_factory=Mock)
    find_icon: Mock = field(default_factory=lambda: Mock(return_value=None))


@pytest.fixture
def repository(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Repository:
    """Replace database I/O and icon lookups while exercising the real routes, forms and services."""
    repository = Repository()

    def add(subscription: Subscription) -> None:
        subscription.id = max((row.id for row in repository.rows), default=0) + 1
        repository.rows.append(subscription)

    def find_service(service: str, exclude_subscription_id: int | None = None) -> Subscription | None:
        return next(
            (
                row
                for row in repository.rows
                if row.service.strip().lower() == service.strip().lower() and row.id != exclude_subscription_id
            ),
            None,
        )

    monkeypatch.setattr(subscription_repository, "get_all_subscriptions", lambda: list(repository.rows))
    monkeypatch.setattr(calendar_service, "get_all_subscriptions", lambda: list(repository.rows))
    monkeypatch.setattr(
        subscription_repository,
        "get_subscription_by_id",
        lambda subscription_id: next((row for row in repository.rows if row.id == subscription_id), None),
    )
    monkeypatch.setattr(subscription_repository, "get_subscription_by_service", find_service)
    monkeypatch.setattr(subscription_repository, "add_subscription", add)
    monkeypatch.setattr(subscription_repository, "delete_subscription", repository.rows.remove)
    monkeypatch.setattr(db.session, "commit", repository.commit)
    monkeypatch.setattr(db.session, "rollback", repository.rollback)
    monkeypatch.setattr(icons, "find_icon", repository.find_icon)
    return repository


@pytest.fixture
def authenticated_client(app: Flask, repository: Repository) -> FlaskClient:
    client = app.test_client()
    assert client.post("/login", data={"passphrase": TEST_PASSPHRASE}).status_code == 302
    return client


@pytest.fixture
def set_today(monkeypatch: pytest.MonkeyPatch) -> Callable[[date], None]:
    def set_clock(day: date) -> None:
        class Clock(datetime):
            @classmethod
            def now(cls, tz: tzinfo | None = None) -> Self:
                return cls.combine(day, time(12), tz)

        monkeypatch.setattr(subscription_service, "datetime", Clock)

    return set_clock
