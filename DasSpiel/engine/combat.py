"""Turn-based combat engine."""
from __future__ import annotations
from typing import Optional, Callable
from dataclasses import dataclass, field
from .character import Character
from .random import GameRandom
from .status import StatusManager
from .skills import SkillManager, resolve_damage_formula, resolve_hit_bonus
from ..data.game_data import SKILLS, ITEMS, ENEMIES


@dataclass
class CombatEvent:
    """A single event during combat."""
    event_type: str  # "attack", "skill", "item", "status", "damage", "defeat", "victory", "flee"
    actor: str  # "player" or enemy name
    target: str
    description: str
    damage: int = 0
    hp_change: int = 0
    mp_change: int = 0
    status_applied: str = ""
    critical: bool = False
    fatal: bool = False


# ── 武器攻击风格模板 ──
# 当玩家装备特定武器时，普通攻击的描述替换为对应风格的文学文本。
# {a}=攻击者名, {t}=目标名, {d}=伤害值, {c}="暴击！"或空
_WEAPON_ATTACK_STYLES: dict[str, list[str]] = {
    "moon_shadow_fan": [
        "{a} 腕间一转，月影扇如月光般展开——银芒掠过，{t} 的胸口多了一道细长的血痕。直到血滴落地，{t} 才意识到自己已经被击中了。{c}",
        "{a} 合拢扇面，欺身而进。扇骨尖端抵在 {t} 喉前，轻轻一推——血珠沿着扇骨滑落，像露水沿着花瓣。{c}",
    ],
    "butterfly_blades": [
        "{a} 指尖轻转，两道银光在空气中画出交错的弧线。{t} 后退了一步——然后发现自己的手臂上多了两条平行的切口。很美——就像毒蘑菇的菌盖一样美。{c}",
        "银光一闪。再一闪。{t} 甚至没看清那是什么——只觉得身上多了几道凉意，然后温热的东西顺着皮肤往下流。{c}",
    ],
    "rapier": [
        "剑尖在 {t} 眼前停住了——不，没有停住。它穿过去了。{a} 的手腕甚至没有颤动一下，仿佛那柄细剑是她手指的延伸。{c}",
        "{a} 踏步前刺，剑尖如针。{t} 试图格挡——但细剑已经绕过防线，在肋间留下一个精准的小孔。从那里漏出的不只是血，还有 {t} 的战意。{c}",
    ],
    "chain_blade": [
        "链刃在 {a} 手中如活物般扭动——没有人能预测它的轨迹。{t} 试图后退，但柔软的链节已经像蛇一样缠上了武器。一扯——武器脱手。再一甩——刃尖划过 {t} 的咽喉。{c}",
        "{a} 将链刃轻轻一抖，金属链节发出清脆的声响。然后它飞了出去——不是直飞，而是画着诡异的弧线，从 {t} 绝对想不到的角度咬入。{c}",
    ],
    "silk_ribbon": [
        "{a} 抬手拂过发间——你以为她在整理头发。直到那段绸缎从你颈侧收回时带着血色，你才明白那不是装饰。{c}",
        "柔软的缎带在 {a} 手中绷直——灌注魔力后，它比钢刃更锋利。轻轻一挥，{t} 的甲胄上出现了一道切口，平整得像用尺子量过。{c}",
    ],
}
_DEFAULT_ATTACK_TEMPLATES = [
    "{a} 对 {t} 造成了 {d} 点伤害{c}",
    "{a} 的攻击狠狠地击中了 {t}！{c}",
]


def _pick_attack_desc(weapon_id: str | None, attacker: str, target: str,
                       damage: int, crit_text: str) -> str:
    """Return a stylized attack description for the given weapon, or default."""
    templates = _WEAPON_ATTACK_STYLES.get(weapon_id)
    if not templates:
        # No stylized templates — fall back to generic
        idx = 0 if damage < 8 else 1
        return _DEFAULT_ATTACK_TEMPLATES[idx].format(
            a=attacker, t=target, d=damage, c=crit_text)
    # Cycle through templates based on damage to add variety
    idx = damage % len(templates)
    return templates[idx].format(
        a=attacker, t=target, d=damage, c=crit_text)


@dataclass
class CombatResult:
    """Result of a combat encounter."""
    victory: bool
    escaped: bool
    player_alive: bool
    exp_gained: int
    money_gained: int
    items_gained: list  # list of (item_id, qty)
    events: list = field(default_factory=list)
    boss_defeated: str = ""


