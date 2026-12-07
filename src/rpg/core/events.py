"""A small synchronous publish/subscribe event bus.

Systems publish events (e.g. "enemy died") without knowing who listens, which
keeps combat, inventory, UI and audio decoupled from one another.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Event:
    """A named event with an arbitrary payload."""

    name: str
    data: dict[str, Any] = field(default_factory=dict)


Handler = Callable[[Event], None]


class EventBus:
    """Dispatches events to subscribed handlers in subscription order."""

    def __init__(self) -> None:
        self._handlers: defaultdict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, name: str, handler: Handler) -> None:
        """Register ``handler`` to be called whenever an event called ``name`` is published."""
        self._handlers[name].append(handler)

    def unsubscribe(self, name: str, handler: Handler) -> None:
        """Remove a previously registered handler. Unknown handlers are ignored."""
        handlers = self._handlers.get(name, [])
        if handler in handlers:
            handlers.remove(handler)

    def publish(self, name: str, **data: Any) -> Event:
        """Create an event, deliver it to every subscriber and return it."""
        event = Event(name, data)
        for handler in list(self._handlers.get(name, [])):
            handler(event)
        return event
