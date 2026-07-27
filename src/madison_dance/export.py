from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

SOURCES_CONFIG = Path("config/sources.yaml")

# A grace window so an event that started earlier tonight doesn't vanish
# from "upcoming" mid-event.
GRACE = timedelta(hours=3)

_TAG_RE = re.compile(r"<[^>]+>")
_CANCELLED_RE = re.compile(r"^\s*(no\b|cancell?ed\b)", re.IGNORECASE)


def _plain_text(html: str) -> str:
    """Calendar descriptions often carry inline HTML (Google Calendar in
    particular). Strip it rather than render it — this text came from a
    third-party feed we don't control, so treat it as untrusted and never
    inject it as markup into the page."""
    return _TAG_RE.sub("", html or "").strip()


def _source_default_music_types() -> dict[str, str]:
    config = yaml.safe_load(SOURCES_CONFIG.read_text()) or {}
    return {
        s["name"]: s["default_music_type"]
        for s in config.get("sources", [])
        if s.get("default_music_type")
    }


def export_upcoming(conn: sqlite3.Connection) -> list[dict]:
    """Read events (+ any Claude tags) into plain dicts for a browsable view.

    Falls back to a source's `default_music_type` (config-only metadata, not
    a model prediction) when an event hasn't been tagged yet, so the UI isn't
    all "unclassified" before someone has run `tag` with an API key set.
    """
    defaults = _source_default_music_types()
    cutoff = (datetime.now(timezone.utc) - GRACE).isoformat()

    rows = conn.execute(
        """
        SELECT e.id, e.title, e.description, e.start, e.end, e.venue_name,
               e.venue_address, e.url, e.source, t.music_type, t.confidence
        FROM events e
        LEFT JOIN tags t ON t.event_id = e.id
        WHERE e.start >= ?
        ORDER BY e.start ASC
        """,
        (cutoff,),
    ).fetchall()

    events = []
    for (event_id, title, description, start, end, venue_name,
         venue_address, url, source, music_type, confidence) in rows:
        start_dt = datetime.fromisoformat(start)
        events.append({
            "id": event_id,
            "title": title,
            "description": _plain_text(description),
            "status": "cancelled" if _CANCELLED_RE.match(title) else "scheduled",
            "start": start,
            "end": end,
            "date_key": start_dt.strftime("%Y-%m-%d"),
            "weekday": start_dt.strftime("%a"),
            "day": start_dt.day,
            "month": start_dt.strftime("%b"),
            "year": start_dt.year,
            "time": start_dt.strftime("%-I:%M %p"),
            "venue_name": venue_name or "",
            "venue_address": venue_address or "",
            "url": url,
            "source": source,
            "music_type": music_type or defaults.get(source, "other"),
            "music_type_confirmed": music_type is not None,
            "confidence": confidence,
        })
    return events


def write_export(conn: sqlite3.Connection, path: Path) -> int:
    events = export_upcoming(conn)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(events),
        "events": events,
    }, indent=2))
    return len(events)
