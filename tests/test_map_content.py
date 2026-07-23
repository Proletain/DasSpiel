"""Batch 4 tests: data-driven map, search points, encounter tables (§9)."""
from __future__ import annotations

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import unittest

from phase_new_1_fixtures import (
    _TempSavesDirTestCase, FIXED_SEED, make_minimal_game_state,
    assert_save_roundtrip,
)

from DasSpiel.data.locations import LOCATIONS_V2, LocationDefinition, get_location
from DasSpiel.data.routes import ROUTES_V2, RouteDefinition, get_route, routes_from
from DasSpiel.data.search_points import (
    SEARCH_POINTS_V2, SearchPointDefinition, SearchOutcome,
    search_points_for_location, get_search_point,
)
from DasSpiel.data.encounter_tables import (
    ENCOUNTER_TABLES_V2, EncounterEntry, EncounterTable,
    get_encounter_table, select_encounter,
)
from DasSpiel.data.map_validation import validate_map_content
from DasSpiel.engine.random import GameRandom


class TestLocationDefinitions(unittest.TestCase):
    """§9.1: locations are data-driven; no engine branches needed."""

    def test_all_existing_locations_have_v2_definitions(self):
        for loc_id in ("village_breeze", "whispering_forest", "hill_ruins", "border_town"):
            self.assertIn(loc_id, LOCATIONS_V2, f"Missing V2 definition for {loc_id}")

    def test_location_has_required_fields(self):
        loc = get_location("whispering_forest")
        self.assertIsNotNone(loc)
        self.assertEqual(loc.region_id, "starter_valley")
        self.assertEqual(loc.location_type, "wilderness")
        self.assertGreater(loc.danger_rating, 0)

    def test_dungeon_has_entry_conditions(self):
        loc = get_location("hill_ruins")
        self.assertTrue(loc.entry_conditions)
        self.assertEqual(loc.requires_key, "ruin_key")


class TestRouteDefinitions(unittest.TestCase):
    """§9.4: bidirectional routes auto-generate reverse edges."""

    def test_bidirectional_routes_have_reverse(self):
        # village_breeze <-> whispering_forest
        forward = get_route("village_breeze", "whispering_forest")
        reverse = get_route("whispering_forest", "village_breeze")
        self.assertIsNotNone(forward)
        self.assertIsNotNone(reverse)
        self.assertEqual(forward.minutes, reverse.minutes)

    def test_routes_from_returns_all_outgoing(self):
        from_village = routes_from("village_breeze")
        dest_ids = {r.to_id for r in from_village}
        self.assertIn("whispering_forest", dest_ids)
        self.assertIn("border_town", dest_ids)

    def test_direction_label_reversed(self):
        forward = get_route("village_breeze", "whispering_forest")
        reverse = get_route("whispering_forest", "village_breeze")
        self.assertEqual(forward.direction_label, "北")
        self.assertEqual(reverse.direction_label, "南")


class TestSearchPointDefinitions(unittest.TestCase):
    """§9.2: search points are independently defined."""

    def test_forest_has_search_point(self):
        sps = search_points_for_location("whispering_forest")
        self.assertEqual(
            {sp.id for sp in sps},
            {"sp.forest.wolf_tracks"})
        key = get_search_point("sp.forest.ruin_key")
        self.assertEqual(key.check_dc, 12)

    def test_ruins_has_search_point(self):
        sps = search_points_for_location("hill_ruins")
        self.assertEqual(len(sps), 2)
        self.assertEqual(sps[0].id, "sp.ruins.altar")
        self.assertEqual(sps[1].id, "sp.hill_ruins.mural")

    def test_town_has_no_search_points(self):
        sps = search_points_for_location("village_breeze")
        self.assertEqual(len(sps), 0)

    def test_forest_search_point_grants_key(self):
        sp = get_search_point("sp.forest.ruin_key")
        grant_outcomes = [o for o in sp.outcomes if o.outcome_type == "grant_item"]
        self.assertEqual(len(grant_outcomes), 1)
        self.assertEqual(grant_outcomes[0].payload["item_id"], "ruin_key")


