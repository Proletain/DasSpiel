"""Batch 3 tests: quest state machine v2 (GameOC-MVP-Phase-NEW-1.md §8)."""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest

from phase_new_1_fixtures import _TempSavesDirTestCase, FIXED_SEED

from DasSpiel.data.quest_definitions import (
    QuestDefinition, QuestStage, QuestObjective, QuestTransition,
    QuestEffect, register_quest, QUEST_DEFINITIONS_V2,
    convert_legacy_quest, get_quest_definition,
)
from DasSpiel.data.game_data import QUESTS as LEGACY_QUESTS
from DasSpiel.engine.quest_v2 import (
    QuestInstanceV2, QuestManagerV2, ObjectiveProgress, VALID_QUEST_STATES,
)
from DasSpiel.engine.events import DomainEvent
from DasSpiel.engine.character import Character


class _DummyCharacter:
    """Minimal stand-in for tests that need inventory accounting."""
    def __init__(self):
        self.inventory = []
        self.village_reputation = 0
        self._world_facts_ref = None
    def count_item(self, item_id):
        n = 0
        for it in self.inventory:
            if it["id"] == item_id:
                n += it["qty"]
        return n


def _build_two_branch_quest() -> QuestDefinition:
    """Build the §8.4互斥结局 fixture: a quest with two mutually exclusive endings."""
    stage_intro = QuestStage(
        stage_id="intro",
        objectives=(QuestObjective(type="visit", target="hill_ruins"),),
        transitions=(
            QuestTransition(
                transition_id="to_a",
                target_stage="ending_a",
                priority=10,
                effects=(QuestEffect(
                    effect_id="a.marker",
                    effect_type="set_fact",
                    payload={"fact_id": "player.chosen_faction", "value": "village_council"},
                ),),
                exclusive_group="climax",
            ),
            QuestTransition(
                transition_id="to_b",
                target_stage="ending_b",
                priority=20,
                effects=(QuestEffect(
                    effect_id="b.marker",
                    effect_type="set_fact",
                    payload={"fact_id": "player.chosen_faction", "value": "ruin_researchers"},
                ),),
                exclusive_group="climax",
            ),
        ),
    )
    stage_a = QuestStage(
        stage_id="ending_a",
        is_terminal=True,
        terminal_state="completed",
        on_exit=(QuestEffect(
            effect_id="ending_a.reward",
            effect_type="grant_money",
            payload={"amount": 5000},
        ),),
    )
    stage_b = QuestStage(
        stage_id="ending_b",
        is_terminal=True,
        terminal_state="completed",
        on_exit=(QuestEffect(
            effect_id="ending_b.reward",
            effect_type="grant_exp",
            payload={"amount": 300},
        ),),
    )
    return QuestDefinition(
        id="test_mutual_exclusion",
        title="互斥结局测试",
        category="main",
        is_main=True,
        initial_stage="intro",
        stages=(stage_intro, stage_a, stage_b),
        failure_policy="permanent",
    )


class TestQuestDefinitionValidation(unittest.TestCase):
    """§8.1: definition dataclasses reject malformed input."""

    def test_objective_unknown_type_rejected(self):
        with self.assertRaises(ValueError):
            QuestObjective(type="bogus", target="x")

    def test_effect_unknown_type_rejected(self):
        with self.assertRaises(ValueError):
            QuestEffect(effect_id="e1", effect_type="bogus")

    def test_quest_definition_requires_stages(self):
        with self.assertRaises(ValueError):
            QuestDefinition(id="q", title="Q", stages=())

    def test_quest_definition_initial_stage_must_exist(self):
        stage = QuestStage(stage_id="s1")
        with self.assertRaises(ValueError):
            QuestDefinition(id="q", title="Q", stages=(stage,), initial_stage="other")

    def test_terminal_state_validated(self):
        with self.assertRaises(ValueError):
            QuestStage(stage_id="s", is_terminal=True, terminal_state="bogus")

    def test_legacy_conversion_produces_single_stage(self):
        legacy = LEGACY_QUESTS["rat_problem"]
        qdef = convert_legacy_quest(legacy)
        self.assertEqual(qdef.id, "rat_problem")
        self.assertEqual(len(qdef.stages), 1)
        self.assertEqual(qdef.stages[0].stage_id, "main")
        self.assertTrue(qdef.stages[0].is_terminal)
        self.assertEqual(qdef.stages[0].terminal_state, "completed")


