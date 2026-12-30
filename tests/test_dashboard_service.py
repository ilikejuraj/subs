from datetime import date
from decimal import Decimal
from fractions import Fraction

import pytest
from dateutil.relativedelta import relativedelta
from factories import make_subscription

from subs.models.enums.billing_period import BillingPeriod
from subs.models.enums.category import Category
from subs.models.subscription import Subscription
from subs.services.dashboard import NormalizedCost, build_dashboard_data, group_by_date, normalize_cost


@pytest.mark.parametrize(
    ("period", "interval", "cost", "expected_yearly"),
    [
        (BillingPeriod.DAY, 2, Decimal(10), Decimal(1825)),
        (BillingPeriod.WEEK, 2, Decimal(10), Decimal(260)),
        (BillingPeriod.MONTH, 3, Decimal(10), Decimal(40)),
        (BillingPeriod.YEAR, 2, Decimal(120), Decimal(60)),
    ],
)
def test_normalized_cost_for_each_period_and_interval(
    period: BillingPeriod, interval: int, cost: Decimal, expected_yearly: Decimal
) -> None:
    normalized = normalize_cost(cost, period, interval)

    assert normalized.yearly == expected_yearly
    assert normalized.monthly == Fraction(expected_yearly) / 12


def test_totals_and_categories_include_only_active_costs_without_early_rounding() -> None:
    daily = make_subscription(
        id=1,
        service="Daily",
        category=Category.ESSENTIAL,
        billing_period=BillingPeriod.DAY,
        billing_interval=3,
        cost=Decimal("0.01"),
    )
    yearly = make_subscription(
        id=2,
        service="Yearly",
        category=Category.PROFESSIONAL,
        billing_period=BillingPeriod.YEAR,
        billing_interval=2,
        cost=Decimal("120.00"),
    )
    cancelled = make_subscription(
        id=3,
        service="Cancelled",
        category=Category.PROFESSIONAL,
        active=False,
        end_date=date(2026, 7, 1),
        cost=Decimal("999.99"),
    )

    dashboard = build_dashboard_data([yearly, cancelled, daily], date(2026, 8, 30))
    daily_yearly = Fraction(73, 60)
    yearly_yearly = Fraction(60)

    assert [row.subscription.service for row in dashboard.active_rows] == ["Daily", "Yearly"]
    assert dashboard.yearly_spend == daily_yearly + yearly_yearly
    assert dashboard.monthly_spend == Fraction(3673, 720)
    assert dashboard.category_spending == {
        Category.ESSENTIAL: NormalizedCost(monthly=Fraction(73, 720), yearly=daily_yearly),
        Category.PROFESSIONAL: NormalizedCost(monthly=Fraction(5), yearly=yearly_yearly),
    }


def test_empty_dashboard_has_zero_spending() -> None:
    dashboard = build_dashboard_data([], date(2026, 8, 30))

    assert dashboard.next_charge == ()
    assert dashboard.monthly_spend == dashboard.yearly_spend == Decimal(0)
    assert not dashboard.category_spending
    assert group_by_date(dashboard, date(2026, 8, 30)) == []


def _yearly(
    id: int,
    service: str,
    day: date,
    *,
    cost: Decimal = Decimal(1),
    category: Category = Category.ENTERTAINMENT,
    billing_date_offset: int = 0,
) -> Subscription:
    """A subscription whose next charge is on the given day."""
    return make_subscription(
        id=id,
        service=service,
        start_date=day - relativedelta(years=1),
        billing_period=BillingPeriod.YEAR,
        cost=cost,
        category=category,
        billing_date_offset=billing_date_offset,
    )


def _groups(as_of: date, *subscriptions: Subscription) -> dict[str, list[str]]:
    groups = group_by_date(build_dashboard_data(subscriptions, as_of), as_of)
    return {group.title: [row.subscription.service for row in group.rows] for group in groups}


def test_next_charge_has_every_subscription_of_that_day_with_the_highest_yearly_cost_first() -> None:
    as_of = date(2026, 12, 29)
    monthly = make_subscription(id=1, service="Monthly", start_date=date(2026, 1, 31), cost=Decimal(10))
    yearly = _yearly(2, "Yearly", date(2026, 12, 31), cost=Decimal(119))
    dearest = _yearly(3, "Dearest", date(2027, 1, 1), cost=Decimal(500))
    cancelled = make_subscription(id=4, service="Cancelled", active=False, end_date=date(2026, 12, 30))

    dashboard = build_dashboard_data([dearest, yearly, monthly, cancelled], as_of)

    assert [row.subscription.service for row in dashboard.next_charge] == ["Monthly", "Yearly"]


def test_groups_when_the_week_reaches_into_a_new_year() -> None:
    assert _groups(
        date(2026, 12, 29),
        _yearly(1, "Next", date(2026, 12, 29) + relativedelta(days=1)),
        _yearly(2, "Sunday", date(2027, 1, 3)),
        _yearly(3, "Monday", date(2027, 1, 4)),
        _yearly(4, "Month end", date(2027, 1, 31)),
        _yearly(5, "February", date(2027, 2, 1)),
        make_subscription(id=6, service="Ends soon", active=False, end_date=date(2026, 12, 29)),
        make_subscription(id=7, service="Ended first", active=False, end_date=date(2026, 11, 3)),
        make_subscription(id=8, service="Ended last", active=False, end_date=date(2026, 12, 28)),
    ) == {
        "Later this week": ["Ends soon", "Sunday"],
        "January": ["Monday", "Month end"],
        "Later": ["February"],
        "Ended": ["Ended last", "Ended first"],
    }


