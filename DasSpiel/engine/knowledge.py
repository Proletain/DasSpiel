"""Player knowledge state — Batch 7.

Unified query interface for what the player knows.  Backed by either a
WorldFactStore (preferred) or a simple set of known fact IDs for testing.
"""
from __future__ import annotations

from typing import Optional


class KnowledgeStore:
    """Player knowledge: what lore/truths the player has discovered.

    Prefers WorldFactStore for authority; falls back to an internal set when
    no WorldFactStore is available (e.g. tests or legacy paths).
    """

    def __init__(self, world_facts=None):
        self._world_facts = world_facts
        # Fallback set used when world_facts is None.
        self._known: set[str] = set()

    def bind(self, world_facts) -> None:
        self._world_facts = world_facts

    def knows(self, fact_id: str) -> bool:
        """Does the player know this fact?  Fact must exist as a bool."""
        if self._world_facts is not None and self._world_facts.has(fact_id):
            return bool(self._world_facts.get(fact_id))
        return fact_id in self._known

    def learn(self, fact_id: str) -> None:
        """Record that the player learned something."""
        if self._world_facts is not None and self._world_facts.has(fact_id):
            self._world_facts.set(fact_id, True, reason_event_id="knowledge:learn")
        self._known.add(fact_id)

    def to_dict(self) -> dict:
        return {"known": sorted(self._known)}

    @classmethod
    def from_dict(cls, d: dict, world_facts=None) -> KnowledgeStore:
        ks = cls(world_facts)
        ks._known = set(d.get("known", []))
        return ks
