# -*- coding: utf-8 -*-
"""Companion system — multi-companion support."""
from __future__ import annotations
from typing import Optional


class Companion:
    """A single companion instance (runtime state)."""

    def __init__(self, companion_id: str = "lily"):
        from ..data.companion_definitions import COMPANION_DEFINITIONS
        self.companion_id = companion_id
        self.affection: int = 0
        self.joined: bool = False
        self.battle_strategy: str = "support"  # support, balanced, aggressive
        self.skills: list[str] = []
        self._definition = COMPANION_DEFINITIONS.get(companion_id)

        if self._definition:
            self.skills = list(self._definition.initial_skills)
        else:
            # Fallback for legacy Lily without definition
            self.skills = ["basic_attack", "heal"]

    @property
    def name(self) -> str:
        if self._definition:
            return self._definition.name
        return "莉莉"

    @property
    def heal_bonus(self) -> int:
        if self._definition:
            return self._definition.heal_bonus + (2 if self.affection >= 60 else 0)
        if self.affection >= 50:
            return 2
        return 0

    def join(self, initial_affection: int = 30):
        self.joined = True
        self.affection = initial_affection

    def change_affection(self, delta: int):
        self.affection = max(0, min(100, self.affection + delta))

    def get_available_skill_ids(self) -> list[str]:
        """Return skill IDs available at current affection level."""
        skills = list(self.skills)
        if self._definition:
            for threshold, skill_id in sorted(self._definition.affection_skill_unlocks.items()):
                if self.affection >= threshold and skill_id not in skills:
                    skills.append(skill_id)
        return skills

    def get_affection_tier(self) -> str:
        if self.affection >= 80:
            return "恋慕"
        elif self.affection >= 60:
            return "依赖"
        elif self.affection >= 40:
            return "信任"
        elif self.affection >= 20:
            return "熟悉"
        return "陌生"

    def to_dict(self) -> dict:
        return {
            "companion_id": self.companion_id,
            "affection": self.affection,
            "joined": self.joined,
            "battle_strategy": self.battle_strategy,
            "skills": self.skills.copy(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Companion":
        cid = d.get("companion_id", "lily")
        c = cls(companion_id=cid)
        c.affection = d.get("affection", 0)
        c.joined = d.get("joined", False)
        c.battle_strategy = d.get("battle_strategy", "support")
        c.skills = d.get("skills", c.skills)
        return c
