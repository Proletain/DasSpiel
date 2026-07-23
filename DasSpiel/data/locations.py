"""Location definitions — data-driven map locations.

Spec: GameOC-MVP-Phase-NEW-1.md §9 (Batch 4)

Replaces the ad-hoc ``LOCATIONS`` dict in ``game_data.py`` for engine
logic. The legacy dict is kept for UI display until the controller is
fully migrated. New locations are added here without touching engine code.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class LocationDefinition:
    """One location on the world map."""

    id: str
    region_id: str
    name: str
    location_type: str = "town"  # town / wilderness / dungeon / landmark
    danger_rating: int = 0
    recommended_level: int = 1
    discovery_conditions: tuple[dict, ...] = field(default_factory=tuple)
    entry_conditions: tuple[dict, ...] = field(default_factory=tuple)
    facilities: tuple[str, ...] = field(default_factory=tuple)
    npc_presence_rules: tuple[dict, ...] = field(default_factory=tuple)
    search_point_ids: tuple[str, ...] = field(default_factory=tuple)
    encounter_table_ids: tuple[str, ...] = field(default_factory=tuple)
    lore_fact_ids: tuple[str, ...] = field(default_factory=tuple)
    tags: tuple[str, ...] = field(default_factory=tuple)
    # Legacy bridges — kept for one schema version so the old GameMap and
    # game_data.py code keep working while the migration completes.
    requires_key: Optional[str] = None
    boss: Optional[str] = None
    enemies: tuple[str, ...] = field(default_factory=tuple)
    safe_rest: bool = True
    camp_encounter_chance: int = 0
    search_dc: int = 12
    is_dungeon: bool = False


LOCATIONS_V2: dict[str, LocationDefinition] = {
    "village_breeze": LocationDefinition(
        id="village_breeze",
        region_id="starter_valley",
        name="微风村",
        location_type="town",
        danger_rating=0,
        recommended_level=1,
        facilities=("inn", "market", "guild"),
        safe_rest=True,
        tags=("starting", "safe"),
    ),
    "whispering_forest": LocationDefinition(
        id="whispering_forest",
        region_id="starter_valley",
        name="低语森林",
        location_type="wilderness",
        danger_rating=1,
        recommended_level=1,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=25,
        search_dc=12,
        search_point_ids=("sp.forest.wolf_tracks",),
        encounter_table_ids=("et.forest.day", "et.forest.night"),
        enemies=("giant_rat", "goblin", "forest_wolf"),
        tags=("wilderness", "forest"),
    ),
    "hill_ruins": LocationDefinition(
        id="hill_ruins",
        region_id="starter_valley",
        name="山丘遗迹",
        location_type="dungeon",
        danger_rating=2,
        recommended_level=2,
        facilities=("checkpoint",),
        safe_rest=False,
        camp_encounter_chance=45,
        search_dc=15,
        is_dungeon=True,
        requires_key="ruin_key",
        boss="ruin_guardian",
        enemies=("skeleton",),
        search_point_ids=("sp.ruins.altar", "sp.hill_ruins.mural"),
        encounter_table_ids=("et.ruins.day", "et.ruins.night"),
        # Either the search outcome has unlocked the entrance fact, or the
        # player already carries the physical key (old saves / debug setup).
        entry_conditions=({
            "any": [
                {"fact": "location.hill_ruins.entrance_unlocked", "op": "eq", "value": True},
                {"item": "ruin_key", "op": "has", "quantity": 1},
            ]
        },),
        tags=("dungeon", "ruins"),
    ),
    "border_town": LocationDefinition(
        id="border_town",
        region_id="starter_valley",
        name="边塞镇",
        location_type="town",
        danger_rating=0,
        recommended_level=2,
        facilities=("inn", "market", "guild", "brothel"),
        safe_rest=True,
        encounter_table_ids=("et.plains.day", "et.plains.night"),
        search_point_ids=("sp.border.garrison_rumors",),
        tags=("town", "border"),
    ),
    "whispering_forest_deep": LocationDefinition(
        id="whispering_forest_deep",
        region_id="starter_valley",
        name="低语森林深处",
        location_type="wilderness",
        danger_rating=2,
        recommended_level=2,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=35,
        search_dc=14,
        search_point_ids=("sp.forest.ruin_key", "sp.forest_deep.elven_cache"),
        encounter_table_ids=("et.forest_deep.day", "et.forest_deep.night"),
        enemies=("forest_wolf", "goblin_shaman"),
        tags=("wilderness", "forest", "deep"),
    ),
    "eastern_road": LocationDefinition(
        id="eastern_road",
        region_id="starter_valley",
        name="东大道",
        location_type="wilderness",
        danger_rating=2,
        recommended_level=3,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=40,
        encounter_table_ids=("et.eastern_road.day", "et.eastern_road.night"),
        enemies=("bandit", "goblin", "forest_wolf"),
        search_point_ids=("sp.eastern_road.deserter_camp",),
        tags=("road", "frontier"),
    ),
    # ═══════════════════════════════════════════════
    # 格尔海姆领土
    # ═══════════════════════════════════════════════
    "iron_fortress": LocationDefinition(
        id="iron_fortress",
        region_id="gerheim",
        name="铁之要塞",
        location_type="dungeon",
        danger_rating=3,
        recommended_level=5,
        facilities=("checkpoint",),
        safe_rest=False,
        camp_encounter_chance=50,
        search_dc=16,
        is_dungeon=True,
        boss="fortress_commander",
        enemies=("gerheim_soldier", "blood_sacrifice_priest"),
        encounter_table_ids=("et.fortress.day", "et.fortress.night"),
        tags=("dungeon", "fortress", "gerheim"),
    ),
    "gerheim_capital": LocationDefinition(
        id="gerheim_capital",
        region_id="gerheim",
        name="格尔海姆王都",
        location_type="town",
        danger_rating=0,
        recommended_level=6,
        facilities=("inn", "market", "guild", "brothel"),
        safe_rest=True,
        encounter_table_ids=(),  # safe in town
        tags=("town", "capital", "gerheim"),
    ),
    "battlefield_ruins": LocationDefinition(
        id="battlefield_ruins",
        region_id="gerheim",
        name="战场遗址",
        location_type="dungeon",
        danger_rating=4,
        recommended_level=7,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=60,
        search_dc=18,
        is_dungeon=True,
        boss="general_remnant",
        enemies=("skeletal_soldier", "war_ghost", "resentment_crystal"),
        encounter_table_ids=("et.battlefield.day", "et.battlefield.night"),
        search_point_ids=("sp.battlefield_ruins.general_relic",),
        tags=("dungeon", "battlefield", "gerheim"),
    ),
    # ═══════════════════════════════════════════════
    "tear_plain": LocationDefinition(
        id="tear_plain",
        region_id="alvea",
        name="涕泪平原",
        location_type="wilderness",
        danger_rating=3,
        recommended_level=4,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=40,
        search_dc=15,
        enemies=("alvea_soldier_ghost", "wandering_soul"),
        search_point_ids=("sp.tear_plain.dry_well",),
        encounter_table_ids=("et.tear_plain.day", "et.tear_plain.night"),
        tags=("wilderness", "plain", "alvea"),
    ),
    "alvea_remnant_village": LocationDefinition(
        id="alvea_remnant_village",
        region_id="alvea",
        name="阿尔维娅残村",
        location_type="town",
        danger_rating=0,
        recommended_level=4,
        facilities=("inn", "market"),
        safe_rest=True,
        tags=("town", "remnant", "alvea"),
    ),
    "elf_exodus_path": LocationDefinition(
        id="elf_exodus_path",
        region_id="alvea",
        name="精灵逃亡之路",
        location_type="wilderness",
        danger_rating=3,
        recommended_level=5,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=45,
        search_dc=16,
        enemies=("elf_wraith", "slave_hunter"),
        encounter_table_ids=("et.exodus_path.day", "et.exodus_path.night"),
        tags=("wilderness", "path", "alvea"),
    ),
    "mirror_lake": LocationDefinition(
        id="mirror_lake",
        region_id="alvea",
        name="镜湖",
        location_type="wilderness",
        danger_rating=3,
        recommended_level=5,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=35,
        search_dc=17,
        enemies=("water_specter", "drowned_soul"),
        encounter_table_ids=("et.mirror_lake.day", "et.mirror_lake.night"),
        search_point_ids=("sp.mirror_lake.reflection",),
        tags=("wilderness", "lake", "alvea"),
    ),
    "flesh_cavern": LocationDefinition(
        id="flesh_cavern",
        region_id="alvea",
        name="血肉之窟",
        location_type="dungeon",
        danger_rating=4,
        recommended_level=8,
        facilities=("checkpoint",),
        safe_rest=False,
        camp_encounter_chance=70,
        search_dc=20,
        is_dungeon=True,
        boss="flesh_cavern_boss",
        enemies=("flesh_monster", "living_trap", "crawling_flesh"),
        encounter_table_ids=("et.flesh_cavern.day", "et.flesh_cavern.night"),
        search_point_ids=("sp.flesh_cavern.core_chamber",),
        tags=("dungeon", "flesh", "alvea"),
    ),
    # ═══════════════════════════════════════════════
    # 精灵圣域
    # ═══════════════════════════════════════════════
    "healing_forest": LocationDefinition(
        id="healing_forest",
        region_id="elf_sanctuary",
        name="治愈森林",
        location_type="wilderness",
        danger_rating=3,
        recommended_level=6,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=35,
        search_dc=16,
        enemies=("corrupted_plant", "undead_herbalist"),
        encounter_table_ids=("et.healing_forest.day", "et.healing_forest.night"),
        tags=("wilderness", "forest", "elf"),
    ),
    "elf_ruins": LocationDefinition(
        id="elf_ruins",
        region_id="elf_sanctuary",
        name="精灵废墟",
        location_type="dungeon",
        danger_rating=4,
        recommended_level=7,
        facilities=("checkpoint",),
        safe_rest=False,
        camp_encounter_chance=50,
        search_dc=18,
        is_dungeon=True,
        boss="elf_guardian_golem",
        enemies=("guardian_golem", "elf_wraith"),
        encounter_table_ids=("et.elf_ruins.day", "et.elf_ruins.night"),
        tags=("dungeon", "ruins", "elf"),
    ),
    "world_tree_wreck": LocationDefinition(
        id="world_tree_wreck",
        region_id="elf_sanctuary",
        name="世界树遗骸",
        location_type="landmark",
        danger_rating=5,
        recommended_level=9,
        facilities=("camp",),
        safe_rest=False,
        camp_encounter_chance=65,
        search_dc=20,
        enemies=("dark_magic_beast", "root_crawler", "void_specter"),
        encounter_table_ids=("et.world_tree.day", "et.world_tree.night"),
        tags=("landmark", "world_tree", "elf"),
    ),
}


def get_location(loc_id: str) -> LocationDefinition | None:
    return LOCATIONS_V2.get(loc_id)


__all__ = ["LocationDefinition", "LOCATIONS_V2", "get_location"]
