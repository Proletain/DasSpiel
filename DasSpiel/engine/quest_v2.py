"""Quest state machine v2 — runtime instance + manager.

Spec: GameOC-MVP-Phase-NEW-1.md §8 (Batch 3)

This module lives alongside the legacy ``engine/quest.py``. The legacy
QuestState/QuestManager remain for one schema version as a compatibility
layer; new code routes through QuestInstanceV2 and QuestManagerV2.

Key invariants:
* Every applied effect is recorded by its commit key
  ``quest_id + stage_id + effect_id``; re-application is a no-op.
* Mutually exclusive transitions are tracked per-quest — once one fires,
  every other transition in the same ``exclusive_group`` is permanently
  disabled for that quest instance.
* Objective progress is rebuilt from world state on every evaluation, so
  ``collect`` objectives that become unsatisfied after selling an item
  flip back to "not met" automatically.
* Stage transitions are evaluated after every relevant DomainEvent; the
  first matching transition (by priority, then by transition_id) wins.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from ..data.quest_definitions import (
    QuestDefinition,
    QuestObjective,
    QuestEffect,
    QuestStage,
    QuestTransition,
    get_quest_definition,
    convert_legacy_quest,
    VALID_OBJECTIVE_TYPES,
)
from ..data.game_data import QUESTS as LEGACY_QUESTS


# ---------------------------------------------------------------------------
# Quest instance state
# ---------------------------------------------------------------------------

VALID_QUEST_STATES = (
    "locked", "available", "active", "completed", "failed", "expired", "cancelled"
)


@dataclass
class ObjectiveProgress:
    """Runtime progress for one objective."""

    objective_key: str
    current: int = 0
    met: bool = False
    # For 'before_deadline' and 'survive_until': the target minute.
    target_minute: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "objective_key": self.objective_key,
            "current": self.current,
            "met": self.met,
            "target_minute": self.target_minute,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ObjectiveProgress":
        return cls(
            objective_key=d["objective_key"],
            current=d.get("current", 0),
            met=d.get("met", False),
            target_minute=d.get("target_minute"),
        )


@dataclass
class QuestInstanceV2:
    """Runtime state of one quest instance."""

    quest_id: str
    state: str = "locked"
    current_stage: str = ""
    objective_progress: dict[str, ObjectiveProgress] = field(default_factory=dict)
    applied_effect_keys: set[str] = field(default_factory=set)
    fired_exclusive_groups: set[str] = field(default_factory=set)
    fired_transitions: set[str] = field(default_factory=set)
    accepted_minute: Optional[int] = None
    completed_minute: Optional[int] = None

    def __post_init__(self) -> None:
        if self.state not in VALID_QUEST_STATES:
            raise ValueError(f"QuestInstanceV2[{self.quest_id}] bad state {self.state!r}")

    def to_dict(self) -> dict:
        return {
            "quest_id": self.quest_id,
            "state": self.state,
            "current_stage": self.current_stage,
            "objective_progress": {k: v.to_dict() for k, v in self.objective_progress.items()},
            "applied_effect_keys": sorted(self.applied_effect_keys),
            "fired_exclusive_groups": sorted(self.fired_exclusive_groups),
            "fired_transitions": sorted(self.fired_transitions),
            "accepted_minute": self.accepted_minute,
            "completed_minute": self.completed_minute,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "QuestInstanceV2":
        return cls(
            quest_id=d["quest_id"],
            state=d.get("state", "locked"),
            current_stage=d.get("current_stage", ""),
            objective_progress={
                k: ObjectiveProgress.from_dict(v)
                for k, v in d.get("objective_progress", {}).items()
            },
            applied_effect_keys=set(d.get("applied_effect_keys", [])),
            fired_exclusive_groups=set(d.get("fired_exclusive_groups", [])),
            fired_transitions=set(d.get("fired_transitions", [])),
            accepted_minute=d.get("accepted_minute"),
            completed_minute=d.get("completed_minute"),
        )


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------

class QuestManagerV2:
    """Manages V2 quest instances.

    The manager is constructed with a snapshot of quest definitions
    (V2 first, legacy fallback). It exposes ``accept``, ``abandon``,
    ``handle_domain_event`` (called by the dispatcher) and query helpers
    used by the controller/UI.
    """

    def __init__(self):
        self.instances: dict[str, QuestInstanceV2] = {}
        self.definitions: dict[str, QuestDefinition] = {}
        self._load_definitions()

    def _load_definitions(self) -> None:
        """Load V2 definitions first; fall back to legacy conversion."""
        # Start with V2-registered definitions.
        from ..data.quest_definitions import QUEST_DEFINITIONS_V2
        for qid, qdef in QUEST_DEFINITIONS_V2.items():
            self.definitions[qid] = qdef
        # Convert any legacy quest that does not yet have a V2 definition.
        for qid, legacy in LEGACY_QUESTS.items():
            if qid in self.definitions:
                continue
            self.definitions[qid] = convert_legacy_quest(legacy)
        # Initialise an instance for every known quest.
        for qid, qdef in self.definitions.items():
            self.instances[qid] = QuestInstanceV2(quest_id=qid, state="locked")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def initialize(self, world_facts=None) -> None:
        """Evaluate start_conditions via WorldFactStore, then legacy prerequisites."""
        for qid, qdef in self.definitions.items():
            inst = self.instances[qid]
            if inst.state != "locked":
                continue
            # V2 start_conditions: evaluate against WorldFactStore.
            # Multiple conditions = AND (all must pass).
            if qdef.start_conditions and world_facts is not None:
                if not all(world_facts.matches(c) for c in qdef.start_conditions):
                    continue
            # Legacy prerequisites: every prerequisite quest must be completed.
            if qdef.prerequisites:
                all_done = all(
                    self.instances[p].state == "completed"
                    for p in qdef.prerequisites
                    if p in self.instances
                )
                if not all_done:
                    continue
            inst.state = "available"

    def accept(self, quest_id: str, level: int, game_minute: int = 0) -> str:
        if quest_id not in self.instances:
            return "未知任务"
        inst = self.instances[quest_id]
        if inst.state != "available":
            return f"任务状态不是可接取（当前：{inst.state}）"
        qdef = self.definitions[quest_id]
        if level < qdef.requires_level:
            return f"需要等级 {qdef.requires_level}"
        inst.state = "active"
        inst.current_stage = qdef.initial_stage
        inst.accepted_minute = game_minute
        # Initialise objective progress for the initial stage.
        self._init_stage_progress(inst, qdef.initial_stage)
        # Apply on_enter effects for the initial stage (idempotent).
        stage = qdef.get_stage(qdef.initial_stage)
        if stage:
            self._apply_effects(inst, stage.on_enter, stage.stage_id, game_minute)
        return ""

    def abandon(self, quest_id: str) -> str:
        if quest_id not in self.instances:
            return "未知任务"
        inst = self.instances[quest_id]
        if inst.state != "active":
            return "只能放弃进行中的任务"
        qdef = self.definitions[quest_id]
        if qdef.is_main or qdef.failure_policy == "permanent":
            return "主线任务不能放弃"
        inst.state = "cancelled"
        return ""

    def complete(self, quest_id: str, character, current_location: str = "",
                 game_minute: int = 0) -> dict:
        """Manual completion path.

        Checks that all current-stage objectives are met, removes collect-type
        items, fires the first available transition (or marks terminal), and
        returns progress info for the UI.
        """
        if quest_id not in self.instances:
            return {"error": "未知任务"}
        inst = self.instances[quest_id]
        if inst.state not in ("active",):
            return {"error": f"任务状态不是可交付（当前：{inst.state}）"}
        qdef = self.definitions[quest_id]
        if current_location and qdef.location and current_location != qdef.location:
            loc_name = LEGACY_QUESTS.get(quest_id, {}).get("name", qdef.location)
            return {"error": f"必须在 {loc_name} 交付此任务"}
        # Verify all current-stage objectives are met.
        stage = qdef.get_stage(inst.current_stage)
        if stage is None:
            return {"error": "任务阶段无效"}
        all_met = self._evaluate_stage(inst, stage, character, current_location, game_minute)
        if not all_met:
            return {"error": "任务目标未完成"}
        # Remove collected items before applying effects.
        for obj in stage.objectives:
            if obj.type == "collect" and character is not None:
                character.remove_item(obj.target, obj.count)
        # Fire the first available transition (or mark terminal).
        fired = self._try_advance(inst, qdef, character, current_location, game_minute)
        if not fired and stage.is_terminal:
            self._mark_terminal(inst, stage, game_minute)
        return {"name": qdef.title}

    # ------------------------------------------------------------------
    # DomainEvent handling — called by EventDispatcher
    # ------------------------------------------------------------------

    def handle_domain_event(self, ev, character=None, current_location_id: str = "",
                            world_facts=None, game_minute: int = 0) -> list:
        """Process a DomainEvent, updating objective progress.

        Returns a list of (event_type, data) tuples for any quest_stage_changed
        events the dispatcher should publish. The caller (GameState) is
        responsible for actually publishing them.
        """
        emitted = []
        et = ev.event_type
        data = ev.data
        for qid, inst in self.instances.items():
            if inst.state != "active":
                continue
            qdef = self.definitions[qid]
            stage = qdef.get_stage(inst.current_stage)
            if stage is None:
                continue
            updated = False
            for obj in stage.objectives:
                prog = inst.objective_progress.get(obj.key)
                if prog is None:
                    prog = ObjectiveProgress(objective_key=obj.key)
                    inst.objective_progress[obj.key] = prog
                # 'collect' objectives can flip back when items are sold, so
                # we always re-evaluate them on inventory_changed events
                # even if they were previously met.
                if prog.met and not (obj.type == "collect" and et == "inventory_changed"):
                    continue
                if self._update_objective_for_event(obj, prog, et, data, game_minute):
                    updated = True
                elif obj.type == "collect" and et == "inventory_changed":
                    # Force a re-evaluation pass.
                    updated = True
            if updated:
                # Re-evaluate the stage; if all met, try to advance.
                all_met = self._evaluate_stage(inst, stage, character, current_location_id, game_minute)
                if all_met:
                    old_stage = inst.current_stage
                    fired = self._try_advance(inst, qdef, character, current_location_id, game_minute)
                    if fired:
                        emitted.append(("quest_stage_changed", {
                            "quest_id": qid,
                            "old_stage": old_stage,
                            "new_stage": inst.current_stage,
                        }))
                    # NOTE: when no transition fires and the stage is terminal,
                    # we DO NOT auto-complete here. Completion requires an
                    # explicit complete() call (manual delivery at the quest
                    # giver). This matches §8.4: "收集物品后出售导致数量不足
                    # 时，交付条件重新变为未满足" — the quest stays active
                    # until the player chooses to deliver.
        return emitted

    def _update_objective_for_event(self, obj: QuestObjective, prog: ObjectiveProgress,
                                    et: str, data: dict, game_minute: int) -> bool:
        """Update one objective's progress based on an event. Returns True if changed."""
        changed = False
        if obj.type == "kill" and et == "enemy_defeated":
            if data.get("enemy_id") == obj.target:
                prog.current = min(prog.current + 1, obj.count)
                if prog.current >= obj.count:
                    prog.met = True
                changed = True
        elif obj.type == "collect" and et == "inventory_changed":
            if data.get("item_id") == obj.target:
                # Progress is rebuilt from current inventory in _evaluate_stage;
                # here we just flag that something changed.
                changed = True
        elif obj.type == "visit" and et == "location_entered":
            if data.get("location_id") == obj.target:
                prog.met = True
                changed = True
        elif obj.type == "discover" and et == "search_completed":
            if data.get("search_point_id") == obj.target:
                prog.met = True
                changed = True
        elif obj.type == "defeat_boss" and et == "boss_defeated":
            if data.get("enemy_id") == obj.target:
                prog.met = True
                changed = True
        elif obj.type == "talk" and et == "dialogue_choice_made":
            if data.get("npc_id") == obj.target:
                prog.met = True
                changed = True
        elif obj.type == "choose_dialogue" and et == "dialogue_choice_made":
            if (data.get("npc_id") == obj.target and
                    data.get("choice_id") == obj.choice_id):
                prog.met = True
                changed = True
        elif obj.type == "fact_equals" and et == "world_fact_changed":
            if data.get("fact_id") == obj.target:
                if data.get("new_value") == obj.value:
                    prog.met = True
                else:
                    prog.met = False
                changed = True
        elif obj.type == "before_deadline" and et == "time_advanced":
            # If the quest isn't completed by target_minute, it fails.
            # We don't fail here — _evaluate_stage checks the deadline.
            prog.target_minute = obj.target if isinstance(obj.target, int) else None
            changed = True
        elif obj.type == "survive_until" and et == "time_advanced":
            if isinstance(obj.target, int) and game_minute >= obj.target:
                prog.met = True
                changed = True
        return changed

    def _evaluate_stage(self, inst: QuestInstanceV2, stage: QuestStage,
                        character, current_location_id: str, game_minute: int) -> bool:
        """Re-evaluate every objective; update ``met`` for stateful types."""
        all_met = True
        for obj in stage.objectives:
            prog = inst.objective_progress.get(obj.key)
            if prog is None:
                prog = ObjectiveProgress(objective_key=obj.key)
                inst.objective_progress[obj.key] = prog
            if obj.type == "collect" and character is not None:
                # Rebuild from live inventory.
                have = character.count_item(obj.target)
                prog.current = min(have, obj.count)
                prog.met = (have >= obj.count)
            elif obj.type == "fact_equals" and hasattr(character, "_world_facts_ref"):
                # If we have a world_facts reference, re-check the fact.
                wf = character._world_facts_ref
                if wf and wf.has(obj.target):
                    prog.met = (wf.get(obj.target) == obj.value)
            elif obj.type == "before_deadline":
                # Mark failed if past deadline and quest still active.
                if isinstance(obj.target, int) and game_minute > obj.target:
                    # Failure is handled at stage level — we just note it.
                    prog.met = False
                    all_met = False
                    continue
                # Still within deadline: this objective is "met" (not yet failed).
                prog.met = True
            elif obj.type == "relationship_at_least":
                # Batch 7: evaluate via WorldFactStore faction reputation.
                wf = getattr(character, "_world_facts_ref", None) if character else None
                if wf is not None:
                    fact_id = f"faction.{obj.target}.reputation"
                    if wf.has(fact_id):
                        prog.met = (wf.get(fact_id) >= obj.value)
                    elif obj.target == "village" and wf.has("faction.village_council.reputation"):
                        prog.met = (wf.get("faction.village_council.reputation") >= obj.value)
                    # fallback: no matching fact → stays unmet
            if not prog.met:
                all_met = False
        return all_met

    def _try_advance(self, inst: QuestInstanceV2, qdef: QuestDefinition,
                     character, current_location_id: str, game_minute: int) -> bool:
        """Try to fire a transition out of the current stage."""
        stage = qdef.get_stage(inst.current_stage)
        if stage is None:
            return False
        # Sort transitions by priority ascending, then transition_id.
        transitions = sorted(
            stage.transitions,
            key=lambda t: (t.priority, t.transition_id)
        )
        for tr in transitions:
            if tr.transition_id in inst.fired_transitions:
                continue
            # Exclusive group: if another transition in the same group fired,
            # this one is permanently disabled.
            if tr.exclusive_group and tr.exclusive_group in inst.fired_exclusive_groups:
                continue
            # Evaluate conditions.
            if not self._conditions_met(tr.conditions, inst, character, game_minute):
                continue
            # Fire: apply on_exit of current stage, then transition effects,
            # then on_enter of target stage.
            self._apply_effects(inst, stage.on_exit, stage.stage_id, game_minute)
            self._apply_effects(inst, tr.effects, stage.stage_id, game_minute)
            inst.fired_transitions.add(tr.transition_id)
            if tr.exclusive_group:
                inst.fired_exclusive_groups.add(tr.exclusive_group)
            # Switch stage.
            old_stage = inst.current_stage
            inst.current_stage = tr.target_stage
            new_stage = qdef.get_stage(tr.target_stage)
            if new_stage:
                self._init_stage_progress(inst, new_stage.stage_id)
                self._apply_effects(inst, new_stage.on_enter, new_stage.stage_id, game_minute)
                # If the new stage is terminal, mark the quest done.
                if new_stage.is_terminal:
                    self._mark_terminal(inst, new_stage, game_minute)
            return True
        return False

    def _conditions_met(self, conditions: tuple[dict, ...], inst: QuestInstanceV2,
                        character, game_minute: int) -> bool:
        """Evaluate transition conditions. Each condition is a declarative dict.

        Currently supports a minimal subset: ``{"fact": fact_id, "op": "eq", "value": v}``,
        ``{"objective": objective_key, "op": "met"}``, and ``{"game_minute_gte": int}``.
        WorldFactStore-backed conditions are evaluated via character._world_facts_ref.
        """
        if not conditions:
            return True
        wf = getattr(character, "_world_facts_ref", None) if character else None
        for cond in conditions:
            if "fact" in cond:
                if wf is None or not wf.has(cond["fact"]):
                    return False
                current = wf.get(cond["fact"])
                op = cond.get("op", "eq")
                value = cond.get("value")
                if op == "eq" and current != value:
                    return False
                if op == "neq" and current == value:
                    return False
                if op == "gte":
                    if not (isinstance(current, (int, float)) and current >= value):
                        return False
                if op == "lte":
                    if not (isinstance(current, (int, float)) and current <= value):
                        return False
            elif "objective" in cond:
                key = cond["objective"]
                prog = inst.objective_progress.get(key)
                if prog is None or not prog.met:
                    return False
            elif "game_minute_gte" in cond:
                if game_minute < cond["game_minute_gte"]:
                    return False
        return True

    def _init_stage_progress(self, inst: QuestInstanceV2, stage_id: str) -> None:
        qdef = self.definitions.get(inst.quest_id)
        if qdef is None:
            return
        stage = qdef.get_stage(stage_id)
        if stage is None:
            return
        for obj in stage.objectives:
            if obj.key not in inst.objective_progress:
                inst.objective_progress[obj.key] = ObjectiveProgress(objective_key=obj.key)

    def _apply_effects(self, inst: QuestInstanceV2, effects: tuple[QuestEffect, ...],
                       stage_id: str, game_minute: int) -> list[QuestEffect]:
        """Apply effects idempotently. Returns the effects actually applied.

        The actual side-effects (grant_item, grant_money, etc.) are applied
        through a callback set by GameState; here we only record the commit
        keys. This keeps the quest manager pure and testable in isolation.
        """
        applied = []
        for eff in effects:
            commit_key = f"{inst.quest_id}:{stage_id}:{eff.effect_id}"
            if commit_key in inst.applied_effect_keys:
                continue
            inst.applied_effect_keys.add(commit_key)
            applied.append(eff)
        if applied and self._effect_callback is not None:
            for eff in applied:
                self._effect_callback(inst, stage_id, eff, game_minute)
        return applied

    # The effect callback is set by GameState when it wires the manager.
    _effect_callback: Optional[callable] = None

    def set_effect_callback(self, callback) -> None:
        self._effect_callback = callback

    def advance_quest_stage(self, quest_id: str, target_stage_id: str,
                            game_minute: int = 0) -> bool:
        """Force-advance a quest to a specific stage.

        Used by the ``advance_quest`` search-outcome directive to bypass
        normal transition conditions.  Only works on active quests.
        Returns True if the advance succeeded.
        """
        if quest_id not in self.instances:
            return False
        inst = self.instances[quest_id]
        if inst.state != "active":
            return False
        qdef = self.definitions.get(quest_id)
        if qdef is None:
            return False
        old_stage = inst.current_stage
        # Apply on_exit of current stage.
        cur_stage = qdef.get_stage(old_stage)
        if cur_stage:
            self._apply_effects(inst, cur_stage.on_exit, cur_stage.stage_id, game_minute)
        inst.current_stage = target_stage_id
        new_stage = qdef.get_stage(target_stage_id)
        if new_stage:
            self._init_stage_progress(inst, new_stage.stage_id)
            self._apply_effects(inst, new_stage.on_enter, new_stage.stage_id, game_minute)
            if new_stage.is_terminal:
                self._mark_terminal(inst, new_stage, game_minute)
        return True

    def _mark_terminal(self, inst: QuestInstanceV2, stage: QuestStage,
                       game_minute: int) -> None:
        # Apply the terminal stage's on_exit effects (e.g. final rewards)
        # before flipping the quest state. Idempotent via commit keys.
        self._apply_effects(inst, stage.on_exit, stage.stage_id, game_minute)
        if stage.terminal_state == "completed":
            inst.state = "completed"
            inst.completed_minute = game_minute
        elif stage.terminal_state == "failed":
            inst.state = "failed"
            inst.completed_minute = game_minute

    # ------------------------------------------------------------------
    # Query helpers
    # ------------------------------------------------------------------

    def get_available_quests(self, location_id: str, level: int) -> list[dict]:
        out = []
        for qid, inst in self.instances.items():
            if inst.state != "available":
                continue
            qdef = self.definitions[qid]
            if qdef.giver and qdef.location and qdef.location != location_id:
                continue
            if level < qdef.requires_level:
                continue
            out.append({
                "id": qid, "name": qdef.title, "description": qdef.description,
                "rewards": {},  # V2 rewards are stage-driven; expose as empty for legacy UI
            })
        return out

    def get_active_quests(self) -> list[dict]:
        out = []
        for qid, inst in self.instances.items():
            if inst.state not in ("active",):
                continue
            qdef = self.definitions[qid]
            stage = qdef.get_stage(inst.current_stage)
            objectives_summary = []
            all_met = True
            if stage:
                for obj in stage.objectives:
                    prog = inst.objective_progress.get(obj.key)
                    met = bool(prog and prog.met)
                    current = prog.current if prog else 0
                    objectives_summary.append({
                        "type": obj.type, "target": obj.target,
                        "required": obj.count, "current": current, "met": met,
                    })
                    if not met:
                        all_met = False
            out.append({
                "id": qid, "name": qdef.title, "state": inst.state,
                "stage": inst.current_stage, "objectives": objectives_summary,
                "ready": all_met,
            })
        return out

    def update_objectives_legacy(self, game_state) -> None:
        """Compatibility shim for old controller code that calls
        ``quests.update_objectives(character)`` after combat.

        Re-evaluates collect objectives for all active quests using the
        character's current inventory.  V2 quest events are normally
        handled by the dispatcher listener; this covers the post-combat
        drop path.
        """
        character = game_state.character
        for qid, inst in self.instances.items():
            if inst.state != "active":
                continue
            qdef = self.definitions.get(qid)
            if qdef is None:
                continue
            stage = qdef.get_stage(inst.current_stage)
            if stage is None:
                continue
            for obj in stage.objectives:
                if obj.type == "collect" and character is not None:
                    prog = inst.objective_progress.get(obj.key)
                    if prog is None:
                        prog = ObjectiveProgress(objective_key=obj.key)
                        inst.objective_progress[obj.key] = prog
                    have = character.count_item(obj.target)
                    prog.current = min(have, obj.count)
                    prog.met = (have >= obj.count)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "instances": {qid: inst.to_dict() for qid, inst in self.instances.items()},
        }

    @classmethod
    def from_dict(cls, d: dict | None) -> "QuestManagerV2":
        mgr = cls()
        d = d or {}
        for qid, inst_data in d.get("instances", {}).items():
            if qid in mgr.instances:
                mgr.instances[qid] = QuestInstanceV2.from_dict(inst_data)
        return mgr


__all__ = [
    "QuestInstanceV2",
    "QuestManagerV2",
    "ObjectiveProgress",
    "VALID_QUEST_STATES",
]