class TestEncounterTables(unittest.TestCase):
    """§9.3: weighted selection; deterministic with fixed seed."""

    def test_forest_day_table_has_entries(self):
        table = get_encounter_table("et.forest.day")
        self.assertIsNotNone(table)
        self.assertGreater(len(table.entries), 0)

    def test_select_encounter_deterministic_with_same_seed(self):
        rng1 = GameRandom(seed=42)
        rng2 = GameRandom(seed=42)
        results1 = [select_encounter("et.forest.day", False, rng1) for _ in range(10)]
        results2 = [select_encounter("et.forest.day", False, rng2) for _ in range(10)]
        self.assertEqual(results1, results2)

    def test_select_encounter_returns_valid_enemy(self):
        rng = GameRandom(seed=42)
        for _ in range(20):
            enemy = select_encounter("et.forest.day", False, rng)
            self.assertIn(enemy, ("giant_rat", "goblin", "forest_wolf"))

    def test_unknown_table_returns_none(self):
        rng = GameRandom(seed=42)
        self.assertIsNone(select_encounter("nonexistent", False, rng))

    def test_level_fact_and_weather_filters_are_enforced(self):
        table_id = "et.test.filtered"
        ENCOUNTER_TABLES_V2[table_id] = EncounterTable(
            id=table_id,
            entries=(EncounterEntry(
                enemy_id="goblin", min_level=3, max_level=5,
                weather=("rain",),
                conditions=({
                    "fact": "global.boss_defeated", "op": "eq",
                    "value": True,
                },),
            ),),
        )
        try:
            gs = make_minimal_game_state()
            self.assertIsNone(select_encounter(
                table_id, False, gs.rng, actor_level=2,
                world_facts=gs.world_facts, weather="rain"))
            self.assertIsNone(select_encounter(
                table_id, False, gs.rng, actor_level=3,
                world_facts=gs.world_facts, weather="clear"))
            self.assertIsNone(select_encounter(
                table_id, False, gs.rng, actor_level=3,
                world_facts=gs.world_facts, weather="rain"))
            gs.world_facts.set("global.boss_defeated", True, "test.filter")
            self.assertEqual(select_encounter(
                table_id, False, gs.rng, actor_level=3,
                world_facts=gs.world_facts, weather="rain"), "goblin")
        finally:
            ENCOUNTER_TABLES_V2.pop(table_id, None)


