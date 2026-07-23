import copy
import unittest

from DasSpiel.ai.prompts import render_user_prompt
from DasSpiel.ai.provider import FakeAIProvider
from DasSpiel.ai.service import AIService
from DasSpiel.data.npcs import NPCS
from DasSpiel.engine.game_state import GameState


class TestNPCDialogueContext(unittest.TestCase):
    def setUp(self):
        self.state = GameState()
        self.state.new_game("DialogueTest", 18, "human")
        self.npc = NPCS["village_innkeeper"]
        self.builder = self.state.ai_service.context_builder

    def build(self, topic="rest_info", npc=None, facts=None):
        return self.builder.build_npc_topic_context(
            self.state, npc or self.npc, topic, 0, "清白无闻",
            facts or ["住宿价格为 5 银"],
        )

    def test_selected_topic_reaches_final_prompt(self):
        prompt = render_user_prompt(self.build())
        self.assertIn("玩家所选话题：rest_info", prompt)
        self.assertIn("住宿价格为 5 银", prompt)

    def test_different_topics_render_different_prompts(self):
        rest = render_user_prompt(self.build("rest_info"))
        greeting = render_user_prompt(self.build("greeting", facts=["NPC 向玩家问候"]))
        self.assertNotEqual(rest, greeting)
        self.assertIn("greeting", greeting)

    def test_personality_knowledge_and_allowed_topics_reach_prompt(self):
        prompt = render_user_prompt(self.build())
        self.assertIn("warm", prompt)
        self.assertIn("gossip", prompt)
        self.assertIn("knows_local_fame", prompt)
        self.assertIn("local_rumor", prompt)

    def test_invalid_topic_is_rejected_without_provider_call(self):
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("online")
        result = service.narrate_npc_with_topic(
            self.state, self.npc, "private_secret", 0, "清白无闻")
        self.assertEqual("topic_not_allowed", result.fallback_reason)
        self.assertEqual(0, provider.call_count)

    def test_ordinary_npc_cannot_see_private_facts(self):
        prompt = render_user_prompt(self.build())
        self.assertNotIn("灵魂来自异世界", prompt)
        self.assertNotIn("魅魔血统", prompt)

    def test_companion_confidant_receives_authorized_private_facts(self):
        lily = NPCS["lily"]
        self.state.companion.join()
        req = self.build("companion_talk", lily, ["莉莉回应玩家"])
        prompt = render_user_prompt(req)
        self.assertIn("灵魂来自异世界", prompt)
        self.assertIn("魅魔血统", prompt)
        self.assertIn("familiar", prompt)

    def test_current_town_lewdness_and_reaction_reach_prompt(self):
        req = self.builder.build_npc_topic_context(
            self.state, self.npc, "greeting", 55, "淫名在外", ["NPC 问候玩家"])
        prompt = render_user_prompt(req)
        self.assertIn("当前城镇淫乱度值：55", prompt)
        self.assertIn("当前城镇淫乱度等级：淫名在外", prompt)
        self.assertIn("规则层反应标签：curious", prompt)

    def test_building_and_narrating_do_not_mutate_game_state_or_rng(self):
        provider = FakeAIProvider()
        service = AIService(provider)
        service.set_mode("online")
        before = copy.deepcopy(self.state.to_dict())
        service.narrate_npc_with_topic(
            self.state, self.npc, "rest_info", 0, "清白无闻",
            ["住宿价格为 5 银"],
        )
        after = self.state.to_dict()
        self.assertEqual(before, after)
        self.assertEqual(1, provider.call_count)


if __name__ == "__main__":
    unittest.main()
