from __future__ import annotations

from datetime import datetime

import requests
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from madison_dance.models import Event
from madison_dance.sources.base import Source


class HtmlRecipeSource(Source):
    """Config-driven scraper for venues/clubs that only publish an HTML
    events listing (no feed). Each site gets a "recipe" of CSS selectors in
    config/sources.yaml instead of a bespoke Python scraper, so adding a new
    site is a config change, not a code change.

    Config:
        name: unique source name
        url: the listing page to fetch
        item_selector: CSS selector matching one element per event
        fields:
          title: selector (relative to item) for the title text
          start: selector for a datetime string parseable by dateutil
          url: optional selector for a link; href is used. Falls back to
               the listing page URL if omitted.
          description: optional selector for description text
          venue_name: optional selector, or a literal string constant if
               the whole page is for a single venue (set via `venue_name`
               at the top level instead of under `fields`)
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.name = config["name"]

    def _extract(self, item, selector: str | None) -> str:
        if not selector:
            return ""
        el = item.select_one(selector)
        return el.get_text(strip=True) if el else ""

    def fetch(self) -> list[Event]:
        resp = requests.get(self.config["url"], timeout=30, headers={"User-Agent": "madison-dance-events/0.1"})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        fields = self.config.get("fields", {})
        events: list[Event] = []

        for item in soup.select(self.config["item_selector"]):
            title = self._extract(item, fields.get("title"))
            start_text = self._extract(item, fields.get("start"))
            if not title or not start_text:
                continue

            try:
                start = date_parser.parse(start_text)
            except (ValueError, OverflowError):
                continue
            if start.tzinfo is None:
                start = start.replace(tzinfo=None)

            link_el = item.select_one(fields["url"]) if fields.get("url") else None
            url = link_el["href"] if link_el and link_el.has_attr("href") else self.config["url"]
            if url.startswith("/"):
                from urllib.parse import urljoin

                url = urljoin(self.config["url"], url)

            description = self._extract(item, fields.get("description"))
            venue_name = self.config.get("venue_name") or self._extract(item, fields.get("venue_name"))

            events.append(
                Event(
                    source=self.name,
                    source_id=f"{title}:{start_text}",
                    title=title,
                    description=description,
                    start=start,
                    venue_name=venue_name,
                    url=url,
                )
            )
        return events