class TestQuestInstanceV2States(unittest.TestCase):
    """§8.2: locked → available → active → completed."""

    def test_all_states_valid(self):
        for s in ("locked", "available", "active", "completed", "failed", "expired", "cancelled"):
            self.assertIn(s, VALID_QUEST_STATES)

    def test_bad_state_rejected(self):
        with self.assertRaises(ValueError):
            QuestInstanceV2(quest_id="x", state="bogus")

    def test_roundtrip_preserves_state(self):
        inst = QuestInstanceV2(quest_id="q", state="active", current_stage="s1")
        inst.applied_effect_keys.add("q:s1:e1")
        inst.fired_exclusive_groups.add("climax")
        inst.objective_progress["kill:goblin"] = ObjectiveProgress(
            objective_key="kill:goblin", current=2, met=False
        )
        data = inst.to_dict()
        restored = QuestInstanceV2.from_dict(data)
        self.assertEqual(restored.state, "active")
        self.assertEqual(restored.current_stage, "s1")
        self.assertIn("q:s1:e1", restored.applied_effect_keys)
        self.assertIn("climax", restored.fired_exclusive_groups)
        self.assertEqual(restored.objective_progress["kill:goblin"].current, 2)


class TestQuestManagerV2Lifecycle(unittest.TestCase):
    """§8.2: accept/abandon/complete flow with idempotent rewards."""

    def setUp(self):
        self.mgr = QuestManagerV2()
        self.mgr.initialize()
        self.char = _DummyCharacter()

    def test_initialize_makes_no_start_quests_available(self):
        # rat_problem has no prerequisites -> available.
        self.assertEqual(self.mgr.instances["rat_problem"].state, "available")
        # goblin_harassment has prerequisites -> locked.
        self.assertEqual(self.mgr.instances["goblin_harassment"].state, "locked")

    def test_accept_wrong_state_rejected(self):
        err = self.mgr.accept("goblin_harassment", level=1, game_minute=100)
        self.assertIn("状态", err)

    def test_accept_level_gate(self):
        err = self.mgr.accept("ruin_key_search", level=1, game_minute=100)
        self.assertIn("等级", err)

    def test_accept_sets_active_and_initial_stage(self):
        err = self.mgr.accept("rat_problem", level=1, game_minute=100)
        self.assertEqual(err, "")
        inst = self.mgr.instances["rat_problem"]
        self.assertEqual(inst.state, "active")
        self.assertEqual(inst.current_stage, "main")
        self.assertEqual(inst.accepted_minute, 100)

    def test_abandon_main_quest_rejected(self):
        self.mgr.accept("ruin_key_search", level=2, game_minute=100)
        err = self.mgr.abandon("ruin_key_search")
        self.assertIn("主线", err)

    def test_abandon_side_quest_allowed(self):
        self.mgr.accept("rat_problem", level=1, game_minute=100)
        err = self.mgr.abandon("rat_problem")
        self.assertEqual(err, "")
        self.assertEqual(self.mgr.instances["rat_problem"].state, "cancelled")


