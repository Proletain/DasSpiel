"""Load versioned AI prompts from the hidden ``.prompts`` directory."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping


PROMPT_VERSION = "phase5-v2"
_PROMPTS_DIR = Path(__file__).resolve().parent / ".prompts"

# Only these files may be loaded. Request data can never select a filesystem path.
PROMPT_FILES: dict[str, str] = {
    "system_v1": "system_v1.md",
    "scene_v1": "scene_v1.md",
    "scene_user_v1": "scene_user_v1.md",
    "combat_v1": "combat_v1.md",
    "combat_user_v1": "combat_user_v1.md",
    "npc_dialogue_v1": "npc_dialogue_v1.md",
    "npc_dialogue_user_v1": "npc_dialogue_user_v1.md",
    "companion_v1": "companion_v1.md",
    "companion_user_v1": "companion_user_v1.md",
    "fade_to_black_v1": "fade_to_black_v1.md",
    "fade_to_black_user_v1": "fade_to_black_user_v1.md",
}

REQUEST_PROMPTS: dict[str, tuple[str, str]] = {
    "scene": ("scene_v1", "scene_user_v1"),
    "combat": ("combat_v1", "combat_user_v1"),
    "npc_dialogue": ("npc_dialogue_v1", "npc_dialogue_user_v1"),
    "companion": ("companion_v1", "companion_user_v1"),
    "fade_to_black": ("fade_to_black_v1", "fade_to_black_user_v1"),
}

_PLACEHOLDER = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
PROMPTS: dict[str, str] = {}


def _load_prompts() -> dict[str, str]:
    """Load the allow-listed Markdown prompt files as UTF-8."""
    prompts: dict[str, str] = {}
    for key, filename in PROMPT_FILES.items():
        path = _PROMPTS_DIR / filename
        if path.is_file():
            prompts[key] = path.read_text(encoding="utf-8").strip()
    return prompts


def reload() -> None:
    """Hot-reload prompts without invalidating imported ``PROMPTS`` references."""
    PROMPTS.clear()
    PROMPTS.update(_load_prompts())


def get_system_prompt(request_type: str) -> str:
    """Return the common rules plus the allow-listed task prompt."""
    task_key = REQUEST_PROMPTS.get(request_type, REQUEST_PROMPTS["scene"])[0]
    parts = [PROMPTS.get("system_v1", ""), PROMPTS.get(task_key, "")]
    return "\n\n".join(part for part in parts if part)


def _stringify(value: Any) -> str:
    if value is None:
        return "无"
    if isinstance(value, (list, tuple, set)):
        return "；".join(str(item) for item in value) or "无"
    return str(value) if str(value) else "无"


def render_prompt(prompt_key: str, variables: Mapping[str, Any]) -> str:
    """Render one allow-listed prompt. Missing values become ``无``."""
    template = PROMPTS.get(prompt_key, "")
    normalized = {str(key).upper(): _stringify(value)
                  for key, value in variables.items()}
    return _PLACEHOLDER.sub(
        lambda match: normalized.get(match.group(1), "无"), template
    )


def request_variables(request: Any) -> dict[str, Any]:
    """Extract the minimum fields supported by user prompt templates."""
    location = request.location or {}
    player = request.player_public or {}
    fame = request.town_fame or {}
    event = request.event or {}
    dialogue = getattr(request, "npc_dialogue", {}) or {}
    npc = location.get("npc", {}) or {}
    companion = getattr(request, "companion", {}) or {}
    recent_turns = getattr(request, "recent_turns", []) or []
    recent_formatted = []
    # Keep last 8 turns (16 entries: player+companion pairs)
    window = recent_turns[-(8 * 2):] if len(recent_turns) > 16 else recent_turns
    for turn in window:
        role = turn.get("role", "")
        text = turn.get("text", "")
        recent_formatted.append(f"{role}: {text}")
    player_utterance = getattr(request, "player_utterance", "") or ""
    return {
        "LOCATION_NAME": location.get("name", "无"),
        "TIME_PERIOD": location.get("time_period", "无"),
        "PLAYER_NAME": player.get("name", "无"),
        "PLAYER_LEVEL": player.get("level", "无"),
        "HP_STATE": player.get("hp_state", "无"),
        "ENERGY_STATE": player.get("energy_state", "无"),
        "TOWN_FAME_VALUE": fame.get("value", 0),
        "TOWN_FAME_TIER": fame.get("tier", "默默无闻"),
        "NPC_NAME": npc.get("name", "无"),
        "NPC_ROLE": npc.get("role", "无"),
        "NPC_ID": dialogue.get("npc_id", "无"),
        "SELECTED_TOPIC": dialogue.get("selected_topic", "无"),
        "NPC_PERSONALITY_TAGS": dialogue.get("personality_tags", []),
        "NPC_KNOWLEDGE_TAGS": dialogue.get("knowledge_tags", []),
        "ALLOWED_TOPICS": dialogue.get("allowed_topics", []),
        "RELATIONSHIP_TIER": dialogue.get("relationship_tier", "stranger"),
        "TOWN_LEWDNESS_VALUE": dialogue.get("town_lewdness_value", fame.get("value", 0)),
        "TOWN_LEWDNESS_TIER": dialogue.get("town_lewdness_tier", fame.get("tier", "清白无闻")),
        "NPC_REACTION_TAG": dialogue.get("reaction_tag", "neutral"),
        "KNOWN_PROTAGONIST_FACTS": dialogue.get(
            "known_protagonist_facts", player.get("known_facts", [])),
        "CANONICAL_FACTS": dialogue.get("canonical_facts", event.get("facts", [])),
        "COMPANION_AFFECTION_TIER": companion.get("affection_tier", "无"),
        "RECENT_TURNS": recent_formatted,
        "PLAYER_UTTERANCE": player_utterance,
        "CONVERSATION_ID": getattr(request, "conversation_id", "") or "无",
        "TURN_ID": getattr(request, "turn_id", "") or "无",
        "ROLLING_SUMMARY": getattr(request, "rolling_summary", "") or "无",
        "RETRIEVED_MEMORIES": getattr(request, "retrieved_memories", "") or "无",
        "STATE_SNAPSHOT": getattr(request, "state_snapshot", "") or "无",
        "CONTENT_MODE": request.content_mode,
        "EVENT_TYPE": event.get("type", "无"),
        "EVENT_FACTS": event.get("facts", []),
        "H_SCENE_DATA": getattr(request, "h_scene_data", "") or "无",
    }


def render_user_prompt(request: Any) -> str:
    """Render the matching user prompt for a structured narration request."""
    user_key = REQUEST_PROMPTS.get(
        request.request_type, REQUEST_PROMPTS["scene"]
    )[1]
    return render_prompt(user_key, request_variables(request))


reload()
DEFAULT_SYSTEM_PROMPT = get_system_prompt("scene")
