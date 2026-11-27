"""Time helpers using UTC ISO-8601 values."""

from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def compact_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")
