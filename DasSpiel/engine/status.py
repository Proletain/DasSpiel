"""Status effect management."""
from __future__ import annotations
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class Status:
    id: str
    name: str
    category: str  # combat_buff, combat_debuff, general_buff, general_debuff, world_debuff
    effect_desc: str
    duration: int = 0
    stack: int = 1  # Most don't stack; refresh instead

    def to_dict(self) -> dict:
        return {"id": self.id, "duration": self.duration}

    @classmethod
    def from_dict(cls, d: dict) -> "Status":
        sid = d["id"]
        from ..data.game_data import STATUS_DEFS
        base = STATUS_DEFS.get(sid)
        if base:
            s = cls(**base)
            s.duration = d["duration"]
            return s
        return cls(id=sid, name=sid, category="general_buff", effect_desc="", duration=d["duration"])


STATUS_DEFS = {
    "burning": {
        "id": "burning", "name": "燃烧", "category": "combat_debuff",
        "effect_desc": "回合结束受到 1d4 火焰伤害",
    },
    "stunned": {
        "id": "stunned", "name": "晕眩", "category": "combat_debuff",
        "effect_desc": "跳过一次行动",
    },
    "blinded": {
        "id": "blinded", "name": "目盲", "category": "combat_debuff",
        "effect_desc": "攻击检定劣势",
    },
    "charmed": {
        "id": "charmed", "name": "魅惑", "category": "combat_debuff",
        "effect_desc": "不以施术者为攻击目标",
    },
    "enraged": {
        "id": "enraged", "name": "激怒", "category": "combat_buff",
        "effect_desc": "攻击 +2、AC -1",
    },
    "defending": {
        "id": "defending", "name": "防御姿态", "category": "combat_buff",
        "effect_desc": "受到伤害减半",
    },
    "blessed": {
        "id": "blessed", "name": "祝福", "category": "general_buff",
        "effect_desc": "D20 检定 +2",
    },
    "fatigued": {
        "id": "fatigued", "name": "疲劳", "category": "general_debuff",
        "effect_desc": "检定 -1",
    },
    "exhausted": {
        "id": "exhausted", "name": "极度疲劳", "category": "general_debuff",
        "effect_desc": "检定 -3、伤害 -2",
    },
    "sleep_deprived": {
        "id": "sleep_deprived", "name": "睡眠不足", "category": "world_debuff",
        "effect_desc": "检定 -1",
    },
    "evasion_up": {
        "id": "evasion_up", "name": "闪避", "category": "combat_buff",
        "effect_desc": "敌人攻击处于劣势",
    },
}


class StatusManager:
    """Manages status effects on an entity."""

    def __init__(self):
        self.statuses: dict[str, Status] = {}

    def apply(self, status_id: str, duration: int) -> str:
        """Apply a status. Returns description of what happened."""
        if status_id in self.statuses:
            # Refresh duration
            self.statuses[status_id].duration = max(self.statuses[status_id].duration, duration)
            return f"{self.statuses[status_id].name} 状态已刷新（{self.statuses[status_id].duration} 回合）"
        else:
            base = STATUS_DEFS.get(status_id)
            if base:
                s = Status(**base)
                s.duration = duration
                self.statuses[status_id] = s
                return f"获得 {s.name} 状态（{duration} 回合）"
            return ""

    def remove(self, status_id: str):
        self.statuses.pop(status_id, None)

    def has(self, status_id: str) -> bool:
        return status_id in self.statuses

    def tick_start(self):
        """Call at start of entity's turn.
        Note: defending is NOT auto-removed here — it lasts via duration-based
        tick_end to cover the enemy's next attack."""
        pass

    def tick_end(self):
        """Call at end of entity's turn. Decrement durations."""
        expired = []
        for sid, s in self.statuses.items():
            s.duration -= 1
            if s.duration <= 0:
                expired.append(sid)
        for sid in expired:
            self.remove(sid)

    def burning_damage(self, rng=None) -> int:
        """Return burning tick damage (1d4), using provided RNG."""
        if "burning" in self.statuses:
            if rng:
                return rng.dice(1, 4)
            from .random import GameRandom
            return GameRandom(0).dice(1, 4)
        return 0

    def attack_has_disadvantage(self) -> bool:
        return "blinded" in self.statuses or "evasion_up" in self.statuses

    def is_stunned(self) -> bool:
        return "stunned" in self.statuses

    def cant_target(self, target_name: str) -> bool:
        """True if charmed and can't target the given name."""
        return "charmed" in self.statuses

    def is_defending(self) -> bool:
        return "defending" in self.statuses

    def enraged_attack_bonus(self) -> int:
        return 2 if "enraged" in self.statuses else 0

    def enraged_ac_penalty(self) -> int:
        return -1 if "enraged" in self.statuses else 0

    def blessed_bonus(self) -> int:
        return 2 if "blessed" in self.statuses else 0

    def summary(self) -> list[str]:
        lines = []
        for s in self.statuses.values():
            lines.append(f"  [{s.name}] {s.effect_desc}（剩余 {s.duration} 回合）")
        return lines

    def to_dict(self) -> list:
        return [s.to_dict() for s in self.statuses.values()]

    @classmethod
    def from_dict(cls, d: list) -> "StatusManager":
        sm = cls()
        for entry in d:
            s = Status.from_dict(entry)
            sm.statuses[s.id] = s
        return sm
