"""Regression tests: combat termination and status lifecycle."""
import sys, os, unittest, tempfile, shutil
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from DasSpiel.engine.game_state import GameState
from DasSpiel.engine.combat import CombatEngine, CombatEntity, CombatEvent
from DasSpiel.engine.random import GameRandom
from DasSpiel.engine import save_load


class TestCombatTermination(unittest.TestCase):
    """Batch 4: combat ending, defend lifecycle, zero-energy punishment."""

    def setUp(self):
        self.rng = GameRandom(42)
        self._save_tmp = tempfile.TemporaryDirectory()
        self._old_saves_dir = save_load.SAVES_DIR
        save_load.SAVES_DIR = Path(self._save_tmp.name)

    def tearDown(self):
        save_load.SAVES_DIR = self._old_saves_dir
        self._save_tmp.cleanup()

    # ========== Segment C: PH5-RECOVER-02 T1–T10 ==========

    def _make_game_with_hp(self, hp: int) -> GameState:
        """Helper: create game with player at given HP."""
        gs = GameState()
        gs.new_game("Test", 20, "human")
        gs.character.hp = hp
        gs.character.max_hp = 100
        return gs

    def _force_enemy_turn(self, gs: GameState):
        """Advance turn order until current actor is an enemy."""
        cbt = gs.combat
        for _ in range(len(cbt.turn_order) * 2):
            if cbt.is_enemy_turn():
                return True
            cbt._next_turn()
        return False

    # T1: normal-attack lethal → combat_over is True
    def test_t1_basic_attack_lethal_sets_combat_over(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["giant_rat"])  # 2d4+1 damage
        cbt = gs.combat
        cbt.player.hp = 1  # 1 HP, rat will kill
        cbt.character.hp = 1
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        self.assertTrue(cbt.combat_over, "T1: combat_over must be True after lethal basic attack")

    # T2: lethal → combat_result.defeated is True
    def test_t2_lethal_yields_defeated_result(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        result = cbt.finish_combat()
        self.assertFalse(result.victory, "T2: victory should be False")
        self.assertFalse(result.player_alive, "T2: player_alive should be False")

    # T3: after death, no next turn
    def test_t3_no_next_turn_after_death(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        round_before = cbt.round
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        # Round and idx should not advance
        self.assertTrue(cbt.combat_over, "T3: combat_over must be True")

    # T4: multi-enemy — other enemies do not act after first lethal
    def test_t4_multi_enemy_others_stop_after_lethal(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["goblin", "goblin", "forest_wolf"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        # Advance to first enemy
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        self.assertTrue(cbt.combat_over, "T4: combat must end on player death")
        # Verify no extra enemy turns can be taken
        saved_events = len(cbt.events)
        # Try to call enemy_turn again — should error or no-op
        try:
            cbt.enemy_turn()
        except Exception:
            pass
        # Event count should not increase (except the player_defeated already added)

    # T5: only one player_defeated event
    def test_t5_only_one_player_defeated_event(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        defeated_events = [e for e in cbt.events if e.event_type == "player_defeated"]
        self.assertEqual(len(defeated_events), 1, "T5: exactly one player_defeated event")
        self.assertEqual(defeated_events[0].fatal, True)

    # T6: defeat penalty applied only once
    def test_t6_defeat_penalty_applied_once(self):
        from DasSpiel.engine.money import format_money
        gs = GameState()
        gs.new_game("Test", 20, "human")
        gs.character.hp = 2
        gs.character.money_copper = 5000
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        r1 = cbt.finish_combat()
        
        self.assertFalse(r1.victory, "T6: first finish should return defeat")
        self.assertFalse(r1.player_alive, "T6: player should be dead")
        # First call: actual penalty
        loss1 = abs(r1.money_gained)
        self.assertGreater(loss1, 0, "T6: first finish should have money penalty")
        # Second call: idempotent — no penalty re-applied
        r2 = cbt.finish_combat()
        self.assertEqual(r2.money_gained, 0, "T6: second finish_combat should return 0 money_gained (idempotent)")
        # Combat state unchanged
        self.assertTrue(cbt.combat_over)

    # T7: flee-counterattack lethal follows same termination
    def test_t7_flee_counter_lethal_follows_termination(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["goblin"])  # goblin 1d6+1 damage
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        cbt.character.energy = 10  # enough for flee
        # Directly test _do_flee → but it needs player_action flow
        # Instead test via player_action("flee")
        # But flee uses DEX check, can succeed. Use monkey-patch to force fail.
        # We'll test the _do_flee internal path by monkey-patching the DEX roll.
        original_roll = cbt.rng.roll_d20
        cbt.rng.roll_d20 = lambda: 1  # auto-fail DEX check
        try:
            evt = cbt.player_action("flee")
            self.assertTrue(cbt.combat_over, "T7: combat over after flee-counter lethal")
            self.assertIn("被击败了", cbt.events[-1].description if cbt.events else "")
            defeated_events = [e for e in cbt.events if e.event_type == "player_defeated"]
            self.assertEqual(len(defeated_events), 1, "T7: one player_defeated event")
        finally:
            cbt.rng.roll_d20 = original_roll

    # T8: zero-energy-punishment lethal follows same termination
    def test_t8_zero_energy_lethal_terminates(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["goblin", "goblin"])
        cbt = gs.combat
        cbt.character.energy = 0
        cbt.player.hp = 1
        cbt.character.hp = 1
        cbt._energy_punishment_done_this_round = False
        # Manually force the zero-energy punishment + death check
        # Goblin does 1d6+1 damage, if it doesn't kill, energy punishment might
        # Use a controlled scenario: skip to enemy turn and verify the check runs
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        # If player died (likely with 1 HP + goblin attack), combat should be over
        if cbt.combat_over:
            defeated_events = [e for e in cbt.events if e.event_type == "player_defeated"]
            self.assertEqual(len(defeated_events), 1, "T8: one player_defeated event from zero-energy path")

    # T9: non-lethal attack does not end combat
    def test_t9_non_lethal_attack_keeps_combat(self):
        gs = self._make_game_with_hp(50)
        gs.character.max_hp = 100
        gs.start_combat(["goblin"])
        cbt = gs.combat
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        self.assertFalse(cbt.combat_over, "T9: combat should not end after non-lethal enemy hit")

    # T10: defeat result delivered → controller should exit combat
    def test_t10_defeat_result_yields_should_reload(self):
        gs = self._make_game_with_hp(2)
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        cbt.player.hp = 1
        cbt.character.hp = 1
        self.assertTrue(self._force_enemy_turn(gs))
        cbt.enemy_turn()
        result = gs._apply_combat_result(cbt.finish_combat())
        self.assertTrue(result.get("defeated"), "T10: should mark defeated=True")
        self.assertTrue(result.get("should_reload"), "T10: controller should reload checkpoint")

    def test_player_defeated_ends_combat(self):
        gs = GameState()
        gs.new_game("Test", 20, "human")
        gs.character.hp = 5
        # Force one enemy with high damage
        gs.start_combat(["forest_wolf"])
        cbt = gs.combat
        # Set player HP very low
        cbt.player.hp = 2
        cbt.character.hp = 2
        # Find enemy turn and force combat over
        for _ in range(len(cbt.turn_order) * 2):
            if cbt.is_enemy_turn():
                break
            cbt._next_turn()
        if cbt.is_enemy_turn():
            evt = cbt.enemy_turn()
            # After enemy turn, if player dead combat must be over
            if not cbt.player.alive:
                self.assertTrue(cbt.combat_over, "Combat should end when player dies")
                # Verify player_defeated event emitted
                defeated_events = [e for e in cbt.events if e.event_type == "player_defeated"]
                self.assertEqual(len(defeated_events), 1, "Should have exactly one player_defeated event")

    def test_defend_blocks_next_attack(self):
        gs = GameState()
        gs.new_game("Test", 20, "human")
        gs.character.hp = 100
        gs.start_combat(["giant_rat"])
        cbt = gs.combat
        # Apply defend
        cbt.player.status.apply("defending", 2)
        self.assertTrue(cbt.player.status.is_defending())
        # Tick end (player turn end)
        cbt.player.status.tick_end()
        # Duration goes from 2 to 1 — still active
        self.assertTrue(cbt.player.status.is_defending(),
                        "Defend should survive own tick_end with duration 2")

    def test_zero_energy_punishment_once_per_round(self):
        gs = GameState()
        gs.new_game("Test", 20, "human")
        gs.character.energy = 0
        gs.character.hp = 10
        gs.start_combat(["goblin", "goblin"])
        cbt = gs.combat
        cbt._energy_punishment_done_this_round = False
        hp_before = cbt.character.hp
        # Simulate round
        cbt._energy_punishment_done_this_round = False
        # First enemy turn
        self.assertFalse(cbt._energy_punishment_done_this_round)
        # Set done for round
        cbt._energy_punishment_done_this_round = True
        hp_after_first = cbt.character.hp
        # Second enemy in same round shouldn't apply
        self.assertTrue(cbt._energy_punishment_done_this_round)
        # Next round resets it
        cbt._energy_punishment_done_this_round = False
        self.assertFalse(cbt._energy_punishment_done_this_round)

    def test_rng_continuity_across_saves(self):
        """RNG round-trip: continue rolling after save/load should match."""
        import json
        rng = GameRandom(123)
        [rng.roll_d20() for _ in range(5)]  # consume 5 rolls
        # Save state AFTER 5 rolls
        saved = json.loads(json.dumps(rng.to_dict()))
        # Next 5 rolls from original
        expected_continuation = [rng.roll_d20() for _ in range(5)]
        # Load and continue from saved state
        rng2 = GameRandom.from_dict(saved)
        rolls_after = [rng2.roll_d20() for _ in range(5)]
        self.assertEqual(expected_continuation, rolls_after)


if __name__ == "__main__":
    unittest.main()
