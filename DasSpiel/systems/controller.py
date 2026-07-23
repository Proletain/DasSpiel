"""Main game controller — menu handling and game loop."""
from __future__ import annotations
import os
import sys
from ..engine.game_state import GameState
from ..engine.combat import CombatEngine
from ..data.game_data import *
from ..engine.character import (
    RACES, LEVEL_EXP_TABLE, ATTRIBUTE_OPTIONS, ATTRIBUTE_LABELS,
)
from ..engine.money import format_money
from ..systems.dialogue import (
    collect_visible_dialogue_targets, is_dialogue_target_visible,
    is_dialogue_exit, parse_index_choice, get_visible_topics,
)
from ..ui.display import *


def parse_attribute_choice(value: str) -> str | None:
    """Map the character-creation numeric choice to an internal attribute key."""
    value = value.strip()
    if not value.isdigit():
        return None
    index = int(value) - 1
    if 0 <= index < len(ATTRIBUTE_OPTIONS):
        return ATTRIBUTE_OPTIONS[index][0]
    return None


class GameController:
    """Controls game flow and menu state."""

    MENU_MAIN = "main"
    MENU_SHOP = "shop"
    MENU_REST = "rest"
    MENU_BROTHEL = "brothel"
    MENU_EQUIP = "equip"
    MENU_QUEST = "quest"
    MENU_TRAVEL = "travel"
    MENU_COMBAT = "combat"
    MENU_SKILL_SELECT = "skill_select"
    MENU_CHAR_CREATE = "char_create"

    def __init__(self):
        self.state: GameState = None
        self.current_menu: str = "main"
        self.running: bool = True
        self.combat_action_pending: bool = False

    def run(self):
        """Main game loop."""
        show_title()

        # Try to load existing save
        state = GameState()
        if state.load("autosave"):
            self.state = state
            print(f"{GREEN}读取存档成功！{RESET}")
            self.current_menu = self.MENU_MAIN
        else:
            self.current_menu = self.MENU_CHAR_CREATE
            self.state = state

        while self.running:
            try:
                if self.current_menu == self.MENU_CHAR_CREATE:
                    self._char_create()
                elif self.current_menu == self.MENU_COMBAT:
                    self._combat_loop()
                else:
                    self._main_loop()
            except KeyboardInterrupt:
                print(f"\n{YELLOW}保存并退出…{RESET}")
                if self.state and self.state.game_started:
                    self.state.save("autosave")
                    print("存档已保存。")
                self.running = False
            except EOFError:
                self.running = False

    def _char_create(self):
        """Character creation flow."""
        clear_screen()
        header("创造你的角色")

        print(f"""{MAGENTA}
法珞莉丝的声音在你耳边回响……

"告诉我你的名字。你来自何处并不重要，在这里，
 你将拥有全新的开始。承载魅魔之血的你，
 注定不会平凡。"
{RESET}""")

        name = input(f"{BOLD}你的名字：{RESET}").strip()
        if not name:
            name = "旅人"

        print(f"\n{BOLD}你的年龄（必须 18 岁或以上）：{RESET}")
        try:
            age = int(input("> ").strip())
            if age < 18:
                print(f"{RED}对不起，你必须年满 18 岁才能开始这段旅程。{RESET}")
                input("按回车键重试…")
                return
        except ValueError:
            age = 20

        print(f"\n{BOLD}选择你的种族：{RESET}")
        for race_id, race_info in RACES.items():
            mods_str = ", ".join(
                f"{ATTRIBUTE_LABELS.get(k, k)}{v:+d}"
                for k, v in race_info["mods"].items()
            )
            print(f"  [{race_info['name']}] {mods_str} | {race_info['desc']}")

        race_choice = input("\n> ").strip()
        race = "human"
        for r_id, r_info in RACES.items():
            if race_choice in (r_id, r_info["name"]) or race_choice[:2] in r_info["name"]:
                race = r_id
                break

        print(f"\n{BOLD}分配 8 点属性{RESET}")
        print("先输入属性编号，再输入要投入的点数。")

        # Create character
        self.state.new_game(name, age, race)

        c = self.state.character
        points_left = c.attr_points
        allocated = {key: 10 for key, _label in ATTRIBUTE_OPTIONS}

        while points_left > 0:
            print("\n当前属性：")
            for index, (attr, label) in enumerate(ATTRIBUTE_OPTIONS, start=1):
                mod = (allocated[attr] - 10) // 2
                mod_str = f"+{mod}" if mod >= 0 else str(mod)
                print(f"  [{index}] {label}：{allocated[attr]}（修正 {mod_str}）")
            print(f"\n剩余点数：{GREEN}{points_left}{RESET}")

            attr = parse_attribute_choice(input("选择属性编号 > "))
            if attr is None:
                print(f"{RED}请输入 1～6 的属性编号。{RESET}")
                continue

            try:
                pts = int(input(f"给{ATTRIBUTE_LABELS[attr]}投入点数 > ").strip())
            except ValueError:
                print(f"{RED}点数必须是数字。{RESET}")
                continue
            if pts < 1 or pts > points_left:
                print(f"{RED}请输入 1～{points_left} 之间的点数。{RESET}")
                continue
            if allocated[attr] + pts > 16:
                print(f"{RED}单项属性分配前最高 16。{RESET}")
                continue
            allocated[attr] += pts
            points_left -= pts

        # Set final attributes
        for attr, val in allocated.items():
            diff = val - 10
            if diff > 0:
                for _ in range(diff):
                    err = self.state.do_distribute_attr(attr)
                    if "error" in err:
                        break

        # Finalize
        c.max_hp = c._calc_max_hp()
        c.max_mp = c._calc_max_mp()
        c.hp = c.max_hp
        c.mp = c.max_mp
        c.energy = c.max_energy

        # Initialize quests (now uses V2)
        self.state.quests.initialize(self.state.world_facts)

        # Show intro
        self.state.game_phase = "intro"
        show_intro()
        input(f"{DIM}按回车键继续……{RESET}")

        self.state.add_event("intro", f"{name}在微风村的旅店醒来，开始了新的冒险")
        self.state.save("autosave")
        self.current_menu = self.MENU_MAIN

    def _main_loop(self):
        """Main open-world menu loop."""
        self.state.game_phase = "open_world"
        clear_screen()
        show_character_status(self.state)  # brief
        show_location(self.state)

        print(f"\n{BOLD}菜单{RESET}")
        print(f"  [1] 探索当前区域    [2] 旅行           [3] 商店")
        print(f"  [4] 装备            [5] 技能           [6] 任务")
        loc = self.state.current_location
        row7 = ""
        if "inn" in loc.facilities:
            row7 = "  [7] 旅店"
        elif "camp" in loc.facilities:
            row7 = "  [7] 露宿"
        brothel_avail = ("brothel" in loc.facilities and self.state.time.is_in_range(18, 0, 2, 0))
        street_avail = self.state.time.is_in_range(20, 0, 4, 0)
        row8 = ""
        if (brothel_avail or street_avail):
            if self.state.content_mode != "off":
                row8 = "  [8] 接客服务"
            else:
                row8 = f"  {DIM}[8] 接客服务{RESET}"
        elif self.state.content_mode != "off":
            row8 = f"  {DIM}[8] 接客服务（不在营业时间）{RESET}"
        if row7 or row8:
            print(f"{row7}{' ' * (24 - len(row7))}{row8}" if row7 and row8 else (row7 or row8))
        print(f"  [C] 角色状态     [X] 使用物品   [B] 打开背包")
        print(f"  [T] 交谈            [Q] 保存退出[/settings] 隐藏设置")

        cmd = input(f"\n{BOLD}> {RESET}").strip().lower()

        if cmd.startswith("/settings"):
            self._do_settings_command(cmd)
        elif cmd == "1":
            self._do_search()
        elif cmd == "2":
            self._do_travel()
        elif cmd == "3":
            self._do_shop()
        elif cmd == "4":
            self._do_inventory_menu()
        elif cmd == "5":
            show_skills(self.state)
            input(f"{DIM}按回车键返回……{RESET}")
        elif cmd == "6":
            self._do_quest_menu()
        elif cmd == "7":
            self._do_rest_menu()
        elif cmd == "8":
            if self.state.content_mode == "off":
                # Offer to enable on first use
                print(f"\n{self.state.time.time_period()} {self.state.time.hour}:{self.state.time.minute_of_hour:02d}")
                brothel_avail = ("brothel" in loc.facilities and self.state.time.is_in_range(18, 0, 2, 0))
                street_avail = self.state.time.is_in_range(20, 0, 4, 0)
                if not brothel_avail and not street_avail:
                    print(f"{YELLOW}接客服务当前不在营业时间。风俗店 18:00-02:00，街头 20:00-04:00。{RESET}")
                else:
                    print(f"{DIM}内容模式已关闭。是否开启？（输入 /settings nsfw fade_to_black 来启用）{RESET}")
                input(f"\n{DIM}按回车键返回……{RESET}")
            else:
                self._do_brothel_menu()
        elif cmd == "c":
            show_character_status(self.state, full=True)
            input(f"\n{DIM}按回车键返回……{RESET}")
        elif cmd == "x":
            self._do_use_item()
        elif cmd == "b":
            self._do_backpack()
        elif cmd == "t":
            self._run_dialogue_target_menu()
        elif cmd == "q":
            self.state.save("autosave")
            print(f"{GREEN}游戏已保存。再见！{RESET}")
            self.running = False
        elif cmd.startswith("/talk"):
            # Hidden backward compatibility; all dialogue uses the new T flow.
            self._run_dialogue_target_menu()
        elif cmd.startswith("/"):
            self._do_settings_command(cmd)

    def _do_settings_command(self, command: str):
        """Hidden settings command. Controls NSFW content mode and AI mode."""
        parts = command.split()

        # /settings ai ...
        if len(parts) >= 3 and parts[1] == "ai":
            self._settings_ai(parts[2])
            return

        # /settings nsfw ...
        if len(parts) >= 3 and parts[1] == "nsfw":
            requested = parts[2]
            aliases = {
                "off": "off", "0": "off",
                "fade": "fade_to_black", "fade_to_black": "fade_to_black",
                "on": "fade_to_black", "1": "fade_to_black",
                "explicit": "explicit", "r18g": "explicit",
                "3": "explicit",
            }
            mode = aliases.get(requested)
            if mode is None:
                error_msg("未知 NSFW 模式。可用值：off / fade_to_black / explicit")
                input(f"\n{DIM}按回车键返回……{RESET}")
                return
            self.state.content_mode = mode
            self.state.save("autosave")
            label = "关闭" if mode == "off" else ("直白（explicit）" if mode == "explicit" else "淡出（fade_to_black）")
            success(f"NSFW 模式已设为：{label}")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        # /settings (interactive)
        clear_screen()
        header("隐藏设置")
        nsfw_label = "关闭" if self.state.content_mode == "off" else ("直白（explicit）" if self.state.content_mode == "explicit" else "淡出（fade_to_black）")
        ai_label = self.state.ai_mode
        print(f"NSFW 模式：{BOLD}{nsfw_label}{RESET}")
        print(f"AI 模式：  {BOLD}{ai_label}{RESET}\n")
        print("  [1] NSFW off — 隐藏接客入口和相关内容")
        print("  [2] NSFW fade_to_black — 开启非露骨淡出叙事")
        print("  [3] NSFW explicit — 完全直白不掩饰的 R18G 模式")
        print("  [3] AI off — 显示引擎原始文本")
        print("  [4] AI template — 使用本地模板叙事（离线）")
        print("  [5] AI online — 在线 AI 叙事（联网，失败时回退模板）")
        print("  [Q] 返回")

        choice = input(f"\n{BOLD}> {RESET}").strip().lower()
        if choice in ("1", "off"):
            self.state.content_mode = "off"
        elif choice in ("2", "fade", "fade_to_black", "on"):
            self.state.content_mode = "fade_to_black"
        elif choice in ("3", "explicit", "r18g"):
            self.state.content_mode = "explicit"
        elif choice == "3":
            self._settings_ai("off")
            return
        elif choice == "4":
            self._settings_ai("template")
            return
        elif choice == "5":
            self._settings_ai("online")
            return
        else:
            return

        self.state.save("autosave")
        label = "关闭" if self.state.content_mode == "off" else ("直白（explicit）" if self.state.content_mode == "explicit" else "淡出（fade_to_black）")
        success(f"NSFW 模式已设为：{label}")
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _settings_ai(self, mode: str):
        """Handle AI mode setting."""
        valid = {"off": "off", "0": "off", "template": "template", "tpl": "template",
                 "online": "online", "on": "online", "1": "online",
                 "status": "status"}
        resolved = valid.get(mode)
        if resolved == "status":
            print(f"当前 AI 模式：{self.state.ai_mode}")
            if self.state.ai_service:
                svc = self.state.ai_service
                availability = "可用" if svc.online_available else "不可用（未配置 DEEPSEEK_API_KEY）"
                print(f"Provider：{svc.provider_label}")
                print(f"在线状态：{availability}")
                source = getattr(svc.provider, "credential_source", "unconfigured")
                print(f"凭据来源：{source}")
                if svc.last_error_type:
                    print(f"最近错误类型：{svc.last_error_type}")
                print(f"连续失败：{svc._consecutive_failures}/{svc.MAX_CONSECUTIVE_FAILURES}")
                if not svc._circuit_closed():
                    remaining = int(svc._circuit_open_until - __import__('time').time())
                    print(f"{YELLOW}熔断中，剩余 {max(0, remaining)} 秒{RESET}")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return
        if resolved is None:
            error_msg("未知 AI 模式。可用值：off / template / online / status")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        if resolved == "online" and (
                not self.state.ai_service or not self.state.ai_service.online_available):
            error_msg("在线 AI 不可用：请先在启动游戏的环境中设置 DEEPSEEK_API_KEY。")
            print("PowerShell 当前窗口示例：$env:DEEPSEEK_API_KEY=\"你的密钥\"")
            print("默认模型：deepseek-v4-flash；可用 DEEPSEEK_MODEL 覆盖。")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        # Online requires confirmation first time
        if resolved == "online" and self.state.ai_mode != "online":
            print(f"\n{YELLOW}在线 AI 会向远程服务器发送经过筛选的游戏事件和场景信息。")
            print("不会发送完整存档、角色具体数值或个人信息。")
            print("AI 失败或断网时会自动回退到本地模板。{RESET}")
            confirm = input(f"\n确认开启在线 AI？(y/N) > ").strip().lower()
            if confirm != "y":
                return
            self.state.ai_consent_shown = True

        self.state.ai_mode = resolved
        if self.state.ai_service:
            self.state.ai_service.set_mode(resolved)
        self.state.save("autosave")
        success(f"AI 模式已设为：{resolved}")
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_npc_talk(self, command: str):
        """Deprecated compatibility shim; routes to the unified T menu."""
        return self._run_dialogue_target_menu()

    def _do_npc_dialogue(self, npc: dict, topic: str):
        """Execute an NPC dialogue topic."""
        c = self.state.character
        town_id = self.state.current_location.id
        lewd_val = self.state.get_town_lewdness(town_id)
        lewd_tier = GameState.lewdness_tier(lewd_val)
        fame = c.village_reputation

        # --- Deterministic answer (always shown first) ---
        if topic == "greeting":
            if lewd_val >= 50 and "knows_local_fame" in npc.get("knowledge_tags", []):
                text = f"「{lewd_tier}的冒险者啊。」{npc['name']}意味深长地看了你一眼。"
            elif fame >= 30 and "knows_local_fame" in npc.get("knowledge_tags", []):
                text = f"「你可是我们这里小有名气的冒险者了。」{npc['name']}微笑着打招呼。"
            elif fame >= 10 and "knows_local_fame" in npc.get("knowledge_tags", []):
                text = f"「哦，你就是那位新来的冒险者吧？」{npc['name']}打量着你。"
            else:
                text = f"「欢迎。」{npc['name']}点点头。"
        elif topic == "local_rumor":
            text = f"「最近的传闻？村子外的低语森林里似乎有些不对劲……」{npc['name']}若有所思地说道。"
        elif topic == "quest_info":
            text = f"「想接任务的话，公会就在那边。」{npc['name']}指了指方向。"
        elif topic == "rest_info":
            text = f"「住宿 5 银，用餐 2 银。保证舒适。」{npc['name']}熟练地介绍。"
        elif topic == "service_info":
            if lewd_val >= 30:
                text = f"「老顾客了，都知道规矩。」{npc['name']}低声说道。"
            else:
                text = f"「我们这里的服务嘛……都很专业。放心，绝对保密。」{npc['name']}低声说道。"
        elif topic == "companion_talk":
            aff = self.state.companion.affection
            if aff >= 70:
                text = f"莉莉抬头看你：{'「和你在一起的每一天都很珍贵。」'}"
            elif aff >= 50:
                text = f"莉莉微笑道：{'「有什么需要我帮忙的吗？我会全力支援的。」'}"
            else:
                text = f"莉莉轻声说道：{'「我会努力帮上忙的。」'}"
        elif topic == "quest_hint":
            text = f"「遗迹的钥匙据说在低语森林深处。找到它，山丘遗迹的大门就能打开了。」{npc['name']}激动地翻着笔记。"
        else:
            text = f"{npc['name']}：我不知道你在说什么……"

        # Show deterministic result first
        print(f"\n{CYAN}{text}{RESET}")

        # Try AI enhancement if online
        if self.state.ai_mode == "online" and self.state.ai_service:
            try:
                result = self.state.ai_service.narrate_npc_with_topic(
                    self.state, npc, topic, lewd_val, lewd_tier, [text])
                if result and result.safe and result.source == "ai":
                    print(f"{DIM}{result.text}{RESET}")
            except Exception as e:
                pass  # Fall back to template only

        input(f"\n{DIM}按回车键继续……{RESET}")

    def _do_search(self):
        options = self.state.get_search_options(include_completed=True)
        search_point_id = None
        if len(options) > 1:
            clear_screen()
            header("探索当前区域")
            for i, option in enumerate(options):
                done = f" {DIM}（已完成）{RESET}" if option.get("completed") else ""
                print(
                    f"  [{i+1}] {option['description']} "
                    f"（{option['attribute']} DC {option['dc']}）{done}"
                )
            cmd = input(f"\n{BOLD}> {RESET}").strip()
            if not cmd.isdigit() or not (0 <= int(cmd) - 1 < len(options)):
                error_msg("无效的搜索点选择")
                input(f"\n{DIM}按回车键返回……{RESET}")
                return
            search_point_id = options[int(cmd) - 1]["id"]
        elif len(options) == 1:
            search_point_id = options[0]["id"]

        result = self.state.do_search(search_point_id)
        if "error" in result:
            error_msg(result["error"])
        else:
            if result.get("success"):
                success(result["message"])
            else:
                print(result["message"])
            if result.get("reward"):
                reward = result["reward"]
                for gained in reward.get("items", []):
                    item_id = gained["item_id"]
                    item_def = ITEMS.get(item_id, {})
                    success(f"获得了 {item_def.get('name', item_id)} ×{gained['quantity']}！")
                for message in reward.get("messages", []):
                    print(f"  {message}")
                for qa in reward.get("quest_advances", []):
                    self.state.quests.advance_quest_stage(
                        qa["quest_id"], qa["stage_id"],
                        game_minute=self.state.time.minute,
                    )

            if result.get("trigger_boss"):
                print(f"\n{RED}祭坛开始震动……遗迹守卫苏醒了！{RESET}")
                input(f"{DIM}按回车键准备战斗……{RESET}")
                enemy_id = result.get("boss_enemy_id")
                if enemy_id:
                    self._start_combat([enemy_id])
                else:
                    self._start_combat_boss()
            elif result.get("encounter_enemy"):
                enemy_id = result["encounter_enemy"]
                enemy_name = ENEMIES.get(enemy_id, {}).get("name", enemy_id)
                print(f"\n{RED}搜索时遭遇了 {enemy_name}！{RESET}")
                input(f"{DIM}按回车键进入战斗……{RESET}")
                self._start_combat([enemy_id])

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_travel(self):
        clear_screen()
        header("旅行")
        show_location(self.state, show_routes=True)
        connections = self.state.map.get_connections(self.state.character)
        if not connections:
            print("没有可前往的地点")
        else:
            for i, conn in enumerate(connections):
                lock = f" {DIM}[锁定：{conn['lock_reason']}]{RESET}" if conn.get("locked") else ""
                print(
                    f"  [{i+1}] {conn['direction']} → {conn['name']} "
                    f"（{conn['minutes']}分钟 / 精力{conn['energy_cost']} / "
                    f"危险{conn['danger']} / 推荐Lv.{conn['recommended_level']}）{lock}"
                )

        cmd = input(f"\n{BOLD}> {RESET}").strip()
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(connections):
                dest = connections[idx]["location_id"]
                result = self.state.do_travel(dest)
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])
                    if result.get("has_encounter") and result.get("encounter_enemy"):
                        enemy_id = result["encounter_enemy"]
                        enemy_name = ENEMIES.get(enemy_id, {}).get("name", enemy_id)
                        print(f"\n{RED}遭遇了 {enemy_name}！{RESET}")
                        input(f"{DIM}按回车键进入战斗……{RESET}")
                        self._start_combat([enemy_id])
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_shop(self):
        while True:
            clear_screen()
            show_shop(self.state)
            cmd = input(f"\n{BOLD}> {RESET}").strip().lower()

            if cmd == "q":
                break
            elif cmd == "s":
                self._do_sell_menu()
                break
            elif cmd.isdigit():
                # Buy item — same list as show_shop
                loc_id = self.state.current_location.id
                shop_items = SHOP_INVENTORIES.get(loc_id, list(ITEMS.keys()))
                items_list = [(k, v) for k, v in ITEMS.items()
                              if k in shop_items
                              and v.get("buy_price", 0) > 0
                              and v.get("type") != "quest"]
                idx = int(cmd) - 1
                if 0 <= idx < len(items_list):
                    item_id = items_list[idx][0]
                    item = items_list[idx][1]
                    print(f"\n购买 {item['name']}？输入数量：")
                    qty_str = input("> ").strip()
                    try:
                        qty = int(qty_str)
                        if qty <= 0:
                            qty = 1
                    except:
                        qty = 1
                    result = self.state.do_buy(item_id, qty)
                    if "error" in result:
                        error_msg(result["error"])
                    else:
                        success(result["message"])
                    input(f"\n{DIM}按回车键返回……{RESET}")
            else:
                break

    def _do_sell_menu(self):
        clear_screen()
        header("出售物品")
        c = self.state.character
        if not c.inventory:
            print(f"{DIM}背包中没有可出售的物品{RESET}")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        for i, entry in enumerate(c.inventory):
            item_def = ITEMS.get(entry["id"], {})
            if item_def.get("type") == "quest":
                print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']} {DIM}(不可出售){RESET}")
            else:
                sell_price = item_def.get("sell_price", item_def.get("buy_price", 0))
                if sell_price == 0:
                    sell_price = item_def.get("buy_price", 0) // 2
                actual = round(sell_price * 0.5 * entry["qty"])
                print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']} → {format_money(actual)}")

        cmd = input(f"\n{BOLD}> {RESET}").strip()
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(c.inventory):
                entry = c.inventory[idx]
                result = self.state.do_sell(entry["id"], entry["qty"])
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_inventory_menu(self):
        """装备栏。"""
        while True:
            clear_screen()
            show_equipment_only(self.state)
            print(f"  [E] 装备  [D] 卸下  [Q] 返回")
            cmd = input(f"\n{BOLD}> {RESET}").strip().lower()
            if cmd == "q":
                return
            elif cmd == "e":
                self._do_equip_menu()
            elif cmd == "d":
                self._do_unequip_menu()
                self.state.save("autosave")
                input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_unequip_menu(self):
        """卸下装备。"""
        print(f"  输入序号卸下（1-4）：")
        cmd = input(f"> ").strip()
        if cmd.isdigit():
            idx = int(cmd)
            if 1 <= idx <= 4:
                slot = ["weapon", "armor", "offhand", "accessory"][idx - 1]
                result = self.state.do_unequip(slot)
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])

    def _do_backpack(self):
        """背包界面。"""
        clear_screen()
        header("背包")
        c = self.state.character
        if not c.inventory:
            print(f"{DIM}空空如也{RESET}")
        else:
            for i, entry in enumerate(c.inventory):
                item_def = ITEMS.get(entry["id"], {})
                print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']}  {DIM}{item_def.get('desc', '')}{RESET}")
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_equip_menu(self):
        clear_screen()
        show_equipment_only(self.state)
        c = self.state.character
        # List backpack items that can be equipped
        equippable = [e for e in c.inventory if ITEMS.get(e["id"], {}).get("slot")]
        if equippable:
            print(f"\n  {BOLD}背包中的装备：{RESET}")
            for i, entry in enumerate(equippable, 1):
                item_def = ITEMS.get(entry["id"], {})
                slot_name = {"weapon": "武器", "armor": "护甲", "offhand": "副手", "accessory": "饰品"}.get(
                    item_def.get("slot", ""), item_def.get("slot", ""))
                print(f"  [{i}] [{slot_name}] {item_def.get('name', entry['id'])} ×{entry['qty']}  {DIM}{item_def.get('desc', '')}{RESET}")
        print(f"\n{BOLD}输入序号装备物品：{RESET}")

        cmd = input(f"\n> ").strip()
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(equippable):
                entry = equippable[idx]
                item_id = entry["id"]
                item = ITEMS.get(item_id, {})
                slot = item.get("slot")
                if not slot:
                    error_msg("此物品不可装备")
                else:
                    result = self.state.do_equip(item_id, slot)
                    if "error" in result:
                        error_msg(result["error"])
                    else:
                        success(result["message"])
        elif cmd in ("weapon", "armor", "offhand", "accessory"):
            result = self.state.do_unequip(cmd)
            if "error" in result:
                error_msg(result["error"])
            else:
                success(result["message"])

        self.state.save("autosave")
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_use_item(self):
        clear_screen()
        header("使用物品")
        c = self.state.character
        consumables = [e for e in c.inventory if ITEMS.get(e["id"], {}).get("type") == "consumable"]
        if not consumables:
            print(f"{DIM}没有可使用的消耗品{RESET}")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        for i, entry in enumerate(consumables):
            item_def = ITEMS.get(entry["id"], {})
            print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']} — {item_def.get('desc', '')}")

        cmd = input(f"\n{BOLD}> {RESET}").strip()
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(consumables):
                item_id = consumables[idx]["id"]
                result = self.state.do_use_item(item_id)
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])
                    self.state.save("autosave")

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_rest_menu(self):
        clear_screen()
        header("休息与恢复")
        loc = self.state.current_location

        # Build ordered service list: display index = list index + 1
        options = []
        if "inn" in loc.facilities:
            options.append(("rest_inn", "旅店住宿 — 5银，恢复全部（至次日08:00）"))
            options.append(("eat_meal", "用餐 — 2银，HP+2、精力+10（30分钟）"))
            options.append(("rest_until_night", "点一杯啤酒 — 1银，消磨至夜晚"))
        if "camp" in loc.facilities:
            prefix = 3 if options else 1
            options.append(("rest_camp", "露宿过夜 — 免费，恢复50% HP/MP，精力+60（至次日06:00）"))
        options.append(("rest_sit", "静坐 — 免费，精力+5（30分钟）"))
        if loc.danger > 0:
            options.append(("rest_roadside", "路边休息 — 免费，HP/MP 10%，精力+15（60分钟）"))

        for i, (svc_id, label) in enumerate(options):
            print(f"  [{i+1}] {label}")
        print(f"  [Q] 返回")

        cmd = input(f"\n{BOLD}> {RESET}").strip().lower()
        if cmd == "q":
            return
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(options):
                svc_id = options[idx][0]
                if svc_id == "rest_until_night":
                    result = self.state.do_rest_until_night()
                else:
                    result = self.state.do_rest(svc_id)
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])
                    self.state.save("autosave")
                    if result.get("risk_event") == "encounter":
                        enemies = loc.enemies if loc.enemies else ["forest_wolf"]
                        enemy_id = enemies[self.state.rng.roll_d20() % len(enemies)]
                        print(f"\n{RED}夜间遭遇！{RESET}")
                        input(f"{DIM}按回车键进入战斗……{RESET}")
                        self._start_combat([enemy_id])

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_rest_until_night(self):
        """Fast-forward to night at the inn."""
        result = self.state.do_rest_until_night()
        if "error" in result:
            error_msg(result["error"])
        else:
            success(result["message"])
            self.state.save("autosave")
        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_brothel_menu(self):
        if self.state.content_mode == "off":
            warn("NSFW 模式已关闭。可使用隐藏命令 /settings 修改。")
            input(f"\n{DIM}按回车键返回……{RESET}")
            return

        clear_screen()
        show_brothel_menu(self.state)

        svc_list = []
        loc = self.state.current_location
        t = self.state.time

        if "brothel" in loc.facilities and t.is_in_range(18, 0, 2, 0):
            svc_list = ["brothel_drink", "brothel_service"]
        if t.is_in_range(20, 0, 4, 0):
            svc_list += ["street_oral", "street_full"]

        # Filter by energy
        svc_list = [s for s in svc_list if self.state.character.energy >= SERVICES[s].get("required_energy", 0)]

        cmd = input(f"\n{BOLD}> {RESET}").strip().lower()
        if cmd.isdigit():
            idx = int(cmd) - 1
            if 0 <= idx < len(svc_list):
                result = self.state.do_brothel(svc_list[idx])
                if "error" in result:
                    error_msg(result["error"])
                else:
                    success(result["message"])
                    self.state.save("autosave")

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _do_quest_menu(self):
        clear_screen()
        show_quests(self.state)

        qm = self.state.quests

        # Available quests to accept
        available = qm.get_available_quests(self.state.current_location.id, self.state.character.level)
        print(f"\n{BOLD}操作：{RESET}")
        for i, q in enumerate(available):
            print(f"  [A{i+1}] 接取任务：{q['name']}")

        # Completable quests (V2: "ready" flag)
        completable = [q for q in qm.get_active_quests() if q.get("ready")]
        for i, q in enumerate(completable):
            print(f"  [C{i+1}] 交付任务：{q['name']}")

        print(f"  [Q] 返回")
        cmd = input(f"\n{BOLD}> {RESET}").strip().lower()

        if cmd.startswith("a"):
            try:
                idx = int(cmd[1:]) - 1
                if 0 <= idx < len(available):
                    result = self.state.do_accept_quest(available[idx]["id"])
                    if "error" in result:
                        error_msg(result["error"])
                    else:
                        success(f"接取任务：{available[idx]['name']}")
            except:
                pass
        elif cmd.startswith("c"):
            try:
                idx = int(cmd[1:]) - 1
                if 0 <= idx < len(completable):
                    result = self.state.do_complete_quest(completable[idx]["id"])
                    if "error" in result:
                        error_msg(result["error"])
                    else:
                        success(f"完成任务：{result['name']}！获得 {result.get('exp',0)} EXP、{format_money(result.get('money', 0))}")
                        if result.get("levels_gained"):
                            for lv in result["levels_gained"]:
                                success(f"升级！等级 {lv}")
            except:
                pass

        input(f"\n{DIM}按回车键返回……{RESET}")

    def _start_combat(self, enemy_ids: list[str]):
        """Start a combat encounter."""
        self.state.start_combat(enemy_ids)
        self.current_menu = self.MENU_COMBAT
        self.state.save("autosave")

    def _start_combat_boss(self):
        """Start boss combat."""
        self._start_combat(["ruin_guardian"])

    def _combat_loop(self):
        """Combat turn loop."""
        cbt = self.state.combat
        if not cbt or cbt.combat_over:
            self.current_menu = self.MENU_MAIN
            return

        show_combat_ui(self.state)

        if cbt.is_player_turn():
            cmd = input(f"\n{BOLD}行动 > {RESET}").strip().lower()

            if cmd == "a":
                # Basic attack
                enemies = cbt.all_enemies_alive
                if len(enemies) > 1:
                    print("选择目标：")
                    for i, e in enumerate(enemies):
                        print(f"  [{i+1}] {e.name}")
                    tgt = input("> ").strip()
                    try:
                        tgt_idx = int(tgt) - 1
                        if tgt_idx < 0 or tgt_idx >= len(enemies):
                            tgt_idx = 0
                    except:
                        tgt_idx = 0
                else:
                    tgt_idx = 0
                result = self.state.do_combat_action("attack", target_idx=tgt_idx)

            elif cmd == "d":
                result = self.state.do_combat_action("defend")

            elif cmd.startswith("s"):
                # Skill selection
                available = self.state.skills.get_available_skills(self.state.character)
                if len(cmd) > 1:
                    try:
                        idx = int(cmd[1:]) - 1
                        if 0 <= idx < len(available):
                            skill = available[idx]
                            enemies = cbt.all_enemies_alive
                            tgt_idx = 0
                            if skill.get("target") == "enemy" and len(enemies) > 1:
                                for i, e in enumerate(enemies):
                                    print(f"  [{i+1}] {e.name}")
                                tgt = input("> ").strip()
                                try:
                                    tgt_idx = int(tgt) - 1
                                except:
                                    tgt_idx = 0
                            result = self.state.do_combat_action("skill", skill_id=skill["id"],
                                                                 target_idx=tgt_idx)
                        else:
                            return
                    except:
                        return
                else:
                    for i, skill in enumerate(available):
                        if skill["id"] not in ("basic_attack", "defend"):
                            print(f"  输入 [S{i+1}]{skill['name']}")
                    return

            elif cmd == "i":
                # Item menu
                consumables = [e for e in self.state.character.inventory
                               if ITEMS.get(e["id"], {}).get("type") == "consumable"
                               and not ITEMS.get(e["id"], {}).get("noncombat_only")]
                if not consumables:
                    print("没有可在战斗中使用的物品")
                    return
                for i, entry in enumerate(consumables):
                    item_def = ITEMS.get(entry["id"], {})
                    print(f"  [{i+1}] {item_def.get('name', entry['id'])} ×{entry['qty']}")
                tgt = input("> ").strip()
                try:
                    idx = int(tgt) - 1
                    if 0 <= idx < len(consumables):
                        result = self.state.do_combat_action("item", item_id=consumables[idx]["id"])
                    else:
                        return
                except:
                    return

            elif cmd == "f":
                result = self.state.do_combat_action("flee")
            else:
                return

            if "error" in result:
                error_msg(result["error"])
                input(f"{DIM}按回车键继续……{RESET}")
            else:
                success(result["message"])
                # AI combat narration (online mode only)
                if self.state.ai_mode == "online" and self.state.ai_service:
                    try:
                        from ..engine.events import DomainEvent
                        evt = DomainEvent(event_type="combat",
                                          description=result["message"],
                                          game_minute=self.state.time.total_minutes,
                                          source_action_id="combat_turn")
                        ai_result = self.state.ai_service.narrate_combat(self.state, evt)
                        if ai_result and ai_result.safe and ai_result.text:
                            print(f"{DIM}{ai_result.text}{RESET}")
                    except Exception:
                        pass  # Fall back to template only
                if result.get("combat_result"):
                    self._handle_combat_result(result["combat_result"])
                    return
                input(f"{DIM}按回车键继续……{RESET}")

        else:
            # Enemy turn
            result = self.state.do_enemy_turn()
            if "error" in result:
                return

            show_combat_ui(self.state)
            print(f"\n{RED}{result['message']}{RESET}")
            if result.get("combat_result"):
                input(f"{DIM}按回车键查看结果……{RESET}")
                self._handle_combat_result(result["combat_result"])
            else:
                input(f"{DIM}按回车键继续……{RESET}")

    def _handle_combat_result(self, result: dict):
        """Display and apply combat results."""
        clear_screen()
        if result.get("defeated"):
            header("战斗失败")
            print(f"{RED}你被击败了……{RESET}")
            money_lost = result.get('money_lost', 0)
            if money_lost > 0:
                print(f"失去 {format_money(money_lost)}")
            print(f"\n{YELLOW}读取最近的检查点存档……{RESET}")
            # Reload from checkpoint
            self.state = GameState()
            if self.state.load("autosave"):
                print(f"{GREEN}已恢复到上次检查点。{RESET}")
            else:
                print(f"{RED}检查点损坏，无法恢复。{RESET}")
                self.running = False
                return
            self.current_menu = self.MENU_MAIN
            input(f"\n{DIM}按回车键继续……{RESET}")
            return

        if result.get("escaped"):
            header("逃跑成功")
            success("你成功脱离了战斗")
            self.current_menu = self.MENU_MAIN
            self.state.save("autosave")
            input(f"\n{DIM}按回车键继续……{RESET}")
            return

        # Victory
        header("战斗胜利！")
        success(f"获得 {result.get('exp', 0)} EXP、{format_money(result.get('money', 0))}")
        if result.get("items"):
            for item_id, qty in result["items"]:
                item_def = ITEMS.get(item_id, {})
                success(f"获得 {item_def.get('name', item_id)} ×{qty}")

        if result.get("levels_gained"):
            for lv in result["levels_gained"]:
                success(f"升级！现在等级 {lv}")

        if result.get("boss_defeated"):
            print(f"\n{MAGENTA}{BOLD}")
            print("法珞莉丝的声音再次在你脑海中响起：")
            print('"你做到了，我的孩子。遗迹守卫已被击败。"')
            print('"这条道路还很长，但你已经证明了自己的价值。"')
            print('"休息吧，前方还有更多挑战在等待着你。"')
            print(f"{RESET}")
            self.state.game_phase = "ending"
            self.state.boss_defeated = True

        # Check quest updates
        self.state.quests.update_objectives_legacy(self.state)
        self.state.save("autosave")
        self.current_menu = self.MENU_MAIN

        input(f"\n{DIM}按回车键继续……{RESET}")


    # ========== DIALOGUE SYSTEM: D06-01~10 ==========

    def _run_dialogue_target_menu(self):
        """D06-01: Dialogue target selection loop. Returns to main menu on Q."""
        while self.running:
            clear_screen()
            header("选择交谈对象")
            loc = self.state.current_location
            print(f"\n当前地点：{loc.name}")

            targets = collect_visible_dialogue_targets(self.state)
            npc_targets = [t for t in targets if t.target_type == "npc"]
            comp_targets = [t for t in targets if t.target_type == "companion"]

            if not npc_targets and not comp_targets:
                print(f"\n  {DIM}当前没有可以交谈的对象{RESET}")
            else:
                if npc_targets:
                    print(f"\n当前地点人物：")
                    offset = 0
                    for i, t in enumerate(npc_targets):
                        print(f"  [{i+1}] {t.display_name}（{t.role_label}）")
                    offset = len(npc_targets)
                else:
                    offset = 0

                if comp_targets:
                    print(f"\n当前搭档：")
                    for i, t in enumerate(comp_targets):
                        print(f"  [{offset+i+1}] {t.display_name}")

            print(f"\n  [Q] 返回")
            choice = input(f"\n{BOLD}选择 > {RESET}").strip()

            if is_dialogue_exit(choice):
                return

            idx, _ = parse_index_choice(choice, len(targets))
            if idx is None:
                error_msg("无效选择，请重新输入")
                input(f"{DIM}按回车键继续……{RESET}")
                continue

            target = targets[idx]
            # Re-validate before entering session
            if not is_dialogue_target_visible(self.state, target.target_id):
                error_msg("目标已不可用")
                input(f"{DIM}按回车键继续……{RESET}")
                continue

            if target.target_type == "npc":
                self._run_npc_topic_session(target.target_id)
            elif target.target_type == "companion":
                self._run_companion_chat_session(target.target_id)

    def _run_companion_chat_session(self, companion_id: str):
        """D06-11~15: Natural language continuous companion chat."""
        if self.state.game_phase == "combat":
            error_msg("战斗状态中无法与搭档交谈")
            input(f"{DIM}按回车键继续……{RESET}")
            return

        import uuid
        from ..ai.memory import update_rolling_summary, extract_memory_candidates
        conversation_id = str(uuid.uuid4())
        recent_turns: list[dict] = []
        summary = None
        unprocessed_turns: list[dict] = []
        known_turn_ids: set[str] = set()
        MAX_RECENT = 8

        # Set companion ID for narrator routing
        self.state._companion_chat_id = companion_id

        # Get companion name
        if companion_id == "lily" and self.state.companion:
            comp_name = self.state.companion.name
        elif companion_id in self.state.companions:
            comp_name = self.state.companions[companion_id].name
        else:
            comp_name = "伙伴"

        clear_screen()
        header(f"与 {comp_name} 交谈")
        print(f"{DIM}直接输入想说的话；输入 Q 结束交谈。{RESET}\n")

        while self.running:
            utterance = input(f"{BOLD}你 > {RESET}").strip()

            if is_dialogue_exit(utterance):
                if unprocessed_turns:
                    candidates = extract_memory_candidates(
                        unprocessed_turns, self.state.current_location.id)
                    if candidates:
                        self.state.companion_memory.propose(
                            candidates, companion_id, self.state.world_revision,
                            valid_turn_ids=known_turn_ids,
                            valid_event_ids={e.id for e in self.state.event_log},
                        )
                return

            if not utterance:
                continue

            player_turn_id = str(uuid.uuid4())
            companion_turn_id = str(uuid.uuid4())
            player_turn = {
                "turn_id": player_turn_id, "conversation_id": conversation_id,
                "role": "玩家", "text": utterance,
            }

            # Call real AI when configured, otherwise deterministic fallback.
            result = self.state.ai_service.narrate_companion_turn(
                self.state, utterance,
                recent_turns=recent_turns,
                conversation_id=conversation_id,
                turn_id=player_turn_id,
                summary=summary,
                memory_store=self.state.companion_memory,
            )

            response_text = result.text if result and result.text else "……"
            print(f"{CYAN}莉莉 > {response_text}{RESET}\n")

            # Only record successful turns in history
            companion_turn = {
                "turn_id": companion_turn_id, "conversation_id": conversation_id,
                "role": "莉莉", "text": response_text,
            }
            recent_turns.extend([player_turn, companion_turn])
            unprocessed_turns.extend([player_turn, companion_turn])
            known_turn_ids.update((player_turn_id, companion_turn_id))
            if len(recent_turns) > MAX_RECENT * 2:
                evicted = recent_turns[:len(recent_turns) - MAX_RECENT * 2]
                recent_turns = recent_turns[-(MAX_RECENT * 2):]
                summary = update_rolling_summary(
                    summary, evicted, conversation_id, companion_id)

            if len(unprocessed_turns) >= 12:
                candidates = extract_memory_candidates(
                    unprocessed_turns, self.state.current_location.id)
                if candidates:
                    self.state.companion_memory.propose(
                        candidates, companion_id, self.state.world_revision,
                        valid_turn_ids=known_turn_ids,
                        valid_event_ids={e.id for e in self.state.event_log},
                    )
                unprocessed_turns = []

        # Do NOT modify GameState

    def _run_npc_topic_session(self, npc_id: str):
        """D06-07~10: Continuous NPC topic session. Q returns to target selection."""
        from ..data.npcs import NPCS
        npc = NPCS.get(npc_id)
        if not npc:
            return

        topic_labels = {
            "greeting": "问候",
            "local_rumor": "打听当地情况",
            "quest_info": "询问已登记任务",
            "rest_info": "询问休息",
            "service_info": "询问服务",
            "companion_talk": "与莉莉交谈",
            "quest_hint": "询问遗迹线索",
        }

        while self.running:
            # Re-validate target still visible
            if not is_dialogue_target_visible(self.state, npc_id):
                return

            clear_screen()
            header(f"与{npc['name']}交谈")

            # Recalculate visible topics each round
            topics = get_visible_topics(self.state, npc)
            if not topics:
                print(f"\n{DIM}当前没有可用话题{RESET}")
            else:
                for i, topic in enumerate(topics):
                    label = topic_labels.get(topic, topic)
                    print(f"  [{i+1}] {label}")

            print(f"\n  [Q] 结束交谈")
            choice = input(f"\n{BOLD}选择 > {RESET}").strip()

            if is_dialogue_exit(choice):
                return

            idx, _ = parse_index_choice(choice, len(topics))
            if idx is None:
                error_msg("无效选择")
                input(f"{DIM}按回车键继续……{RESET}")
                continue

            topic = topics[idx]
            self.state.publish_dialogue_choice(
                npc.get("id", npc_id), topic, choice_id="")
            self._execute_npc_dialogue_turn(npc, topic)
            input(f"\n{DIM}按回车键继续……{RESET}")

    def _execute_npc_dialogue_turn(self, npc: dict, topic: str):
        """Execute one NPC dialogue turn: local answer first, then optional AI."""
        c = self.state.character
        town_id = self.state.current_location.id
        lewd_val = self.state.get_town_lewdness(town_id)
        lewd_tier = GameState.lewdness_tier(lewd_val)
        fame = c.village_reputation

        # Deterministic local answer (always shown first)
        local_text = _npc_local_answer(npc, topic, lewd_val, lewd_tier, fame, self.state)
        print(f"\n{CYAN}{npc['name']}：{local_text}{RESET}")

        # Try AI enhancement if online
        if self.state.ai_mode == "online" and self.state.ai_service:
            try:
                result = self.state.ai_service.narrate_npc_with_topic(
                    self.state, npc, topic, lewd_val, lewd_tier,
                    [local_text],
                )
                if result and result.safe and result.source == "ai":
                    print(f"{DIM}{result.text}{RESET}")
            except Exception:
                pass  # Fall back to template only

