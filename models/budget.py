"""Monthly budget model with category and expense aggregation."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal

from models.expense import Expense
from utils.errors import ValidationError
from utils.money import ZERO, money_to_string, quantize_money, to_decimal
from utils.validators import (
    normalize_name,
    require_string,
    validate_bool,
    validate_choice,
    validate_month,
    validate_positive_money,
)


@dataclass
class Category:
    id: str
    name: str
    normalized_name: str
    planned_amount: Decimal
    treat_as_savings: bool = False
    active: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> "Category":
        if not isinstance(data, dict):
            raise ValidationError("Category must be an object.", {"field": "category"})
        name = require_string(data.get("name"), "category.name", max_length=100)
        stored_normalized = data.get("normalized_name")
        if stored_normalized is not None and stored_normalized != normalize_name(name):
            raise ValidationError(
                "Category normalized_name does not match its name.",
                {"field": "normalized_name"},
            )
        return cls(
            id=require_string(data.get("id"), "category.id", max_length=100),
            name=name,
            normalized_name=normalize_name(name),
            planned_amount=to_decimal(
                data.get("planned_amount", "0.00"), "planned_amount", nonnegative=True
            ),
            treat_as_savings=validate_bool(
                data.get("treat_as_savings", False), "treat_as_savings", default=False
            ),
            active=validate_bool(data.get("active", True), "active", default=True),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "normalized_name": self.normalized_name,
            "planned_amount": money_to_string(self.planned_amount),
            "treat_as_savings": self.treat_as_savings,
            "active": self.active,
        }


@dataclass
class Budget:
    id: str
    month: str
    type: str
    available_amount: Decimal
    status: str
    categories: list[Category]
    expenses: list[Expense]
    created_at: str = ""
    updated_at: str = ""
    source: str = ""
    demo_seed_id: str = ""

    @classmethod
    def from_dict(cls, data: dict, settings: dict) -> "Budget":
        if not isinstance(data, dict):
            raise ValidationError("Budget must be an object.", {"field": "budget"})
        budget_types = settings.get("budget_types", {})
        if not isinstance(budget_types, dict):
            raise ValidationError("Settings budget_types must be an object.")
        raw_categories = data.get("categories", [])
        raw_expenses = data.get("expenses", [])
        if not isinstance(raw_categories, list) or not isinstance(raw_expenses, list):
            raise ValidationError("Budget categories and expenses must be lists.")
        categories = [Category.from_dict(item) for item in raw_categories]
        expenses = [Expense.from_dict(item) for item in raw_expenses]
        cls._ensure_unique_ids(categories, expenses)
        source = data.get("source", "")
        demo_seed_id = data.get("demo_seed_id", "")
        source = "" if source in (None, "") else require_string(source, "budget.source", max_length=50)
        demo_seed_id = (
            ""
            if demo_seed_id in (None, "")
            else require_string(demo_seed_id, "budget.demo_seed_id", max_length=100)
        )
        return cls(
            id=require_string(data.get("id"), "budget.id", max_length=100),
            month=validate_month(data.get("month")),
            type=validate_choice(data.get("type"), tuple(budget_types), "budget.type"),
            available_amount=validate_positive_money(
                data.get("available_amount"), "available_amount"
            ),
            status=validate_choice(data.get("status", "draft"), ("draft", "confirmed"), "status"),
            categories=categories,
            expenses=expenses,
            created_at=require_string(data.get("created_at", ""), "created_at", max_length=100),
            updated_at=require_string(data.get("updated_at", ""), "updated_at", max_length=100),
            source=source,
            demo_seed_id=demo_seed_id,
        )

    @staticmethod
    def _ensure_unique_ids(categories: list[Category], expenses: list[Expense]) -> None:
        category_ids = [category.id for category in categories]
        category_names = [category.normalized_name for category in categories]
        expense_ids = [expense.id for expense in expenses]
        if len(category_ids) != len(set(category_ids)):
            raise ValidationError("Duplicate category IDs are not allowed.", {"field": "categories"})
        if len(category_names) != len(set(category_names)):
            raise ValidationError("Duplicate category names are not allowed.", {"field": "categories"})
        if len(expense_ids) != len(set(expense_ids)):
            raise ValidationError("Duplicate expense IDs are not allowed.", {"field": "expenses"})
        known_category_ids = set(category_ids)
        for expense in expenses:
            if expense.category_id not in known_category_ids:
                raise ValidationError(
                    "Expense refers to a missing category.",
                    {"field": "category_id", "expense_id": expense.id},
                )

    def to_dict(self) -> dict:
        data = {
            "id": self.id,
            "month": self.month,
            "type": self.type,
            "available_amount": money_to_string(self.available_amount),
            "status": self.status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "categories": [category.to_dict() for category in self.categories],
            "expenses": [expense.to_dict() for expense in self.expenses],
        }
        if self.source:
            data["source"] = self.source
        if self.demo_seed_id:
            data["demo_seed_id"] = self.demo_seed_id
        return data

    def get_category(self, category_id: str) -> Category | None:
        return next((category for category in self.categories if category.id == category_id), None)

    def get_category_by_name(self, normalized_name: str) -> Category | None:
        return next(
            (category for category in self.categories if category.normalized_name == normalized_name),
            None,
        )

    def get_expense(self, expense_id: str) -> Expense | None:
        return next((expense for expense in self.expenses if expense.id == expense_id), None)

    def add_category(self, category: Category) -> None:
        if self.get_category_by_name(category.normalized_name):
            raise ValidationError(
                "A category with this name already exists.", {"field": "name"}
            )
        if self.get_category(category.id):
            raise ValidationError("A category with this ID already exists.", {"field": "id"})
        self.categories.append(category)

    def add_expense(self, expense: Expense) -> None:
        if self.get_expense(expense.id):
            raise ValidationError("An expense with this ID already exists.", {"field": "id"})
        if not self.get_category(expense.category_id):
            raise ValidationError("Expense category does not exist.", {"field": "category_id"})
        self.expenses.append(expense)

    def summary_values(self) -> dict:
        """Return raw Decimal summary values for services and PDF generation."""
        actual_by_category_id = defaultdict(lambda: ZERO)
        for expense in self.expenses:
            actual_by_category_id[expense.category_id] += expense.amount

        planned_by_name = Counter(
            {category.normalized_name: category.planned_amount for category in self.categories}
        )
        actual_by_name = Counter()
        for expense in self.expenses:
            category = self.get_category(expense.category_id)
            if category is not None:
                actual_by_name[category.normalized_name] += expense.amount

        planned_total = quantize_money(sum(planned_by_name.values(), ZERO))
        actual_total = quantize_money(sum((expense.amount for expense in self.expenses), ZERO))
        unallocated = quantize_money(self.available_amount - planned_total)
        remaining_cash = quantize_money(self.available_amount - actual_total)
        explicit_savings = quantize_money(
            sum(
                expense.amount
                for expense in self.expenses
                if (category := self.get_category(expense.category_id)) is not None
                and category.treat_as_savings
            )
        )
        savings = quantize_money(
            min(explicit_savings + max(remaining_cash, ZERO), self.available_amount)
        )
        savings_percentage = (
            quantize_money(savings / self.available_amount * Decimal("100"))
            if self.available_amount > 0
            else ZERO
        )

        breakdown = []
        for category in self.categories:
            actual = quantize_money(actual_by_category_id[category.id])
            breakdown.append(
                {
                    "id": category.id,
                    "name": category.name,
                    "planned": quantize_money(category.planned_amount),
                    "actual": actual,
                    "difference": quantize_money(category.planned_amount - actual),
                    "overspent": actual > category.planned_amount,
                    "active": category.active,
                    "treat_as_savings": category.treat_as_savings,
                }
            )
        category_overspending = [row["name"] for row in breakdown if row["overspent"]]
        return {
            "month": self.month,
            "type": self.type,
            "available_amount": self.available_amount,
            "planned_total": planned_total,
            "actual_total": actual_total,
            "unallocated": unallocated,
            "remaining_cash": remaining_cash,
            "explicit_savings": explicit_savings,
            "savings": savings,
            "savings_percentage": savings_percentage,
            "overall_overspent": actual_total > self.available_amount,
            "over_allocated": planned_total > self.available_amount,
            "expense_count": len(self.expenses),
            "category_breakdown": breakdown,
            "category_overspending": category_overspending,
            "actual_by_category_name": dict(actual_by_name),
        }

    def summary(self) -> dict:
        """API-friendly summary with all money values serialized as strings."""
        values = self.summary_values()
        money_keys = {
            "available_amount",
            "planned_total",
            "actual_total",
            "unallocated",
            "remaining_cash",
            "explicit_savings",
            "savings",
        }
        result = {}
        for key, value in values.items():
            if key in money_keys:
                result[key] = money_to_string(value)
            elif key == "savings_percentage":
                result[key] = f"{value:.2f}"
            elif key == "category_breakdown":
                result[key] = [
                    {
                        **{
                            field: (money_to_string(item) if field in {"planned", "actual", "difference"} else item)
                            for field, item in row.items()
                        }
                    }
                    for row in value
                ]
            elif key == "actual_by_category_name":
                result[key] = {
                    name: money_to_string(amount) for name, amount in value.items()
                }
            else:
                result[key] = value
        return result
