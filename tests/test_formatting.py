from decimal import Decimal

import pytest

from subs.formatting import format_eur, initials


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("0.005"), "0.01€"),
        (Decimal("-0.005"), "-0.01€"),
        (Decimal(0), "0.00€"),
        (Decimal("1234.565"), "1,234.57€"),
    ],
)
def test_euro_formatting_rounds_half_up_at_the_display_boundary(value: Decimal, expected: str) -> None:
    assert format_eur(value) == expected


@pytest.mark.parametrize(
    ("service", "expected"),
    [
        ("Netflix", "N"),
        ("Denník N", "DN"),
        ("iCloud+", "I"),
        ("1Password", "1"),
        ("Mestská knižnica v Bratislave", "MK"),
        ("The New York Times", "NY"),
        ("Voyo a Markíza", "VM"),
        ("The", "?"),
        ("+", "?"),
        ("", ""),
    ],
)
def test_initials_skip_short_words(service: str, expected: str) -> None:
    assert initials(service) == expected
