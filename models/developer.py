"""Validated public developer profile."""

from dataclasses import dataclass

from utils.errors import ValidationError
from utils.validators import require_string, validate_email, validate_username


@dataclass(frozen=True)
class DeveloperProfile:
    developer_name: str
    github_username: str
    email: str

    @classmethod
    def from_dict(cls, data: dict) -> "DeveloperProfile":
        if not isinstance(data, dict):
            raise ValidationError("Developer configuration must be an object.", {"field": "developer"})
        return cls(
            developer_name=require_string(data.get("developer_name"), "developer_name"),
            github_username=validate_username(data.get("github_username")),
            email=validate_email(data.get("email")),
        )

    def to_dict(self) -> dict:
        return {
            "developer_name": self.developer_name,
            "github_username": self.github_username,
            "email": self.email,
        }
