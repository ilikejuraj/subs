"""Builds everything the Subs page shows. Public facts go into Page, and private ones into OwnerView."""

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import groupby
from typing import Any

from flask import current_app, flash, render_template, url_for

from subs.formatting import format_day, format_eur, initials
from subs.forms.auth import LoginForm
from subs.forms.editor import EditorPreview, locked_values, preview_editor
from subs.forms.subscription import SubscriptionForm, UpdateSubscriptionForm
from subs.login import is_owner
from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.subscription import Subscription
from subs.repositories import subscription as subscription_repository
from subs.services.dashboard import (
    DashboardData,
    RowGroup,
    SubscriptionRow,
    build_dashboard_data,
    group_by_cost,
    group_by_date,
    group_by_name,
)
from subs.services.icons import LogoColors, logo_colors
from subs.services.subscription import local_today

_EVERY = {
    BillingPeriod.DAY: "daily",
    BillingPeriod.WEEK: "weekly",
    BillingPeriod.MONTH: "monthly",
    BillingPeriod.YEAR: "yearly",
}


@dataclass(frozen=True)
class PublicRow:
    id: int
    service: str
    category: str
    active: bool
    letters: str
    icon: str | None
    icon_fills_tile: bool
    schedule: str
    ending: str | None
    access_note: str | None


@dataclass(frozen=True)
class Day:
    date: date
    label: str
    font_weight: int
    rows: tuple[PublicRow, ...]


@dataclass(frozen=True)
class Group:
    title: str
    days: tuple[Day, ...]


@dataclass(frozen=True)
class NextCharge:
    countdown: str
    day: str
    colors: LogoColors | None
    rows: tuple[PublicRow, ...]


@dataclass(frozen=True)
class CategoryShare:
    name: str
    percent: int


@dataclass(frozen=True)
class MonthBar:
    name: str
    total: str
    percent_of_highest: float
    shares: dict[str, float]


@dataclass(frozen=True)
class Page:
    next_charge: NextCharge | None
    sort: str
    groups: tuple[Group, ...]
    active_count: int
    cancelled_count: int
    percents: dict[int, int]
    categories: tuple[CategoryShare, ...]
    months: tuple[MonthBar, ...]
    icons: dict[int, str]


@dataclass(frozen=True)
class Amounts:
    charge: str
    monthly: str
    payment_method: str


@dataclass(frozen=True)
class OwnerView:
    monthly_total: str
    yearly_total: str
    amounts: dict[int, Amounts]
    group_totals: dict[str, str]
    category_totals: dict[str, str]
    months: tuple[MonthBar, ...]
    calendar_feed_url: str


@dataclass(frozen=True)
class EditorView:
    form: SubscriptionForm
    preview: EditorPreview
    focus: str
    subscription_id: int | None = None
    saved_service: str = ""
    saved_as_cancelled: bool = False
    locked: bool = False
    pending_values: dict[str, str] = field(default_factory=dict)
    asks_to_delete: bool = False


def render_dashboard(
    *, sort: str | None = None, editor: EditorView | None = None, login_form: LoginForm | None = None
) -> str:
    today = local_today(current_app.config["TIMEZONE"])
    data = build_dashboard_data(subscription_repository.get_all_subscriptions(), today)
    match sort:
        case "cost":
            groups = group_by_cost(data)
        case "name":
            groups = group_by_name(data)
        case _:
            sort, groups = "date", group_by_date(data, today)

    return render_template(
        "subscriptions/dashboard.html",
        page=_page(data, sort, groups, today),
        owner=_owner_view(data, groups) if is_owner() else None,
        editor=editor,
        login_form=login_form or LoginForm(),
        login_open=login_form is not None,
    )


def notify(text: str, subscription: Subscription) -> None:
    """Show a message in the colors of a service on the next page.

    Until then it is in the session cookie. An icon does not fit there, so the page adds it if it still has one.
    """
    color = subscription.icon_color
    message: Any = {
        "text": text,
        "subscription_id": subscription.id,
        "letters": initials(subscription.service),
        "icon_fills_tile": subscription.image_url is not None,
        "colors": asdict(logo_colors(color)) if color else None,
    }
    flash(message)


def add_editor(form: SubscriptionForm) -> EditorView:
    return EditorView(
        form=form,
        preview=preview_editor(form, None, local_today(current_app.config["TIMEZONE"])),
        focus=next(iter(form.errors), None) or "title",
    )


def edit_editor(
    form: UpdateSubscriptionForm, subscription: Subscription, *, asks_to_delete: bool = False
) -> EditorView:
    locked = form.active.data is False
    locked_fields = locked_values(subscription) if locked else {}
    editable_errors = (name for name in form.errors if name not in locked_fields)
    return EditorView(
        form=form,
        preview=preview_editor(form, subscription, local_today(current_app.config["TIMEZONE"])),
        focus="keep" if asks_to_delete else next(editable_errors, None) or "title",
        subscription_id=subscription.id,
        saved_service=subscription.service,
        saved_as_cancelled=not subscription.active,
        locked=locked,
        pending_values=(
            {name: form[name].raw_data[0] for name in locked_fields if form[name].raw_data}
            if subscription.active
            else {}
        ),
        asks_to_delete=asks_to_delete,
    )


