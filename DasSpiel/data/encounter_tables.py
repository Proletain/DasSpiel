"""Encounter table definitions — weighted enemy selection.

Spec: GameOC-MVP-Phase-NEW-1.md §9.3 (Batch 4)

Each table has weighted entries with day/night and condition filters.
Preview does not consume RNG; only actual travel/search commits roll.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class EncounterEntry:
    enemy_id: str
    weight: int = 1
    min_level: int = 1
    max_level: int = 99
    conditions: tuple[dict, ...] = field(default_factory=tuple)
    time_of_day: str = "any"  # day / night / any
    weather: tuple[str, ...] = field(default_factory=tuple)  # empty = any


@dataclass(frozen=True)
class EncounterTable:
    id: str
    entries: tuple[EncounterEntry, ...] = field(default_factory=tuple)
    # If no entry matches, return "no encounter" (never a fuzzy fallback).
    fallback: str = "none"  # "none" — always explicit


ENCOUNTER_TABLES_V2: dict[str, EncounterTable] = {
    "et.forest.day": EncounterTable(
        id="et.forest.day",
        entries=(
            EncounterEntry(enemy_id="giant_rat", weight=40, time_of_day="day"),
            EncounterEntry(enemy_id="goblin", weight=35, time_of_day="day"),
            EncounterEntry(enemy_id="forest_wolf", weight=25, time_of_day="day"),
        ),
    ),
    "et.forest.night": EncounterTable(
        id="et.forest.night",
        entries=(
            EncounterEntry(enemy_id="goblin", weight=45, time_of_day="night"),
            EncounterEntry(enemy_id="forest_wolf", weight=40, time_of_day="night"),
            EncounterEntry(enemy_id="giant_rat", weight=15, time_of_day="night"),
        ),
    ),
    "et.ruins.day": EncounterTable(
        id="et.ruins.day",
        entries=(
            EncounterEntry(enemy_id="skeleton", weight=100, time_of_day="day"),
        ),
    ),
    "et.ruins.night": EncounterTable(
        id="et.ruins.night",
        entries=(
            EncounterEntry(enemy_id="skeleton", weight=100, time_of_day="night"),
        ),
    ),
    "et.forest_deep.day": EncounterTable(
        id="et.forest_deep.day",
        entries=(
            EncounterEntry(enemy_id="forest_wolf", weight=40, time_of_day="day"),
            EncounterEntry(enemy_id="goblin", weight=35, time_of_day="day"),
            EncounterEntry(enemy_id="goblin_shaman", weight=25, time_of_day="day"),
        ),
    ),
    "et.forest_deep.night": EncounterTable(
        id="et.forest_deep.night",
        entries=(
            EncounterEntry(enemy_id="goblin", weight=40, time_of_day="night"),
            EncounterEntry(enemy_id="goblin_shaman", weight=30, time_of_day="night"),
            EncounterEntry(enemy_id="forest_wolf", weight=30, time_of_day="night"),
        ),
    ),
    "et.eastern_road.day": EncounterTable(
        id="et.eastern_road.day",
        entries=(
            EncounterEntry(enemy_id="goblin", weight=40, time_of_day="day"),
            EncounterEntry(enemy_id="bandit", weight=35, time_of_day="day"),
            EncounterEntry(enemy_id="forest_wolf", weight=25, time_of_day="day"),
        ),
    ),
    "et.eastern_road.night": EncounterTable(
        id="et.eastern_road.night",
        entries=(
            EncounterEntry(enemy_id="bandit", weight=45, time_of_day="night"),
            EncounterEntry(enemy_id="goblin", weight=35, time_of_day="night"),
            EncounterEntry(enemy_id="forest_wolf", weight=20, time_of_day="night"),
        ),
    ),
    "et.plains.day": EncounterTable(
        id="et.plains.day",
        entries=(
            EncounterEntry(enemy_id="giant_rat", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="goblin", weight=35, time_of_day="day"),
            EncounterEntry(enemy_id="forest_wolf", weight=15, time_of_day="day"),
        ),
    ),
    "et.plains.night": EncounterTable(
        id="et.plains.night",
        entries=(
            EncounterEntry(enemy_id="goblin", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="forest_wolf", weight=30, time_of_day="night"),
            EncounterEntry(enemy_id="giant_rat", weight=20, time_of_day="night"),
        ),
    ),
    # ── 铁之要塞 ──
    "et.fortress.day": EncounterTable(
        id="et.fortress.day",
        entries=(
            EncounterEntry(enemy_id="gerheim_soldier", weight=60, time_of_day="day"),
            EncounterEntry(enemy_id="blood_sacrifice_priest", weight=40, time_of_day="day"),
        ),
    ),
    "et.fortress.night": EncounterTable(
        id="et.fortress.night",
        entries=(
            EncounterEntry(enemy_id="gerheim_soldier", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="blood_sacrifice_priest", weight=50, time_of_day="night"),
        ),
    ),
    # ── 战场遗址 ──
    "et.battlefield.day": EncounterTable(
        id="et.battlefield.day",
        entries=(
            EncounterEntry(enemy_id="skeletal_soldier", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="war_ghost", weight=30, time_of_day="day"),
            EncounterEntry(enemy_id="resentment_crystal", weight=20, time_of_day="day"),
        ),
    ),
    "et.battlefield.night": EncounterTable(
        id="et.battlefield.night",
        entries=(
            EncounterEntry(enemy_id="war_ghost", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="skeletal_soldier", weight=30, time_of_day="night"),
            EncounterEntry(enemy_id="resentment_crystal", weight=20, time_of_day="night"),
        ),
    ),
    # ── 涕泪平原 ──
    "et.tear_plain.day": EncounterTable(
        id="et.tear_plain.day",
        entries=(
            EncounterEntry(enemy_id="alvea_soldier_ghost", weight=60, time_of_day="day"),
            EncounterEntry(enemy_id="wandering_soul", weight=40, time_of_day="day"),
        ),
    ),
    "et.tear_plain.night": EncounterTable(
        id="et.tear_plain.night",
        entries=(
            EncounterEntry(enemy_id="alvea_soldier_ghost", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="wandering_soul", weight=50, time_of_day="night"),
        ),
    ),
    # ── 精灵逃亡之路 ──
    "et.exodus_path.day": EncounterTable(
        id="et.exodus_path.day",
        entries=(
            EncounterEntry(enemy_id="elf_wraith", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="slave_hunter", weight=50, time_of_day="day"),
        ),
    ),
    "et.exodus_path.night": EncounterTable(
        id="et.exodus_path.night",
        entries=(
            EncounterEntry(enemy_id="elf_wraith", weight=60, time_of_day="night"),
            EncounterEntry(enemy_id="slave_hunter", weight=40, time_of_day="night"),
        ),
    ),
    # ── 镜湖 ──
    "et.mirror_lake.day": EncounterTable(
        id="et.mirror_lake.day",
        entries=(
            EncounterEntry(enemy_id="water_specter", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="drowned_soul", weight=50, time_of_day="day"),
        ),
    ),
    "et.mirror_lake.night": EncounterTable(
        id="et.mirror_lake.night",
        entries=(
            EncounterEntry(enemy_id="water_specter", weight=60, time_of_day="night"),
            EncounterEntry(enemy_id="drowned_soul", weight=40, time_of_day="night"),
        ),
    ),
    # ── 血肉之窟 ──
    "et.flesh_cavern.day": EncounterTable(
        id="et.flesh_cavern.day",
        entries=(
            EncounterEntry(enemy_id="flesh_monster", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="living_trap", weight=30, time_of_day="day"),
            EncounterEntry(enemy_id="crawling_flesh", weight=20, time_of_day="day"),
        ),
    ),
    "et.flesh_cavern.night": EncounterTable(
        id="et.flesh_cavern.night",
        entries=(
            EncounterEntry(enemy_id="flesh_monster", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="living_trap", weight=30, time_of_day="night"),
            EncounterEntry(enemy_id="crawling_flesh", weight=20, time_of_day="night"),
        ),
    ),
    # ── 治愈森林 ──
    "et.healing_forest.day": EncounterTable(
        id="et.healing_forest.day",
        entries=(
            EncounterEntry(enemy_id="corrupted_plant", weight=55, time_of_day="day"),
            EncounterEntry(enemy_id="undead_herbalist", weight=45, time_of_day="day"),
        ),
    ),
    "et.healing_forest.night": EncounterTable(
        id="et.healing_forest.night",
        entries=(
            EncounterEntry(enemy_id="undead_herbalist", weight=60, time_of_day="night"),
            EncounterEntry(enemy_id="corrupted_plant", weight=40, time_of_day="night"),
        ),
    ),
    # ── 精灵废墟 ──
    "et.elf_ruins.day": EncounterTable(
        id="et.elf_ruins.day",
        entries=(
            EncounterEntry(enemy_id="guardian_golem", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="elf_wraith", weight=50, time_of_day="day"),
        ),
    ),
    "et.elf_ruins.night": EncounterTable(
        id="et.elf_ruins.night",
        entries=(
            EncounterEntry(enemy_id="elf_wraith", weight=70, time_of_day="night"),
            EncounterEntry(enemy_id="guardian_golem", weight=30, time_of_day="night"),
        ),
    ),
    # ── 世界树遗骸 ──
    "et.world_tree.day": EncounterTable(
        id="et.world_tree.day",
        entries=(
            EncounterEntry(enemy_id="dark_magic_beast", weight=50, time_of_day="day"),
            EncounterEntry(enemy_id="root_crawler", weight=30, time_of_day="day"),
            EncounterEntry(enemy_id="void_specter", weight=20, time_of_day="day"),
        ),
    ),
    "et.world_tree.night": EncounterTable(
        id="et.world_tree.night",
        entries=(
            EncounterEntry(enemy_id="void_specter", weight=50, time_of_day="night"),
            EncounterEntry(enemy_id="dark_magic_beast", weight=30, time_of_day="night"),
            EncounterEntry(enemy_id="root_crawler", weight=20, time_of_day="night"),
        ),
    ),
}


def get_encounter_table(table_id: str) -> EncounterTable | None:
    return ENCOUNTER_TABLES_V2.get(table_id)


def _conditions_met(conditions, world_facts) -> bool:
    if not conditions:
        return True
    if world_facts is None:
        return False
    for condition in conditions:
        if "fact" in condition:
            op = condition.get("op", "eq")
            condition = {
                op: {"fact": condition["fact"],
                     "value": condition.get("value")}
            }
        if not world_facts.matches(condition):
            return False
    return True


def select_encounter(table_id: str, is_night: bool, rng, *,
                     actor_level: int = 1, world_facts=None,
                     weather: str = "clear") -> Optional[str]:
    """Pick one enemy_id from the table. Returns None if no encounter.

    Uses the provided rng for deterministic selection. Preview callers
    should NOT call this — they should inspect the table directly.
    """
    table = ENCOUNTER_TABLES_V2.get(table_id)
    if table is None:
        return None
    tod = "night" if is_night else "day"
    eligible = [
        e for e in table.entries
        if e.time_of_day in ("any", tod)
        and e.min_level <= actor_level <= e.max_level
        and (not e.weather or weather in e.weather)
        and _conditions_met(e.conditions, world_facts)
    ]
    if not eligible:
        return None
    total_weight = sum(e.weight for e in eligible)
    if total_weight <= 0:
        return None
    roll = rng.dice(1, total_weight)
    threshold = 0
    for entry in eligible:
        threshold += entry.weight
        if roll <= threshold:
            return entry.enemy_id
    return eligible[-1].enemy_id


__all__ = [
    "EncounterEntry", "EncounterTable", "ENCOUNTER_TABLES_V2",
    "get_encounter_table", "select_encounter",
]
