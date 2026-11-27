"""HTTP error mapping for application exceptions."""

from flask import jsonify
from werkzeug.exceptions import HTTPException

from utils.errors import SmartLifePlannerError


def register_error_handlers(app) -> None:
    @app.errorhandler(SmartLifePlannerError)
    def handle_application_error(error: SmartLifePlannerError):
        return jsonify({"error": error.to_dict()}), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException):
        return (
            jsonify(
                {
                    "error": {
                        "code": error.name.upper().replace(" ", "_"),
                        "message": error.description,
                    }
                }
            ),
            error.code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Unhandled API error", exc_info=error)
        return (
            jsonify(
                {"error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}}
            ),
            500,
        )
