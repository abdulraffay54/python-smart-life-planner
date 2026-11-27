"""Safe terminal input loops and display helpers."""

from decimal import Decimal

from utils.errors import ValidationError
from utils.money import format_pkr
from utils.validators import validate_integer, validate_positive_money


def prompt_text(message: str, *, allow_blank: bool = False) -> str:
    while True:
        try:
            value = input(f"{message}: ").strip()
        except (EOFError, KeyboardInterrupt):
            raise SystemExit("\nExited.") from None
        if value or allow_blank:
            return value
        print("Value is required.")


def prompt_integer(
    message: str, *, min_value: int | None = None, max_value: int | None = None
) -> int:
    while True:
        raw = prompt_text(message)
        try:
            return validate_integer(raw, "value", min_value=min_value, max_value=max_value)
        except ValidationError as error:
            print(error.message)


def prompt_money(message: str, *, positive: bool = True, allow_zero: bool = False) -> Decimal:
    while True:
        raw = prompt_text(message)
        try:
            if positive:
                return validate_positive_money(raw, "amount")
            if allow_zero:
                from utils.money import to_decimal

                return to_decimal(raw, "amount", nonnegative=True)
            raise ValidationError("Amount must be positive.")
        except ValidationError as error:
            print(error.message)


def prompt_choice(message: str, options: list[str] | tuple[str, ...]) -> str:
    options = list(options)
    if not options:
        raise ValidationError("No choices are available.")
    print(message)
    for index, option in enumerate(options, start=1):
        print(f"  {index}. {option}")
    while True:
        raw = prompt_text("Choose number or value")
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        if raw in options:
            return raw
        print("Invalid choice. Try again.")


def prompt_validated(message: str, validator):
    while True:
        raw = prompt_text(message)
        try:
            return validator(raw)
        except ValidationError as error:
            print(error.message)


def confirm(message: str, *, default: bool = False) -> bool:
    suffix = "Y/n" if default else "y/N"
    while True:
        raw = prompt_text(f"{message} [{suffix}]", allow_blank=True).casefold()
        if not raw:
            return default
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print("Enter y or n.")


def print_money(label: str, value) -> None:
    print(f"{label}: {format_pkr(value)}")


def print_rule(title: str = "") -> None:
    print("\n" + "=" * 60)
    if title:
        print(title)
        print("=" * 60)
