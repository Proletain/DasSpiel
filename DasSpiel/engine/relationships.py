"""Faction reputation and NPC relationship tracking — Batch 7.

Kept minimal: faction reputation (per-faction int, -100…100) plus a
simple per-NPC relationship score. No complex graph or decay yet.
"""
from __future__ import annotations

MIN_REP = -100
MAX_REP = 100


def _clamp(value: int) -> int:
    return max(MIN_REP, min(MAX_REP, value))


class FactionReputation:
    """Per-faction reputation: dict[str, int] with clamp + save/load."""

    def __init__(self, initial: dict[str, int] | None = None):
        self._reps: dict[str, int] = dict(initial) if initial else {}

    def get(self, faction_id: str, default: int = 0) -> int:
        return self._reps.get(faction_id, default)

    def modify(self, faction_id: str, delta: int) -> int:
        new = _clamp(self._reps.get(faction_id, 0) + delta)
        self._reps[faction_id] = new
        return new

    def set(self, faction_id: str, value: int) -> None:
        self._reps[faction_id] = _clamp(value)

    def to_dict(self) -> dict[str, int]:
        return dict(self._reps)

    @classmethod
    def from_dict(cls, d: dict[str, int]) -> FactionReputation:
        return cls(d)


class RelationshipStore:
    """Per-NPC relationship: dict[str, int] with clamp + save/load."""

    def __init__(self, initial: dict[str, int] | None = None):
        self._rels: dict[str, int] = dict(initial) if initial else {}

    def get(self, npc_id: str, default: int = 0) -> int:
        return self._rels.get(npc_id, default)

    def modify(self, npc_id: str, delta: int) -> int:
        new = _clamp(self._rels.get(npc_id, 0) + delta)
        self._rels[npc_id] = new
        return new

    def set(self, npc_id: str, value: int) -> None:
        self._rels[npc_id] = _clamp(value)

    def to_dict(self) -> dict[str, int]:
        return dict(self._rels)

    @classmethod
    def from_dict(cls, d: dict[str, int]) -> RelationshipStore:
        return cls(d)
