"""CLI UI rendering and display helpers."""
from __future__ import annotations
from typing import Optional
from ..engine.game_state import GameState
from ..data.game_data import *
from ..engine.character import RACES, LEVEL_EXP_TABLE, ATTRIBUTE_OPTIONS
from ..engine.money import format_money


RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"

HR = "─" * 60


def clear_screen():
    print("\033[2J\033[H", end="")


def header(text: str):
    print(f"\n{BOLD}{CYAN}═══ {text} ═══{RESET}\n")


def section(text: str):
    print(f"\n{BOLD}{YELLOW}▸ {text}{RESET}")


def info(text: str):
    print(f"{DIM}{text}{RESET}")


def warn(text: str):
    print(f"{YELLOW}⚠ {text}{RESET}")


def error_msg(text: str):
    print(f"{RED}✗ {text}{RESET}")


def success(text: str):
    print(f"{GREEN}✓ {text}{RESET}")


def bar(label: str, current: int, maximum: int, width: int = 20, color: str = GREEN):
    ratio = current / max(maximum, 1)
    filled = int(width * ratio)
    bar_str = "█" * filled + "░" * (width - filled)
    print(f"  {label:8s} {color}{bar_str}{RESET} {current}/{maximum}")


def show_character_status(state: GameState, full: bool = False):
    """Display character status.  full=True shows attributes/equipment/content-mode."""
    c = state.character
    if full:
        clear_screen()
    header(f"角色状态 — {state.time.time_str()} {state.time.time_period()}")

    # Resources — always shown
    print(f"  {BOLD}{c.name}{RESET} | Lv.{c.level} {RACES.get(c.race, {}).get('name', c.race)} | "
          f"EXP: {c.exp}/{LEVEL_EXP_TABLE.get(c.level + 1, 'MAX')}")

    hp_color = RED if c.hp < c.max_hp * 0.3 else (YELLOW if c.hp < c.max_hp * 0.6 else GREEN)
    mp_color = BLUE
    en_color = GREEN if c.energy >= 51 else (YELLOW if c.energy >= 26 else RED)

    bar("HP", c.hp, c.max_hp, 15, hp_color)
    bar("MP", c.mp, c.max_mp, 15, mp_color)
    bar("精力", c.energy, c.max_energy, 15, en_color)

    if not full:
        return

    # ── full-only below ──
    print(f"\n  {BOLD}属性{RESET}")
    attrs = c.attrs
    for name, label in ATTRIBUTE_OPTIONS:
        val = getattr(attrs, name)
        mod = attrs.modifier(name)
        mod_str = f"+{mod}" if mod >= 0 else str(mod)
        print(f"    {label}: {val} ({mod_str})", end="")
    print()

    print(f"\n  {BOLD}状态{RESET}")
    print(f"  金钱: {BOLD}{c.money_copper // 10000}金 {(c.money_copper % 10000) // 100}银 {c.money_copper % 100}铜{RESET}  "
          f"声望: {c.village_reputation:+d}  "
          f"觉醒: {c.succubus_awaken}")

    town_id = state.current_location.id if state.current_location else ""
    if town_id and state.get_town_lewdness(town_id) > 0:
        tier = GameState.lewdness_tier(state.get_town_lewdness(town_id))
        print(f"  当前城镇淫乱度: {state.get_town_lewdness(town_id)}（{tier}）")

    if c.sleep_deprived:
        warn("睡眠不足：检定 -1")

    energy_status = c.energy_status()
    if energy_status != "正常":
        penalty = c.stat_check_penalty()
        dmg_pen = c.fatigue_damage_penalty()
        print(f"  {YELLOW}精力状态：{energy_status} （检定{penalty:+d}，伤害{dmg_pen:+d}）{RESET}")

    # AC calculation
    ac = c.AC
    print(f"  AC: {ac}")

    # ── 当前装备 ──
    from ..data.game_data import ITEMS as _ITEMS_DISPLAY
    if c.equipment:
        for slot, label in [("weapon", "武器"), ("armor", "防具"), ("offhand", "副手"), ("accessory", "饰品")]:
            item = c.equipment.get(slot)
            if item:
                item_def = _ITEMS_DISPLAY.get(item.get("id", ""))
                if item_def:
                    name = item_def.get("name", "")
                    desc = item_def.get("desc", "")
                    sexiness = item_def.get("sexiness", 0)
                    stars = "★" * sexiness + "☆" * (5 - sexiness) if sexiness else ""
                    print(f"  {CYAN}[{label}]{RESET} {BOLD}{name}{RESET} {DIM}{stars}{RESET}")
                    print(f"    {DIM}{desc[:80]}{'…' if len(desc) > 80 else ''}{RESET}")

    # Companion
    if state.companion.joined:
        print(f"  {MAGENTA}伙伴：{state.companion.name}  好感：{state.companion.affection}{RESET}")

    # Content mode
    if state.content_mode != "off":
        print(f"  {DIM}内容模式：{state.content_mode}{RESET}")


