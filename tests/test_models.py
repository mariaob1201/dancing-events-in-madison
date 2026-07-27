from datetime import datetime, timezone

from madison_dance.models import Event


def test_event_id_is_stable_for_same_source_and_source_id():
    e1 = Event(source="wilmar", source_id="abc123", title="Swing Night",
               start=datetime.now(timezone.utc), url="https://example.org")
    e2 = Event(source="wilmar", source_id="abc123", title="Swing Night (updated)",
               start=datetime.now(timezone.utc), url="https://example.org")
    assert e1.id == e2.id


def test_event_id_differs_across_sources():
    start = datetime.now(timezone.utc)
    e1 = Event(source="wilmar", source_id="abc123", title="Swing Night", start=start, url="")
    e2 = Event(source="other_club", source_id="abc123", title="Swing Night", start=start, url="")
    assert e1.id != e2.id


def test_roundtrip_to_dict_from_dict():
    original = Event(
        source="wilmar", source_id="abc123", title="Swing Night",
        description="Weekly swing dance", start=datetime.now(timezone.utc),
        venue_name="Wil-Mar Center", url="https://example.org",
    )
    restored = Event.from_dict(original.to_dict())
    assert restored.id == original.id
    assert restored.title == original.title
    assert restored.venue_name == original.venue_name
