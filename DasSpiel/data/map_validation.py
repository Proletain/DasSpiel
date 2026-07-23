"""Static validation for Phase NEW-1 Batch 4 map content."""
from __future__ import annotations

from collections import deque

from .locations import LOCATIONS_V2
from .routes import ROUTES_V2
from .search_points import SEARCH_POINTS_V2, VALID_OUTCOME_TYPES, VALID_REPEAT_POLICIES
from .encounter_tables import ENCOUNTER_TABLES_V2
from .game_data import ITEMS, ENEMIES
from .world_fact_definitions import build_definition_index


class MapContentValidationError(ValueError):
    pass


def _condition_refs(cond, errors: list[str], context: str, fact_defs) -> None:
    if not isinstance(cond, dict):
        errors.append(f"{context}: condition must be dict")
        return
    for group in ("all", "any"):
        if group in cond:
            if not isinstance(cond[group], (list, tuple)):
                errors.append(f"{context}: {group} must be a list")
                return
            for i, sub in enumerate(cond[group]):
                _condition_refs(sub, errors, f"{context}.{group}[{i}]", fact_defs)
            return
    if "not" in cond:
        _condition_refs(cond["not"], errors, f"{context}.not", fact_defs)
        return
    if "fact" in cond:
        if cond["fact"] not in fact_defs:
            errors.append(f"{context}: unknown fact {cond['fact']!r}")
        if cond.get("op", "eq") not in ("eq", "neq", "gte", "lte", "contains"):
            errors.append(f"{context}: unknown fact operator {cond.get('op')!r}")
        return
    if "item" in cond:
        if cond["item"] not in ITEMS:
            errors.append(f"{context}: unknown item {cond['item']!r}")
        if cond.get("op", "has") not in ("has", "not_has"):
            errors.append(f"{context}: unknown item operator {cond.get('op')!r}")
        qty = cond.get("quantity", 1)
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
            errors.append(f"{context}: quantity must be a positive int")
        return
    # Canonical WorldFactStore form.
    if len(cond) == 1 and next(iter(cond)) in ("eq", "neq", "gte", "lte", "contains"):
        operand = next(iter(cond.values()))
        if not isinstance(operand, dict) or operand.get("fact") not in fact_defs:
            errors.append(f"{context}: invalid canonical fact condition")
        return
    errors.append(f"{context}: unsupported condition shape {cond!r}")


