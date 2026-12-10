"""Timestamp helpers used by sources, the event tracker and event evaluation."""

from __future__ import annotations

import time
from datetime import datetime, timezone


def now_iso() -> str:
    """Return the current local timestamp formatted as ISO-8601 (``%Y-%m-%dT%H:%M:%S%z``)."""
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def parse_ts(value: str | None) -> datetime:
    """Parse an ISO-8601 timestamp string into a UTC-aware ``datetime``.

    Defaults to the current UTC time when ``value`` is ``None`` or empty, supports a trailing
    ``'Z'`` suffix, and treats naive strings as UTC.
    """
    if not value:
        return datetime.now(timezone.utc)
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_ts(value: datetime) -> str:
    """Format a timezone-aware ``datetime`` as a UTC ISO-8601 string."""
    return value.astimezone(timezone.utc).isoformat()
