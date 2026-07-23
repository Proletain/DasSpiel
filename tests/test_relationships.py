"""Batch 7 tests: factions, reputation, knowledge."""
from __future__ import annotations
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase
from DasSpiel.engine.relationships import FactionReputation, RelationshipStore
from DasSpiel.engine.knowledge import KnowledgeStore
from DasSpiel.data.factions import FACTION_DEFINITIONS, get_faction, all_faction_ids


class TestFactionDefinitions(_TempSavesDirTestCase):

    def test_has_two_factions(self):
        self.assertEqual(len(FACTION_DEFINITIONS), 2)

    def test_get_faction_returns_none_for_unknown(self):
        self.assertIsNone(get_faction("nonexistent"))

    def test_all_faction_ids(self):
        ids = all_faction_ids()
        self.assertIn("village_council", ids)
        self.assertIn("garrison", ids)


class TestFactionReputation(_TempSavesDirTestCase):

    def test_default_is_zero(self):
        fr = FactionReputation()
        self.assertEqual(fr.get("village_council"), 0)

    def test_modify_adds_and_clamps(self):
        fr = FactionReputation()
        fr.modify("village_council", 10)
        self.assertEqual(fr.get("village_council"), 10)
        fr.modify("village_council", -5)
        self.assertEqual(fr.get("village_council"), 5)

    def test_modify_clamps_upper(self):
        fr = FactionReputation()
        fr.modify("village_council", 200)
        self.assertEqual(fr.get("village_council"), 100)

    def test_modify_clamps_lower(self):
        fr = FactionReputation()
        fr.modify("village_council", -200)
        self.assertEqual(fr.get("village_council"), -100)

    def test_set_exact(self):
        fr = FactionReputation()
        fr.set("village_council", 42)
        self.assertEqual(fr.get("village_council"), 42)

    def test_set_clamps(self):
        fr = FactionReputation()
        fr.set("village_council", 999)
        self.assertEqual(fr.get("village_council"), 100)

    def test_save_round_trip(self):
        fr = FactionReputation({"village_council": 30, "garrison": -20})
        d = fr.to_dict()
        fr2 = FactionReputation.from_dict(d)
        self.assertEqual(fr2.get("village_council"), 30)
        self.assertEqual(fr2.get("garrison"), -20)

    def test_unknown_faction_defaults_to_zero(self):
        fr = FactionReputation()
        self.assertEqual(fr.get("unknown_faction"), 0)


class TestRelationshipStore(_TempSavesDirTestCase):

    def test_default_zero(self):
        rs = RelationshipStore()
        self.assertEqual(rs.get("lily"), 0)

    def test_modify_and_round_trip(self):
        rs = RelationshipStore()
        rs.modify("lily", 15)
        rs2 = RelationshipStore.from_dict(rs.to_dict())
        self.assertEqual(rs2.get("lily"), 15)


class TestKnowledgeStore(_TempSavesDirTestCase):

    def test_empty_knows_nothing(self):
        ks = KnowledgeStore()
        self.assertFalse(ks.knows("player.knows.ancient_ruin_origin"))

    def test_learn_adds_to_set(self):
        ks = KnowledgeStore()
        ks.learn("player.knows.ancient_ruin_origin")
        self.assertTrue(ks.knows("player.knows.ancient_ruin_origin"))

    def test_save_round_trip(self):
        ks = KnowledgeStore()
        ks.learn("fact_a")
        ks.learn("fact_b")
        d = ks.to_dict()
        ks2 = KnowledgeStore.from_dict(d)
        self.assertTrue(ks2.knows("fact_a"))
        self.assertFalse(ks2.knows("fact_c"))

    def test_bind_world_facts(self):
        ks = KnowledgeStore()
        # Without world_facts, fallback set works.
        self.assertFalse(ks.knows("fact_x"))
        # Bind to None should not crash.
        ks.bind(None)
        self.assertFalse(ks.knows("fact_x"))


if __name__ == "__main__":
    unittest.main()
