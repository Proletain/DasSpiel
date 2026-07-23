# -*- coding: utf-8 -*-
"""Character attributes, stats, and leveling."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


# Stable internal keys remain English for save/formula compatibility; all player-facing
# interfaces use these localized labels.
ATTRIBUTE_OPTIONS = (
    ("STR", "战技"),
    ("DEX", "敏捷"),
    ("CON", "体质"),
    ("INT", "智力"),
    ("WIS", "感知"),
    ("CHA", "魅力"),
)
ATTRIBUTE_LABELS = dict(ATTRIBUTE_OPTIONS)


@dataclass
class Attributes:
    """Six core attributes."""
    STR: int = 10
    DEX: int = 10
    CON: int = 10
    INT: int = 10
    WIS: int = 10
    CHA: int = 10

    def modifier(self, attr: str) -> int:
        val = getattr(self, attr, 10)
        return (val - 10) // 2

    @property
    def STR_mod(self): return self.modifier("STR")
    @property
    def DEX_mod(self): return self.modifier("DEX")
    @property
    def CON_mod(self): return self.modifier("CON")
    @property
    def INT_mod(self): return self.modifier("INT")
    @property
    def WIS_mod(self): return self.modifier("WIS")
    @property
    def CHA_mod(self): return self.modifier("CHA")

    def to_dict(self) -> dict:
        return {"STR": self.STR, "DEX": self.DEX, "CON": self.CON,
                "INT": self.INT, "WIS": self.WIS, "CHA": self.CHA}

    @classmethod
    def from_dict(cls, d: dict) -> "Attributes":
        return cls(**{k: d.get(k, 10) for k in ["STR", "DEX", "CON", "INT", "WIS", "CHA"]})


RACES = {
    "human": {"name": "\u4eba\u7c7b", "mods": {"STR": 1, "CHA": 1}, "desc": "\u6bcf\u6b21\u5347\u7ea7\u989d\u5916\u83b7\u5f97 5% \u91d1\u94b1\u5956\u52b1"},
    "elf": {"name": "\u7cbe\u7075", "mods": {"DEX": 2, "INT": 1, "CON": -1}, "desc": "\u521d\u59cb\u5b66\u4f1a\u98ce\u5203"},
    "beastkin": {"name": "\u4e9a\u4eba\u79cd", "mods": {"DEX": 1, "WIS": 1, "CHA": 1}, "desc": "\u63a2\u7d22\u68c0\u5b9a +1"},
}

RACE_ID_TO_NAME = {v["name"]: k for k, v in RACES.items()}

LEVEL_EXP_TABLE = {1: 0, 2: 200, 3: 500, 4: 900, 5: 1400, 6: 2000, 7: 2700}


class Character:
    """Player character."""

    def __init__(self, name: str, age: int, race: str):
        if age < 18:
            raise ValueError("\u89d2\u8272\u5e74\u9f84\u5fc5\u987b\u81f3\u5c11\u4e3a 18 \u5c81")
        if race not in RACES:
            raise ValueError(f"\u672a\u77e5\u79cd\u65cf: {race}")

        self.name = name
        self.age = age
        self.race = race

        self.attrs = Attributes()
        self._apply_race_mods()

        self.level: int = 1
        self.exp: int = 0
        self.attr_points: int = 8

        self.village_reputation: int = 0
        self.succubus_awaken: int = 5
        self.exposure: int = 0  # legacy — replaced by town_lewdness in GameState
        self.traits = {"male_girl", "succubus_blood_minor"}

        self.equipment: dict = {"weapon": None, "armor": None, "offhand": None, "accessory": None}
        self.inventory: list = []
        self.acquired_unique_item_ids: set[str] = set()

        # Derived stats (must be after equipment init)
        self.max_hp: int = self._calc_max_hp()
        self.hp: int = self.max_hp
        self.max_mp: int = self._calc_max_mp()
        self.mp: int = self.max_mp
        self.max_energy: int = 100
        self.energy: int = 100
        self.money_copper: int = 2000

        self.sleep_deprived: bool = False
        self.last_sleep_minute: int = 0

    def _apply_race_mods(self):
        mods = RACES[self.race]["mods"]
        for k, v in mods.items():
            setattr(self.attrs, k, getattr(self.attrs, k) + v)

    def _calc_max_hp(self) -> int:
        return 18 + 2 * self.attrs.CON_mod + max(3, 5 + self.attrs.CON_mod) * (self.level - 1)

    def _calc_max_mp(self) -> int:
        base = 10 + 2 * self.attrs.INT_mod + max(2, 3 + self.attrs.INT_mod) * (self.level - 1)
        # Accessory bonus
        acc = self.equipment.get("accessory")
        if acc:
            base += acc.get("max_mp_bonus", 0)
        return base

    @property
    def AC(self) -> int:
        base = 10 + self.attrs.DEX_mod
        for slot in ["armor", "offhand"]:
            item = self.equipment.get(slot)
            if item:
                base += item.get("ac", 0)
        return base

    def attack_bonus_melee(self) -> int:
        bonus = self.attrs.STR_mod
        weapon = self.equipment.get("weapon")
        if weapon:
            bonus += weapon.get("hit_bonus", 0)
        return bonus

    def attack_bonus_dex(self) -> int:
        bonus = self.attrs.DEX_mod
        weapon = self.equipment.get("weapon")
        if weapon and weapon.get("dex_hit", 0):
            bonus += weapon.get("dex_hit", 0)
        return bonus

    def attack_bonus_int(self) -> int:
        bonus = self.attrs.INT_mod
        weapon = self.equipment.get("weapon")
        if weapon:
            bonus += weapon.get("magic_hit", 0)
        return bonus

    def melee_damage_bonus(self) -> int:
        dmg = self.attrs.STR_mod
        weapon = self.equipment.get("weapon")
        if weapon:
            dmg += weapon.get("damage", 0)
        return dmg

    def magic_damage_bonus(self) -> int:
        dmg = self.attrs.INT_mod
        weapon = self.equipment.get("weapon")
        if weapon:
            dmg += weapon.get("magic_dmg", 0)
        return dmg

    def clamp_resources(self):
        self.hp = max(0, min(self.hp, self.max_hp))
        self.mp = max(0, min(self.mp, self.max_mp))
        self.energy = max(0, min(self.energy, self.max_energy))

    def energy_status(self) -> str:
        if self.energy >= 51:
            return "正常"
        elif self.energy >= 26:
            return "疲劳"
        elif self.energy >= 1:
            return "极度疲劳"
        else:
            return "筋疲力竭"

    def stat_check_penalty(self) -> int:
        e = self.energy
        penalty = 0
        if 26 <= e <= 50:
            penalty = -1
        elif 1 <= e <= 25:
            penalty = -3
        if self.sleep_deprived:
            penalty -= 1
        return max(-8, min(12, penalty))

    def fatigue_damage_penalty(self) -> int:
        if 1 <= self.energy <= 25:
            return -2
        return 0

    def fatigue_income_penalty(self) -> float:
        if 1 <= self.energy <= 25:
            return 0.8
        return 1.0

    def grant_exp(self, amount: int) -> dict:
        """Unified EXP grant with level-up. Returns {exp_gained, levels, attr_points_gained}."""
        self.exp += amount
        levels_gained = []
        attr_gained = 0
        while self.level < 7 and self.exp >= LEVEL_EXP_TABLE.get(self.level + 1, 999999):
            self.level += 1
            levels_gained.append(self.level)
            # Apply level-up effects inline
            old_hp, old_mp = self.max_hp, self.max_mp
            self.max_hp = self._calc_max_hp()
            self.max_mp = self._calc_max_mp()
            self.hp += self.max_hp - old_hp
            self.mp += self.max_mp - old_mp
            self.energy = min(self.max_energy, self.energy + 30)
            if self.level in (3, 5):
                self.attr_points += 1
                attr_gained += 1
            self.clamp_resources()
        return {"exp_gained": amount, "levels": levels_gained, "attr_points_gained": attr_gained}

    def equip(self, item: dict, slot: str) -> Optional[dict]:
        if slot not in self.equipment:
            return None
        old = self.equipment[slot]
        self.equipment[slot] = item
        self.max_hp = self._calc_max_hp()
        self.max_mp = self._calc_max_mp()
        self.clamp_resources()
        return old

    def unequip(self, slot: str) -> Optional[dict]:
        if slot not in self.equipment:
            return None
        old = self.equipment[slot]
        self.equipment[slot] = None
        self.max_hp = self._calc_max_hp()
        self.max_mp = self._calc_max_mp()
        self.clamp_resources()
        return old

    def has_equipped(self, slot: str) -> bool:
        return self.equipment.get(slot) is not None

    def plan_add_item(self, item_id: str, quantity: int = 1,
                      *, allow_owned_unique: bool = False) -> dict | None:
        """Phase 1: generate an add-item plan without modifying inventory.
        Returns a plan dict if possible, or None if it won't fit."""
        from ..data.game_data import ITEMS
        item_def = ITEMS.get(item_id, {})
        item_type = item_def.get("type", "material")
        acquisition_policy = item_def.get("acquisition_policy", "repeatable")
        if quantity < 1:
            return None
        if acquisition_policy == "unique":
            if quantity != 1:
                return None
            if item_id in self.acquired_unique_item_ids and not allow_owned_unique:
                return None

        if item_type in ("consumable", "material"):
            return {"item_id": item_id, "quantity": quantity,
                    "item_type": item_type,
                    "acquisition_policy": acquisition_policy,
                    "allow_owned_unique": allow_owned_unique}
        else:
            return {"item_id": item_id, "quantity": 1,
                    "item_type": item_type,
                    "acquisition_policy": acquisition_policy,
                    "allow_owned_unique": allow_owned_unique}

    def commit_add_plan(self, plan: dict) -> bool:
        """Phase 2: execute a pre-validated add-item plan. Always succeeds."""
        item_id = plan["item_id"]
        quantity = plan["quantity"]
        item_type = plan["item_type"]
        acquisition_policy = plan.get("acquisition_policy", "repeatable")
        if (acquisition_policy == "unique"
                and item_id in self.acquired_unique_item_ids
                and not plan.get("allow_owned_unique", False)):
            return False

        if item_type in ("consumable", "material"):
            remaining = quantity
            for entry in self.inventory:
                if entry["id"] == item_id:
                    space = 20 - entry["qty"]
                    if space > 0:
                        add = min(remaining, space)
                        entry["qty"] += add
                        remaining -= add
                    if remaining <= 0:
                        if acquisition_policy == "unique":
                            self.acquired_unique_item_ids.add(item_id)
                        return True
            for _ in range((remaining + 19) // 20):
                chunk = min(remaining, 20)
                self.inventory.append({"id": item_id, "qty": chunk})
                remaining -= chunk
            if acquisition_policy == "unique":
                self.acquired_unique_item_ids.add(item_id)
            return True
        else:
            self.inventory.append({"id": item_id, "qty": 1})
            if acquisition_policy == "unique":
                self.acquired_unique_item_ids.add(item_id)
            return True

    def add_item(self, item_id: str, quantity: int = 1,
                 *, allow_owned_unique: bool = False) -> bool:
        """Atomic add-items using plan-then-commit. Returns True if fully added."""
        plan = self.plan_add_item(
            item_id, quantity, allow_owned_unique=allow_owned_unique)
        if plan is None:
            return False
        return self.commit_add_plan(plan)

    def remove_item(self, item_id: str, quantity: int = 1) -> bool:
        """Remove items across multiple stacks. All-or-nothing."""
        if self.count_item(item_id) < quantity:
            return False
        remaining = quantity
        for entry in self.inventory[:]:
            if entry["id"] == item_id:
                take = min(remaining, entry["qty"])
                entry["qty"] -= take
                remaining -= take
                if entry["qty"] <= 0:
                    self.inventory.remove(entry)
                if remaining <= 0:
                    return True
        return remaining <= 0

    def count_item(self, item_id: str) -> int:
        total = 0
        for entry in self.inventory:
            if entry["id"] == item_id:
                total += entry["qty"]
        return total

    def has_item(self, item_id: str, quantity: int = 1) -> bool:
        return self.count_item(item_id) >= quantity

    def inventory_count(self) -> int:
        return len(self.inventory)

    @property
    def holy_damage_mod(self) -> float:
        mod = 0.10
        aw = self.succubus_awaken
        extra = (aw // 20) * 0.05
        return 1.0 + mod + extra

    def identity_check_dc_mod(self) -> int:
        return -2

    def to_dict(self) -> dict:
        return {
            "name": self.name, "age": self.age, "race": self.race,
            "attrs": self.attrs.to_dict(),
            "level": self.level, "exp": self.exp, "attr_points": self.attr_points,
            "hp": self.hp, "max_hp": self.max_hp,
            "mp": self.mp, "max_mp": self.max_mp,
            "energy": self.energy, "max_energy": self.max_energy,
            "money_copper": self.money_copper,
            "village_reputation": self.village_reputation,
            "succubus_awaken": self.succubus_awaken,
            "exposure": self.exposure,
            "traits": list(self.traits),
            "equipment": {k: v["id"] if v else None for k, v in self.equipment.items()},
            "inventory": self.inventory.copy(),
            "acquired_unique_item_ids": sorted(self.acquired_unique_item_ids),
            "sleep_deprived": self.sleep_deprived,
            "last_sleep_minute": self.last_sleep_minute,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Character":
        c = cls(d["name"], d["age"], d["race"])
        c.attrs = Attributes.from_dict(d["attrs"])
        c.level = d["level"]
        c.exp = d["exp"]
        c.attr_points = d.get("attr_points", 0)
        c.hp = d["hp"]
        c.max_hp = d["max_hp"]
        c.mp = d["mp"]
        c.max_mp = d["max_mp"]
        c.energy = d["energy"]
        c.max_energy = d.get("max_energy", 100)
        c.money_copper = d["money_copper"]
        c.village_reputation = d["village_reputation"]
        c.succubus_awaken = d["succubus_awaken"]
        c.exposure = d["exposure"]
        c.traits = set(d["traits"])
        from ..data.game_data import ITEMS
        for slot in ["weapon", "armor", "offhand", "accessory"]:
            eid = d["equipment"].get(slot)
            c.equipment[slot] = ITEMS.get(eid) if eid else None
        c.inventory = d["inventory"]
        saved_unique_ids = set(d.get("acquired_unique_item_ids", ()))
        owned_ids = {entry.get("id") for entry in c.inventory}
        owned_ids.update(
            item.get("id") for item in c.equipment.values() if item)
        c.acquired_unique_item_ids = saved_unique_ids | {
            item_id for item_id in owned_ids
            if item_id and ITEMS.get(item_id, {}).get("acquisition_policy") == "unique"
        }
        c.sleep_deprived = d.get("sleep_deprived", False)
        c.last_sleep_minute = d.get("last_sleep_minute", 0)
        return c
