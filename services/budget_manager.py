"""MonthlyBudgetManager: budget, category, and expense operations."""

from dataclasses import replace

from models.budget import Budget, Category
from models.expense import Expense
from utils.calculations import generate_id
from utils.errors import ConflictError, NotFoundError, ValidationError
from utils.money import to_decimal
from utils.time import utc_now_iso
from utils.validators import (
    validate_bool,
    validate_category_name,
    validate_choice,
    validate_month,
    validate_positive_money,
)


class MonthlyBudgetManager:
    def __init__(self, settings: dict, budget_repository):
        self.settings = settings
        self.repository = budget_repository
        self.budget_types = tuple(settings.get("budget_types", {}).keys())
        if not self.budget_types:
            raise ValidationError("No budget types are configured.")

    def list_budgets(self) -> list[Budget]:
        return self.repository.list()

    def get_budget(self, budget_id: str) -> Budget:
        budget = self.repository.get(budget_id)
        if budget is None:
            raise NotFoundError(f"Budget not found: {budget_id}")
        return budget

    def create_budget(self, raw: dict) -> Budget:
        if not isinstance(raw, dict):
            raise ValidationError("Budget payload must be an object.", {"field": "budget"})
        if "status" in raw:
            raise ValidationError(
                "Budget status is managed by the confirm step; omit 'status'.",
                {"field": "status"},
            )
        month = validate_month(raw.get("month"))
        if self.repository.get_by_month(month) is not None:
            raise ConflictError(f"A budget for {month} already exists.")
        budget_type = validate_choice(raw.get("type"), self.budget_types, "type")
        now = utc_now_iso()
        raw_categories = raw.get("categories")
        if raw_categories is None:
            raw_categories = [
                {"name": item["name"], "treat_as_savings": item["treat_as_savings"]}
                for item in self.settings["budget_types"][budget_type]
            ]
        if not isinstance(raw_categories, list):
            raise ValidationError("categories must be a list.", {"field": "categories"})
        categories = [self._category_from_input(item) for item in raw_categories]
        budget = Budget(
            id=generate_id("budget"),
            month=month,
            type=budget_type,
            available_amount=validate_positive_money(
                raw.get("available_amount"), "available_amount"
            ),
            status="draft",
            categories=categories,
            expenses=[],
            created_at=now,
            updated_at=now,
        )
        budget = self._validated(budget)
        self.repository.add(budget)
        return budget

    def update_budget(self, budget_id: str, raw: dict) -> Budget:
        current = self.get_budget(budget_id)
        if not isinstance(raw, dict):
            raise ValidationError("Budget payload must be an object.", {"field": "budget"})
        if "status" in raw:
            raise ValidationError(
                "Budget status is managed by the confirm step; omit 'status'.",
                {"field": "status"},
            )
        month = validate_month(raw.get("month", current.month))
        budget_type = validate_choice(raw.get("type", current.type), self.budget_types, "type")
        raw_categories = raw.get("categories", [item.to_dict() for item in current.categories])
        raw_expenses = raw.get("expenses", [item.to_dict() for item in current.expenses])
        if not isinstance(raw_categories, list) or not isinstance(raw_expenses, list):
            raise ValidationError("categories and expenses must be lists.")
        updated = Budget(
            id=current.id,
            month=month,
            type=budget_type,
            available_amount=validate_positive_money(
                raw.get("available_amount", current.available_amount), "available_amount"
            ),
            status=validate_choice(
                raw.get("status", current.status), ("draft", "confirmed"), "status"
            ),
            categories=[self._category_from_input(item) for item in raw_categories],
            expenses=[self._expense_from_input(item) for item in raw_expenses],
            created_at=current.created_at,
            updated_at=utc_now_iso(),
        )
        updated = self._validated(updated)
        self.repository.update(updated)
        return updated

    def confirm_budget(self, budget_id: str) -> Budget:
        budget = self.get_budget(budget_id)
        budget.status = "confirmed"
        budget.updated_at = utc_now_iso()
        self.repository.update(self._validated(budget))
        return budget

    def delete_budget(self, budget_id: str) -> None:
        self.get_budget(budget_id)
        self.repository.delete(budget_id)

    def add_category(self, budget_id: str, raw: dict) -> Category:
        budget = self.get_budget(budget_id)
        category = self._category_from_input(raw)
        budget.add_category(category)
        self._save_validated(budget)
        return category

    def update_category(self, budget_id: str, category_id: str, raw: dict) -> Category:
        budget = self.get_budget(budget_id)
        current = self._find_category(budget, category_id)
        updated = self._category_from_input(
            {
                "id": current.id,
                "name": raw.get("name", current.name),
                "planned_amount": raw.get("planned_amount", current.planned_amount),
                "treat_as_savings": raw.get("treat_as_savings", current.treat_as_savings),
                "active": raw.get("active", current.active),
            }
        )
        budget.categories = [
            updated if item.id == category_id else item for item in budget.categories
        ]
        self._save_validated(budget)
        return updated

    def delete_category(
        self,
        budget_id: str,
        category_id: str,
        *,
        reassign_to: str | None = None,
        archive: bool = False,
    ) -> None:
        budget = self.get_budget(budget_id)
        category = self._find_category(budget, category_id)
        expenses = [expense for expense in budget.expenses if expense.category_id == category_id]
        if archive:
            category.active = False
            self._save_validated(budget)
            return
        if expenses and not reassign_to:
            raise ConflictError(
                "Category still has expenses. Reassign them or archive the category.",
                {"field": "category_id", "expense_count": len(expenses)},
            )
        if reassign_to:
            target = self._find_category(budget, reassign_to)
            if target.id == category_id:
                raise ValidationError("Cannot reassign a category to itself.")
            for expense in expenses:
                expense = replace(expense, category_id=target.id)
                budget.expenses = [
                    expense if item.id == expense.id else item for item in budget.expenses
                ]
        budget.categories = [item for item in budget.categories if item.id != category_id]
        self._save_validated(budget)

    def add_expense(self, budget_id: str, raw: dict) -> Expense:
        budget = self.get_budget(budget_id)
        expense = self._expense_from_input(raw)
        budget.add_expense(expense)
        self._save_validated(budget)
        return expense

    def update_expense(self, budget_id: str, expense_id: str, raw: dict) -> Expense:
        budget = self.get_budget(budget_id)
        current = budget.get_expense(expense_id)
        if current is None:
            raise NotFoundError(f"Expense not found: {expense_id}")
        updated = self._expense_from_input(
            {
                "id": current.id,
                "category_id": raw.get("category_id", current.category_id),
                "description": raw.get("description", current.description),
                "amount": raw.get("amount", current.amount),
                "date": raw.get("date", current.date),
            }
        )
        budget.expenses = [
            updated if item.id == expense_id else item for item in budget.expenses
        ]
        self._save_validated(budget)
        return updated

    def delete_expense(self, budget_id: str, expense_id: str) -> None:
        budget = self.get_budget(budget_id)
        if budget.get_expense(expense_id) is None:
            raise NotFoundError(f"Expense not found: {expense_id}")
        budget.expenses = [item for item in budget.expenses if item.id != expense_id]
        self._save_validated(budget)

    def get_summary(self, budget_id: str) -> dict:
        return self.get_budget(budget_id).summary()

    def _save_validated(self, budget: Budget) -> None:
        budget.updated_at = utc_now_iso()
        self.repository.update(self._validated(budget))

    def _validated(self, budget: Budget) -> Budget:
        return Budget.from_dict(budget.to_dict(), self.settings)

    @staticmethod
    def _find_category(budget: Budget, category_id: str) -> Category:
        category = budget.get_category(category_id)
        if category is None:
            raise NotFoundError(f"Category not found: {category_id}")
        return category

    @staticmethod
    def _category_from_input(raw: dict) -> Category:
        if not isinstance(raw, dict):
            raise ValidationError("Category payload must be an object.", {"field": "category"})
        name, normalized = validate_category_name(raw.get("name"))
        identifier = raw.get("id") or generate_id("cat")
        return Category(
            id=identifier,
            name=name,
            normalized_name=normalized,
            planned_amount=to_decimal(
                raw.get("planned_amount", "0.00"), "planned_amount", nonnegative=True
            ),
            treat_as_savings=validate_bool(
                raw.get("treat_as_savings", False), "treat_as_savings", default=False
            ),
            active=validate_bool(raw.get("active", True), "active", default=True),
        )

    @staticmethod
    def _expense_from_input(raw: dict) -> Expense:
        if not isinstance(raw, dict):
            raise ValidationError("Expense payload must be an object.", {"field": "expense"})
        return Expense(
            id=raw.get("id") or generate_id("expense"),
            category_id=raw.get("category_id"),
            description=raw.get("description"),
            amount=to_decimal(raw.get("amount"), "amount", nonnegative=True),
            date=raw.get("date"),
        )
