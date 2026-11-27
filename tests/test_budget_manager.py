"""Monthly Budget Manager CRUD, aggregation, savings, and overspending tests."""

import pytest

from utils.errors import ConflictError, NotFoundError, ValidationError


@pytest.mark.parametrize("amount", ["0", "-1", "abc", None])
def test_invalid_available_amounts_are_rejected(planner, amount):
    with pytest.raises(ValidationError):
        planner.create_budget({"month": "2026-12", "type": "Home & Kitchen", "available_amount": amount})


def test_created_budget_has_all_builtin_categories(saved_budget):
    assert len(saved_budget["categories"]) == 11
    names = {category["normalized_name"] for category in saved_budget["categories"]}
    assert {"grocery", "rent", "emergency savings", "other expenses"} <= names


def test_personal_finance_categories_are_available(planner):
    budget = planner.create_budget(
        {"month": "2026-12", "type": "Personal Finance", "available_amount": "100000.00"}
    )
    names = {category["name"] for category in budget["categories"]}
    assert {"Fitness and gym", "Food and restaurants", "Investments and savings"} <= names


def test_duplicate_month_is_rejected(planner, saved_budget):
    with pytest.raises(ConflictError):
        planner.create_budget({"month": "2026-11", "type": "Personal Finance", "available_amount": "100.00"})


def test_custom_category_and_case_insensitive_duplicate(planner, saved_budget):
    budget_id = saved_budget["id"]
    planner.add_category(budget_id, {"name": "Pet care", "planned_amount": "1000.00"})
    with pytest.raises(ValidationError):
        planner.add_category(budget_id, {"name": "  PET   CARE ", "planned_amount": "500.00"})


def test_negative_planned_amount_is_rejected(planner, saved_budget):
    with pytest.raises(ValidationError):
        planner.add_category(saved_budget["id"], {"name": "Invalid", "planned_amount": "-1"})


def test_planned_total_above_budget_is_flagged(planner, saved_budget):
    budget_id = saved_budget["id"]
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    planner.update_category(budget_id, grocery["id"], {"planned_amount": "200000.00"})
    summary = planner.budget_summary(budget_id)
    assert summary["over_allocated"] is True
    assert summary["unallocated"] == "-80000.00"


def test_expense_crud_and_aggregation(planner, saved_budget):
    budget_id = saved_budget["id"]
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    planner.add_category(budget_id, {"name": "Pet care", "planned_amount": "5000.00"})
    expense = planner.add_expense(
        budget_id,
        {
            "category_id": grocery["id"],
            "description": "Weekly shopping",
            "amount": "12000.00",
            "date": "2026-11-03",
        },
    )
    updated = planner.update_expense(
        budget_id, expense["id"], {"description": "Monthly shopping", "amount": "15000.00"}
    )
    assert updated["amount"] == "15000.00"
    summary = planner.budget_summary(budget_id)
    assert summary["actual_total"] == "15000.00"
    assert summary["remaining_cash"] == "105000.00"
    planner.delete_expense(budget_id, expense["id"])
    assert planner.get_budget(budget_id)["summary"]["actual_total"] == "0.00"


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_nonexistent_expense_operations_raise_not_found(planner, saved_budget, operation):
    budget_id = saved_budget["id"]
    with pytest.raises(NotFoundError):
        if operation == "update":
            planner.update_expense(budget_id, "missing", {"amount": "10.00"})
        else:
            planner.delete_expense(budget_id, "missing")


def test_savings_transfers_and_positive_remaining_cash(planner, saved_budget):
    budget_id = saved_budget["id"]
    savings = next(item for item in saved_budget["categories"] if item["name"] == "Emergency savings")
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    planner.add_expense(
        budget_id,
        {"category_id": savings["id"], "description": "Transfer", "amount": "10000.00", "date": "2026-11-05"},
    )
    planner.add_expense(
        budget_id,
        {"category_id": grocery["id"], "description": "Shopping", "amount": "20000.00", "date": "2026-11-06"},
    )
    summary = planner.budget_summary(budget_id)
    assert summary["actual_total"] == "30000.00"
    assert summary["remaining_cash"] == "90000.00"
    assert summary["explicit_savings"] == "10000.00"
    assert summary["savings"] == "100000.00"
    assert summary["savings_percentage"] == "83.33"


