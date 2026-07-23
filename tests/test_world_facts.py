"""Batch 1 tests: WorldFactStore (GameOC-MVP-Phase-NEW-1.md §6)."""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase

from DasSpiel.engine.world_facts import (
    WorldFactStore,
    WorldFactChange,
    WorldFactDefinition,
    UnknownFactError,
    FactTypeError,
    FactValueError,
    ConditionError,
    WorldFactError,
)
from DasSpiel.data.world_fact_definitions import (
    WORLD_FACT_DEFINITIONS,
    build_definition_index,
)


class TestWorldFactDefinitions(unittest.TestCase):
    """Definitions themselves must be valid and de-duplicated."""

    def test_all_definitions_have_unique_ids(self):
        idx = build_definition_index()
        self.assertGreater(len(idx), 5)
        # No duplicate detection should have raised.
        self.assertEqual(len(idx), len(WORLD_FACT_DEFINITIONS))

    def test_known_facts_present(self):
        idx = build_definition_index()
        for fid in [
            "global.main_story_stage",
            "location.whispering_forest.ruin_key_found",
            "location.hill_ruins.guardian_state",
            "faction.village_council.attitude",
            "npc.lily.joined",
            "npc.lily.affection",
            "player.knows.ancient_ruin_origin",
            "global.boss_defeated",
            "global.hidden_ending_unlocked",
        ]:
            self.assertIn(fid, idx, f"Missing canonical fact {fid}")

    def test_duplicate_id_in_input_raises(self):
        d = WorldFactDefinition(id="global.x", value_type="bool", default=False)
        with self.assertRaises(ValueError):
            build_definition_index([d, d])

    def test_invalid_value_type_rejected(self):
        with self.assertRaises(ValueError):
            WorldFactDefinition(id="x", value_type="float", default=0.0)

    def test_enum_requires_allowed_values(self):
        with self.assertRaises(ValueError):
            WorldFactDefinition(id="x", value_type="enum", default="a")

    def test_int_range_enforced_in_default(self):
        with self.assertRaises(ValueError):
            WorldFactDefinition(
                id="x", value_type="int", default=200, allowed_values=(-100, 100)
            )


class TestWorldFactStoreTypes(unittest.TestCase):
    """§6.4: bool/int/enum/id_set write correctly; wrong types rejected."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_bool_write_and_read(self):
        ch = self.store.set("global.boss_defeated", True, "ev1")
        self.assertIsNotNone(ch)
        self.assertTrue(self.store.get("global.boss_defeated"))
        self.assertEqual(ch.old_value, False)
        self.assertEqual(ch.new_value, True)

    def test_bool_rejects_int(self):
        with self.assertRaises(FactTypeError):
            self.store.set("global.boss_defeated", 1, "ev1")

    def test_int_write_and_increment(self):
        self.store.set("npc.lily.affection", 50, "ev1")
        self.assertEqual(self.store.get("npc.lily.affection"), 50)
        self.store.increment("npc.lily.affection", 5, "ev2")
        self.assertEqual(self.store.get("npc.lily.affection"), 55)
        self.store.increment("npc.lily.affection", -100, "ev3")
        # Range clamp check: allowed_values=(-100, 100)
        self.assertEqual(self.store.get("npc.lily.affection"), -45)

    def test_int_out_of_range_rejected(self):
        with self.assertRaises(FactValueError):
            self.store.set("npc.lily.affection", 999, "ev1")

    def test_int_rejects_bool(self):
        with self.assertRaises(FactTypeError):
            self.store.set("npc.lily.affection", True, "ev1")

    def test_increment_on_non_int_rejected(self):
        with self.assertRaises(FactTypeError):
            self.store.increment("global.boss_defeated", 1, "ev1")

    def test_enum_write_valid(self):
        self.store.set(
            "location.hill_ruins.guardian_state", "awakened", "ev1"
        )
        self.assertEqual(
            self.store.get("location.hill_ruins.guardian_state"), "awakened"
        )

    def test_enum_rejects_unknown_value(self):
        with self.assertRaises(FactValueError):
            self.store.set(
                "location.hill_ruins.guardian_state", "-party", "ev1"
            )

    def test_id_set_add_and_remove(self):
        self.store.add_to_set("player.reported_rumors", "rumor_a", "ev1")
        self.store.add_to_set("player.reported_rumors", "rumor_b", "ev2")
        self.assertEqual(
            self.store.get("player.reported_rumors"),
            frozenset({"rumor_a", "rumor_b"}),
        )
        self.store.remove_from_set("player.reported_rumors", "rumor_a", "ev3")
        self.assertEqual(
            self.store.get("player.reported_rumors"), frozenset({"rumor_b"})
        )

    def test_id_set_add_duplicate_is_noop(self):
        ch1 = self.store.add_to_set("player.reported_rumors", "rumor_a", "ev1")
        ch2 = self.store.add_to_set("player.reported_rumors", "rumor_a", "ev2")
        self.assertIsNotNone(ch1)
        self.assertIsNone(ch2)


class TestWorldFactStoreUnknownFacts(unittest.TestCase):
    """§6.4: undeclared fact reads raise, never return None."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_get_unknown_raises(self):
        with self.assertRaises(UnknownFactError):
            self.store.get("global.does_not_exist")

    def test_set_unknown_raises(self):
        with self.assertRaises(UnknownFactError):
            self.store.set("global.does_not_exist", True, "ev1")

    def test_definition_unknown_raises(self):
        with self.assertRaises(UnknownFactError):
            self.store.definition("global.does_not_exist")


