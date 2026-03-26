from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, DefaultDict, Dict, List, Optional


Handler = Callable[["Event"], None]


@dataclass(frozen=True)
class Event:
    name: str
    payload: Dict[str, Any]


class EventBus:
    def __init__(self) -> None:
        self._handlers: DefaultDict[str, List[Handler]] = defaultdict(list)

    def subscribe(self, event_name: str, handler: Handler) -> None:
        self._handlers[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: Handler) -> None:
        if event_name not in self._handlers:
            return
        self._handlers[event_name] = [h for h in self._handlers[event_name] if h is not handler]

    def publish(self, event_name: str, payload: Optional[Dict[str, Any]] = None) -> None:
        event = Event(name=event_name, payload=dict(payload or {}))
        for handler in list(self._handlers.get(event_name, [])):
            handler(event)

