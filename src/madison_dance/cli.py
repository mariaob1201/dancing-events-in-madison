from __future__ import annotations

from pathlib import Path

import click
import yaml

from madison_dance import embeddings, export, render, storage, tagging
from madison_dance.sources import build_source

SOURCES_CONFIG = Path("config/sources.yaml")
DEFAULT_EXPORT_PATH = Path("data/processed/events_export.json")
DEFAULT_SITE_PATH = Path("site/index.html")


def _load_source_configs() -> list[dict]:
    config = yaml.safe_load(SOURCES_CONFIG.read_text()) or {}
    return [s for s in config.get("sources", []) if s.get("enabled", True)]


@click.group()
def cli() -> None:
    pass


@cli.command()
def fetch() -> None:
    """Pull every enabled source and write a timestamped raw snapshot per source."""
    for source_config in _load_source_configs():
        source = build_source(source_config)
        events = source.fetch()
        path = storage.write_raw_snapshot(source.name, events)
        click.echo(f"{source.name}: {len(events)} events -> {path}")


@cli.command()
def build() -> None:
    """Upsert every raw snapshot into the processed SQLite DB (idempotent)."""
    count = storage.build_db_from_raw()
    click.echo(f"upserted {count} events into events.db from raw snapshots")


@cli.command()
def tag() -> None:
    """Tag untagged events with a music-type label via Claude."""
    conn = storage.connect()
    count = tagging.tag_events(conn)
    conn.close()
    click.echo(f"tagged {count} events")


@cli.command()
def embed() -> None:
    """Generate embeddings for un-embedded events."""
    conn = storage.connect()
    count = embeddings.embed_events(conn)
    conn.close()
    click.echo(f"embedded {count} events")


@cli.command()
@click.option("--event-id", required=True)
@click.option("--top-k", default=5)
def similar(event_id: str, top_k: int) -> None:
    """Print the top-k most similar events to a given event id."""
    conn = storage.connect()
    for eid, score in embeddings.find_similar(conn, event_id, top_k):
        title = conn.execute("SELECT title FROM events WHERE id = ?", (eid,)).fetchone()[0]
        click.echo(f"{score:.3f}  {eid}  {title}")
    conn.close()


@cli.command(name="export")
@click.option("--out", "out_path", default=str(DEFAULT_EXPORT_PATH), type=click.Path(path_type=Path))
def export_cmd(out_path: Path) -> None:
    """Write upcoming events (+ tags) to JSON for the browsable HTML view."""
    conn = storage.connect()
    count = export.write_export(conn, out_path)
    conn.close()
    click.echo(f"exported {count} upcoming events -> {out_path}")


@cli.command(name="render")
@click.option("--in", "export_path", default=str(DEFAULT_EXPORT_PATH), type=click.Path(path_type=Path))
@click.option("--out", "out_path", default=str(DEFAULT_SITE_PATH), type=click.Path(path_type=Path))
def render_cmd(export_path: Path, out_path: Path) -> None:
    """Render the events export into a static, browsable HTML page."""
    render.render_html(export_path, out_path)
    click.echo(f"rendered {out_path} — open it directly in a browser")


@cli.command(name="run-all")
def run_all() -> None:
    """Fetch -> build -> tag -> embed -> export -> render, in order. Meant for cron/CI."""
    ctx = click.get_current_context()
    ctx.invoke(fetch)
    ctx.invoke(build)
    ctx.invoke(tag)
    ctx.invoke(embed)
    ctx.invoke(export_cmd)
    ctx.invoke(render_cmd)


if __name__ == "__main__":
    cli()
