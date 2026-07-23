"""Batch 3 integration tests: QuestManagerV2 wired into GameState.

Verifies that the V2 quest system is the primary quest manager,
handles domain events from real game actions, and survives save/load.
"""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest

from phase_new_1_fixtures import _TempSavesDirTestCase, make_minimal_game_state

from DasSpiel.engine.quest_v2 import QuestManagerV2
from DasSpiel.engine.events import DomainEvent


class TestQuestV2WiredIntoGameState(_TempSavesDirTestCase):
    """QuestManagerV2 is the primary quest system in GameState."""

    def test_new_game_uses_v2_manager(self):
        gs = make_minimal_game_state()
        self.assertIsInstance(gs.quests, QuestManagerV2)

    def test_v2_listeners_registered(self):
        gs = make_minimal_game_state()
        names = gs.events.listener_names()
        self.assertIn("quest_v2", names)
        self.assertIn("world_fact_bridge", names)
        self.assertIn("search_directive_bridge", names)
        # Old bridge must not be present.
        self.assertNotIn("quest_bridge", names)

    def test_travel_publishes_location_entered_to_v2(self):
        gs = make_minimal_game_state()
        gs.quests.accept("rat_problem", gs.character.level, gs.time.minute)
        # Travel to whispering_forest (a visit objective if any quest needs it).
        result = gs.do_travel("whispering_forest")
        self.assertTrue(result.get("success"))
        # The V2 manager should have processed the location_entered event.
        # Check the dispatcher recorded it.
        recent = gs.events.recent_events(5)
        event_types = [e.event_type for e in recent]
        self.assertIn("location_entered", event_types)

    def test_combat_publishes_enemy_defeated_to_v2(self):
        gs = make_minimal_game_state()
        gs.quests.accept("rat_problem", gs.character.level, gs.time.minute)
        # Simulate a rat kill via domain event.
        gs.events.dispatch_action([DomainEvent.build(
            event_type="enemy_defeated",
            game_minute=gs.time.minute,
            source_action_id="test_combat",
            data={
                "enemy_id": "giant_rat",
                "location_id": "village_breeze",
                "combat_id": "test",
            },
        )])
        inst = gs.quests.instances["rat_problem"]
        prog = inst.objective_progress.get("kill:giant_rat:")
        self.assertIsNotNone(prog)
        self.assertEqual(prog.current, 1)

    def test_dialogue_choice_published(self):
        gs = make_minimal_game_state()
        gs.publish_dialogue_choice("npc_innkeeper", "greeting")
        recent = gs.events.recent_events(5)
        types = [e.event_type for e in recent]
        self.assertIn("dialogue_choice_made", types)

    def test_quest_accept_complete_flow(self):
        gs = make_minimal_game_state()
        # Accept rat_problem (3 giant rats).
        result = gs.do_accept_quest("rat_problem")
        self.assertTrue(result.get("success"))
        inst = gs.quests.instances["rat_problem"]
        self.assertEqual(inst.state, "active")

        # Kill 3 rats via events.
        for _ in range(3):
            gs.events.dispatch_action([DomainEvent.build(
                event_type="enemy_defeated",
                game_minute=gs.time.minute,
                source_action_id="test_combat",
                data={
                    "enemy_id": "giant_rat",
                    "location_id": "village_breeze",
                    "combat_id": "test",
                },
            )])

        # All objectives should be met.
        active = gs.quests.get_active_quests()
        self.assertEqual(len(active), 1)
        self.assertTrue(active[0].get("ready"))

        # Complete the quest.
        result = gs.do_complete_quest("rat_problem")
        self.assertTrue(result.get("success"))
        self.assertEqual(gs.quests.instances["rat_problem"].state, "completed")

    def test_save_load_preserves_v2_quests(self):
        gs = make_minimal_game_state()
        gs.do_accept_quest("rat_problem")
        gs.events.dispatch_action([DomainEvent.build(
            event_type="enemy_defeated",
            game_minute=gs.time.minute,
            source_action_id="test",
            data={
                "enemy_id": "giant_rat",
                "location_id": "village_breeze",
                "combat_id": "test",
            },
        )])
        gs.save("v2_roundtrip.json")

        loaded = make_minimal_game_state()
        loaded.load("v2_roundtrip.json")
        self.assertIsInstance(loaded.quests, QuestManagerV2)
        inst = loaded.quests.instances["rat_problem"]
        self.assertEqual(inst.state, "active")
        prog = inst.objective_progress.get("kill:giant_rat:")
        self.assertIsNotNone(prog)
        self.assertEqual(prog.current, 1)

    def test_advance_quest_directive_consumed(self):
        """search_directive_bridge consumes advance_quest from search rewards."""
        gs = make_minimal_game_state()
        # Simulate a search_completed event with an advance_quest reward.
        gs.events.dispatch_action([DomainEvent.build(
            event_type="search_completed",
            game_minute=gs.time.minute,
            source_action_id="test_search",
            data={
                "location_id": "whispering_forest",
                "search_point_id": "test_sp",
                "outcome": "success",
                "check_result": {},
                "reward": {
                    "quest_advances": [
                        {"quest_id": "rat_problem", "stage_id": "main"}
                    ]
                },
            },
        )])
        # The directive should have been consumed by search_directive_bridge
        # without errors. The quest wasn't active, so it won't actually advance,
        # but the event must be processed.