def show_location(state: GameState, show_routes: bool = False):
    loc = state.current_location
    print(f"\n{BOLD}📍 当前位置：{CYAN}{loc.name}{RESET}  |  危险度：{loc.danger}")
    if loc.facilities:
        facility_names = [{"inn": "旅店", "market": "市场", "guild": "公会",
                           "camp": "扎营点", "checkpoint": "检查点",
                           "brothel": "风俗店"}.get(f, f) for f in loc.facilities]
        print(f"  设施：{', '.join(facility_names)}")
    if show_routes:
        connections = state.map.get_connections(state.character)
        if connections:
            conn_str = "、".join(
                f"{c['direction']}→{c['name']}（{c['minutes']}分/精力{c['energy_cost']}/"
                f"危险{c['danger']}/推荐Lv.{c['recommended_level']}"
                f"{'/锁定' if c.get('locked') else ''}）"
                for c in connections
            )
            print(f"  可前往：{conn_str}")


def show_inventory(state: GameState):
    c = state.character
    header("装备")
    for slot in ["weapon", "armor", "offhand", "accessory"]:
        item = c.equipment.get(slot)
        slot_name = {"weapon": "武器", "armor": "护甲", "offhand": "副手", "accessory": "饰品"}[slot]
        if item:
            print(f"  [{slot_name}] {BOLD}{item['name']}{RESET} — {item.get('desc', '')}")
        else:
            print(f"  [{slot_name}] {DIM}空{RESET}")

    section("背包")
    if not c.inventory:
        print(f"  {DIM}空空如也{RESET}")
    else:
        for i, entry in enumerate(c.inventory):
            item_def = ITEMS.get(entry["id"], {})
            print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']}  {DIM}{item_def.get('desc', '')}{RESET}")


def show_equipment_only(state: GameState):
    """装备栏专用界面（不含背包）。"""
    c = state.character
    header("装备")
    slot_names = {"weapon": "武器", "armor": "护甲", "offhand": "副手", "accessory": "饰品"}
    for i, slot in enumerate(["weapon", "armor", "offhand", "accessory"], 1):
        item = c.equipment.get(slot)
        name = slot_names[slot]
        if item:
            print(f"  [{i}] [{name}] {BOLD}{item['name']}{RESET} — {item.get('desc', '')}")
        else:
            print(f"  [{i}] [{name}] {DIM}空{RESET}")
    print()




def show_quests(state: GameState):
    header("任务")

    # Available quests
    qm = state.quests
    available = qm.get_available_quests(state.current_location.id, state.character.level)
    if available:
        print(f"{BOLD}可接取：{RESET}")
        for q in available:
            rewards = q.get("rewards", {})
            r_str = f"{rewards.get('exp',0)} EXP"
            if rewards.get("money"): r_str += f", {rewards['money']}铜"
            if rewards.get("reputation"): r_str += f", 声望+{rewards['reputation']}"
            print(f"  ◇ {q['name']} — {q['description'][:40]}…")
            print(f"    奖励：{r_str}")

    # Active quests
    active = qm.get_active_quests()
    if active:
        print(f"\n{BOLD}进行中：{RESET}")
        for q in active:
            state_label = "可交付" if q.get("ready") else "进行中"
            print(f"  ◆ {q['name']} [{state_label}]")
            for obj in q.get("objectives", []):
                done = "✓" if obj.get("met") else "○"
                target_name = obj.get("target", "")
                if obj.get("type") == "kill":
                    target_name = ENEMIES.get(obj["target"], {}).get("name", obj["target"])
                elif obj.get("type") == "collect":
                    target_name = ITEMS.get(obj["target"], {}).get("name", obj["target"])
                print(f"    {done} {obj.get('type', '?')}: {target_name} ({obj.get('current', 0)}/{obj.get('required', 0)})")