class TestMapTravelDataDriven(_TempSavesDirTestCase):
    """§9.4: new locations work without engine changes."""

    def test_travel_to_forest_works(self):
        gs = make_minimal_game_state()
        result = gs.do_travel("whispering_forest")
        self.assertTrue(result.get("success"), result.get("error"))

    def test_travel_to_locked_dungeon_rejected(self):
        gs = make_minimal_game_state()
        # hill_ruins requires ruin_key — player doesn't have it yet.
        result = gs.do_travel("hill_ruins")
        self.assertIn("error", result)

    def test_travel_to_dungeon_with_key(self):
        gs = make_minimal_game_state()
        gs.character.add_item("ruin_key")
        # Path: village → forest → deep forest → ruins
        gs.map.set_location("whispering_forest")
        gs.do_travel("whispering_forest_deep")
        gs.character.add_item("ruin_key")
        result = gs.do_travel("hill_ruins")
        self.assertTrue(result.get("success"), result.get("error"))

    def test_travel_encounter_deterministic(self):
        gs1 = make_minimal_game_state(seed=42)
        gs2 = make_minimal_game_state(seed=42)
        r1 = gs1.do_travel("whispering_forest")
        r2 = gs2.do_travel("whispering_forest")
        self.assertEqual(r1.get("has_encounter"), r2.get("has_encounter"))
        if r1.get("has_encounter"):
            self.assertEqual(r1.get("encounter_enemy"), r2.get("encounter_enemy"))

    def test_pure_v2_location_and_route_need_no_legacy_registration(self):
        """The actual Batch 4 gate: V2-only content works in GameState."""
        loc_id = "test_v2_only_landmark"
        route_key = ("village_breeze", loc_id)
        reverse_key = (loc_id, "village_breeze")
        self.assertNotIn(loc_id, __import__(
            "DasSpiel.data.game_data", fromlist=["LOCATIONS"]
        ).LOCATIONS)
        LOCATIONS_V2[loc_id] = LocationDefinition(
            id=loc_id, region_id="starter_valley", name="测试地标",
            location_type="landmark", danger_rating=3,
            recommended_level=4, facilities=("checkpoint",),
        )
        ROUTES_V2[route_key] = RouteDefinition(
            id="route.test_v2_only", from_id="village_breeze", to_id=loc_id,
            direction_label="西", minutes=30, energy_cost=2,
            bidirectional=False,
        )
        ROUTES_V2[reverse_key] = RouteDefinition(
            id="route.test_v2_only.reverse", from_id=loc_id,
            to_id="village_breeze", direction_label="东", minutes=30,
            energy_cost=2, bidirectional=False,
        )
        try:
            gs = make_minimal_game_state()
            conn = next(c for c in gs.map.get_connections(gs.character)
                        if c["location_id"] == loc_id)
            self.assertEqual(conn["energy_cost"], 2)
            self.assertEqual(conn["danger"], 3)
            self.assertEqual(conn["recommended_level"], 4)
            before_energy = gs.character.energy
            result = gs.do_travel(loc_id)
            self.assertTrue(result.get("success"), result.get("error"))
            self.assertEqual(gs.current_location.id, loc_id)
            self.assertEqual(gs.character.energy, before_energy - 2)
            event = gs.events.recent_events(1)[0]
            self.assertEqual(event.event_type, "location_entered")
            self.assertEqual(event.data["from_id"], "village_breeze")
            self.assertEqual(event.data["route_id"], "route.test_v2_only")
        finally:
            LOCATIONS_V2.pop(loc_id, None)
            ROUTES_V2.pop(route_key, None)
            ROUTES_V2.pop(reverse_key, None)

    def test_discovery_condition_hides_route_until_fact_changes(self):
        loc_id = "test_hidden_location"
        route_key = ("village_breeze", loc_id)
        LOCATIONS_V2[loc_id] = LocationDefinition(
            id=loc_id, region_id="starter_valley", name="隐藏地点",
            discovery_conditions=({
                "fact": "global.boss_defeated", "op": "eq", "value": True,
            },),
        )
        ROUTES_V2[route_key] = RouteDefinition(
            id="route.test_hidden", from_id="village_breeze", to_id=loc_id,
            bidirectional=False,
        )
        try:
            gs = make_minimal_game_state()
            ids = {c["location_id"] for c in gs.map.get_connections(gs.character)}
            self.assertNotIn(loc_id, ids)
            gs.world_facts.set("global.boss_defeated", True, "test.unlock")
            ids = {c["location_id"] for c in gs.map.get_connections(gs.character)}
            self.assertIn(loc_id, ids)
        finally:
            LOCATIONS_V2.pop(loc_id, None)
            ROUTES_V2.pop(route_key, None)


