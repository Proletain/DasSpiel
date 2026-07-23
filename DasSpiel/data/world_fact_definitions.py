"""Declarative world fact definitions.

Spec: GameOC-MVP-Phase-NEW-1.md §6 (Batch 1 — WorldFactStore)

World facts are stable machine IDs. They never use display text as keys and
they never live as one-off booleans on GameState. The store is the single
authority for fact reads/writes; legacy fields like ``visited``,
``hidden_ending_unlocked``, ``boss_defeated`` are migrated to facts here and
read-only bridges are kept for one schema version so old code paths keep
working while Batch 2/3/4 wire up.

Naming conventions (§6.2):

    global.<aspect>                          # global.main_story_stage
    location.<loc_id>.<aspect>               # location.whispering_forest.ruin_key_found
    faction.<faction_id>.<aspect>            # faction.village_council.attitude
    npc.<npc_id>.<aspect>                    # npc.lily.joined
    player.knows.<topic_id>                  # player.knows.ancient_ruin_origin

Condition operators (§6.3): ``all`` / ``any`` / ``not`` / ``eq`` / ``neq``
/ ``gte`` / ``lte`` / ``contains``. Unknown operators or unknown fact IDs
MUST raise at load time — never silently return None.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional


# ---------------------------------------------------------------------------
# Definition dataclasses
# ---------------------------------------------------------------------------

VALID_VALUE_TYPES = ("bool", "int", "enum", "string", "id_set")
VALID_SCOPES = (
    "global",
    "region",
    "location",
    "faction",
    "npc",
    "player",
)


@dataclass(frozen=True)
class WorldFactDefinition:
    """Static definition of one world fact.

    ``id``           Stable machine ID, e.g. ``npc.lily.joined``.
    ``value_type``   One of VALID_VALUE_TYPES.
    ``default``      Deterministic default; loaded into every new store.
    ``scope``        Bucket used for organisational lookups.
    ``allowed_values`` For ``enum`` types: the exhaustive allowed set.
                       For ``int``: a ``(min, max)`` tuple. ``None`` = no
                       restriction beyond the type.
    ``persistent``   If False the fact is in-memory only (never saved).
    ``description``  Human-readable note for content authors and validators.
    """

    id: str
    value_type: str
    default: Any
    scope: str = "global"
    allowed_values: Optional[tuple] = None
    persistent: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        if self.value_type not in VALID_VALUE_TYPES:
            raise ValueError(
                f"WorldFactDefinition[{self.id}] unknown value_type "
                f"{self.value_type!r}; allowed: {VALID_VALUE_TYPES}"
            )
        if self.scope not in VALID_SCOPES:
            raise ValueError(
                f"WorldFactDefinition[{self.id}] unknown scope {self.scope!r}; "
                f"allowed: {VALID_SCOPES}"
            )
        # Validate default against type/allowed_values.
        self._validate_value(self.default, context="default")

    def _validate_value(self, value: Any, *, context: str) -> None:
        if self.value_type == "bool":
            if not isinstance(value, bool):
                raise TypeError(
                    f"WorldFactDefinition[{self.id}] {context}: expected bool, "
                    f"got {type(value).__name__}"
                )
        elif self.value_type == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(
                    f"WorldFactDefinition[{self.id}] {context}: expected int, "
                    f"got {type(value).__name__}"
                )
            if self.allowed_values is not None:
                lo, hi = self.allowed_values
                if not (lo <= value <= hi):
                    raise ValueError(
                        f"WorldFactDefinition[{self.id}] {context}: int {value} "
                        f"out of range [{lo}, {hi}]"
                    )
        elif self.value_type == "enum":
            if self.allowed_values is None:
                raise ValueError(
                    f"WorldFactDefinition[{self.id}] enum requires allowed_values"
                )
            if value not in self.allowed_values:
                raise ValueError(
                    f"WorldFactDefinition[{self.id}] {context}: {value!r} not in "
                    f"allowed_values {self.allowed_values}"
                )
        elif self.value_type == "string":
            if not isinstance(value, str):
                raise TypeError(
                    f"WorldFactDefinition[{self.id}] {context}: expected str, "
                    f"got {type(value).__name__}"
                )
        elif self.value_type == "id_set":
            if not isinstance(value, (list, tuple, set, frozenset)):
                raise TypeError(
                    f"WorldFactDefinition[{self.id}] {context}: id_set needs "
                    f"iterable, got {type(value).__name__}"
                )
            for v in value:
                if not isinstance(v, str):
                    raise TypeError(
                        f"WorldFactDefinition[{self.id}] {context}: id_set members "
                        f"must be str, got {type(v).__name__}"
                    )

    def coerce_set(self, value: Any) -> frozenset[str]:
        """Return a frozenset for id_set-typed facts."""
        if self.value_type != "id_set":
            raise TypeError(f"{self.id} is not id_set")
        return frozenset(value)


# ---------------------------------------------------------------------------
# Change record
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class WorldFactChange:
    """One applied change to one fact."""

    fact_id: str
    old_value: Any
    new_value: Any
    reason_event_id: str


# ---------------------------------------------------------------------------
# Registry of definitions
# ---------------------------------------------------------------------------

# Curated list of world facts for the Phase NEW-1 vertical slice.
# Migration notes (§6.2): legacy fields keep their old writers for one
# schema version. WorldFactStore provides read-through bridges for them.
WORLD_FACT_DEFINITIONS: tuple[WorldFactDefinition, ...] = (
    # ---- global story progression --------------------------------------
    WorldFactDefinition(
        id="global.main_story_stage",
        value_type="enum",
        default="intro",
        scope="global",
        allowed_values=(
            "intro",
            "rat_quest_done",
            "forest_key_found",
            "ruins_opened",
            "guardian_defeated",
            "faction_a_ending",
            "faction_b_ending",
            "solo_ending",
            "timeout_ending",
            "awakening_done",
            "purification_complete",
        ),
        description="Top-level main story progression marker.",
    ),
    WorldFactDefinition(
        id="global.world_tension",
        value_type="int",
        default=0,
        scope="global",
        allowed_values=(-100, 100),
        description="Aggregate tension between factions; affects NPCs and routes.",
    ),

    # ---- location-scoped ----------------------------------------------
    WorldFactDefinition(
        id="location.whispering_forest.ruin_key_found",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the player has found the ruin key in the forest.",
    ),
    WorldFactDefinition(
        id="location.whispering_forest.searched_once",
        value_type="bool",
        default=False,
        scope="location",
        description="Bridge for the legacy forest_searched flag.",
    ),
    WorldFactDefinition(
        id="location.whispering_forest_deep.elven_cache_found",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the elven cache in the deep forest has been looted.",
    ),
    WorldFactDefinition(
        id="location.hill_ruins.guardian_state",
        value_type="enum",
        default="dormant",
        scope="location",
        allowed_values=("dormant", "awakened", "defeated", "rival_claimed"),
        description="State of the ruin guardian; data drives boss/search outcomes.",
    ),
    WorldFactDefinition(
        id="location.hill_ruins.entrance_unlocked",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the ruin key has been used on the entrance.",
    ),
    WorldFactDefinition(
        id="location.hill_ruins.searched_once",
        value_type="bool",
        default=False,
        scope="location",
        description="Bridge for the legacy hill_ruins forest_searched flag.",
    ),
    WorldFactDefinition(
        id="location.battlefield_ruins.entrance_unlocked",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the player can enter the battlefield ruins.",
    ),
    WorldFactDefinition(
        id="location.flesh_cavern.entrance_unlocked",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the player can enter the flesh cavern.",
    ),
    WorldFactDefinition(
        id="location.hill_ruins.mural_read",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the player has read the mural in the hill ruins.",
    ),
    WorldFactDefinition(
        id="location.eastern_road.deserter_camp_searched",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the deserter camp on eastern road has been searched.",
    ),
    WorldFactDefinition(
        id="location.tear_plain.well_searched",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the dry well in tear plain has been searched.",
    ),
    WorldFactDefinition(
        id="location.mirror_lake.trial_completed",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the mirror lake reflection trial is completed.",
    ),
    WorldFactDefinition(
        id="location.battlefield_ruins.general_relic_taken",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the general's relic is taken from the battlefield.",
    ),
    WorldFactDefinition(
        id="location.flesh_cavern.core_searched",
        value_type="bool",
        default=False,
        scope="location",
        description="True once the flesh cavern core chamber has been searched.",
    ),

    # ---- faction ------------------------------------------------------
    WorldFactDefinition(
        id="faction.village_council.attitude",
        value_type="enum",
        default="neutral",
        scope="faction",
        allowed_values=("hostile", "wary", "neutral", "friendly", "allied"),
        description="Public attitude of the village council toward the player.",
    ),
    WorldFactDefinition(
        id="faction.ruin_researchers.attitude",
        value_type="enum",
        default="neutral",
        scope="faction",
        allowed_values=("hostile", "wary", "neutral", "friendly", "allied"),
        description="Attitude of the ruin-researcher faction toward the player.",
    ),
    WorldFactDefinition(
        id="faction.ruin_rivals.attitude",
        value_type="enum",
        default="neutral",
        scope="faction",
        allowed_values=("hostile", "wary", "neutral", "friendly", "allied"),
        description="Attitude of the rival ruin-expedition faction.",
    ),

    # ---- npc ----------------------------------------------------------
    WorldFactDefinition(
        id="npc.lily.joined",
        value_type="bool",
        default=False,
        scope="npc",
        description="Bridge for companion.joined; authoritative source lives here.",
    ),
    WorldFactDefinition(
        id="npc.lily.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(-100, 100),
        description="Bridge for companion.affection.",
    ),
    WorldFactDefinition(
        id="npc.lily.personal_secret_revealed",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once Lily has disclosed her personal secret to the player.",
    ),

    # ---- player knowledge ---------------------------------------------
    WorldFactDefinition(
        id="player.knows.ancient_ruin_origin",
        value_type="bool",
        default=False,
        scope="player",
        description="True once the player has confirmed the ruin's origin.",
    ),
    WorldFactDefinition(
        id="player.knows.rival_expedition_plan",
        value_type="bool",
        default=False,
        scope="player",
        description="True once the player has heard about the rival expedition.",
    ),
    WorldFactDefinition(
        id="player.chosen_faction",
        value_type="enum",
        default="none",
        scope="player",
        allowed_values=("none", "village_council", "garrison", "solo"),
        description="Which faction the player threw in with for the ruins climax.",
    ),
    WorldFactDefinition(
        id="player.reported_rumors",
        value_type="id_set",
        default=frozenset(),
        scope="player",
        description="Set of rumor IDs the player has personally claimed as true.",
    ),
    WorldFactDefinition(
        id="player.learned_garrison_info",
        value_type="bool",
        default=False,
        scope="player",
        description="Player has gathered information about the garrison at border town.",
    ),

    # ---- endings ------------------------------------------------------
    WorldFactDefinition(
        id="global.boss_defeated",
        value_type="bool",
        default=False,
        scope="global",
        description="Bridge for GameState.boss_defeated.",
    ),
    WorldFactDefinition(
        id="global.hidden_ending_unlocked",
        value_type="bool",
        default=False,
        scope="global",
        description="Bridge for GameState.hidden_ending_unlocked.",
    ),
    WorldFactDefinition(
        id="global.salvation_route",
        value_type="enum",
        default="none",
        scope="global",
        allowed_values=("none", "gerheim", "alvea", "elf"),
        description="Which branch the player chose after the starter valley climax.",
    ),
    WorldFactDefinition(
        id="global.boss_general_remnant_defeated",
        value_type="bool",
        default=False,
        scope="global",
        description="True once the General Remnant boss at battlefield ruins is defeated.",
    ),
    WorldFactDefinition(
        id="global.boss_flesh_cavern_defeated",
        value_type="bool",
        default=False,
        scope="global",
        description="True once the Flesh Core boss at flesh cavern is defeated.",
    ),
    WorldFactDefinition(
        id="global.chosen_ending",
        value_type="enum",
        default="none",
        scope="global",
        allowed_values=("none", "ember", "new_sprout", "new_god", "hidden"),
        description="Which ending the player earned (set at world tree finale).",
    ),

    # ---- time-driven world change (Batch 6 / Batch 10) ----------------
    WorldFactDefinition(
        id="global.ruins_access_window_closed",
        value_type="bool",
        default=False,
        scope="global",
        description="True once the rival expedition has beaten the player to the ruins.",
    ),

    # ---- faction reputation (Batch 7) ---------------------------------
    WorldFactDefinition(
        id="faction.village_council.reputation",
        value_type="int",
        default=0,
        scope="global",
        allowed_values=(-100, 100),
        description="Reputation with the Village Council faction.",
    ),
    WorldFactDefinition(
        id="faction.garrison.reputation",
        value_type="int",
        default=0,
        scope="global",
        allowed_values=(-100, 100),
        description="Reputation with the Garrison faction.",
    ),

    # ---- npc / half-demon (Batch 10) ----------------------------------
    WorldFactDefinition(
        id="npc.half_demon.resolved",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the half-demon side quest has been resolved either way.",
    ),
    WorldFactDefinition(
        id="npc.half_demon.helped",
        value_type="bool",
        default=False,
        scope="npc",
        description="True if the player chose to help the half-demon (vs expose/reject).",
    ),

    # ---- companions (Phase 3) -----------------------------------------
    WorldFactDefinition(
        id="companion.wolf_girl.rescued",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the wolf girl has been rescued from her initial encounter.",
    ),
    WorldFactDefinition(
        id="companion.wolf_girl.recruited",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once recruited into the party.",
    ),
    WorldFactDefinition(
        id="companion.wolf_girl.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(0, 100),
        description="Affection level (0-100).",
    ),
    WorldFactDefinition(
        id="companion.wolf_girl.personal_quest_1_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the bounty hunter personal quest.",
    ),
    WorldFactDefinition(
        id="companion.wolf_girl.personal_quest_2_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the wolf homeland personal quest.",
    ),

    WorldFactDefinition(
        id="companion.alvea_princess.rescued",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the princess has been rescued from slave hunters.",
    ),
    WorldFactDefinition(
        id="companion.alvea_princess.recruited",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once recruited into the party.",
    ),
    WorldFactDefinition(
        id="companion.alvea_princess.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(0, 100),
        description="Affection level (0-100).",
    ),
    WorldFactDefinition(
        id="companion.alvea_princess.personal_quest_1_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the royal relic personal quest.",
    ),
    WorldFactDefinition(
        id="companion.alvea_princess.personal_quest_2_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the alvean past personal quest.",
    ),

    WorldFactDefinition(
        id="companion.elf_remnant.found",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the elf remnant has been found in his hiding spot.",
    ),
    WorldFactDefinition(
        id="companion.elf_remnant.recruited",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once recruited into the party.",
    ),
    WorldFactDefinition(
        id="companion.elf_remnant.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(0, 100),
        description="Affection level (0-100).",
    ),
    WorldFactDefinition(
        id="companion.elf_remnant.personal_quest_1_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the homeland memorial personal quest.",
    ),
    WorldFactDefinition(
        id="companion.elf_remnant.personal_quest_2_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the revenge/forgive personal quest.",
    ),

    WorldFactDefinition(
        id="companion.gerheim_deserter.rescued",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the deserter has been rescued from pursuers.",
    ),
    WorldFactDefinition(
        id="companion.gerheim_deserter.recruited",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once recruited into the party.",
    ),
    WorldFactDefinition(
        id="companion.gerheim_deserter.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(0, 100),
        description="Affection level (0-100).",
    ),
    WorldFactDefinition(
        id="companion.gerheim_deserter.personal_quest_1_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the pursuer elimination personal quest.",
    ),
    WorldFactDefinition(
        id="companion.gerheim_deserter.personal_quest_2_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the face the past personal quest.",
    ),

    WorldFactDefinition(
        id="companion.cursed_villager.helped",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once the cursed villager has been helped with shelter.",
    ),
    WorldFactDefinition(
        id="companion.cursed_villager.recruited",
        value_type="bool",
        default=False,
        scope="npc",
        description="True once recruited into the party.",
    ),
    WorldFactDefinition(
        id="companion.cursed_villager.affection",
        value_type="int",
        default=0,
        scope="npc",
        allowed_values=(0, 100),
        description="Affection level (0-100).",
    ),
    WorldFactDefinition(
        id="companion.cursed_villager.personal_quest_1_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the return to village personal quest.",
    ),
    WorldFactDefinition(
        id="companion.cursed_villager.personal_quest_2_done",
        value_type="bool",
        default=False,
        scope="npc",
        description="True after completing the cure/stay personal quest.",
    ),

    # ---- corruption system (Phase 5) ----------------------------------
    WorldFactDefinition(
        id="player.corruption",
        value_type="int",
        default=0,
        scope="player",
        allowed_values=(0, 100),
        description="Player corruption level (0=low, 100=high).",
    ),
    WorldFactDefinition(
        id="ending.purified_realms",
        value_type="int",
        default=0,
        scope="global",
        allowed_values=(0, 2),
        description="Number of purified realms (0/1/2).",
    ),
    WorldFactDefinition(
        id="ending.world_tree_infused",
        value_type="bool",
        default=False,
        scope="global",
        description="True if purified magic was infused into the world tree.",
    ),
    WorldFactDefinition(
        id="ending.elf_fate",
        value_type="enum",
        default="unknown",
        scope="global",
        allowed_values=("unknown", "alive", "extinct"),
        description="Final fate of the elven race in this playthrough.",
    ),
    WorldFactDefinition(
        id="ending.all_dark_secrets",
        value_type="bool",
        default=False,
        scope="global",
        description="True if all 6 dark secrets across the map have been discovered.",
    ),

    # ---- dark secrets -------------------------------------------------
    WorldFactDefinition(
        id="discovery.border_town.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of border town discovered.",
    ),
    WorldFactDefinition(
        id="discovery.gerheim_capital.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of Gerheim capital discovered.",
    ),
    WorldFactDefinition(
        id="discovery.battlefield_ruins.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of battlefield ruins discovered.",
    ),
    WorldFactDefinition(
        id="discovery.alvea_remnant_village.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of Alvea remnant village discovered.",
    ),
    WorldFactDefinition(
        id="discovery.mirror_lake.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of mirror lake discovered.",
    ),
    WorldFactDefinition(
        id="discovery.flesh_cavern.dark_secret_found",
        value_type="bool",
        default=False,
        scope="location",
        description="Dark secret of flesh cavern discovered.",
    ),
)


def build_definition_index(
    definitions: Iterable[WorldFactDefinition] = WORLD_FACT_DEFINITIONS,
) -> dict[str, WorldFactDefinition]:
    """Return ``{fact_id: WorldFactDefinition}``; raises on duplicates."""
    index: dict[str, WorldFactDefinition] = {}
    for d in definitions:
        if d.id in index:
            raise ValueError(f"Duplicate WorldFactDefinition id: {d.id}")
        index[d.id] = d
    return index
