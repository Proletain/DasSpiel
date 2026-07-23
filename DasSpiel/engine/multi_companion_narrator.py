# -*- coding: utf-8 -*-
"""Multi-companion fallback narrator — per-character templates."""
from __future__ import annotations
from typing import Optional

# ── Per-companion template sets ──────────────────────────────────
# Each key is a companion_id; each template set mirrors Lily's structure.
# Tone tiers: low (0-39), mid (40-69), high (70-100)

_COMPANION_TEMPLATES: dict[str, dict] = {
    # ① 狼娘
    "wolf_girl": {
        "greeting": {
            "low": "「……嗯。」（她看了你一眼，没有走近）",
            "mid": "「你来了。」（尾巴轻轻晃了一下）",
            "high": "「闻到你气味了。今天去哪？」（她蹭到你身边）",
        },
        "location_ask": {
            "low": "「……森林。其他地方……吵。」",
            "mid": "「这里还行。不太吵。」（东张西望）",
            "high": "「你在的地方就行。」（说得很轻，假装没说过）",
        },
        "relationship": {
            "low": "「你是……给我食物的人类。不是坏人。」",
            "mid": "「你不一样。我不讨厌你靠近。」",
            "high": "「你是我的。我不管你怎么想——你是我的。」",
        },
        "general": {
            "low": "「……」（她歪着头看你，像在判断什么）",
            "mid": "「我听不太懂。但你说，我听着。」",
            "high": "「嗯。你说什么就是什么。」（她靠着你坐下了）",
        },
    },
    # ② 阿尔维娅王女
    "alvea_princess": {
        "greeting": {
            "low": "「……有事吗。没事别来打扰本公主。」",
            "mid": "「你来了啊。……我不是在等你。别误会。」",
            "high": "「你回来了。……回来就好。」（声音很小）",
        },
        "location_ask": {
            "low": "「这种破地方也配叫城镇？呵。」",
            "mid": "「虽然比不上阿尔维娅……但也算干净。」",
            "high": "「你在的地方，我没什么不满的。」（别过脸）",
        },
        "relationship": {
            "low": "「别妄想。我是阿尔维娅的公主，你是一介平民。」",
            "mid": "「你……和他们不一样。我允许你靠近一点。」",
            "high": "「如果我不是公主了……你还会要我吗？」",
        },
        "general": {
            "low": "「哼。」",
            "mid": "「你想说什么？……算了，本公主今天心情好，听你说。」",
            "high": "「你说吧。我在听。」（她认真地、安静地看着你）",
        },
    },
    # ③ 精灵末裔
    "elf_remnant": {
        "greeting": {
            "low": "「啊，是你。我还以为你走了。」（语气平淡）",
            "mid": "「你回来了。……我数了时间。」（说完别过脸）",
            "high": "「你不在的时候，月亮都不太好看。」（笑了笑）",
        },
        "location_ask": {
            "low": "「这里的风……没有精灵圣域的味道。」",
            "mid": "「哪里都一样。不过有你在的话，稍微不那么难熬。」",
            "high": "「和你一起的话……去哪里都可以。」",
        },
        "relationship": {
            "low": "「我不相信人类。这是诅咒，不是选择。」",
            "mid": "「我开始……忘记为什么恨你们了。这让我害怕。」",
            "high": "「我活了八十年，你是第一个让我觉得'活着也不错'的人。」",
        },
        "general": {
            "low": "「你说。我会听着——反正我也没什么事可做。」",
            "mid": "「你的声音……不难听。继续说吧。」",
            "high": "「我在听。一直都在。」",
        },
    },
    # ④ 格尔海姆逃兵
    "gerheim_deserter": {
        "greeting": {
            "low": "「哟。需要我干什么？」",
            "mid": "「嘿！我刚打了只狐狸，晚上烤给你吃！」",
            "high": "「你醒了？……没、没什么，我刚醒而已。」（其实盯着你看了好一会儿）",
        },
        "location_ask": {
            "low": "「不知道。我以前只负责服从命令，不负责认路。」",
            "mid": "「这地方还行——没有追兵的味道。」",
            "high": "「你在哪我就在哪。这话说出来怎么有点肉麻……」",
        },
        "relationship": {
            "low": "「别打听我的事。格尔海姆的逃兵只有一种下场。」",
            "mid": "「你……是第一个知道我的事之后没跑的人。」",
            "high": "「我以前觉得自己不配活着。现在我觉得——有你在的话，活着也不错。」",
        },
        "general": {
            "low": "「说完了？好，我去练斧了。」",
            "mid": "「嗯，我听着。虽然我不太会接话。」",
            "high": "「我喜欢听你说话。……别告诉别人我说过这个。」",
        },
    },
    # ⑤ 村妇
    "cursed_villager": {
        "greeting": {
            "low": "「啊，你来了。饿不饿？我煮了汤。」",
            "mid": "「回来啦？快去洗手，饭快好了。」",
            "high": "「你回来我就放心了。……我一直看着门口。」",
        },
        "location_ask": {
            "low": "「这地方……还行。就是井水我不敢喝。」",
            "mid": "「哪里都好，有瓦遮头就行。」",
            "high": "「有你在的地方，住着就安心。」",
        },
        "relationship": {
            "low": "「我这个样子……你不怕我？」",
            "mid": "「你对我这么好，我都不知怎么还。」",
            "high": "「我从来没被人这样宝贝过。」（眼眶红了）",
        },
        "general": {
            "low": "「你说，我听着。我嘴笨，但耳朵好使。」",
            "mid": "「嗯。你喜欢说啥就说啥，我给你补衣服。」",
            "high": "「我在呢。一直都在。」（温柔地拍了拍你的手）",
        },
    },
}

# ── Default fallback for unknown companion ──
_DEFAULT_TEMPLATES = {
    "greeting": {"low": "「你好。」", "mid": "「你来了。」", "high": "「我在等你。」"},
    "general": {"low": "「嗯。」", "mid": "「你说，我听着。」", "high": "「我在呢。」"},
}


class MultiCompanionNarrator:
    """Fallback narrator for all companions."""

    def respond(self, companion_id: str, utterance: str, affection: int = 30,
                location_name: str = "这里") -> str:
        utterance_lower = utterance.strip().lower()
        if not utterance_lower:
            return self._get_template(companion_id, "general", affection)

        templates = _COMPANION_TEMPLATES.get(companion_id, _DEFAULT_TEMPLATES)
        if affection >= 70:
            tone = "high"
        elif affection >= 40:
            tone = "mid"
        else:
            tone = "low"

        category = self._classify(utterance_lower)
        cat_templates = templates.get(category, templates.get("general", _DEFAULT_TEMPLATES["general"]))
        return cat_templates.get(tone, cat_templates.get("low", "……"))

    def _classify(self, utterance: str) -> str:
        u = utterance
        if any(w in u for w in ["你好", "嗨", "早", "hello", "hi", "在吗"]):
            return "greeting"
        if any(w in u for w in ["哪里", "什么地方", "这是什么地方", "现在在哪"]):
            return "location_ask"
        if any(w in u for w in ["好感", "关系", "怎么样", "怎么想", "喜欢", "爱"]):
            return "relationship"
        return "general"
