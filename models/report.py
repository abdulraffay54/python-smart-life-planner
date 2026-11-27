"""Generated report metadata stored in JSON; PDFs remain separate files."""

from dataclasses import dataclass

from models.developer import DeveloperProfile
from utils.errors import ValidationError
from utils.validators import require_string, validate_choice


@dataclass
class ReportMetadata:
    id: str
    type: str
    source_id: str
    filename: str
    relative_path: str
    generated_at: str
    developer_snapshot: dict
    summary: dict

    @classmethod
    def from_dict(cls, data: dict) -> "ReportMetadata":
        if not isinstance(data, dict):
            raise ValidationError("Report metadata must be an object.", {"field": "report"})
        developer = data.get("developer_snapshot")
        summary = data.get("summary")
        if not isinstance(developer, dict) or not isinstance(summary, dict):
            raise ValidationError(
                "Report developer_snapshot and summary must be objects.", {"field": "report"}
            )
        try:
            developer_snapshot = DeveloperProfile.from_dict(developer).to_dict()
        except ValidationError as exc:
            raise ValidationError(
                f"Invalid report developer snapshot: {exc.message}",
                {"field": "developer_snapshot"},
            ) from exc
        require_string(summary.get("title"), "report.summary.title", max_length=200)
        return cls(
            id=require_string(data.get("id"), "report.id", max_length=100),
            type=validate_choice(data.get("type"), ("trip", "budget"), "report.type"),
            source_id=require_string(data.get("source_id"), "source_id", max_length=100),
            filename=require_string(data.get("filename"), "filename", max_length=300),
            relative_path=require_string(data.get("relative_path"), "relative_path", max_length=400),
            generated_at=require_string(data.get("generated_at"), "generated_at", max_length=100),
            developer_snapshot=developer_snapshot,
            summary=summary,
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "source_id": self.source_id,
            "filename": self.filename,
            "relative_path": self.relative_path,
            "generated_at": self.generated_at,
            "developer_snapshot": dict(self.developer_snapshot),
            "summary": dict(self.summary),
        }
