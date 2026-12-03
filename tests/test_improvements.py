"""Tests for IMPROVEMENTS.md: branding, demo seed, itinerary schema, sidebar hooks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from services.demo_seed import ensure_demo_data
from services.smart_life_planner import SmartLifePlanner


def test_branding_assets_exist():
    root = Path(__file__).resolve().parents[1]
    mark = root / "static" / "branding" / "smart-life-planner-mark.svg"
    logo = root / "static" / "branding" / "smart-life-planner-logo.svg"
    assert mark.exists()
    assert logo.exists()
    mark_text = mark.read_text(encoding="utf-8")
    logo_text = logo.read_text(encoding="utf-8")
    for text in (mark_text, logo_text):
        assert "<svg" in text
        assert "width=" in text and "height=" in text
        assert "viewBox=" in text
    assert "Smart Life" in logo_text


def test_template_branding_and_sidebar_hooks():
    root = Path(__file__).resolve().parents[1]
    html = (root / "templates" / "index.html").read_text(encoding="utf-8")
    assert "smart-life-planner-mark.svg" in html
    assert 'id="sidebarControl"' in html
    assert 'sidebar-control__icon--menu' in html
    assert 'sidebar-control__icon--collapse' in html
    assert 'aria-controls="appRail"' in html
    assert 'data-tooltip="Dashboard"' in html
    assert 'class="rail-link__label"' in html
    assert html.count('id="sidebarControl"') == 1
    css = (root / "static" / "css" / "styles.css").read_text(encoding="utf-8")
    assert ".sidebar-collapsed" in css
    assert "--rail: 88px" in css
    assert ".sidebar-control" in css
    js = (root / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "slp:sidebarCollapsed" in js
    assert "sidebarControl" in js
    assert "isMobileNav" in js


def test_itinerary_accepts_legacy_string_items(planner):
    dest = planner.destination_repository.load_all()[0]
    estimate = planner.trip_planner.build_estimate({
        "budget": "100000.00", "travellers": 2, "destination_id": dest.id,
        "departure_city": "Lahore", "days": 2, "nights": 1, "travel_category": "Budget",
        "transportation_preference": "Public", "accommodation_preference": "Hostel",
        "destination_type": dest.category,
    })
    legacy = []
    for day in estimate["itinerary"]:
        legacy.append({
            "day": day["day"],
            "title": day["title"],
            "items": [i["text"] if isinstance(i, dict) else i for i in day["items"]],
        })
    payload = {
        "id": "trip-legacy", "revision": 1, "status": "confirmed",
        "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z",
        "inputs": estimate["inputs"], "costs": estimate["costs"],
        "feasibility": estimate["feasibility"], "itinerary": legacy,
    }
    from models.trip import Trip

    trip = Trip.from_dict(payload, planner.settings)
    assert trip.itinerary[0]["items"][0]["text"]
    assert "time" in trip.itinerary[0]["items"][0]


def test_demo_seed_is_idempotent_and_non_destructive(tmp_path):
    base = Path(__file__).resolve().parents[1]
    shutil.copytree(base / "config", tmp_path / "config")
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    shutil.copy(base / "data" / "destinations.json", tmp_path / "data" / "destinations.json")
    for name in ["budgets.json", "trips.json", "reports.json"]:
        key = name.replace(".json", "")
        (tmp_path / "data" / name).write_text(json.dumps({"schema_version": 1, key: []}), encoding="utf-8")

    planner = SmartLifePlanner.from_paths(
        base, data_dir=tmp_path / "data", config_dir=tmp_path / "config", reports_dir=tmp_path / "reports"
    )

    first = ensure_demo_data(planner)
    assert first["seeded"] is True
    budgets = planner.budget_repository.list()
    trips = planner.trip_repository.list()
    assert len(budgets) >= 12
    assert len(trips) >= 5
    assert all(b.source == "demo_seed" for b in budgets)
    assert all(t.source == "demo_seed" for t in trips)
    assert len({b.month for b in budgets}) >= 12
    types = {b.type for b in budgets}
    assert "Home & Kitchen" in types and "Personal Finance" in types
    statuses = {t.feasibility['status'] for t in trips}
    assert statuses

    second = ensure_demo_data(planner)
    assert second["seeded"] is False
    assert len(planner.budget_repository.list()) == len(budgets)
    assert len(planner.trip_repository.list()) == len(trips)

    user_budget = planner.budget_manager.create_budget({"month":"2030-01","type":"Home & Kitchen","available_amount":"50000"})
    ensure_demo_data(planner)
    ids = {b.id for b in planner.budget_repository.list()}
    assert user_budget.id in ids
    assert len(ids) == len(budgets) + 1
