from sqlalchemy import select

from subs.models.subscription import Subscription


def test_selecting_subscriptions_does_not_read_the_link() -> None:
    statement = str(select(Subscription))

    assert "subscriptions.image_url" in statement
    assert "subscriptions.url" not in statement
