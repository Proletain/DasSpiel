# -*- coding: utf-8 -*-
"""Protagonist structured data — extracted from GameOC.md for runtime use.
All fields are fixed character data, not game state.
Variable state (HP, money, lewdness, etc.) stays in GameState.
"""
from __future__ import annotations

# Knowledge tiers determine what NPCs / contexts can see each field.
# public: everyone, familiar: close NPCs, private: protagonist only, supernatural: special events

PROTAGONIST_PROFILE = {
    "identity": {
        "name_placeholder": "由玩家自定义",
        "age_requirement": 18,
        "gender_presentation": {
            "description": "成年男娘 — 男性灵魂转生入女性化身体",
            "tier": "public",
        },
        "origin": {
            "description": "来自异世界的灵魂，被女神法珞莉丝转生至此",
            "tier": "private",
        },
        "alias": "旅人",
    },
    "appearance": {
        "build": {"description": "纤细柔美的身材，面容精致", "tier": "public"},
        "features": {"description": "略带中性的美貌，长发及肩", "tier": "public"},
        "presence": {"description": "因魅魔血统而带有不易察觉的吸引力", "tier": "familiar"},
        "armed_grace": {
            "description": "纤细的手腕握着武器时，旁观者会困惑——该注意兵刃上的寒光，还是那白得不像战士的皮肤。她持械的姿态不像在战斗，更像在起舞——每一步都踩在生与死的边界上，而她自己似乎并不在意掉向哪一边。",
            "tier": "public"
        },
        "gender_contrast": {
            "description": "精致美少女的皮囊下是男性的灵魂。她开口时，声音会让你重新打量这具身体——那偏低的女低音像一根细针刺破幻象。『你在看什么？』她会问你，嘴角带着一丝似笑非笑的弧度。而你答不上来——因为你甚至不确定自己希望她是什么性别。",
            "tier": "familiar"
        },
        "dressed_grace": {
            "description": "穿上女装的她，美得不像真人——像一幅画，像一个被精心编织的梦。裙摆下的腿、领口下的锁骨、腰间那道被蕾丝勒出的弧线——每一寸都是法珞莉丝审美的具象化。而她对此心知肚明：这具身体不是她的选择，但驾驭它是。",
            "tier": "familiar"
        },
    },
    "public_background": {
        "origin_story": "来自远方的流浪冒险者，在微风村开始新的生活",
        "known_reputation": "因活跃于公会委托而逐渐被当地人认识",
    },
    "private_background": {
        "soul_origin": "灵魂来自异世界，保留了前世的记忆和人格",
        "reincarnation": "被法珞莉丝选中并赋予魅魔血统，转生入女性化身体",
        "purpose": "女神给予的机会——在这个危险但自由的世界找到自己的道路",
    },
    "bloodline": {
        "type": "succubus_blood_minor",
        "description": "法珞莉丝赋予的微弱魅魔血统，随觉醒度逐渐显现",
        "tier": "private",
        "effects": {
            "cha_bonus": "+2 魅力",
            "night_perception": "+1 夜间感知检定",
            "holy_weakness": "受到神圣伤害 +10%，觉醒每增加 20 额外 +5%",
            "identity_risk": "教会的身份暴露检定 DC -2",
        },
        "awaken_stages": {
            0: "沉睡 — 仅基础魅力加成",
            20: "萌芽 — 接客与魅惑检定 +1",
            40: "显现 — 接客与魅惑检定 +2，神圣弱点加深",
            60: "活跃 — 隐藏任务解锁，接客与魅惑检定 +3",
            80: "成熟 — 不再因普通接客继续增长",
            100: "完全解放 — 仅特殊剧情可达",
        },
    },
    "personality_baseline": {
        "core_traits": ["务实", "坚韧", "适应力强"],
        "public_demeanor": "礼貌但保持距离，不轻易表露内心",
        "inner_drive": "在陌生世界里生存并找到归属",
    },
    "speech_style": {
        "tone": "平静、简洁，偶尔带一丝来自异世界的幽默",
        "formality": "对陌生人保持礼貌，对熟人和莉莉逐渐放松",
        "signature_phrases": [],
    },
    "boundaries": {
        "content_mode_weight": "content_mode=off 时完全不涉及任何与性行为相关的内容",
        "age_gate": "角色创建时必须确认年龄 ≥ 18",
    },
}

# Knowledge access: what each NPC tag can know
KNOWLEDGE_ACCESS = {
    "knows_local_fame": ["identity.name_placeholder", "appearance.build",
                          "appearance.features", "appearance.armed_grace",
                          "public_background.known_reputation"],
    "works_in_adult_industry": ["identity.gender_presentation",
                                 "appearance.presence"],
    "companion_confidant": ["private_background.soul_origin",
                            "private_background.reincarnation",
                            "bloodline.description",
                            "appearance.gender_contrast",
                            "appearance.dressed_grace",
                            "personality_baseline.inner_drive"],
    "hears_local_rumors": ["public_background.known_reputation"],
}


PUBLIC_FACT_PATHS = [
    "appearance.build",
    "appearance.features",
    "appearance.armed_grace",
    "public_background.origin_story",
]


def _resolve_profile_path(path: str):
    value = PROTAGONIST_PROFILE
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    if isinstance(value, dict) and "description" in value:
        return value["description"]
    return value


def protagonist_facts_for(knowledge_tags: list[str] | tuple[str, ...],
                          character_name: str = "") -> list[str]:
    """Return only protagonist facts the NPC is allowed to know."""
    paths = list(PUBLIC_FACT_PATHS)
    for tag in knowledge_tags:
        paths.extend(KNOWLEDGE_ACCESS.get(tag, []))

    facts = []
    seen = set()
    for path in paths:
        if path in seen:
            continue
        seen.add(path)
        value = _resolve_profile_path(path)
        if value is None:
            continue
        if path == "identity.name_placeholder" and character_name:
            value = character_name
        if isinstance(value, (list, tuple)):
            value = "、".join(str(item) for item in value)
        facts.append(f"{path}: {value}")
    return facts
