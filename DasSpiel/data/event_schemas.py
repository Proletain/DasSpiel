"""Domain event schemas.

Spec: GameOC-MVP-Phase-NEW-1.md §7.1 (Batch 2)

First-batch event types and their required-data contracts. The schema
validator enforces that every required key is present and that values
match the declared type. Unknown extra keys are rejected so content
authors cannot silently typo a field name into a save file.

Adding a new event type:
  1. Add a tuple to EVENT_SCHEMAS with required keys + types.
  2. Update the dispatcher listeners (typically QuestManager, WorldFactStore,
     Scheduler, RelationshipManager, KnowledgeResolver).
  3. Add tests in tests/test_event_dispatcher.py.
"""
from __future__ import annotations

from typing import Any


# Each schema entry: (event_type, required_keys, optional_keys, type_map)
# required_keys: must be present in data.
# optional_keys: may be present; if present, must match type.
# type_map: key -> Python type or tuple of types. ``None`` means "any".
# bool is treated strictly — Python's bool is a subtype of int, so we
# check ``isinstance(v, bool)`` explicitly when bool is declared.
EVENT_SCHEMAS: dict[str, dict[str, Any]] = {}


def _register(event_type: str, required: list[tuple[str, Any]],
              optional: list[tuple[str, Any]] | None = None) -> None:
    EVENT_SCHEMAS[event_type] = {
        "required": list(required),
        "optional": list(optional or []),
    }


_register("location_entered", [
    ("from_id", str),
    ("location_id", str),
    ("route_id", str),
])

_register("search_completed", [
    ("location_id", str),
    ("search_point_id", str),
    ("outcome", str),  # "success" | "failure" | "noop"
], [
    ("check_result", dict),
    ("reward", (str, dict, type(None))),
])

_register("item_discovered", [
    ("item_id", str),
    ("quantity", int),
    ("location_id", str),
    ("source_id", str),
])

_register("inventory_changed", [
    ("item_id", str),
    ("old_count", int),
    ("new_count", int),
    ("reason", str),
])

_register("enemy_defeated", [
    ("enemy_id", str),
    ("location_id", str),
    ("combat_id", str),
])

_register("boss_defeated", [
    ("enemy_id", str),
    ("location_id", str),
    ("combat_id", str),
])

_register("dialogue_choice_made", [
    ("npc_id", str),
    ("topic_id", str),
    ("choice_id", str),
])

_register("quest_stage_changed", [
    ("quest_id", str),
    ("old_stage", (str, type(None))),
    ("new_stage", str),
])

_register("world_fact_changed", [
    ("fact_id", str),
    ("old_value", None),
    ("new_value", None),
])

_register("relationship_changed", [
    ("target_type", str),
    ("target_id", str),
    ("old_value", int),
    ("new_value", int),
], [
    ("reason", str),
])

_register("scheduled_event_due", [
    ("schedule_id", str),
    ("payload_type", str),
])

_register("time_advanced", [
    ("old_minute", int),
    ("new_minute", int),
])


class SchemaValidationError(Exception):
    """Raised when an event fails schema validation."""


def validate_event(event_type: str, data: dict) -> None:
    """Raise SchemaValidationError if ``data`` does not match the schema."""
    if event_type not in EVENT_SCHEMAS:
        raise SchemaValidationError(f"Unknown event_type: {event_type!r}")
    schema = EVENT_SCHEMAS[event_type]
    required = schema["required"]
    optional = schema["optional"]
    allowed_keys = {k for k, _ in required} | {k for k, _ in optional}
    for key, _type in required:
        if key not in data:
            raise SchemaValidationError(
                f"Event {event_type!r} missing required key {key!r}"
            )
    for key in data:
        if key not in allowed_keys:
            raise SchemaValidationError(
                f"Event {event_type!r} has unknown key {key!r}; "
                f"allowed: {sorted(allowed_keys)}"
            )
    for key, _type in required + optional:
        if key not in data:
            continue
        if _type is None:
            continue
        value = data[key]
        # Strict bool check: bool is subtype of int in Python.
        if _type is bool:
            if not isinstance(value, bool):
                raise SchemaValidationError(
                    f"Event {event_type!r} key {key!r} expected bool, "
                    f"got {type(value).__name__}"
                )
            continue
        if isinstance(value, bool) and _type is int:
            # Reject bool where int was expected — common silent bug.
            raise SchemaValidationError(
                f"Event {event_type!r} key {key!r} expected int, got bool"
            )
        if not isinstance(value, _type):
            raise SchemaValidationError(
                f"Event {event_type!r} key {key!r} expected {_type!r}, "
                f"got {type(value).__name__}"
            )


__all__ = ["EVENT_SCHEMAS", "SchemaValidationError", "validate_event"]