class TestQuestManagerV2Events(unittest.TestCase):
    """§8.4: unaccepted-quest kills don't count; collect flips back when sold."""

    def setUp(self):
        self.mgr = QuestManagerV2()
        self.mgr.initialize()
        self.char = _DummyCharacter()

    def _ev(self, et, data):
        return DomainEvent.build(
            event_type=et, game_minute=100, source_action_id="t", data=data
        )

    def test_kill_before_accept_does_not_count(self):
        # rat_problem not accepted; a kill event should not advance progress.
        self.mgr.handle_domain_event(
            self._ev("enemy_defeated", {
                "enemy_id": "giant_rat", "location_id": "village_breeze",
                "combat_id": "c1",
            }),
            character=self.char, current_location_id="village_breeze", game_minute=100,
        )
        inst = self.mgr.instances["rat_problem"]
        # No objective progress recorded (quest not active).
        self.assertEqual(len(inst.objective_progress), 0)

    def test_kill_after_accept_counts(self):
        self.mgr.accept("rat_problem", level=1, game_minute=100)
        for _ in range(3):
            self.mgr.handle_domain_event(
                self._ev("enemy_defeated", {
                    "enemy_id": "giant_rat", "location_id": "village_breeze",
                    "combat_id": "c1",
                }),
                character=self.char, current_location_id="village_breeze", game_minute=100,
            )
        inst = self.mgr.instances["rat_problem"]
        prog = inst.objective_progress["kill:giant_rat:"]
        self.assertEqual(prog.current, 3)
        self.assertTrue(prog.met)

    def test_collect_flips_back_when_sold(self):
        # Build a side quest with a collect objective.
        # wolf_pelt_collection already exists as a legacy quest.
        self.mgr.accept("wolf_pelt_collection", level=1, game_minute=100)
        # Add 2 pelts -> objective met.
        self.char.inventory.append({"id": "wolf_pelt", "qty": 2})
        self.mgr.handle_domain_event(
            self._ev("inventory_changed", {
                "item_id": "wolf_pelt", "old_count": 0, "new_count": 2, "reason": "drop",
            }),
            character=self.char, current_location_id="border_town", game_minute=100,
        )
        inst = self.mgr.instances["wolf_pelt_collection"]
        prog = inst.objective_progress["collect:wolf_pelt:"]
        self.assertTrue(prog.met)
        # Sell 1 -> only 1 left -> objective no longer met.
        self.char.inventory = [{"id": "wolf_pelt", "qty": 1}]
        self.mgr.handle_domain_event(
            self._ev("inventory_changed", {
                "item_id": "wolf_pelt", "old_count": 2, "new_count": 1, "reason": "sell",
            }),
            character=self.char, current_location_id="border_town", game_minute=110,
        )
        self.assertFalse(prog.met)


class TestQuestManagerV2MutualExclusion(unittest.TestCase):
    """§8.4: a two-branch quest can only enter one ending."""

    def setUp(self):
        # Clean registry before registering.
        QUEST_DEFINITIONS_V2.pop("test_mutual_exclusion", None)
        self.qdef = _build_two_branch_quest()
        register_quest(self.qdef)
        self.mgr = QuestManagerV2()
        self.mgr.initialize()
        self.char = _DummyCharacter()
        self.applied = []
        self.mgr.set_effect_callback(
            lambda inst, stage_id, eff, minute: self.applied.append((inst.quest_id, stage_id, eff.effect_id))
        )

    def tearDown(self):
        QUEST_DEFINITIONS_V2.pop("test_mutual_exclusion", None)

    def test_visit_triggers_first_transition(self):
        self.mgr.accept("test_mutual_exclusion", level=1, game_minute=100)
        self.mgr.handle_domain_event(
            DomainEvent.build(
                event_type="location_entered", game_minute=200,
                source_action_id="t",
                data={"from_id": "x", "location_id": "hill_ruins", "route_id": "r"},
            ),
            character=self.char, current_location_id="hill_ruins", game_minute=200,
        )
        inst = self.mgr.instances["test_mutual_exclusion"]
        # First transition (priority 10) should have fired.
        self.assertEqual(inst.current_stage, "ending_a")
        self.assertIn("to_a", inst.fired_transitions)
        self.assertIn("climax", inst.fired_exclusive_groups)
        self.assertEqual(inst.state, "completed")

    def test_other_branch_permanently_disabled(self):
        self.mgr.accept("test_mutual_exclusion", level=1, game_minute=100)
        # Fire branch A.
        self.mgr.handle_domain_event(
            DomainEvent.build(
                event_type="location_entered", game_minute=200,
                source_action_id="t",
                data={"from_id": "x", "location_id": "hill_ruins", "route_id": "r"},
            ),
            character=self.char, current_location_id="hill_ruins", game_minute=200,
        )
        inst = self.mgr.instances["test_mutual_exclusion"]
        self.assertEqual(inst.state, "completed")
        # Try to fire branch B — should be impossible (quest already completed
        # and the exclusive group is recorded).
        self.assertIn("climax", inst.fired_exclusive_groups)
        # Even if we reset state to active, branch B's transition is disabled.
        inst.state = "active"
        inst.current_stage = "intro"
        fired = self.mgr._try_advance(inst, self.qdef, self.char, "hill_ruins", 300)
        self.assertFalse(fired)


