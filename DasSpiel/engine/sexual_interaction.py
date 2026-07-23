"""Unified Sexual Interaction — single settlement layer for brothel/street/combat sexual actions."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SexualInteractionRequest:
    """Request from any system that wants to resolve a sexual interaction."""
    interaction_id: str
    origin: str  # brothel / street / combat_seduction / combat_sexual
    actor_id: str
    target_ids: list[str] = field(default_factory=list)
    location_id: str = ""
    action_id: str = ""
    outcome: str = "completed"  # completed / resisted / interrupted / failed
    intensity_tier: int = 1
    duration_minutes: int = 0
    payment_copper: int = 0
    risk_profile: str = "low"


@dataclass
class SexualInteractionResult:
    """Result from the unified settlement layer."""
    interaction_id: str
    success: bool
    origin: str
    hp_delta: int = 0
    mp_delta: int = 0
    energy_delta: int = 0
    lewdness_delta: int = 0
    status_added: list[str] = field(default_factory=list)
    status_removed: list[str] = field(default_factory=list)
    payment_delta_copper: int = 0
    time_advanced_minutes: int = 0
    event_id: str = ""


# Succubus effect multipliers per outcome
SUCCUBUS_EFFECT_MULTIPLIERS = {
    "completed": 1.0,
    "interrupted": 0.0,
    "resisted": 0.0,
    "failed": 0.0,
}


def lewdness_delta_for_origin_outcome(origin: str, outcome: str, intensity: int = 1) -> int:
    """Calculate lewdness delta based on origin and outcome."""
    if outcome not in ("completed",):
        return 0

    base = {
        "brothel_drink": 1,      # brothel: drinking
        "brothel_service": 2,     # brothel: sexual
        "street_oral": 2,         # street: oral
        "street_full": 4,         # street: full service
        "combat_seduction": 1,    # combat seduction
        "combat_sexual": 2,       # combat sexual
    }
    return base.get(origin, 1) * intensity


def resolve_sexual_interaction(state, request: SexualInteractionRequest) -> SexualInteractionResult:
    """Unified sexual interaction settlement.
    
    Handles lewdness, succubus bloodline recovery, and resource changes
    that are common to all sexual interaction sources.
    
    Must be called AFTER the source system has completed its own
    pre-checks (hit, resist, pricing, etc.).
    """
    from .game_state import GameState

    c = state.character
    if not c:
        return SexualInteractionResult(
            interaction_id=request.interaction_id,
            success=False, origin=request.origin)

    # --- Idempotency check ---
    if request.interaction_id in state.submitted_interactions:
        return SexualInteractionResult(
            interaction_id=request.interaction_id,
            success=False, origin=request.origin,
            event_id="already_submitted")

    multiplier = SUCCUBUS_EFFECT_MULTIPLIERS.get(request.outcome, 0.0)
    town_id = request.location_id

    hp_delta = 0
    mp_delta = 0
    energy_delta = 0
    lewdness_delta = 0
    payment_delta = request.payment_copper

    # --- Lewdness change ---
    if multiplier > 0:
        lewdness_delta = lewdness_delta_for_origin_outcome(
            request.origin, request.outcome, request.intensity_tier)
        if lewdness_delta:
            state.change_town_lewdness(town_id, lewdness_delta)

    # --- Succubus bloodline recovery ---
    if multiplier > 0 and "succubus_blood_minor" in c.traits:
        hp_restore = max(2, int(c.max_hp * 0.10))
        energy_restore = max(8, int(c.max_energy * 0.20))

        hp_restore = int(hp_restore * multiplier)
        energy_restore = int(energy_restore * multiplier)

        hp_before = c.hp
        energy_before = c.energy

        c.hp = min(c.max_hp, c.hp + hp_restore)
        c.energy = min(c.max_energy, c.energy + energy_restore)

        hp_delta = c.hp - hp_before
        energy_delta = c.energy - energy_before

    # --- Payment ---
    if payment_delta > 0:
        c.money_copper += payment_delta

    # --- Record ---
    state.submitted_interactions.add(request.interaction_id)

    # Build event description
    parts = []
    if hp_delta > 0:
        parts.append(f"HP +{hp_delta}")
    if energy_delta > 0:
        parts.append(f"精力 +{energy_delta}")
    if lewdness_delta:
        tier = GameState.lewdness_tier(state.get_town_lewdness(town_id))
        parts.append(f"淫乱度 +{lewdness_delta}（{tier}）")

    desc = "、".join(parts) if parts else "互动完成"
    event = state.add_event("sexual_interaction", desc, {
        "origin": request.origin,
        "outcome": request.outcome,
        "hp_delta": hp_delta,
        "energy_delta": energy_delta,
        "lewdness_delta": lewdness_delta,
        "town_id": town_id,
    })

    return SexualInteractionResult(
        interaction_id=request.interaction_id,
        success=True, origin=request.origin,
        hp_delta=hp_delta, mp_delta=mp_delta,
        energy_delta=energy_delta,
        lewdness_delta=lewdness_delta,
        payment_delta_copper=payment_delta,
        time_advanced_minutes=request.duration_minutes,
        event_id=event.id if event else "",
    )
