"""Dynamic over-budget alternative generation and deterministic ranking."""

from decimal import Decimal

from models.destination import Destination
from models.trip import OVER_BUDGET, TripInputs
from utils.calculations import RankingKey
from utils.errors import ValidationError
from utils.money import money_to_string, to_decimal


class TripOptimizer:
    def __init__(self, trip_planner):
        self.planner = trip_planner

    def optimize(self, raw_inputs: dict) -> dict:
        current = self.planner.build_estimate(raw_inputs)
        base = TripInputs.from_dict(current["inputs"], self.planner.settings)
        if current["feasibility"]["status"] != OVER_BUDGET:
            return {
                "over_budget": False,
                "current": current,
                "alternatives": [],
                "messages": ["The current plan is already within budget."],
            }

        budget = base.budget
        total = to_decimal(current["costs"]["total"], "total")
        shortage = max(total - budget, Decimal("0.00"))
        candidates = self._generate_candidates(base)
        evaluated = []
        seen = set()
        for index, candidate in enumerate(candidates, start=1):
            key = tuple(sorted(candidate.items()))
            if key in seen:
                continue
            seen.add(key)
            evaluated.append(self._evaluate(candidate, base, index))

        feasible = [item for item in evaluated if item["feasible"]]
        feasible.sort(key=lambda item: self._rank_key(item, base))
        infeasible = [item for item in evaluated if not item["feasible"]]
        candidate_totals = [
            to_decimal(item["costs"]["total"], "total") for item in feasible
        ]
        minimum_candidate_total = min(candidate_totals) if candidate_totals else None

        messages = []
        if feasible:
            messages.append(
                f"{len(feasible)} feasible alternative(s) were recalculated with the emergency allowance included."
            )
        else:
            messages.append(
                "No destination, preference, duration, or traveller combination fits the current budget."
            )
            messages.append("The only calculated path is to increase the available budget.")

        return {
            "over_budget": True,
            "current": current,
            "budget_increase": {
                "minimum_budget_required": money_to_string(total),
                "additional_budget_needed": money_to_string(shortage),
                "lowest_viable_candidate_minimum": (
                    money_to_string(minimum_candidate_total)
                    if minimum_candidate_total is not None
                    else None
                ),
            },
            "maximum_feasible_travellers": self._maximum_traveller_reduction(feasible, base),
            "alternatives": feasible,
            "infeasible_attempts": len(infeasible),
            "messages": messages,
        }

    def _generate_candidates(self, base: TripInputs) -> list[dict]:
        candidates: list[dict] = []

        def add(**overrides):
            candidate = base.to_dict()
            candidate.update(overrides)
            candidates.append(candidate)

        limits = self.planner.settings.get("trip_limits", {})
        min_travellers = int(limits.get("min_travellers", 1))
        for travellers in range(base.travellers - 1, min_travellers - 1, -1):
            add(travellers=travellers)

        for days in range(base.days, 0, -1):
            max_nights = min(base.nights, days)
            for nights in range(max_nights, -1, -1):
                if days == base.days and nights == base.nights:
                    continue
                add(days=days, nights=nights)

        destinations = self._eligible_destinations(base)
        for destination in destinations:
            if destination.id != base.destination_id:
                add(destination_id=destination.id)

            for category, groups in destination.travel_options.items():
                for transport in groups["transport"]:
                    for accommodation in groups["accommodation"]:
                        add(
                            destination_id=destination.id,
                            travel_category=category,
                            transportation_preference=transport,
                            accommodation_preference=accommodation,
                        )
        return candidates

    def _eligible_destinations(self, base: TripInputs) -> list[Destination]:
        destinations = self.planner.destination_repository.load_all()
        if base.destination_type == "Any":
            return destinations
        return [item for item in destinations if item.category == base.destination_type]

    @staticmethod
    def _maximum_traveller_reduction(feasible: list[dict], base: TripInputs) -> int | None:
        """Report the best traveller-only reduction, not a preference swap at the original count."""
        reduced = [
            item["inputs"]["travellers"]
            for item in feasible
            if set(item["changes"]) == {"travellers"}
            and item["inputs"]["travellers"] < base.travellers
        ]
        return max(reduced) if reduced else None

    def _evaluate(self, candidate: dict, base: TripInputs, index: int) -> dict:
        candidate_id = f"opt-{index:03d}"
        try:
            estimate = self.planner.build_estimate(candidate)
        except ValidationError as exc:
            return {
                "candidate_id": candidate_id,
                "inputs": candidate,
                "feasible": False,
                "reason": exc.message,
            }
        over_budget = estimate["feasibility"]["status"] == OVER_BUDGET
        changes = {}
        base_dict = base.to_dict()
        for key in base_dict:
            if base_dict[key] != estimate["inputs"][key]:
                changes[key] = {"from": base_dict[key], "to": estimate["inputs"][key]}
        return {
            "candidate_id": candidate_id,
            "inputs": estimate["inputs"],
            "destination": estimate["destination"],
            "costs": estimate["costs"],
            "feasibility": estimate["feasibility"],
            "itinerary": estimate["itinerary"],
            "changes": changes,
            "preserved": [key for key in base_dict if key not in changes],
            "feasible": not over_budget,
            "reason": "Estimated cost exceeds the available budget." if over_budget else None,
        }

    def _rank_key(self, candidate: dict, base: TripInputs) -> RankingKey:
        destination = candidate["destination"]
        if destination["id"] == base.destination_id:
            preference_penalty = 0
        elif base.destination_type != "Any" and destination["category"] == base.destination_type:
            preference_penalty = 1
        else:
            preference_penalty = 2
        inputs = candidate["inputs"]
        total = to_decimal(candidate["costs"]["total"], "total")
        remaining = to_decimal(candidate["feasibility"]["remaining_budget"], "remaining_budget")
        return RankingKey(
            destination_preference_penalty=preference_penalty,
            travellers_lost=base.travellers - inputs["travellers"],
            days_lost=base.days - inputs["days"],
            nights_lost=base.nights - inputs["nights"],
            total_cost=total,
            remaining_budget_descending=-remaining,
            destination_id=destination["id"],
            travel_category=inputs["travel_category"],
            transport=inputs["transportation_preference"],
            accommodation=inputs["accommodation_preference"],
            candidate_id=candidate["candidate_id"],
        )