def test_groups_when_the_week_stays_inside_the_month() -> None:
    assert _groups(
        date(2026, 9, 14),
        _yearly(1, "Next", date(2026, 9, 22)),
        _yearly(2, "Month end", date(2026, 9, 30)),
        _yearly(3, "October", date(2026, 10, 1)),
        make_subscription(id=4, service="Ends", active=False, end_date=date(2026, 9, 20)),
    ) == {"This week": ["Ends"], "Later in September": ["Month end"], "Later": ["October"]}


def test_groups_when_sunday_is_the_last_day_of_the_month() -> None:
    assert _groups(
        date(2027, 1, 31),
        _yearly(1, "Next", date(2027, 2, 1)),
        _yearly(2, "Month end", date(2027, 2, 28)),
        _yearly(3, "March", date(2027, 3, 1)),
        make_subscription(id=4, service="Ends", active=False, end_date=date(2027, 1, 31)),
    ) == {"This week": ["Ends"], "February": ["Month end"], "Later": ["March"]}


def test_groups_and_months_use_the_billing_date_and_not_the_access_date() -> None:
    as_of = date(2026, 12, 29)
    offset = _yearly(2, "Offset", date(2027, 1, 31), billing_date_offset=1, cost=Decimal(8))
    subscriptions = [_yearly(1, "Next", date(2026, 12, 30), cost=Decimal(5)), offset]

    assert _groups(as_of, *subscriptions) == {"January": ["Offset"]}
    january = build_dashboard_data(subscriptions, as_of).months[0]
    assert january.month == date(2027, 1, 1)
    assert january.by_category[Category.ENTERTAINMENT] == Decimal(8)


def test_week_total_counts_only_active_subscriptions() -> None:
    as_of = date(2026, 12, 29)
    dashboard = build_dashboard_data(
        [
            _yearly(1, "Next", date(2026, 12, 30), cost=Decimal(100)),
            _yearly(2, "Friday", date(2027, 1, 1), cost=Decimal("2.99")),
            _yearly(3, "Sunday", date(2027, 1, 3), cost=Decimal("13.99")),
            make_subscription(id=4, service="Ends", active=False, end_date=date(2027, 1, 2), cost=Decimal(50)),
        ],
        as_of,
    )

    assert group_by_date(dashboard, as_of)[0].total == Decimal("16.98")


def _month_totals(as_of: date, *subscriptions: Subscription) -> dict[str, list[str]]:
    """The cost per category of each month that has a charge."""
    months = build_dashboard_data(subscriptions, as_of).months
    assert len(months) == 12
    return {
        f"{month.month:%Y-%m}": [f"{category.value} {cost}" for category, cost in month.by_category.items() if cost]
        for month in months
        if any(month.by_category.values())
    }


def test_next_12_months_start_after_this_month_and_split_by_category() -> None:
    assert _month_totals(
        date(2026, 11, 30),
        _yearly(1, "Today", date(2026, 11, 30), cost=Decimal(1)),
        _yearly(2, "Last month", date(2026, 11, 29) + relativedelta(years=1), cost=Decimal(2)),
        _yearly(3, "First day", date(2026, 12, 1), cost=Decimal(3), category=Category.ESSENTIAL),
        make_subscription(id=4, active=False, end_date=date(2026, 12, 5), cost=Decimal(5)),
    ) == {"2026-12": ["Essential 3"], "2027-11": ["Entertainment 3"]}


def test_next_12_months_clamp_a_month_end_without_drifting() -> None:
    weekly = make_subscription(
        id=2,
        service="Weekly",
        start_date=date(2027, 1, 1),
        billing_period=BillingPeriod.WEEK,
        cost=Decimal(1),
        category=Category.PROFESSIONAL,
    )
    totals = _month_totals(date(2026, 12, 31), make_subscription(cost=Decimal(10)), weekly)

    assert list(totals) == [f"2027-{month:02}" for month in range(1, 13)]
    assert all(charges[0] == "Entertainment 10" for charges in totals.values())
    assert [charges[1] for charges in totals.values()] == [
        f"Professional {fridays}" for fridays in (5, 4, 4, 5, 4, 4, 5, 4, 4, 5, 4, 5)
    ]


def test_next_12_months_keep_a_subscription_that_starts_on_the_first_of_a_month() -> None:
    monthly = make_subscription(start_date=date(2027, 1, 1), billing_date_offset=0, cost=Decimal(4))

    assert len(_month_totals(date(2026, 12, 29), monthly)) == 12


def test_next_12_months_keep_the_charges_before_the_last_possible_date() -> None:
    subscription = make_subscription(
        start_date=date(2027, 1, 1), billing_period=BillingPeriod.YEAR, billing_interval=7973, cost=Decimal(4)
    )

    assert _month_totals(date(2026, 12, 29), subscription) == {"2027-01": ["Entertainment 4"]}
