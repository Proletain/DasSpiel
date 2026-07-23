"""Route definitions — edges between locations.

Spec: GameOC-MVP-Phase-NEW-1.md §9 (Batch 4)

Routes are directed edges. A ``bidirectional=True`` route automatically
generates the reverse edge so authors don't have to write both directions.
The legacy ``MAP_CONNECTIONS`` dict is kept for one schema version.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class RouteDefinition:
    id: str
    from_id: str
    to_id: str
    direction_label: str = ""
    minutes: int = 60
    energy_cost: Optional[int] = None  # None = auto-compute from minutes
    entry_conditions: tuple[dict, ...] = field(default_factory=tuple)
    day_encounter_table: Optional[str] = None
    night_encounter_table: Optional[str] = None
    bidirectional: bool = True
    day_encounter_chance: int = 0
    night_encounter_chance: int = 0


# Each route is authored once; bidirectional routes auto-expand to two
# directed edges at registration time.
_ROUTE_DEFS: list[RouteDefinition] = [
    # ── 微风谷地内部 ──
    RouteDefinition(
        id="route.village_to_forest",
        from_id="village_breeze", to_id="whispering_forest",
        direction_label="北", minutes=60,
        day_encounter_chance=20, night_encounter_chance=35,
        day_encounter_table="et.forest.day", night_encounter_table="et.forest.night",
    ),
    RouteDefinition(
        id="route.village_to_border",
        from_id="village_breeze", to_id="border_town",
        direction_label="东", minutes=180,
        day_encounter_chance=10, night_encounter_chance=20,
        day_encounter_table="et.plains.day", night_encounter_table="et.plains.night",
    ),
    RouteDefinition(
        id="route.forest_to_deep",
        from_id="whispering_forest", to_id="whispering_forest_deep",
        direction_label="北", minutes=60,
        day_encounter_chance=25, night_encounter_chance=40,
        day_encounter_table="et.forest_deep.day", night_encounter_table="et.forest_deep.night",
    ),
    RouteDefinition(
        id="route.deep_to_ruins",
        from_id="whispering_forest_deep", to_id="hill_ruins",
        direction_label="北", minutes=60,
        day_encounter_chance=30, night_encounter_chance=45,
        day_encounter_table="et.ruins.day", night_encounter_table="et.ruins.night",
    ),
    RouteDefinition(
        id="route.border_to_eastern",
        from_id="border_town", to_id="eastern_road",
        direction_label="东北", minutes=120,
        day_encounter_chance=25, night_encounter_chance=35,
        day_encounter_table="et.eastern_road.day", night_encounter_table="et.eastern_road.night",
    ),
    # ── 格尔海姆线 ──
    RouteDefinition(
        id="route.eastern_to_fortress",
        from_id="eastern_road", to_id="iron_fortress",
        direction_label="东北", minutes=180,
        day_encounter_chance=30, night_encounter_chance=45,
        day_encounter_table="et.eastern_road.day", night_encounter_table="et.eastern_road.night",
    ),
    RouteDefinition(
        id="route.fortress_to_capital",
        from_id="iron_fortress", to_id="gerheim_capital",
        direction_label="东北", minutes=90,
        day_encounter_chance=15, night_encounter_chance=25,
    ),
    RouteDefinition(
        id="route.fortress_to_battlefield",
        from_id="iron_fortress", to_id="battlefield_ruins",
        direction_label="西北", minutes=120,
        day_encounter_chance=35, night_encounter_chance=50,
        day_encounter_table="et.battlefield.day", night_encounter_table="et.battlefield.night",
    ),
    RouteDefinition(
        id="route.capital_to_battlefield",
        from_id="gerheim_capital", to_id="battlefield_ruins",
        direction_label="东北", minutes=120,
        day_encounter_chance=25, night_encounter_chance=40,
        day_encounter_table="et.battlefield.day", night_encounter_table="et.battlefield.night",
    ),
    # ── 阿尔维娅线 ──
    RouteDefinition(
        id="route.forest_to_tear",
        from_id="whispering_forest", to_id="tear_plain",
        direction_label="西", minutes=90,
        day_encounter_chance=25, night_encounter_chance=35,
        day_encounter_table="et.tear_plain.day", night_encounter_table="et.tear_plain.night",
    ),
    RouteDefinition(
        id="route.tear_to_remnant",
        from_id="tear_plain", to_id="alvea_remnant_village",
        direction_label="西", minutes=120,
        day_encounter_chance=20, night_encounter_chance=30,
        day_encounter_table="et.tear_plain.day", night_encounter_table="et.tear_plain.night",
    ),
    RouteDefinition(
        id="route.remnant_to_exodus",
        from_id="alvea_remnant_village", to_id="elf_exodus_path",
        direction_label="西", minutes=90,
        day_encounter_chance=25, night_encounter_chance=40,
        day_encounter_table="et.exodus_path.day", night_encounter_table="et.exodus_path.night",
    ),
    RouteDefinition(
        id="route.exodus_to_lake",
        from_id="elf_exodus_path", to_id="mirror_lake",
        direction_label="南", minutes=60,
        day_encounter_chance=25, night_encounter_chance=35,
        day_encounter_table="et.mirror_lake.day", night_encounter_table="et.mirror_lake.night",
    ),
    RouteDefinition(
        id="route.exodus_to_flesh",
        from_id="elf_exodus_path", to_id="flesh_cavern",
        direction_label="西", minutes=180,
        day_encounter_chance=40, night_encounter_chance=60,
        day_encounter_table="et.flesh_cavern.day", night_encounter_table="et.flesh_cavern.night",
    ),
    RouteDefinition(
        id="route.lake_to_flesh",
        from_id="mirror_lake", to_id="flesh_cavern",
        direction_label="西南", minutes=120,
        day_encounter_chance=35, night_encounter_chance=50,
        day_encounter_table="et.flesh_cavern.day", night_encounter_table="et.flesh_cavern.night",
    ),
    # ── 精灵圣域线 ──
    RouteDefinition(
        id="route.ruins_to_healing",
        from_id="hill_ruins", to_id="healing_forest",
        direction_label="北", minutes=120,
        day_encounter_chance=30, night_encounter_chance=45,
        day_encounter_table="et.healing_forest.day", night_encounter_table="et.healing_forest.night",
    ),
    RouteDefinition(
        id="route.healing_to_elf_ruins",
        from_id="healing_forest", to_id="elf_ruins",
        direction_label="北", minutes=180,
        day_encounter_chance=35, night_encounter_chance=50,
        day_encounter_table="et.elf_ruins.day", night_encounter_table="et.elf_ruins.night",
    ),
    RouteDefinition(
        id="route.elf_ruins_to_tree",
        from_id="elf_ruins", to_id="world_tree_wreck",
        direction_label="北", minutes=60,
        day_encounter_chance=40, night_encounter_chance=55,
        day_encounter_table="et.world_tree.day", night_encounter_table="et.world_tree.night",
    ),
    # ── 跨区域长途路线 ──
    RouteDefinition(
        id="route.tree_to_battlefield",
        from_id="world_tree_wreck", to_id="battlefield_ruins",
        direction_label="东", minutes=240,
        day_encounter_chance=40, night_encounter_chance=60,
        day_encounter_table="et.battlefield.day", night_encounter_table="et.battlefield.night",
    ),
    RouteDefinition(
        id="route.tree_to_lake",
        from_id="world_tree_wreck", to_id="mirror_lake",
        direction_label="东", minutes=180,
        day_encounter_chance=35, night_encounter_chance=50,
        day_encounter_table="et.mirror_lake.day", night_encounter_table="et.mirror_lake.night",
    ),
    RouteDefinition(
        id="route.border_to_remnant",
        from_id="border_town", to_id="alvea_remnant_village",
        direction_label="西", minutes=360,
        day_encounter_chance=15, night_encounter_chance=30,
        day_encounter_table="et.plains.day", night_encounter_table="et.plains.night",
    ),
    RouteDefinition(
        id="route.capital_to_flesh",
        from_id="gerheim_capital", to_id="flesh_cavern",
        direction_label="西", minutes=480,
        day_encounter_chance=40, night_encounter_chance=60,
        day_encounter_table="et.flesh_cavern.day", night_encounter_table="et.flesh_cavern.night",
    ),
    RouteDefinition(
        id="route.fortress_to_elf_ruins",
        from_id="iron_fortress", to_id="elf_ruins",
        direction_label="西", minutes=300,
        day_encounter_chance=35, night_encounter_chance=50,
        day_encounter_table="et.elf_ruins.day", night_encounter_table="et.elf_ruins.night",
    ),
]


def _build_route_index() -> dict[tuple[str, str], RouteDefinition]:
    """Expand bidirectional routes into directed edges."""
    index: dict[tuple[str, str], RouteDefinition] = {}
    for r in _ROUTE_DEFS:
        index[(r.from_id, r.to_id)] = r
        if r.bidirectional:
            reverse_id = r.id + ".reverse"
            reverse = RouteDefinition(
                id=reverse_id,
                from_id=r.to_id, to_id=r.from_id,
                direction_label=_opposite_direction(r.direction_label),
                minutes=r.minutes,
                energy_cost=r.energy_cost,
                entry_conditions=r.entry_conditions,
                day_encounter_table=r.day_encounter_table,
                night_encounter_table=r.night_encounter_table,
                bidirectional=False,  # prevent infinite recursion
                day_encounter_chance=r.day_encounter_chance,
                night_encounter_chance=r.night_encounter_chance,
            )
            index[(r.to_id, r.from_id)] = reverse
    return index


def _opposite_direction(label: str) -> str:
    opposites = {"北": "南", "南": "北", "东": "西", "西": "东",
                 "东北": "西南", "西南": "东北", "东南": "西北", "西北": "东南"}
    return opposites.get(label, label)


ROUTES_V2: dict[tuple[str, str], RouteDefinition] = _build_route_index()


def get_route(from_id: str, to_id: str) -> RouteDefinition | None:
    return ROUTES_V2.get((from_id, to_id))


def routes_from(loc_id: str) -> list[RouteDefinition]:
    return [r for (src, _dst), r in ROUTES_V2.items() if src == loc_id]


__all__ = ["RouteDefinition", "ROUTES_V2", "get_route", "routes_from"]
