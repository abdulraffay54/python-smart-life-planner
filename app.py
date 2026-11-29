"""Flask application factory for the browser interface."""

from pathlib import Path

from flask import Flask

from services.smart_life_planner import SmartLifePlanner
from web.routes import register_routes

PROJECT_ROOT = Path(__file__).resolve().parent


def create_app(planner: SmartLifePlanner | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
        static_url_path="/static",
    )
    app.config["PLANNER"] = planner if planner is not None else SmartLifePlanner.from_environment()
    register_routes(app)
    return app
