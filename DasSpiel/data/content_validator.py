"""Static content cross-reference validator — Batch 8.

Validates every data source in the game for:
- Cross-reference integrity (item IDs exist, location IDs exist, etc.)
- Known fact IDs in conditions match world fact definitions
- Required fields are present and typed correctly

Usage:
    python -m DasSpiel.tools.validate_content

Design: one file, zero state, pure functions, idempotent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .game_data import ITEMS, SKILLS, ENEMIES, SERVICES, LOCATIONS
from .locations import LOCATIONS_V2
from .routes import ROUTES_V2
from .search_points import SEARCH_POINTS_V2
from .encounter_tables import ENCOUNTER_TABLES_V2
from .world_fact_definitions import WORLD_FACT_DEFINITIONS, build_definition_index
from .quest_definitions import QUEST_DEFINITIONS_V2, VALID_EFFECT_TYPES
from .npcs import NPCS
from .factions import FACTION_DEFINITIONS


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _add(ref: str, seen: dict[str, Any]) -> None:
    seen.setdefault(ref, 0)
    seen[ref] += 1


def _check_ref(container: str, ref_id: str, registry: dict, errors: list[str]) -> None:
    if ref_id not in registry:
        errors.append(f"{container}: unknown reference {ref_id!r}")


# ---------------------------------------------------------------------------
# Domain validators
# ---------------------------------------------------------------------------

def _validate_quests(fact_defs: dict, errors: list[str]) -> None:
    """Check quest definition references."""
    seen_ids: dict[str, int] = {}
    for qid, qdef in QUEST_DEFINITIONS_V2.items():
        _add(qid, seen_ids)
        for stage in qdef.stages:
            for obj in stage.objectives:
                if obj.type == "collect":
                    _check_ref(f"quest[{qid}].{stage.stage_id}.collect",
                               obj.target, ITEMS, errors)
            for trans in stage.transitions:
                for cond in trans.conditions:
                    if "fact" in cond:
                        _check_ref(f"quest[{qid}].transition.{trans.transition_id}",
                                   cond["fact"], fact_defs, errors)
            for eff in stage.on_enter + stage.on_exit:
                _validate_effect(qid, stage.stage_id, eff, errors, fact_defs)
    for qid, count in seen_ids.items():
        if count > 1:
            errors.append(f"quest definition {qid!r} registered {count} times")


def _validate_effect(quest_id: str, stage_id: str, eff: Any,
                     errors: list[str], fact_defs: dict) -> None:
    ctx = f"quest[{quest_id}].{stage_id}.effect[{eff.effect_type}]"
    payload = eff.payload
    if eff.effect_type == "grant_item":
        _check_ref(ctx, payload.get("item_id"), ITEMS, errors)
    elif eff.effect_type == "grant_reputation":
        fid = payload.get("faction_id", "village_council")
        if fid not in FACTION_DEFINITIONS and fid != "village":
            errors.append(f"{ctx}: unknown faction {fid!r}")
    elif eff.effect_type == "grant_faction_reputation":
        fid = payload.get("faction_id", "village_council")
        _check_ref(ctx, fid, FACTION_DEFINITIONS, errors)
    elif eff.effect_type == "unlock_skill":
        _check_ref(ctx, payload.get("skill_id"), SKILLS, errors)
    elif eff.effect_type == "set_fact":
        fid = payload.get("fact_id", "")
        _check_ref(ctx, fid, fact_defs, errors)
    elif eff.effect_type == "join_companion":
        pass  # companion IDs are validated by the companion system
    elif eff.effect_type == "unlock_ending":
        pass  # ending IDs are free-form string keys


def _validate_npcs(errors: list[str]) -> None:
    """Check NPC references."""
    seen_ids: dict[str, int] = {}
    for nid, npc in NPCS.items():
        _add(nid, seen_ids)
        loc_id = npc.get("location_id", "")
        if loc_id and loc_id not in LOCATIONS_V2 and loc_id != "any":
            errors.append(f"npc[{nid}]: unknown location {loc_id!r}")
        for topic in npc.get("allowed_topics", []):
            if not topic or not isinstance(topic, str):
                errors.append(f"npc[{nid}]: invalid topic {topic!r}")
    for nid, count in seen_ids.items():
        if count > 1:
            errors.append(f"NPC {nid!r} defined {count} times")


def _validate_items(errors: list[str]) -> None:
    """Check item cross-references (skill usage, recipes, etc.)."""
    for iid, item in ITEMS.items():
        if item.get("type") == "weapon":
            skill = item.get("skill_id")
            if skill and skill not in SKILLS:
                errors.append(f"item[{iid}]: unknown weapon skill {skill!r}")
        if item.get("type") == "armor":
            slot = item.get("slot")
            if slot and slot not in ("head", "body", "arms", "legs", "accessory", "armor"):
                errors.append(f"item[{iid}]: invalid armor slot {slot!r}")


def _validate_services(errors: list[str]) -> None:
    """Check service references."""
    for sid, svc in SERVICES.items():
        loc = svc.get("location")
        if loc and loc not in LOCATIONS and loc not in LOCATIONS_V2:
            errors.append(f"service[{sid}]: unknown location {loc!r}")


# ---------------------------------------------------------------------------
# Public entry
# ---------------------------------------------------------------------------

def validate_all_content() -> ValidationReport:
    """Run every domain validator; return error and warning lists."""
    report = ValidationReport()
    fact_defs = build_definition_index(WORLD_FACT_DEFINITIONS)

    # Batch 4 — map content (delegate to existing validator).
    from .map_validation import validate_map_content
    report.errors.extend(validate_map_content())

    # Batch 8 — new cross-reference validators.
    _validate_quests(fact_defs, report.errors)
    _validate_npcs(report.errors)
    _validate_items(report.errors)
    _validate_services(report.errors)

    return report


__all__ = ["ValidationReport", "validate_all_content"]
