from __future__ import annotations

from datetime import date, datetime, timezone

import requests
from icalendar import Calendar

from madison_dance.models import Event
from madison_dance.sources.base import Source


def _to_datetime(value) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    raise TypeError(f"Unsupported date value: {value!r}")


class ICalSource(Source):
    """Pulls events from any public iCal/.ics feed — the most common format
    for small dance clubs and studios that publish via Google/Outlook calendar.

    Config:
        name: unique source name, e.g. "wilmar_swing"
        url: the .ics feed URL
        keywords: optional list of case-insensitive substrings; if set, only
            events whose title+description contain at least one are kept.
            Use this when pulling from a general venue calendar rather than
            a dance-only one.
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.name = config["name"]

    def fetch(self) -> list[Event]:
        resp = requests.get(self.config["url"], timeout=30)
        resp.raise_for_status()
        cal = Calendar.from_ical(resp.content)

        keywords = [k.lower() for k in self.config.get("keywords", [])]
        events: list[Event] = []
        for component in cal.walk("VEVENT"):
            title = str(component.get("summary", ""))
            description = str(component.get("description", ""))

            if keywords and not any(
                kw in title.lower() or kw in description.lower() for kw in keywords
            ):
                continue

            uid = str(component.get("uid", "")) or f"{title}:{component.get('dtstart').dt}"
            start = _to_datetime(component.get("dtstart").dt)
            dtend = component.get("dtend")
            end = _to_datetime(dtend.dt) if dtend else None
            location = str(component.get("location", ""))

            events.append(
                Event(
                    source=self.name,
                    source_id=uid,
                    title=title,
                    description=description,
                    start=start,
                    end=end,
                    venue_name=location,
                    url=str(component.get("url", "")) or self.config["url"],
                    raw={"ics_uid": uid},
                )
            )
        return events
