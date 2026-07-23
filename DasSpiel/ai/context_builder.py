"""Narration context builder — builds minimal AI request context."""
from __future__ import annotations
from dataclasses import dataclass, field
from ..engine.game_state import GameState, GameEvent
from ..engine.narrator import Narrator


@dataclass
class NarrationRequest:
    """Structured request for AI narration."""
    request_type: str = "scene"
    event_id: str = ""
    prompt_version: str = "phase4-v1"
    language: str = "zh-CN"
    content_mode: str = "off"
    location: dict = field(default_factory=dict)
    player_public: dict = field(default_factory=dict)
    town_fame: dict = field(default_factory=dict)
    event: dict = field(default_factory=dict)
    npc_dialogue: dict = field(default_factory=dict)
    companion: dict = field(default_factory=dict)
    recent_turns: list = field(default_factory=list)
    player_utterance: str = ""
    conversation_id: str = ""
    turn_id: str = ""
    rolling_summary: str = ""
    retrieved_memories: str = ""
    state_snapshot: str = ""
    debug_memory_ids: list[str] = field(default_factory=list)
    h_scene_data: str = ""  # H scene entries injected when content_mode == "explicit"


class NarrationContextBuilder:
    """Builds minimal context for AI narration from game state."""

    def __init__(self):
        pass

    def build_scene_context(self, state: GameState, event: GameEvent = None) -> NarrationRequest:
        """Build context for a scene/location event."""
        req = self._base_request(state)
        req.request_type = "scene"
        if event:
            req.event_id = event.id
            req.event = {"type": event.event_type, "facts": [event.description]}
        return req

    def build_combat_context(self, state: GameState, event: GameEvent) -> NarrationRequest:
        """Build context for a combat action event."""
        req = self._base_request(state, event_keywords=event.description if event else "")
        req.request_type = "combat"
        req.event_id = event.id if event else ""
        req.event = {"type": event.event_type if event else "", "facts": [event.description] if event else []}
        return req

    def build_npc_context(self, state: GameState, npc_name: str, npc_role: str,
                          event: GameEvent = None) -> NarrationRequest:
        """Build context for NPC dialogue."""
        req = self._base_request(state)
        req.request_type = "npc_dialogue"
        req.location["npc"] = {"name": npc_name, "role": npc_role}
        if event:
            req.event_id = event.id
            req.event = {"type": event.event_type, "facts": [event.description]}
        return req

    def build_npc_topic_context(self, state: GameState, npc: dict, topic: str,
                                 lewd_val: int, lewd_tier: str,
                                 canonical_facts: list[str] | None = None) -> NarrationRequest:
        """Build NPC context with full knowledge filtering."""
        allowed_topics = list(npc.get("allowed_topics", []))
        if topic not in allowed_topics:
            raise ValueError(f"topic_not_allowed:{topic}")
        req = self._base_request(state)
        req.request_type = "npc_dialogue"
        req.event_id = ""
        req.location["npc"] = {
            "name": npc.get("name", ""),
            "role": npc.get("role", ""),
            "personality": npc.get("personality_tags", []),
            "knowledge": npc.get("knowledge_tags", []),
        }
        relationship_tier = self._relationship_tier(state, npc)
        reaction_tag = self._reaction_tag(npc, lewd_val)
        known_facts = state.get_protagonist_facts(npc.get("knowledge_tags", []))
        req.npc_dialogue = {
            "npc_id": npc.get("id", ""),
            "selected_topic": topic,
            "personality_tags": list(npc.get("personality_tags", [])),
            "knowledge_tags": list(npc.get("knowledge_tags", [])),
            "allowed_topics": allowed_topics,
            "relationship_tier": relationship_tier,
            "town_lewdness_value": lewd_val,
            "town_lewdness_tier": lewd_tier,
            "reaction_tag": reaction_tag,
            "known_protagonist_facts": known_facts,
            "canonical_facts": list(canonical_facts or []),
        }
        req.event = {
            "type": "npc_talk",
            "topic": topic,
            "npc_id": npc.get("id", ""),
            "allowed_topics": allowed_topics,
            "lewdness_value": lewd_val,
            "lewdness_tier": lewd_tier,
            "facts": list(canonical_facts or []),
        }
        req.player_public["known_facts"] = known_facts
        return req

    @staticmethod
    def _relationship_tier(state: GameState, npc: dict) -> str:
        if npc.get("id") == "lily" and state.companion:
            affection = state.companion.affection
            if affection >= 70:
                return "intimate"
            if affection >= 50:
                return "trusted"
            if affection >= 30:
                return "familiar"
        reputation = getattr(state.character, "village_reputation", 0)
        if reputation >= 30:
            return "recognized"
        if reputation >= 10:
            return "acquainted"
        return "stranger"

    @staticmethod
    def _reaction_tag(npc: dict, lewd_val: int) -> str:
        tags = set(npc.get("personality_tags", []))
        if lewd_val < 30:
            return "neutral"
        if "businesslike" in tags or "discreet" in tags:
            return "commercial_interest"
        if "caring" in tags or "helpful" in tags:
            return "concerned"
        if "gruff" in tags:
            return "disapproving"
        if "gossip" in tags:
            return "curious"
        return "reserved"

    def build_brothel_context(self, state: GameState, event: GameEvent) -> NarrationRequest:
        """Build context for fade-to-black brothel narration."""
        req = self._base_request(state)
        req.request_type = "scene" if state.content_mode == "explicit" else "fade_to_black"
        req.event_id = event.id
        req.event = {"type": event.event_type, "facts": [event.description]}
        return req

    def build_companion_chat_context(self, state: GameState, player_utterance: str,
                                     affection_tier: str = "neutral",
                                     recent_turns: list | None = None,
                                     conversation_id: str = "", turn_id: str = "",
                                     summary=None, memory_store=None) -> NarrationRequest:
        """Build context for companion free-form chat."""
        req = self._base_request(state)
        req.request_type = "companion"
        req.player_utterance = player_utterance
        from .memory import assemble_companion_prompt
        assembled = assemble_companion_prompt(
            state, player_utterance, list(recent_turns or []),
            summary=summary, memory_store=memory_store,
        )
        req.recent_turns = list(recent_turns or [])[-16:]
        req.conversation_id = conversation_id
        req.turn_id = turn_id
        req.rolling_summary = assembled["summary"]
        req.retrieved_memories = assembled["memories"]
        req.state_snapshot = assembled["state_snapshot"]
        req.debug_memory_ids = assembled["debug_memory_ids"]

        companion = state.companion
        knowledge_tags = ["companion_confidant"] if companion and companion.joined else []
        known_facts = state.get_protagonist_facts(knowledge_tags)
        affection = companion.affection if companion else 0
        if affection >= 70:
            rel_tier = "intimate"
        elif affection >= 50:
            rel_tier = "trusted"
        elif affection >= 30:
            rel_tier = "familiar"
        else:
            rel_tier = "neutral"

        req.companion = {
            "name": "莉莉",
            "affection": affection,
            "affection_tier": rel_tier,
            "personality_tags": ["caring", "loyal", "shy"],
            "knowledge_tags": knowledge_tags,
        }
        req.event = {
            "type": "companion_chat",
            "utterance": player_utterance,
            "facts": known_facts,
        }
        req.player_public["known_facts"] = known_facts
        req.location["npc"] = {
            "name": "莉莉",
            "role": "companion",
            "personality": ["caring", "loyal", "shy"],
            "knowledge": knowledge_tags,
        }
        return req

    def _base_request(self, state: GameState, event_keywords: str = "") -> NarrationRequest:
        c = state.character
        loc = state.current_location
        req = NarrationRequest(
            content_mode=state.content_mode,
            location={
                "id": loc.id if loc else "",
                "name": loc.name if loc else "",
                "time_period": state.time.time_period(),
            },
        )
        if c:
            req.player_public = {
                "name": c.name, "race": c.race, "level": c.level,
                "hp_state": "受伤" if c.hp < c.max_hp * 0.5 else "健康",
                "energy_state": c.energy_status(),
            }
            # ── 装备文学描述：传入 AI 用于反差叙事 ──
            from ..data.game_data import ITEMS as _ITEMS
            equip_info = {}
            for slot_name in ("weapon", "armor", "offhand", "accessory"):
                item = c.equipment.get(slot_name) if c.equipment else None
                if item:
                    item_def = _ITEMS.get(item.get("id", ""))
                    if item_def:
                        equip_info[slot_name] = {
                            "name": item_def.get("name", ""),
                            "desc": item_def.get("desc", ""),
                        }
            if equip_info:
                req.player_public["equipment"] = equip_info
            town_id = loc.id if loc else ""
            lewd_val = state.get_town_lewdness(town_id) if hasattr(state, 'get_town_lewdness') else 0
            lewd_tier = GameState.lewdness_tier(lewd_val) if hasattr(GameState, 'lewdness_tier') else "清白无闻"
            req.town_fame = {"value": lewd_val, "tier": lewd_tier}

        # ── H scene data: injected when content_mode == "explicit" ──
        if state.content_mode == "explicit":
            from .h_scenes_data import get_matching_entries
            # Build keyword set from current context
            keywords = set()
            keywords.add(state.content_mode)
            keywords.add(loc.id if loc else "")
            if c:
                keywords.add(c.race if c.race else "")
            if event_keywords:
                for word in event_keywords.split():
                    if len(word) > 1:
                        keywords.add(word)
            entries = get_matching_entries(keywords)
            if entries:
                parts = []
                for e in entries:
                    if e.comment:
                        parts.append(f"=== {e.comment} ===")
                    parts.append(e.content)
                req.h_scene_data = "\n\n".join(parts)
        return req
