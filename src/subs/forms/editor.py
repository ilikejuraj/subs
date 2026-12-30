from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date
from itertools import islice
from typing import cast

from werkzeug.datastructures import MultiDict
from wtforms import Field

from subs.formatting import format_day, initials
from subs.forms.subscription import SubscriptionForm
from subs.models.enums.billing_period import BillingPeriod
from subs.models.subscription import Subscription
from subs.services.subscription import Schedule


@dataclass(frozen=True)
class EditorPreview:
    """What the editor shows for the values typed so far. A part is None while its values are not valid."""

    letters: str | None
    next_charges: str | None
    end_date: str | None


def locked_values(subscription: Subscription) -> dict[str, str]:
    """The saved values of the fields that cannot change while a subscription stays cancelled."""
    return {
        "category": subscription.category.value,
        "start_date": subscription.start_date.isoformat(),
        "billing_period": subscription.billing_period.value,
        "billing_interval": str(subscription.billing_interval),
        "billing_date_offset": str(subscription.billing_date_offset),
        "payment_method": subscription.payment_method.value,
        "cost": str(subscription.cost),
    }


def with_locked_values(formdata: MultiDict[str, str], subscription: Subscription) -> MultiDict[str, str]:
    """Fill in the locked fields of a cancelled subscription, because browsers do not submit disabled fields."""
    completed = formdata.copy()
    if not subscription.active:
        stays_cancelled = formdata.get("active") == "false"
        for name, value in locked_values(subscription).items():
            if stays_cancelled or name not in formdata:
                completed[name] = value
    return completed


def preview_editor(form: SubscriptionForm, subscription: Subscription | None, today: date) -> EditorPreview:
    schedule = None
    if _all_valid(form.start_date, form.billing_period, form.billing_interval):
        schedule = Schedule(
            start_date=cast(date, form.start_date.data),
            period=cast(BillingPeriod, form.billing_period.data),
            interval=cast(int, form.billing_interval.data),
            offset=0,
        )

    if subscription is not None and not subscription.active:
        end_date = subscription.end_date
    elif schedule and _all_valid(form.billing_date_offset):
        end_date = _end_date(replace(schedule, offset=cast(int, form.billing_date_offset.data)), today)
    else:
        end_date = None

    return EditorPreview(
        letters=initials(form.service.data or "") or None,
        next_charges=_next_charges(schedule.billing_dates(today)) if schedule else None,
        end_date=f"{end_date.day} {end_date:%B %Y}" if end_date else None,
    )


def _all_valid(*fields: Field) -> bool:
    return all(field.data is not None and not field.errors for field in fields)


def _next_charges(days: Iterator[date]) -> str | None:
    try:
        charges = list(islice(days, 3))
    except OverflowError, ValueError:  # past the year 9999
        return None
    if (charges[2] - charges[0]).days > 366:
        return ", ".join(f"{format_day(day)} {day.year}" for day in charges[:2])
    return ", ".join(format_day(day) for day in charges)


def _end_date(schedule: Schedule, today: date) -> date | None:
    try:
        return schedule.end_date(today)
    except OverflowError, ValueError:  # past the year 9999
        return None
