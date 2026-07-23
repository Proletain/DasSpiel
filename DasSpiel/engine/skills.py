"""Skill management and resolution."""
from __future__ import annotations
from typing import Optional
from datetime import datetime
from .character import Character


class SkillManager:
    """Manages skill availability and cooldowns for a character."""

    def __init__(self):
        self.cooldowns: dict[str, int] = {}
        self.known_skills: list[str] = ["basic_attack", "defend"]

    def add_skill(self, skill_id: str):
        if skill_id not in self.known_skills:
            self.known_skills.append(skill_id)

    def has_skill(self, skill_id: str) -> bool:
        return skill_id in self.known_skills

    def is_on_cooldown(self, skill_id: str) -> bool:
        return self.cooldowns.get(skill_id, 0) > 0

    def remaining_cooldown(self, skill_id: str) -> int:
        return self.cooldowns.get(skill_id, 0)

    def start_cooldown(self, skill_id: str, duration: int):
        if duration > 0:
            self.cooldowns[skill_id] = duration

    def tick_cooldowns(self):
        """Decrement all cooldowns by 1 (call at end of combat turn)."""
        to_remove = []
        for k in list(self.cooldowns.keys()):
            self.cooldowns[k] -= 1
            if self.cooldowns[k] <= 0:
                to_remove.append(k)
        for k in to_remove:
            del self.cooldowns[k]

    def get_available_skills(self, char: Character) -> list[dict]:
        """Return list of skills the character can use right now."""
        from ..data.game_data import SKILLS
        available = []
        for sid in self.known_skills:
            skill = SKILLS.get(sid)
            if not skill:
                continue
            if self.is_on_cooldown(sid):
                continue
            if char.mp < skill["mp_cost"]:
                continue
            available.append(skill)
        return available

    def to_dict(self) -> dict:
        return {
            "known": self.known_skills.copy(),
            "cooldowns": self.cooldowns.copy(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SkillManager":
        sm = cls()
        sm.known_skills = d.get("known", ["basic_attack", "defend"])
        sm.cooldowns = d.get("cooldowns", {})
        return sm


def resolve_damage_formula(formula: str, char: Character, weapon: Optional[dict] = None) -> int:
    """Resolve a damage formula string into actual dice + modifiers. Returns raw value."""
    from .random import GameRandom
    # Placeholder RNG — actual RNG should be injected
    from ..data.game_data import ITEMS

    if not formula:
        return 0

    parts = formula.split("+")
    total = 0

    import re
    for part in parts:
        part = part.strip()
        m = re.match(r'^(\d+)d(\d+)$', part)
        if m:
            total += GameRandom(0).dice(int(m.group(1)), int(m.group(2)))
        elif part == "STR_mod":
            total += char.attrs.STR_mod
        elif part == "DEX_mod":
            total += char.attrs.DEX_mod
        elif part == "INT_mod":
            total += char.attrs.INT_mod
        elif part == "WIS_mod":
            total += char.attrs.WIS_mod
        elif part == "CHA_mod":
            total += char.attrs.CHA_mod
        elif part == "weapon_damage":
            if weapon:
                total += weapon.get("damage", 0)
        elif part.isdigit() or (part.startswith("-") and part[1:].isdigit()):
            total += int(part)

    return total


def resolve_hit_bonus(skill: dict, char: Character) -> tuple[int, str]:
    """Return (total_hit_bonus, attr_name) for a skill."""
    from .status import STATUS_DEFS
    attr = skill.get("hit_attr")
    if attr is None:
        return 0, ""

    bonus = getattr(char.attrs, f"{attr}_mod")
    bonus += skill.get("hit_bonus", 0)

    # Equipment bonuses
    weapon = char.equipment.get("weapon")
    if weapon:
        if attr == "DEX":
            bonus += weapon.get("dex_hit", 0)
        elif attr == "INT":
            bonus += weapon.get("magic_hit", 0)
        elif attr == "STR":
            bonus += weapon.get("hit_bonus", 0)

    return bonus, attr
