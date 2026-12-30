from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from subs.models.enums.billing_period import BillingPeriod
from subs.services.subscription import (
    get_access_renewals,
    get_end_date,
    get_next_access_date,
    local_today,
)


@pytest.mark.parametrize(
    ("period", "interval", "expected"),
    [
        (BillingPeriod.DAY, 3, [date(2026, 1, 1), date(2026, 1, 4), date(2026, 1, 7)]),
        (BillingPeriod.WEEK, 2, [date(2026, 1, 1), date(2026, 1, 15), date(2026, 1, 29)]),
        (BillingPeriod.MONTH, 2, [date(2026, 1, 31), date(2026, 3, 31), date(2026, 5, 31)]),
        (BillingPeriod.YEAR, 2, [date(2024, 2, 29), date(2026, 2, 28), date(2028, 2, 29)]),
    ],
)
def test_billing_periods_and_intervals(period: BillingPeriod, interval: int, expected: list[date]) -> None:
    day_before = expected[0] - timedelta(days=1)
    assert get_access_renewals(expected[0], period, interval, 0, day_before, expected[-1]) == expected


def test_month_end_anchor_clamps_without_drifting() -> None:
    anchor_day = 31
    renewals = get_access_renewals(
        date(2026, 1, anchor_day), BillingPeriod.MONTH, 1, 0, date(2026, 1, 1), date(2026, 4, 30)
    )

    assert renewals == [
        date(2026, 1, anchor_day),
        date(2026, 2, 28),
        date(2026, 3, anchor_day),
        date(2026, 4, min(anchor_day, 30)),
    ]


def test_leap_day_anchor_returns_to_leap_day() -> None:
    assert get_access_renewals(date(2024, 2, 29), BillingPeriod.YEAR, 1, 0, date(2024, 1, 1), date(2028, 12, 31)) == [
        date(2024, 2, 29),
        date(2025, 2, 28),
        date(2026, 2, 28),
        date(2027, 2, 28),
        date(2028, 2, 29),
    ]


@pytest.mark.parametrize(
    ("offset", "as_of", "expected"),
    [
        (0, date(2026, 9, 15), date(2026, 10, 15)),
        (5, date(2026, 9, 15), date(2026, 9, 20)),
        (-5, date(2026, 9, 10), date(2026, 9, 10)),
    ],
)
def test_initial_payment_and_shifted_access_selection(offset: int, as_of: date, expected: date) -> None:
    assert get_next_access_date(date(2026, 9, 15), BillingPeriod.MONTH, 1, offset, as_of) == expected


@pytest.mark.parametrize(
    ("offset", "expiration"),
    [(-5, date(2026, 3, 26)), (5, date(2026, 4, 5))],
)
def test_cancellation_skips_today_charge_and_applies_signed_access_offset(offset: int, expiration: date) -> None:
    assert get_end_date(date(2026, 1, 31), BillingPeriod.MONTH, 1, offset, date(2026, 2, 28)) == expiration


def test_cancellation_before_start_keeps_first_future_charge() -> None:
    assert get_end_date(date(2026, 9, 10), BillingPeriod.MONTH, 1, 0, date(2026, 9, 9)) == date(2026, 9, 10)


def test_range_and_as_of_boundaries_are_inclusive() -> None:
    assert get_access_renewals(date(2026, 1, 1), BillingPeriod.MONTH, 1, 0, date(2026, 2, 1), date(2026, 4, 1)) == [
        date(2026, 2, 1),
        date(2026, 3, 1),
        date(2026, 4, 1),
    ]


def test_later_evaluation_date_only_drops_earlier_events() -> None:
    offset = 5
    as_of = date(2026, 9, 15)
    start = date(2026, 9, 15)
    end = date(2026, 12, 31)
    events = get_access_renewals(start, BillingPeriod.MONTH, 1, offset, as_of, end)

    assert events[0] == get_next_access_date(start, BillingPeriod.MONTH, 1, offset, as_of)
    later = date(2026, 11, 1)
    assert get_access_renewals(start, BillingPeriod.MONTH, 1, offset, later, end) == [
        event for event in events if event >= later
    ]


def test_access_window_without_events() -> None:
    as_of = date(2026, 9, 16)
    range_end = date(2026, 10, 14)
    assert get_access_renewals(date(2026, 9, 15), BillingPeriod.MONTH, 1, 0, as_of, range_end) == []


def test_local_today_respects_timezone_boundary() -> None:
    now = datetime(2026, 8, 25, 22, 30, tzinfo=UTC)

    assert local_today(ZoneInfo("Europe/Bratislava"), now) == date(2026, 8, 26)
    assert local_today(ZoneInfo("America/New_York"), now) == date(2026, 8, 25)
