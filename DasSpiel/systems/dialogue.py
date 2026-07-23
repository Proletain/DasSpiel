"""Dialogue system — target selection, NPC sessions, companion chat."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from ..engine.game_state import GameState
from ..data.npcs import NPCS


@dataclass(frozen=True)
class DialogueTarget:
    """A visible dialogue target for object selection."""
    target_id: str
    display_name: str
    role_label: str
    target_type: str       # "npc" | "companion"
    location_id: str


def collect_visible_dialogue_targets(state: GameState) -> list[DialogueTarget]:
    """Return visible dialogue targets at the current location.

    Rules:
      - NPC must be at the current location (location_id == current_location.id).
      - "any" location_id is NOT used to bypass companion.joined check.
      - Lily only included when companion.joined == True, as type "companion".
      - Content-mode-sensitive NPCs hidden when content_mode == "off".
      - No duplicate: (target_type, target_id) must be unique.
    """
    current_loc_id = state.current_location.id
    targets: list[DialogueTarget] = []
    seen: set[tuple[str, str]] = set()

    for npc_id, npc in NPCS.items():
        # Lily is handled separately as companion
        if npc_id == "lily":
            continue
        # Location check
        if npc.get("location_id") != current_loc_id:
            continue
        # Content mode filter — sensitive NPCs
        if state.content_mode == "off" and _is_sensitive_npc(npc):
            continue
        key = ("npc", npc_id)
        if key in seen:
            continue
        seen.add(key)
        targets.append(DialogueTarget(
            target_id=npc_id,
            display_name=npc["name"],
            role_label=npc.get("role", ""),
            target_type="npc",
            location_id=npc.get("location_id", ""),
        ))

    # Companion — all joined companions
    if state.companion and state.companion.joined:
        key = ("companion", "lily")
        if key not in seen:
            targets.append(DialogueTarget(
                target_id="lily",
                display_name="莉莉",
                role_label="companion",
                target_type="companion",
                location_id="any",
            ))

    # Multi-companion roster
    from ..data.companion_definitions import COMPANION_DEFINITIONS
    for cid in COMPANION_DEFINITIONS:
        if cid == "lily":
            continue
        key = ("companion", cid)
        if key in seen:
            continue
        if not state.has_companion(cid):
            continue
        defn = COMPANION_DEFINITIONS[cid]
        targets.append(DialogueTarget(
            target_id=cid,
            display_name=defn.name,
            role_label="companion",
            target_type="companion",
            location_id="any",
        ))

    return targets


def _is_sensitive_npc(npc: dict) -> bool:
    """Check if an NPC is sensitive (should be filtered by content mode)."""
    sens_roles = {"brothel_staff"}
    sens_tags = {"works_in_adult_industry"}
    if npc.get("role") in sens_roles:
        return True
    if sens_tags & set(npc.get("personality_tags", [])):
        return True
    if sens_tags & set(npc.get("knowledge_tags", [])):
        return True
    return False


def is_dialogue_target_visible(state: GameState, target_id: str) -> bool:
    """Check if a specific target is still visible (re-validate before session)."""
    targets = collect_visible_dialogue_targets(state)
    for t in targets:
        if t.target_id == target_id:
            return True
    return False


def parse_index_choice(raw: str, count: int) -> tuple[Optional[int], bool]:
    """Parse a numeric index choice. Returns (index_or_None, is_quit).
    - valid number in [1, count] → (index, False)
    - Q/q → (None, True)
    - anything else → (None, False)
    """
    s = raw.strip().lower()
    if s in ("q", "quit", "退出"):
        return (None, True)
    if not s:
        return (None, False)
    try:
        idx = int(s) - 1
        if 0 <= idx < count:
            return (idx, False)
    except ValueError:
        pass
    return (None, False)


def get_visible_topics(state: GameState, npc: dict) -> list[str]:
    """Return currently visible topics for an NPC, applying state-dependent filters."""
    allowed = list(npc.get("allowed_topics", []))
    visible: list[str] = []
    for topic in allowed:
        if _is_topic_visible(state, npc, topic):
            visible.append(topic)
    return visible


def _is_topic_visible(state: GameState, npc: dict, topic: str) -> bool:
    """Check topic visibility based on game state."""
    # Content mode filter
    if topic == "service_info" and state.content_mode == "off":
        return False
    # companion_talk topic is visible for any companion (not just Lily)
    if topic == "companion_talk" and npc.get("target_type") != "companion":
        return False
    return True


def is_dialogue_exit(text: str) -> bool:
    """Check if the input is a dialogue exit command."""
    s = text.strip().lower()
    return s in ("q", "quit", "退出")