# ponytail: role → (lewd_threshold, high_text_template, default_text_template, action)
# 为后续角色做预案：新增角色只需在这里加一行
_NPC_GREETING_BY_ROLE: dict[str, tuple[int | None, str, str, str]] = {
    "brothel_staff": (30,
        "{lewd_tier}……像你这样的好货色，来我这儿干保证比当冒险者赚得多。",
        "嗯……长得好俊啊。有没有兴趣换个行当？",
        "笑着端详你的脸"),
    "innkeeper": (None, "",
        "哎哟，好俊俏的客人！来来来，住店还是吃饭？",
        "眼睛一亮，热情地招呼道"),
    "guild_staff": (None, "",
        "欢迎来到冒险者公会……嗯？",
        "抬头看到你的脸，话语顿了一下"),
    "companion": (None, "",
        "你回来了。",
        "微笑着看向你"),
    "scholar": (None, "",
        "哦，新来的？嗯……",
        "推了推眼镜，目光在你脸上停了停"),
    "quest_giver": (None, "",
        "你就是新来的冒险者？嗯……比传闻中要……咳咳。",
        "打量了你一下"),
    "hidden_npc": (None, "",
        "你……身上的气味有点不一般。",
        "微微皱眉，后退了半步"),
    "faction_representative": (None, "",
        "你就是那个新来的？嗯……",
        "目光锐利地扫过你的脸"),
}

