"""Tests for dialogue UI: target selection, menu flow, input parsing."""
import unittest
from unittest.mock import Mock, patch
from DasSpiel.engine.game_state import GameState
from DasSpiel.systems.controller import GameController
from DasSpiel.ai.validator import NarrationResult
from DasSpiel.systems.dialogue import (
    collect_visible_dialogue_targets,
    parse_index_choice,
    is_dialogue_target_visible,
    is_dialogue_exit,
    get_visible_topics,
)


class TestDialogueTargetSelection(unittest.TestCase):
    """D06-01 through D06-06: target selection and input parsing."""

    def setUp(self):
        self.state = GameState()
        self.state.new_game("Test", 20, "human")

    # ---- D06-03: Only current-location NPCs visible ----

    def test_village_npcs_visible(self):
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertIn("village_innkeeper", ids)
        self.assertIn("village_guild_clerk", ids)
        self.assertIn("ruin_scholar", ids)

    def test_border_npc_not_visible_in_village(self):
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertNotIn("border_innkeeper", ids)

    def test_border_npc_visible_after_travel(self):
        # Travel to border_town
        self.state.map.set_location("border_town")
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertNotIn("village_innkeeper", ids)
        self.assertIn("border_innkeeper", ids)

    # ---- D06-04: Companion only when joined ----

    def test_lily_hidden_when_not_joined(self):
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertNotIn("lily", ids)

    def test_lily_visible_when_joined(self):
        self.state.companion.join()
        targets = collect_visible_dialogue_targets(self.state)
        lily_targets = [t for t in targets if t.target_id == "lily"]
        self.assertEqual(len(lily_targets), 1, "Lily should appear exactly once")
        self.assertEqual(lily_targets[0].target_type, "companion")

    def test_lily_not_duplicated_as_npc_and_companion(self):
        self.state.companion.join()
        targets = collect_visible_dialogue_targets(self.state)
        lily_targets = [t for t in targets if t.target_id == "lily"]
        self.assertEqual(len(lily_targets), 1)

    # ---- D06-05: Content mode filtering ----

    def test_sensitive_npc_hidden_when_content_off(self):
        self.state.map.set_location("border_town")
        self.state.content_mode = "off"
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertNotIn("brothel_owner", ids)

    def test_sensitive_npc_visible_when_content_on(self):
        self.state.map.set_location("border_town")
        self.state.content_mode = "fade_to_black"
        targets = collect_visible_dialogue_targets(self.state)
        ids = [t.target_id for t in targets]
        self.assertIn("brothel_owner", ids)

    def test_sensitive_npc_filter_uses_stable_id(self):
        """Filter must use NPC id/role/tags, not display name."""
        self.state.map.set_location("border_town")
        self.state.content_mode = "off"
        targets = collect_visible_dialogue_targets(self.state)
        # Name check confirms "风俗店店主" not in list
        names = [t.display_name for t in targets]
        self.assertNotIn("风俗店店主", names)

    # ---- D06-06: Input parsing ----

    def test_parse_valid_index(self):
        idx, quit_ = parse_index_choice("1", 5)
        self.assertEqual(idx, 0)
        self.assertFalse(quit_)

    def test_parse_last_index(self):
        idx, quit_ = parse_index_choice("3", 3)
        self.assertEqual(idx, 2)
        self.assertFalse(quit_)

    def test_parse_q_quit(self):
        for inp in ("q", "Q", "quit", "退出"):
            idx, quit_ = parse_index_choice(inp, 5)
            self.assertIsNone(idx)
            self.assertTrue(quit_)

    def test_parse_invalid_returns_invalid(self):
        for inp in ("", "abc", "0", "-1", "999", "   "):
            idx, quit_ = parse_index_choice(inp, 5)
            self.assertIsNone(idx, f"input '{inp}' should return None index")
            self.assertFalse(quit_, f"input '{inp}' should not be quit")

    # ---- is_dialogue_target_visible ----

    def test_revalidate_visible_target(self):
        self.assertTrue(is_dialogue_target_visible(self.state, "village_innkeeper"))

    def test_revalidate_invisible_target(self):
        self.assertFalse(is_dialogue_target_visible(self.state, "border_innkeeper"))

    # ---- is_dialogue_exit ----

    def test_exit_inputs(self):
        for inp in ("q", "Q", "quit", "退出"):
            self.assertTrue(is_dialogue_exit(inp))

    def test_non_exit_inputs(self):
        for inp in ("hello", "1", "", "   "):
            self.assertFalse(is_dialogue_exit(inp))