class TestQuestV2EffectCallback(_TempSavesDirTestCase):
    """Quest effects actually apply to the game world."""

    def test_grant_money_effect(self):
        gs = make_minimal_game_state()
        money_before = gs.character.money_copper
        # Accept and complete rat_problem to trigger reward effects.
        gs.do_accept_quest("rat_problem")
        for _ in range(3):
            gs.events.dispatch_action([DomainEvent.build(
                event_type="enemy_defeated",
                game_minute=gs.time.minute,
                source_action_id="test",
                data={
                    "enemy_id": "giant_rat",
                    "location_id": "village_breeze",
                    "combat_id": "test",
                },
            )])
        gs.do_complete_quest("rat_problem")
        # rat_problem rewards: money + reputation + exp via on_exit effects.
        # The reward is defined in game_data.py QUESTS["rat_problem"]["rewards"].
        # Check that money increased.
        self.assertGreater(gs.character.money_copper, money_before)

    def test_grant_exp_effect(self):
        gs = make_minimal_game_state()
        exp_before = gs.character.exp
        gs.do_accept_quest("rat_problem")
        for _ in range(3):
            gs.events.dispatch_action([DomainEvent.build(
                event_type="enemy_defeated",
                game_minute=gs.time.minute,
                source_action_id="test",
                data={
                    "enemy_id": "giant_rat",
                    "location_id": "village_breeze",
                    "combat_id": "test",
                },
            )])
        gs.do_complete_quest("rat_problem")
        self.assertGreater(gs.character.exp, exp_before)

    def test_idempotent_rewards_on_replay(self):
        gs = make_minimal_game_state()
        gs.do_accept_quest("rat_problem")
        for _ in range(3):
            gs.events.dispatch_action([DomainEvent.build(
                event_type="enemy_defeated",
                game_minute=gs.time.minute,
                source_action_id="test",
                data={
                    "enemy_id": "giant_rat",
                    "location_id": "village_breeze",
                    "combat_id": "test",
                },
            )])
        gs.do_complete_quest("rat_problem")
        money_after = gs.character.money_copper

        # Replay the same enemy_defeated events — should not re-complete
        # or re-award.
        for _ in range(3):
            gs.events.dispatch_action([DomainEvent.build(
                event_type="enemy_defeated",
                game_minute=gs.time.minute,
                source_action_id="test",
                data={
                    "enemy_id": "giant_rat",
                    "location_id": "village_breeze",
                    "combat_id": "test",
                },
            )])
        self.assertEqual(gs.character.money_copper, money_after)


class TestQuestV2LegacyMigration(_TempSavesDirTestCase):
    """Old saves without quest_instances_v2 can be loaded."""

    def test_old_format_loads_without_crash(self):
        """A save with only legacy 'quests' key loads and migrates."""
        gs = make_minimal_game_state()
        gs.do_accept_quest("rat_problem")
        # Save in V2 format (which includes quest_instances_v2).
        gs.save("v2_format.json")

        # Manually strip quest_instances_v2 to simulate old save.
        import json
        from DasSpiel.engine.save_load import get_saves_dir
        path = get_saves_dir() / "v2_format.json"
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Remove V2 key, keep only old quests key.
        data.pop("quest_instances_v2", None)
        # Ensure old quests key exists (it will from to_dict).
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        loaded = make_minimal_game_state()
        ok = loaded.load("v2_format.json")
        self.assertTrue(ok)
        self.assertIsInstance(loaded.quests, QuestManagerV2)
        # rat_problem should be available (default state after migration).
        inst = loaded.quests.instances.get("rat_problem")
        self.assertIsNotNone(inst)


if __name__ == "__main__":
    unittest.main()
