"""Actual expense record."""

from dataclasses import dataclass
from decimal import Decimal

from utils.errors import ValidationError
from utils.money import money_to_string, to_decimal
from utils.validators import require_string, validate_date


@dataclass(frozen=True)
class Expense:
    id: str
    category_id: str
    description: str
    amount: Decimal
    date: str

    @classmethod
    def from_dict(cls, data: dict) -> "Expense":
        if not isinstance(data, dict):
            raise ValidationError("Expense must be an object.", {"field": "expense"})
        return cls(
            id=require_string(data.get("id"), "expense.id", max_length=100),
            category_id=require_string(data.get("category_id"), "category_id", max_length=100),
            description=require_string(data.get("description"), "description"),
            amount=to_decimal(data.get("amount"), "amount", nonnegative=True),
            date=validate_date(data.get("date")),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category_id": self.category_id,
            "description": self.description,
            "amount": money_to_string(self.amount),
            "date": self.date,
        }
