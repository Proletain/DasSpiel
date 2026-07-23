"""Faction definitions — Batch 7.

Each faction has a stable ID and display name.
Reputation is tracked per-faction by ``FactionReputation`` (engine/relationships.py).
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class FactionDefinition:
    """Immutable faction identity."""
    id: str
    name: str
    description: str = ""


# Registry: every faction used by the vertical slice lives here.
FACTION_DEFINITIONS: dict[str, FactionDefinition] = {
    "village_council": FactionDefinition(
        id="village_council",
        name="微风村自治会",
        description="微风村的地方自治组织，保守但务实，对外乡人利用与戒备并存。",
    ),
    "garrison": FactionDefinition(
        id="garrison",
        name="格尔海姆驻军",
        description="格尔海姆帝国在边塞镇的边境驻军，追求控制遗迹中的精灵遗物。",
    ),
}


def get_faction(faction_id: str) -> FactionDefinition | None:
    return FACTION_DEFINITIONS.get(faction_id)


def all_faction_ids() -> list[str]:
    return list(FACTION_DEFINITIONS)
