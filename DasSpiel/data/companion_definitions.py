# -*- coding: utf-8 -*-
"""Companion definitions — character cards for all romanceable companions.
Each companion has base stats, initial skills, personality tags, and
recruitment conditions.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class CompanionDefinition:
    """Static companion data — not runtime state."""
    companion_id: str
    name: str
    race: str  # "human" | "elf" | "beastkin" | "mixed"
    gender: str  # "female" | "male" | "futa"
    age: int
    height_cm: int
    bust: str  # descriptive
    body_type: list[str]  # tags e.g. ["big_breasts", "thick_thighs"]
    role: str  # "dps" | "tank" | "healer" | "controller" | "mixed"
    weapon_type: str
    description: str
    personality_tags: list[str]
    initial_skills: list[str]
    affection_skill_unlocks: dict[int, str] = field(default_factory=dict)
    # Combat stats
    base_hp: int = 30
    base_mp: int = 15
    base_ac: int = 12
    base_hit_bonus: int = 2
    damage_formula: str = "1d6"
    heal_bonus: int = 0

    @property
    def companion_type(self) -> str:
        return self.role


# ── Registry ──

COMPANION_DEFINITIONS: dict[str, CompanionDefinition] = {}

def register_companion(defn: CompanionDefinition) -> None:
    if defn.companion_id in COMPANION_DEFINITIONS:
        raise ValueError(f"Duplicate companion: {defn.companion_id}")
    COMPANION_DEFINITIONS[defn.companion_id] = defn


# ═══════════════════════════════════════════════
# ① 狼娘
# ═══════════════════════════════════════════════
register_companion(CompanionDefinition(
    companion_id="wolf_girl",
    name="薇洛",
    race="beastkin",
    gender="female",
    age=19,
    height_cm=158,
    bust="normal (B)",
    body_type=["slim", "toned"],
    role="dps",
    weapon_type="claw/dagger",
    description="在野外被狼群养大的亚人种少女。高速近战输出，高闪避多段连击。",
    personality_tags=["wild", "feral", "loyal", "possessive"],
    initial_skills=["claw_attack", "howl", "scent_track"],
    affection_skill_unlocks={
        40: "moon_frenzy",
        60: "guard_instinct",
        80: "bond_strike",
    },
    base_hp=35,
    base_mp=10,
    base_ac=14,
    base_hit_bonus=4,
    damage_formula="1d6+2",
))

# ═══════════════════════════════════════════════
# ② 阿尔维娅王女
# ═══════════════════════════════════════════════
register_companion(CompanionDefinition(
    companion_id="alvea_princess",
    name="普林西斯",
    race="human",
    gender="female",
    age=17,
    height_cm=150,
    bust="flat (AA)",
    body_type=["petite", "slender"],
    role="healer",
    weapon_type="elf_magic",
    description="阿尔维娅末代王室最小的公主。远程魔法输出与治疗，精灵魔法传承。",
    personality_tags=["proud", "tsundere", "vulnerable", "royal"],
    initial_skills=["elf_light", "wind_blade", "royal_aura"],
    affection_skill_unlocks={
        40: "moon_veil",
        60: "elegy",
        80: "crown_return",
    },
    base_hp=25,
    base_mp=25,
    base_ac=10,
    base_hit_bonus=2,
    damage_formula="1d6+INT_mod",
    heal_bonus=3,
))

# ═══════════════════════════════════════════════
# ③ 精灵末裔
# ═══════════════════════════════════════════════
register_companion(CompanionDefinition(
    companion_id="elf_remnant",
    name="布露丝",
    race="elf",
    gender="male",
    age=80,
    height_cm=170,
    bust="flat (male)",
    body_type=["slender", "androgynous"],
    role="controller",
    weapon_type="elf_blade/nature_magic",
    description="精灵王庭覆灭时幸存的普通园丁。敏捷近战+自然魔法控场。",
    personality_tags=["sarcastic", "wounded", "graceful", "fragile"],
    initial_skills=["moon_step", "thorn_bind", "elf_whisper"],
    affection_skill_unlocks={
        40: "flower_phantom",
        60: "silver_moon_blade",
        80: "symbiosis_vow",
    },
    base_hp=30,
    base_mp=20,
    base_ac=13,
    base_hit_bonus=3,
    damage_formula="1d6+1",
))

# ═══════════════════════════════════════════════
# ④ 格尔海姆逃兵
# ═══════════════════════════════════════════════
register_companion(CompanionDefinition(
    companion_id="gerheim_deserter",
    name="格萝丝",
    race="human",
    gender="female",
    age=22,
    height_cm=168,
    bust="small (B, bound)",
    body_type=["athletic", "muscular"],
    role="tank",
    weapon_type="axe/shield",
    description="格尔海姆边境驻军的逃兵。防御型坦克，高HP高防御，保护队友。",
    personality_tags=["brash", "loyal", "clumsy", "warm"],
    initial_skills=["war_cry", "shield_block", "axe_strike"],
    affection_skill_unlocks={
        40: "iron_wall",
        60: "vengeance_counter",
        80: "life_shield",
    },
    base_hp=50,
    base_mp=8,
    base_ac=16,
    base_hit_bonus=3,
    damage_formula="1d8",
))

# ═══════════════════════════════════════════════
# ⑤ 村妇
# ═══════════════════════════════════════════════
register_companion(CompanionDefinition(
    companion_id="cursed_villager",
    name="莱樱",
    race="human",
    gender="female",
    age=26,
    height_cm=162,
    bust="big (G)",
    body_type=["curvy", "thick", "muscular"],
    role="mixed",
    weapon_type="dark_magic/fists",
    description="被黑魔法污染的普通村妇。黑魔法近战+副治疗，朴实刚健。",
    personality_tags=["gentle", "motherly", "earthy", "resilient"],
    initial_skills=["dark_enchant", "mud_trap", "healing_touch"],
    affection_skill_unlocks={
        40: "mark_burst",
        60: "unholy_regen",
        80: "fate_tether",
    },
    base_hp=45,
    base_mp=15,
    base_ac=12,
    base_hit_bonus=2,
    damage_formula="1d6+dark_mod",
    heal_bonus=2,
))
