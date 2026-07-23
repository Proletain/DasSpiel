"""Domain events — the authoritative event model.

Spec: GameOC-MVP-Phase-NEW-1.md §7 (Batch 2 — DomainEvent + Dispatcher)

DomainEvent replaces the older GameEvent as the source of truth. GameEvent
remains only as a presentation wrapper for AI narration; the dispatcher
itself never reads or writes GameEvent.

Each event has a stable ``event_id`` (uuid4 by default; preserved across
save/load). ``source_action_id`` ties the event to the GameAction that
produced it. ``game_minute`` is the in-game absolute minute at the moment
of dispatch — never the wall clock.

Event schema is validated by :mod:`DasSpiel.data.event_schemas` before
dispatch. Schema violations abort the entire action atomically.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class DomainEvent:
    """One immutable domain event."""

    event_id: str
    event_type: str
    game_minute: int
    source_action_id: str
    data: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "game_minute": self.game_minute,
            "source_action_id": self.source_action_id,
            "data": _serialise(self.data),
            "schema_version": self.schema_version,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DomainEvent":
        return cls(
            event_id=d["event_id"],
            event_type=d["event_type"],
            game_minute=d["game_minute"],
            source_action_id=d.get("source_action_id", ""),
            data=d.get("data", {}) or {},
            schema_version=d.get("schema_version", 1),
        )

    @classmethod
    def build(
        cls,
        event_type: str,
        game_minute: int,
        source_action_id: str,
        data: dict[str, Any] | None = None,
        event_id: Optional[str] = None,
    ) -> "DomainEvent":
        return cls(
            event_id=event_id or str(uuid.uuid4()),
            event_type=event_type,
            game_minute=game_minute,
            source_action_id=source_action_id,
            data=dict(data or {}),
        )


def _serialise(value: Any) -> Any:
    """Recursively coerce data into JSON-friendly types for save/load."""
    if isinstance(value, dict):
        return {str(k): _serialise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialise(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_serialise(v) for v in value)
    return value


# ---------------------------------------------------------------------------
# Listener protocol
# ---------------------------------------------------------------------------

ListenerFn = Callable[["EventDispatcher", DomainEvent], Optional[list[DomainEvent]]]


class EventDispatchError(Exception):
    """Raised when a listener violates dispatcher invariants."""


class EventSchemaError(EventDispatchError):
    """Raised when an event fails schema validation."""


class EventReplayError(EventDispatchError):
    """Raised when an event_id is dispatched twice."""


__all__ = [
    "DomainEvent",
    "EventDispatchError",
    "EventSchemaError",
    "EventReplayError",
    "ListenerFn",
]
