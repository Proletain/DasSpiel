"""Search point definitions — data-driven exploration.

Spec: GameOC-MVP-Phase-NEW-1.md §9.2 (Batch 4)

Each search point is independently defined with visibility conditions,
a check DC, a repeat policy, and a list of structured outcomes. The
engine no longer branches on location IDs like ``whispering_forest``;
instead it looks up the search points registered for the current
location and applies their outcome effects.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Optional


VALID_REPEAT_POLICIES = ("once", "daily", "unlimited", "staged")
VALID_OUTCOME_TYPES = (
    "grant_item",        # {item_id, quantity}
    "trigger_boss",      # {enemy_id}
    "set_fact",          # {fact_id, value}
    "reveal_lore",       # {lore_fact_id}
    "start_encounter",   # {encounter_table_id}
    "advance_quest",     # {quest_id, stage_id}
    "message",           # {text_key}
)


@dataclass(frozen=True)
class SearchOutcome:
    """One possible outcome of a search attempt."""

    outcome_id: str
    outcome_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    # Condition that must be true for this outcome to be selected.
    conditions: tuple[dict, ...] = field(default_factory=tuple)
    weight: int = 1  # for random selection among eligible outcomes


@dataclass(frozen=True)
class SearchPointDefinition:
    """One searchable point within a location."""

    id: str
    location_id: str
    visible_conditions: tuple[dict, ...] = field(default_factory=tuple)
    check_attribute: str = "WIS"
    check_dc: int = 12
    repeat_policy: str = "once"  # once / daily / unlimited / staged
    retry_on_failure: bool = True
    max_stages: int = 1
    outcomes: tuple[SearchOutcome, ...] = field(default_factory=tuple)
    # For 'once' policy: the fact_id that records completion.
    completion_fact_id: Optional[str] = None
    # Completion facts are not necessarily bools.  For example a boss altar
    # advances an enum from ``dormant`` to ``awakened``.
    completion_value: Any = True
    description: str = ""


SEARCH_POINTS_V2: dict[str, SearchPointDefinition] = {
    "sp.forest.ruin_key": SearchPointDefinition(
        id="sp.forest.ruin_key",
        location_id="whispering_forest_deep",
        check_attribute="WIS",
        check_dc=12,
        repeat_policy="once",
        completion_fact_id="location.whispering_forest.ruin_key_found",
        outcomes=(
            SearchOutcome(
                outcome_id="forest.key_found",
                outcome_type="grant_item",
                payload={"item_id": "ruin_key", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="forest.key_message",
                outcome_type="message",
                payload={
                    "text_key": "search.forest.key_found",
                    "text": "你在树洞中发现了一把古老的【遗迹钥匙】！",
                },
            ),
            SearchOutcome(
                outcome_id="forest.unlock_ruins",
                outcome_type="set_fact",
                payload={
                    "fact_id": "location.hill_ruins.entrance_unlocked",
                    "value": True,
                },
            ),
        ),
        description="树洞中似乎藏着什么……",
    ),
    "sp.forest.wolf_tracks": SearchPointDefinition(
        id="sp.forest.wolf_tracks",
        location_id="whispering_forest",
        visible_conditions=({
            "fact": "location.whispering_forest.ruin_key_found",
            "op": "eq", "value": True,
        },),
        check_attribute="WIS",
        check_dc=10,
        repeat_policy="daily",
        outcomes=(
            SearchOutcome(
                outcome_id="forest.wolf_pelt",
                outcome_type="grant_item",
                payload={"item_id": "wolf_pelt", "quantity": 1},
            ),
        ),
        description="沿着狼群留下的踪迹搜寻可用毛皮",
    ),
    "sp.ruins.altar": SearchPointDefinition(
        id="sp.ruins.altar",
        location_id="hill_ruins",
        check_attribute="WIS",
        check_dc=15,
        repeat_policy="once",
        completion_fact_id="location.hill_ruins.guardian_state",
        completion_value="awakened",
        outcomes=(
            SearchOutcome(
                outcome_id="ruins.trigger_guardian",
                outcome_type="trigger_boss",
                payload={"enemy_id": "ruin_guardian"},
            ),
        ),
        description="祭坛散发着古老的光芒……",
    ),
    "sp.border.garrison_rumors": SearchPointDefinition(
        id="sp.border.garrison_rumors",
        location_id="border_town",
        check_attribute="CHA",
        check_dc=10,
        repeat_policy="once",
        completion_fact_id="player.learned_garrison_info",
        outcomes=(
            SearchOutcome(
                outcome_id="border.garrison_info",
                outcome_type="message",
                payload={"text": "你在酒馆听到传闻：格尔海姆驻军正在招募向导探索山丘遗迹，"
                                  "似乎他们相信遗迹里藏着重要的精灵遗物。"},
            ),
            SearchOutcome(
                outcome_id="border.council_rumor",
                outcome_type="message",
                payload={"text": "有个商人低声抱怨：微风村自治会派人来过，"
                                  "想说服驻军不要动遗迹里的东西。"},
            ),
        ),
        description="在酒馆和集市中打听各方势力的传闻",
    ),
    "sp.forest_deep.elven_cache": SearchPointDefinition(
        id="sp.forest_deep.elven_cache",
        location_id="whispering_forest_deep",
        check_attribute="WIS",
        check_dc=14,
        repeat_policy="once",
        completion_fact_id="location.whispering_forest_deep.elven_cache_found",
        outcomes=(
            SearchOutcome(
                outcome_id="elven_cache.fan",
                outcome_type="grant_item",
                payload={"item_id": "moon_shadow_fan", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="elven_cache.skirt",
                outcome_type="grant_item",
                payload={"item_id": "plain_skirt", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="elven_cache.message",
                outcome_type="message",
                payload={"text": "你在一棵枯死的古树根下发现了一个隐蔽的精灵储物匣——"
                                  "里面静静躺着一把月影扇和一件素白和裙。"},
            ),
        ),
        description="一棵枯死的古树根下有挖掘痕迹",
    ),
    # ── 山丘遗迹：壁画（分支选择触发器） ──
    "sp.hill_ruins.mural": SearchPointDefinition(
        id="sp.hill_ruins.mural",
        location_id="hill_ruins",
        check_attribute="INT",
        check_dc=12,
        repeat_policy="once",
        completion_fact_id="location.hill_ruins.mural_read",
        outcomes=(
            SearchOutcome(
                outcome_id="ruins.mural_message",
                outcome_type="message",
                payload={"text": "你拼合了壁画碎片——三幅画面分别指向东方格尔海姆的铁血之路、"
                                  "西方阿尔维娅的永哭之地、北方精灵圣域的治愈森林。"},
            ),
        ),
        description="破损的壁画上刻画着三条不同的道路",
    ),
    # ── 东大道：逃兵营地（独特武器） ──
    "sp.eastern_road.deserter_camp": SearchPointDefinition(
        id="sp.eastern_road.deserter_camp",
        location_id="eastern_road",
        check_attribute="WIS",
        check_dc=14,
        repeat_policy="once",
        completion_fact_id="location.eastern_road.deserter_camp_searched",
        outcomes=(
            SearchOutcome(
                outcome_id="deserter_camp.blade",
                outcome_type="grant_item",
                payload={"item_id": "deserter_blade", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="deserter_camp.message",
                outcome_type="message",
                payload={"text": "在废弃的营地中，你发现了一把怨气缠绕的短刃——上面的血迹还未干透。"},
            ),
        ),
        description="废弃的营地中散落着兵器和骸骨",
    ),
    # ── 涕泪平原：枯井（独特武器+防具） ──
    "sp.tear_plain.dry_well": SearchPointDefinition(
        id="sp.tear_plain.dry_well",
        location_id="tear_plain",
        check_attribute="WIS",
        check_dc=15,
        repeat_policy="once",
        completion_fact_id="location.tear_plain.well_searched",
        outcomes=(
            SearchOutcome(
                outcome_id="tear_well.stinger",
                outcome_type="grant_item",
                payload={"item_id": "eternal_tear_stinger", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="tear_well.veil",
                outcome_type="grant_item",
                payload={"item_id": "eternal_tear_veil", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="tear_well.message",
                outcome_type="message",
                payload={"text": "枯井底部堆积着白骨。你在骸骨之间发现了一把暗色的刺刃和一袭轻纱。"},
            ),
        ),
        description="荒野中一口被石板半掩的枯井",
    ),
    # ── 镜湖：倒影试炼（独特武器+防具） ──
    "sp.mirror_lake.reflection": SearchPointDefinition(
        id="sp.mirror_lake.reflection",
        location_id="mirror_lake",
        check_attribute="WIS",
        check_dc=17,
        repeat_policy="once",
        completion_fact_id="location.mirror_lake.trial_completed",
        outcomes=(
            SearchOutcome(
                outcome_id="lake.phantom_ribbon",
                outcome_type="grant_item",
                payload={"item_id": "mirror_phantom", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="lake.dancer_dress",
                outcome_type="grant_item",
                payload={"item_id": "mirror_lake_dancer", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="lake.dark_secret",
                outcome_type="set_fact",
                payload={"fact_id": "discovery.mirror_lake.dark_secret_found",
                         "value": True},
            ),
            SearchOutcome(
                outcome_id="lake.message",
                outcome_type="message",
                payload={"text": "湖面倒影中的你突然开口说话——「你知道阿尔维娅的王室密信沉在哪里吗？」"
                                  "你的倒影指向湖底深处隐约的铁笼。"},
            ),
        ),
        description="湖面如镜，你的倒影似乎在对你微笑",
    ),
    # ── 战场遗址：将军遗物（Boss战后） ──
    "sp.battlefield_ruins.general_relic": SearchPointDefinition(
        id="sp.battlefield_ruins.general_relic",
        location_id="battlefield_ruins",
        visible_conditions=({
            "fact": "global.boss_general_remnant_defeated",
            "op": "eq", "value": True,
        },),
        check_attribute="WIS",
        check_dc=16,
        repeat_policy="once",
        completion_fact_id="location.battlefield_ruins.general_relic_taken",
        outcomes=(
            SearchOutcome(
                outcome_id="battlefield.broken_sword",
                outcome_type="grant_item",
                payload={"item_id": "general_broken_sword", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="battlefield.bone_cloak",
                outcome_type="grant_item",
                payload={"item_id": "general_bone_cloak", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="battlefield.dark_secret",
                outcome_type="set_fact",
                payload={"fact_id": "discovery.battlefield_ruins.dark_secret_found",
                         "value": True},
            ),
            SearchOutcome(
                outcome_id="battlefield.message",
                outcome_type="message",
                payload={"text": "你在将军残骸的胸腔中发现了一柄断裂的剑——和一份泛黄的作战命令。"
                                  "上面写着：『不留活口。包括阿尔维娅的平民。』"},
            ),
        ),
        description="将军残骸的胸腔中似乎有什么东西",
    ),
    # ── 血肉之窟：核心密室（Boss战后） ──
    "sp.flesh_cavern.core_chamber": SearchPointDefinition(
        id="sp.flesh_cavern.core_chamber",
        location_id="flesh_cavern",
        visible_conditions=({
            "fact": "global.boss_flesh_cavern_defeated",
            "op": "eq", "value": True,
        },),
        check_attribute="INT",
        check_dc=18,
        repeat_policy="once",
        completion_fact_id="location.flesh_cavern.core_searched",
        outcomes=(
            SearchOutcome(
                outcome_id="flesh.devourer_blade",
                outcome_type="grant_item",
                payload={"item_id": "flesh_devourer_blade", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="flesh.crawling_armor",
                outcome_type="grant_item",
                payload={"item_id": "flesh_crawling_armor", "quantity": 1},
            ),
            SearchOutcome(
                outcome_id="flesh.dark_secret",
                outcome_type="set_fact",
                payload={"fact_id": "discovery.flesh_cavern.dark_secret_found",
                         "value": True},
            ),
            SearchOutcome(
                outcome_id="flesh.message",
                outcome_type="message",
                payload={"text": "密室的尽头，一具戴着王冠的骸骨坐在活体王座上——"
                                  "那是阿尔维娅末代国王。他面前摊开的羊皮纸上只有一句话："
                                  "『我们打开了那扇门……我们打开了不该打开的门。』"},
            ),
        ),
        description="血肉墙壁的深处传来低沉的脉动声",
    ),
}


def search_points_for_location(loc_id: str) -> list[SearchPointDefinition]:
    return [sp for sp in SEARCH_POINTS_V2.values() if sp.location_id == loc_id]


def get_search_point(sp_id: str) -> SearchPointDefinition | None:
    return SEARCH_POINTS_V2.get(sp_id)


__all__ = [
    "SearchPointDefinition", "SearchOutcome", "SEARCH_POINTS_V2",
    "search_points_for_location", "get_search_point",
    "VALID_REPEAT_POLICIES", "VALID_OUTCOME_TYPES",
]