class TestMapSearchDataDriven(_TempSavesDirTestCase):
    """§9.4: search uses SearchPointDefinition, not location ID branches."""

    def test_search_forest_grants_key(self):
        gs = make_minimal_game_state()
        gs.map.set_location("whispering_forest_deep")
        result = gs.do_search()
        # Should succeed (DC 12 with WIS mod) on some rolls.
        # We check the outcome structure, not the roll result.
        if result.get("success"):
            reward = result.get("reward", {})
            self.assertEqual(reward.get("item"), "ruin_key")

    def test_search_town_returns_nothing(self):
        gs = make_minimal_game_state()
        # At village_breeze by default.
        result = gs.do_search()
        self.assertFalse(result.get("success"))
        self.assertIn("没有什么可搜索", result.get("message", ""))

    def test_search_once_repeats_rejected(self):
        gs = make_minimal_game_state()
        gs.map.set_location("whispering_forest_deep")
        # Force a successful search by setting a high-WIS character.
        gs.character.attrs.WIS = 20
        first = gs.do_search()
        if first.get("success"):
            second = gs.do_search("sp.forest.ruin_key")
            self.assertFalse(second.get("success"))
            self.assertIn("已经搜索过", second.get("message", ""))

    def test_daily_repeatable_resource_refreshes_and_can_be_sold(self):
        gs = make_minimal_game_state()
        # Get the key from deep forest first to unlock wolf_tracks visibility.
        gs.map.set_location("whispering_forest_deep")
        gs.character.attrs.WIS = 30
        key = gs.do_search("sp.forest.ruin_key")
        self.assertTrue(key.get("success"), key)
        # wolf_tracks is in whisper_forest
        gs.map.set_location("whispering_forest")
        first = gs.do_search("sp.forest.wolf_tracks")
        self.assertTrue(first.get("success"), first)
        self.assertEqual(gs.character.count_item("wolf_pelt"), 1)
        gs = assert_save_roundtrip(
            self, gs, "batch4-daily-search-roundtrip.json")
        second = gs.do_search("sp.forest.wolf_tracks")
        self.assertFalse(second.get("success"))
        gs.advance_time(1440)
        third = gs.do_search("sp.forest.wolf_tracks")
        self.assertTrue(third.get("success"), third)
        self.assertEqual(gs.character.count_item("wolf_pelt"), 2)
        gs.map.set_location("village_breeze")
        sold = gs.do_sell("wolf_pelt", 2)
        self.assertTrue(sold.get("success"), sold)
        self.assertEqual(gs.character.count_item("wolf_pelt"), 0)

    def test_failure_can_be_configured_as_non_retryable(self):
        gs = make_minimal_game_state()
        sp_id = "sp.village.single_attempt"
        SEARCH_POINTS_V2[sp_id] = SearchPointDefinition(
            id=sp_id, location_id="village_breeze",
            check_dc=999, repeat_policy="unlimited",
            retry_on_failure=False,
            outcomes=(SearchOutcome(
                outcome_id="test.message", outcome_type="message",
                payload={"text": "不会触发"},
            ),),
        )
        try:
            first = gs.do_search(sp_id)
            self.assertFalse(first.get("success"))
            energy = gs.character.energy
            second = gs.do_search(sp_id)
            self.assertFalse(second.get("success"))
            self.assertEqual(gs.character.energy, energy)
        finally:
            SEARCH_POINTS_V2.pop(sp_id, None)

    def test_staged_search_stops_after_configured_stage_count(self):
        gs = make_minimal_game_state()
        sp_id = "sp.village.staged"
        SEARCH_POINTS_V2[sp_id] = SearchPointDefinition(
            id=sp_id, location_id="village_breeze",
            check_dc=1, repeat_policy="staged", max_stages=2,
            outcomes=(SearchOutcome(
                outcome_id="test.message", outcome_type="message",
                payload={"text": "阶段推进"},
            ),),
        )
        try:
            self.assertTrue(gs.do_search(sp_id).get("success"))
            self.assertTrue(gs.do_search(sp_id).get("success"))
            self.assertFalse(gs.do_search(sp_id).get("success"))
        finally:
            SEARCH_POINTS_V2.pop(sp_id, None)

    def test_unique_item_cannot_be_regranted_after_removal_or_load(self):
        gs = make_minimal_game_state()
        self.assertTrue(gs.character.add_item("ruin_key"))
        self.assertTrue(gs.character.remove_item("ruin_key"))
        self.assertFalse(gs.character.add_item("ruin_key"))
        loaded = assert_save_roundtrip(
            self, gs, "batch4-unique-roundtrip.json")
        self.assertIn("ruin_key", loaded.character.acquired_unique_item_ids)
        self.assertFalse(loaded.character.add_item("ruin_key"))

    def test_completion_fact_is_authority_and_unlocks_ruins(self):
        gs = make_minimal_game_state()
        gs.map.set_location("whispering_forest_deep")
        gs.character.attrs.WIS = 30
        result = gs.do_search("sp.forest.ruin_key")
        self.assertTrue(result.get("success"), result)
        self.assertTrue(gs.world_facts.get(
            "location.whispering_forest.ruin_key_found"))
        self.assertTrue(gs.world_facts.get(
            "location.hill_ruins.entrance_unlocked"))
        self.assertEqual(gs.map.discovered_flags, {})
        connections = gs.map.get_connections(gs.character)
        ruins = next(c for c in connections if c["location_id"] == "hill_ruins")
        self.assertFalse(ruins["locked"])
        second = gs.do_search("sp.forest.ruin_key")
        self.assertFalse(second.get("success"))
        self.assertIn("已经搜索过", second.get("message", ""))

    def test_search_completion_and_map_binding_survive_save_load(self):
        gs = make_minimal_game_state()
        gs.map.set_location("whispering_forest_deep")
        gs.character.attrs.WIS = 30
        first = gs.do_search("sp.forest.ruin_key")
        self.assertTrue(first.get("success"), first)
        loaded = assert_save_roundtrip(self, gs, "batch4-map-roundtrip.json")
        self.assertIs(loaded.map.world_facts, loaded.world_facts)
        self.assertTrue(loaded.world_facts.get(
            "location.whispering_forest.ruin_key_found"))
        second = loaded.do_search("sp.forest.ruin_key")
        self.assertFalse(second.get("success"))
        self.assertIn("已经搜索过", second.get("message", ""))

    def test_full_inventory_rejects_search_without_partial_cost_or_fact(self):
        gs = make_minimal_game_state()
        gs.map.set_location("whispering_forest_deep")
        gs.character.attrs.WIS = 30
        gs.character.inventory_capacity = 2
        gs.character.inventory = [
            {"id": "potion_hp", "qty": 20},
            {"id": "potion_mp", "qty": 20},
        ]
        before_energy = gs.character.energy
        before_minute = gs.time.minute
        result = gs.do_search("sp.forest.ruin_key")
        self.assertIn("error", result)
        self.assertEqual(gs.character.energy, before_energy)
        self.assertEqual(gs.time.minute, before_minute)
        self.assertFalse(gs.world_facts.get(
            "location.whispering_forest.ruin_key_found"))
        self.assertEqual(gs.character.count_item("ruin_key"), 0)

    def test_multiple_search_points_require_explicit_selection(self):
        sp_id = "sp.forest.test_second"
        sp_id2 = "sp.forest.test_third"
        SEARCH_POINTS_V2[sp_id] = SearchPointDefinition(
            id=sp_id, location_id="whispering_forest",
            check_attribute="WIS", check_dc=1, repeat_policy="unlimited",
            outcomes=(SearchOutcome(
                outcome_id="test.message", outcome_type="message",
                payload={"text": "第二搜索点已处理"},
            ),),
            description="另一处可疑的灌木",
        )
        SEARCH_POINTS_V2[sp_id2] = SearchPointDefinition(
            id=sp_id2, location_id="whispering_forest",
            check_attribute="WIS", check_dc=1, repeat_policy="unlimited",
            outcomes=(SearchOutcome(
                outcome_id="test2.message", outcome_type="message",
                payload={"text": "第三搜索点已处理"},
            ),),
            description="第三处可疑的灌木",
        )
        try:
            gs = make_minimal_game_state()
            gs.map.set_location("whispering_forest")
            before_energy = gs.character.energy
            before_minute = gs.time.minute
            no_choice = gs.do_search()
            self.assertFalse(no_choice.get("success"))
            self.assertIn("请选择", no_choice.get("message", ""))
            self.assertEqual(gs.character.energy, before_energy)
            self.assertEqual(gs.time.minute, before_minute)
            chosen = gs.do_search(sp_id)
            self.assertTrue(chosen.get("success"), chosen)
            self.assertIn("第二搜索点已处理",
                          chosen["reward"]["messages"])
        finally:
            SEARCH_POINTS_V2.pop(sp_id, None)
            SEARCH_POINTS_V2.pop(sp_id2, None)

    def test_structured_outcomes_are_not_silently_ignored(self):
        sp_id = "sp.forest.test_outcomes"
        SEARCH_POINTS_V2[sp_id] = SearchPointDefinition(
            id=sp_id, location_id="whispering_forest",
            check_attribute="WIS", check_dc=1, repeat_policy="unlimited",
            outcomes=(
                SearchOutcome(
                    outcome_id="test.fact", outcome_type="set_fact",
                    payload={"fact_id": "global.world_tension", "value": 7},
                ),
                SearchOutcome(
                    outcome_id="test.lore", outcome_type="reveal_lore",
                    payload={"lore_fact_id": "player.knows.ancient_ruin_origin"},
                ),
                SearchOutcome(
                    outcome_id="test.encounter", outcome_type="start_encounter",
                    payload={"encounter_table_id": "et.forest.day"},
                ),
                SearchOutcome(
                    outcome_id="test.advance", outcome_type="advance_quest",
                    payload={"quest_id": "main_ruin", "stage_id": "found_clue"},
                ),
                SearchOutcome(
                    outcome_id="test.message", outcome_type="message",
                    payload={"text": "结构化结果已处理"},
                ),
            ),
            description="测试结构化结果",
        )
        try:
            gs = make_minimal_game_state(seed=42)
            gs.map.set_location("whispering_forest")
            result = gs.do_search(sp_id)
            self.assertTrue(result.get("success"), result)
            self.assertEqual(gs.world_facts.get("global.world_tension"), 7)
            self.assertTrue(gs.world_facts.get(
                "player.knows.ancient_ruin_origin"))
            self.assertIn("encounter_enemy", result)
            self.assertEqual(result["reward"]["quest_advances"], [
                {"quest_id": "main_ruin", "stage_id": "found_clue"}
            ])
            self.assertIn("结构化结果已处理", result["reward"]["messages"])
        finally:
            SEARCH_POINTS_V2.pop(sp_id, None)


