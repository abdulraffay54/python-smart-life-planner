"""Application exception hierarchy shared by CLI, web API, and services."""


class SmartLifePlannerError(Exception):
    """Base exception with stable error code and HTTP status metadata."""

    code = "APPLICATION_ERROR"
    status_code = 500

    def __init__(self, message: str, details: object | None = None):
        super().__init__(message)
        self.message = message
        self.details = details

    def to_dict(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        if self.details is not None:
            payload["details"] = self.details
        return payload


class ValidationError(SmartLifePlannerError):
    code = "VALIDATION_ERROR"
    status_code = 400


class NotFoundError(SmartLifePlannerError):
    code = "NOT_FOUND"
    status_code = 404


class ConflictError(SmartLifePlannerError):
    code = "CONFLICT"
    status_code = 409


class StoreError(SmartLifePlannerError):
    code = "STORE_ERROR"
    status_code = 500


class DataCorruptionError(StoreError):
    code = "DATA_CORRUPTION_ERROR"


class ConfigurationError(SmartLifePlannerError):
    code = "CONFIGURATION_ERROR"
    status_code = 500


class ReportError(SmartLifePlannerError):
    code = "REPORT_ERROR"
    status_code = 500


class PdfGenerationError(ReportError):
    code = "PDF_GENERATION_ERROR"
