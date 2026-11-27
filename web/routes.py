"""Thin Flask JSON controllers. Business logic stays in services."""

from flask import current_app, jsonify, render_template, request, send_file

from utils.errors import ValidationError
from web.errors import register_error_handlers


def _planner():
    return current_app.config["PLANNER"]


def _body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("A JSON object body is required.", {"field": "body"})
    return data


def _bool_arg(name: str, default: bool = False) -> bool:
    value = request.args.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y"}


def register_routes(app) -> None:
    register_error_handlers(app)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        return jsonify(_planner().health())

    @app.get("/api/dashboard")
    def dashboard():
        return jsonify(_planner().dashboard())

    @app.get("/api/destinations")
    def destinations():
        return jsonify(_planner().destinations())

    @app.get("/api/developer")
    def developer():
        return jsonify(_planner().developer())

    @app.get("/api/budget-types")
    def budget_types():
        return jsonify(_planner().budget_types())

    @app.post("/api/trips/estimate")
    def estimate_trip():
        return jsonify(_planner().estimate_trip(_body()))

    @app.post("/api/trips/optimize")
    def optimize_trip():
        return jsonify(_planner().optimize_trip(_body()))

    @app.get("/api/trips")
    def list_trips():
        return jsonify({"trips": _planner().list_trips()})

    @app.get("/api/trips/<trip_id>")
    def get_trip(trip_id: str):
        return jsonify(_planner().get_trip(trip_id))

    @app.post("/api/trips")
    def create_trip():
        return jsonify(_planner().save_trip(_body())), 201

    @app.post("/api/trips/<trip_id>/preview-edit")
    def preview_trip_edit(trip_id: str):
        return jsonify(_planner().preview_trip_edit(trip_id, _body()))

    @app.put("/api/trips/<trip_id>")
    def update_trip(trip_id: str):
        body = _body()
        draft = body.get("draft")
        if draft is None:
            draft = {key: value for key, value in body.items() if key != "confirm"}
        return jsonify(_planner().confirm_trip_edit(trip_id, draft, body.get("confirm", False)))

    @app.delete("/api/trips/<trip_id>")
    def delete_trip(trip_id: str):
        _planner().delete_trip(trip_id)
        return "", 204

    @app.get("/api/budgets")
    def list_budgets():
        return jsonify({"budgets": _planner().list_budgets()})

    @app.get("/api/budgets/<budget_id>")
    def get_budget(budget_id: str):
        return jsonify(_planner().get_budget(budget_id))

    @app.get("/api/budgets/<budget_id>/summary")
    def budget_summary(budget_id: str):
        return jsonify(_planner().budget_summary(budget_id))

    @app.post("/api/budgets")
    def create_budget():
        return jsonify(_planner().create_budget(_body())), 201

    @app.put("/api/budgets/<budget_id>")
    def update_budget(budget_id: str):
        return jsonify(_planner().update_budget(budget_id, _body()))

    @app.post("/api/budgets/<budget_id>/confirm")
    def confirm_budget(budget_id: str):
        return jsonify(_planner().confirm_budget(budget_id))

    @app.delete("/api/budgets/<budget_id>")
    def delete_budget(budget_id: str):
        _planner().delete_budget(budget_id)
        return "", 204

    @app.post("/api/budgets/<budget_id>/categories")
    def add_category(budget_id: str):
        return jsonify(_planner().add_category(budget_id, _body())), 201

    @app.put("/api/budgets/<budget_id>/categories/<category_id>")
    def update_category(budget_id: str, category_id: str):
        return jsonify(_planner().update_category(budget_id, category_id, _body()))

    @app.delete("/api/budgets/<budget_id>/categories/<category_id>")
    def delete_category(budget_id: str, category_id: str):
        _planner().delete_category(
            budget_id,
            category_id,
            request.args.get("reassign_to"),
            _bool_arg("archive"),
        )
        return "", 204

    @app.post("/api/budgets/<budget_id>/expenses")
    def add_expense(budget_id: str):
        return jsonify(_planner().add_expense(budget_id, _body())), 201

    @app.put("/api/budgets/<budget_id>/expenses/<expense_id>")
    def update_expense(budget_id: str, expense_id: str):
        return jsonify(_planner().update_expense(budget_id, expense_id, _body()))

    @app.delete("/api/budgets/<budget_id>/expenses/<expense_id>")
    def delete_expense(budget_id: str, expense_id: str):
        _planner().delete_expense(budget_id, expense_id)
        return "", 204

    @app.get("/api/reports")
    def list_reports():
        return jsonify({"reports": _planner().list_reports()})

    @app.post("/api/reports/trip/<trip_id>")
    def trip_report(trip_id: str):
        return jsonify(_planner().generate_trip_report(trip_id)), 201

    @app.post("/api/reports/budget/<budget_id>")
    def budget_report(budget_id: str):
        return jsonify(_planner().generate_budget_report(budget_id)), 201

    @app.get("/api/reports/<report_id>/download")
    def download_report(report_id: str):
        path = _planner().report_download_path(report_id)
        return send_file(path, as_attachment=True, download_name=path.name)

    @app.get("/api/config")
    def api_config():
        return jsonify(
            {
                "destinations_url": "/api/destinations",
                "reports_url": "/api/reports",
                "currency": _planner().settings.get("currency", {}),
            }
        )
