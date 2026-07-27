from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from madison_dance.models import Event

RAW_DIR = Path("data/raw")
DB_PATH = Path("data/processed/events.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    start TEXT NOT NULL,
    end TEXT,
    venue_name TEXT,
    venue_address TEXT,
    city TEXT,
    url TEXT,
    fetched_at TEXT NOT NULL,
    raw_json TEXT
);

CREATE TABLE IF NOT EXISTS tags (
    event_id TEXT PRIMARY KEY REFERENCES events(id),
    music_type TEXT NOT NULL,
    confidence REAL,
    rationale TEXT,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    tagged_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS embeddings (
    event_id TEXT PRIMARY KEY REFERENCES events(id),
    model TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    embedded_at TEXT NOT NULL
);
"""


def write_raw_snapshot(source_name: str, events: list[Event]) -> Path:
    """Append-only capture of exactly what a source returned at fetch time.
    This is the reproducibility anchor: the processed DB is always rebuilt
    from these files, never hand-edited or fetched-in-place."""
    out_dir = RAW_DIR / source_name
    out_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = out_dir / f"{timestamp}.json"
    path.write_text(json.dumps([e.to_dict() for e in events], indent=2, default=str))
    return path


def iter_raw_snapshots() -> list[Event]:
    events: list[Event] = []
    for path in sorted(RAW_DIR.glob("*/*.json")):
        data = json.loads(path.read_text())
        events.extend(Event.from_dict(d) for d in data)
    return events


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    return conn


def upsert_events(conn: sqlite3.Connection, events: list[Event]) -> None:
    conn.executemany(
        """
        INSERT INTO events (id, source, source_id, title, description, start, end,
                             venue_name, venue_address, city, url, fetched_at, raw_json)
        VALUES (:id, :source, :source_id, :title, :description, :start, :end,
                :venue_name, :venue_address, :city, :url, :fetched_at, :raw_json)
        ON CONFLICT(id) DO UPDATE SET
            title=excluded.title,
            description=excluded.description,
            start=excluded.start,
            end=excluded.end,
            venue_name=excluded.venue_name,
            venue_address=excluded.venue_address,
            url=excluded.url,
            fetched_at=excluded.fetched_at,
            raw_json=excluded.raw_json
        """,
        [
            {
                "id": e.id,
                "source": e.source,
                "source_id": e.source_id,
                "title": e.title,
                "description": e.description,
                "start": e.start.isoformat(),
                "end": e.end.isoformat() if e.end else None,
                "venue_name": e.venue_name,
                "venue_address": e.venue_address,
                "city": e.city,
                "url": e.url,
                "fetched_at": e.fetched_at.isoformat(),
                "raw_json": json.dumps(e.raw, default=str),
            }
            for e in events
        ],
    )
    conn.commit()


def build_db_from_raw(db_path: Path = DB_PATH) -> int:
    """Upserts every raw snapshot into the processed DB (created if missing).
    Idempotent: replaying the same raw files leaves event rows unchanged.
    Deliberately does not drop the DB first, so it can safely run alongside
    the tags/embeddings tables without discarding already-paid-for results —
    delete the DB file yourself for a from-scratch rebuild."""
    conn = connect(db_path)
    events = iter_raw_snapshots()
    upsert_events(conn, events)
    conn.close()
    return len(events)