def validate_map_content(*, spawn_id: str = "village_breeze") -> list[str]:
    """Return all map-content errors without mutating any registry."""
    from .world_fact_definitions import WORLD_FACT_DEFINITIONS
    fact_defs = build_definition_index(WORLD_FACT_DEFINITIONS)
    errors: list[str] = []

    for key, loc in LOCATIONS_V2.items():
        if key != loc.id:
            errors.append(f"location[{key}]: key/id mismatch ({loc.id!r})")
        if not loc.region_id:
            errors.append(f"location[{key}].region_id: required")
        if loc.danger_rating < 0 or loc.recommended_level < 1:
            errors.append(f"location[{key}]: invalid danger/recommended level")
        for i, cond in enumerate(loc.discovery_conditions):
            _condition_refs(cond, errors, f"location[{key}].discovery[{i}]", fact_defs)
        for i, cond in enumerate(loc.entry_conditions):
            _condition_refs(cond, errors, f"location[{key}].entry[{i}]", fact_defs)
        for sp_id in loc.search_point_ids:
            if sp_id not in SEARCH_POINTS_V2:
                errors.append(f"location[{key}]: unknown search point {sp_id!r}")
        for table_id in loc.encounter_table_ids:
            if table_id not in ENCOUNTER_TABLES_V2:
                errors.append(f"location[{key}]: unknown encounter table {table_id!r}")

    seen_route_ids: dict[str, tuple[str, str]] = {}
    for key, route in ROUTES_V2.items():
        if key != (route.from_id, route.to_id):
            errors.append(f"route[{key}]: key/endpoints mismatch")
        if route.from_id not in LOCATIONS_V2 or route.to_id not in LOCATIONS_V2:
            errors.append(f"route[{route.id}]: unknown endpoint")
        if route.from_id == route.to_id:
            errors.append(f"route[{route.id}]: self route is not allowed")
        if route.minutes <= 0 or (route.energy_cost is not None and route.energy_cost < 0):
            errors.append(f"route[{route.id}]: invalid minutes/energy")
        if not 0 <= route.day_encounter_chance <= 100 or not 0 <= route.night_encounter_chance <= 100:
            errors.append(f"route[{route.id}]: encounter chance outside 0..100")
        for table_id in (route.day_encounter_table, route.night_encounter_table):
            if table_id and table_id not in ENCOUNTER_TABLES_V2:
                errors.append(f"route[{route.id}]: unknown encounter table {table_id!r}")
        for i, cond in enumerate(route.entry_conditions):
            _condition_refs(cond, errors, f"route[{route.id}].entry[{i}]", fact_defs)
        previous = seen_route_ids.get(route.id)
        if previous and previous != key:
            errors.append(f"route id {route.id!r} is duplicated")
        seen_route_ids[route.id] = key

    for key, sp in SEARCH_POINTS_V2.items():
        if key != sp.id:
            errors.append(f"search_point[{key}]: key/id mismatch ({sp.id!r})")
        if sp.location_id not in LOCATIONS_V2:
            errors.append(f"search_point[{key}]: unknown location {sp.location_id!r}")
        if sp.repeat_policy not in VALID_REPEAT_POLICIES:
            errors.append(f"search_point[{key}]: invalid repeat policy")
        if sp.repeat_policy == "staged" and sp.max_stages < 1:
            errors.append(f"search_point[{key}]: staged requires max_stages >= 1")
        if sp.check_dc < 1 or not sp.outcomes:
            errors.append(f"search_point[{key}]: invalid DC or empty outcomes")
        if sp.repeat_policy == "once" and not sp.completion_fact_id:
            errors.append(f"search_point[{key}]: once requires completion_fact_id")
        if sp.completion_fact_id:
            definition = fact_defs.get(sp.completion_fact_id)
            if definition is None:
                errors.append(f"search_point[{key}]: unknown completion fact {sp.completion_fact_id!r}")
            else:
                try:
                    definition._validate_value(sp.completion_value, context="completion")
                except (TypeError, ValueError) as exc:
                    errors.append(f"search_point[{key}]: invalid completion value: {exc}")
        for i, cond in enumerate(sp.visible_conditions):
            _condition_refs(cond, errors, f"search_point[{key}].visible[{i}]", fact_defs)
        for outcome in sp.outcomes:
            ctx = f"search_point[{key}].outcome[{outcome.outcome_id}]"
            if outcome.outcome_type not in VALID_OUTCOME_TYPES:
                errors.append(f"{ctx}: unknown type {outcome.outcome_type!r}")
                continue
            payload = outcome.payload
            if outcome.outcome_type == "grant_item" and payload.get("item_id") not in ITEMS:
                errors.append(f"{ctx}: unknown item {payload.get('item_id')!r}")
            elif outcome.outcome_type == "grant_item":
                item = ITEMS[payload["item_id"]]
                quantity = payload.get("quantity", 1)
                if item.get("acquisition_policy") == "unique" and quantity != 1:
                    errors.append(f"{ctx}: unique item quantity must be 1")
                if sp.repeat_policy in ("daily", "unlimited"):
                    if item.get("acquisition_policy") != "repeatable":
                        errors.append(f"{ctx}: repeatable search grants unique item")
                    if not item.get("sellable") or item.get("base_value", 0) <= 0:
                        errors.append(f"{ctx}: repeatable resource must be sellable with positive base_value")
            elif outcome.outcome_type == "trigger_boss" and payload.get("enemy_id") not in ENEMIES:
                errors.append(f"{ctx}: unknown enemy {payload.get('enemy_id')!r}")
            elif outcome.outcome_type in ("set_fact", "reveal_lore"):
                fact_id = payload.get("fact_id") or payload.get("lore_fact_id")
                definition = fact_defs.get(fact_id)
                if definition is None:
                    errors.append(f"{ctx}: unknown fact {fact_id!r}")
                else:
                    try:
                        definition._validate_value(payload.get("value", True), context="outcome")
                    except (TypeError, ValueError) as exc:
                        errors.append(f"{ctx}: invalid fact value: {exc}")
            elif outcome.outcome_type == "start_encounter" and payload.get("encounter_table_id") not in ENCOUNTER_TABLES_V2:
                errors.append(f"{ctx}: unknown encounter table {payload.get('encounter_table_id')!r}")
            elif outcome.outcome_type == "advance_quest" and not (payload.get("quest_id") and payload.get("stage_id")):
                errors.append(f"{ctx}: quest_id and stage_id are required")
            elif outcome.outcome_type == "message" and not (payload.get("text") or payload.get("text_key")):
                errors.append(f"{ctx}: text or text_key is required")
            if outcome.weight <= 0:
                errors.append(f"{ctx}: weight must be positive")
            for i, cond in enumerate(outcome.conditions):
                _condition_refs(cond, errors, f"{ctx}.condition[{i}]", fact_defs)

    for table_id, table in ENCOUNTER_TABLES_V2.items():
        if table_id != table.id:
            errors.append(f"encounter_table[{table_id}]: key/id mismatch")
        if not table.entries:
            errors.append(f"encounter_table[{table_id}]: no entries")
        for entry in table.entries:
            if entry.enemy_id not in ENEMIES:
                errors.append(f"encounter_table[{table_id}]: unknown enemy {entry.enemy_id!r}")
            if entry.weight <= 0 or entry.min_level > entry.max_level:
                errors.append(f"encounter_table[{table_id}]: invalid weight/level range")
            if entry.time_of_day not in ("any", "day", "night"):
                errors.append(f"encounter_table[{table_id}]: invalid time_of_day")
            if any(not isinstance(value, str) or not value for value in entry.weather):
                errors.append(f"encounter_table[{table_id}]: invalid weather")
            for i, cond in enumerate(entry.conditions):
                _condition_refs(
                    cond, errors,
                    f"encounter_table[{table_id}].condition[{i}]", fact_defs)

    if spawn_id not in LOCATIONS_V2:
        errors.append(f"spawn location {spawn_id!r} does not exist")
    else:
        reached = {spawn_id}
        queue = deque([spawn_id])
        while queue:
            current = queue.popleft()
            for (src, dst), _route in ROUTES_V2.items():
                if src == current and dst not in reached:
                    reached.add(dst)
                    queue.append(dst)
        for loc_id in LOCATIONS_V2:
            if loc_id not in reached:
                errors.append(f"location[{loc_id}]: unreachable from {spawn_id}")
    return errors


def assert_valid_map_content() -> None:
    errors = validate_map_content()
    if errors:
        raise MapContentValidationError("Invalid map content:\n- " + "\n- ".join(errors))


__all__ = ["MapContentValidationError", "validate_map_content", "assert_valid_map_content"]
