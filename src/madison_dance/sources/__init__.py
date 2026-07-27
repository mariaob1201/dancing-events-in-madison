from madison_dance.sources.base import Source
from madison_dance.sources.eventbrite_source import EventbriteSource
from madison_dance.sources.html_source import HtmlRecipeSource
from madison_dance.sources.ical_source import ICalSource

REGISTRY: dict[str, type[Source]] = {
    "ical": ICalSource,
    "html": HtmlRecipeSource,
    "eventbrite": EventbriteSource,
}


def build_source(config: dict) -> Source:
    kind = config["type"]
    if kind not in REGISTRY:
        raise ValueError(f"Unknown source type {kind!r}; expected one of {list(REGISTRY)}")
    return REGISTRY[kind](config)
