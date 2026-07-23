"""Unified non-combat D20 check resolver.

Batch 5: migrates all scattered roll_d20()+attr_mod calls into one path.
"""
from __future__ import annotations
from typing import Optional


def resolve_check(
    rng,
    attr_mod: int,
    dc: int,
    *,
    extra_bonus: int = 0,
    advantage: bool = False,
    disadvantage: bool = False,
) -> dict:
    """Roll D20, apply modifiers, compare vs DC.

    Returns dict with rolls, chosen, total, outcome, natural.
    Same seed + same args = same result.
    """
    if advantage and not disadvantage:
        rolls = (rng.roll_d20(), rng.roll_d20())
        chosen = max(rolls)
    elif disadvantage and not advantage:
        rolls = (rng.roll_d20(), rng.roll_d20())
        chosen = min(rolls)
    else:
        rolls = (rng.roll_d20(),)
        chosen = rolls[0]

    total = chosen + attr_mod + extra_bonus
    natural = "nat20" if chosen == 20 else ("nat1" if chosen == 1 else None)
    outcome = "success" if total >= dc else "failure"

    return {
        "rolls": rolls,
        "chosen": chosen,
        "attr_mod": attr_mod,
        "extra_bonus": extra_bonus,
        "total": total,
        "dc": dc,
        "outcome": outcome,
        "natural": natural,
    }