def show_skills(state: GameState):
    header("技能")
    for sid in state.skills.known_skills:
        skill = SKILLS[sid]
        cd = state.skills.remaining_cooldown(sid)
        cd_str = f" {RED}[CD:{cd}]{RESET}" if cd > 0 else ""
        print(f"  {BOLD}{skill['name']}{RESET}  "
              f"MP:{skill['mp_cost']} 精力:{skill['energy_cost']}{cd_str}")
        if skill.get("damage_formula"):
            print(f"    {DIM}伤害：{skill['damage_formula']}{RESET}")
        if skill.get("effect"):
            print(f"    {DIM}效果：{skill['effect']}{RESET}")
    print()


def show_combat_ui(state: GameState):
    """Display combat status."""
    cbt = state.combat
    if not cbt or cbt.combat_over:
        return

    clear_screen()
    header(f"⚔ 战斗 — 回合 {cbt.round + 1}")

    # Player status
    p = cbt.player
    hp_color = RED if p.hp < p.max_hp * 0.3 else GREEN
    print(f"{BOLD}{p.name}{RESET}  Lv.{state.character.level}")
    bar("HP", p.hp, p.max_hp, 15, hp_color)
    bar("MP", cbt.character.mp, cbt.character.max_mp, 15, BLUE)
    # AP display — action points based on DEX
    ap_color = GREEN if cbt.player_ap >= 3 else (YELLOW if cbt.player_ap >= 1 else RED)
    print(f"  {BOLD}行动次数:{RESET} {'●' * cbt.player_ap}{'○' * max(0, max(1, 1 + state.character.attrs.DEX_mod) - cbt.player_ap)}  {DIM}(剩余{cbt.player_ap}){RESET}")

    if p.status.statuses:
        summary = p.status.summary()
        for line in summary:
            print(line)

    print()

    # Enemies
    enemies = cbt.all_enemies_alive
    print(f"{BOLD}敌人{RESET}")
    for i, e in enumerate(enemies):
        e_hp_color = RED if e.hp < e.max_hp * 0.3 else YELLOW
        status_tags = " ".join(f"[{s.name}]" for s in e.status.statuses.values())
        bar(f"[{i+1}] {e.name}", e.hp, e.max_hp, 12, e_hp_color)
        if status_tags:
            print(f"      {MAGENTA}{status_tags}{RESET}")

    print(f"\n{HR}")

    if cbt.is_player_turn():
        # Show available actions
        print(f"{GREEN}你的回合！选择行动：{RESET}")
        print(f"  [A] 普通攻击  [S] 技能  [D] 防御  [I] 物品  [F] 逃跑")

        # Show skills
        if state.skills:
            available = state.skills.get_available_skills(state.character)
            for i, skill in enumerate(available):
                if skill["id"] not in ("basic_attack", "defend"):
                    cd = state.skills.remaining_cooldown(skill["id"])
                    cd_str = f" CD:{cd}" if cd > 0 else ""
                    print(f"  [S{i+1}] {skill['name']} (MP:{skill['mp_cost']}){cd_str}")
    else:
        print(f"{DIM}等待敌人行动…{RESET}")


