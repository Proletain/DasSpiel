"""Unified Service Transaction — shops, inns, brothel services."""
from __future__ import annotations
from typing import Optional
from .random import GameRandom
from .money import format_money
from ..data.game_data import (
    SERVICES, ITEMS, RISK_TABLE,
    BROTHEL_HOURS, STREET_HOURS,
)


class ServiceResult:
    """Result of a service transaction."""

    def __init__(self, success: bool, message: str,
                 money_delta: int = 0, hp_delta: int = 0,
                 mp_delta: int = 0, energy_delta: int = 0,
                 reputation_delta: int = 0, exposure_delta: int = 0,
                 awaken_delta: int = 0, risk_event: str = "",
                 payment_received: int = 0, lewdness_delta: int = 0):
        self.success = success
        self.message = message
        self.money_delta = money_delta
        self.hp_delta = hp_delta
        self.mp_delta = mp_delta
        self.energy_delta = energy_delta
        self.reputation_delta = reputation_delta
        self.exposure_delta = exposure_delta  # legacy, now serves as lewdness_delta
        self.awaken_delta = awaken_delta
        self.risk_event = risk_event
        self.payment_received = payment_received
        self.lewdness_delta = lewdness_delta


class ServiceTransaction:
    """Handles shop purchases, inn stays, brothel services, etc."""

    def __init__(self, rng: GameRandom):
        self.rng = rng
        # Daily tracking (unified count)
        self.service_count_today: int = 0
        self.last_service_day: int = 0
        self.service_cooldowns: dict[str, int] = {}
        self.energy_drink_used_today: int = 0
        self.last_energy_drink_day: int = 0

    def reset_daily_counters(self, current_day: int):
        if current_day != self.last_service_day:
            self.service_count_today = 0
            self.last_service_day = current_day
        if current_day != self.last_energy_drink_day:
            self.energy_drink_used_today = 0
            self.last_energy_drink_day = current_day

    def buy_item(self, item_id: str, quantity: int, character,
                  location_id: str) -> ServiceResult:
        """Buy an item from a shop."""
        item = ITEMS.get(item_id)
        if not item:
            return ServiceResult(False, "未知物品")

        base_price = item.get("buy_price", 0)
        if base_price == 0:
            return ServiceResult(False, "此物品不可购买")

        rep_discount = max(0.85, min(1.10, 1.0 - character.village_reputation * 0.002))
        unit_price = round(base_price * rep_discount)
        total_cost = unit_price * quantity

        if character.money_copper < total_cost:
            return ServiceResult(False, f"金钱不足（需要 {format_money(total_cost)}，当前 {format_money(character.money_copper)}）")

        # Atomic: plan before deducting money
        plan = character.plan_add_item(item_id, quantity)
        if plan is None:
            return ServiceResult(False, "背包空间不足")

        character.money_copper -= total_cost
        character.commit_add_plan(plan)

        return ServiceResult(
            True,
            f"购买了 {item['name']} ×{quantity}，花费 {format_money(total_cost)}",
            money_delta=-total_cost,
        )

    def sell_item(self, inventory_entry: dict, character, location_id: str) -> ServiceResult:
        """Sell one stack of an item from inventory."""
        item_id = inventory_entry["id"]
        item = ITEMS.get(item_id)
        if not item:
            return ServiceResult(False, "无法出售此物品")

        if item.get("type") == "quest":
            return ServiceResult(False, "任务道具不可出售")

        # Check if equipped
        for slot, equipped in character.equipment.items():
            if equipped and equipped.get("id") == item_id:
                return ServiceResult(False, "已装备的物品不可出售")

        qty = inventory_entry["qty"]
        base_price = item.get("sell_price", item.get("buy_price", 0))
        if base_price == 0:
            base_price = item.get("buy_price", 0) // 2

        sell_price = round(base_price * 0.5 * qty)

        character.remove_item(item_id, qty)
        character.money_copper += sell_price

        return ServiceResult(
            True,
            f"出售了 {item['name']} ×{qty}，获得 {format_money(sell_price)}",
            money_delta=sell_price,
        )

    def use_rest_service(self, service_id: str, character, location_id: str,
                         location: dict) -> ServiceResult:
        """Use a rest service (sit, roadside, camp, inn, eat)."""
        svc = SERVICES.get(service_id)
        if not svc:
            return ServiceResult(False, "未知服务")

        # Check conditions
        condition = svc.get("condition")
        if condition == "non_town" and location.get("danger", 0) == 0:
            return ServiceResult(False, "此休息方式只能在野外使用")
        if condition == "campable":
            if "camp" not in location.get("facilities", []):
                return ServiceResult(False, "此处无法扎营")
        if condition == "noncombat" and character.energy < 0:  # always ok
            pass

        facility = svc.get("facility")
        if facility and facility not in location.get("facilities", []):
            return ServiceResult(False, "此处没有所需设施")

        money_delta = svc.get("money_delta", 0)
        if money_delta < 0 and character.money_copper < -money_delta:
            return ServiceResult(False, f"金钱不足（需要 {format_money(-money_delta)}）")

        character.money_copper += money_delta

        # Apply effects
        hp_delta = 0
        mp_delta = 0
        energy_delta = 0

        if svc.get("hp_full"):
            hp_delta = character.max_hp - character.hp
            character.hp = character.max_hp
        elif svc.get("hp_delta_pct"):
            hp_delta = int(character.max_hp * svc["hp_delta_pct"])
            character.hp = min(character.max_hp, character.hp + hp_delta)
        elif "hp_delta" in svc:
            hp_delta = svc["hp_delta"]
            character.hp = min(character.max_hp, character.hp + hp_delta)

        if svc.get("mp_full"):
            mp_delta = character.max_mp - character.mp
            character.mp = character.max_mp
        elif svc.get("mp_delta_pct"):
            mp_delta = int(character.max_mp * svc["mp_delta_pct"])
            character.mp = min(character.max_mp, character.mp + mp_delta)
        elif "mp_delta" in svc:
            mp_delta = svc["mp_delta"]
            character.mp = min(character.max_mp, character.mp + mp_delta)

        if svc.get("energy_full"):
            energy_delta = character.max_energy - character.energy
            character.energy = character.max_energy
        elif svc.get("energy_delta"):
            energy_delta = svc["energy_delta"]
            cap = svc.get("energy_cap", character.max_energy)
            character.energy = min(cap, character.energy + energy_delta)

        character.clamp_resources()

        # Handle sleep
        if svc.get("duration_sleep"):
            character.sleep_deprived = False
            character.last_sleep_minute = 0  # Will be set by game time

        duration = svc.get("duration", 0)

        parts = [f"完成：{svc['name']}"]
        if hp_delta > 0: parts.append(f"HP +{hp_delta}")
        if mp_delta > 0: parts.append(f"MP +{mp_delta}")
        if energy_delta > 0: parts.append(f"精力 +{energy_delta}")
        if money_delta < 0: parts.append(f"花费 {format_money(-money_delta)}")

        return ServiceResult(
            True, "。".join(parts),
            money_delta=money_delta, hp_delta=hp_delta,
            mp_delta=mp_delta, energy_delta=energy_delta,
        )

    def use_brothel_service(self, service_id: str, character, game_time,
                             location_id: str, content_mode: str,
                             town_lewdness: dict = None,
                             faction_reputation: dict | None = None) -> ServiceResult:
        """Use a brothel/street service. Phase 5: uses lewdness, not exposure."""
        if content_mode == "off":
            return ServiceResult(False, "内容模式已关闭")

        svc = SERVICES.get(service_id)
        if not svc:
            return ServiceResult(False, "未知服务")

        entry_type = svc.get("entry_type")

        # Check hours
        if entry_type == "brothel":
            if not game_time.is_in_range(18, 0, 2, 0):
                return ServiceResult(False, "风俗店营业时间：18:00～02:00")
        elif entry_type == "street":
            if not game_time.is_in_range(20, 0, 4, 0):
                return ServiceResult(False, "街头营业时间：20:00～04:00")

        # Check energy
        if character.energy < svc.get("required_energy", 0):
            return ServiceResult(False, f"精力不足（需要 {svc['required_energy']}）")

        # Daily limit
        if self.service_count_today >= 3:
            return ServiceResult(False, "今日接客次数已达上限（3次）")

        # Cooldown
        svc_cooldown = svc.get("cooldown", 0)
        last_used = self.service_cooldowns.get(service_id, -9999)
        if game_time.minute - last_used < svc_cooldown:
            remaining = svc_cooldown - (game_time.minute - last_used)
            return ServiceResult(False, f"服务冷却中（剩余 {remaining} 分钟）")

        # Energy cost
        energy_cost = svc.get("energy_cost", svc.get("required_energy", 0))
        if character.energy < energy_cost:
            return ServiceResult(False, "精力不足以支付消耗")
        character.energy -= energy_cost

        # Skill check (Batch 5: unified CheckResolver)
        from ..engine.checks import resolve_check
        attr = svc.get("check_attr", "CHA")
        dc = svc.get("check_dc", 10)
        attr_mod = getattr(character.attrs, f"{attr}_mod")
        aw_bonus = character.succubus_awaken // 20
        result = resolve_check(
            self.rng, attr_mod, dc,
            extra_bonus=aw_bonus + character.stat_check_penalty(),
        )
        roll, total = result["chosen"], result["total"]

        is_nat20 = (result["natural"] == "nat20")
        is_nat1 = (result["natural"] == "nat1")

        # Determine result tier
        if is_nat20 or total >= dc + 5:
            result_mult = 1.5
            tier = "大成功"
        elif total >= dc and not is_nat1:
            result_mult = 1.0
            tier = "成功"
        elif is_nat1:
            result_mult = 0
            tier = "大失败"
        else:
            result_mult = 0.5
            tier = "普通失败"

        # Calculate payment — ponytail: village_council reputation as default multiplier.
        base_pay = svc.get("base_pay", 1000)
        cha_mult = 1 + attr_mod * 0.12
        rep = 0
        if faction_reputation:
            rep = faction_reputation.get("village_council", 0)
        elif hasattr(character, "village_reputation"):
            rep = character.village_reputation
        rep_mult = 1 + max(-50, min(50, rep)) * 0.008
        entry_mult = 1.0 if entry_type == "brothel" else 1.3  # street pays more
        energy_mult = character.fatigue_income_penalty()

        if self.service_count_today >= 2:
            result_mult *= 0.75

        payment = round(base_pay * result_mult * cha_mult * rep_mult * entry_mult * energy_mult)

        # Risk check for street or critical failure
        risk_event = ""
        if entry_type == "street" or tier == "大失败":
            risk_roll = self.rng.roll_d100()
            for threshold, event_type, event_desc in RISK_TABLE:
                if risk_roll < threshold:
                    if event_type == "trouble":
                        payment = int(payment * 0.75)
                        risk_event = event_desc
                    elif event_type == "theft":
                        lost = min(int(character.money_copper * 0.1), 1000)
                        payment -= lost
                        risk_event = f"{event_desc}（损失 {format_money(lost)}）"
                    elif event_type == "danger":
                        roll2 = self.rng.roll_d20()
                        total2 = roll2 + character.attrs.DEX_mod
                        if total2 < 12:
                            character.hp = max(0, character.hp - 10)
                            risk_event = f"{event_desc}——撤离失败，失去 10 HP"
                        else:
                            risk_event = f"{event_desc}——撤离成功"
                    else:
                        risk_event = event_desc
                    break

        # Payment only on success tiers
        if tier in ("大成功", "成功"):
            character.money_copper += payment
            money_delta = payment
            payment_received = payment
        else:
            money_delta = 0
            payment_received = 0

        # Lewdness (replaces exposure)
        lewdness_delta = svc.get("lewdness_delta", 0)
        if tier == "大失败":
            lewdness_delta += 2

        # Reputation
        rep_delta = 2 if tier == "大成功" else (1 if tier == "成功" else (-2 if tier == "大失败" else 0))
        character.village_reputation = max(-100, min(100, character.village_reputation + rep_delta))

        # Awaken
        aw_delta = 2 if tier == "大成功" else (1 if tier == "成功" else 0)
        character.succubus_awaken = min(80, max(0, character.succubus_awaken + aw_delta))

        # Extra energy cost on fail
        extra_energy = 5 if tier == "大失败" else (3 if tier == "普通失败" else 0)
        character.energy = max(0, character.energy - extra_energy)

        # Daily counter
        self.service_count_today += 1
        self.service_cooldowns[service_id] = game_time.minute
        character.clamp_resources()

        msg_parts = [f"接客：{svc['name']}"]
        msg_parts.append(f"检定：{tier}（骰 {roll}+{attr_mod}，DC {dc}）")
        if payment_received:
            msg_parts.append(f"收入：{format_money(payment_received)}")
        if rep_delta:
            msg_parts.append(f"声望 {'+' if rep_delta > 0 else ''}{rep_delta}")
        if aw_delta:
            msg_parts.append(f"觉醒 +{aw_delta}")
        if lewdness_delta:
            msg_parts.append(f"淫乱度 +{lewdness_delta}")
        if risk_event:
            msg_parts.append(risk_event)

        return ServiceResult(
            True, "。".join(msg_parts),
            money_delta=money_delta,
            reputation_delta=rep_delta,
            exposure_delta=lewdness_delta,  # reuse field for lewdness
            awaken_delta=aw_delta,
            risk_event=risk_event,
        )

    def use_consumable(self, item_id: str, character, game_time, in_combat: bool = False) -> ServiceResult:
        """Use a consumable item from inventory."""
        item = ITEMS.get(item_id)
        if not item or item["type"] != "consumable":
            return ServiceResult(False, "不可使用的物品")

        if not character.has_item(item_id):
            return ServiceResult(False, "背包中没有此物品")

        if item.get("noncombat_only") and in_combat:
            return ServiceResult(False, "此物品不能在战斗中使用")

        # Check daily limit
        if item_id == "energy_drink":
            self.reset_daily_counters(game_time.day)
            if self.energy_drink_used_today >= 2:
                return ServiceResult(False, "提神饮料每日最多使用 2 次")
            self.energy_drink_used_today += 1

        effect = item.get("effect", {})
        character.remove_item(item_id)

        hp_heal = 0
        mp_heal = 0
        energy_heal = 0

        if "heal_hp" in effect:
            formula = effect["heal_hp"]
            parts = formula.split("+")
            total = 0
            for p in parts:
                p = p.strip()
                if "d" in p:
                    cnt, sides = p.split("d")
                    total += self.rng.dice(int(cnt), int(sides))
                elif p.isdigit():
                    total += int(p)
            hp_heal = total
            character.hp = min(character.max_hp, character.hp + hp_heal)

        if "heal_mp" in effect:
            formula = effect["heal_mp"]
            parts = formula.split("+")
            total = 0
            for p in parts:
                p = p.strip()
                if "d" in p:
                    cnt, sides = p.split("d")
                    total += self.rng.dice(int(cnt), int(sides))
                elif p.isdigit():
                    total += int(p)
            mp_heal = total
            character.mp = min(character.max_mp, character.mp + mp_heal)

        if "heal_energy" in effect:
            energy_heal = effect["heal_energy"]
            character.energy = min(character.max_energy, character.energy + energy_heal)

        character.clamp_resources()

        msg = f"使用了 {item['name']}"
        if hp_heal: msg += f"（HP +{hp_heal}）"
        if mp_heal: msg += f"（MP +{mp_heal}）"
        if energy_heal: msg += f"（精力 +{energy_heal}）"

        return ServiceResult(
            True, msg,
            hp_delta=hp_heal, mp_delta=mp_heal, energy_delta=energy_heal,
        )

    def to_dict(self) -> dict:
        return {
            "service_count_today": self.service_count_today,
            "last_service_day": self.last_service_day,
            "service_cooldowns": self.service_cooldowns.copy(),
            "energy_drink_used_today": self.energy_drink_used_today,
            "last_energy_drink_day": self.last_energy_drink_day,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ServiceTransaction":
        svc = cls(GameRandom(0))  # rng placeholder; rebind on load
        svc.service_count_today = d.get("service_count_today", 0)
        # migrate old split counters
        if svc.service_count_today == 0:
            brothel = d.get("brothel_count_today", 0)
            street = d.get("street_count_today", 0)
            svc.service_count_today = min(3, brothel + street)
        svc.last_service_day = d.get("last_service_day", 0)
        svc.service_cooldowns = d.get("service_cooldowns", {})
        svc.energy_drink_used_today = d.get("energy_drink_used_today", 0)
        svc.last_energy_drink_day = d.get("last_energy_drink_day", 0)
        return svc