class CombatEntity:
    """Represents a combat participant."""

    def __init__(self, name: str, hp: int, max_hp: int, mp: int, max_mp: int, ac: int,
                 hit_bonus: int, damage_formula: str, is_player: bool = False,
                 category: str = "humanoid", level: int = 1):
        self.name = name
        self.hp = hp
        self.max_hp = max_hp
        self.mp = mp
        self.max_mp = max_mp
        self.ac = ac
        self.hit_bonus = hit_bonus
        self.damage_formula = damage_formula
        self.is_player = is_player
        self.category = category
        self.level = level
        self.status = StatusManager()
        self.is_undead = (category == "undead")
        self.is_boss = False
        # For player: reference to Character
        self.character: Optional[Character] = None
        self.skills: Optional[SkillManager] = None

        # Track boss charm state
        self.boss_was_charmed = False

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def effective_ac(self) -> int:
        base = self.ac + self.status.enraged_ac_penalty()
        # Player AC bonus from equipment
        if self.is_player and self.character:
            for slot in ["armor", "offhand"]:
                item = self.character.equipment.get(slot)
                if item:
                    base += item.get("ac", 0)
        return base

    def take_damage(self, raw_damage: int, damage_type: str = "physical") -> int:
        """Apply damage. Returns actual HP lost."""
        if damage_type == "holy" and self.is_player:
            raw_damage = int(raw_damage * self.character.holy_damage_mod)

        if self.status.is_defending():
            raw_damage = raw_damage // 2

        actual = min(raw_damage, self.hp)
        self.hp -= actual
        return actual

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "mp": self.mp,
            "max_mp": self.max_mp,
            "status": self.status.to_dict(),
            "boss_was_charmed": self.boss_was_charmed,
        }

    @staticmethod
    def from_enemy(enemy_id: str) -> "CombatEntity":
        e = ENEMIES[enemy_id]
        ce = CombatEntity(
            name=e["name"], hp=e["hp"], max_hp=e["hp"],
            mp=0, max_mp=0, ac=e["ac"],
            hit_bonus=e["hit_bonus"],
            damage_formula=e["damage_formula"],
            is_player=False, category=e.get("category", "beast"),
            level=e.get("level", 1),
        )
        ce.is_undead = e.get("undead", False)
        ce.is_boss = e.get("is_boss", False)
        ce.libido = e.get("libido", 0)
        ce.enemy_id = enemy_id
        ce.exp = e["exp"]
        ce.money = e["money_copper"]
        ce.drops = e.get("drops", [])
        return ce

    @staticmethod
    def from_player(character: Character, skills: SkillManager) -> "CombatEntity":
        ce = CombatEntity(
            name=character.name, hp=character.hp, max_hp=character.max_hp,
            mp=character.mp, max_mp=character.max_mp,
            ac=10 + character.attrs.DEX_mod,
            hit_bonus=0,
            damage_formula="1d6+STR_mod+weapon_damage",
            is_player=True,
            category="humanoid",
            level=character.level,
        )
        ce.character = character
        ce.skills = skills
        return ce

    @staticmethod
    def from_companion(companion) -> "CombatEntity":
        """Create a combat entity for Lily."""
        ce = CombatEntity(
            name=companion.name, hp=20, max_hp=20,
            mp=15, max_mp=15, ac=12,
            hit_bonus=1,
            damage_formula="1d4+1",
            is_player=False,
            category="humanoid",
            level=1,
        )
        ce.is_companion = True
        ce.companion = companion
        ce.companion_data = companion
        ce.heal_bonus = companion.heal_bonus
        return ce


