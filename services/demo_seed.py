"""Idempotent demo data seeding for first-run/local demos.

Seeds realistic sample budgets and trips without overwriting user data.
All totals/feasibility/itineraries are produced by existing services.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DEMO_SEED_VERSION = 1
DEMO_SOURCE = "demo_seed"


def _month_add(year: int, month: int, delta: int) -> str:
    total = year * 12 + (month - 1) + delta
    y = total // 12
    m = total % 12 + 1
    return f"{y:04d}-{m:02d}"


def _recent_months(count: int = 12) -> list[str]:
    today = date.today()
    return [_month_add(today.year, today.month, -(count - 1 - i)) for i in range(count)]


def ensure_demo_data(planner) -> dict:
    data_dir = Path(planner.data_dir)
    marker_path = data_dir / "demo_seed.json"
    if marker_path.exists():
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            if marker.get("version") == DEMO_SEED_VERSION:
                return {"seeded": False, "reason": "marker_present", "marker": marker}
        except Exception:
            pass

    budgets_result = _seed_budgets(planner)
    trips_result = _seed_trips(planner)
    marker = {
        "version": DEMO_SEED_VERSION,
        "source": DEMO_SOURCE,
        "budgets": budgets_result,
        "trips": trips_result,
    }
    try:
        marker_path.parent.mkdir(parents=True, exist_ok=True)
        marker_path.write_text(json.dumps(marker, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except Exception:
        pass
    return {"seeded": True, "budgets": budgets_result, "trips": trips_result}


def _seed_budgets(planner) -> dict:
    months = _recent_months(12)
    existing_months = {b.month for b in planner.budget_repository.list()}
    existing_ids = {b.id for b in planner.budget_repository.list()}
    specs = _budget_specs(months)
    created, skipped = [], []
    for spec in specs:
        if spec["month"] in existing_months or spec["id"] in existing_ids:
            skipped.append(spec["id"])
            continue
        budget = _build_demo_budget(planner, spec)
        planner.budget_repository.add(budget)
        existing_months.add(budget.month)
        existing_ids.add(budget.id)
        created.append(budget.id)
    return {"created": created, "skipped": skipped}


def _budget_specs(months: list[str]) -> list[dict]:
    patterns = [
        ("Home & Kitchen", "within", "78000.00"),
        ("Personal Finance", "savings", "65000.00"),
        ("Home & Kitchen", "overspent", "72000.00"),
        ("Personal Finance", "within", "58000.00"),
        ("Home & Kitchen", "savings", "85000.00"),
        ("Personal Finance", "overspent", "70000.00"),
        ("Home & Kitchen", "unallocated", "90000.00"),
        ("Personal Finance", "near_zero", "52000.00"),
        ("Home & Kitchen", "near_zero", "76000.00"),
        ("Personal Finance", "unallocated", "62000.00"),
        ("Home & Kitchen", "category_overspent", "80000.00"),
        ("Personal Finance", "category_overspent", "68000.00"),
    ]
    specs = []
    for idx, month in enumerate(months):
        btype, scenario, amount = patterns[idx % len(patterns)]
        slug = "home" if btype == "Home & Kitchen" else "personal"
        specs.append({
            "id": f"budget-demo-{month}-{slug}",
            "month": month,
            "type": btype,
            "available_amount": amount,
            "scenario": scenario,
        })
    return specs


def _build_demo_budget(planner, spec: dict):
    from models.budget import Budget, Category

    settings = planner.settings
    btype = spec["type"]
    month = spec["month"]
    now = f"{month}-01T09:00:00Z"
    categories = []
    for i, item in enumerate(settings["budget_types"][btype], start=1):
        categories.append(Category(
            id=f"cat-demo-{month}-{i:02d}",
            name=item["name"],
            normalized_name=item["name"].strip().lower(),
            planned_amount=_planned_amount(item["name"], spec["available_amount"], spec["scenario"], btype),
            treat_as_savings=bool(item.get("treat_as_savings")),
            active=True,
        ))
    expenses = _demo_expenses(categories, month, spec["scenario"], btype, Decimal(spec["available_amount"]))
    status = "confirmed" if spec["scenario"] != "unallocated" else "draft"
    budget = Budget(
        id=spec["id"],
        month=month,
        type=btype,
        available_amount=Decimal(spec["available_amount"]),
        status=status,
        categories=categories,
        expenses=expenses,
        created_at=now,
        updated_at=now,
        source=DEMO_SOURCE,
        demo_seed_id=spec["id"],
    )
    return Budget.from_dict(budget.to_dict(), settings)


def _planned_amount(name: str, available: str, scenario: str, btype: str):
    avail = Decimal(available)
    home = {
        "Grocery": Decimal("0.22"), "Electricity": Decimal("0.08"), "Gas": Decimal("0.05"),
        "Water": Decimal("0.03"), "Internet": Decimal("0.04"), "Rent": Decimal("0.30"),
        "Kitchen supplies": Decimal("0.04"), "Medical expenses": Decimal("0.05"),
        "Transportation": Decimal("0.06"), "Emergency savings": Decimal("0.08"), "Other expenses": Decimal("0.05"),
    }
    personal = {
        "Cosmetics and personal care": Decimal("0.05"), "Fitness and gym": Decimal("0.06"),
        "Health and medical": Decimal("0.08"), "Shopping": Decimal("0.10"), "Clothing": Decimal("0.08"),
        "Food and restaurants": Decimal("0.18"), "Transportation": Decimal("0.10"), "Education": Decimal("0.08"),
        "Entertainment": Decimal("0.07"), "Investments and savings": Decimal("0.15"), "Other expenses": Decimal("0.05"),
    }
    table = home if btype == "Home & Kitchen" else personal
    pct = table.get(name, Decimal("0.05"))
    if scenario == "unallocated":
        pct = pct * Decimal("0.72")
    if scenario == "savings" and ("savings" in name.lower() or "investment" in name.lower()):
        pct = pct + Decimal("0.08")
    return (avail * pct).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _demo_expenses(categories, month: str, scenario: str, btype: str, available: Decimal):
    from models.expense import Expense

    expenses = []
    days = ["03", "06", "09", "12", "15", "18", "21", "24", "27"]
    idx = 0
    for cat in categories:
        planned = Decimal(str(cat.planned_amount))
        if planned <= 0:
            continue
        low = cat.name.lower()
        if scenario in {"within", "savings", "unallocated"} and "other expenses" in low:
            continue
        if scenario == "unallocated" and "kitchen supplies" in low:
            continue
        if scenario == "savings" and "entertainment" in low:
            continue

        if scenario == "overspent":
            factor = Decimal("1.18") if ("grocery" in low or "food" in low or "shopping" in low) else Decimal("1.05")
            if cat.treat_as_savings:
                factor = Decimal("0.40")
        elif scenario == "category_overspent":
            factor = Decimal("1.55") if ("grocery" in low or "food" in low) else Decimal("0.72")
            if cat.treat_as_savings:
                factor = Decimal("0.50")
        elif scenario == "savings":
            factor = Decimal("1.00") if cat.treat_as_savings else Decimal("0.55")
        elif scenario == "near_zero":
            factor = Decimal("0.55") if cat.treat_as_savings else Decimal("0.95")
        elif scenario == "unallocated":
            factor = Decimal("0.65")
        else:
            factor = Decimal("0.90") if cat.treat_as_savings else Decimal("0.78")

        amount = (planned * factor).quantize(Decimal("0.01"))
        if amount < 0:
            amount = Decimal("0.00")
        day = days[idx % len(days)]
        idx += 1
        expenses.append(Expense(
            id=f"expense-demo-{month}-{idx:02d}",
            category_id=cat.id,
            description=f"Demo: {cat.name} sample expense",
            amount=amount,
            date=f"{month}-{day}",
        ))
        if scenario in {"overspent", "category_overspent", "within"} and ("grocery" in low or "food" in low or "transport" in low):
            day2 = days[(idx + 2) % len(days)]
            idx += 1
            second = (planned * Decimal("0.22")).quantize(Decimal("0.01"))
            expenses.append(Expense(
                id=f"expense-demo-{month}-{idx:02d}",
                category_id=cat.id,
                description=f"Demo: {cat.name} extra sample",
                amount=second,
                date=f"{month}-{day2}",
            ))

    if scenario == "near_zero":
        total = sum((e.amount for e in expenses), Decimal("0.00"))
        target = (available - Decimal("500.00")).quantize(Decimal("0.01"))
        if target < Decimal("0.00"):
            target = (available * Decimal("0.99")).quantize(Decimal("0.01"))
        diff = (target - total).quantize(Decimal("0.01"))
        if diff > 0:
            target_cat = next((c for c in categories if not c.treat_as_savings), categories[0])
            idx += 1
            expenses.append(Expense(
                id=f"expense-demo-{month}-{idx:02d}",
                category_id=target_cat.id,
                description="Demo: Month-end balancing sample expense",
                amount=diff,
                date=f"{month}-28",
            ))
    return expenses


def _seed_trips(planner) -> dict:
    existing_ids = {t.id for t in planner.trip_repository.list()}
    specs = _trip_specs()
    created, skipped = [], []
    for spec in specs:
        if spec["id"] in existing_ids:
            skipped.append(spec["id"])
            continue
        trip = _build_demo_trip(planner, spec)
        planner.trip_repository.add(trip)
        existing_ids.add(trip.id)
        created.append(trip.id)
    return {"created": created, "skipped": skipped}


def _trip_specs() -> list[dict]:
    return [
        {"id": "trip-demo-murree-day", "destination_id": "murree", "departure_city": "Islamabad", "days": 1, "nights": 0, "travellers": 2, "budget": "12000.00", "travel_category": "Budget", "transportation_preference": "Public", "accommodation_preference": "Hostel", "destination_type": "Mountains"},
        {"id": "trip-demo-lahore-history", "destination_id": "lahore", "departure_city": "Karachi", "days": 2, "nights": 1, "travellers": 3, "budget": "90000.00", "travel_category": "Standard", "transportation_preference": "Private", "accommodation_preference": "Hotel", "destination_type": "Historical Places"},
        {"id": "trip-demo-hunza-premium", "destination_id": "hunza", "departure_city": "Lahore", "days": 5, "nights": 4, "travellers": 2, "budget": "180000.00", "travel_category": "Premium", "transportation_preference": "Private", "accommodation_preference": "Hotel", "destination_type": "Mountains"},
        {"id": "trip-demo-naran-budget", "destination_id": "naran", "departure_city": "Islamabad", "days": 3, "nights": 2, "travellers": 4, "budget": "70000.00", "travel_category": "Budget", "transportation_preference": "Shared", "accommodation_preference": "Guesthouse", "destination_type": "Lakes & Nature"},
        {"id": "trip-demo-skardu-over", "destination_id": "skardu", "departure_city": "Lahore", "days": 4, "nights": 3, "travellers": 2, "budget": "120000.00", "travel_category": "Standard", "transportation_preference": "Private", "accommodation_preference": "Hotel", "destination_type": "Lakes & Nature"},
        {"id": "trip-demo-islamabad-family", "destination_id": "islamabad", "departure_city": "Lahore", "days": 2, "nights": 1, "travellers": 5, "budget": "85000.00", "travel_category": "Budget", "transportation_preference": "Shared", "accommodation_preference": "Guesthouse", "destination_type": "Historical Places"},
    ]


def _build_demo_trip(planner, spec: dict):
    from models.trip import CostBreakdown, Trip, TripInputs

    payload = {k: spec[k] for k in [
        "budget", "travellers", "destination_id", "departure_city", "days", "nights",
        "travel_category", "transportation_preference", "accommodation_preference", "destination_type"
    ]}
    estimate = planner.trip_planner.build_estimate(payload)
    now = "2026-01-15T09:00:00Z"
    trip = Trip(
        id=spec["id"],
        status="confirmed",
        inputs=TripInputs.from_dict(estimate["inputs"], planner.settings),
        costs=CostBreakdown.from_dict(estimate["costs"]),
        feasibility=estimate["feasibility"],
        itinerary=estimate["itinerary"],
        revision=1,
        created_at=now,
        updated_at=now,
        source=DEMO_SOURCE,
        demo_seed_id=spec["id"],
    )
    return Trip.from_dict(trip.to_dict(), planner.settings)
