from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone

import numpy as np
import voyageai

MODEL = os.environ.get("VOYAGE_MODEL", "voyage-3.5")


def _text_for(title: str, description: str) -> str:
    return f"{title}\n\n{description}".strip()


def embed_events(conn: sqlite3.Connection) -> int:
    client = voyageai.Client()

    rows = conn.execute(
        """
        SELECT e.id, e.title, e.description FROM events e
        LEFT JOIN embeddings emb ON emb.event_id = e.id AND emb.model = ?
        WHERE emb.event_id IS NULL
        """,
        (MODEL,),
    ).fetchall()
    if not rows:
        return 0

    texts = [_text_for(title, description) for _, title, description in rows]
    result = client.embed(texts, model=MODEL, input_type="document")

    now = datetime.now(timezone.utc).isoformat()
    conn.executemany(
        """
        INSERT INTO embeddings (event_id, model, vector_json, embedded_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(event_id) DO UPDATE SET
            model=excluded.model, vector_json=excluded.vector_json, embedded_at=excluded.embedded_at
        """,
        [
            (event_id, MODEL, json.dumps(vector), now)
            for (event_id, _, _), vector in zip(rows, result.embeddings)
        ],
    )
    conn.commit()
    return len(rows)


def find_similar(conn: sqlite3.Connection, event_id: str, top_k: int = 5) -> list[tuple[str, float]]:
    rows = conn.execute("SELECT event_id, vector_json FROM embeddings").fetchall()
    vectors = {eid: np.array(json.loads(v)) for eid, v in rows}
    if event_id not in vectors:
        raise ValueError(f"No embedding stored for event {event_id}; run `embed` first")

    target = vectors.pop(event_id)
    target_norm = target / np.linalg.norm(target)

    scored = []
    for eid, vec in vectors.items():
        similarity = float(np.dot(target_norm, vec / np.linalg.norm(vec)))
        scored.append((eid, similarity))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:top_k]