def test_zero_savings_and_all_funds_allocated(planner):
    budget = planner.create_budget(
        {
            "month": "2026-12",
            "type": "Home & Kitchen",
            "available_amount": "1000.00",
            "categories": [{"name": "Rent", "planned_amount": "1000.00"}],
        }
    )
    category = budget["categories"][0]["id"]
    planner.add_expense(
        budget["id"],
        {"category_id": category, "description": "Rent", "amount": "1000.00", "date": "2026-12-01"},
    )
    summary = planner.budget_summary(budget["id"])
    assert summary["unallocated"] == "0.00"
    assert summary["remaining_cash"] == "0.00"
    assert summary["savings"] == "0.00"
    assert summary["savings_percentage"] == "0.00"


def test_category_and_overall_overspending(planner, saved_budget):
    budget_id = saved_budget["id"]
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    planner.update_category(budget_id, grocery["id"], {"planned_amount": "1000.00"})
    planner.add_expense(
        budget_id,
        {"category_id": grocery["id"], "description": "Large shop", "amount": "2000.00", "date": "2026-11-03"},
    )
    summary = planner.budget_summary(budget_id)
    assert "Grocery" in summary["category_overspending"]
    assert summary["overall_overspent"] is False


def test_category_deletion_policy_reassign_and_archive(planner, saved_budget):
    budget_id = saved_budget["id"]
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    other = next(item for item in saved_budget["categories"] if item["name"] == "Other expenses")
    planner.add_expense(
        budget_id,
        {"category_id": grocery["id"], "description": "Food", "amount": "500.00", "date": "2026-11-03"},
    )
    with pytest.raises(ConflictError):
        planner.delete_category(budget_id, grocery["id"], None, False)
    planner.delete_category(budget_id, grocery["id"], other["id"], False)
    budget = planner.get_budget(budget_id)
    assert budget["expenses"][0]["category_id"] == other["id"]
    planner.delete_category(budget_id, other["id"], None, True)
    assert any(item["name"] == "Other expenses" and not item["active"] for item in planner.get_budget(budget_id)["categories"])


def test_duplicate_expense_ids_are_rejected(planner, saved_budget):
    budget_id = saved_budget["id"]
    grocery = next(item for item in saved_budget["categories"] if item["name"] == "Grocery")
    payload = {"id": "duplicate-id", "category_id": grocery["id"], "description": "One", "amount": "10.00", "date": "2026-11-03"}
    planner.add_expense(budget_id, payload)
    with pytest.raises(ValidationError):
        planner.add_expense(budget_id, payload)


def test_budget_status_cannot_be_set_directly(planner):
    with pytest.raises(ValidationError):
        planner.create_budget(
            {
                "month": "2026-12",
                "type": "Home & Kitchen",
                "available_amount": "1000.00",
                "status": "confirmed",
            }
        )

    budget = planner.create_budget(
        {"month": "2026-12", "type": "Home & Kitchen", "available_amount": "1000.00"}
    )
    assert budget["status"] == "draft"
    with pytest.raises(ValidationError):
        planner.update_budget(budget["id"], {"status": "confirmed"})
    with pytest.raises(ConflictError):
        planner.generate_budget_report(budget["id"])
    planner.confirm_budget(budget["id"])
    assert planner.get_budget(budget["id"])["status"] == "confirmed"


def test_savings_percentage_never_exceeds_available_amount(planner):
    budget = planner.create_budget(
        {"month": "2026-12", "type": "Home & Kitchen", "available_amount": "1000.00"}
    )
    savings = next(item for item in budget["categories"] if item["name"] == "Emergency savings")
    planner.add_expense(
        budget["id"],
        {
            "category_id": savings["id"],
            "description": "Overstated transfer",
            "amount": "1200.00",
            "date": "2026-12-02",
        },
    )
    summary = planner.budget_summary(budget["id"])
    assert summary["savings"] == "1000.00"
    assert summary["savings_percentage"] == "100.00"
    assert summary["overall_overspent"] is True
    assert summary["remaining_cash"] == "-200.00"
