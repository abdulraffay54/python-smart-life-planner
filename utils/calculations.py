"""Small reusable calculation and ID helpers."""

import uuid
from collections import deque
from typing import NamedTuple


class RankingKey(NamedTuple):
    """Immutable, deterministic optimization ranking key.

    Affordability comes first, followed by destination preference, travellers
    accommodated, days/nights preserved, remaining budget, and stable IDs.
    """

    total_cost: object
    destination_preference_penalty: int
    travellers_lost: int
    days_lost: int
    nights_lost: int
    remaining_budget_descending: object
    destination_id: str
    travel_category: str
    transport: str
    accommodation: str
    candidate_id: str


def generate_id(prefix: str = "") -> str:
    value = uuid.uuid4().hex
    return f"{prefix}_{value}" if prefix else value


def ceiling_divide(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    return (numerator + denominator - 1) // denominator


class RecentActivity:
    """Bounded recent-activity history using collections.deque."""

    def __init__(self, capacity: int = 20):
        self._items = deque(maxlen=capacity)

    def add(self, message: str) -> None:
        self._items.append(message)

    def items(self) -> list[str]:
        return list(reversed(self._items))