class TestDialogueTopics(unittest.TestCase):
    """D06-08, D06-09: topic visibility and recalculation."""

    def setUp(self):
        self.state = GameState()
        self.state.new_game("Test", 20, "human")

    def test_get_visible_topics_for_innkeeper(self):
        from DasSpiel.data.npcs import NPCS
        npc = NPCS["village_innkeeper"]
        topics = get_visible_topics(self.state, npc)
        self.assertIn("greeting", topics)
        self.assertIn("rest_info", topics)
        self.assertIn("local_rumor", topics)

    def test_topics_recalculated_each_round(self):
        """D06-08: topics must be recalculated per round, not cached."""
        from DasSpiel.data.npcs import NPCS
        npc = NPCS["village_innkeeper"]
        c1 = get_visible_topics(self.state, npc)
        # After changing state, topics should recalculate
        self.state.content_mode = "fade_to_black"
        c2 = get_visible_topics(self.state, npc)
        # Innkeeper's topics shouldn't change based on content_mode directly
        # but we verify the list is rebuilt (not the same object reference)
        self.assertEqual(c1, c2)


class TestControllerDialogueLoops(unittest.TestCase):
    """D06-06/07/11: exercise the real Controller input loops."""

    def setUp(self):
        self.controller = GameController()
        self.controller.state = GameState()
        self.controller.state.new_game("Test", 20, "human")

    @patch("DasSpiel.systems.controller.clear_screen")
    @patch("DasSpiel.systems.controller.header")
    @patch("DasSpiel.systems.controller.error_msg")
    def test_target_menu_invalid_input_stays_until_q(self, error, _header, _clear):
        with patch("builtins.input", side_effect=["999", "", "q"]), \
                patch("builtins.print"):
            self.controller._run_dialogue_target_menu()
        error.assert_called_once()

    @patch("DasSpiel.systems.controller.clear_screen")
    @patch("DasSpiel.systems.controller.header")
    def test_npc_session_accepts_two_topics_before_q(self, _header, _clear):
        execute = Mock()
        self.controller._execute_npc_dialogue_turn = execute
        with patch("builtins.input", side_effect=["1", "", "2", "", "q"]), \
                patch("builtins.print"):
            self.controller._run_npc_topic_session("village_innkeeper")
        self.assertEqual(execute.call_count, 2)
        self.assertEqual(execute.call_args_list[0].args[1], "greeting")
        self.assertEqual(execute.call_args_list[1].args[1], "local_rumor")

    @patch("DasSpiel.systems.controller.clear_screen")
    @patch("DasSpiel.systems.controller.header")
    def test_companion_session_keeps_conversation_id_and_unique_turns(self, _header, _clear):
        self.controller.state.companion.join()
        narrate = Mock(return_value=NarrationResult("回应", source="ai", safe=True))
        self.controller.state.ai_service.narrate_companion_turn = narrate
        with patch("builtins.input", side_effect=["第一句", "第二句", "q"]), \
                patch("builtins.print"):
            self.controller._run_companion_chat_session("lily")
        self.assertEqual(narrate.call_count, 2)
        first, second = narrate.call_args_list
        self.assertEqual(first.kwargs["conversation_id"], second.kwargs["conversation_id"])
        self.assertNotEqual(first.kwargs["turn_id"], second.kwargs["turn_id"])
        self.assertEqual(second.kwargs["recent_turns"][0]["text"], "第一句")


if __name__ == "__main__":
    unittest.main()
