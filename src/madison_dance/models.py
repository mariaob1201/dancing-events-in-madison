from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Event:
    source: str
    source_id: str
    title: str
    start: datetime
    url: str
    description: str = ""
    end: datetime | None = None
    venue_name: str = ""
    venue_address: str = ""
    city: str = "Madison"
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def id(self) -> str:
        """Stable id derived from source + source_id, so re-fetching the same
        event (even with a changed description) upserts instead of duplicating."""
        key = f"{self.source}:{self.source_id}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "source_id": self.source_id,
            "title": self.title,
            "description": self.description,
            "start": self.start.isoformat(),
            "end": self.end.isoformat() if self.end else None,
            "venue_name": self.venue_name,
            "venue_address": self.venue_address,
            "city": self.city,
            "url": self.url,
            "fetched_at": self.fetched_at.isoformat(),
            "raw": self.raw,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Event":
        return cls(
            source=d["source"],
            source_id=d["source_id"],
            title=d["title"],
            description=d.get("description", ""),
            start=datetime.fromisoformat(d["start"]),
            end=datetime.fromisoformat(d["end"]) if d.get("end") else None,
            venue_name=d.get("venue_name", ""),
            venue_address=d.get("venue_address", ""),
            city=d.get("city", "Madison"),
            url=d["url"],
            fetched_at=datetime.fromisoformat(d["fetched_at"]),
            raw=d.get("raw", {}),
        )