class CombatEngine:
    """Deterministic turn-based combat."""

    def __init__(self, rng: GameRandom):
        self.rng = rng
        self.player: Optional[CombatEntity] = None
        self.enemies: list[CombatEntity] = []
        self.turn_order: list[CombatEntity] = []
        self.current_idx: int = 0
        self.events: list[CombatEvent] = []
        self.round: int = 0
        self.player_fled: bool = False
        self.combat_over: bool = False
        self.boss_defeated: str = ""

        self._player_defeated_by: str = ""
        self._player_defeated_at_round: int = 0
        self._combat_finished: bool = False
        self._player_defeated_emitted: bool = False
        # Track the player's character reference
        self.character: Optional[Character] = None
        self.skills: Optional[SkillManager] = None
        self.player_ap: int = 0  # Per-round action points

    def init_combat(self, character: Character, skills: SkillManager,
                    enemy_ids: list[str], companion=None):
        """Set up a new combat encounter."""
        self.character = character
        self.skills = skills
        self._charm_success = False
        self.player = CombatEntity.from_player(character, skills)
        self.enemies = [CombatEntity.from_enemy(eid) for eid in enemy_ids]
        # Add companion if joined
        self.companion_entity = None
        if companion and companion.joined:
            self.companion_entity = CombatEntity.from_companion(companion)
        self.events = []
        self.round = 0
        self.player_fled = False
        self.combat_over = False
        self.boss_defeated = ""
        self._combat_finished = False
        self._player_defeated_emitted = False

        # Roll initiative
        self._roll_initiative()

        self.events.append(CombatEvent(
            event_type="combat_start",
            actor="system",
            target="all",
            description=f"战斗开始！{', '.join(e.name for e in self.enemies)} 出现了！",
        ))

    def _roll_initiative(self):
        participants = [self.player] + self.enemies
        if self.companion_entity:
            participants.append(self.companion_entity)
        rolls = [(self.rng.roll_d20() + (entity.character.attrs.DEX_mod if entity.is_player else 0), entity)
                  for entity in participants]
        rolls.sort(key=lambda x: x[0], reverse=True)
        self.turn_order = [e for _, e in rolls]
        self.current_idx = 0
        # Reset AP for new combat
        self._calc_player_ap()

    def _calc_player_ap(self):
        """Calculate per-round action points from DEX."""
        if self.character:
            self.player_ap = max(1, 1 + self.character.attrs.DEX_mod)
        else:
            self.player_ap = 1

    @property
    def current_actor(self) -> Optional[CombatEntity]:
        if self.current_idx < len(self.turn_order):
            return self.turn_order[self.current_idx]
        return None

    @property
    def all_enemies_alive(self) -> list[CombatEntity]:
        return [e for e in self.enemies if e.alive]

    def is_enemy_turn(self) -> bool:
        actor = self.current_actor
        return actor is not None and not actor.is_player

    def is_player_turn(self) -> bool:
        actor = self.current_actor
        return actor is not None and actor.is_player

    def _next_turn(self):
        """Advance to next actor, wrapping rounds."""
        # Tick cooldowns at end of player's full turn
        if self.current_actor and self.current_actor.is_player:
            self.skills.tick_cooldowns()

        self.current_idx += 1
        if self.current_idx >= len(self.turn_order):
            self.current_idx = 0
            self.round += 1
            # Recalculate player AP for new round
            self._calc_player_ap()
            # Remove defeated enemies from turn order
            self.turn_order = [e for e in self.turn_order if e.alive]

    def _resolve_attack(self, attacker: CombatEntity, defender: CombatEntity,
                        hit_bonus: int, damage_formula: str,
                        damage_type: str = "physical",
                        is_skill: bool = False) -> CombatEvent:
        """Resolve an attack roll and damage."""
        attack_roll = self.rng.roll_d20()
        natural = attack_roll

        # Disadvantage?
        if attacker.status.attack_has_disadvantage():
            attack_roll = min(attack_roll, self.rng.roll_d20())

        # Blessed
        if attacker.status.has("blessed"):
            hit_bonus += 2

        total_hit = attack_roll + hit_bonus
        is_crit = (natural == 20)
        is_nat1 = (natural == 1)

        if is_nat1:
            return CombatEvent(event_type="attack" if not is_skill else "skill",
                actor=attacker.name, target=defender.name,
                description=f"{attacker.name} 的攻击完全落空了！", damage=0, critical=False)

        if is_crit or total_hit >= defender.effective_ac:
            # Roll damage with actual RNG
            raw_dmg = self._roll_formula(damage_formula, attacker)

            if is_crit:
                # Only double dice, not fixed modifiers
                dice_only = self._roll_dice_only(damage_formula)
                fixed = raw_dmg - dice_only
                raw_dmg = dice_only * 2 + fixed

            # Fatigue damage penalty (player only)
            if attacker.is_player and attacker.character:
                raw_dmg += attacker.character.fatigue_damage_penalty()
            raw_dmg = max(0, raw_dmg)

            # Enraged bonus
            if attacker.status.has("enraged"):
                raw_dmg += 2

            actual = defender.take_damage(raw_dmg, damage_type)

            # ── 武器风格化攻击描述 ──
            crit_text = "（暴击！）" if is_crit else ""
            if attacker.is_player and attacker.character:
                weapon = attacker.character.equipment.get("weapon") if attacker.character.equipment else None
                weapon_id = weapon.get("id") if weapon else None
            else:
                weapon_id = None
            desc = _pick_attack_desc(weapon_id, attacker.name, defender.name,
                                     actual, crit_text)

            if defender.hp <= 0:
                desc += f"。{defender.name} 被击败了！"
                return CombatEvent(event_type="attack" if not is_skill else "skill",
                    actor=attacker.name, target=defender.name, description=desc,
                    damage=actual, critical=is_crit, fatal=True)

            return CombatEvent(event_type="attack" if not is_skill else "skill",
                actor=attacker.name, target=defender.name, description=desc,
                damage=actual, critical=is_crit)
        else:
            return CombatEvent(event_type="attack" if not is_skill else "skill",
                actor=attacker.name, target=defender.name,
                description=f"{attacker.name} 的攻击未能命中 {defender.name}（骰 {attack_roll}+{hit_bonus}，需要 {defender.effective_ac}）",
                damage=0)

    def _roll_dice_only(self, formula: str) -> int:
        """Roll only the dice part of a formula, ignoring fixed modifiers."""
        if not formula:
            return 0
        import re
        total = 0
        for part in formula.split("+"):
            part = part.strip()
            m = re.match(r'^(\d+)d(\d+)$', part)
            if m:
                total += self.rng.dice(int(m.group(1)), int(m.group(2)))
        return total

    def _roll_formula(self, formula: str, attacker: CombatEntity) -> int:
        """Roll a damage formula using the entity's stats."""
        if not formula:
            return 0

        parts = formula.split("+")
        total = 0
        import re
        for part in parts:
            part = part.strip()
            m = re.match(r'^(\d+)d(\d+)$', part)
            if m:
                total += self.rng.dice(int(m.group(1)), int(m.group(2)))
            elif part == "STR_mod" and attacker.is_player and attacker.character:
                total += attacker.character.attrs.STR_mod
            elif part == "DEX_mod" and attacker.is_player and attacker.character:
                total += attacker.character.attrs.DEX_mod
            elif part == "INT_mod" and attacker.is_player and attacker.character:
                total += attacker.character.attrs.INT_mod
            elif part == "WIS_mod" and attacker.is_player and attacker.character:
                total += attacker.character.attrs.WIS_mod
            elif part == "CHA_mod" and attacker.is_player and attacker.character:
                total += attacker.character.attrs.CHA_mod
            elif part == "weapon_damage":
                if attacker.is_player and attacker.character:
                    weapon = attacker.character.equipment.get("weapon")
                    if weapon:
                        total += weapon.get("damage", 0)
            elif part.isdigit() or (part.startswith("-") and part[1:].isdigit()):
                total += int(part)

        return total

    def player_action(self, action_type: str, skill_id: str = None,
                      item_id: str = None, target_idx: int = 0) -> CombatEvent:
        """Execute a player combat action. Consumes 1 AP; stays on player turn while AP > 0."""
        if self.combat_over or not self.player.alive:
            return CombatEvent("error", "system", "system", "战斗已结束")

        if self.player_ap <= 0:
            return CombatEvent("error", "system", "system", "本回合行动次数已用完")

        actor = self.player
        alive_enemies = self.all_enemies_alive
        if not alive_enemies:
            self.combat_over = True
            return CombatEvent("error", "system", "system", "没有可攻击的目标")

        event = None

        if action_type == "attack":
            event = self._do_basic_attack(actor, alive_enemies[target_idx])

        elif action_type == "skill":
            if not skill_id:
                return CombatEvent("error", "system", "system", "未指定技能")
            event = self._do_skill(actor, skill_id, alive_enemies, target_idx)

        elif action_type == "defend":
            event = self._do_defend(actor)

        elif action_type == "item":
            event = self._do_item(item_id)

        elif action_type == "flee":
            event = self._do_flee()

        else:
            return CombatEvent("error", "system", "system", f"未知行动类型：{action_type}")

        if event:
            self.events.append(event)

        # Check if all enemies dead
        if not self.all_enemies_alive:
            self.combat_over = True
            for e in self.enemies:
                if e.is_boss:
                    self.boss_defeated = e.enemy_id

        # Consume 1 AP on non-error actions (flee already sets combat_over)
        if event and event.event_type not in ("error",):
            self.player_ap = max(0, self.player_ap - 1)

        # Player status tick end
        if self.player and self.player.status:
            self.player.status.tick_end()

        # Advance to next actor only when AP exhausted or combat over
        if not self.combat_over and self.player_ap <= 0:
            self._next_turn()

        return event

    def _do_basic_attack(self, actor: CombatEntity, target: CombatEntity) -> CombatEvent:
        weapon = actor.character.equipment.get("weapon") if actor.character else None
        hit_bonus = actor.character.attack_bonus_melee() if actor.character else actor.hit_bonus
        formula = "1d6+STR_mod+weapon_damage"
        return self._resolve_attack(actor, target, hit_bonus, formula)

    def _do_skill(self, actor: CombatEntity, skill_id: str,
                  alive_enemies: list[CombatEntity], target_idx: int) -> CombatEvent:
        skill = SKILLS.get(skill_id)
        if not skill:
            return CombatEvent("error", "system", "system", f"未知技能：{skill_id}")

        if not self.skills.has_skill(skill_id):
            return CombatEvent("error", "system", "system", "未学会此技能")

        if self.skills.is_on_cooldown(skill_id):
            return CombatEvent("error", "system", "system", f"技能冷却中（剩余 {self.skills.remaining_cooldown(skill_id)} 回合）")

        # Check resources
        if actor.character:
            if actor.character.mp < skill["mp_cost"]:
                return CombatEvent("error", "system", "system", f"MP 不足（需要 {skill['mp_cost']}）")

        # Spend resources
        if actor.character:
            actor.character.mp -= skill["mp_cost"]

        # Apply cooldown
        self.skills.start_cooldown(skill_id, skill["cooldown"])

        target_type = skill.get("target", "enemy")

        if target_type == "self" or target_type == "ally":
            if skill.get("effect") == "defending":
                actor.status.apply("defending", 1)
                return CombatEvent(
                    "skill", actor.name, actor.name,
                    f"{actor.name} 进入防御姿态，受到的伤害减半！"
                )
            elif skill.get("effect") == "blessed":
                actor.status.apply("blessed", 3)
                return CombatEvent(
                    "skill", actor.name, actor.name,
                    f"{actor.name} 获得祝福！D20 检定 +2（3 回合）"
                )
            elif skill.get("effect") == "dodge_buff":
                actor.status.apply("evasion_up", 1)
                return CombatEvent(
                    "skill", actor.name, actor.name,
                    f"{actor.name} 施展闪避步法，本回合敌人攻击处于劣势！"
                )
            elif skill.get("heal_formula"):
                heal = self._roll_formula(skill["heal_formula"], actor)
                if actor.character:
                    actor.character.hp = min(actor.character.max_hp, actor.character.hp + heal)
                    actor.hp = actor.character.hp
                return CombatEvent(
                    "skill", actor.name, actor.name,
                    f"{actor.name} 恢复了 {heal} 点 HP！"
                )

        elif target_type == "enemy":
            if target_idx >= len(alive_enemies):
                return CombatEvent("error", "system", "system", "无效目标")
            target = alive_enemies[target_idx]

            # ── 魅惑低语：对全体敌人尝试魅惑 ──
            if skill.get("effect") == "seduce_all":
                aw = actor.character.succubus_awaken if actor.character else 0
                acc_bonus = aw // 20
                from ..engine.checks import resolve_check
                results = []
                for e in alive_enemies:
                    if e.is_undead:
                        continue
                    if e.is_boss and e.boss_was_charmed:
                        continue
                    dc = 8 + e.level - getattr(e, "libido", 0)  # harder base DC
                    cha_mod = actor.character.attrs.CHA_mod if actor.character else 0
                    r = resolve_check(self.rng, cha_mod, dc,
                                      extra_bonus=acc_bonus - 2)  # -2 penalty for AoE
                    if r["natural"] == "nat20" or r["outcome"] == "success":
                        dur = 1 if e.is_boss else 1
                        e.status.apply("charmed", dur)
                        self._charm_success = True
                        results.append(f"{e.name}")
                if results:
                    return CombatEvent("skill", actor.name, ",".join(results),
                                       f"魅惑低语回荡——{' '.join(results)}眼神迷离地靠近过来！")
                else:
                    return CombatEvent("skill", actor.name, "全部", "魅惑低语未能影响任何敌人。")

            # Check for charm immunity
            if skill.get("effect") == "charmed":
                if target.is_undead:
                    return CombatEvent("error", "system", "system", "亡灵免疫魅惑效果")
                if target.is_boss and target.boss_was_charmed:
                    return CombatEvent("error", "system", "system", "Boss 不再受魅惑影响")

                # CHA check: DC = 6 + level - libido
                dc = 6 + target.level - getattr(target, "libido", 0)
                cha_mod = actor.character.attrs.CHA_mod if actor.character else 0
                aw = actor.character.succubus_awaken if actor.character else 0
                acc_bonus = aw // 20
                stat_penalty = actor.character.stat_check_penalty() if actor.character else 0
                bless_bonus = 2 if actor.status.has("blessed") else 0
                # Batch 5: unified CheckResolver
                from ..engine.checks import resolve_check
                result = resolve_check(
                    self.rng, cha_mod, dc,
                    extra_bonus=acc_bonus + stat_penalty + bless_bonus,
                )

                if result["natural"] == "nat20" or result["outcome"] == "success":
                    dur = 1 if target.is_boss else 2
                    target.status.apply("charmed", dur)
                    if target.is_boss:
                        target.boss_was_charmed = True
                    # Signal charm success for skill unlock
                    self._charm_success = True
                    return CombatEvent(
                        "skill", actor.name, target.name,
                        f"{actor.name} 魅惑了 {target.name}！（{dur} 回合）"
                    )
                else:
                    return CombatEvent(
                        "skill", actor.name, target.name,
                        f"{actor.name} 的魅惑未能影响 {target.name}"
                    )

            if skill.get("requires_status") == "charmed":
                if not target.status.has("charmed"):
                    return CombatEvent("error", "system", "system", "目标必须处于魅惑状态")

            # Damage-dealing skill
            hit_bonus, _ = resolve_hit_bonus(skill, actor.character)
            dmg_type = skill.get("damage_type", "physical")
            event = self._resolve_attack(actor, target, hit_bonus, skill.get("damage_formula", ""),
                                         dmg_type, is_skill=True)

            # Apply additional effects (only on successful hit)
            if skill.get("status_inflict") and event.damage > 0:
                target.status.apply(skill["status_inflict"], 2)

            # Soul Kiss / 夺情之吻：魅魔榨取（HP + MP + 精力）
            if skill.get("effect") == "drain_hp" and event.damage > 0:
                c = actor.character
                drain_mult = skill.get("drain_multiplier", 1.0)
                awaken_bonus = 1 + (c.succubus_awaken // 20)  # ×1~×5 based on awaken
                heal = min(int(event.damage * awaken_bonus * drain_mult),
                           c.max_hp - (c.hp or actor.hp))
                c.hp += heal
                actor.hp = c.hp

                # MP drain: 50% of damage
                mp_heal = min(event.damage // 2,
                              c.max_mp - c.mp)
                c.mp += mp_heal

                # Energy drain: 20% of damage + awaken bonus
                energy_heal = min(event.damage // 5 + c.succubus_awaken // 10,
                                  c.max_energy - c.energy)
                c.energy += energy_heal

                # Override description with H-themed text instead of weapon style
                parts = []
                if heal > 0:
                    parts.append(f"HP +{heal}")
                if mp_heal > 0:
                    parts.append(f"MP +{mp_heal}")
                if energy_heal > 0:
                    parts.append(f"精力 +{energy_heal}")
                # Drain description replaces the weapon attack text
                event.description = (
                    f"{actor.name} 吻上了被魅惑的 {target.name}——"
                    f"唇舌交缠间，温暖的能量从结合处涌入体内，"
                    f"榨取了 {' '.join(parts)}！"
                )

            return event

        return CombatEvent("error", "system", "system", "无法执行技能")

    def _do_defend(self, actor: CombatEntity) -> CombatEvent:
        actor.status.apply("defending", 2)  # 2 turns so it covers the next enemy attack
        return CombatEvent(
            "defend", actor.name, actor.name,
            f"{actor.name} 进入防御姿态，下一次受到的伤害减半！"
        )

    def _do_item(self, item_id: str) -> CombatEvent:
        """Use an item in combat."""
        item = ITEMS.get(item_id)
        if not item:
            return CombatEvent("error", "system", "system", f"未知物品：{item_id}")

        if item["type"] != "consumable":
            return CombatEvent("error", "system", "system", "此物品不能在战斗中使用")

        if not self.character.has_item(item_id):
            return CombatEvent("error", "system", "system", "背包中没有此物品")

        if item_id == "bandage":
            return CombatEvent("error", "system", "system", "绷带不能在战斗中使用")

        effect = item.get("effect", {})
        self.character.remove_item(item_id)

        desc_parts = []

        if "heal_hp" in effect:
            formula = effect["heal_hp"]
            heal = self._roll_formula(formula, self.player)
            self.character.hp = min(self.character.max_hp, self.character.hp + heal)
            self.player.hp = self.character.hp
            desc_parts.append(f"恢复了 {heal} 点 HP")

        if "heal_mp" in effect:
            formula = effect["heal_mp"]
            restore = self._roll_formula(formula, self.player)
            self.character.mp = min(self.character.max_mp, self.character.mp + restore)
            self.player.mp = self.character.mp
            desc_parts.append(f"恢复了 {restore} 点 MP")

        if "heal_energy" in effect:
            self.character.energy = min(self.character.max_energy, self.character.energy + effect["heal_energy"])
            desc_parts.append(f"恢复了 {effect['heal_energy']} 点精力")

        return CombatEvent(
            "item", self.player.name, self.player.name,
            f"{self.player.name} 使用了 {item['name']}。" + "、".join(desc_parts) + "！"
        )

    def _do_flee(self) -> CombatEvent:
        """Attempt to flee (costs 1 AP)."""
        # Can't flee from boss
        for e in self.enemies:
            if e.is_boss:
                return CombatEvent(
                    "flee", self.player.name, "system",
                    "无法从 Boss 战中逃跑！"
                )

        # DC 12 DEX check (Batch 5: unified CheckResolver)
        from ..engine.checks import resolve_check
        dex_mod = self.character.attrs.DEX_mod
        stat_penalty = self.character.stat_check_penalty()
        bless_bonus = 2 if self.player.status.has("blessed") else 0
        result = resolve_check(
            self.rng, dex_mod, 12,
            extra_bonus=stat_penalty + bless_bonus,
        )
        if result["outcome"] == "success" or result["natural"] == "nat20":
            self.player_fled = True
            self.combat_over = True
            return CombatEvent(
                "flee", self.player.name, "system",
                f"逃跑成功！"
            )
        else:
            # Enemy gets free attack
            enemy = self.enemies[self.rng.roll_d20() % len(self.enemies)]
            dmg = self._roll_formula(enemy.damage_formula, enemy)
            actual = self.player.take_damage(dmg)
            # Sync character HP
            self.character.hp = self.player.hp
            evt = CombatEvent(
                "flee", self.player.name, "system",
                f"逃跑失败！{enemy.name} 趁机攻击，造成了 {actual} 点伤害！"
            )
            self._check_player_defeated(enemy.name, evt)
            return evt

    def enemy_turn(self) -> CombatEvent:
        """Execute the current actor's turn (enemy or companion)."""
        actor = self.current_actor
        if not actor or actor.is_player or not actor.alive:
            if actor and getattr(actor, 'is_companion', False):
                return self._companion_turn(actor)
            return CombatEvent("error", "system", "system", "非敌方回合")

        if getattr(actor, 'is_companion', False):
            return self._companion_turn(actor)

        # Regular enemy turn
        enemy = actor

        # Status tick at start
        enemy.status.tick_start()

        # Stunned?
        if enemy.status.is_stunned():
            enemy.status.tick_end()
            evt = CombatEvent("status", enemy.name, "system",
                              f"{enemy.name} 被晕眩，跳过行动！")
            self.events.append(evt)
            self._next_turn()
            return evt

        # Charmed — skip attack
        if enemy.status.has("charmed"):
            enemy.status.tick_end()
            evt = CombatEvent("status", enemy.name, "system",
                              f"{enemy.name} 被魅惑，无法攻击 {self.player.name}")
            self.events.append(evt)
            self._next_turn()
            return evt

        # Basic attack
        hit_bonus = enemy.hit_bonus + enemy.status.enraged_attack_bonus()
        evt = self._resolve_attack(enemy, self.player, hit_bonus, enemy.damage_formula)

        # Sync HP back to character
        self.character.hp = self.player.hp

        # Burning tick at end (use combat RNG)
        burn = enemy.status.burning_damage(self.rng)
        if burn > 0:
            enemy.hp = max(0, enemy.hp - burn)
            evt.description += f"。{enemy.name} 受到燃烧 {burn} 点伤害"

        enemy.status.tick_end()


        # --- VICTORY / DEFEAT check ---
        self._check_player_defeated(enemy.name, evt)

        self.events.append(evt)
        if not self.combat_over:
            self._next_turn()
        return evt

    def _companion_turn(self, companion: CombatEntity) -> CombatEvent:
        """Lily's combat AI: support strategy."""
        # Tick status
        companion.status.tick_start()

        if companion.status.is_stunned():
            companion.status.tick_end()
            evt = CombatEvent("status", companion.name, "system",
                              f"{companion.name} 被晕眩，跳过行动！")
            self.events.append(evt)
            self._next_turn()
            return evt

        # Support strategy: heal if player HP <= 50% and has MP
        hp_pct = self.player.hp / max(self.player.max_hp, 1)
        if hp_pct <= 0.5 and companion.mp >= 8:
            # Cast heal
            heal_formula = "2d6+WIS_mod"
            heal_amount = self._roll_formula(heal_formula, companion)
            heal_amount += getattr(companion, 'heal_bonus', 0)
            companion.mp -= 8
            self.character.hp = min(self.character.max_hp, self.character.hp + heal_amount)
            self.player.hp = self.character.hp
            evt = CombatEvent("skill", companion.name, self.player.name,
                              f"{companion.name} 治愈了 {self.player.name}，恢复了 {heal_amount} 点 HP！")
            companion.status.tick_end()
            self.events.append(evt)
            self._next_turn()
            return evt

        # Otherwise basic attack on first alive enemy
        alive = [e for e in self.enemies if e.alive]
        if alive:
            target = alive[0]
            hit_bonus = companion.hit_bonus
            evt = self._resolve_attack(companion, target, hit_bonus, companion.damage_formula)
            companion.status.tick_end()
            self.events.append(evt)
            self._next_turn()
            return evt

        companion.status.tick_end()
        evt = CombatEvent("status", companion.name, "system", f"{companion.name} 等待时机...")
        self.events.append(evt)
        self._next_turn()
        return evt

    def _check_player_defeated(self, defeated_by: str, triggering_event: Optional[CombatEvent] = None) -> bool:
        """Check and handle player death. Idempotent: only processes first death.
        Sets combat_over, records metadata, generates structured player_defeated event.
        """
        if not self.player.alive and not self.combat_over:
            self.combat_over = True
            self._player_defeated_by = defeated_by
            self._player_defeated_at_round = self.round
            self.player.hp = 0
            if self.character:
                self.character.hp = 0
            # Mark triggering event as fatal
            if triggering_event:
                triggering_event.fatal = True
                if triggering_event.event_type != "player_defeated":
                    triggering_event.description += f"。{self.player.name} 被击败了！"
            # Generate structured player_defeated event exactly once
            if not self._player_defeated_emitted:
                self._player_defeated_emitted = True
                self.events.append(CombatEvent(
                    event_type="player_defeated",
                    actor=defeated_by,
                    target=self.player.name,
                    description=f"{self.player.name} 被 {defeated_by} 击败了！",
                    fatal=True,
                ))
            return True
        return False

    def finish_combat(self) -> CombatResult:
        """Resolve combat end and return rewards. Idempotent: side effects applied once."""
        if self._combat_finished:
            return CombatResult(
                victory=False, escaped=False, player_alive=self.player.alive,
                exp_gained=0, money_gained=0, items_gained=[],
                events=list(self.events),
            )
        self._combat_finished = True
        self.combat_over = True

        if self.player_fled:
            # Advance 30 minutes
            return CombatResult(
                victory=False, escaped=True, player_alive=True,
                exp_gained=0, money_gained=0, items_gained=[],
                events=list(self.events),
            )

        if not self.player.alive:
            # Player defeated
            money_lost = min(2000, self.character.money_copper // 10)
            return CombatResult(
                victory=False, escaped=False, player_alive=False,
                exp_gained=0, money_gained=-money_lost, items_gained=[],
                events=list(self.events),
            )

        # Victory!
        total_exp = 0
        total_money = 0
        total_items = []

        for enemy in self.enemies:
            total_exp += enemy.exp
            total_money += enemy.money

            # Drops
            for drop in enemy.drops:
                if self.rng.chance(drop["chance"]):
                    total_items.append((drop["id"], drop.get("qty", 1)))

        return CombatResult(
            victory=True, escaped=False, player_alive=True,
            exp_gained=total_exp, money_gained=total_money,
            items_gained=total_items,
            events=list(self.events),
            boss_defeated=self.boss_defeated,
        )
