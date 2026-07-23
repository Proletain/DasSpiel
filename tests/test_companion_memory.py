"""Tests for companion long-term memory: D06-16 through D06-22."""
import unittest

from DasSpiel.engine.game_state import GameState
from DasSpiel.ai.memory import (
    MemoryStore, CompanionMemoryRecord, assemble_companion_prompt,
    update_rolling_summary, estimate_tokens, COMPANION_CONTEXT_BUDGET,
)
from DasSpiel.data.companion_memory import (
    MemoryCandidate, ConversationSummary, CompanionTracker,
)


class TestCompanionMemory(unittest.TestCase):
    """D06-16~22: memory data structures, store, retrieval, prompt assembly."""

    def setUp(self):
        self.store = MemoryStore()

    # ---- D06-18: structured memory table round-trip ----

    def test_memory_record_roundtrip(self):
        rec = CompanionMemoryRecord(
            memory_id="mem_001",
            companion_id="lily",
            memory_type="shared_event",
            summary="一起击败了遗迹守卫",
            keywords=["遗迹", "守卫", "战斗"],
            source_turn_ids=["t1", "t2"],
            importance=4,
            status="active",
        )
        d = rec.to_dict()
        rec2 = CompanionMemoryRecord.from_dict(d)
        self.assertEqual(rec.memory_id, rec2.memory_id)
        self.assertEqual(rec.summary, rec2.summary)
        self.assertEqual(rec.keywords, rec2.keywords)

    def test_conversation_summary_roundtrip(self):
        s = ConversationSummary(
            conversation_id="conv_1",
            companion_id="lily",
            covered_until_turn_id="t100",
            summary="讨论了遗迹钥匙的位置和下一步计划",
            open_questions=["钥匙在哪", "需要准备什么"],
        )
        d = s.to_dict()
        s2 = ConversationSummary.from_dict(d)
        self.assertEqual(s.conversation_id, s2.conversation_id)
        self.assertEqual(s.summary, s2.summary)
        self.assertEqual(s.open_questions, s2.open_questions)

    def test_tracker_roundtrip(self):
        t = CompanionTracker(
            tracker_id="trk_001",
            companion_id="lily",
            tracker_type="promise",
            current_summary="答应帮助莉莉调查身世",
            supporting_memory_ids=["mem_001"],
        )
        d = t.to_dict()
        t2 = CompanionTracker.from_dict(d)
        self.assertEqual(t.tracker_id, t2.tracker_id)
        self.assertEqual(t.current_summary, t2.current_summary)

    def test_unknown_schema_isolated(self):
        d = {"memory_schema_version": 9999, "records": {}, "trackers": {}}
        store = MemoryStore.from_dict(d)
        self.assertEqual(len(store.records), 0)
        self.assertEqual(len(store.trackers), 0)

    # ---- D06-19: candidate validation and idempotent commit ----

    def test_valid_candidate_committed(self):
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="一起击败遗迹守卫",
                keywords=["遗迹", "守卫"],
                source_turn_ids=["t1", "t2"],
                source_event_ids=["e1"],
                proposed_importance=3,
                confidence="confirmed",
            ),
        ]
        results = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].memory_type, "shared_event")
        self.assertEqual(results[0].summary, "一起击败遗迹守卫")
        self.assertEqual(results[0].status, "active")

    def test_duplicate_candidate_rejected(self):
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="一起击败遗迹守卫",
                keywords=["遗迹"],
                source_turn_ids=["t1"],
                source_event_ids=["e1"],
                confidence="confirmed",
            ),
        ]
        r1 = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(r1), 1)
        r2 = self.store.propose(cands, "lily", 1)  # Same candidate
        self.assertEqual(len(r2), 0)  # Duplicate rejected

    def test_inferred_confidence_rejected(self):
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="推测击败了龙",
                keywords=["龙"],
                source_turn_ids=["t1"],
                source_event_ids=["e1"],
                confidence="inferred",
            ),
        ]
        results = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(results), 0)

    def test_shared_event_without_source_rejected(self):
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="虚构战果",
                keywords=["虚构"],
                source_turn_ids=[],
                confidence="confirmed",
            ),
        ]
        results = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(results), 0)

    def test_player_preference_becomes_player_claim(self):
        cands = [
            MemoryCandidate(
                memory_type="player_preference",
                summary="玩家喜欢安静的旅店",
                keywords=["旅店", "安静"],
                source_turn_ids=["t1"],
                confidence="player_claim",
            ),
        ]
        results = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].confidence, "player_claim")

    def test_oversized_summary_rejected(self):
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="x" * 250,  # Too long
                keywords=["long"],
                source_turn_ids=["t1"],
                confidence="confirmed",
            ),
        ]
        results = self.store.propose(cands, "lily", 1)
        self.assertEqual(len(results), 0)

    def test_partial_writes_rejected(self):
        """Validation failure must not produce partial records."""
        cands = [
            MemoryCandidate(
                memory_type="shared_event",
                summary="正常事件",
                keywords=["正常"],
                source_turn_ids=["t1"],
                confidence="confirmed",
            ),
            MemoryCandidate(
                memory_type="shared_event",
                summary="",  # Empty → rejected
                keywords=[],
                source_turn_ids=[],
                confidence="confirmed",
            ),
        ]
        count_before = len(self.store.records)
        results = self.store.propose(cands, "lily", 1)
        # Only the first valid one should be committed
        self.assertEqual(len(results), 0)
        self.assertEqual(len(self.store.records), count_before)

    # ---- D06-20: keyword-based retrieval ----

    def test_retrieval_finds_relevant(self):
        # Add memories
        self.store.propose([
            MemoryCandidate("shared_event", "找到了遗迹钥匙",
                            ["遗迹", "钥匙"], ["t1"], confidence="confirmed",
                            source_event_ids=["e1"]),
            MemoryCandidate("player_preference", "玩家喜欢美食",
                            ["美食", "偏好"], ["t2"], confidence="player_claim"),
        ], "lily", 1)

        results = self.store.query("lily", "遗迹钥匙在哪")
        self.assertGreater(len(results), 0)
        summaries = [r.summary for r in results]
        self.assertIn("找到了遗迹钥匙", summaries)

    def test_irrelevant_memory_not_retrieved(self):
        self.store.propose([
            MemoryCandidate("player_preference", "玩家喜欢美食",
                            ["美食"], ["t1"], 1, "player_claim"),
        ], "lily", 1)

        # Query with unrelated topic — no keyword overlap
        results = self.store.query("lily", "装备怎么强化")
        self.assertEqual(len(results), 0, "interests 美食 memory should not match weapons 装备 query")

    def test_other_companion_memory_not_leaking(self):
        self.store.propose([
            MemoryCandidate("shared_event", "NPC的秘密",
                            ["秘密"], ["t1"], confidence="confirmed",
                            source_event_ids=["e1"]),
        ], "other_npc", 1)

        results = self.store.query("lily", "秘密")
        self.assertEqual(len(results), 0)

    def test_superseded_memory_not_retrieved(self):
        self.store.propose([
            MemoryCandidate("shared_event", "旧版本的发现",
                            ["旧版"], ["t1"], confidence="confirmed",
                            source_event_ids=["e1"]),
        ], "lily", 1)
        recs = [r for r in self.store.records.values() if r.summary == "旧版本的发现"]
        self.assertEqual(len(recs), 1)
        mid = recs[0].memory_id
        self.store.supersede(mid, 2)

        results = self.store.query("lily", "旧版本")
        self.assertEqual(len(results), 0)

    # ---- D06-21: GameState priority and prompt assembly ----

    def test_prompt_assembly_includes_state(self):
        state = GameState()
        state.new_game("Test", 20, "human")
        state.companion.join()
        ctx = assemble_companion_prompt(state, "你好", [], memory_store=self.store)
        self.assertIn("你好", ctx["utterance"])
        self.assertIn("微风村", ctx["state_snapshot"])
        self.assertIn("莉莉", ctx["state_snapshot"])
        # Memory IDs tracked for debugging
        self.assertIsInstance(ctx["debug_memory_ids"], list)

    # ---- D06-22: Token budget presence ----

    def test_prompt_assembly_with_memories(self):
        state = GameState()
        state.new_game("Test", 20, "human")
        state.companion.join()
        self.store.propose([
            MemoryCandidate("shared_event", "一起探索森林",
                            ["森林", "探索"], ["t1"], 3, "confirmed", ["e1"]),
            MemoryCandidate("promise", "答应帮莉莉找钥匙",
                            ["钥匙", "承诺"], ["t2"], 4, "confirmed"),
        ], "lily", 1)

        ctx = assemble_companion_prompt(state, "我们去哪找钥匙",
                                         [], summary=None, memory_store=self.store)
        self.assertIn("mem_lily", ctx["memories"])
        self.assertIn("钥匙", ctx["memories"])
        # Debug memory IDs should be present
        self.assertGreater(len(ctx["debug_memory_ids"]), 0)

    def test_max_retrieved_limited(self):
        state = GameState()
        state.new_game("Test", 20, "human")
        state.companion.join()
        # Add 10 memories
        for i in range(10):
            self.store.propose([
                MemoryCandidate("shared_event", f"事件{i}",
                                [f"标签{i}"], [f"t{i}"], confidence="confirmed",
                                source_event_ids=[f"e{i}"]),
            ], "lily", 1)

        results = self.store.query("lily", "事件", max_results=5)
        self.assertLessEqual(len(results), 5)

    def test_fake_event_source_rejected_against_game_events(self):
        candidate = MemoryCandidate(
            "shared_event", "虚构击败了巨龙", ["巨龙"], ["t1"],
            confidence="confirmed", source_event_ids=["fake-event"],
        )
        result = self.store.propose(
            [candidate], "lily", 1,
            valid_turn_ids={"t1"}, valid_event_ids={"real-event"},
        )
        self.assertEqual(result, [])
        self.assertEqual(self.store.records, {})

    def test_memory_store_roundtrips_through_game_state(self):
        state = GameState()
        state.new_game("MemorySave", 20, "human")
        state.companion_memory.propose([
            MemoryCandidate("player_preference", "玩家喜欢安静的旅店",
                            ["安静", "旅店"], ["t1"], 2, "player_claim")
        ], "lily", 1, valid_turn_ids={"t1"}, valid_event_ids=set())
        loaded = GameState()
        loaded.from_dict(state.to_dict())
        self.assertEqual(
            state.companion_memory.to_dict(), loaded.companion_memory.to_dict())

    def test_rolling_summary_absorbs_evicted_turns_and_is_bounded(self):
        summary = None
        for i in range(20):
            summary = update_rolling_summary(summary, [{
                "turn_id": f"t{i}", "role": "玩家", "text": f"第{i}轮的重要讨论"
            }], "conv-1")
        self.assertLessEqual(len(summary.summary), 500)
        self.assertEqual(summary.covered_until_turn_id, "t19")
        self.assertGreater(summary.version, 1)

    def test_runtime_prompt_contains_summary_memory_and_ids(self):
        from DasSpiel.ai.prompts import render_user_prompt
        state = GameState()
        state.new_game("MemoryPrompt", 20, "human")
        state.companion.join()
        state.companion_memory.propose([
            MemoryCandidate("player_preference", "玩家喜欢安静的旅店",
                            ["安静", "旅店"], ["t1"], 2, "player_claim")
        ], "lily", 1, valid_turn_ids={"t1"}, valid_event_ids=set())
        summary = ConversationSummary(
            "conv-1", "lily", "t0", "较早时讨论过旅店", version=1)
        req = state.ai_service.context_builder.build_companion_chat_context(
            state, "我喜欢哪种旅店？", [], conversation_id="conv-1",
            turn_id="t2", summary=summary,
            memory_store=state.companion_memory)
        prompt = render_user_prompt(req)
        self.assertIn("conv-1", prompt)
        self.assertIn("t2", prompt)
        self.assertIn("较早时讨论过旅店", prompt)
        self.assertIn("玩家喜欢安静的旅店", prompt)
        self.assertIn("当前权威状态", prompt)

    def test_context_sections_respect_configured_budgets(self):
        state = GameState()
        state.new_game("Budget", 20, "human")
        state.companion.join()
        turns = [{"role": "玩家", "text": "很长的对话" * 100} for _ in range(20)]
        summary = ConversationSummary("c", "lily", "t", "旧摘要" * 500)
        ctx = assemble_companion_prompt(state, "当前输入", turns, summary, self.store)
        self.assertLessEqual(len(ctx["summary"]), COMPANION_CONTEXT_BUDGET["max_summary_chars"])
        self.assertLessEqual(estimate_tokens(ctx["recent_turns"]),
                             COMPANION_CONTEXT_BUDGET["recent_turn_tokens"] + 5)

    def test_sensitive_memory_filtered_when_content_off(self):
        state = GameState()
        state.new_game("Policy", 20, "human")
        state.companion.join()
        self.store.propose([
            MemoryCandidate("player_preference", "玩家喜欢接客相关话题",
                            ["接客", "话题"], ["t1"], 2, "player_claim")
        ], "lily", 1, valid_turn_ids={"t1"}, valid_event_ids=set())
        ctx = assemble_companion_prompt(
            state, "接客话题", [], memory_store=self.store)
        self.assertNotIn("玩家喜欢接客相关话题", ctx["memories"])


if __name__ == "__main__":
    unittest.main()
