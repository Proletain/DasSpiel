"""Companion fallback narrator — local template responses for Lily."""
from __future__ import annotations
from typing import Optional
from ..engine.game_state import GameState


class CompanionFallbackNarrator:
    """Deterministic fallback for companion chat when AI is unavailable."""

    def respond(self, state: GameState, utterance: str) -> str:
        """Generate a local fallback response for companion free-form chat."""
        utterance_lower = utterance.strip().lower()
        location_name = state.current_location.name if state.current_location else "这里"
        affinity = state.companion.affection if state.companion else 30

        # Classify utterance
        if not utterance_lower:
            return "……（莉莉静静地看着你，等待你说话）"

        category = self._classify(utterance_lower)

        # Affection-based tone
        if affinity >= 70:
            tone = "warm"
        elif affinity >= 50:
            tone = "friendly"
        else:
            tone = "polite"

        templates = {
            "greeting": {
                "warm": "你来了！我一直在等你。今天有什么计划吗？",
                "friendly": "啊，你好！有什么需要我帮忙的吗？",
                "polite": "你好，冒险者。有什么事吗？",
            },
            "where_next": {
                "warm": f"嗯……我们现在在{location_name}。森林里还有未探索的区域，你觉得呢？",
                "friendly": f"我们现在在{location_name}。遗迹的线索还没有完全发掘完，可以去森林看看。",
                "polite": f"建议先在{location_name}收集情报，再决定下一步。",
            },
            "location_ask": {
                "warm": f"这里是{location_name}。和你在一起，去哪里都不觉得远。",
                "friendly": f"这里是{location_name}，附近有不少值得探索的地方。",
                "polite": f"我们现在在{location_name}。你可以查看地图了解更多。",
            },
            "relationship": {
                "warm": "能和你一起冒险，是我的运气。无论前方有什么，我都会在你身边。",
                "friendly": "和你搭档让我学到了很多。谢谢你一直照顾我。",
                "polite": "作为搭档，我会尽我所能。希望我们能继续配合默契。",
            },
            "action_request": {
                "warm": "这个想法不错。不过还是你来做决定吧，我会全力配合。",
                "friendly": "好主意！你可以通过主菜单来执行。我会在战斗中支援你。",
                "polite": "我理解了。回到游戏菜单就可以操作了。我会在战斗中协助你。",
            },
            "general": {
                "warm": "嗯，我明白你的意思。不管怎样，我都会支持你的。",
                "friendly": "我懂了。需要我做些什么吗？",
                "polite": "好的，我知道了。还有什么想说的吗？",
            },
        }

        return templates.get(category, templates["general"]).get(tone, templates["general"]["polite"])

    def _classify(self, utterance: str) -> str:
        """Classify player utterance into a response category."""
        u = utterance

        # Greeting
        if any(w in u for w in ["你好", "嗨", "早", "hello", "hi", "在吗"]):
            return "greeting"

        # Where next / action suggestion
        if any(w in u for w in ["去哪", "去哪里", "接下来", "下一步", "去森林", "去遗迹", "建议", "你觉得"]):
            if any(w in u for w in ["去", "走", "路线", "方向"]):
                return "where_next"
            return "where_next"

        # Location
        if any(w in u for w in ["哪里", "什么地方", "位置", "这是什么地方", "现在在"]):
            return "location_ask"

        # Relationship
        if any(w in u for w in ["好感", "关系", "怎么样", "还好吗", "怎么想", "一起"]):
            return "relationship"

        # Action request
        if any(w in u for w in ["帮我", "使用", "装备", "接任务", "买", "卖", "攻击", "打",
                                "去", "出发", "走"]):
            return "action_request"

        return "general"
