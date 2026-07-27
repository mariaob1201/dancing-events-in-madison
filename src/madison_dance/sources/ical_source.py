from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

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
        exclude_keywords: optional list of case-insensitive substrings; events
            matching any of these are dropped. Use this to filter out internal
            admin entries (e.g. "board meeting") on a club's own calendar.
        since_days_ago: optional int; drop events that started more than this
            many days ago. Calendars that go back years (a club's whole
            history) otherwise get pulled in full on every fetch, which is
            wasted downstream cost once tagging/embedding runs on each event.
        event_url_fallback: optional URL used when an individual VEVENT has no
            `URL` property (the common case). Without this, events fall back
            to the .ics feed URL itself — technically a link, but useless to
            a human. Point it at the org's homepage or events page instead.
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.name = config["name"]

    def fetch(self) -> list[Event]:
        resp = requests.get(self.config["url"], timeout=30)
        resp.raise_for_status()
        cal = Calendar.from_ical(resp.content)

        keywords = [k.lower() for k in self.config.get("keywords", [])]
        exclude_keywords = [k.lower() for k in self.config.get("exclude_keywords", [])]
        since_days_ago = self.config.get("since_days_ago")
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=since_days_ago)
            if since_days_ago is not None
            else None
        )

        events: list[Event] = []
        for component in cal.walk("VEVENT"):
            title = str(component.get("summary", ""))
            description = str(component.get("description", ""))
            haystack = f"{title.lower()} {description.lower()}"

            if keywords and not any(kw in haystack for kw in keywords):
                continue
            if exclude_keywords and any(kw in haystack for kw in exclude_keywords):
                continue

            start = _to_datetime(component.get("dtstart").dt)
            if cutoff is not None and start < cutoff:
                continue

            uid = str(component.get("uid", "")) or f"{title}:{component.get('dtstart').dt}"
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
                    url=str(component.get("url", ""))
                    or self.config.get("event_url_fallback")
                    or self.config["url"],
                    raw={"ics_uid": uid},
                )
            )
        return events
