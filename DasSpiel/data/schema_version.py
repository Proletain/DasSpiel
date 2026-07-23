"""Schema version registry and save migration — Batch 9.

Each version gets a migration function that transforms a raw save dict
in-place.  Migrations run in order from the save's current version up to
CURRENT_SCHEMA_VERSION.

Calling ``migrate(state_dict)`` returns the migrated dict (or raises
on unknown future versions).  Unknown future versions are rejected to
prevent data corruption.
"""
from __future__ import annotations

from typing import Any, Callable

CURRENT_SCHEMA_VERSION = 3

# Registry: version → migration_fn(dict) -> None
# The migration function mutates the dict in-place and MUST bump
# state_dict["schema_version"] to the target version.
_MIGRATIONS: dict[int, Callable[[dict], None]] = {}


def register(version: int):
    """Decorator: register a migration function for *target* version.

    The function receives the raw save dict (already at version-1)
    and transforms it to version.
    """
    def wrapper(fn: Callable[[dict], None]):
        _MIGRATIONS[version] = fn
        return fn
    return wrapper


def migrate(state_dict: dict) -> dict:
    """Run all pending migrations; return the migrated dict.

    Raises ValueError for unknown future versions.
    """
    current = state_dict.get("schema_version", 0)
    if current > CURRENT_SCHEMA_VERSION:
        raise ValueError(
            f"Save schema v{current} is newer than this game version "
            f"(v{CURRENT_SCHEMA_VERSION}).  Please update the game."
        )
    for target in range(current + 1, CURRENT_SCHEMA_VERSION + 1):
        fn = _MIGRATIONS.get(target)
        if fn is not None:
            fn(state_dict)
        # Ensure version is bumped even for no-op migrations.
        if state_dict.get("schema_version", current) == current:
            state_dict["schema_version"] = target
    return state_dict


# ---------------------------------------------------------------------------
# Migration: v0/v1 → v2 — WorldFactStore + EventDispatcher foundations
# ---------------------------------------------------------------------------

@register(1)
def _migrate_v1(state_dict: dict) -> None:
    """v1: initial schema.  No migration needed — default values cover it."""
    state_dict.setdefault("world_facts", {})
    state_dict.setdefault("events", {})
    state_dict.setdefault("schema_version", 1)


@register(2)
def _migrate_v2(state_dict: dict) -> None:
    """v2: add quest_instances_v2 + scheduler section."""
    state_dict.setdefault("quest_instances_v2", {})
    state_dict.setdefault("scheduler", {})
    # Legacy quest data is kept for the v2→v3 migration path.
    state_dict["schema_version"] = 2


@register(3)
def _migrate_v3(state_dict: dict) -> None:
    """v3: add factions + knowledge (Batch 7)."""
    state_dict.setdefault("factions", {})
    state_dict.setdefault("knowledge", {"known": []})
    state_dict["schema_version"] = 3


__all__ = [
    "CURRENT_SCHEMA_VERSION",
    "migrate",
    "register",
]
