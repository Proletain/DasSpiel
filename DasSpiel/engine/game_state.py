"""Core GameState — the authoritative game world."""
from __future__ import annotations
import copy
import uuid
from typing import Optional
from .random import GameRandom
from .time import GameTime
from .character import Character, LEVEL_EXP_TABLE
from .status import StatusManager
from .skills import SkillManager
from .combat import CombatEngine, CombatResult
from .service_transaction import ServiceTransaction
from .quest import QuestManager
from .quest_v2 import QuestManagerV2
from .map import GameMap
from .companion import Companion
from .save_load import save_game, load_game
from .money import format_money
from .world_facts import WorldFactStore
from .events import DomainEvent
from .event_dispatcher import EventDispatcher
from ..data.game_data import *
from ..data.encounter_tables import select_encounter, get_encounter_table


class GameEvent:
    """Recorded game event for AI GM narration."""

    def __init__(self, event_type: str, description: str, data: dict = None, event_id: str = None):
        self.id = event_id or str(uuid.uuid4())
        self.event_type = event_type
        self.description = description
        self.data = data or {}

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.event_type,
                "description": self.description, "data": self.data}


class GameState:
    """Master game state — single source of truth."""

    SCHEMA_VERSION = 3
    GAME_VERSION = "0.3.0"

    def __init__(self):
        self.rng = GameRandom()
        self.time = GameTime()
        self.character: Optional[Character] = None
        self.skills: Optional[SkillManager] = None
        self.companion: Optional[Companion] = None
        self.companions: dict[str, Companion] = {}  # Multi-companion roster
        self.map: Optional[GameMap] = None
        self.quests: Optional[QuestManager] = None
        self.services: Optional[ServiceTransaction] = None
        self.combat: Optional[CombatEngine] = None
        self.content_mode: str = "off"
        self.world_revision: int = 0
        self.current_weather: str = "clear"
        self.event_log: list[GameEvent] = []
        self.transaction_log: list[dict] = []
        self.checkpoint_autosave: bool = True
        self.boss_defeated: bool = False
        self.hidden_ending_unlocked: bool = False
        self.game_phase: str = "creation"  # creation → intro → open_world → ending
        self.game_started: bool = False
        self.ai_mode: str = "template"
        self.ai_consent_shown: bool = False
        self.ai_service = None  # Lazy init
        # Phase 5: town-level lewdness and unified sexual interaction tracking
        self.town_lewdness: dict[str, int] = {}
        self.submitted_interactions: set[str] = set()
        self.unlocked_endings: set[str] = set()
        self.selected_ending_id: str | None = None
        self.companion_events: set[str] = set()
        from ..ai.memory import MemoryStore
        self.companion_memory = MemoryStore()
        # Phase NEW-1 Batch 1: WorldFactStore is the authority for typed
        # world state. Legacy fields (boss_defeated, hidden_ending_unlocked,
        # companion joined/affection, visited) are migrated read-only.
        self.world_facts: WorldFactStore = WorldFactStore()
        # Phase NEW-1 Batch 2: EventDispatcher routes all domain events.
        self.events: EventDispatcher = EventDispatcher()
        # Phase NEW-1 Batch 3: QuestManagerV2 is the primary quest system.
        # Legacy QuestManager is kept only for save migration.
        self.quests: QuestManagerV2 = QuestManagerV2()
        self._legacy_quests: Optional[QuestManager] = None
        # Phase NEW-1 Batch 6: Scheduler for world time events.
        from .scheduler import Scheduler
        self.scheduler: Scheduler = Scheduler()

    def new_game(self, name: str, age: int, race: str):
        """Initialize a new game."""
        if age < 18:
            raise ValueError("角色年龄必须至少为 18 岁")

        # Batch 4 fail-fast gate: authored map content is validated before
        # any new-game state is mutated.
        from ..data.map_validation import assert_valid_map_content
        assert_valid_map_content()

        self.rng = GameRandom()
        self.time = GameTime()
        self.world_revision = 0
        self.current_weather = "clear"
        self.content_mode = "off"
        self.game_started = True
        self.boss_defeated = False
        self.hidden_ending_unlocked = False
        self.ai_mode = "template"
        self.ai_consent_shown = False
        from ..ai.memory import MemoryStore
        self.companion_memory = MemoryStore()
        # Phase NEW-1 Batch 1: fresh world fact store for new game.
        self.world_facts = WorldFactStore()
        # Phase NEW-1 Batch 2: fresh event dispatcher for new game.
        self.events = EventDispatcher()
        # Phase NEW-1 Batch 6: fresh scheduler for new game.
        from .scheduler import Scheduler
        self.scheduler = Scheduler()
        # Phase NEW-1 Batch 7: faction reputation + knowledge.
        from .relationships import FactionReputation
        self.factions = FactionReputation()
        from .knowledge import KnowledgeStore
        self.knowledge = KnowledgeStore(self.world_facts)

        # Initialize AIService for new game
        from ..ai.service import AIService
        self.ai_service = AIService()
        self.ai_service.set_mode(self.ai_mode)

        self.character = Character(name, age, race)

        # Give traits-based starting skills
        self.skills = SkillManager()
        self.skills.add_skill("basic_attack")
        self.skills.add_skill("defend")
        if race == "elf":
            self.skills.add_skill("wind_blade")

        self.companion = Companion()
        self.map = GameMap(self.rng, self.world_facts)
        self.quests = QuestManagerV2()
        self.quests.initialize(self.world_facts)
        self.services = ServiceTransaction(self.rng)
        self.combat = CombatEngine(self.rng)

        self.event_log = []
        self.transaction_log = []

        # Set initial location
        self.map.set_location("village_breeze")

        self.add_event("game_start", f"新游戏开始：{name}，{age}岁，{race}族")

        # Phase NEW-1 Batch 2: wire quest manager as a dispatcher listener
        # so the action layer only publishes DomainEvents. Manual
        # handle_event calls have been removed from do_travel/do_search/
        # combat result handling.
        self._wire_event_listeners()

    def add_event(self, event_type: str, description: str, data: dict = None):
        event = GameEvent(event_type, description, data)
        self.event_log.append(event)
        if len(self.event_log) > 100:
            self.event_log = self.event_log[-100:]
        return event

    def _wire_event_listeners(self):
        """Register V2 quest, world-fact and search-directive listeners."""
        if self.events is None:
            return
        # De-duplicate: clear and re-register on every wire call so we
        # never end up with duplicate listeners after a reload.
        self.events.unregister("quest_v2")
        self.events.unregister("world_fact_bridge")
        self.events.unregister("search_directive_bridge")

        # Wire effect callback so quest effects actually apply.
        self.quests.set_effect_callback(self._apply_quest_effect)

        def quest_v2_listener(dispatcher, ev: DomainEvent):
            """Route DomainEvents to QuestManagerV2 for objective tracking."""
            emitted_stage_changes = self.quests.handle_domain_event(
                ev,
                character=self.character,
                current_location_id=self.current_location.id if self.current_location else "",
                world_facts=self.world_facts,
                game_minute=self.time.minute,
            )
            derived = []
            for et, data in emitted_stage_changes:
                derived.append(DomainEvent.build(
                    event_type=et,
                    game_minute=self.time.minute,
                    source_action_id=ev.source_action_id,
                    data=data,
                ))
            return derived if derived else None

        def world_fact_bridge(dispatcher, ev: DomainEvent):
            if ev.event_type == "world_fact_changed":
                f = ev.data
                self.world_facts.set(
                    f.get("fact_id", ""),
                    f.get("new_value"),
                    reason_event_id=ev.event_id,
                )
            return None

        def search_directive_bridge(dispatcher, ev: DomainEvent):
            """Consume advance_quest directives from search outcomes."""
            if ev.event_type == "search_completed":
                reward = ev.data.get("reward") or {}
                for adv in reward.get("quest_advances", []):
                    qid = adv.get("quest_id")
                    sid = adv.get("stage_id")
                    if qid and sid:
                        self.quests.advance_quest_stage(
                            qid, sid, game_minute=ev.game_minute)
            return None

        self.events.register("world_fact_bridge", world_fact_bridge, priority=5)
        self.events.register("quest_v2", quest_v2_listener, priority=10)
        self.events.register("search_directive_bridge", search_directive_bridge, priority=15)

    def _apply_quest_effect(self, inst, stage_id: str, effect, game_minute: int):
        """Apply a single QuestEffect to the game world.

        This callback is set on QuestManagerV2 so effect application stays
        pure in the manager.  All effects are idempotent via commit keys
        checked by the manager before calling this.
        """
        if not self.character:
            return
        et = effect.effect_type
        p = effect.payload
        if et == "grant_item":
            self.character.add_item(p.get("item_id", ""), p.get("quantity", 1))
        elif et == "remove_item":
            self.character.remove_item(p.get("item_id", ""), p.get("quantity", 1))
        elif et == "grant_money":
            self.character.money_copper += p.get("amount", 0)
        elif et == "grant_exp":
            self.character.grant_exp(p.get("amount", 0))
        elif et == "grant_reputation":
            faction_id = p.get("faction_id", "village_council")
            delta = p.get("amount", 0)
            self.factions.modify(faction_id, delta)
            # Sync to WorldFactStore so quest conditions can check it.
            fact_id = f"faction.{faction_id}.reputation"
            if self.world_facts.has(fact_id):
                self.world_facts.set(
                    fact_id, self.factions.get(faction_id),
                    reason_event_id=f"quest:{inst.quest_id}:{stage_id}:{effect.effect_id}",
                )
        elif et == "grant_faction_reputation":
            faction_id = p.get("faction_id", "village_council")
            delta = p.get("amount", 0)
            self.factions.modify(faction_id, delta)
            fact_id = f"faction.{faction_id}.reputation"
            if self.world_facts.has(fact_id):
                self.world_facts.set(
                    fact_id, self.factions.get(faction_id),
                    reason_event_id=f"quest:{inst.quest_id}:{stage_id}:{effect.effect_id}",
                )
        elif et == "set_fact":
            self.world_facts.set(p.get("fact_id", ""), p.get("value", True),
                                 reason_event_id=f"quest:{inst.quest_id}:{stage_id}:{effect.effect_id}")
        elif et == "unlock_skill":
            if self.skills:
                self.skills.add_skill(p.get("skill_id", ""))
        elif et == "join_companion":
            cid = p.get("companion_id", "lily")
            if cid == "lily" and self.companion and not self.companion.joined:
                self.companion.join()
            elif cid != "lily" and cid not in self.companions:
                self.recruit_companion(cid)
        elif et == "unlock_ending":
            self.unlocked_endings.add(p.get("ending_id", ""))
        elif et == "set_stage_fact":
            # Internal marker; no world side-effect needed.
            pass

    def log_transaction(self, trans_type: str, details: dict):
        self.transaction_log.append({
            "type": trans_type,
            "time": self.time.minute,
            "money_delta": details.get("money_delta", 0),
            "details": details,
        })

    def get_recent_events(self, count: int = 8) -> list[GameEvent]:
        return self.event_log[-count:]

    @property
    def current_location(self):
        return self.map.current_location

    def get_town_lewdness(self, town_id: str) -> int:
        """Get lewdness for a town, default 0."""
        return self.town_lewdness.get(town_id, 0)

    def change_town_lewdness(self, town_id: str, delta: int) -> int:
        """Change lewdness for a town, clamp 0..100, return new value."""
        current = self.get_town_lewdness(town_id)
        self.town_lewdness[town_id] = max(0, min(100, current + delta))
        return self.town_lewdness[town_id]

    def get_protagonist_facts(self, knowledge_tags) -> list[str]:
        """Return protagonist facts filtered for an NPC's knowledge tags."""
        from ..data.protagonist import protagonist_facts_for
        name = self.character.name if self.character else ""
        return protagonist_facts_for(list(knowledge_tags or []), name)

    @staticmethod
    def lewdness_tier(value: int) -> str:
        if value >= 75: return "声名狼藉"
        if value >= 50: return "淫名在外"
        if value >= 30: return "作风开放"
        if value >= 10: return "略有传闻"
        return "清白无闻"

    def advance_time(self, minutes: int):
        old_day = self.time.day
        old_minute = self.time.minute
        self.time.advance(minutes)

        # New day effects
        if self.time.day > old_day:
            self.services.reset_daily_counters(self.time.day)
            # Sleep deprivation check
            if self.character:
                waking_hours = self.time.minute - self.character.last_sleep_minute
                if waking_hours > 1080:  # 18 hours
                    self.character.sleep_deprived = True

        self.world_revision += 1

        # Phase NEW-1 Batch 6: collect and dispatch scheduler events.
        if minutes > 0 and hasattr(self, "scheduler") and self.scheduler is not None:
            due_events = self.scheduler.collect_due(old_minute, self.time.minute)
            for sev in due_events:
                ev = DomainEvent.build(
                    event_type="scheduled_event_due",
                    game_minute=self.time.minute,
                    source_action_id=f"scheduler:{sev.schedule_id}",
                    data={"schedule_id": sev.schedule_id,
                          "payload_type": sev.payload_type,
                          "payload": dict(sev.payload)},
                )
                self.events.dispatch_action([ev])

        # Phase NEW-1 Batch 2: publish time_advanced so listeners (time-based
        # quest objectives) can react.
        # We dispatch only when minutes > 0 to avoid spamming the log with
        # zero-duration advances.
        if minutes > 0 and hasattr(self, "events") and self.events is not None:
            time_event = DomainEvent.build(
                event_type="time_advanced",
                game_minute=self.time.minute,
                source_action_id=f"advance_time:{minutes}",
                data={"old_minute": old_minute, "new_minute": self.time.minute},
            )
            self.events.dispatch_action([time_event])

    # ========== CHECKPOINT / SAVE ==========

    def auto_checkpoint(self):
        """Save at critical moments."""
        if not self.checkpoint_autosave:
            return
        self.save("autosave")

    def save(self, filename: str = "autosave.json") -> bool:
        return save_game(self.to_dict(), filename)

    def load(self, filename: str = "autosave.json") -> bool:
        data = load_game(filename)
        if not data:
            return False
        self.from_dict(data)
        return True

    def to_dict(self) -> dict:
        return {
            "schema_version": self.SCHEMA_VERSION,
            "game_version": self.GAME_VERSION,
            "world_revision": self.world_revision,
            "current_weather": self.current_weather,
            "rng_state": self.rng.to_dict(),
            "time": self.time.to_dict(),
            "character": self.character.to_dict() if self.character else {},
            "skills": self.skills.to_dict() if self.skills else {},
            "companion": self.companion.to_dict() if self.companion else {},
            "companions": {cid: c.to_dict() for cid, c in self.companions.items()},
            "map": self.map.to_dict() if self.map else {},
            "quests": self.quests.to_dict() if self.quests else {},
            "services": self.services.to_dict() if self.services else {},
            "content_mode": self.content_mode,
            "event_log": [e.to_dict() for e in self.event_log],
            "transaction_log": self.transaction_log,
            "boss_defeated": self.boss_defeated,
            "hidden_ending_unlocked": self.hidden_ending_unlocked,
            "game_phase": self.game_phase,
            "game_started": self.game_started,
            "ai_mode": self.ai_mode,
            "ai_consent_shown": self.ai_consent_shown,
            "ai_service": self.ai_service.to_dict() if self.ai_service else {},
            "town_lewdness": self.town_lewdness,
            "submitted_interactions": list(self.submitted_interactions),
            "unlocked_endings": list(self.unlocked_endings),
            "selected_ending_id": self.selected_ending_id,
            "companion_events": list(self.companion_events),
            "companion_memory": self.companion_memory.to_dict(),
            "exposure_legacy": self.character.exposure if self.character else 0,
            "world_facts": self.world_facts.to_dict() if self.world_facts else {},
            "events": self.events.to_dict() if self.events else {},
            "quest_instances_v2": self.quests.to_dict() if self.quests else {},
            "scheduler": self.scheduler.to_dict() if self.scheduler else {},
            "factions": self.factions.to_dict() if self.factions else {},
            "knowledge": self.knowledge.to_dict() if self.knowledge else {},
        }

    def from_dict(self, d: dict):
        """Load state from dict into this instance."""
        self.rng = GameRandom.from_dict(d["rng_state"])
        self.time = GameTime.from_dict(d["time"])
        self.world_revision = d.get("world_revision", 0)
        self.current_weather = d.get("current_weather", "clear")
        self.content_mode = d.get("content_mode", "off")
        self.game_started = d.get("game_started", False)
        self.boss_defeated = d.get("boss_defeated", False)
        self.hidden_ending_unlocked = d.get("hidden_ending_unlocked", False)
        self.game_phase = d.get("game_phase", "open_world")
        self.ai_mode = d.get("ai_mode", "template")
        self.ai_consent_shown = d.get("ai_consent_shown", False)
        # Lazy-init ai_service from saved state, or create default
        from ..ai.service import AIService
        if d.get("ai_service"):
            self.ai_service = AIService.from_dict(d["ai_service"])
            self.ai_service.set_mode(self.ai_mode)
        else:
            self.ai_service = AIService()
            self.ai_service.set_mode(self.ai_mode)

        char_dict = d.get("character")
        if char_dict and isinstance(char_dict, dict):
            self.character = Character.from_dict(char_dict)

        skills_dict = d.get("skills")
        if skills_dict:
            self.skills = SkillManager.from_dict(skills_dict)
        else:
            self.skills = SkillManager()

        companion_dict = d.get("companion")
        if companion_dict:
            self.companion = Companion.from_dict(companion_dict)
        else:
            self.companion = Companion()

        # Multi-companion roster
        companions_data = d.get("companions", {})
        self.companions = {}
        for cid, cdata in companions_data.items():
            self.companions[cid] = Companion.from_dict(cdata)

        # World facts must be restored before the map so V2 discovery,
        # entry and search-completion conditions have their authority bound.
        wf_data = d.get("world_facts")
        if wf_data:
            self.world_facts = WorldFactStore.from_dict(wf_data)
        else:
            self.world_facts = WorldFactStore.from_dict(None)

        map_dict = d.get("map")
        if map_dict:
            self.map = GameMap.from_dict(map_dict, self.rng, self.world_facts)
        else:
            self.map = GameMap(self.rng, self.world_facts)

        quests_dict = d.get("quests")
        # Load V2 quest instances when v2 data is present in the save;
        # otherwise fall back to legacy QuestManager and mark for migration.
        if quests_dict and "instances" in quests_dict:
            self.quests = QuestManagerV2.from_dict(quests_dict)
        elif quests_dict:
            # Legacy QuestManager save — instantiate legacy, then migrate.
            self._legacy_quests = QuestManager.from_dict(quests_dict)
            self.quests = QuestManagerV2()
            self.quests.initialize(self.world_facts)
            self._migrate_legacy_quests_to_v2()
        else:
            self.quests = QuestManagerV2()
            self.quests.initialize(self.world_facts)

        services_dict = d.get("services")
        if services_dict:
            self.services = ServiceTransaction.from_dict(services_dict)
            self.services.rng = self.rng
        else:
            self.services = ServiceTransaction(self.rng)

        self.event_log = [GameEvent(e["type"], e["description"], e.get("data"), e.get("id"))
                        for e in d.get("event_log", [])]
        self.transaction_log = d.get("transaction_log", [])

        # Phase 5 fields
        self.town_lewdness = d.get("town_lewdness", {})
        self.submitted_interactions = set(d.get("submitted_interactions", []))
        self.unlocked_endings = set(d.get("unlocked_endings", []))
        self.selected_ending_id = d.get("selected_ending_id")
        self.companion_events = set(d.get("companion_events", []))
        from ..ai.memory import MemoryStore
        self.companion_memory = MemoryStore.from_dict(d.get("companion_memory", {}))

        self.combat = CombatEngine(self.rng)
        if self.character:
            self.combat.character = self.character
            self.combat.skills = self.skills

        # Phase NEW-1 Batch 1/4: migrate legacy fields only when the save
        # predates the world_facts section.
        if not wf_data:
            # One-way legacy migration: seed defaults from old fields.
            self.world_facts.apply_legacy_state({
                "boss_defeated": self.boss_defeated,
                "hidden_ending_unlocked": self.hidden_ending_unlocked,
                "visited": list(self.map.visited) if self.map else [],
                "discovered_flags": self.map.discovered_flags if self.map else {},
                "companion": self.companion.to_dict() if self.companion else {},
            })
        # Phase NEW-1 Batch 2: restore event dispatcher so replays are detected.
        self.events = EventDispatcher.from_dict(d.get("events"))
        self._wire_event_listeners()
        # Phase NEW-1 Batch 6: restore scheduler state.
        from .scheduler import Scheduler
        self.scheduler = Scheduler.from_dict(d.get("scheduler", {}))
        # Phase NEW-1 Batch 7: restore faction reputation + knowledge.
        from .relationships import FactionReputation
        self.factions = FactionReputation.from_dict(d.get("factions", {}))
        from .knowledge import KnowledgeStore
        self.knowledge = KnowledgeStore.from_dict(
            d.get("knowledge", {}), world_facts=self.world_facts,
        )
        # Restore V2 quest instances from the save's dedicated V2 section.
        qv2_data = d.get("quest_instances_v2")
        if qv2_data:
            self.quests = QuestManagerV2.from_dict(qv2_data)
        elif self._legacy_quests:
            # Migration from legacy QuestManager was done above; keep the
            # migrated state. Do NOT re-migrate.
            pass
    
    def _migrate_legacy_quests_to_v2(self) -> None:
        """One-way migration: copy legacy QuestState into QuestInstanceV2.

        Only fires when loading an old save that lacks ``quest_instances_v2``.
        Keeps quest IDs, states and objective progress aligned.
        """
        if self._legacy_quests is None:
            return
        from .quest import QuestManager
        for qid, qs in self._legacy_quests.quests.items():
            inst = self.quests.instances.get(qid)
            if inst is None:
                continue
            inst.state = qs.state
            # Map legacy objectives to V2 progress when the stage is "main".
            stage = self.quests.definitions[qid].get_stage("main") if qid in self.quests.definitions else None
            if stage:
                inst.current_stage = "main"
                for obj_def in stage.objectives:
                    legacy_obj = next((o for o in qs.objectives if o["type"] == obj_def.type and o["target"] == obj_def.target), None)
                    if legacy_obj:
                        from .quest_v2 import ObjectiveProgress
                        prog = ObjectiveProgress(
                            objective_key=obj_def.key,
                            current=legacy_obj.get("current", 0),
                            met=legacy_obj.get("met", False),
                        )
                        inst.objective_progress[obj_def.key] = prog

    # ========== GAME ACTIONS ==========

    def do_travel(self, dest_id: str) -> dict:
        """Travel to a new location. Returns result dict."""
        if not self.character:
            return {"error": "没有角色"}

        connections = self.map.get_connections(self.character)
        matching = [c for c in connections if c["location_id"] == dest_id]
        if not matching:
            return {"error": "无法前往该地点"}

        conn = matching[0]
        if conn.get("locked"):
            return {"error": conn.get("lock_reason") or "尚未满足进入条件"}
        minutes = conn["minutes"]

        # Route data is the single authority for travel energy.
        energy_cost = conn["energy_cost"]
        if self.character.energy < energy_cost:
            return {"error": f"精力不足（需要 {energy_cost}，当前 {self.character.energy}）"}

        # Auto-checkpoint before leaving safe location
        if self.current_location.danger == 0:
            self.auto_checkpoint()

        # Do travel
        from_id = self.current_location.id
        action_id = f"travel:{uuid.uuid4()}"
        success, msg, has_encounter, enemy_id = self.map.travel_to(
            dest_id, self.time.is_night(), self.character,
            self.current_weather
        )
        if not success:
            return {"error": msg}

        self.character.energy -= energy_cost
        old_minute = self.time.minute
        self.advance_time(minutes)

        # Phase NEW-1 Batch 2: publish location_entered through the dispatcher.
        # The dispatcher is the single source of truth; QuestManager listens
        # for visit objectives. We keep the legacy handle_event call below
        # for one transition release so old code paths keep working; it will
        # be removed in Batch 3 when quest listeners move off handle_event.
        travel_event = DomainEvent.build(
            event_type="location_entered",
            game_minute=self.time.minute,
            source_action_id=action_id,
            data={
                "from_id": from_id,
                "location_id": dest_id,
                "route_id": conn["route_id"],
            },
        )
        self.events.dispatch_action([travel_event])

        self.add_event("travel", msg)
        self.log_transaction("travel", {"dest": dest_id, "minutes": minutes})

        result = {
            "success": True, "message": msg, "location": self.current_location.id,
            "energy_cost": energy_cost, "has_encounter": has_encounter,
        }

        if has_encounter and enemy_id:
            result["encounter_enemy"] = enemy_id

        return result

    def get_search_options(self, include_completed: bool = False) -> list[dict]:
        """Return current data-driven search points for the controller/UI."""
        if not self.character or not self.map:
            return []
        return self.map.available_search_points(
            self.character, include_completed, self.time.day)

    def do_search(self, search_point_id: str | None = None) -> dict:
        """Search the current area."""
        if not self.character:
            return {"error": "没有角色"}

        if self.character.energy < 8:
            return {"error": "精力不足（需要 8）"}

        attempt_day = self.time.day
        attempt = self.map.search_area(
            self.character, search_point_id, attempt_day)
        if not attempt.attempted:
            return {"success": False, "message": attempt.message,
                    "search_point_id": attempt.search_point_id}

        # Validate the entire successful outcome batch before charging time,
        # energy or mutating authoritative state. This prevents a late bad
        # content reference/full inventory from leaving a partial search.
        if attempt.success:
            preview_character = copy.deepcopy(self.character)
            for outcome in attempt.outcomes:
                outcome_type = outcome.get("type")
                payload = outcome.get("payload", {})
                if outcome_type == "grant_item":
                    item_id = payload.get("item_id")
                    quantity = payload.get("quantity", 1)
                    if item_id not in ITEMS:
                        return {"error": f"搜索结果引用未知物品：{item_id}"}
                    if not preview_character.add_item(item_id, quantity):
                        return {"error": f"背包空间不足，无法获得 {ITEMS[item_id]['name']}"}
                elif outcome_type in ("set_fact", "reveal_lore"):
                    fact_id = payload.get("fact_id") or payload.get("lore_fact_id")
                    if not fact_id or not self.world_facts.has(fact_id):
                        return {"error": f"搜索结果引用未知世界事实：{fact_id}"}
                    try:
                        self.world_facts.definition(fact_id)._validate_value(
                            payload.get("value", True), context="search outcome"
                        )
                    except (TypeError, ValueError) as exc:
                        return {"error": f"搜索结果的世界事实值无效：{exc}"}
                elif outcome_type in ("trigger_boss", "message"):
                    pass
                elif outcome_type == "start_encounter":
                    table_id = payload.get("encounter_table_id", "")
                    if get_encounter_table(table_id) is None:
                        return {"error": f"搜索结果引用未知遭遇表：{table_id}"}
                elif outcome_type == "advance_quest":
                    if not payload.get("quest_id") or not payload.get("stage_id"):
                        return {"error": "搜索结果缺少 quest_id 或 stage_id"}
                else:
                    return {"error": f"未知搜索结果类型：{outcome_type}"}

        self.character.energy -= 8
        self.advance_time(60)
        self.map.record_search_attempt(
            attempt.search_point_id, success=attempt.success, day=attempt_day)
        self.add_event("search", attempt.message, {
            "search_point_id": attempt.search_point_id,
            "check_result": attempt.check_result(),
        })

        result = {
            "success": attempt.success,
            "message": attempt.message,
            "search_point_id": attempt.search_point_id,
            "check_result": attempt.check_result(),
        }
        action_id = f"search:{uuid.uuid4()}"
        loc_id = self.current_location.id
        reward: dict = {"items": [], "messages": [], "fact_changes": [],
                        "lore_facts": [], "quest_advances": []}
        domain_events: list[DomainEvent] = []

        if attempt.success:
            for outcome in attempt.outcomes:
                outcome_type = outcome["type"]
                payload = outcome.get("payload", {})
                outcome_id = outcome.get("outcome_id", outcome_type)
                reason_id = f"{action_id}:{outcome_id}"
                if outcome_type == "grant_item":
                    item_id = payload["item_id"]
                    quantity = payload.get("quantity", 1)
                    old_count = self.character.count_item(item_id)
                    if not self.character.add_item(item_id, quantity):
                        return {"error": f"背包空间不足，无法获得 {ITEMS.get(item_id, {}).get('name', item_id)}"}
                    new_count = self.character.count_item(item_id)
                    reward["items"].append({"item_id": item_id, "quantity": quantity})
                    # Legacy single-item display/quest bridge.
                    reward.setdefault("item", item_id)
                    domain_events.extend([
                        DomainEvent.build(
                            event_type="item_discovered",
                            game_minute=self.time.minute,
                            source_action_id=action_id,
                            data={"item_id": item_id, "quantity": quantity,
                                  "location_id": loc_id, "source_id": attempt.search_point_id},
                        ),
                        DomainEvent.build(
                            event_type="inventory_changed",
                            game_minute=self.time.minute,
                            source_action_id=action_id,
                            data={"item_id": item_id, "old_count": old_count,
                                  "new_count": new_count, "reason": "search"},
                        ),
                    ])
                elif outcome_type in ("set_fact", "reveal_lore"):
                    fact_id = payload.get("fact_id") or payload.get("lore_fact_id")
                    value = payload.get("value", True)
                    if not fact_id or not self.world_facts.has(fact_id):
                        return {"error": f"搜索结果引用未知世界事实：{fact_id}"}
                    change = self.world_facts.set(fact_id, value, reason_id)
                    if change:
                        reward["fact_changes"].append({
                            "fact_id": fact_id, "old_value": change.old_value,
                            "new_value": change.new_value,
                        })
                        if outcome_type == "reveal_lore":
                            reward["lore_facts"].append(fact_id)
                        domain_events.append(DomainEvent.build(
                            event_type="world_fact_changed",
                            game_minute=self.time.minute,
                            source_action_id=action_id,
                            data={"fact_id": fact_id, "old_value": change.old_value,
                                  "new_value": change.new_value},
                        ))
                elif outcome_type == "trigger_boss":
                    result["trigger_boss"] = True
                    result["boss_enemy_id"] = payload.get("enemy_id")
                elif outcome_type == "start_encounter":
                    table_id = payload.get("encounter_table_id", "")
                    enemy_id = select_encounter(
                        table_id, self.time.is_night(), self.rng,
                        actor_level=self.character.level,
                        world_facts=self.world_facts,
                        weather=self.current_weather)
                    if enemy_id:
                        result["encounter_enemy"] = enemy_id
                elif outcome_type == "advance_quest":
                    # Cross-system directive consumed by QuestManagerV2 once
                    # Batch 3 is wired. It is surfaced explicitly rather than
                    # silently ignored or mutating legacy quest internals.
                    reward["quest_advances"].append(dict(payload))
                elif outcome_type == "message":
                    text = payload.get("text") or payload.get("text_key", "")
                    if text:
                        reward["messages"].append(text)
                else:
                    return {"error": f"未知搜索结果类型：{outcome_type}"}

        if any(reward.values()):
            result["reward"] = reward

        search_event = DomainEvent.build(
            event_type="search_completed",
            game_minute=self.time.minute,
            source_action_id=action_id,
            data={
                "location_id": loc_id,
                "search_point_id": attempt.search_point_id,
                "outcome": "success" if attempt.success else "failure",
                "check_result": attempt.check_result(),
                "reward": reward if any(reward.values()) else None,
            },
        )
        self.events.dispatch_action([search_event] + domain_events)

        return result

    def do_rest(self, service_id: str) -> dict:
        """Use a rest service."""
        if not self.character:
            return {"error": "没有角色"}

        svc_def = SERVICES.get(service_id)
        if not svc_def:
            return {"error": "未知休息方式"}

        loc = LOCATIONS.get(self.current_location.id, {})

        result = self.services.use_rest_service(service_id, self.character,
                                                 self.current_location.id, loc)
        if not result.success:
            return {"error": result.message}

        duration = svc_def.get("duration", 0)
        if svc_def.get("duration_sleep"):
            # Clear and set sleep timing BEFORE time advance
            self.character.sleep_deprived = False
            # Sleep until next wake time
            if service_id == "rest_inn":
                # Until 08:00 next day
                target = (self.time.day * 1440 + 8 * 60)
                if self.time.minute >= target:
                    target += 1440
                duration = target - self.time.minute
            elif service_id == "rest_camp":
                # Until 06:00
                target = (self.time.day * 1440 + 6 * 60)
                if self.time.minute >= target:
                    target += 1440
                duration = target - self.time.minute

        self.advance_time(duration)

        # Update wake time after advancing for accurate deprivation tracking
        if svc_def.get("duration_sleep"):
            self.character.last_sleep_minute = self.time.minute
            self.character.sleep_deprived = False  # Re-clear in case advance_time set it

        # Camp encounter check
        if service_id == "rest_camp" and not LOCATIONS[self.current_location.id].get("safe_rest", True):
            encounter_chance = LOCATIONS[self.current_location.id].get("camp_encounter_chance", 25)
            has_encounter = self.rng.chance(encounter_chance)
            if has_encounter:
                result.message += "（夜间遭遇！）"
                result.risk_event = "encounter"

        self.add_event("rest", result.message)
        self.log_transaction("rest", {
            "service_id": service_id,
            "money_delta": result.money_delta,
        })

        # Auto-checkpoint after inn stay
        if service_id == "rest_inn":
            self.auto_checkpoint()

        return {
            "success": True, "message": result.message,
            "hp_delta": result.hp_delta, "mp_delta": result.mp_delta,
            "energy_delta": result.energy_delta, "money_delta": result.money_delta,
            "risk_event": getattr(result, "risk_event", ""),
        }

    def do_rest_until_night(self) -> dict:
        """Rest at inn until night (20:00), costs 1 silver."""
        if not self.character:
            return {"error": "没有角色"}

        if "inn" not in self.current_location.facilities:
            return {"error": "此处没有旅店"}

        NIGHT_START = 20 * 60
        current = self.time.minute
        if self.time.hour >= 20:
            next_day_start = (self.time.day + 1) * 1440 + NIGHT_START
            duration = next_day_start - current
        else:
            duration = self.time.day * 1440 + NIGHT_START - current

        price = 100
        if self.character.money_copper < price:
            return {"error": f"金钱不足（需要 {price} 铜币）"}

        self.character.money_copper -= price
        hp_before, mp_before, energy_before = self.character.hp, self.character.mp, self.character.energy
        self.character.hp = min(self.character.max_hp, self.character.hp + int(self.character.max_hp * 0.35))
        self.character.mp = min(self.character.max_mp, self.character.mp + int(self.character.max_mp * 0.35))
        self.character.energy = min(self.character.max_energy, self.character.energy + 40)
        self.character.sleep_deprived = False
        self.advance_time(duration)
        self.character.last_sleep_minute = self.time.minute
        self.character.sleep_deprived = False

        msg = f"点了杯啤酒打发时间。HP +{self.character.hp - hp_before}、MP +{self.character.mp - mp_before}、精力 +{self.character.energy - energy_before}，花费 1银"
        self.add_event("rest_until_night", msg)
        self.log_transaction("rest_until_night", {"money_delta": -price})
        self.auto_checkpoint()
        return {"success": True, "message": msg, "hp_delta": self.character.hp - hp_before,
                "mp_delta": self.character.mp - mp_before, "energy_delta": self.character.energy - energy_before,
                "money_delta": -price}

    def do_brothel(self, service_id: str) -> dict:
        """Use a brothel/street service with unified sexual interaction."""
        if self.content_mode == "off":
            return {"error": "内容模式已关闭"}
        if not self.character:
            return {"error": "没有角色"}

        svc_def = SERVICES.get(service_id)
        if not svc_def:
            return {"error": "未知服务"}

        result = self.services.use_brothel_service(
            service_id, self.character, self.time,
            self.current_location.id, self.content_mode, self.town_lewdness,
            faction_reputation=self.factions.to_dict() if hasattr(self, "factions") and self.factions else None,
        )

        if not result.success:
            return {"error": result.message}

        duration = svc_def.get("duration", 60)
        self.advance_time(duration)

        # For sexual services, route through unified settlement
        if svc_def.get("service_category") == "sexual":
            from .sexual_interaction import SexualInteractionRequest, resolve_sexual_interaction
            import uuid
            si_req = SexualInteractionRequest(
                interaction_id=str(uuid.uuid4()),
                origin=svc_def.get("interaction_origin", service_id),
                actor_id=self.character.name,
                target_ids=["customer"],
                location_id=self.current_location.id,
                action_id=service_id,
                outcome="completed",
                intensity_tier=1,
                duration_minutes=duration,
                payment_copper=getattr(result, "payment_received", 0),
                risk_profile=svc_def.get("risk_profile", "low"),
            )
            si_result = resolve_sexual_interaction(self, si_req)
            if si_result.hp_delta:
                result.message += f"（魅魔血统：HP +{si_result.hp_delta}、精力 +{si_result.energy_delta}）"

        self.add_event("brothel", result.message)
        self.log_transaction("brothel", {"service_id": service_id, "money_delta": result.money_delta})

        return {
            "success": True, "message": result.message,
            "money_delta": result.money_delta,
            "lewdness_delta": getattr(result, "lewdness_delta", 0),
            "awaken_delta": getattr(result, "awaken_delta", 0),
        }

    def do_buy(self, item_id: str, quantity: int) -> dict:
        """Buy an item from the current location's shop."""
        if not self.character:
            return {"error": "没有角色"}

        if "market" not in self.current_location.facilities and "guild" not in self.current_location.facilities:
            return {"error": "此处没有商店"}

        item = ITEMS.get(item_id)
        if not item:
            return {"error": "未知物品"}

        result = self.services.buy_item(item_id, quantity, self.character, self.current_location.id)
        if not result.success:
            return {"error": result.message}

        self.advance_time(5)
        self.add_event("buy", result.message)
        self.log_transaction("buy", {
            "item_id": item_id, "quantity": quantity,
            "money_delta": result.money_delta,
        })

        # Phase NEW-1 Batch 2: publish inventory_changed through dispatcher.
        self.events.dispatch_action([DomainEvent.build(
            event_type="inventory_changed",
            game_minute=self.time.minute,
            source_action_id=f"buy:{item_id}",
            data={
                "item_id": item_id,
                "old_count": self.character.count_item(item_id) - quantity,
                "new_count": self.character.count_item(item_id),
                "reason": "buy",
            },
        )])

        return {"success": True, "message": result.message, "money_delta": result.money_delta}

    def do_sell(self, item_id: str, quantity: int = 1) -> dict:
        """Sell an item from inventory. Atomic: no partial removal."""
        if not self.character:
            return {"error": "没有角色"}

        if "market" not in self.current_location.facilities:
            return {"error": "此处没有商店"}

        # Validate we have enough
        owned = self.character.count_item(item_id)
        if owned < quantity:
            return {"error": "背包中没有足够的该物品"}

        item = ITEMS.get(item_id)
        if not item:
            return {"error": "未知物品"}

        if item.get("type") == "quest":
            return {"error": "任务道具不可出售"}

        # Check if equipped
        for slot, equipped in self.character.equipment.items():
            if equipped and equipped.get("id") == item_id:
                return {"error": "已装备的物品不可出售"}

        # Calculate sell price
        base_price = item.get("sell_price", item.get("buy_price", 0))
        if base_price == 0:
            base_price = item.get("buy_price", 0) // 2
        total_price = round(base_price * 0.5 * quantity)

        # Remove and pay in one step
        old_count = self.character.count_item(item_id)
        self.character.remove_item(item_id, quantity)
        self.character.money_copper += total_price

        self.advance_time(5)
        msg = f"出售了 {item['name']} x{quantity}，获得 {total_price} 铜币"
        self.add_event("sell", msg)
        self.log_transaction("sell", {
            "item_id": item_id, "quantity": quantity,
            "money_delta": total_price,
        })

        # Phase NEW-1 Batch 2: publish inventory_changed through dispatcher.
        self.events.dispatch_action([DomainEvent.build(
            event_type="inventory_changed",
            game_minute=self.time.minute,
            source_action_id=f"sell:{item_id}",
            data={
                "item_id": item_id,
                "old_count": old_count,
                "new_count": self.character.count_item(item_id),
                "reason": "sell",
            },
        )])

        return {"success": True, "message": msg, "money_delta": total_price}

    def do_use_item(self, item_id: str, in_combat: bool = False) -> dict:
        """Use a consumable item."""
        if not self.character:
            return {"error": "没有角色"}

        result = self.services.use_consumable(item_id, self.character, self.time, in_combat)
        if not result.success:
            return {"error": result.message}

        return {"success": True, "message": result.message,
                "hp_delta": result.hp_delta, "mp_delta": result.mp_delta,
                "energy_delta": result.energy_delta}

    # ── Multi-companion ────────────────────────────────────────────

    def recruit_companion(self, companion_id: str, initial_affection: int = 30) -> dict:
        """Recruit a new companion by ID."""
        from ..data.companion_definitions import COMPANION_DEFINITIONS
        if companion_id not in COMPANION_DEFINITIONS:
            return {"error": f"未知伙伴 ID: {companion_id}"}
        if companion_id in self.companions and self.companions[companion_id].joined:
            return {"error": "该伙伴已在队伍中"}
        c = Companion(companion_id=companion_id)
        c.join(initial_affection=initial_affection)
        self.companions[companion_id] = c
        self.add_event("companion", f"{c.name} 加入了队伍！")
        return {"success": True, "companion_id": companion_id, "name": c.name}

    def get_joined_companions(self) -> list[Companion]:
        """Return all joined companions."""
        return [c for c in self.companions.values() if c.joined]

    def has_companion(self, companion_id: str) -> bool:
        return companion_id in self.companions and self.companions[companion_id].joined

    def start_combat(self, enemy_ids: list[str]) -> dict:
        """Start a combat encounter."""
        if not self.character:
            return {"error": "没有角色"}

        # Auto-checkpoint before combat
        self.auto_checkpoint()

        self.combat.init_combat(self.character, self.skills, enemy_ids, self.companion)
        self.game_phase = "combat"

        return {"success": True, "message": "战斗开始！",
                "enemies": [{"name": ENEMIES[eid]["name"], "hp": ENEMIES[eid]["hp"],
                             "max_hp": ENEMIES[eid]["hp"]} for eid in enemy_ids]}

    def do_combat_action(self, action_type: str, skill_id: str = None,
                         item_id: str = None, target_idx: int = 0) -> dict:
        """Player's combat action."""
        if not self.combat or self.combat.combat_over:
            return {"error": "没有进行中的战斗"}

        event = self.combat.player_action(action_type, skill_id, item_id, target_idx)
        if event.event_type == "error":
            return {"error": event.description}

        result = {"success": True, "message": event.description,
                  "event_type": event.event_type, "fatal": event.fatal,
                  "damage": event.damage, "critical": event.critical}

        # Sync HP
        if self.character:
            self.character.hp = self.combat.player.hp
            self.character.mp = self.combat.player.mp

        # Check combat end
        if self.combat.combat_over:
            combat_result = self.combat.finish_combat()
            result["combat_result"] = self._apply_combat_result(combat_result)

        return result

    def do_enemy_turn(self) -> dict:
        """Execute enemy turn in combat."""
        if not self.combat or self.combat.combat_over:
            return {"error": "没有进行中的战斗"}

        if not self.combat.is_enemy_turn():
            return {"error": "不是敌方回合"}

        event = self.combat.enemy_turn()
        # Sync HP
        if self.character:
            self.character.hp = self.combat.player.hp

        result = {"success": True, "message": event.description,
                  "event_type": event.event_type}

        if self.combat.combat_over:
            combat_result = self.combat.finish_combat()
            result["combat_result"] = self._apply_combat_result(combat_result)

        return result

    def _apply_combat_result(self, result: CombatResult) -> dict:
        """Apply combat result to game state."""
        if result.victory:
            # Human race bonus: +5% money from combat
            if self.character.race == "human":
                bonus = int(result.money_gained * 0.05)
                self.character.money_copper += result.money_gained + bonus
            else:
                self.character.money_copper += result.money_gained

            exp_result = self.character.grant_exp(result.exp_gained)
            new_levels = exp_result["levels"]

            # Level-based skill unlocks
            self._check_skill_unlocks()

            # Add drops
            for item_id, qty in result.items_gained:
                self.character.add_item(item_id, qty)
                # Phase NEW-1 Batch 2: publish inventory_changed through dispatcher.
                self.events.dispatch_action([DomainEvent.build(
                    event_type="inventory_changed",
                    game_minute=self.time.minute,
                    source_action_id=f"combat:{getattr(self.combat, 'combat_id', 'unknown')}",
                    data={
                        "item_id": item_id,
                        "old_count": self.character.count_item(item_id) - qty,
                        "new_count": self.character.count_item(item_id),
                        "reason": "combat_drop",
                    },
                )])

            # Update quests via event system
            for enemy in self.combat.enemies:
                if enemy.alive:
                    continue
                enemy_id = enemy.enemy_id
                is_boss = bool(ENEMIES.get(enemy_id, {}).get("is_boss"))
                if is_boss:
                    self.events.dispatch_action([DomainEvent.build(
                        event_type="boss_defeated",
                        game_minute=self.time.minute,
                        source_action_id=f"combat:{getattr(self.combat, 'combat_id', 'unknown')}",
                        data={
                            "enemy_id": enemy_id,
                            "location_id": self.current_location.id,
                            "combat_id": getattr(self.combat, 'combat_id', 'unknown'),
                        },
                    )])
                else:
                    self.events.dispatch_action([DomainEvent.build(
                        event_type="enemy_defeated",
                        game_minute=self.time.minute,
                        source_action_id=f"combat:{getattr(self.combat, 'combat_id', 'unknown')}",
                        data={
                            "enemy_id": enemy_id,
                            "location_id": self.current_location.id,
                            "combat_id": getattr(self.combat, 'combat_id', 'unknown'),
                        },
                    )])

            # Boss defeated — legacy flag and world fact.
            if result.boss_defeated:
                self.boss_defeated = True
                # WorldFactStore is the authority; legacy field is mirrored.
                fact_change = self.world_facts.set(
                    "global.boss_defeated", True,
                    reason_event_id=f"boss:{result.boss_defeated}",
                )
                if fact_change:
                    self.events.dispatch_action([DomainEvent.build(
                        event_type="world_fact_changed",
                        game_minute=self.time.minute,
                        source_action_id=f"combat:{getattr(self.combat, 'combat_id', 'unknown')}",
                        data={
                            "fact_id": "global.boss_defeated",
                            "old_value": fact_change.old_value,
                            "new_value": fact_change.new_value,
                        },
                    )])

                # Hidden ending check: Lily joined + affection >= 70 + awaken >= 60
                if self.companion.joined and self.companion.affection >= 70 and self.character.succubus_awaken >= 60:
                    self.hidden_ending_unlocked = True
                    he_change = self.world_facts.set(
                        "global.hidden_ending_unlocked", True,
                        reason_event_id=f"hidden_ending:{result.boss_defeated}",
                    )
                    if he_change:
                        self.events.dispatch_action([DomainEvent.build(
                            event_type="world_fact_changed",
                            game_minute=self.time.minute,
                            source_action_id=f"combat:{getattr(self.combat, 'combat_id', 'unknown')}",
                            data={
                                "fact_id": "global.hidden_ending_unlocked",
                                "old_value": he_change.old_value,
                                "new_value": he_change.new_value,
                            },
                        )])

            # Companion unlock
            quest_goblin = self.quests.instances.get("goblin_harassment")
            if quest_goblin and quest_goblin.state == "completed" and not self.companion.joined:
                self.companion.join()
                self.add_event("companion", "莉莉加入了队伍！")

            # V2 quest manager handles collect objectives via dispatcher
            # listeners; no manual update_objectives call needed.

            self.character.clamp_resources()

            # Charm success skill unlock
            if getattr(self.combat, '_charm_success', False):
                self._check_skill_unlocks(charm_success=True)

            self.add_event("combat_victory", f"战斗胜利！获得 {result.exp_gained} EXP、{format_money(result.money_gained)}")
            self.log_transaction("combat_reward", {
                "exp": result.exp_gained, "money": result.money_gained
            })
            self.game_phase = "open_world"

            return {
                "victory": True, "exp": result.exp_gained, "money": result.money_gained,
                "items": result.items_gained, "levels_gained": new_levels,
                "boss_defeated": result.boss_defeated,
            }

        elif result.escaped:
            self.advance_time(30)
            self.add_event("combat_flee", "成功逃离战斗")
            self.game_phase = "open_world"
            return {"victory": False, "escaped": True}

        else:
            # Defeat
            money_lost = result.money_gained  # Negative value
            self.character.money_copper = max(0, self.character.money_copper + money_lost)
            self.add_event("combat_defeat", f"战斗失败，损失了 {format_money(-money_lost)}")
            self.game_phase = "open_world"
            # Reload checkpoint
            return {"victory": False, "escaped": False, "defeated": True,
                    "money_lost": -money_lost, "should_reload": True}

    # ========== QUEST ACTIONS ==========

    def do_accept_quest(self, quest_id: str) -> dict:
        err = self.quests.accept(quest_id, self.character.level, self.time.minute)
        if err:
            return {"error": err}
        qdef = self.quests.definitions.get(quest_id)
        title = qdef.title if qdef else quest_id
        self.add_event("quest_accept", f"接取任务：{title}")
        return {"success": True}

    def do_complete_quest(self, quest_id: str) -> dict:
        result = self.quests.complete(
            quest_id, self.character, self.current_location.id, self.time.minute)
        if "error" in result:
            return {"error": result["error"]}
        self.add_event("quest_complete", f"完成任务：{result['name']}")

        # Companion join trigger
        if quest_id == "goblin_harassment" and not self.companion.joined:
            self.companion.join()
            self.add_event("companion", "莉莉加入了队伍！")

        # Skill unlocks from quests
        self._check_skill_unlocks(quest_id)

        return {"success": True, **result}

    def _check_skill_unlocks(self, quest_id: str = None, charm_success: bool = False):
        """Grant skills based on conditions."""
        if not self.skills or not self.character:
            return
        c = self.character

        # Quest-based unlocks
        if quest_id == "rat_problem":
            self.add_event("skill_unlock", f"解锁技能：疾刺、治愈术")
            self.skills.add_skill("quick_stab")
            self.skills.add_skill("heal")

        if quest_id == "goblin_harassment":
            self.add_event("skill_unlock", f"解锁技能：祝福")
            self.skills.add_skill("bless")

        if quest_id == "ruin_key_search":
            self.add_event("skill_unlock", f"解锁技能：火球术")
            self.skills.add_skill("fireball")

        # Level-based unlocks (checked on level up too)
        if c.level >= 2:
            self.skills.add_skill("dodge_step")
            self.skills.add_skill("charm")

        if c.level >= 3:
            self.skills.add_skill("seductive_whisper")
            self.skills.add_skill("pleasure_touch")

        if c.level >= 4:
            self.skills.add_skill("essence_drain")

        # Charm success
        if charm_success:
            self.skills.add_skill("soul_kiss")

    def do_abandon_quest(self, quest_id: str) -> dict:
        err = self.quests.abandon(quest_id)
        if err:
            return {"error": err}
        qdef = self.quests.definitions.get(quest_id)
        title = qdef.title if qdef else quest_id
        self.add_event("quest_abandon", f"放弃任务：{title}")
        return {"success": True}

    def publish_dialogue_choice(self, npc_id: str, topic_id: str,
                                 choice_id: str = "") -> None:
        """Publish a dialogue_choice_made DomainEvent.

        Called by the dialogue system when the player makes a meaningful
        dialogue choice.  QuestManagerV2 listens for this to update
        ``talk`` and ``choose_dialogue`` objectives.
        """
        if self.events is None:
            return
        self.events.dispatch_action([DomainEvent.build(
            event_type="dialogue_choice_made",
            game_minute=self.time.minute,
            source_action_id=f"dialogue:{npc_id}:{topic_id}",
            data={
                "npc_id": npc_id,
                "topic_id": topic_id,
                "choice_id": choice_id or topic_id,
            },
        )])

    def do_distribute_attr(self, attr_name: str) -> dict:
        """Distribute one attribute point."""
        if not self.character:
            return {"error": "没有角色"}

        if self.character.attr_points <= 0:
            return {"error": "没有可用的属性点"}

        if attr_name not in ("STR", "DEX", "CON", "INT", "WIS", "CHA"):
            return {"error": "无效属性名"}

        current = getattr(self.character.attrs, attr_name)
        if current >= 16:
            return {"error": "单项属性分配前最高 16"}

        setattr(self.character.attrs, attr_name, current + 1)
        self.character.attr_points -= 1

        # Recalculate derived stats
        self.character.max_hp = self.character._calc_max_hp()
        self.character.max_mp = self.character._calc_max_mp()
        self.character.clamp_resources()

        return {"success": True, "attr": attr_name, "value": current + 1,
                "points_left": self.character.attr_points}

    def do_equip(self, item_id: str, slot: str = None) -> dict:
        """Equip an item from inventory."""
        if not self.character:
            return {"error": "没有角色"}

        item = ITEMS.get(item_id)
        if not item:
            return {"error": "未知物品"}

        if not slot:
            slot = item.get("slot")
        if not slot:
            return {"error": "此物品不可装备"}

        if not self.character.has_item(item_id):
            return {"error": "背包中没有此物品"}

        # Remove from inventory, equip
        self.character.remove_item(item_id)
        old = self.character.equip(item, slot)

        # ── 反差风味装备消息 ──
        name = item['name']
        gender = item.get('gender', '')
        sexiness = item.get('sexiness', 0)
        if gender == 'female' and sexiness >= 3:
            msg = f"你穿上了{name}。法珞莉丝如果在场，大概会吹一声口哨。"
        elif gender == 'female':
            msg = f"你穿上了{name}。镜中人看起来……不太像你记忆中的自己。"
        elif item['type'] == 'weapon' and item.get('desc', '').find('扇') >= 0:
            msg = f"你握住了{name}。纤细的扇骨贴合掌心的弧度——就像它本来就是为你而造的。"
        elif item['type'] == 'weapon':
            msg = f"你装备了{name}。"
        else:
            msg = f"你装备了{name}。"

        result = {"success": True, "message": msg}
        if old:
            self.character.add_item(old["id"], allow_owned_unique=True)
            result["unequipped"] = old["name"]
            result["message"] += f"（卸下了 {old['name']}）"

        return result

    def do_unequip(self, slot: str) -> dict:
        """Unequip an item."""
        if not self.character:
            return {"error": "没有角色"}

        if not self.character.has_equipped(slot):
            return {"error": f"{slot} 槽位没有装备"}

        item = self.character.unequip(slot)
        self.character.add_item(item["id"], allow_owned_unique=True)

        # ── 卸装风味消息 ──
        gender = item.get('gender', '')
        if gender == 'female':
            msg = f"你脱下了{item['name']}。身上一轻，心里却有些说不清的失落——也许是法珞莉丝在你脑子里留下的恶作剧。"
        else:
            msg = f"卸下了{item['name']}。"

        return {"success": True, "message": msg}
