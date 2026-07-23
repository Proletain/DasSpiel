"""Batch 2 tests: DomainEvent + EventDispatcher (GameOC-MVP-Phase-NEW-1.md §7)."""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest

from phase_new_1_fixtures import _TempSavesDirTestCase

from DasSpiel.engine.events import (
    DomainEvent,
    EventDispatchError,
    EventSchemaError,
)
from DasSpiel.engine.event_dispatcher import EventDispatcher
from DasSpiel.data.event_schemas import (
    EVENT_SCHEMAS,
    validate_event,
    SchemaValidationError,
)


def _ev(event_type: str, data: dict, event_id: str | None = None,
        minute: int = 100, action: str = "act1") -> DomainEvent:
    return DomainEvent.build(
        event_type=event_type,
        game_minute=minute,
        source_action_id=action,
        data=data,
        event_id=event_id,
    )


class TestEventSchemas(unittest.TestCase):
    """§7.1: every event type has a schema; unknown keys and type mismatches fail."""

    def test_first_batch_event_types_registered(self):
        expected = {
            "location_entered", "search_completed", "item_discovered",
            "inventory_changed", "enemy_defeated", "boss_defeated",
            "dialogue_choice_made", "quest_stage_changed",
            "world_fact_changed", "relationship_changed",
            "scheduled_event_due", "time_advanced",
        }
        self.assertEqual(expected, set(EVENT_SCHEMAS.keys()))

    def test_valid_event_passes(self):
        validate_event("location_entered", {
            "from_id": "village_breeze",
            "location_id": "whispering_forest",
            "route_id": "route_v_f",
        })

    def test_missing_required_key_rejected(self):
        with self.assertRaises(SchemaValidationError):
            validate_event("location_entered", {"from_id": "x", "location_id": "y"})

    def test_unknown_key_rejected(self):
        with self.assertRaises(SchemaValidationError):
            validate_event("location_entered", {
                "from_id": "x", "location_id": "y", "route_id": "z",
                "weather": "rain",  # not in schema
            })

    def test_wrong_type_rejected(self):
        with self.assertRaises(SchemaValidationError):
            validate_event("time_advanced", {
                "old_minute": "100", "new_minute": 200,
            })

    def test_bool_rejected_where_int_expected(self):
        with self.assertRaises(SchemaValidationError):
            validate_event("inventory_changed", {
                "item_id": "ruin_key",
                "old_count": True, "new_count": 1, "reason": "x",
            })

    def test_unknown_event_type_rejected(self):
        with self.assertRaises(SchemaValidationError):
            validate_event("totally_made_up", {})


class TestEventDispatcherBasic(unittest.TestCase):
    """§7.2: fixed-order, single-apply, atomic dispatch."""

    def setUp(self):
        self.d = EventDispatcher()
        self.calls: list[str] = []

    def test_listener_called_with_event(self):
        def listener(dispatcher, ev):
            self.calls.append(ev.event_type)
            return None
        self.d.register("L1", listener, priority=10)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        self.d.dispatch_action([ev])
        self.assertEqual(self.calls, ["time_advanced"])

    def test_priority_order_is_deterministic(self):
        order: list[str] = []
        def a(d, ev): order.append("a"); return None
        def b(d, ev): order.append("b"); return None
        def c(d, ev): order.append("c"); return None
        # Register out of priority order; dispatch should still emit a, b, c.
        self.d.register("b", b, priority=20)
        self.d.register("a", a, priority=10)
        self.d.register("c", c, priority=30)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        self.d.dispatch_action([ev])
        self.assertEqual(order, ["a", "b", "c"])

    def test_same_priority_keeps_registration_order(self):
        order: list[str] = []
        self.d.register("first", lambda d, ev: order.append("first") or None, priority=5)
        self.d.register("second", lambda d, ev: order.append("second") or None, priority=5)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        self.d.dispatch_action([ev])
        self.assertEqual(order, ["first", "second"])

    def test_re_register_same_name_replaces(self):
        calls: list[str] = []
        self.d.register("L", lambda d, ev: calls.append("old") or None, priority=1)
        self.d.register("L", lambda d, ev: calls.append("new") or None, priority=1)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        self.d.dispatch_action([ev])
        self.assertEqual(calls, ["new"])
        self.assertEqual(self.d.listener_names(), ["L"])

    def test_same_event_id_only_applied_once(self):
        calls: list[int] = []
        def listener(d, ev): calls.append(ev.game_minute); return None
        self.d.register("L", listener)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60}, event_id="fixed-id")
        self.d.dispatch_action([ev])
        # Replay the same event_id — should be a no-op.
        self.d.dispatch_action([ev])
        self.assertEqual(calls, [100])
        self.assertEqual(self.d.processed_count(), 1)


class TestEventDispatcherAtomicity(unittest.TestCase):
    """§7.2: listener exception rolls back the entire action."""

    def setUp(self):
        self.d = EventDispatcher()

    def test_listener_exception_rolls_back(self):
        side_effects: list[str] = []
        def ok_listener(d, ev):
            side_effects.append("ok_applied")
            return None
        def bad_listener(d, ev):
            raise RuntimeError("boom")
        self.d.register("ok", ok_listener, priority=10)
        self.d.register("bad", bad_listener, priority=20)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        with self.assertRaises(RuntimeError):
            self.d.dispatch_action([ev])
        # Nothing should be in the log.
        self.assertEqual(self.d.event_log(), [])
        self.assertEqual(self.d.processed_count(), 0)
        # The "ok" listener ran (it's a side-effect), but the event was not
        # committed — replaying the same event_id should fire listeners again.
        # This proves rollback restored the processed_event_ids set.
        self.assertFalse(self.d.is_processed(ev.event_id))

    def test_schema_violation_rolls_back(self):
        bad_ev = DomainEvent.build(
            event_type="location_entered",
            game_minute=10,
            source_action_id="a",
            data={"from_id": "x"},  # missing required keys
        )
        with self.assertRaises(EventSchemaError):
            self.d.dispatch_action([bad_ev])
        self.assertEqual(self.d.event_log(), [])
        self.assertEqual(self.d.processed_count(), 0)


