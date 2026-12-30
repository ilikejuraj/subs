from decimal import Decimal
from fractions import Fraction


def format_eur(value: Decimal | Fraction) -> str:
    amount = Fraction(value)
    # Round the exact rate half away from zero, without an intermediate decimal.
    cents, remainder = divmod(abs(amount.numerator) * 100, amount.denominator)
    cents += 2 * remainder >= amount.denominator
    sign = "-" if amount < 0 else ""
    return f"{sign}{cents // 100:,}.{cents % 100:02d}€"
