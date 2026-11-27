"""Single reusable trip cost calculation engine."""

from decimal import Decimal

from models.destination import Destination
from models.trip import CostBreakdown, TripInputs
from utils.calculations import ceiling_divide
from utils.errors import ValidationError
from utils.money import ZERO, quantize_money, to_decimal


class TripCostCalculator:
    """Calculates all trip costs with Decimal-safe arithmetic."""

    def __init__(self, settings: dict):
        allowance = settings.get("emergency_allowance", {})
        if not isinstance(allowance, dict):
            raise ValidationError("emergency_allowance settings must be an object.")
        self.percent = to_decimal(
            allowance.get("percent", "10.00"), "emergency_allowance.percent", nonnegative=True
        )
        self.base = allowance.get("base", "pre_emergency_subtotal")
        if self.base != "pre_emergency_subtotal":
            raise ValidationError(
                "Unsupported emergency allowance base.",
                {"field": "emergency_allowance.base"},
            )

    def calculate(self, inputs: TripInputs, destination: Destination) -> CostBreakdown:
        transport_multiplier, accommodation_multiplier = destination.validate_selection(
            inputs.travel_category,
            inputs.transportation_preference,
            inputs.accommodation_preference,
        )

        transportation = quantize_money(
            destination.transportation_cost_per_person
            * transport_multiplier
            * inputs.travellers
        )
        required_rooms = ceiling_divide(inputs.travellers, destination.room_capacity)
        if inputs.nights == 0:
            accommodation = ZERO
        else:
            accommodation = quantize_money(
                destination.accommodation_cost_per_room_per_night
                * accommodation_multiplier
                * required_rooms
                * inputs.nights
            )
        food = quantize_money(
            destination.food_cost_per_person_per_day * inputs.travellers * inputs.days
        )
        activities = quantize_money(destination.activities_cost_per_trip)
        miscellaneous = quantize_money(destination.miscellaneous_cost_per_trip)

        subtotal = quantize_money(
            transportation + accommodation + food + activities + miscellaneous
        )
        emergency_allowance = quantize_money(subtotal * self.percent / Decimal("100"))
        total = quantize_money(subtotal + emergency_allowance)
        return CostBreakdown(
            transportation=transportation,
            required_rooms=required_rooms,
            accommodation=accommodation,
            food=food,
            activities=activities,
            miscellaneous=miscellaneous,
            pre_emergency_subtotal=subtotal,
            emergency_allowance=emergency_allowance,
            total=total,
        )
