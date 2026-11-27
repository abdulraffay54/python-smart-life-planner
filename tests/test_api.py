"""Flask API adapter tests against real services."""

from utils.money import format_pkr


def test_health_and_index(client):
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/health").get_json()["status"] == "ok"
    assert client.get("/").status_code == 200


def test_estimate_endpoint_does_not_persist(client, trip_payload):
    response = client.post("/api/trips/estimate", json=trip_payload)
    assert response.status_code == 200
    assert response.get_json()["costs"]["total"]
    assert client.get("/api/trips").get_json()["trips"] == []


def test_invalid_payload_returns_400_with_error_shape(client, trip_payload):
    response = client.post("/api/trips/estimate", json={**trip_payload, "budget": "-1"})
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_trip_crud_and_confirmed_edit(client, trip_payload):
    created = client.post("/api/trips", json=trip_payload)
    assert created.status_code == 201
    trip_id = created.get_json()["id"]

    assert client.get(f"/api/trips/{trip_id}").get_json()["id"] == trip_id

    unconfirmed = client.put(
        f"/api/trips/{trip_id}", json={"draft": {"travellers": 2}, "confirm": False}
    )
    assert unconfirmed.status_code == 400
    assert client.get(f"/api/trips/{trip_id}").get_json()["inputs"]["travellers"] == 4

    updated = client.put(
        f"/api/trips/{trip_id}", json={"draft": {"travellers": 2}, "confirm": True}
    )
    assert updated.status_code == 200
    assert updated.get_json()["trip"]["inputs"]["travellers"] == 2

    assert client.delete(f"/api/trips/{trip_id}").status_code == 204
    assert client.get(f"/api/trips/{trip_id}").status_code == 404


def test_budget_expense_and_report_flow(client):
    created = client.post(
        "/api/budgets",
        json={"month": "2026-11", "type": "Home & Kitchen", "available_amount": "50000.00"},
    )
    assert created.status_code == 201
    budget_id = created.get_json()["id"]
    category_id = created.get_json()["categories"][0]["id"]

    denied = client.post(f"/api/reports/budget/{budget_id}")
    assert denied.status_code == 409

    expense = client.post(
        f"/api/budgets/{budget_id}/expenses",
        json={
            "category_id": category_id,
            "description": "Groceries",
            "amount": "2500.00",
            "date": "2026-11-03",
        },
    )
    assert expense.status_code == 201
    summary = client.get(f"/api/budgets/{budget_id}/summary").get_json()
    assert summary["actual_total"] == "2500.00"

    assert client.post(f"/api/budgets/{budget_id}/confirm").status_code == 200
    report = client.post(f"/api/reports/budget/{budget_id}")
    assert report.status_code == 201
    report_id = report.get_json()["id"]
    download = client.get(f"/api/reports/{report_id}/download")
    assert download.status_code == 200
    assert download.content_type == "application/pdf"


def test_api_rejects_direct_budget_confirmation(client):
    response = client.post(
        "/api/budgets",
        json={
            "month": "2026-12",
            "type": "Home & Kitchen",
            "available_amount": "1000.00",
            "status": "confirmed",
        },
    )
    assert response.status_code == 400
    payload = response.get_json()
    assert "confirm" in payload["error"]["message"].lower()


def test_not_found_resource_returns_json_error(client):
    response = client.get("/api/trips/does-not-exist")
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_missing_body_returns_validation_error(client):
    response = client.post("/api/trips/estimate")
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_unexpected_exception_maps_to_500(client, planner, monkeypatch):
    def explode():
        raise RuntimeError("boom")

    monkeypatch.setattr(planner, "health", explode)
    response = client.get("/api/health")
    assert response.status_code == 500
    assert response.get_json()["error"]["code"] == "INTERNAL_ERROR"


def test_trip_report_bytes_and_metadata(client, trip_payload, planner):
    created = client.post("/api/trips", json=trip_payload).get_json()
    report = client.post(f"/api/reports/trip/{created['id']}").get_json()
    assert report["summary"]["total"] == created["costs"]["total"]
    assert client.get("/api/reports").get_json()["reports"][0]["available"] is True

    downloaded = client.get(f"/api/reports/{report['id']}/download")
    assert downloaded.status_code == 200
    raw = downloaded.data
    assert raw.startswith(b"%PDF")
    assert report["id"].encode("utf-8") in raw
    assert format_pkr(created["costs"]["total"]).encode("utf-8") in raw
    assert planner.report_download_path(report["id"]).is_file()
