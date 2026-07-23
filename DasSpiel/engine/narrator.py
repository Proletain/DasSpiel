"""Narrator interface — local template narrator for offline play.
Replaced by AINarrator when AI is enabled.
"""
from __future__ import annotations
from typing import Optional
from ..engine.game_state import GameEvent


class Narrator:
    """Provides narrative text for game events. Uses local templates by default."""

    def __init__(self):
        self._templates = {
            "travel": "{character} 出发了。{description}",
            "rest": "在{location}，{character} {description}",
            "search": "{character} 仔细搜索了{location}。{description}",
            "combat_start": "敌人出现了！{description}",
            "combat_victory": "战斗结束。{description}",
            "combat_defeat": "{character} 倒下了……{description}",
            "combat_flee": "{character} 逃离了战场。",
            "quest_accept": "接取了新的任务。",
            "quest_complete": "任务完成！{description}",
            "buy": "在商店购买了物品。",
            "sell": "出售了物品。",
            "brothel": "{description}",
            "companion": "{description}",
            "skill_unlock": "学会了新技能！{description}",
            "level_up": "等级提升！",
            "game_start": "新的冒险开始了。",
            "boss_defeat": "{description}",
            "ending": "冒险暂告一段落……",
        }

    def describe(self, event: GameEvent, context: dict = None) -> str:
        """Generate narrative text for an event."""
        ctx = context or {}
        template = self._templates.get(event.event_type, "{description}")

        result = template.format(
            character=ctx.get("character", "冒险者"),
            location=ctx.get("location", "此处"),
            description=event.description,
        )
        return result

    def describe_location(self, location_name: str, time_period: str,
                          facilities: list[str], danger: int) -> str:
        """Describe arriving at a location."""
        return f"到达了{location_name}。{time_period}时分，{'危险区域' if danger > 0 else '看起来还算安全'}。"

    def describe_combat_outcome(self, victory: bool, exp: int, money: str,
                                 boss_name: str = "") -> str:
        if boss_name:
            return f"击败了{boss_name}！获得 {exp} EXP、{money}。"
        return f"战斗{'胜利' if victory else '失败'}。获得 {exp} EXP、{money}。"

    def describe_brothel_result(self, service_name: str, payment: int,
                                tier: str, risk: str = "") -> str:
        desc = f"接客完成：{service_name}。{tier}，收入 {payment} 铜币。"
        if risk:
            desc += f" {risk}"
        return desc
