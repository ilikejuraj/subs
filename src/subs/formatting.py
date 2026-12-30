import re
from datetime import date
from decimal import Decimal
from fractions import Fraction

_UNCOUNTED_WORDS = {"v", "a", "the", "of"}


def format_eur(value: Decimal | Fraction) -> str:
    amount = Fraction(value)
    # Round the exact rate half away from zero, without an intermediate decimal.
    cents, remainder = divmod(abs(amount.numerator) * 100, amount.denominator)
    cents += 2 * remainder >= amount.denominator
    sign = "-" if amount < 0 else ""
    return f"{sign}{cents // 100:,}.{cents % 100:02d}€"


def format_day(day: date) -> str:
    return f"{day.day} {day:%b}"


def initials(service: str) -> str:
    """The letters that stand in for a missing icon."""
    words = [word for word in re.findall(r"[^\W_]+", service) if word.casefold() not in _UNCOUNTED_WORDS]
    if service and not words:
        return "?"
    return "".join(word[0] for word in words[:2]).upper()
