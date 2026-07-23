"""WorldFactStore — single authority over world facts.

Spec: GameOC-MVP-Phase-NEW-1.md §6 (Batch 1)

Design constraints (§6.4):

* Reading an undeclared fact MUST raise, not return None.
* Batch writes apply atomically — one bad entry rolls back the whole batch.
* A repeat ``set`` with the same ``reason_event_id`` MUST NOT produce a
  second change (idempotency by reason_event_id).
* Save / load round-trip preserves every value exactly.
* Legacy save dicts that pre-date ``world_facts`` are migrated to defaults
  on first read, with old fields mapped onto the new store.

The store never decides quest outcomes, never writes to UI, never consults
the system clock. It is a typed, validated, persistent key/value authority.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from ..data.world_fact_definitions import (
    WorldFactChange,
    WorldFactDefinition,
    build_definition_index,
)


class WorldFactError(Exception):
    """Base class for all WorldFactStore errors."""


class UnknownFactError(WorldFactError):
    """Raised when a fact_id is not declared in the registry."""


class FactTypeError(WorldFactError):
    """Raised when a value does not match the declared value_type."""


class FactValueError(WorldFactError):
    """Raised when a value violates allowed_values or range constraints."""


class ConditionError(WorldFactError):
    """Raised when a condition expression is malformed or unknown."""


# Sentinel for "no previous reason recorded".
_NO_REASON = ""


class WorldFactStore:
    """In-memory store of typed world facts."""

    def __init__(self, definitions: Iterable[WorldFactDefinition] | None = None):
        # Always rebuild the index from the canonical list unless an explicit
        # override is supplied (used by tests for minimal fixtures).
        if definitions is None:
            from ..data.world_fact_definitions import WORLD_FACT_DEFINITIONS
            definitions = WORLD_FACT_DEFINITIONS
        self._defs: dict[str, WorldFactDefinition] = build_definition_index(definitions)
        # Live values: fact_id -> current value. id_set values are stored as
        # frozenset[str]; everything else is a plain Python scalar.
        self._values: dict[str, Any] = {d.id: d.default for d in self._defs.values()}
        # Track the most recent reason_event_id that wrote each fact.
        # This gives us idempotency: re-applying the same reason_event_id is
        # a no-op even if the new value happens to differ.
        self._last_reason: dict[str, str] = {d.id: _NO_REASON for d in self._defs.values()}
        # Per-fact change history (bounded; used by replay/idempotency checks).
        self._history: list[WorldFactChange] = []

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------

    def definition(self, fact_id: str) -> WorldFactDefinition:
        try:
            return self._defs[fact_id]
        except KeyError:
            raise UnknownFactError(f"Unknown world fact id: {fact_id!r}")

    def has(self, fact_id: str) -> bool:
        return fact_id in self._defs

    def get(self, fact_id: str) -> Any:
        d = self.definition(fact_id)  # raises UnknownFactError
        return self._values[fact_id]

    def all_fact_ids(self) -> list[str]:
        return list(self._defs.keys())

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def set(self, fact_id: str, value: Any, reason_event_id: str) -> Optional[WorldFactChange]:
        """Set ``fact_id`` to ``value``.

        Returns the WorldFactChange if a change was applied, or None if the
        store was already at ``value`` OR if the same ``reason_event_id``
        has already been applied to this fact (idempotent replay).
        Raises on type/value violations — never partially mutates.
        """
        d = self.definition(fact_id)
        # Validate FIRST; never partially apply.
        self._validate_value(d, value)
        coerced = self._coerce(d, value)
        old = self._values[fact_id]

        # Idempotency: same reason_event_id already applied -> no-op, even if
        # the proposed value differs (a replay should not silently overwrite).
        if reason_event_id and self._last_reason.get(fact_id) == reason_event_id:
            return None

        if _values_equal(d, old, coerced):
            # Same value, different reason — record the reason but emit no
            # change record so listeners do not fire twice.
            self._last_reason[fact_id] = reason_event_id or _NO_REASON
            return None

        self._values[fact_id] = coerced
        self._last_reason[fact_id] = reason_event_id or _NO_REASON
        change = WorldFactChange(
            fact_id=fact_id,
            old_value=old,
            new_value=coerced,
            reason_event_id=reason_event_id,
        )
        self._history.append(change)
        return change

    def increment(self, fact_id: str, delta: int, reason_event_id: str) -> Optional[WorldFactChange]:
        d = self.definition(fact_id)
        if d.value_type != "int":
            raise FactTypeError(
                f"increment() called on non-int fact {fact_id!r} (type={d.value_type})"
            )
        if isinstance(delta, bool) or not isinstance(delta, int):
            raise FactTypeError(f"delta must be int, got {type(delta).__name__}")
        current = self._values[fact_id]
        return self.set(fact_id, current + delta, reason_event_id)

    def add_to_set(self, fact_id: str, value: str, reason_event_id: str) -> Optional[WorldFactChange]:
        d = self.definition(fact_id)
        if d.value_type != "id_set":
            raise FactTypeError(
                f"add_to_set() called on non-id_set fact {fact_id!r} (type={d.value_type})"
            )
        if not isinstance(value, str):
            raise FactTypeError(f"id_set member must be str, got {type(value).__name__}")
        current: frozenset[str] = self._values[fact_id]
        if value in current:
            # Already present; record reason but no change record.
            self._last_reason[fact_id] = reason_event_id or _NO_REASON
            return None
        new_set = current | {value}
        return self.set(fact_id, new_set, reason_event_id)

    def remove_from_set(self, fact_id: str, value: str, reason_event_id: str) -> Optional[WorldFactChange]:
        d = self.definition(fact_id)
        if d.value_type != "id_set":
            raise FactTypeError(
                f"remove_from_set() called on non-id_set fact {fact_id!r} (type={d.value_type})"
            )
        if not isinstance(value, str):
            raise FactTypeError(f"id_set member must be str, got {type(value).__name__}")
        current: frozenset[str] = self._values[fact_id]
        if value not in current:
            self._last_reason[fact_id] = reason_event_id or _NO_REASON
            return None
        new_set = current - {value}
        return self.set(fact_id, new_set, reason_event_id)

    def apply_changes(self, changes: Iterable[WorldFactChange]) -> list[WorldFactChange]:
        """Apply a batch of changes atomically.

        Every change is validated against the live store. If ANY change is
        invalid (unknown fact, type mismatch, value out of range), the
        entire batch is rejected and the store is untouched. Returns the
        list of changes actually applied (excludes idempotent no-ops).
        """
        materialised = list(changes)
        # Snapshot for rollback.
        snapshot_values = dict(self._values)
        snapshot_last_reason = dict(self._last_reason)
        snapshot_history_len = len(self._history)

        applied: list[WorldFactChange] = []
        try:
            for ch in materialised:
                # ``set`` handles idempotency, type checking, and history append.
                result = self.set(ch.fact_id, ch.new_value, ch.reason_event_id)
                if result is not None:
                    applied.append(result)
        except (WorldFactError, TypeError, ValueError) as e:
            # Roll back to the snapshot.
            self._values = snapshot_values
            self._last_reason = snapshot_last_reason
            del self._history[snapshot_history_len:]
            raise WorldFactError(
                f"apply_changes rolled back due to error on fact {ch.fact_id!r}: {e}"
            ) from e
        return applied

    # ------------------------------------------------------------------
    # Condition matching (§6.3)
    # ------------------------------------------------------------------

    def matches(self, condition: Any) -> bool:
        """Evaluate a declarative condition against the current store."""
        return self._eval_condition(condition)

    def _eval_condition(self, cond: Any) -> bool:
        if not isinstance(cond, dict) or len(cond) != 1:
            raise ConditionError(
                f"Condition must be a single-key dict, got: {cond!r}"
            )
        (op, operand), = cond.items()
        if op == "all":
            if not isinstance(operand, list):
                raise ConditionError("'all' expects a list of sub-conditions")
            return all(self._eval_condition(sub) for sub in operand)
        if op == "any":
            if not isinstance(operand, list):
                raise ConditionError("'any' expects a list of sub-conditions")
            return any(self._eval_condition(sub) for sub in operand)
        if op == "not":
            return not self._eval_condition(operand)
        if op in ("eq", "neq", "gte", "lte", "contains"):
            if not isinstance(operand, dict):
                raise ConditionError(f"'{op}' expects a dict operand, got {type(operand).__name__}")
            fact_id = operand.get("fact")
            value = operand.get("value")
            if not isinstance(fact_id, str):
                raise ConditionError(f"'{op}' requires string 'fact' key")
            current = self.get(fact_id)  # raises UnknownFactError
            if op == "eq":
                return _values_equal(self.definition(fact_id), current, value)
            if op == "neq":
                return not _values_equal(self.definition(fact_id), current, value)
            if op == "gte":
                if isinstance(current, bool) or not isinstance(current, (int, float)):
                    raise ConditionError(f"'gte' on non-numeric fact {fact_id!r}")
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ConditionError(f"'gte' value must be numeric")
                return current >= value
            if op == "lte":
                if isinstance(current, bool) or not isinstance(current, (int, float)):
                    raise ConditionError(f"'lte' on non-numeric fact {fact_id!r}")
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ConditionError(f"'lte' value must be numeric")
                return current <= value
            if op == "contains":
                if not isinstance(current, (set, frozenset, list, tuple, str)):
                    raise ConditionError(
                        f"'contains' on non-iterable fact {fact_id!r} (type={type(current).__name__})"
                    )
                return value in current
        raise ConditionError(f"Unknown condition operator: {op!r}")

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Serialise the store. id_set is stored as a sorted list."""
        out_values: dict[str, Any] = {}
        for fid, d in self._defs.items():
            v = self._values[fid]
            if d.value_type == "id_set":
                out_values[fid] = sorted(v)
            else:
                out_values[fid] = v
        return {
            "facts": out_values,
            "last_reason": dict(self._last_reason),
            "history": [
                {
                    "fact_id": c.fact_id,
                    "old_value": _serialise_value(c.old_value),
                    "new_value": _serialise_value(c.new_value),
                    "reason_event_id": c.reason_event_id,
                }
                for c in self._history
            ],
        }

    @classmethod
    def from_dict(cls, d: dict | None) -> "WorldFactStore":
        """Rebuild a store from a saved dict.

        Tolerant of legacy saves that have no ``world_facts`` section —
        callers should still pass legacy field values via
        :meth:`apply_legacy_state` afterwards.
        """
        store = cls()
        if not d:
            return store
        facts = d.get("facts", {})
        for fid, raw in facts.items():
            if fid not in store._defs:
                # Unknown fact in save — ignore rather than crash; the
                # content validator will surface this separately.
                continue
            definition = store._defs[fid]
            store._values[fid] = _deserialise_value(definition, raw)
        last_reason = d.get("last_reason", {})
        for fid, reason in last_reason.items():
            if fid in store._last_reason:
                store._last_reason[fid] = reason or _NO_REASON
        # History is informational only; rebuild from saved form.
        history = d.get("history", [])
        for h in history:
            try:
                definition = store._defs[h["fact_id"]]
                store._history.append(WorldFactChange(
                    fact_id=h["fact_id"],
                    old_value=_deserialise_value(definition, h.get("old_value")),
                    new_value=_deserialise_value(definition, h.get("new_value")),
                    reason_event_id=h.get("reason_event_id", _NO_REASON),
                ))
            except (KeyError, UnknownFactError):
                continue
        return store

    def apply_legacy_state(self, legacy: dict) -> list[WorldFactChange]:
        """Read-through bridge for pre-Phase-NEW-1 save fields.

        ``legacy`` is a dict of legacy GameState fields (e.g.
        ``boss_defeated``, ``hidden_ending_unlocked``, ``visited``,
        companion joined/affection). Each known legacy key is mapped to
        its new fact id; the migration is one-way — we only seed defaults
        when the corresponding fact is still at its default value.
        """
        applied: list[WorldFactChange] = []
        # Single-source: each legacy field has exactly one writer after
        # migration, so we seed once and never double-write.
        seeds = self._legacy_seed_map(legacy)
        for fid, value in seeds.items():
            if not self.has(fid):
                continue
            current = self.get(fid)
            default = self._defs[fid].default
            # Only seed if the fact is still at its default — once the new
            # system has written, the legacy field is no longer authoritative.
            if _values_equal(self._defs[fid], current, default):
                change = self.set(fid, value, reason_event_id="legacy_migration")
                if change is not None:
                    applied.append(change)
        return applied

    def _legacy_seed_map(self, legacy: dict) -> dict[str, Any]:
        """Build {fact_id: legacy_value} for the migration pass."""
        seeds: dict[str, Any] = {}
        if legacy.get("boss_defeated"):
            seeds["global.boss_defeated"] = True
        if legacy.get("hidden_ending_unlocked"):
            seeds["global.hidden_ending_unlocked"] = True
        visited = legacy.get("visited", []) or []
        discovered_flags = legacy.get("discovered_flags", {}) or {}
        if "whispering_forest" in visited:
            seeds["location.whispering_forest.searched_once"] = True
        if "hill_ruins" in visited:
            seeds["location.hill_ruins.entrance_unlocked"] = True
        # Batch 4 completion facts supersede the old per-location
        # ``*_forest_searched`` flags. Preserve old completed searches when
        # migrating a pre-WorldFactStore save.
        if discovered_flags.get("whispering_forest_forest_searched"):
            seeds["location.whispering_forest.ruin_key_found"] = True
        if discovered_flags.get("hill_ruins_forest_searched"):
            seeds["location.hill_ruins.guardian_state"] = "awakened"
        companion = legacy.get("companion", {}) or {}
        if companion.get("joined"):
            seeds["npc.lily.joined"] = True
        if "affection" in companion:
            seeds["npc.lily.affection"] = companion["affection"]
        return seeds

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    def _validate_value(self, d: WorldFactDefinition, value: Any) -> None:
        try:
            d._validate_value(value, context="set")
        except TypeError as e:
            raise FactTypeError(str(e)) from e
        except ValueError as e:
            raise FactValueError(str(e)) from e

    def _coerce(self, d: WorldFactDefinition, value: Any) -> Any:
        if d.value_type == "id_set":
            if isinstance(value, (set, frozenset)):
                return frozenset(value)
            if isinstance(value, (list, tuple)):
                return frozenset(value)
            raise FactTypeError(
                f"id_set value must be iterable, got {type(value).__name__}"
            )
        return value

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    def history(self) -> list[WorldFactChange]:
        return list(self._history)

    def last_reason(self, fact_id: str) -> str:
        d = self.definition(fact_id)
        return self._last_reason.get(fact_id, _NO_REASON)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _values_equal(d: WorldFactDefinition, a: Any, b: Any) -> bool:
    if d.value_type == "id_set":
        # Coerce both to frozenset for comparison.
        try:
            return frozenset(a) == frozenset(b)
        except TypeError:
            return False
    # Distinguish bool from int — Python treats True == 1.
    if d.value_type == "bool":
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if d.value_type == "int":
        return (not isinstance(a, bool)) and (not isinstance(b, bool)) and a == b
    return a == b


def _serialise_value(v: Any) -> Any:
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    return v


def _deserialise_value(d: WorldFactDefinition, raw: Any) -> Any:
    if d.value_type == "id_set":
        if raw is None:
            return frozenset()
        if isinstance(raw, (list, tuple, set, frozenset)):
            return frozenset(raw)
        raise FactTypeError(
            f"Cannot deserialise id_set fact {d.id}: expected list, got {type(raw).__name__}"
        )
    return raw
