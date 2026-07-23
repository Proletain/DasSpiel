"""Batch 6 tests: world-time Scheduler."""
from __future__ import annotations
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest
from phase_new_1_fixtures import _TempSavesDirTestCase
from DasSpiel.engine.scheduler import Scheduler


class TestScheduler(_TempSavesDirTestCase):

    def test_schedule_once_and_collect(self):
        s = Scheduler()
        s.schedule_once("ev1", 100, "test", {"msg": "hello"})
        due = s.collect_due(0, 50)
        self.assertEqual(len(due), 0)
        due = s.collect_due(0, 100)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0].schedule_id, "ev1")
        self.assertEqual(due[0].payload["msg"], "hello")

    def test_not_due_before_exact_minute(self):
        s = Scheduler()
        s.schedule_once("ev1", 100, "test")
        self.assertEqual(len(s.collect_due(100, 200)), 0,
                         "due at 100 should not fire again (exclusive old)")

    def test_due_at_boundary(self):
        s = Scheduler()
        s.schedule_once("ev1", 100, "test")
        self.assertEqual(len(s.collect_due(99, 100)), 1)
        self.assertEqual(len(s.collect_due(100, 150)), 0, "should not fire twice")

    def test_cancel(self):
        s = Scheduler()
        s.schedule_once("ev1", 50, "test")
        self.assertTrue(s.cancel("ev1"))
        self.assertEqual(len(s.collect_due(0, 100)), 0)
        self.assertFalse(s.cancel("nonexistent"))

    def test_repeat_advances(self):
        s = Scheduler()
        s.schedule_repeat("ev1", 100, 50, "tick")
        due1 = s.collect_due(0, 100)
        self.assertEqual(len(due1), 1)
        due2 = s.collect_due(100, 150)
        self.assertEqual(len(due2), 1, "should fire again at 150")
        due3 = s.collect_due(150, 199)
        self.assertEqual(len(due3), 0, "200 is next")
        due4 = s.collect_due(199, 200)
        self.assertEqual(len(due4), 1, "should fire at 200")

    def test_multiple_events_order_by_due(self):
        s = Scheduler()
        s.schedule_once("b", 200, "later")
        s.schedule_once("a", 100, "sooner")
        due = s.collect_due(0, 300)
        self.assertEqual([e.schedule_id for e in due], ["a", "b"])

    def test_save_round_trip(self):
        s = Scheduler()
        s.schedule_once("ev1", 50, "type1", {"k": "v"})
        s.schedule_repeat("ev2", 100, 30, "type2")
        s.collect_due(0, 50)  # fire ev1
        d = s.to_dict()
        s2 = Scheduler.from_dict(d)
        self.assertIn("ev1", s2._events)
        self.assertIn("ev2", s2._events)
        self.assertIn("ev1", s2._fired_ids)
        # ev1 already fired, should not fire again; ev2 not yet fired
        due1 = s2.collect_due(0, 100)
        self.assertEqual(len(due1), 1, "ev2 should fire")
        self.assertEqual(due1[0].schedule_id, "ev2")
        # second call: nothing left
        self.assertEqual(len(s2.collect_due(0, 100)), 0)


if __name__ == "__main__":
    unittest.main()
