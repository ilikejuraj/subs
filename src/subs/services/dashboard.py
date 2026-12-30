from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
from itertools import takewhile
from typing import cast

from dateutil.relativedelta import relativedelta

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.subscription import Subscription
from subs.services.subscription import get_schedule


@dataclass(frozen=True)
class NormalizedCost:
    monthly: Fraction
    yearly: Fraction


@dataclass(frozen=True)
class SubscriptionRow:
    subscription: Subscription
    # The next billing date, or the end date once cancelled.
    event_date: date
    cost: NormalizedCost


@dataclass(frozen=True)
class RowGroup:
    title: str
    rows: tuple[SubscriptionRow, ...]
    shows_month: bool = False
    total: Decimal | None = None


@dataclass(frozen=True)
class MonthlyCharges:
    month: date
    by_category: dict[Category, Decimal]
    count_by_category: dict[Category, int]


@dataclass(frozen=True)
class DashboardData:
    rows: tuple[SubscriptionRow, ...]
    monthly_spend: Fraction
    yearly_spend: Fraction
    category_spending: dict[Category, NormalizedCost]
    months: tuple[MonthlyCharges, ...]

    @property
    def active_rows(self) -> tuple[SubscriptionRow, ...]:
        return tuple(row for row in self.rows if row.subscription.active)

    @property
    def next_charge(self) -> tuple[SubscriptionRow, ...]:
        """Every subscription charged on the next billing date, the highest yearly cost first."""
        active = self.active_rows
        next_date = min((row.event_date for row in active), default=None)
        return _by_cost(row for row in active if row.event_date == next_date)


def normalize_cost(
    cost: Decimal,
    billing_period: BillingPeriod,
    billing_interval: int,
) -> NormalizedCost:
    if billing_interval < 1:
        raise ValueError("billing_interval must be at least 1")

    rate = Fraction(cost) / billing_interval
    if billing_period is BillingPeriod.DAY:
        yearly = rate * 365
    elif billing_period is BillingPeriod.WEEK:
        yearly = rate * 52
    elif billing_period is BillingPeriod.MONTH:
        yearly = rate * 12
    else:
        yearly = rate

    return _from_yearly(yearly)


def build_dashboard_data(
    subscriptions: Iterable[Subscription],
    as_of: date,
) -> DashboardData:
    rows = tuple(
        SubscriptionRow(
            subscription=subscription,
            event_date=(
                next(get_schedule(subscription).billing_dates(as_of))
                if subscription.active
                else cast(date, subscription.end_date)
            ),
            cost=normalize_cost(subscription.cost, subscription.billing_period, subscription.billing_interval),
        )
        for subscription in sorted(subscriptions, key=lambda item: item.service.casefold())
    )
    category_yearly_totals = dict.fromkeys(Category, Fraction(0))
    for row in rows:
        if row.subscription.active:
            category_yearly_totals[row.subscription.category] += row.cost.yearly
    total = _from_yearly(sum(category_yearly_totals.values(), Fraction(0)))

    return DashboardData(
        rows=rows,
        monthly_spend=total.monthly,
        yearly_spend=total.yearly,
        category_spending={
            category: _from_yearly(yearly) for category, yearly in category_yearly_totals.items() if yearly > 0
        },
        months=_next_12_months((row.subscription for row in rows if row.subscription.active), as_of),
    )


def group_by_date(data: DashboardData, as_of: date) -> list[RowGroup]:
    """Everything after the next charge, up to Sunday, up to a month end, later, and ended."""
    due = data.next_charge
    sunday = as_of + timedelta(days=6 - as_of.weekday())
    week_stays_in_month = sunday < _month_end(as_of)
    month_end = _month_end(as_of if week_stays_in_month else sunday + timedelta(days=1))

    upcoming = sorted(
        (row for row in data.rows if row.event_date >= as_of and row not in due), key=lambda row: row.event_date
    )
    ended = sorted((row for row in data.rows if row.event_date < as_of), key=lambda row: row.event_date, reverse=True)
    week = tuple(row for row in upcoming if row.event_date <= sunday)

    groups = [
        RowGroup(
            title="Later this week" if due and due[0].event_date <= sunday else "This week",
            rows=week,
            total=sum((row.subscription.cost for row in week if row.subscription.active), Decimal(0)),
        ),
        RowGroup(
            title=f"Later in {month_end:%B}" if week_stays_in_month else f"{month_end:%B}",
            rows=tuple(row for row in upcoming if sunday < row.event_date <= month_end),
        ),
        RowGroup("Later", tuple(row for row in upcoming if row.event_date > month_end), shows_month=True),
        RowGroup("Ended", tuple(ended), shows_month=True),
    ]
    return [group for group in groups if group.rows]


def group_by_cost(data: DashboardData) -> list[RowGroup]:
    return _active_then_cancelled("Cost per month", _by_cost(data.rows))


def group_by_name(data: DashboardData) -> list[RowGroup]:
    return _active_then_cancelled("Active", data.rows)


def _active_then_cancelled(title: str, rows: Sequence[SubscriptionRow]) -> list[RowGroup]:
    groups = [
        RowGroup(title, tuple(row for row in rows if row.subscription.active), shows_month=True),
        RowGroup("Cancelled", tuple(row for row in rows if not row.subscription.active), shows_month=True),
    ]
    return [group for group in groups if group.rows]


def _by_cost(rows: Iterable[SubscriptionRow]) -> tuple[SubscriptionRow, ...]:
    return tuple(sorted(rows, key=lambda row: row.cost.yearly, reverse=True))


def _next_12_months(subscriptions: Iterable[Subscription], as_of: date) -> tuple[MonthlyCharges, ...]:
    first = _month_end(as_of) + timedelta(days=1)
    months = {
        month: MonthlyCharges(month, dict.fromkeys(Category, Decimal(0)), dict.fromkeys(Category, 0))
        for month in (first + relativedelta(months=i) for i in range(12))
    }
    after = first + relativedelta(months=12)
    for subscription in subscriptions:
        # Listed from today and only then split by month, because a charge on as_of itself can count as paid.
        try:
            for day in takewhile(lambda day: day < after, get_schedule(subscription).billing_dates(as_of)):
                if day >= first:
                    month = months[day.replace(day=1)]
                    month.by_category[subscription.category] += subscription.cost
                    month.count_by_category[subscription.category] += 1
        except OverflowError, ValueError:  # past the year 9999
            continue
    return tuple(months.values())


def _month_end(day: date) -> date:
    return day + relativedelta(day=31)


def _from_yearly(yearly: Fraction) -> NormalizedCost:
    return NormalizedCost(monthly=yearly / 12, yearly=yearly)
