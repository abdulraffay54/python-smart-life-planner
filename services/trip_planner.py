"""Trip orchestration: estimates, confirmed records, and safe edit previews."""

from models.destination import DESTINATION_TYPES, Destination
from models.trip import CostBreakdown, Trip, TripInputs
from services.feasibility_checker import TripFeasibilityChecker
from services.itinerary import ItineraryGenerator
from services.trip_calculator import TripCostCalculator
from utils.calculations import generate_id
from utils.errors import NotFoundError, ValidationError
from utils.time import utc_now_iso
from utils.validators import validate_bool


class TripPlanner:
    def __init__(self, settings: dict, trip_repository, destination_repository):
        self.settings = settings
        self.trip_repository = trip_repository
        self.destination_repository = destination_repository
        self.calculator = TripCostCalculator(settings)
        self.itinerary_generator = ItineraryGenerator()

    def list_destinations(self) -> dict:
        destinations = self.destination_repository.load_all()
        return {
            "cost_disclaimer": "Illustrative estimates only, not guaranteed current market prices.",
            "destination_types": list(DESTINATION_TYPES),
            "travel_categories": sorted(
                {category for destination in destinations for category in destination.travel_options}
            ),
            "destinations": [destination.to_dict() for destination in destinations],
        }

    def _resolve_destination(self, inputs: TripInputs) -> Destination:
        destinations = self.destination_repository.load_all()
        if inputs.destination_id:
            destination = next(
                (item for item in destinations if item.id == inputs.destination_id), None
            )
            if destination is None:
                raise ValidationError(
                    f"Unknown destination: {inputs.destination_id}", {"field": "destination_id"}
                )
        else:
            matches = [
                item
                for item in destinations
                if inputs.destination_type == "Any"
                or item.category == inputs.destination_type
            ]
            if not matches:
                raise ValidationError(
                    "No destinations match the selected destination type.",
                    {"field": "destination_type"},
                )
            destination = sorted(matches, key=lambda item: item.name)[0]
        if inputs.destination_type != "Any" and destination.category != inputs.destination_type:
            raise ValidationError(
                f"{destination.name} is not a {inputs.destination_type} destination.",
                {"field": "destination_type"},
            )
        return destination

    def build_estimate(self, raw_inputs: dict) -> dict:
        inputs = TripInputs.from_dict(raw_inputs, self.settings)
        destination = self._resolve_destination(inputs)
        costs = self.calculator.calculate(inputs, destination)
        feasibility = TripFeasibilityChecker.classify(
            costs.total, inputs.budget, inputs.travellers
        )
        return {
            "inputs": inputs.to_dict(),
            "destination": destination.to_dict(),
            "costs": costs.to_dict(),
            "feasibility": feasibility,
            "itinerary": self.itinerary_generator.generate(inputs, destination),
        }

    def create_confirmed(self, raw_inputs: dict) -> Trip:
        estimate = self.build_estimate(raw_inputs)
        now = utc_now_iso()
        trip = Trip(
            id=generate_id("trip"),
            status="confirmed",
            inputs=TripInputs.from_dict(estimate["inputs"], self.settings),
            costs=CostBreakdown.from_dict(estimate["costs"]),
            feasibility=estimate["feasibility"],
            itinerary=estimate["itinerary"],
            revision=1,
            created_at=now,
            updated_at=now,
        )
        self.trip_repository.add(trip)
        return trip

    def list_trips(self) -> list[Trip]:
        return self.trip_repository.list()

    def get_trip(self, trip_id: str) -> Trip:
        trip = self.trip_repository.get(trip_id)
        if trip is None:
            raise NotFoundError(f"Trip not found: {trip_id}")
        return trip

    def preview_edit(self, trip_id: str, draft: dict) -> dict:
        trip = self.get_trip(trip_id)
        if not isinstance(draft, dict):
            raise ValidationError("Trip draft must be an object.", {"field": "draft"})
        merged = trip.inputs.to_dict()
        allowed_keys = set(merged)
        for key, value in draft.items():
            if key in allowed_keys:
                merged[key] = value
        after = self.build_estimate(merged)
        changes = {
            key: {"from": trip.inputs.to_dict()[key], "to": after["inputs"][key]}
            for key in merged
            if trip.inputs.to_dict()[key] != after["inputs"][key]
        }
        return {"before": trip.to_dict(), "after": after, "changes": changes}

    def confirm_edit(self, trip_id: str, draft: dict, confirm: object = False) -> dict:
        if not validate_bool(confirm, "confirm"):
            raise ValidationError(
                "Explicit confirmation is required before saving changes.", {"field": "confirm"}
            )
        preview = self.preview_edit(trip_id, draft)
        trip = self.get_trip(trip_id)
        updated = Trip(
            id=trip.id,
            status="confirmed",
            inputs=TripInputs.from_dict(preview["after"]["inputs"], self.settings),
            costs=CostBreakdown.from_dict(preview["after"]["costs"]),
            feasibility=preview["after"]["feasibility"],
            itinerary=preview["after"]["itinerary"],
            revision=trip.revision + 1,
            created_at=trip.created_at,
            updated_at=utc_now_iso(),
        )
        self.trip_repository.update(updated)
        return {
            "before": preview["before"],
            "after": preview["after"],
            "changes": preview["changes"],
            "trip": updated.to_dict(),
        }

    def delete_trip(self, trip_id: str) -> None:
        self.trip_repository.delete(trip_id)
