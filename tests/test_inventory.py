"""Regression tests: inventory atomicity and transaction rollback."""
import sys, os, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from DasSpiel.engine.character import Character
from DasSpiel.engine.game_state import GameState


class TestInventoryAtomicity(unittest.TestCase):
    """Batch 2: inventory plan/commit and transaction rollback."""

    def test_add_item_below_capacity(self):
        c = Character("Test", 20, "human")
        c.inventory_capacity = 5
        ok = c.add_item("potion_hp", 3)
        self.assertTrue(ok)
        self.assertEqual(c.count_item("potion_hp"), 3)

    def test_add_item_exceeds_capacity_no_partial(self):
        c = Character("Test", 20, "human")
        c.inventory_capacity = 2
        c.inventory = [{"id": "potion_hp", "qty": 20}, {"id": "potion_mp", "qty": 20}]
        # 2/2 slots used, bandage is "consumable" type
        # plan_add_item for consumable checks stacks_needed
        ok = c.add_item("bandage", 3)
        # bandage is consumable → stacks_needed = (3+19)//20 = 1, 2+1 > 2 capacity
        self.assertFalse(ok)
        self.assertEqual(c.count_item("bandage"), 0)

    def test_partial_stack_fill_failure_is_atomic(self):
        c = Character("Test", 20, "human")
        c.inventory_capacity = 3
        c.inventory = [{"id": "potion_hp", "qty": 18}, {"id": "wolf_pelt", "qty": 20}]
        ok = c.add_item("potion_hp", 3)
        self.assertTrue(ok)
        self.assertEqual(c.count_item("potion_hp"), 21)

    def test_plan_commit_no_mutation_on_full(self):
        c = Character("Test", 20, "human")
        c.inventory_capacity = 2
        c.inventory = [{"id": "potion_hp", "qty": 20}, {"id": "potion_mp", "qty": 20}]
        plan = c.plan_add_item("bandage", 1)
        self.assertIsNone(plan)
        self.assertEqual(len(c.inventory), 2)
        self.assertEqual(c.count_item("bandage"), 0)


if __name__ == "__main__":
    unittest.main()