def _npc_local_answer(npc: dict, topic: str,
                          lewd_val: int, lewd_tier: str, fame: int,
                          state: "GameState") -> str:
        """Generate deterministic local answer for an NPC topic."""
        name = npc.get("name", "NPC")
        if topic == "greeting":
            role = npc.get("role", "")
            entry = _NPC_GREETING_BY_ROLE.get(role)
            if entry:
                threshold, high_text, default_text, action = entry
                if threshold is not None and lewd_val >= threshold:
                    return f"「{high_text.format(lewd_tier=lewd_tier)}」{name}{action}。"
                return f"「{default_text.format(lewd_tier=lewd_tier)}」{name}{action}。"
            # Fallback: 无特殊 role 映射的 NPC
            if lewd_val >= 50 and "knows_local_fame" in npc.get("knowledge_tags", []):
                return f"「{lewd_tier}的冒险者啊。」{name}意味深长地看了你一眼。"
            elif fame >= 30 and "knows_local_fame" in npc.get("knowledge_tags", []):
                return f"「你可是我们这里小有名气的冒险者了。」{name}微笑着打招呼。"
            elif fame >= 10 and "knows_local_fame" in npc.get("knowledge_tags", []):
                return f"「哦，你就是那位新来的冒险者吧？」{name}打量着你。"
            else:
                return f"「……」{name}看到你后微微一怔，随即恢复了常色。"
        elif topic == "local_rumor":
            return f"「最近的传闻？村子外的低语森林里似乎有些不对劲……」{name}若有所思地说道。"
        elif topic == "quest_info":
            return f"「想接任务的话，公会就在那边。」{name}指了指方向。"
        elif topic == "rest_info":
            return f"「住宿 5 银，用餐 2 银。保证舒适。」{name}熟练地介绍。"
        elif topic == "service_info":
            if lewd_val >= 30:
                return f"「老顾客了，都知道规矩。」{name}低声说道。"
            else:
                return f"「我们这里的服务嘛……都很专业。放心，绝对保密。」{name}低声说道。"
        elif topic == "companion_talk":
            aff = state.companion.affection
            if aff >= 70:
                return "莉莉抬头看你：「和你在一起的每一天都很珍贵。」"
            elif aff >= 50:
                return "莉莉微笑道：「有什么需要我帮忙的吗？我会全力支援的。」"
            else:
                return "莉莉轻声说道：「我会努力帮上忙的。」"
        elif topic == "quest_hint":
            return f"「遗迹的钥匙据说在低语森林深处。找到它，山丘遗迹的大门就能打开了。」{name}激动地翻着笔记。"
        else:
            return f"{name}：我不知道你在说什么……"


def main():
    """Entry point."""
    game = GameController()
    game.run()


if __name__ == "__main__":
    main()
