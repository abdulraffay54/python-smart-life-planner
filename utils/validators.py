"""Shared validation helpers used by models, services, CLI, and API."""

import re
from datetime import date
from decimal import Decimal

from utils.errors import ValidationError
from utils.money import to_decimal

MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
WHITESPACE_PATTERN = re.compile(r"\s+")


def normalize_name(value: str) -> str:
    return WHITESPACE_PATTERN.sub(" ", value.strip()).casefold()


def require_string(value: object, field: str, *, max_length: int = 200) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field} must be text.", {"field": field})
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{field} is required.", {"field": field})
    if len(cleaned) > max_length:
        raise ValidationError(f"{field} is too long.", {"field": field})
    return cleaned


def validate_integer(
    value: object,
    field: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    number = to_decimal(value, field, integer=True)
    result = int(number)
    if min_value is not None and result < min_value:
        raise ValidationError(
            f"{field} must be at least {min_value}.", {"field": field, "min": min_value}
        )
    if max_value is not None and result > max_value:
        raise ValidationError(
            f"{field} must be at most {max_value}.", {"field": field, "max": max_value}
        )
    return result


def validate_positive_money(value: object, field: str = "amount") -> Decimal:
    return to_decimal(value, field, positive=True)


def validate_nonnegative_money(value: object, field: str = "amount") -> Decimal:
    return to_decimal(value, field, nonnegative=True)


def validate_choice(value: object, allowed, field: str) -> str:
    choice = require_string(value, field)
    if choice not in allowed:
        options = ", ".join(str(item) for item in allowed)
        raise ValidationError(
            f"{field} must be one of: {options}.", {"field": field, "allowed": list(allowed)}
        )
    return choice


def validate_month(value: object, field: str = "month") -> str:
    month = require_string(value, field, max_length=7)
    if not MONTH_PATTERN.fullmatch(month):
        raise ValidationError(f"{field} must use YYYY-MM format.", {"field": field})
    if int(month[:4]) < 1:
        raise ValidationError(f"{field} year must be at least 0001.", {"field": field})
    return month


def validate_date(value: object, field: str = "date") -> str:
    text = require_string(value, field, max_length=10)
    try:
        date.fromisoformat(text)
    except ValueError:
        raise ValidationError(f"{field} must be a valid YYYY-MM-DD date.", {"field": field}) from None
    return text


def validate_email(value: object, field: str = "email") -> str:
    email = require_string(value, field, max_length=254)
    if not EMAIL_PATTERN.fullmatch(email):
        raise ValidationError(f"{field} must be a valid email address.", {"field": field})
    return email


def validate_username(value: object, field: str = "github_username") -> str:
    username = require_string(value, field, max_length=100)
    if any(char.isspace() for char in username):
        raise ValidationError(f"{field} cannot contain spaces.", {"field": field})
    return username


def validate_category_name(value: object, field: str = "category name") -> tuple[str, str]:
    name = require_string(value, field, max_length=100)
    return name, normalize_name(name)


def validate_bool(value: object, field: str, *, default: bool | None = None) -> bool:
    if value is None and default is not None:
        return default
    if not isinstance(value, bool):
        raise ValidationError(f"{field} must be true or false.", {"field": field})
    return value