class TestWorldFactStoreBatchAtomicity(unittest.TestCase):
    """§6.4: batch with one bad entry rolls back the whole batch."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_batch_applies_all_or_nothing(self):
        self.store.set("npc.lily.affection", 50, "ev0")
        changes = [
            WorldFactChange("npc.lily.affection", 50, 60, "ev1"),
            WorldFactChange("global.boss_defeated", False, True, "ev2"),
            # Invalid: unknown fact id.
            WorldFactChange("global.unknown", False, True, "ev3"),
        ]
        with self.assertRaises(WorldFactError):
            self.store.apply_changes(changes)
        # Rollback: lily.affection must still be 50, boss still False.
        self.assertEqual(self.store.get("npc.lily.affection"), 50)
        self.assertEqual(self.store.get("global.boss_defeated"), False)

    def test_batch_with_bad_value_rolls_back(self):
        changes = [
            WorldFactChange("global.boss_defeated", False, True, "ev1"),
            # Invalid: 200 out of range.
            WorldFactChange("npc.lily.affection", 0, 200, "ev2"),
        ]
        with self.assertRaises(WorldFactError):
            self.store.apply_changes(changes)
        self.assertEqual(self.store.get("global.boss_defeated"), False)


class TestWorldFactStoreIdempotency(unittest.TestCase):
    """§6.4: same reason_event_id must not produce a second change."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_repeat_same_reason_is_noop(self):
        ch1 = self.store.set("global.boss_defeated", True, "ev1")
        ch2 = self.store.set("global.boss_defeated", True, "ev1")
        self.assertIsNotNone(ch1)
        self.assertIsNone(ch2)
        self.assertEqual(len(self.store.history()), 1)

    def test_repeat_same_reason_with_different_value_is_noop(self):
        # A replay of the same event MUST NOT overwrite the live value.
        self.store.set("npc.lily.affection", 30, "ev1")
        ch = self.store.set("npc.lily.affection", 70, "ev1")
        self.assertIsNone(ch)
        self.assertEqual(self.store.get("npc.lily.affection"), 30)