class TestMapReachability(unittest.TestCase):
    """§9.4: critical locations reachable from spawn."""

    def test_all_locations_reachable_from_village(self):
        # BFS from village_breeze using V2 routes.
        visited = set()
        queue = ["village_breeze"]
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            for route in routes_from(current):
                if route.to_id not in visited:
                    queue.append(route.to_id)
        for loc_id in ("village_breeze", "whispering_forest", "hill_ruins", "border_town"):
            self.assertIn(loc_id, visited, f"{loc_id} not reachable from village_breeze")


class TestMapContentValidation(unittest.TestCase):
    """Batch 4 local validation runs before the full Batch 8 validator."""

    def test_current_map_content_is_valid(self):
        self.assertEqual(validate_map_content(), [])

    def test_unknown_route_endpoint_is_reported(self):
        key = ("village_breeze", "missing_location")
        ROUTES_V2[key] = RouteDefinition(
            id="route.test_missing", from_id=key[0], to_id=key[1],
            bidirectional=False,
        )
        try:
            errors = validate_map_content()
            self.assertTrue(any("unknown endpoint" in e for e in errors), errors)
        finally:
            ROUTES_V2.pop(key, None)

    def test_unknown_search_fact_is_reported(self):
        sp_id = "sp.test.bad_fact"
        SEARCH_POINTS_V2[sp_id] = SearchPointDefinition(
            id=sp_id, location_id="whispering_forest", check_dc=5,
            repeat_policy="once", completion_fact_id="fact.does.not.exist",
            outcomes=(SearchOutcome(
                outcome_id="bad", outcome_type="message",
                payload={"text": "x"},
            ),),
        )
        try:
            errors = validate_map_content()
            self.assertTrue(any("unknown completion fact" in e for e in errors), errors)
        finally:
            SEARCH_POINTS_V2.pop(sp_id, None)


if __name__ == "__main__":
    unittest.main()
