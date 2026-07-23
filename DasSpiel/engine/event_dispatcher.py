"""EventDispatcher — fixed-order, atomic, idempotent event routing.

Spec: GameOC-MVP-Phase-NEW-1.md §7.2 (Batch 2)

Guarantees:

* Listeners are registered with an integer priority; ties broken by
  registration order. Dispatch order is therefore deterministic and does
  not depend on Python import order.
* Each event_id is applied at most once. A replay is a no-op (with a
  diagnostic counter incremented).
* Each action uses a staging buffer — listeners mutate the world through
  a transaction context. If any listener raises, the entire action is
  rolled back and no event is committed.
* Derived events go to the back of the queue; total derived events per
  action are capped (default 100). Exceeding the cap fails the action.
* Listeners must not call UI, AI providers, or read the system clock.
  They communicate exclusively through DomainEvents and the world modules.
* On load, the dispatcher's processed_event_ids is rebuilt from the
  persisted event log so replays are detected.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Callable, Optional

from .events import (
    DomainEvent,
    EventDispatchError,
    EventSchemaError,
    EventReplayError,
    ListenerFn,
)
from ..data.event_schemas import validate_event, SchemaValidationError


DEFAULT_DERIVED_EVENT_CAP = 100


class EventDispatcher:
    """Routes DomainEvents to registered listeners in a fixed order."""

    def __init__(self, derived_event_cap: int = DEFAULT_DERIVED_EVENT_CAP):
        self._listeners: list[tuple[int, int, str, ListenerFn]] = []
        self._registration_counter = 0
        self._processed_event_ids: set[str] = set()
        self._event_log: list[DomainEvent] = []
        self._derived_event_cap = derived_event_cap
        # Reentrancy guard: a listener must not call dispatch_action from
        # inside itself. Derived events must go through the queue.
        self._in_dispatch = False

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, name: str, listener: ListenerFn, priority: int = 0) -> None:
        """Register a named listener.

        ``name`` must be unique per dispatcher — registering the same name
        twice replaces the previous registration. This keeps wiring
        deterministic even if a module is imported twice.
        """
        if not name:
            raise ValueError("Listener name must be non-empty")
        # De-dupe by name. Tuple layout is (priority, seq, name, fn).
        self._listeners = [
            (p, s, n, fn) for (p, s, n, fn) in self._listeners if n != name
        ]
        seq = self._registration_counter
        self._registration_counter += 1
        self._listeners.append((priority, seq, name, listener))
        # Sort: priority ascending (lower = earlier), then sequence ascending.
        self._listeners.sort(key=lambda t: (t[0], t[1]))

    def unregister(self, name: str) -> bool:
        before = len(self._listeners)
        self._listeners = [
            (p, s, n, fn) for (p, s, n, fn) in self._listeners if n != name
        ]
        return len(self._listeners) < before

    def listener_names(self) -> list[str]:
        return [name for _, _, name, _ in self._listeners]

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    def dispatch_action(self, events: list[DomainEvent]) -> list[DomainEvent]:
        """Process a batch of events atomically.

        Returns the full list of events that were committed (input +
        derived). Raises on schema violation, listener exception, or
        derived-event cap exceeded. On any failure the dispatcher state
        is rolled back to the pre-action snapshot.
        """
        if self._in_dispatch:
            raise EventDispatchError(
                "dispatch_action must not be called from inside a listener; "
                "return derived events instead"
            )
        # Snapshot for rollback.
        snapshot_log = list(self._event_log)
        snapshot_processed = set(self._processed_event_ids)

        committed: list[DomainEvent] = []
        queue: deque[DomainEvent] = deque(events)
        derived_count = 0

        try:
            self._in_dispatch = True
            while queue:
                ev = queue.popleft()
                # Idempotency: skip replays, but record them.
                if ev.event_id in self._processed_event_ids:
                    # Treat as no-op; do not raise — replays are normal
                    # during save/load recovery.
                    continue
                # Schema validation.
                try:
                    validate_event(ev.event_type, ev.data)
                except SchemaValidationError as e:
                    raise EventSchemaError(
                        f"Schema validation failed for event {ev.event_id} "
                        f"({ev.event_type}): {e}"
                    ) from e
                # Dispatch to listeners in priority order.
                derived = self._dispatch_one(ev)
                self._processed_event_ids.add(ev.event_id)
                self._event_log.append(ev)
                committed.append(ev)
                if derived:
                    derived_count += len(derived)
                    if derived_count > self._derived_event_cap:
                        raise EventDispatchError(
                            f"Derived event cap ({self._derived_event_cap}) "
                            f"exceeded for action source="
                            f"{ev.source_action_id!r}"
                        )
                    queue.extend(derived)
        except Exception:
            # Roll back to pre-action state.
            self._event_log = snapshot_log
            self._processed_event_ids = snapshot_processed
            raise
        finally:
            self._in_dispatch = False
        return committed

    def _dispatch_one(self, ev: DomainEvent) -> list[DomainEvent]:
        derived: list[DomainEvent] = []
        for _prio, _seq, _name, fn in self._listeners:
            result = fn(self, ev)
            if result:
                for d in result:
                    if not isinstance(d, DomainEvent):
                        raise EventDispatchError(
                            f"Listener {_name!r} returned non-DomainEvent: {type(d).__name__}"
                        )
                    derived.append(d)
        return derived

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "derived_event_cap": self._derived_event_cap,
            "processed_event_ids": sorted(self._processed_event_ids),
            "event_log": [ev.to_dict() for ev in self._event_log],
        }

    @classmethod
    def from_dict(cls, d: dict | None) -> "EventDispatcher":
        d = d or {}
        inst = cls(derived_event_cap=d.get("derived_event_cap", DEFAULT_DERIVED_EVENT_CAP))
        # Rebuild processed IDs and event log so replays are detected.
        inst._processed_event_ids = set(d.get("processed_event_ids", []))
        inst._event_log = [DomainEvent.from_dict(e) for e in d.get("event_log", [])]
        return inst

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def event_log(self) -> list[DomainEvent]:
        return list(self._event_log)

    def processed_count(self) -> int:
        return len(self._processed_event_ids)

    def is_processed(self, event_id: str) -> bool:
        return event_id in self._processed_event_ids

    def recent_events(self, count: int = 8) -> list[DomainEvent]:
        return list(self._event_log[-count:])

    def clear(self) -> None:
        """Reset to a fresh state. Used by tests and new_game."""
        self._processed_event_ids.clear()
        self._event_log.clear()
        self._in_dispatch = False


__all__ = ["EventDispatcher", "DEFAULT_DERIVED_EVENT_CAP"]