class TestWorldFactStoreConditions(unittest.TestCase):
    """§6.3: declarative condition expression evaluation."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_eq_bool(self):
        self.store.set("global.boss_defeated", True, "ev1")
        self.assertTrue(self.store.matches({"eq": {"fact": "global.boss_defeated", "value": True}}))
        self.assertFalse(self.store.matches({"eq": {"fact": "global.boss_defeated", "value": False}}))

    def test_gte_and_lte_int(self):
        self.store.set("npc.lily.affection", 70, "ev1")
        self.assertTrue(self.store.matches({"gte": {"fact": "npc.lily.affection", "value": 70}}))
        self.assertFalse(self.store.matches({"gte": {"fact": "npc.lily.affection", "value": 71}}))
        self.assertTrue(self.store.matches({"lte": {"fact": "npc.lily.affection", "value": 70}}))
        self.assertFalse(self.store.matches({"lte": {"fact": "npc.lily.affection", "value": 69}}))

    def test_neq(self):
        self.assertTrue(self.store.matches({"neq": {"fact": "global.boss_defeated", "value": True}}))

    def test_contains_id_set(self):
        self.store.add_to_set("player.reported_rumors", "r1", "ev1")
        self.assertTrue(self.store.matches({"contains": {"fact": "player.reported_rumors", "value": "r1"}}))
        self.assertFalse(self.store.matches({"contains": {"fact": "player.reported_rumors", "value": "r2"}}))

    def test_all_and_any(self):
        self.store.set("npc.lily.joined", True, "ev1")
        self.store.set("npc.lily.affection", 70, "ev2")
        cond = {
            "all": [
                {"eq": {"fact": "npc.lily.joined", "value": True}},
                {"gte": {"fact": "npc.lily.affection", "value": 70}},
            ]
        }
        self.assertTrue(self.store.matches(cond))
        cond_any = {
            "any": [
                {"eq": {"fact": "npc.lily.joined", "value": False}},
                {"gte": {"fact": "npc.lily.affection", "value": 70}},
            ]
        }
        self.assertTrue(self.store.matches(cond_any))

    def test_not(self):
        self.assertTrue(self.store.matches({"not": {"eq": {"fact": "global.boss_defeated", "value": True}}}))

    def test_unknown_operator_raises(self):
        with self.assertRaises(ConditionError):
            self.store.matches({"bogus_op": {"fact": "global.boss_defeated", "value": True}})

    def test_unknown_fact_in_condition_raises(self):
        with self.assertRaises(UnknownFactError):
            self.store.matches({"eq": {"fact": "global.unknown_fact", "value": True}})

    def test_gte_on_bool_raises(self):
        with self.assertRaises(ConditionError):
            self.store.matches({"gte": {"fact": "global.boss_defeated", "value": 1}})


class TestWorldFactStorePersistence(unittest.TestCase):
    """§6.4: save/load round-trip preserves every value exactly."""

    def setUp(self):
        self.store = WorldFactStore()

    def test_roundtrip_preserves_all_values(self):
        self.store.set("global.boss_defeated", True, "ev1")
        self.store.set("npc.lily.affection", 42, "ev2")
        self.store.set(
            "location.hill_ruins.guardian_state", "awakened", "ev3"
        )
        self.store.add_to_set("player.reported_rumors", "rumor_x", "ev4")
        self.store.add_to_set("player.reported_rumors", "rumor_y", "ev5")
        self.store.set("npc.lily.joined", True, "ev6")

        data = self.store.to_dict()
        restored = WorldFactStore.from_dict(data)

        for fid in self.store.all_fact_ids():
            self.assertEqual(
                self.store.get(fid),
                restored.get(fid),
                f"fact {fid} diverged after round-trip",
            )

    def test_roundtrip_preserves_history_and_reasons(self):
        self.store.set("npc.lily.affection", 30, "ev1")
        self.store.set("npc.lily.affection", 50, "ev2")
        data = self.store.to_dict()
        restored = WorldFactStore.from_dict(data)
        self.assertEqual(len(restored.history()), 2)
        self.assertEqual(restored.last_reason("npc.lily.affection"), "ev2")

    def test_legacy_save_without_world_facts_section(self):
        # An old save that predates world_facts should still load —
        # from_dict(None) gives a fresh store with defaults.
        restored = WorldFactStore.from_dict(None)
        self.assertFalse(restored.get("global.boss_defeated"))
        self.assertEqual(restored.get("npc.lily.affection"), 0)

    def test_legacy_state_seeds_facts_once(self):
        restored = WorldFactStore.from_dict(None)
        legacy = {
            "boss_defeated": True,
            "hidden_ending_unlocked": True,
            "visited": ["whispering_forest", "hill_ruins"],
            "companion": {"joined": True, "affection": 70},
        }
        applied = restored.apply_legacy_state(legacy)
        # 5 facts should have been seeded.
        seeded_ids = {c.fact_id for c in applied}
        self.assertIn("global.boss_defeated", seeded_ids)
        self.assertIn("global.hidden_ending_unlocked", seeded_ids)
        self.assertIn("location.whispering_forest.searched_once", seeded_ids)
        self.assertIn("location.hill_ruins.entrance_unlocked", seeded_ids)
        self.assertIn("npc.lily.joined", seeded_ids)
        self.assertTrue(restored.get("global.boss_defeated"))
        self.assertTrue(restored.get("npc.lily.joined"))
        self.assertEqual(restored.get("npc.lily.affection"), 70)

    def test_legacy_state_does_not_overwrite_new_writes(self):
        restored = WorldFactStore.from_dict(None)
        # New system wrote first.
        restored.set("npc.lily.affection", 30, "ev_new")
        legacy = {"companion": {"joined": True, "affection": 70}}
        applied = restored.apply_legacy_state(legacy)
        # affection should NOT have been seeded — the new write is authoritative.
        seeded_ids = {c.fact_id for c in applied}
        self.assertNotIn("npc.lily.affection", seeded_ids)
        self.assertEqual(restored.get("npc.lily.affection"), 30)
        # But joined was still default -> seeded.
        self.assertTrue(restored.get("npc.lily.joined"))


if __name__ == "__main__":
    unittest.main()
