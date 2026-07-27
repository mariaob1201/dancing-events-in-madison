from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import anthropic
import yaml

from madison_dance.models import Event

MODEL = "claude-opus-5"
PROMPT_VERSION = "v1"
TAXONOMY_PATH = Path("config/taxonomy.yaml")


def _load_labels() -> list[str]:
    return yaml.safe_load(TAXONOMY_PATH.read_text())["labels"]


def _schema(labels: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": labels},
            "confidence": {"type": "number"},
            "rationale": {"type": "string"},
        },
        "required": ["label", "confidence", "rationale"],
        "additionalProperties": False,
    }


def tag_event(client: anthropic.Anthropic, event: Event, labels: list[str]) -> dict:
    response = client.messages.create(
        model=MODEL,
        max_tokens=512,
        thinking={"type": "disabled"},
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": _schema(labels)},
        },
        system=(
            "Classify a dance/social event's primary music type from its title and "
            "description. Pick exactly one label from the allowed set. If nothing fits, "
            "use 'other'. Base the label only on the given text — don't guess from the venue."
        ),
        messages=[
            {
                "role": "user",
                "content": f"Title: {event.title}\n\nDescription: {event.description}",
            }
        ],
    )
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text)


def tag_events(conn: sqlite3.Connection) -> int:
    client = anthropic.Anthropic()
    labels = _load_labels()

    rows = conn.execute(
        """
        SELECT e.id, e.title, e.description FROM events e
        LEFT JOIN tags t ON t.event_id = e.id AND t.prompt_version = ?
        WHERE t.event_id IS NULL
        """,
        (PROMPT_VERSION,),
    ).fetchall()

    tagged = 0
    for event_id, title, description in rows:
        event = Event(
            source="", source_id="", title=title, description=description,
            start=datetime.now(timezone.utc), url="",
        )
        result = tag_event(client, event, labels)
        conn.execute(
            """
            INSERT INTO tags (event_id, music_type, confidence, rationale, model, prompt_version, tagged_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(event_id) DO UPDATE SET
                music_type=excluded.music_type,
                confidence=excluded.confidence,
                rationale=excluded.rationale,
                model=excluded.model,
                prompt_version=excluded.prompt_version,
                tagged_at=excluded.tagged_at
            """,
            (
                event_id,
                result["label"],
                result["confidence"],
                result["rationale"],
                MODEL,
                PROMPT_VERSION,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        tagged += 1
    conn.commit()
    return tagged
