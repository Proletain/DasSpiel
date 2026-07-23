"""Data-driven world map, routes, search points and encounters."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import ceil
from typing import Any, Optional

from .random import GameRandom
from ..data.locations import LOCATIONS_V2, LocationDefinition, get_location
from ..data.routes import RouteDefinition, get_route, routes_from
from ..data.search_points import (
    SearchPointDefinition,
    search_points_for_location,
)
from ..data.encounter_tables import select_encounter


@dataclass
class SearchAttempt:
    """Pure rules result returned by :meth:`GameMap.search_area`.

    Outcomes are still declarative at this boundary.  ``GameState`` applies
    them and publishes DomainEvents, so map data never needs a location-ID
    branch in the action layer.
    """

    success: bool
    message: str
    attempted: bool = False
    search_point_id: str = ""
    roll: Optional[int] = None
    total: Optional[int] = None
    dc: Optional[int] = None
    outcomes: list[dict[str, Any]] = field(default_factory=list)

    def check_result(self) -> dict:
        if self.roll is None:
            return {}
        return {
            "roll": self.roll,
            "total": self.total,
            "dc": self.dc,
            "success": self.success,
        }


class Location:
    """Runtime view of a :class:`LocationDefinition`."""

    def __init__(self, loc_id: str):
        data = get_location(loc_id)
        if data is None:
            raise KeyError(f"Unknown V2 location id: {loc_id!r}")
        self.definition: LocationDefinition = data
        self.id = data.id
        self.name = data.name
        self.region_id = data.region_id
        self.location_type = data.location_type
        # Compatibility property names used by the existing UI/services.
        self.danger = data.danger_rating
        self.facilities = list(data.facilities)
        self.recommended_level = data.recommended_level
        self.safe_rest = data.safe_rest
        self.camp_encounter_chance = data.camp_encounter_chance
        self.search_dc = data.search_dc
        self.is_dungeon = data.is_dungeon
        self.requires_key = data.requires_key
        self.boss = data.boss
        self.enemies = list(data.enemies)

    def has_facility(self, facility: str) -> bool:
        return facility in self.facilities

    def to_dict(self) -> dict:
        return {"id": self.id}

    @classmethod
    def from_dict(cls, d: dict) -> "Location":
        return cls(d["id"])


class GameMap:
    """Map runtime whose rule authority is the Phase NEW-1 V2 registries."""

    def __init__(self, rng: GameRandom, world_facts=None):
        self.rng = rng
        self.world_facts = world_facts
        self.current_location: Optional[Location] = None
        self.visited: set[str] = set()
        # Read-only compatibility bridge for old saves. New search completion
        # state is written to WorldFactStore, never to this dict.
        self.discovered_flags: dict[str, bool] = {}
        self.search_progress: dict[str, dict[str, Any]] = {}

    def bind_world_facts(self, world_facts) -> None:
        self.world_facts = world_facts

    def set_location(self, loc_id: str):
        self.current_location = Location(loc_id)
        self.visited.add(loc_id)

    # ------------------------------------------------------------------
    # Declarative conditions
    # ------------------------------------------------------------------

    def conditions_met(self, conditions, character=None) -> bool:
        """Evaluate the small content-condition subset needed by map data.

        Fact conditions accept both the author-friendly flat form
        ``{fact, op, value}`` and WorldFactStore's canonical form
        ``{eq: {fact, value}}``. Item ownership is map-entry specific and is
        evaluated against the character inventory.
        """
        if not conditions:
            return True
        if isinstance(conditions, (tuple, list)):
            return all(self._condition_met(c, character) for c in conditions)
        return self._condition_met(conditions, character)

    def _condition_met(self, cond, character=None) -> bool:
        if not isinstance(cond, dict):
            return False
        if "all" in cond:
            return all(self._condition_met(c, character) for c in cond["all"])
        if "any" in cond:
            return any(self._condition_met(c, character) for c in cond["any"])
        if "not" in cond:
            return not self._condition_met(cond["not"], character)
        if "item" in cond:
            if character is None:
                return False
            op = cond.get("op", "has")
            qty = cond.get("quantity", 1)
            has_item = character.has_item(cond["item"], qty)
            return has_item if op == "has" else not has_item
        if "fact" in cond:
            if self.world_facts is None:
                return False
            op = cond.get("op", "eq")
            canonical = {op: {"fact": cond["fact"], "value": cond.get("value")}}
            return self.world_facts.matches(canonical)
        # Already in WorldFactStore canonical form.
        if self.world_facts is not None:
            return self.world_facts.matches(cond)
        return False

    def condition_reason(self, conditions, character=None) -> str:
        """Return a concise player-facing reason for the first failed rule."""
        if not conditions:
            return ""
        seq = conditions if isinstance(conditions, (tuple, list)) else (conditions,)
        for cond in seq:
            if self._condition_met(cond, character):
                continue
            if isinstance(cond, dict) and "item" in cond:
                from ..data.game_data import ITEMS
                item_id = cond["item"]
                return f"需要 {ITEMS.get(item_id, {}).get('name', item_id)}"
            if isinstance(cond, dict) and "any" in cond:
                item_conditions = [c for c in cond["any"] if isinstance(c, dict) and "item" in c]
                if item_conditions:
                    from ..data.game_data import ITEMS
                    item_id = item_conditions[0]["item"]
                    return f"需要 {ITEMS.get(item_id, {}).get('name', item_id)}或满足解锁条件"
            return "尚未满足开放条件"
        return ""

    # ------------------------------------------------------------------
    # Routes and travel
    # ------------------------------------------------------------------

    @staticmethod
    def route_energy_cost(route: RouteDefinition) -> int:
        return route.energy_cost if route.energy_cost is not None else ceil(route.minutes / 60) * 5

    def get_connections(self, character=None, include_locked: bool = True) -> list[dict]:
        """Return visible V2 routes from the current location.

        Discovery conditions hide a destination. Entry conditions keep it in
        the list with a lock reason so display and execution share one source.
        """
        if self.current_location is None:
            return []
        connections: list[dict] = []
        for route in routes_from(self.current_location.id):
            dest = get_location(route.to_id)
            if dest is None:
                continue
            if not self.conditions_met(dest.discovery_conditions, character):
                continue
            route_ok = self.conditions_met(route.entry_conditions, character)
            dest_ok = self.conditions_met(dest.entry_conditions, character)
            locked = not (route_ok and dest_ok)
            if locked and not include_locked:
                continue
            lock_reason = ""
            if not route_ok:
                lock_reason = self.condition_reason(route.entry_conditions, character)
            elif not dest_ok:
                lock_reason = self.condition_reason(dest.entry_conditions, character)
            connections.append({
                "location_id": dest.id,
                "name": dest.name,
                "direction": route.direction_label,
                "minutes": route.minutes,
                "energy_cost": self.route_energy_cost(route),
                "danger": dest.danger_rating,
                "recommended_level": dest.recommended_level,
                "route_id": route.id,
                "from_id": route.from_id,
                "locked": locked,
                "lock_reason": lock_reason,
            })
        return connections

    def travel_to(self, dest_id: str, is_night: bool, character=None,
                  weather: str = "clear") -> tuple[bool, str, bool, Optional[str]]:
        """Resolve one V2 route traversal and optional encounter."""
        if self.current_location is None:
            return False, "当前地点无效", False, None
        route = get_route(self.current_location.id, dest_id)
        dest = get_location(dest_id)
        if route is None or dest is None:
            return False, f"无法从 {self.current_location.name} 前往该地点", False, None
        if not self.conditions_met(route.entry_conditions, character):
            return False, self.condition_reason(route.entry_conditions, character), False, None
        if not self.conditions_met(dest.entry_conditions, character):
            return False, self.condition_reason(dest.entry_conditions, character), False, None

        encounter_chance = route.night_encounter_chance if is_night else route.day_encounter_chance
        encounter_table_id = route.night_encounter_table if is_night else route.day_encounter_table
        has_encounter = self.rng.chance(encounter_chance)
        encounter_enemy = None
        if has_encounter and encounter_table_id:
            encounter_enemy = select_encounter(
                encounter_table_id, is_night, self.rng,
                actor_level=getattr(character, "level", 1),
                world_facts=self.world_facts, weather=weather)
        # A table with no eligible entry means no encounter, regardless of the
        # initial chance roll. This avoids falling back to unrelated enemies.
        has_encounter = encounter_enemy is not None

        self.set_location(dest_id)
        msg = f"花费 {route.minutes} 分钟，到达了 {dest.name}"
        return True, msg, has_encounter, encounter_enemy

    # ------------------------------------------------------------------
    # Search points
    # ------------------------------------------------------------------

    def available_search_points(self, character=None, include_completed: bool = False,
                                current_day: int | None = None) -> list[dict]:
        if self.current_location is None:
            return []
        result: list[dict] = []
        for sp in search_points_for_location(self.current_location.id):
            if not self.conditions_met(sp.visible_conditions, character):
                continue
            completed = self._search_point_completed(sp, current_day)
            if completed and not include_completed:
                continue
            result.append({
                "id": sp.id,
                "description": sp.description,
                "attribute": sp.check_attribute,
                "dc": sp.check_dc,
                "repeat_policy": sp.repeat_policy,
                "completed": completed,
            })
        return result

    def _search_point_completed(self, sp: SearchPointDefinition,
                                current_day: int | None = None) -> bool:
        progress = self.search_progress.get(sp.id, {})
        if progress.get("failure_locked"):
            return True
        if sp.repeat_policy == "daily":
            return (current_day is not None
                    and progress.get("last_success_day") == current_day)
        if sp.repeat_policy == "staged":
            return progress.get("successes", 0) >= sp.max_stages
        if sp.repeat_policy != "once" or not sp.completion_fact_id:
            return False
        if self.world_facts is not None and self.world_facts.has(sp.completion_fact_id):
            return self.world_facts.get(sp.completion_fact_id) == sp.completion_value
        # Old-save read bridge only; new writes never touch discovered_flags.
        legacy_key = f"{sp.location_id}_forest_searched"
        return bool(self.discovered_flags.get(legacy_key, False))

    def record_search_attempt(self, search_point_id: str, *, success: bool,
                              day: int) -> None:
        """Commit repeat-policy state after the action has passed preflight."""
        sp = next((item for item in search_points_for_location(
            self.current_location.id if self.current_location else "")
            if item.id == search_point_id), None)
        if sp is None:
            return
        progress = self.search_progress.setdefault(search_point_id, {
            "attempts": 0, "successes": 0,
        })
        progress["attempts"] += 1
        progress["last_attempt_day"] = day
        if success:
            progress["successes"] += 1
            progress["last_success_day"] = day
        elif not sp.retry_on_failure:
            progress["failure_locked"] = True

    def search_area(self, character, search_point_id: str | None = None,
                    current_day: int | None = None) -> SearchAttempt:
        if self.current_location is None:
            return SearchAttempt(False, "当前地点无效")
        visible = [
            sp for sp in search_points_for_location(self.current_location.id)
            if self.conditions_met(sp.visible_conditions, character)
        ]
        if not visible:
            return SearchAttempt(False, "此处没有什么可搜索的")

        if search_point_id:
            selected = next((sp for sp in visible if sp.id == search_point_id), None)
            if selected is None:
                return SearchAttempt(False, "该搜索点当前不可用")
        elif len(visible) == 1:
            selected = visible[0]
        else:
            return SearchAttempt(False, "请选择要搜索的位置")

        if self._search_point_completed(selected, current_day):
            return SearchAttempt(
                False, "这里已经搜索过了，没有新发现",
                search_point_id=selected.id,
            )

        # Batch 5: unified CheckResolver
        from ..engine.checks import resolve_check
        attr_mod = getattr(character.attrs, f"{selected.check_attribute}_mod", 0)
        extra = character.stat_check_penalty()
        if character.race == "beastkin":
            extra += 1
        result = resolve_check(
            self.rng, attr_mod, selected.check_dc, extra_bonus=extra,
        )

        if result["outcome"] == "failure":
            return SearchAttempt(
                False,
                f"搜索失败（骰 {result['chosen']}+修正 {result['total'] - result['chosen']}={result['total']}，DC {selected.check_dc}）。没有发现任何东西",
                attempted=True,
                search_point_id=selected.id,
                roll=result["chosen"],
                total=result["total"],
                dc=selected.check_dc,
            )

        outcomes = [
            {
                "outcome_id": o.outcome_id,
                "type": o.outcome_type,
                "payload": dict(o.payload),
            }
            for o in selected.outcomes
            if self.conditions_met(o.conditions, character)
        ]
        if selected.repeat_policy == "once" and selected.completion_fact_id:
            outcomes.append({
                "outcome_id": f"{selected.id}.completion",
                "type": "set_fact",
                "payload": {
                    "fact_id": selected.completion_fact_id,
                    "value": selected.completion_value,
                },
            })
        return SearchAttempt(
            True,
            f"搜索成功（骰 {result['chosen']}+修正 {result['total'] - result['chosen']}={result['total']}，DC {selected.check_dc}）！{selected.description}",
            attempted=True,
            search_point_id=selected.id,
            roll=result["chosen"],
            total=result["total"],
            dc=selected.check_dc,
            outcomes=outcomes,
        )

    def to_dict(self) -> dict:
        return {
            "current_location": self.current_location.id if self.current_location else "village_breeze",
            "visited": sorted(self.visited),
            "discovered_flags": self.discovered_flags.copy(),
            "search_progress": {
                key: value.copy() for key, value in self.search_progress.items()
            },
        }

    @classmethod
    def from_dict(cls, d: dict, rng: GameRandom, world_facts=None) -> "GameMap":
        gm = cls(rng, world_facts)
        loc_id = d.get("current_location", "village_breeze")
        gm.set_location(loc_id)
        gm.visited = set(d.get("visited", [loc_id]))
        gm.discovered_flags = d.get("discovered_flags", {})
        gm.search_progress = {
            key: value.copy()
            for key, value in d.get("search_progress", {}).items()
        }
        return gm


__all__ = ["Location", "GameMap", "SearchAttempt"]
