"""Decimal-safe money parsing, arithmetic, serialization, and formatting."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from utils.errors import ValidationError

MONEY_QUANTUM = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(
    value: object,
    field: str = "value",
    *,
    positive: bool = False,
    nonnegative: bool = False,
    integer: bool = False,
) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{field} must be a number.", {"field": field})
    if isinstance(value, str) and not value.strip():
        raise ValidationError(f"{field} is required.", {"field": field})
    try:
        number = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError(f"{field} must be a valid number.", {"field": field}) from None
    if not number.is_finite():
        raise ValidationError(f"{field} must be a finite number.", {"field": field})
    if integer and number != number.to_integral_value():
        raise ValidationError(f"{field} must be a whole number.", {"field": field})
    if positive and number <= 0:
        raise ValidationError(f"{field} must be greater than zero.", {"field": field})
    if nonnegative and number < 0:
        raise ValidationError(f"{field} cannot be negative.", {"field": field})
    return number


def quantize_money(value: Decimal | int | str) -> Decimal:
    return to_decimal(value).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def money_to_string(value: Decimal | int | str) -> str:
    return format(quantize_money(value), "f")


def format_pkr(value: Decimal | int | str) -> str:
    return f"PKR {quantize_money(value):,.2f}"


def sum_money(values) -> Decimal:
    total = ZERO
    for value in values:
        total += quantize_money(value)
    return quantize_money(total)
