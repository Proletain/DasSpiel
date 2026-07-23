"""Batch 5 tests: CheckResolver.

Ponytail: one file, no fixtures, just the edge cases that would break.
"""
from __future__ import annotations
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase
from DasSpiel.engine.random import GameRandom
from DasSpiel.engine.checks import resolve_check


class TestCheckResolver(_TempSavesDirTestCase):

    def test_normal_roll(self):
        rng = GameRandom(42)
        result = resolve_check(rng, attr_mod=2, dc=12)
        self.assertIn(result["outcome"], ("success", "failure"))
        self.assertEqual(len(result["rolls"]), 1)
        self.assertEqual(result["chosen"], result["rolls"][0])
        self.assertEqual(result["total"], result["chosen"] + 2)

    def test_advantage_rolls_two_and_picks_higher(self):
        rng = GameRandom(42)
        r1 = resolve_check(rng, attr_mod=0, dc=20, advantage=True)
        self.assertEqual(len(r1["rolls"]), 2)
        self.assertEqual(r1["chosen"], max(r1["rolls"]))

    def test_disadvantage_picks_lower(self):
        rng = GameRandom(42)
        r1 = resolve_check(rng, attr_mod=0, dc=20, disadvantage=True)
        self.assertEqual(len(r1["rolls"]), 2)
        self.assertEqual(r1["chosen"], min(r1["rolls"]))

    def test_advantage_and_disadvantage_cancel(self):
        rng = GameRandom(42)
        r1 = resolve_check(rng, attr_mod=0, dc=20, advantage=True, disadvantage=True)
        self.assertEqual(len(r1["rolls"]), 1, "adv+disadv should be normal")

    def test_extra_bonus(self):
        rng = GameRandom(42)
        r1 = resolve_check(rng, attr_mod=2, dc=100, extra_bonus=5)
        self.assertEqual(r1["total"], r1["chosen"] + 2 + 5)

    def test_natural_20(self):
        # Deterministically force a 20 by using a known seed
        for seed in range(1000):
            rng = GameRandom(seed)
            r1 = resolve_check(rng, attr_mod=0, dc=5)
            if r1["chosen"] == 20:
                self.assertEqual(r1["natural"], "nat20")
                self.assertEqual(r1["outcome"], "success")
                return
        self.fail("no nat20 found in 1000 seeds")

    def test_natural_1(self):
        for seed in range(1000):
            rng = GameRandom(seed)
            r1 = resolve_check(rng, attr_mod=0, dc=5)
            if r1["chosen"] == 1:
                self.assertEqual(r1["natural"], "nat1")
                return
        self.fail("no nat1 found in 1000 seeds")

    def test_deterministic_same_seed(self):
        rng1 = GameRandom(42)
        rng2 = GameRandom(42)
        r1 = resolve_check(rng1, attr_mod=3, dc=10)
        r2 = resolve_check(rng2, attr_mod=3, dc=10)
        self.assertEqual(r1["rolls"], r2["rolls"])
        self.assertEqual(r1["total"], r2["total"])
        self.assertEqual(r1["outcome"], r2["outcome"])


if __name__ == "__main__":
    unittest.main()