def show_shop(state: GameState):
    """Display shop menu."""
    header(f"商店 — {state.current_location.name}")

    loc = state.current_location
    if "market" not in loc.facilities:
        print("此处没有商店")
        return

    c = state.character
    print(f"余额：{BOLD}{format_money(c.money_copper)}{RESET}\n")

    # Show items available at this location
    loc_id = state.current_location.id
    shop_items = SHOP_INVENTORIES.get(loc_id, list(ITEMS.keys()))
    if not shop_items:
        print("  (此商店暂无供应)")

    rep_discount = max(0.85, min(1.10, 1.0 - c.village_reputation * 0.002))

    items_list = [(k, v) for k, v in ITEMS.items()
                  if k in shop_items
                  and v.get("buy_price", 0) > 0
                  and v.get("type") != "quest"]
    for i, (item_id, item) in enumerate(items_list):
        base_price = item["buy_price"]
        actual_price = round(base_price * rep_discount)
        print(f"  [{i+1}] {BOLD}{item['name']}{RESET} — {item['desc']} | {format_money(actual_price)}")

    print(f"\n  [S] 出售物品  [Q] 离开商店")


def show_brothel_menu(state: GameState):
    """Display brothel menu."""
    header("接客服务")

    if state.content_mode == "off":
        print(f"  {DIM}内容模式已关闭。如有需要请在设置中开启。{RESET}")
        return

    loc = state.current_location
    t = state.time
    c = state.character

    services_available = []

    brothel_open = "brothel" in loc.facilities and t.is_in_range(18, 0, 2, 0)
    if brothel_open:
        for svc_id in ["brothel_drink", "brothel_service"]:
            svc = SERVICES[svc_id]
            if c.energy >= svc["required_energy"]:
                services_available.append(svc)
        print(f"  {GREEN}风俗店营业中（18:00～02:00）{RESET}")
    elif "brothel" in loc.facilities:
        print(f"  {DIM}风俗店未营业（18:00～02:00）{RESET}")

    street_open = t.is_in_range(20, 0, 4, 0)
    if street_open:
        for svc_id in ["street_oral", "street_full"]:
            svc = SERVICES[svc_id]
            if c.energy >= svc["required_energy"]:
                services_available.append(svc)
        print(f"  {GREEN}街头可接客（20:00～04:00）{RESET}")
    elif not brothel_open:
        print(f"  {DIM}街头未开放（20:00～04:00）{RESET}")

    if services_available:
        town_id = loc.id
        lewd = state.get_town_lewdness(town_id)
        tier = GameState.lewdness_tier(lewd)
        print(f"\n当前精力：{c.energy}/{c.max_energy} | 淫乱度：{lewd}（{tier}） | 觉醒：{c.succubus_awaken}")
        print(f"今日已接：{state.services.service_count_today}/3\n")
        for i, svc in enumerate(services_available):
            cost = svc.get("energy_cost", svc.get("required_energy", 0))
            risk = svc.get("risk_profile", "低")
            print(f"  [{i+1}] {svc['name']} | 消耗{cost}精力 | {svc['duration']}分钟 | 基准{svc['base_pay']}铜 | 风险{risk}")

    print(f"\n  [Q] 返回")


def show_title():
    """Display game title screen."""
    clear_screen()
    print(f"""{CYAN}{BOLD}
    ╔══════════════════════════════════╗
    ║          DasSpiel              ║
    ║      暗影与欲望的边境          ║
    ║        v0.1.0 MVP             ║
    ╚══════════════════════════════════╝{RESET}
""")


def show_intro():
    """Display game intro / lore."""
    print(f"""{MAGENTA}
你在黑暗中醒来。

意识模糊之间，一个温暖的声音在你脑海中响起——

"欢迎回来，我的孩子。"

你睁不开眼，却能感知到她的存在。她是法珞莉丝，给予你第二次生命的女神。

"你的灵魂来自另一个世界，但你的身体……已经不一样了。
 你承载着我的血——魅魔之血，虽然只是一个微弱的火花。
 这副躯体曾在阴阳两界间徘徊，所以它既非纯粹的男性，也非女性。
 这是你的祝福，也是你的试炼。"

"去吧，前往微风村，在那里开始你的新生活。
 记住——在危险的世界里，一切技能都可能救你一命。"

意识渐渐清晰。你发现自己躺在微风村的旅店床上。

新的一天开始了。
{RESET}""")