def _page(data: DashboardData, sort: str, groups: list[RowGroup], today: date) -> Page:
    return Page(
        next_charge=_next_charge(data.next_charge, today),
        sort=sort,
        groups=tuple(Group(group.title, tuple(_days(group, sort, today))) for group in groups),
        active_count=len(data.active_rows),
        cancelled_count=len(data.rows) - len(data.active_rows),
        percents={
            row.subscription.id: _whole_percent(row.cost.yearly / (data.yearly_spend or 1)) for row in data.active_rows
        },
        categories=tuple(
            CategoryShare(category.value, _whole_percent(cost.yearly / data.yearly_spend))
            for category, cost in data.category_spending.items()
        ),
        months=_month_bars([(month.month, month.count_by_category) for month in data.months], str),
        icons={row.subscription.id: row.subscription.icon for row in data.rows if row.subscription.icon},
    )


def _next_charge(rows: tuple[SubscriptionRow, ...], today: date) -> NextCharge | None:
    if not rows:
        return None
    day = rows[0].event_date
    wait = (day - today).days
    color = rows[0].subscription.icon_color
    return NextCharge(
        countdown={0: "Today", 1: "Tomorrow"}.get(wait, f"In {wait} days"),
        day=f"{day:%A} {day.day} {day:%B}",
        colors=logo_colors(color) if color else None,
        rows=tuple(_public_row(row, "date", today) for row in rows),
    )


def _days(group: RowGroup, sort: str, today: date) -> Iterable[Day]:
    if sort == "date":
        rows_by_day = [list(rows) for _, rows in groupby(group.rows, key=lambda row: row.event_date)]
    else:
        rows_by_day = [[row] for row in group.rows]
    for rows in rows_by_day:
        day = rows[0].event_date
        yield Day(
            date=day,
            label=_month_label(day, today) if group.shows_month else f"{day:%a}",
            font_weight=_font_weight((day - today).days),
            rows=tuple(_public_row(row, sort, today) for row in rows),
        )


def _month_label(day: date, today: date) -> str:
    is_obvious = abs((day - today).days) <= 330 or day.year == today.year + 1
    return f"{day:%b}" if is_obvious else f"{day:%b} {day.year}"


def _font_weight(days_away: int) -> int:
    """The nearer the date, the bolder."""
    if days_away == 0:
        return 900
    if days_away < 0:
        return 300
    return max(250, round(930 - 105 * math.log2(days_away)))


def _public_row(row: SubscriptionRow, sort: str, today: date) -> PublicRow:
    subscription = row.subscription
    if subscription.active:
        ending = None
    elif row.event_date >= today:
        ending = "ends"
    else:
        ending = None if sort == "date" else "ended"  # sorted by date, the heading says it
    access_note = None
    if subscription.active and subscription.billing_date_offset:
        access_date = row.event_date + timedelta(days=subscription.billing_date_offset)
        access_note = f"Access {'renewed' if access_date < today else 'renews'} {format_day(access_date)}"
    return PublicRow(
        id=subscription.id,
        service=subscription.service,
        category=subscription.category.value,
        active=subscription.active,
        letters=initials(subscription.service),
        icon=subscription.icon,
        icon_fills_tile=subscription.image_url is not None,
        schedule=_schedule_words(subscription),
        ending=ending,
        access_note=access_note,
    )


def _schedule_words(subscription: Subscription) -> str:
    if subscription.billing_interval == 1:
        return _EVERY[subscription.billing_period]
    return f"every {subscription.billing_interval} {subscription.billing_period.value}s"


def _owner_view(data: DashboardData, groups: list[RowGroup]) -> OwnerView:
    return OwnerView(
        monthly_total=format_eur(data.monthly_spend),
        yearly_total=format_eur(data.yearly_spend),
        amounts={
            row.subscription.id: Amounts(
                charge=format_eur(row.subscription.cost),
                monthly=format_eur(row.cost.monthly),
                payment_method=row.subscription.payment_method.value,
            )
            for row in data.rows
        },
        group_totals={group.title: format_eur(group.total) for group in groups if group.total},
        category_totals={category.value: format_eur(cost.monthly) for category, cost in data.category_spending.items()},
        months=_month_bars([(month.month, month.by_category) for month in data.months], format_eur),
        calendar_feed_url=url_for("calendar.ical", token=current_app.config["CALENDAR_FEED_TOKEN"], _external=True),
    )


def _month_bars(
    months: list[tuple[date, Mapping[Category, Decimal | int]]], show: Callable[[Decimal], str]
) -> tuple[MonthBar, ...]:
    totals = [sum(map(Decimal, by_category.values()), Decimal(0)) for _, by_category in months]
    highest = max(totals) or Decimal(1)
    return tuple(
        MonthBar(
            name=f"{month:%b}",
            total=show(total),
            percent_of_highest=float(100 * total / highest),
            shares={category.value: float(part / total) for category, part in by_category.items() if part},
        )
        for (month, by_category), total in zip(months, totals, strict=True)
    )


def _whole_percent(share: Fraction) -> int:
    return math.floor(100 * share + Fraction(1, 2))
