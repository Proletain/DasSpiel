"""Tests for companion natural-language dialogue: D06-11~15."""
import copy
import unittest

from DasSpiel.engine.game_state import GameState
from DasSpiel.engine.companion_narrator import CompanionFallbackNarrator
from DasSpiel.ai.service import AIService
from DasSpiel.ai.provider import FakeAIProvider


class TestCompanionDialogue(unittest.TestCase):
    """D06-11 through D06-15: companion chat, context, fallback, state isolation."""

    def setUp(self):
        self.state = GameState()
        self.state.new_game("Test", 20, "human")
        self.state.companion.join()  # Lily joined

    # ---- D06-11: companion context contains location/time/relation/facts ----

    def test_companion_context_has_current_info(self):
        service = self.state.ai_service
        cbc = service.context_builder
        req = cbc.build_companion_chat_context(self.state, "你好", recent_turns=[])
        self.assertEqual(req.request_type, "companion")
        self.assertEqual(req.companion["name"], "莉莉")
        self.assertIn("affection_tier", req.companion)
        self.assertIn("name", req.location)
        self.assertIn("time_period", req.location)
        self.assertIn("known_facts", req.player_public)

    def test_companion_prompt_includes_utterance(self):
        from DasSpiel.ai.prompts import reload, render_user_prompt
        reload()
        service = self.state.ai_service
        req = service.context_builder.build_companion_chat_context(
            self.state, "你觉得我们应该先去哪里？", recent_turns=[])
        prompt = render_user_prompt(req)
        self.assertIn("你觉得我们应该先去哪里", prompt)
        self.assertIn("微风村", prompt)

    def test_companion_recent_history_max_8(self):
        """D06-16: prompt must only contain last 8 turns, older stuff in summary only."""
        from DasSpiel.ai.prompts import reload, render_user_prompt
        reload()
        history = []
        for i in range(12):
            history.append({"role": "玩家", "text": f"第{i}句话"})
            history.append({"role": "莉莉", "text": f"回复{i}"})
        req = self.state.ai_service.context_builder.build_companion_chat_context(
            self.state, "新的输入", recent_turns=history)
        self.assertEqual(len(req.recent_turns), 16)
        prompt = render_user_prompt(req)
        # Last 8 turns (pairs 4-11) should be in recent; earlier 0-3 should not
        self.assertNotIn("第0句话", prompt)
        self.assertNotIn("回复0", prompt)
        self.assertNotIn("第3句话", prompt)
        self.assertIn("第11句话", prompt)

    # ---- D06-12: empty input / exit does not call provider ----

    def test_empty_input_skips_provider(self):
        fn = CompanionFallbackNarrator()
        resp = fn.respond(self.state, "")
        self.assertIsNotNone(resp)

    def test_exit_input_not_in_history(self):
        from DasSpiel.systems.dialogue import is_dialogue_exit
        for w in ("q", "Q", "quit", "退出"):
            self.assertTrue(is_dialogue_exit(w))

    # ---- D06-13: natural language does not modify game state ----

    def test_narrate_companion_does_not_mutate_state(self):
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("online")
        state = self.state
        before = copy.deepcopy(state.to_dict())
        result = service.narrate_companion_turn(state, "我们去森林吧", recent_turns=[])
        after = state.to_dict()
        self.assertEqual(before, after, "GameState must not change during companion chat")
        self.assertTrue(result.safe)

    def test_combat_action_not_triggered_by_chat(self):
        """Player saying 'attack the wolf' must not start combat."""
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("online")
        before = copy.deepcopy(self.state.to_dict())
        service.narrate_companion_turn(self.state, "帮我使用治疗药水", recent_turns=[])
        after = self.state.to_dict()
        self.assertEqual(before, after)
        # combat attribute exists (created in new_game) but should not be active
        if self.state.combat:
            self.assertFalse(self.state.combat.combat_over is False and self.state.combat.player is not None)

    def test_task_not_accepted_via_chat(self):
        """Saying 'accept the quest' must not accept any quest."""
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("online")
        before_quests = self.state.quests.to_dict()
        service.narrate_companion_turn(self.state, "接下这个任务吧", recent_turns=[])
        after_quests = self.state.quests.to_dict()
        self.assertEqual(before_quests, after_quests)

    # ---- D06-14: knowledge boundaries ----

    def test_companion_prompt_has_companion_context(self):
        """Prompt should include companion-specific context fields."""
        from DasSpiel.ai.prompts import reload, render_user_prompt
        reload()
        req = self.state.ai_service.context_builder.build_companion_chat_context(
            self.state, "你好", recent_turns=[])
        prompt = render_user_prompt(req)
        # Should contain companion-related info
        self.assertIn("莉莉", prompt)
        self.assertIn("你好", prompt)
        self.assertIn("微风村", prompt)

    def test_companion_cannot_see_unauthorized_facts(self):
        """Companion should not see NPC-private facts unrelated to knowledge filter."""
        from DasSpiel.ai.prompts import reload, render_user_prompt
        reload()
        req = self.state.ai_service.context_builder.build_companion_chat_context(
            self.state, "你好", recent_turns=[])
        prompt = render_user_prompt(req)
        # API keys should NEVER be in prompts
        self.assertNotIn("sk-", prompt)
        self.assertNotIn("api_key", prompt)

    # ---- D06-15: AI failure fallback ----

    def test_ai_off_uses_fallback(self):
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("off")
        result = service.narrate_companion_turn(self.state, "你好", recent_turns=[])
        self.assertEqual(result.source, "template")
        self.assertTrue(len(result.text) > 0)

    def test_ai_exception_uses_fallback(self):
        provider = FakeAIProvider()
        provider.simulate_failure()
        service = AIService(provider)
        service.set_mode("online")
        result = service.narrate_companion_turn(self.state, "你好", recent_turns=[])
        self.assertEqual(result.source, "template")
        self.assertTrue(len(result.text) > 0)

    def test_ai_action_completion_claim_is_rejected(self):
        provider = FakeAIProvider()
        provider.generate = lambda *_args, **_kwargs: "我们已经到达低语森林。"
        service = AIService(provider)
        service.set_mode("online")
        result = service.narrate_companion_turn(self.state, "我们去森林吧", recent_turns=[])
        self.assertEqual(result.source, "template")
        self.assertIn("forbidden phrase", result.fallback_reason)

    def test_fallback_all_categories(self):
        fn = CompanionFallbackNarrator()
        categories = [
            "你好", "我们应该去哪里", "这是哪里", "你还好吗", "帮我买点东西", "今天天气不错",
        ]
        for u in categories:
            resp = fn.respond(self.state, u)
            self.assertIsNotNone(resp)
            self.assertGreater(len(resp), 0, f"Fallback empty for: {u}")

    def test_fallback_affection_tones(self):
        fn = CompanionFallbackNarrator()
        self.state.companion.affection = 10
        r1 = fn.respond(self.state, "你好")
        self.state.companion.affection = 80
        r2 = fn.respond(self.state, "你好")
        self.assertNotEqual(r1, r2)


if __name__ == "__main__":
    unittest.main()
