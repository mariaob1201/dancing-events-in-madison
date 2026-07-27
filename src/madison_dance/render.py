from __future__ import annotations

import json
from pathlib import Path

TEMPLATE_PATH = Path(__file__).parent / "templates" / "events_template.html"


def render_html(export_path: Path, out_path: Path) -> None:
    """Fills the static template with the current export snapshot.

    The template has no live data fetching (Artifacts and plain static HTML
    both need this) — regenerate by re-running `export` then `render`.
    """
    data = json.loads(export_path.read_text())
    template = TEMPLATE_PATH.read_text()
    html = template.replace("__EVENTS_JSON__", json.dumps(data))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html)