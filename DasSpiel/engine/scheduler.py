"""World time event scheduler — Batch 6.

Schedules one-shot and repeating events by game absolute minute.
Publishes ``scheduled_event_due`` DomainEvents through the dispatcher.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ScheduledEvent:
    schedule_id: str
    due_minute: int
    payload_type: str
    payload: dict = field(default_factory=dict)
    repeat_interval: Optional[int] = None  # minutes, None = one-shot
    cancelled: bool = False
    source_event_id: str = ""

    def to_dict(self) -> dict:
        return {
            "schedule_id": self.schedule_id,
            "due_minute": self.due_minute,
            "payload_type": self.payload_type,
            "payload": dict(self.payload),
            "repeat_interval": self.repeat_interval,
            "cancelled": self.cancelled,
            "source_event_id": self.source_event_id,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ScheduledEvent":
        return cls(
            schedule_id=d["schedule_id"],
            due_minute=d["due_minute"],
            payload_type=d["payload_type"],
            payload=d.get("payload", {}),
            repeat_interval=d.get("repeat_interval"),
            cancelled=d.get("cancelled", False),
            source_event_id=d.get("source_event_id", ""),
        )


class Scheduler:
    """Deterministic event scheduler keyed by game absolute minutes."""

    def __init__(self):
        self._events: dict[str, ScheduledEvent] = {}
        self._fired_ids: set[str] = set()

    def schedule_once(self, schedule_id: str, due_minute: int,
                      payload_type: str, payload: dict = None,
                      source_event_id: str = "") -> None:
        self._events[schedule_id] = ScheduledEvent(
            schedule_id, due_minute, payload_type,
            payload or {}, source_event_id=source_event_id,
        )

    def schedule_repeat(self, schedule_id: str, due_minute: int,
                        interval: int, payload_type: str,
                        payload: dict = None,
                        source_event_id: str = "") -> None:
        self._events[schedule_id] = ScheduledEvent(
            schedule_id, due_minute, payload_type,
            payload or {}, repeat_interval=interval,
            source_event_id=source_event_id,
        )

    def cancel(self, schedule_id: str) -> bool:
        ev = self._events.get(schedule_id)
        if ev:
            ev.cancelled = True
            return True
        return False

    def collect_due(self, old_minute: int, new_minute: int) -> list[ScheduledEvent]:
        """Return non-cancelled events due in (old_minute, new_minute].

        Skips events whose schedule_id was already fired in this session.
        Advances repeating events to their next due time after collection.
        """
        due: list[ScheduledEvent] = []
        for sid, ev in sorted(self._events.items(), key=lambda x: x[1].due_minute):
            if ev.cancelled:
                continue
            if old_minute < ev.due_minute <= new_minute:
                if sid in self._fired_ids:
                    continue
                due.append(ev)
                self._fired_ids.add(sid)
                if ev.repeat_interval is not None:
                    ev.due_minute += ev.repeat_interval
                    self._fired_ids.discard(sid)  # can fire again next time
        return due

    def to_dict(self) -> dict:
        return {
            "events": {k: v.to_dict() for k, v in self._events.items()},
            "fired_ids": sorted(self._fired_ids),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Scheduler":
        s = cls()
        s._events = {
            k: ScheduledEvent.from_dict(v)
            for k, v in d.get("events", {}).items()
        }
        s._fired_ids = set(d.get("fired_ids", []))
        return s