class TestQuestManagerV2IdempotentRewards(unittest.TestCase):
    """§8.4: stage effects fire exactly once across save/load and replay."""

    def setUp(self):
        QUEST_DEFINITIONS_V2.pop("test_mutual_exclusion", None)
        self.qdef = _build_two_branch_quest()
        register_quest(self.qdef)
        self.mgr = QuestManagerV2()
        self.mgr.initialize()
        self.char = _DummyCharacter()
        self.applied = []
        self.mgr.set_effect_callback(
            lambda inst, stage_id, eff, minute: self.applied.append((inst.quest_id, stage_id, eff.effect_id))
        )

    def tearDown(self):
        QUEST_DEFINITIONS_V2.pop("test_mutual_exclusion", None)

    def test_reward_applied_once(self):
        self.mgr.accept("test_mutual_exclusion", level=1, game_minute=100)
        # Fire the visit -> branch A -> ending_a reward.
        self.mgr.handle_domain_event(
            DomainEvent.build(
                event_type="location_entered", game_minute=200,
                source_action_id="t",
                data={"from_id": "x", "location_id": "hill_ruins", "route_id": "r"},
            ),
            character=self.char, current_location_id="hill_ruins", game_minute=200,
        )
        # Save and restore.
        data = self.mgr.to_dict()
        restored = QuestManagerV2.from_dict(data)
        restored.set_effect_callback(
            lambda inst, stage_id, eff, minute: self.applied.append((inst.quest_id, stage_id, eff.effect_id))
        )
        # Replay the same event — should not re-apply any effect.
        restored.handle_domain_event(
            DomainEvent.build(
                event_type="location_entered", game_minute=200,
                source_action_id="t",
                data={"from_id": "x", "location_id": "hill_ruins", "route_id": "r"},
            ),
            character=self.char, current_location_id="hill_ruins", game_minute=200,
        )
        # Only the original 3 effects (a.marker on transition, ending_a.reward on terminal).
        # Re-applying the same event must not fire them again.
        marker_count = sum(1 for _, _, eid in self.applied if eid == "a.marker")
        reward_count = sum(1 for _, _, eid in self.applied if eid == "ending_a.reward")
        self.assertEqual(marker_count, 1, "transition effect must be applied once")
        self.assertEqual(reward_count, 1, "terminal reward must be applied once")


class TestQuestManagerV2Persistence(unittest.TestCase):
    """Save/load round-trip preserves every field."""

    def setUp(self):
        self.mgr = QuestManagerV2()
        self.mgr.initialize()

    def test_roundtrip_preserves_state(self):
        self.mgr.accept("rat_problem", level=1, game_minute=100)
        data = self.mgr.to_dict()
        restored = QuestManagerV2.from_dict(data)
        self.assertEqual(restored.instances["rat_problem"].state, "active")
        self.assertEqual(restored.instances["rat_problem"].current_stage, "main")
        self.assertEqual(restored.instances["rat_problem"].accepted_minute, 100)
        # Locked quest stays locked.
        self.assertEqual(restored.instances["goblin_harassment"].state, "locked")


if __name__ == "__main__":
    unittest.main()
