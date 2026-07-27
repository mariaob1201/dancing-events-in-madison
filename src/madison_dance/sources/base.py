from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from madison_dance.models import Event


class Source(ABC):
    """A pullable source of events. Subclasses normalize whatever they fetch
    into a list of Event objects — no filtering/tagging happens here."""

    name: str

    def __init__(self, config: dict[str, Any]):
        self.config = config

    @abstractmethod
    def fetch(self) -> list[Event]:
        ...
