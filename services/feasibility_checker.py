"""Trip feasibility classification and budget difference calculation."""

from decimal import Decimal

from models.trip import EXACTLY_WITHIN_BUDGET, OVER_BUDGET, WITHIN_BUDGET
from utils.money import ZERO, money_to_string, quantize_money, to_decimal
from utils.validators import validate_integer


class TripFeasibilityChecker:
    @staticmethod
    def classify(total: Decimal, budget: Decimal, travellers: int) -> dict:
        total_value = quantize_money(total)
        budget_value = quantize_money(budget)
        traveller_count = validate_integer(travellers, "travellers", min_value=1)
        if total_value < budget_value:
            status = WITHIN_BUDGET
        elif total_value == budget_value:
            status = EXACTLY_WITHIN_BUDGET
        else:
            status = OVER_BUDGET
        remaining = quantize_money(max(budget_value - total_value, ZERO))
        shortage = quantize_money(max(total_value - budget_value, ZERO))
        return {
            "status": status,
            "cost_per_person": money_to_string(quantize_money(total_value / traveller_count)),
            "remaining_budget": money_to_string(remaining),
            "shortage": money_to_string(shortage),
        }

    @staticmethod
    def is_feasible(total: Decimal, budget: Decimal) -> bool:
        return quantize_money(total) <= quantize_money(budget)

    @staticmethod
    def parse_decimal(value: object, field: str) -> Decimal:
        return to_decimal(value, field)
