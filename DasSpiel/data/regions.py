"""Region definitions — top-level map areas.

Spec: GameOC-MVP-Phase-NEW-1.md §9 (Batch 4)
"""
from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RegionDefinition:
    id: str
    name: str
    description: str = ""
    location_ids: tuple[str, ...] = field(default_factory=tuple)


REGIONS: dict[str, RegionDefinition] = {
    "starter_valley": RegionDefinition(
        id="starter_valley",
        name="微风谷地",
        description="起始村与周边野外区域。",
        location_ids=("village_breeze", "whispering_forest", "whispering_forest_deep",
                      "hill_ruins", "border_town", "eastern_road"),
    ),
    "gerheim": RegionDefinition(
        id="gerheim",
        name="格尔海姆领土",
        description="矛之家·东方的铁血王国。铁与血的土地，黑魔法气息浓厚。",
        location_ids=("iron_fortress", "gerheim_capital", "battlefield_ruins"),
    ),
    "alvea": RegionDefinition(
        id="alvea",
        name="阿尔维娅废墟",
        description="永哭之地·被背叛的精灵盟友。满目疮痍，怨恨弥漫。",
        location_ids=("tear_plain", "alvea_remnant_village", "elf_exodus_path",
                      "mirror_lake", "flesh_cavern"),
    ),
    "elf_sanctuary": RegionDefinition(
        id="elf_sanctuary",
        name="精灵圣域",
        description="大陆心脏。世界树的遗骸矗立于此，魔力的起点与终点。",
        location_ids=("healing_forest", "elf_ruins", "world_tree_wreck"),
    ),
}


__all__ = ["RegionDefinition", "REGIONS"]
