from __future__ import annotations

import os
from datetime import datetime

import requests

from madison_dance.models import Event
from madison_dance.sources.base import Source


class EventbriteSource(Source):
    """Pulls events from a *specific* Eventbrite organizer.

    Caveat: Eventbrite retired its cross-platform public search endpoint for
    third-party apps years ago. There is no supported way to query "all
    Madison dance events on Eventbrite" — you can only list events for an
    organizer ID you already know (e.g. a specific studio's Eventbrite
    account). If you don't have one, skip this source; the iCal and HTML
    recipe sources cover the general case better.

    Config:
        name: unique source name
        organizer_id: the numeric Eventbrite organizer id
    """

    API_URL = "https://www.eventbriteapi.com/v3/organizers/{organizer_id}/events/"

    def __init__(self, config: dict):
        super().__init__(config)
        self.name = config["name"]
        self.token = os.environ.get("EVENTBRITE_TOKEN")

    def fetch(self) -> list[Event]:
        if not self.token:
            raise RuntimeError("EVENTBRITE_TOKEN is not set; skip or disable this source")

        url = self.API_URL.format(organizer_id=self.config["organizer_id"])
        events: list[Event] = []
        params = {"status": "live", "order_by": "start_asc"}
        headers = {"Authorization": f"Bearer {self.token}"}

        while True:
            resp = requests.get(url, headers=headers, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("events", []):
                events.append(
                    Event(
                        source=self.name,
                        source_id=item["id"],
                        title=item["name"]["text"],
                        description=item.get("description", {}).get("text") or "",
                        start=datetime.fromisoformat(item["start"]["utc"].replace("Z", "+00:00")),
                        end=datetime.fromisoformat(item["end"]["utc"].replace("Z", "+00:00")),
                        url=item["url"],
                        raw=item,
                    )
                )

            pagination = data.get("pagination", {})
            if not pagination.get("has_more_items"):
                break
            params = {"continuation": pagination["continuation"]}

        return events
