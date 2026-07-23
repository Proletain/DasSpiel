"""Quest definitions v2 — stage-graph quest model.

Spec: GameOC-MVP-Phase-NEW-1.md §8 (Batch 3 — Quest state machine v2)

Each quest is a graph of stages. A stage has objectives, transitions to
other stages, and ``on_enter`` / ``on_exit`` effect lists. Transitions
carry conditions, priority, effects, and an optional ``exclusive_group``
so two branches can be marked mutually exclusive.

State model (§8.2):

    locked → available → active → completed
                       ↓         ↓
                    cancelled  failed / expired

Stage state is tracked separately from quest state: an active quest has
exactly one ``current_stage`` at a time. When all of a stage's objectives
are met, transitions are evaluated in priority order; the first matching
transition wins. A transition in an ``exclusive_group`` permanently
disables every other transition in the same group.

Reward idempotency (§8.2): every effect has a stable commit key
``quest_id + stage_id + effect_id``. The quest manager records applied
commit keys and refuses to apply the same key twice — across save/load,
event replays, and stage re-entries.

Backwards compatibility (§8.3): the legacy ``QUESTS`` dict in
``game_data.py`` is preserved verbatim. The V2 loader converts each
legacy quest into a single-stage QuestDefinition on the fly so old saves
keep working. New quests can be authored directly in V2 format.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Objective model — covers all 11 first-batch objective types (§8.1)
# ---------------------------------------------------------------------------

VALID_OBJECTIVE_TYPES = (
    "kill",            # {target: enemy_id, count: int}
    "collect",         # {target: item_id, count: int}
    "visit",           # {target: location_id}
    "discover",        # {target: search_point_id}
    "defeat_boss",     # {target: enemy_id}
    "talk",            # {target: npc_id}
    "choose_dialogue", # {target: npc_id, choice_id: str}
    "fact_equals",     # {target: fact_id, value: Any}
    "relationship_at_least",  # {target: npc_id|faction_id, value: int}
    "survive_until",   # {target: game_minute}
    "before_deadline", # {target: game_minute} — failure if not completed by then
)


@dataclass(frozen=True)
class QuestObjective:
    """One objective inside a stage."""

    type: str
    target: str = ""
    count: int = 1
    # Optional extra fields used by some objective types.
    choice_id: str = ""
    value: Any = None

    def __post_init__(self) -> None:
        if self.type not in VALID_OBJECTIVE_TYPES:
            raise ValueError(
                f"QuestObjective unknown type {self.type!r}; "
                f"allowed: {VALID_OBJECTIVE_TYPES}"
            )

    @property
    def key(self) -> str:
        """Stable identity for progress tracking."""
        return f"{self.type}:{self.target}:{self.choice_id}"


# ---------------------------------------------------------------------------
# Effects — applied on stage enter/exit, transition fire, or quest complete
# ---------------------------------------------------------------------------

VALID_EFFECT_TYPES = (
    "grant_item",         # {item_id, quantity}
    "remove_item",        # {item_id, quantity}
    "grant_money",        # {amount}
    "grant_exp",          # {amount}
    "grant_reputation",   # {faction_id, amount} — legacy alias for grant_faction_reputation
    "grant_faction_reputation",  # {faction_id, amount}
    "set_fact",           # {fact_id, value}
    "unlock_skill",       # {skill_id}
    "unlock_ending",      # {ending_id}
    "join_companion",     # {companion_id} — for lily
    "set_stage_fact",     # internal marker; records quest progression
)


@dataclass(frozen=True)
class QuestEffect:
    """A single deterministic effect applied at stage transitions."""

    effect_id: str
    effect_type: str
    payload: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.effect_type not in VALID_EFFECT_TYPES:
            raise ValueError(
                f"QuestEffect[{self.effect_id}] unknown type {self.effect_type!r}; "
                f"allowed: {VALID_EFFECT_TYPES}"
            )

    @property
    def commit_key(self) -> str:
        """Stable key for idempotent application. Filled in by QuestStage."""
        # Commit key is `quest_id + stage_id + effect_id`; the quest
        # manager prefixes quest_id and stage_id at apply time.
        return self.effect_id


@dataclass(frozen=True)
class QuestTransition:
    """Edge between stages."""

    transition_id: str
    target_stage: str
    conditions: tuple[dict, ...] = field(default_factory=tuple)
    priority: int = 0
    effects: tuple[QuestEffect, ...] = field(default_factory=tuple)
    exclusive_group: Optional[str] = None


@dataclass(frozen=True)
class QuestStage:
    """One node in the stage graph."""

    stage_id: str
    objectives: tuple[QuestObjective, ...] = field(default_factory=tuple)
    transitions: tuple[QuestTransition, ...] = field(default_factory=tuple)
    on_enter: tuple[QuestEffect, ...] = field(default_factory=tuple)
    on_exit: tuple[QuestEffect, ...] = field(default_factory=tuple)
    is_terminal: bool = False  # terminal stages end the quest (completed/failed)
    terminal_state: Optional[str] = None  # "completed" | "failed" | None

    def __post_init__(self) -> None:
        if self.is_terminal and self.terminal_state not in ("completed", "failed", None):
            raise ValueError(
                f"QuestStage[{self.stage_id}] terminal_state must be "
                f"'completed' or 'failed', got {self.terminal_state!r}"
            )


@dataclass(frozen=True)
class QuestDefinition:
    """Full v2 quest definition."""

    id: str
    title: str
    category: str = "side"  # "main" | "side"
    description: str = ""
    start_conditions: tuple[dict, ...] = field(default_factory=tuple)
    # Legacy-style prerequisites: list of quest_ids that must be completed
    # before this quest becomes available. Kept as a convenience for the
    # converter; new quests should use start_conditions instead.
    prerequisites: tuple[str, ...] = field(default_factory=tuple)
    initial_stage: str = ""
    stages: tuple[QuestStage, ...] = field(default_factory=tuple)
    failure_policy: str = "abandonable"  # "abandonable" | "permanent"
    is_main: bool = False
    giver: str = ""
    location: str = ""
    requires_level: int = 1

    def __post_init__(self) -> None:
        if not self.stages:
            raise ValueError(f"QuestDefinition[{self.id}] must have at least one stage")
        if not self.initial_stage:
            # Default: first stage.
            object.__setattr__(self, "initial_stage", self.stages[0].stage_id)
        stage_ids = {s.stage_id for s in self.stages}
        if self.initial_stage not in stage_ids:
            raise ValueError(
                f"QuestDefinition[{self.id}] initial_stage "
                f"{self.initial_stage!r} not in stages {stage_ids}"
            )

    def get_stage(self, stage_id: str) -> Optional[QuestStage]:
        for s in self.stages:
            if s.stage_id == stage_id:
                return s
        return None


# ---------------------------------------------------------------------------
# Quest registry
# ---------------------------------------------------------------------------

# V2 definitions for the vertical slice. Existing six quests are converted
# from the legacy QUESTS dict in game_data.py via convert_legacy_quest();
# the entries below add the new multi-stage / branching quests needed by
# the Phase NEW-1 vertical slice (Batch 10).
QUEST_DEFINITIONS_V2: dict[str, QuestDefinition] = {}


def register_quest(definition: QuestDefinition) -> None:
    if definition.id in QUEST_DEFINITIONS_V2:
        raise ValueError(f"Duplicate quest definition: {definition.id}")
    QUEST_DEFINITIONS_V2[definition.id] = definition


# ---- Vertical slice: main quest 净化使命 ----
register_quest(QuestDefinition(
    id="main.purification",
    title="净化使命",
    category="main",
    description="伪神法珞莉丝的低语在梦中萦绕——「净化」。"
                "你隐约感到，低语森林深处的遗迹隐藏着答案。",
    is_main=True,
    giver="法珞莉丝",
    location="village_breeze",
    requires_level=1,
    stages=(
        QuestStage(
            stage_id="awakening",
            objectives=(
                QuestObjective(type="talk", target="village_elder"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="awakening_to_investigation",
                    target_stage="investigation",
                    priority=0,
                    conditions=({"fact": "global.main_story_stage",
                                 "op": "eq", "value": "awakening_done"},),
                    effects=(
                        QuestEffect(
                            effect_id="purification.awakening.set_story",
                            effect_type="set_fact",
                            payload={"fact_id": "global.main_story_stage",
                                     "value": "awakening_done"},
                        ),
                    ),
                ),
            ),
        ),
        QuestStage(
            stage_id="investigation",
            objectives=(
                QuestObjective(type="discover", target="sp.forest.ruin_key"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="investigation_to_climax",
                    target_stage="climax",
                    priority=0,
                    conditions=({"fact": "location.hill_ruins.entrance_unlocked",
                                 "op": "eq", "value": True},),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="purification.investigation.enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "forest_key_found"},
                ),
            ),
        ),
        QuestStage(
            stage_id="climax",
            objectives=(
                QuestObjective(type="defeat_boss", target="ruin_guardian"),
                # Two-day deadline from quest start.
                QuestObjective(type="before_deadline", target=2880),
            ),
            transitions=(
                QuestTransition(
                    transition_id="climax_to_council_ending",
                    target_stage="council_ending",
                    priority=1,
                    exclusive_group="purification_ending",
                    conditions=({"fact": "player.chosen_faction",
                                 "op": "eq", "value": "village_council"},),
                ),
                QuestTransition(
                    transition_id="climax_to_garrison_ending",
                    target_stage="garrison_ending",
                    priority=2,
                    exclusive_group="purification_ending",
                    conditions=({"fact": "player.chosen_faction",
                                 "op": "eq", "value": "garrison"},),
                ),
                QuestTransition(
                    transition_id="climax_to_solo_ending",
                    target_stage="solo_ending",
                    priority=3,
                    exclusive_group="purification_ending",
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="purification.climax.enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "ruins_opened"},
                ),
            ),
        ),
        QuestStage(
            stage_id="council_ending",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="purification.council_ending.set_fact",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "faction_a_ending"},
                ),
                QuestEffect(
                    effect_id="purification.council_ending.unlock",
                    effect_type="unlock_ending",
                    payload={"ending_id": "council_ending"},
                ),
                QuestEffect(
                    effect_id="purification.council_ending.rep",
                    effect_type="grant_faction_reputation",
                    payload={"faction_id": "village_council", "amount": 30},
                ),
                QuestEffect(
                    effect_id="purification.council_ending.exp",
                    effect_type="grant_exp",
                    payload={"amount": 400},
                ),
                QuestEffect(
                    effect_id="purification.council_ending.money",
                    effect_type="grant_money",
                    payload={"amount": 1200},
                ),
            ),
        ),
        QuestStage(
            stage_id="garrison_ending",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="purification.garrison_ending.set_fact",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "faction_b_ending"},
                ),
                QuestEffect(
                    effect_id="purification.garrison_ending.unlock",
                    effect_type="unlock_ending",
                    payload={"ending_id": "garrison_ending"},
                ),
                QuestEffect(
                    effect_id="purification.garrison_ending.rep",
                    effect_type="grant_faction_reputation",
                    payload={"faction_id": "garrison", "amount": 30},
                ),
                QuestEffect(
                    effect_id="purification.garrison_ending.exp",
                    effect_type="grant_exp",
                    payload={"amount": 400},
                ),
                QuestEffect(
                    effect_id="purification.garrison_ending.money",
                    effect_type="grant_money",
                    payload={"amount": 1200},
                ),
            ),
        ),
        QuestStage(
            stage_id="solo_ending",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="purification.solo_ending.set_fact",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "solo_ending"},
                ),
                QuestEffect(
                    effect_id="purification.solo_ending.unlock",
                    effect_type="unlock_ending",
                    payload={"ending_id": "solo_ending"},
                ),
                QuestEffect(
                    effect_id="purification.solo_ending.exp",
                    effect_type="grant_exp",
                    payload={"amount": 300},
                ),
                QuestEffect(
                    effect_id="purification.solo_ending.item",
                    effect_type="grant_item",
                    payload={"item_id": "silk_ribbon", "quantity": 1},
                ),
            ),
        ),
    ),
))

# ---- Vertical slice: side quest 古井哭声（半魔人） ----
register_quest(QuestDefinition(
    id="side.half_demon",
    title="古井哭声",
    category="side",
    description="村中古井夜里传来诡异的哭声。"
                "酒窖里似乎藏着什么——半魔人的传闻是真的吗？",
    location="village_breeze",
    start_conditions=({
        "eq": {"fact": "global.main_story_stage", "value": "intro"},
    },),
    stages=(
        QuestStage(
            stage_id="investigate",
            objectives=(
                QuestObjective(type="talk", target="village_innkeeper"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="investigate_to_help",
                    target_stage="helped",
                    priority=1,
                    exclusive_group="half_demon_choice",
                    conditions=({"fact": "npc.half_demon.helped",
                                 "op": "eq", "value": True},),
                    effects=(
                        QuestEffect(
                            effect_id="half_demon.help.rep",
                            effect_type="grant_faction_reputation",
                            payload={"faction_id": "village_council", "amount": 10},
                        ),
                    ),
                ),
                QuestTransition(
                    transition_id="investigate_to_expose",
                    target_stage="exposed",
                    priority=2,
                    exclusive_group="half_demon_choice",
                    conditions=({"fact": "npc.half_demon.resolved",
                                 "op": "eq", "value": True},
                                {"fact": "npc.half_demon.helped",
                                 "op": "eq", "value": False}),
                    effects=(
                        QuestEffect(
                            effect_id="half_demon.expose.rep",
                            effect_type="grant_faction_reputation",
                            payload={"faction_id": "garrison", "amount": 5},
                        ),
                    ),
                ),
            ),
        ),
        QuestStage(
            stage_id="helped",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="half_demon.helped.set",
                    effect_type="set_fact",
                    payload={"fact_id": "npc.half_demon.resolved", "value": True},
                ),
                QuestEffect(
                    effect_id="half_demon.helped.exp",
                    effect_type="grant_exp",
                    payload={"amount": 80},
                ),
                QuestEffect(
                    effect_id="half_demon.helped.rep",
                    effect_type="grant_faction_reputation",
                    payload={"faction_id": "village_council", "amount": 5},
                ),
            ),
        ),
        QuestStage(
            stage_id="exposed",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="half_demon.exposed.set",
                    effect_type="set_fact",
                    payload={"fact_id": "npc.half_demon.resolved", "value": True},
                ),
                QuestEffect(
                    effect_id="half_demon.exposed.money",
                    effect_type="grant_money",
                    payload={"amount": 300},
                ),
                QuestEffect(
                    effect_id="half_demon.exposed.rep",
                    effect_type="grant_faction_reputation",
                    payload={"faction_id": "garrison", "amount": 10},
                ),
            ),
        ),
    ),
))


# ---- Companion recruitment quests (5 romanceable characters) ----

# ① 狼娘
register_quest(QuestDefinition(
    id="companion.wolf_girl",
    title="野性的相遇",
    category="side",
    description="在低语森林深处遇到一个狼族亚人少女。她受伤了、警惕着、但眼里有一丝求救的光。",
    location="whispering_forest",
    requires_level=2,
    stages=(
        QuestStage(
            stage_id="rescue",
            objectives=(
                QuestObjective(type="collect", target="bandage", count=1),
            ),
            transitions=(
                QuestTransition(
                    transition_id="rescue_to_recruit",
                    target_stage="recruited",
                    priority=0,
                    conditions=({"fact": "companion.wolf_girl.rescued",
                                 "op": "eq", "value": True},),
                ),
            ),
        ),
        QuestStage(
            stage_id="recruited",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="wolf_girl.recruit",
                    effect_type="join_companion",
                    payload={"companion_id": "wolf_girl"},
                ),
            ),
        ),
    ),
))

# ② 阿尔维娅王女
register_quest(QuestDefinition(
    id="companion.alvea_princess",
    title="银发的逃亡者",
    category="side",
    description="东大道上，一个银发少女正被奴隶贩子追捕。她自称是阿尔维娅的末裔。",
    location="border_town",
    requires_level=3,
    stages=(
        QuestStage(
            stage_id="rescue",
            objectives=(
                QuestObjective(type="kill", target="bandit", count=2),
            ),
            transitions=(
                QuestTransition(
                    transition_id="rescue_to_recruit",
                    target_stage="recruited",
                    priority=0,
                    conditions=({"fact": "companion.alvea_princess.rescued",
                                 "op": "eq", "value": True},),
                ),
            ),
        ),
        QuestStage(
            stage_id="recruited",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="alvea_princess.recruit",
                    effect_type="join_companion",
                    payload={"companion_id": "alvea_princess"},
                ),
            ),
        ),
    ),
))

# ③ 精灵末裔
register_quest(QuestDefinition(
    id="companion.elf_remnant",
    title="月光花园的守墓人",
    category="side",
    description="在阿尔维娅废墟附近的废弃哨站里，一个精灵蜷缩在月光照不到的角落。他还活着——但他不确定自己还想不想活。",
    location="alvea_ruins_outskirts",
    requires_level=4,
    stages=(
        QuestStage(
            stage_id="find",
            objectives=(
                QuestObjective(type="visit", target="alvea_ruins_waypoint"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="find_to_recruit",
                    target_stage="recruited",
                    priority=0,
                    conditions=({"fact": "companion.elf_remnant.found",
                                 "op": "eq", "value": True},),
                ),
            ),
        ),
        QuestStage(
            stage_id="recruited",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="elf_remnant.recruit",
                    effect_type="join_companion",
                    payload={"companion_id": "elf_remnant"},
                ),
            ),
        ),
    ),
))

# ④ 格尔海姆逃兵
register_quest(QuestDefinition(
    id="companion.gerheim_deserter",
    title="铁与血的逃兵",
    category="side",
    description="东大道上，一个女人正在被格尔海姆追兵围剿。她穿着改造过的军甲，手里的战斧比她的人还重。",
    location="border_town",
    requires_level=3,
    stages=(
        QuestStage(
            stage_id="rescue",
            objectives=(
                QuestObjective(type="kill", target="skeleton", count=3),
            ),
            transitions=(
                QuestTransition(
                    transition_id="rescue_to_recruit",
                    target_stage="recruited",
                    priority=0,
                    conditions=({"fact": "companion.gerheim_deserter.rescued",
                                 "op": "eq", "value": True},),
                ),
            ),
        ),
        QuestStage(
            stage_id="recruited",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="gerheim_deserter.recruit",
                    effect_type="join_companion",
                    payload={"companion_id": "gerheim_deserter"},
                ),
            ),
        ),
    ),
))

# ⑤ 村妇
register_quest(QuestDefinition(
    id="companion.cursed_villager",
    title="井边的诅咒",
    category="side",
    description="微风谷地附近的小路上，一个丰满的村妇蹲在路边发呆。她说她从井里打上了什么不该碰的东西。",
    location="whispering_forest",
    requires_level=2,
    stages=(
        QuestStage(
            stage_id="approach",
            objectives=(
                QuestObjective(type="talk", target="cursed_villager_encounter"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="approach_to_recruit",
                    target_stage="recruited",
                    priority=0,
                    conditions=({"fact": "companion.cursed_villager.helped",
                                 "op": "eq", "value": True},),
                ),
            ),
        ),
        QuestStage(
            stage_id="recruited",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="cursed_villager.recruit",
                    effect_type="join_companion",
                    payload={"companion_id": "cursed_villager"},
                ),
            ),
        ),
    ),
))


def get_quest_definition(quest_id: str) -> Optional[QuestDefinition]:
    """Look up a V2 definition; returns None if not registered."""
    return QUEST_DEFINITIONS_V2.get(quest_id)


# ---- Main quest: 大陆的救赎（接续净化使命后） ----
# Starts after main.purification completes (ruin_guardian defeated).
# Covers the full game: branch choice → mid-game → purification → finale.
register_quest(QuestDefinition(
    id="main.world_salvation",
    title="大陆的救赎",
    category="main",
    description="山丘遗迹的守卫者倒下了——但这只是开始。"
                "法珞莉丝的声音再次在耳边响起："
                "「这片大陆还有两个魔域……去看看吧。」",
    is_main=True,
    giver="法珞莉丝",
    location="hill_ruins",
    requires_level=4,
    stages=(
        # ── 分支选择 ──
        QuestStage(
            stage_id="branch_choice",
            objectives=(
                QuestObjective(type="discover", target="sp.hill_ruins.mural"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="choose_east",
                    target_stage="gerheim_path",
                    priority=0,
                    exclusive_group="salvation_path",
                    conditions=({"fact": "global.salvation_route",
                                 "op": "eq", "value": "gerheim"},),
                ),
                QuestTransition(
                    transition_id="choose_west",
                    target_stage="alvea_path",
                    priority=1,
                    exclusive_group="salvation_path",
                    conditions=({"fact": "global.salvation_route",
                                 "op": "eq", "value": "alvea"},),
                ),
                QuestTransition(
                    transition_id="choose_north",
                    target_stage="elf_path",
                    priority=2,
                    exclusive_group="salvation_path",
                    conditions=({"fact": "global.salvation_route",
                                 "op": "eq", "value": "elf"},),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.branch_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "branch_chosen"},
                ),
            ),
        ),
        # ── 格尔海姆路线 ──
        QuestStage(
            stage_id="gerheim_path",
            objectives=(
                QuestObjective(type="visit", target="iron_fortress"),
                QuestObjective(type="visit", target="gerheim_capital"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="gerheim_to_merged",
                    target_stage="purify_battlefield",
                    priority=0,
                    conditions=({"fact": "location.battlefield_ruins.entrance_unlocked",
                                 "op": "eq", "value": True},),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.gerheim_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "gerheim_path"},
                ),
            ),
        ),
        # ── 阿尔维娅路线 ──
        QuestStage(
            stage_id="alvea_path",
            objectives=(
                QuestObjective(type="visit", target="alvea_remnant_village"),
                QuestObjective(type="visit", target="mirror_lake"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="alvea_to_merged",
                    target_stage="purify_flesh",
                    priority=0,
                    conditions=({"fact": "location.flesh_cavern.entrance_unlocked",
                                 "op": "eq", "value": True},),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.alvea_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "alvea_path"},
                ),
            ),
        ),
        # ── 精灵圣域路线 ──
        QuestStage(
            stage_id="elf_path",
            objectives=(
                QuestObjective(type="visit", target="healing_forest"),
                QuestObjective(type="visit", target="elf_ruins"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="elf_to_purify",
                    target_stage="purify_battlefield",
                    priority=0,
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.elf_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "elf_path"},
                ),
            ),
        ),
        # ── 净化战场遗址 ──
        QuestStage(
            stage_id="purify_battlefield",
            objectives=(
                QuestObjective(type="defeat_boss", target="general_remnant"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="battlefield_to_finale",
                    target_stage="world_tree_finale",
                    priority=0,
                    conditions=({"fact": "global.boss_general_remnant_defeated",
                                 "op": "eq", "value": True},),
                    effects=(
                        QuestEffect(
                            effect_id="salvation.battlefield.done",
                            effect_type="set_fact",
                            payload={"fact_id": "ending.purified_realms",
                                     "value": 1},
                        ),
                    ),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.battlefield_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "battlefield_purify"},
                ),
            ),
        ),
        # ── 净化血肉之窟 ──
        QuestStage(
            stage_id="purify_flesh",
            objectives=(
                QuestObjective(type="defeat_boss", target="flesh_cavern_boss"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="flesh_to_finale",
                    target_stage="world_tree_finale",
                    priority=0,
                    conditions=({"fact": "global.boss_flesh_cavern_defeated",
                                 "op": "eq", "value": True},),
                    effects=(
                        QuestEffect(
                            effect_id="salvation.flesh.done",
                            effect_type="set_fact",
                            payload={"fact_id": "ending.purified_realms",
                                     "value": 2},
                        ),
                    ),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.flesh_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "flesh_purify"},
                ),
            ),
        ),
        # ── 世界树终局 ──
        QuestStage(
            stage_id="world_tree_finale",
            objectives=(
                QuestObjective(type="visit", target="world_tree_wreck"),
            ),
            transitions=(
                QuestTransition(
                    transition_id="finale_to_ember",
                    target_stage="ending_ember",
                    priority=10,
                    conditions=({"fact": "global.chosen_ending",
                                 "op": "eq", "value": "ember"},),
                ),
                QuestTransition(
                    transition_id="finale_to_sprout",
                    target_stage="ending_new_sprout",
                    priority=9,
                    conditions=({"fact": "global.chosen_ending",
                                 "op": "eq", "value": "new_sprout"},),
                ),
                QuestTransition(
                    transition_id="finale_to_god",
                    target_stage="ending_new_god",
                    priority=8,
                    conditions=({"fact": "global.chosen_ending",
                                 "op": "eq", "value": "new_god"},),
                ),
                QuestTransition(
                    transition_id="finale_to_hidden",
                    target_stage="ending_hidden",
                    priority=7,
                    conditions=({"fact": "global.chosen_ending",
                                 "op": "eq", "value": "hidden"},),
                ),
            ),
            on_enter=(
                QuestEffect(
                    effect_id="salvation.finale_enter",
                    effect_type="set_fact",
                    payload={"fact_id": "global.main_story_stage",
                             "value": "world_tree_finale"},
                ),
            ),
        ),
        # ── 结局：余烬 ──
        QuestStage(
            stage_id="ending_ember",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="salvation.ember_ending",
                    effect_type="unlock_ending",
                    payload={"ending_id": "ember"},
                ),
                QuestEffect(
                    effect_id="salvation.ember_exp",
                    effect_type="grant_exp",
                    payload={"amount": 1000},
                ),
            ),
        ),
        # ── 结局：新芽（真结局） ──
        QuestStage(
            stage_id="ending_new_sprout",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="salvation.sprout_ending",
                    effect_type="unlock_ending",
                    payload={"ending_id": "new_sprout"},
                ),
                QuestEffect(
                    effect_id="salvation.sprout_exp",
                    effect_type="grant_exp",
                    payload={"amount": 1500},
                ),
                QuestEffect(
                    effect_id="salvation.sprout_item",
                    effect_type="grant_item",
                    payload={"item_id": "new_birth_branch", "quantity": 1},
                ),
            ),
        ),
        # ── 结局：新神（堕落结局） ──
        QuestStage(
            stage_id="ending_new_god",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="salvation.god_ending",
                    effect_type="unlock_ending",
                    payload={"ending_id": "new_god"},
                ),
                QuestEffect(
                    effect_id="salvation.god_exp",
                    effect_type="grant_exp",
                    payload={"amount": 1200},
                ),
            ),
        ),
        # ── 结局：隐藏结局 ──
        QuestStage(
            stage_id="ending_hidden",
            objectives=(),
            is_terminal=True,
            terminal_state="completed",
            on_enter=(
                QuestEffect(
                    effect_id="salvation.hidden_ending",
                    effect_type="unlock_ending",
                    payload={"ending_id": "hidden"},
                ),
                QuestEffect(
                    effect_id="salvation.hidden_exp",
                    effect_type="grant_exp",
                    payload={"amount": 2000},
                ),
                QuestEffect(
                    effect_id="salvation.hidden_item",
                    effect_type="grant_item",
                    payload={"item_id": "world_tree_leaf_mantle", "quantity": 1},
                ),
            ),
        ),
    ),
))


def convert_legacy_quest(legacy: dict) -> QuestDefinition:
    """Convert a legacy QUESTS dict entry into a single-stage V2 definition.

    The single stage's objectives come from ``legacy["objectives"]``; its
    terminal_state is "completed". Rewards become stage on_exit effects.
    """
    quest_id = legacy["id"]
    objectives = []
    for obj in legacy.get("objectives", []):
        raw_type = obj["type"]
        target = obj.get("target", "")
        # Legacy "find" maps to v2 "discover": the player discovers the
        # search point that yields the item. We keep the item id as the
        # target so quest progression still keys off the item.
        if raw_type == "find":
            raw_type = "discover"
        objectives.append(QuestObjective(
            type=raw_type,
            target=target,
            count=obj.get("count", 1),
            choice_id=obj.get("choice_id", ""),
            value=obj.get("value"),
        ))
    rewards = legacy.get("rewards", {})
    exit_effects = []
    if rewards.get("money"):
        exit_effects.append(QuestEffect(
            effect_id=f"{quest_id}.reward.money",
            effect_type="grant_money",
            payload={"amount": rewards["money"]},
        ))
    if rewards.get("exp"):
        exit_effects.append(QuestEffect(
            effect_id=f"{quest_id}.reward.exp",
            effect_type="grant_exp",
            payload={"amount": rewards["exp"]},
        ))
    if rewards.get("reputation"):
        exit_effects.append(QuestEffect(
            effect_id=f"{quest_id}.reward.reputation",
            effect_type="grant_reputation",
            payload={"faction_id": "village", "amount": rewards["reputation"]},
        ))
    # Item rewards from legacy quest data
    for idx, item_entry in enumerate(legacy.get("rewards_items", [])):
        exit_effects.append(QuestEffect(
            effect_id=f"{quest_id}.reward.item_{idx}",
            effect_type="grant_item",
            payload={"item_id": item_entry["id"], "quantity": item_entry.get("qty", 1)},
        ))
    stage = QuestStage(
        stage_id="main",
        objectives=tuple(objectives),
        on_exit=tuple(exit_effects),
        is_terminal=True,
        terminal_state="completed",
    )
    return QuestDefinition(
        id=quest_id,
        title=legacy.get("name", quest_id),
        category="main" if legacy.get("is_main") else "side",
        description=legacy.get("description", ""),
        initial_stage="main",
        stages=(stage,),
        failure_policy="permanent" if legacy.get("is_main") else "abandonable",
        is_main=bool(legacy.get("is_main")),
        giver=legacy.get("giver", ""),
        location=legacy.get("location", ""),
        requires_level=legacy.get("requires_level", 1),
        prerequisites=tuple(legacy.get("prerequisites", [])),
    )


__all__ = [
    "VALID_OBJECTIVE_TYPES",
    "VALID_EFFECT_TYPES",
    "QuestObjective",
    "QuestEffect",
    "QuestTransition",
    "QuestStage",
    "QuestDefinition",
    "QUEST_DEFINITIONS_V2",
    "register_quest",
    "get_quest_definition",
    "convert_legacy_quest",
]


# ---- Repeatable quests: 悬赏 ----
register_quest(QuestDefinition(
    id="repeatable.goblin_patrol",
    title="哥布林斥候清理",
    category="side",
    description="低语森林边缘的哥布林越来越频繁。清理3只。",
    location="village_breeze",
    requires_level=1,
    stages=(
        QuestStage(
            stage_id="hunt",
            objectives=(QuestObjective(type="kill", target="goblin", count=3),),
            transitions=(
                QuestTransition(transition_id="hunt_to_reward",
                                target_stage="reward", priority=0),
            ),
        ),
        QuestStage(stage_id="reward", objectives=(),
                   is_terminal=True, terminal_state="completed",
                   on_enter=(
                       QuestEffect(effect_id="goblin_patrol.money",
                                   effect_type="grant_money",
                                   payload={"amount": 2000}),
                       QuestEffect(effect_id="goblin_patrol.exp",
                                   effect_type="grant_exp",
                                   payload={"amount": 150}),
                   )),
    ),
))
register_quest(QuestDefinition(
    id="repeatable.bandit_suppression",
    title="东大道盗匪压制",
    category="side",
    description="东大道盗匪威胁商路。击败4名强盗。",
    location="border_town",
    requires_level=3,
    stages=(
        QuestStage(
            stage_id="hunt",
            objectives=(QuestObjective(type="kill", target="bandit", count=4),),
            transitions=(
                QuestTransition(transition_id="hunt_to_reward",
                                target_stage="reward", priority=0),
            ),
        ),
        QuestStage(stage_id="reward", objectives=(),
                   is_terminal=True, terminal_state="completed",
                   on_enter=(
                       QuestEffect(effect_id="bandit_suppression.money",
                                   effect_type="grant_money",
                                   payload={"amount": 4000}),
                       QuestEffect(effect_id="bandit_suppression.exp",
                                   effect_type="grant_exp",
                                   payload={"amount": 300}),
                   )),
    ),
))
register_quest(QuestDefinition(
    id="repeatable.tear_plain_ghosts",
    title="涕泪平原亡魂安抚",
    category="side",
    description="泪之平原的亡魂愈发暴躁。击败5个阿尔维娅亡魂。",
    location="alvea_remnant_village",
    requires_level=4,
    stages=(
        QuestStage(
            stage_id="hunt",
            objectives=(QuestObjective(type="kill", target="alvea_soldier_ghost", count=5),),
            transitions=(
                QuestTransition(transition_id="hunt_to_reward",
                                target_stage="reward", priority=0),
            ),
        ),
        QuestStage(stage_id="reward", objectives=(),
                   is_terminal=True, terminal_state="completed",
                   on_enter=(
                       QuestEffect(effect_id="tear_plain_ghosts.money",
                                   effect_type="grant_money",
                                   payload={"amount": 5000}),
                       QuestEffect(effect_id="tear_plain_ghosts.exp",
                                   effect_type="grant_exp",
                                   payload={"amount": 400}),
                   )),
    ),
))