class TestEventDispatcherDerived(unittest.TestCase):
    """§7.2: derived events queue at the back; cap exceeded fails the action."""

    def setUp(self):
        self.d = EventDispatcher()

    def test_derived_event_processed_after_input(self):
        order: list[str] = []
        def producer(d, ev):
            order.append(ev.event_type)
            if ev.event_type == "time_advanced":
                return [_ev("location_entered", {
                    "from_id": "x", "location_id": "y", "route_id": "z"
                })]
            return None
        def observer(d, ev):
            order.append(f"obs:{ev.event_type}")
            return None
        self.d.register("producer", producer, priority=10)
        self.d.register("observer", observer, priority=20)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        committed = self.d.dispatch_action([ev])
        self.assertEqual(len(committed), 2)
        self.assertEqual(committed[0].event_type, "time_advanced")
        self.assertEqual(committed[1].event_type, "location_entered")

    def test_cap_exceeded_fails_action(self):
        # Listener that always emits two derived events — exponential growth
        # would blow the cap instantly, but we use linear growth to be safe.
        counter = {"n": 0}
        def producer(d, ev):
            counter["n"] += 1
            if counter["n"] > 200:
                return None
            # Generate a unique derived event each time.
            return [DomainEvent.build(
                event_type="time_advanced",
                game_minute=ev.game_minute + 1,
                source_action_id=ev.source_action_id,
                data={"old_minute": ev.game_minute, "new_minute": ev.game_minute + 1},
            )]
        self.d.register("p", producer, priority=10)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 1})
        with self.assertRaises(EventDispatchError):
            self.d.dispatch_action([ev])
        # Cap exceeded -> rollback -> nothing committed.
        self.assertEqual(self.d.event_log(), [])

    def test_reentrant_dispatch_rejected(self):
        def bad(d, ev):
            # Trying to dispatch from inside a listener is forbidden.
            d.dispatch_action([ev])
            return None
        self.d.register("bad", bad)
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60})
        with self.assertRaises(EventDispatchError):
            self.d.dispatch_action([ev])


class TestEventDispatcherPersistence(unittest.TestCase):
    """§7.2: event log recovers with original event_ids; replays detected."""

    def test_roundtrip_preserves_ids_and_data(self):
        d = EventDispatcher()
        ev1 = _ev("time_advanced", {"old_minute": 0, "new_minute": 60}, event_id="ev-1")
        ev2 = _ev("location_entered", {
            "from_id": "v", "location_id": "f", "route_id": "r"
        }, event_id="ev-2", minute=120)
        d.dispatch_action([ev1, ev2])
        data = d.to_dict()
        restored = EventDispatcher.from_dict(data)
        self.assertEqual(len(restored.event_log()), 2)
        self.assertEqual(restored.event_log()[0].event_id, "ev-1")
        self.assertEqual(restored.event_log()[1].event_id, "ev-2")
        self.assertEqual(restored.event_log()[1].data["location_id"], "f")
        self.assertTrue(restored.is_processed("ev-1"))
        self.assertTrue(restored.is_processed("ev-2"))

    def test_replay_after_restore_is_noop(self):
        d = EventDispatcher()
        ev = _ev("time_advanced", {"old_minute": 0, "new_minute": 60}, event_id="ev-1")
        d.dispatch_action([ev])
        data = d.to_dict()
        restored = EventDispatcher.from_dict(data)
        calls: list[str] = []
        restored.register("obs", lambda dsp, e: calls.append(e.event_id) or None)
        # Re-dispatch the same event_id — should be skipped.
        restored.dispatch_action([ev])
        self.assertEqual(calls, [])

    def test_processed_event_ids_bounded(self):
        # The processed set is unbounded today but the API surface is in
        # place for future bounded eviction. Smoke-test that the set grows.
        d = EventDispatcher()
        for i in range(50):
            ev = _ev("time_advanced", {"old_minute": i, "new_minute": i + 1},
                     event_id=f"ev-{i}")
            d.dispatch_action([ev])
        self.assertEqual(d.processed_count(), 50)


class TestEventDispatcherWiring(_TempSavesDirTestCase):
    """§7.3: dispatcher lives on GameState and survives save/load."""

    def test_game_state_has_dispatcher(self):
        from DasSpiel.engine.game_state import GameState
        gs = GameState()
        gs.new_game("T", 20, "human")
        self.assertIsNotNone(gs.events)
        self.assertIsInstance(gs.events, EventDispatcher)

    def test_game_state_dispatcher_survives_save_load(self):
        from DasSpiel.engine.game_state import GameState
        gs = GameState()
        gs.new_game("T", 20, "human")
        ev = DomainEvent.build(
            event_type="time_advanced",
            game_minute=gs.time.minute,
            source_action_id="test",
            data={"old_minute": gs.time.minute, "new_minute": gs.time.minute + 60},
        )
        gs.events.dispatch_action([ev])
        gs.save("rt.json")
        loaded = GameState()
        self.assertTrue(loaded.load("rt.json"))
        self.assertTrue(loaded.events.is_processed(ev.event_id))


if __name__ == "__main__":
    unittest.main()
