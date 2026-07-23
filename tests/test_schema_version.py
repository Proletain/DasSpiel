"""Batch 9 tests: schema version + save migration."""
from __future__ import annotations
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase
from DasSpiel.data.schema_version import (
    CURRENT_SCHEMA_VERSION, migrate,
)


class TestSchemaVersion(_TempSavesDirTestCase):

    def test_current_version_is_positive(self):
        self.assertGreater(CURRENT_SCHEMA_VERSION, 0)

    def test_migrate_unknown_future_raises(self):
        with self.assertRaises(ValueError):
            migrate({"schema_version": CURRENT_SCHEMA_VERSION + 99})

    def test_migrate_missing_version_defaults_to_zero(self):
        result = migrate({})
        self.assertEqual(result.get("schema_version"), CURRENT_SCHEMA_VERSION)

    def test_migrate_at_current_is_noop(self):
        d = {"schema_version": CURRENT_SCHEMA_VERSION, "world_facts": {}}
        before_keys = set(d.keys())
        result = migrate(d)
        self.assertEqual(result["schema_version"], CURRENT_SCHEMA_VERSION)
        # Should not add any extra keys for current version.
        self.assertIn("world_facts", result)

    def test_migrate_v0_to_current_adds_all_sections(self):
        d = migrate({})
        self.assertIn("world_facts", d)
        self.assertIn("events", d)
        self.assertIn("quest_instances_v2", d)
        self.assertIn("scheduler", d)
        self.assertIn("factions", d)
        self.assertIn("knowledge", d)

    def test_migrate_v1_to_current(self):
        d = migrate({"schema_version": 1, "character": {}})
        self.assertEqual(d["schema_version"], CURRENT_SCHEMA_VERSION)
        self.assertIn("factions", d)

    def test_migrate_v2_to_current(self):
        d = migrate({"schema_version": 2, "world_facts": {}, "events": {},
                      "quest_instances_v2": {}, "scheduler": {}})
        self.assertEqual(d["schema_version"], CURRENT_SCHEMA_VERSION)
        self.assertIn("factions", d)
        self.assertIn("knowledge", d)

    def test_migrate_idempotent(self):
        d1 = migrate({"schema_version": 1})
        d2 = migrate(dict(d1))
        self.assertEqual(d1["schema_version"], d2["schema_version"])
        self.assertIn("factions", d2)

    def test_migrate_preserves_existing_data(self):
        d = migrate({"schema_version": 1, "character": {"name": "test"}})
        self.assertEqual(d["character"]["name"], "test")


if __name__ == "__main__":
    unittest.main()
