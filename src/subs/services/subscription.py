from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, tzinfo
from decimal import Decimal
from itertools import takewhile
from typing import TypedDict, Unpack

from dateutil.relativedelta import relativedelta
from sqlalchemy.exc import IntegrityError

from subs.extensions import db
from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.enums.payment_method import PaymentMethod
from subs.models.subscription import Subscription
from subs.repositories import subscription as subscription_repository
from subs.services import icons

_UNIQUE_SERVICE_CONSTRAINT = "subscriptions_service_key"


class SubscriptionInput(TypedDict):
    service: str
    start_date: date
    category: Category
    billing_period: BillingPeriod
    billing_interval: int
    billing_date_offset: int
    payment_method: PaymentMethod
    cost: Decimal
    image_url: str | None


@dataclass(frozen=True)
class Schedule:
    start_date: date
    period: BillingPeriod
    interval: int
    offset: int

    def next_access_date(self, as_of: date) -> date:
        return next(self._iter_access_dates(as_of))

    def access_dates(self, as_of: date, range_end: date) -> list[date]:
        return list(takewhile(lambda day: day <= range_end, self._iter_access_dates(as_of)))

    def billing_dates(self, as_of: date) -> Iterator[date]:
        return replace(self, offset=0)._iter_access_dates(as_of)

    def end_date(self, as_of: date) -> date:
        index = self._first_renewal_index(as_of + timedelta(days=1))
        return self._renewal_at(index) + timedelta(days=self.offset)

    def _iter_access_dates(self, as_of: date) -> Iterator[date]:
        shift = timedelta(days=self.offset)
        index = self._first_renewal_index(as_of - shift)
        # An initial payment on the evaluation date is already paid.
        if self.offset == 0 and self.start_date == as_of:
            index = max(index, 1)

        while True:
            yield self._renewal_at(index) + shift
            index += 1

    def _first_renewal_index(self, target_date: date) -> int:
        if target_date <= self.start_date:
            return 0

        if self.period is BillingPeriod.DAY:
            index = (target_date - self.start_date).days // self.interval
        elif self.period is BillingPeriod.WEEK:
            index = (target_date - self.start_date).days // (7 * self.interval)
        elif self.period is BillingPeriod.MONTH:
            elapsed_months = (target_date.year - self.start_date.year) * 12
            elapsed_months += target_date.month - self.start_date.month
            index = elapsed_months // self.interval
        else:
            index = (target_date.year - self.start_date.year) // self.interval

        while self._renewal_at(index) < target_date:
            index += 1

        return index

    def _renewal_at(self, index: int) -> date:
        elapsed_intervals = self.interval * index
        if self.period is BillingPeriod.DAY:
            delta = relativedelta(days=elapsed_intervals)
        elif self.period is BillingPeriod.WEEK:
            delta = relativedelta(weeks=elapsed_intervals)
        elif self.period is BillingPeriod.MONTH:
            delta = relativedelta(months=elapsed_intervals)
        else:
            delta = relativedelta(years=elapsed_intervals)

        return self.start_date + delta


class SubscriptionError(Exception):
    """Base class for expected subscription application errors."""


class SubscriptionValidationError(SubscriptionError, ValueError):
    def __init__(self, errors: dict[str, str]) -> None:
        self.errors = errors
        message = "; ".join(f"{field}: {error}" for field, error in errors.items())
        super().__init__(message)


class DuplicateSubscriptionError(SubscriptionError):
    def __init__(self, service: str) -> None:
        self.service = service
        super().__init__(f"A subscription for {service!r} already exists")


class SubscriptionNotFoundError(SubscriptionError, LookupError):
    def __init__(self, subscription_id: int) -> None:
        self.subscription_id = subscription_id
        super().__init__(f"Subscription {subscription_id} was not found")


def create_subscription(**values: Unpack[SubscriptionInput]) -> Subscription:
    _ensure_service_is_unique(values["service"])

    subscription = Subscription(**values, active=True, end_date=None)
    _look_up_icon(subscription)
    subscription_repository.add_subscription(subscription)

    _commit()
    return subscription


def update_subscription(
    *,
    subscription_id: int,
    active: bool,
    as_of: date,
    **values: Unpack[SubscriptionInput],
) -> Subscription:
    subscription = require_subscription(subscription_id)
    _ensure_service_is_unique(values["service"], subscription_id)
    needs_icon = (subscription.service, subscription.image_url) != (values["service"], values["image_url"])

    if subscription.active or active:
        end_date = None
        if not active:
            schedule = Schedule(
                start_date=values["start_date"],
                period=values["billing_period"],
                interval=values["billing_interval"],
                offset=values["billing_date_offset"],
            )
            end_date = schedule.end_date(as_of)
        for name, value in values.items():
            setattr(subscription, name, value)
        subscription.active = active
        subscription.end_date = end_date
    else:
        subscription.service = values["service"]
        subscription.image_url = values["image_url"]

    if needs_icon:
        _look_up_icon(subscription)

    _commit()
    return subscription


def delete_subscription(subscription_id: int) -> Subscription:
    subscription = require_subscription(subscription_id)
    subscription_repository.delete_subscription(subscription)

    _commit()
    return subscription


def get_schedule(subscription: Subscription) -> Schedule:
    return Schedule(
        start_date=subscription.start_date,
        period=subscription.billing_period,
        interval=subscription.billing_interval,
        offset=subscription.billing_date_offset,
    )


def local_today(timezone: tzinfo, now: datetime | None = None) -> date:
    if now is None:
        now = datetime.now(tz=timezone)
    elif now.tzinfo is None:
        raise ValueError("now must include timezone information")
    else:
        now = now.astimezone(timezone)

    return now.date()


def require_subscription(subscription_id: int) -> Subscription:
    subscription = subscription_repository.get_subscription_by_id(subscription_id)
    if subscription is None:
        raise SubscriptionNotFoundError(subscription_id)

    return subscription


def _look_up_icon(subscription: Subscription) -> None:
    """Without a new icon the page shows letters. The old one can belong to another service."""
    icon = icons.find_icon(subscription.service, subscription.image_url)
    subscription.icon = icon.data_uri if icon else None
    subscription.icon_color = icon.color if icon else None


def _ensure_service_is_unique(service: str, exclude_subscription_id: int | None = None) -> None:
    existing = subscription_repository.get_subscription_by_service(
        service,
        exclude_subscription_id,
    )
    if existing is not None:
        raise DuplicateSubscriptionError(service)


def _commit() -> None:
    try:
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        constraint_name = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint_name == _UNIQUE_SERVICE_CONSTRAINT or _UNIQUE_SERVICE_CONSTRAINT in str(error.orig):
            raise DuplicateSubscriptionError("the requested service") from error
        raise SubscriptionValidationError({"subscription": "violates a database constraint"}) from error
