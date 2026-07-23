"""Static game data — items, skills, enemies, quests, locations, services."""
from __future__ import annotations

# ============================================================
# ITEMS
# ============================================================
ITEMS = {
    "iron_sword": {
        "id": "iron_sword", "name": "铁剑", "type": "weapon",
        "buy_price": 1000, "slot": "weapon",
        "damage": 2, "hit_bonus": 0,
        "desc": "铁铸长剑。伤害+2",
    },
    "dagger": {
        "id": "dagger", "name": "匕首", "type": "weapon",
        "buy_price": 800, "slot": "weapon",
        "damage": 1, "dex_hit": 1,
        "desc": "轻便短刃。伤害+1、DEX命中+1",
    },
    "magic_wand": {
        "id": "magic_wand", "name": "魔法杖", "type": "weapon",
        "buy_price": 2500, "slot": "weapon",
        "damage": 0, "magic_hit": 1, "magic_dmg": 2,
        "desc": "灌注魔力的短杖。魔法命中+1、伤害+2",
    },
    "leather_armor": {
        "id": "leather_armor", "name": "皮甲", "type": "armor",
        "buy_price": 2000, "slot": "armor",
        "ac": 2,
        "desc": "鞣制皮甲。AC+2",
    },
    "wooden_shield": {
        "id": "wooden_shield", "name": "木盾", "type": "offhand",
        "buy_price": 1500, "slot": "offhand",
        "ac": 1,
        "desc": "橡木圆盾。AC+1",
    },
    "silver_ring": {
        "id": "silver_ring", "name": "银戒指", "type": "accessory",
        "buy_price": 5000, "slot": "accessory",
        "max_mp_bonus": 3,
        "desc": "简素银戒。MP上限+3",
    },
    "potion_hp": {
        "id": "potion_hp", "name": "生命药水", "type": "consumable",
        "buy_price": 500,
        "effect": {"heal_hp": "2d8+3"},
        "desc": "恢复 2d8+3 HP",
    },
    "potion_mp": {
        "id": "potion_mp", "name": "魔力药水", "type": "consumable",
        "buy_price": 800,
        "effect": {"heal_mp": "2d6+2"},
        "desc": "恢复 2d6+2 MP",
    },
    "energy_drink": {
        "id": "energy_drink", "name": "提神饮料", "type": "consumable",
        "buy_price": 500,
        "effect": {"heal_energy": 20},
        "desc": "恢复 20 精力；每日最多使用 2 次",
        "daily_limit": 2,
    },
    "bandage": {
        "id": "bandage", "name": "绷带", "type": "consumable",
        "buy_price": 200,
        "effect": {"heal_hp": "1d6+2"},
        "desc": "非战斗恢复 1d6+2 HP",
        "noncombat_only": True,
    },
    "wolf_pelt": {
        "id": "wolf_pelt", "name": "狼皮", "type": "material",
        "sell_price": 300, "base_value": 300,
        "acquisition_policy": "repeatable", "sellable": True,
        "desc": "出售基准价 3银",
    },
    "ruin_key": {
        "id": "ruin_key", "name": "遗迹钥匙", "type": "quest",
        "buy_price": 0, "sell_price": 0,
        "base_value": 0,
        "acquisition_policy": "unique", "sellable": False,
        "desc": "任务道具，不可出售或丢弃",
    },
    # ── 柔美武器系列：商店有售 ──
    "moon_shadow_fan": {
        "id": "moon_shadow_fan", "name": "月影扇", "type": "weapon",
        "buy_price": 5500, "slot": "weapon",
        "damage": 1, "magic_hit": 2, "magic_dmg": 1,
        "desc": "月光蚕丝织就，合扇为刃。魔法命中+2、伤害+1",
    },
    "butterfly_blades": {
        "id": "butterfly_blades", "name": "蝶刃·银翼", "type": "weapon",
        "buy_price": 4500, "slot": "weapon",
        "damage": 1, "dex_hit": 2,
        "desc": "薄如蝶翼的双刃。伤害+1、DEX命中+2",
    },
    "rapier": {
        "id": "rapier", "name": "细刺剑", "type": "weapon",
        "buy_price": 5000, "slot": "weapon",
        "damage": 2, "dex_hit": 1, "hit_bonus": 1,
        "desc": "纤细如针的刺剑。伤害+2、DEX命中+1、命中+1",
    },
    "chain_blade": {
        "id": "chain_blade", "name": "链刃", "type": "weapon",
        "buy_price": 4000, "slot": "weapon",
        "damage": 1, "dex_hit": 2,
        "desc": "可缠腰间的软刃。伤害+1、DEX命中+2",
    },
    "silk_ribbon": {
        "id": "silk_ribbon", "name": "丝缎带", "type": "weapon",
        "buy_price": 3500, "slot": "weapon",
        "damage": 0, "magic_hit": 1, "magic_dmg": 3,
        "desc": "灌注魔力后锋如刀刃。魔法命中+1、伤害+3",
    },
    # ── 女装防具系列：商店有售 ──
    "plain_skirt": {
        "id": "plain_skirt", "name": "素白和裙", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 1, "evasion": 1, "charm": 0, "sexiness": 1, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "朴素的白色短裙，裙摆勉强能遮住身体。",
    },
    "lace_corset": {
        "id": "lace_corset", "name": "蕾丝束腰", "type": "armor",
        "buy_price": 5000, "slot": "armor",
        "ac": 1, "evasion": 2, "charm": 2, "sexiness": 3, "gender": "female",
        "desc": "黑色蕾丝贴身束腰，勒出一道令人移不开眼的弧线。",
    },
    "cotton_dress": {
        "id": "cotton_dress", "name": "布质长裙", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 2, "evasion": 0, "charm": 0, "sexiness": 1, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "普通棉布长裙，唯一特别的是那开衩。",
    },
    "evening_gown": {
        "id": "evening_gown", "name": "星夜礼裙", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 3, "evasion": 0, "charm": 1, "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "深蓝缎面长裙，像穿着夜色赴死。",
    },
    "open_robe": {
        "id": "open_robe", "name": "镂空法袍", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 1, "evasion": 1, "charm": 1, "magic_dmg": 1,
        "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "腰侧镂空的法袍，施法时泛起微光。",
    },
    "rune_camisole": {
        "id": "rune_camisole", "name": "符文吊带裙", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 1, "evasion": 2, "charm": 2, "magic_dmg": 2,
        "sexiness": 4, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "两条细带挂在肩上，随时会滑落。",
    },
    "skirt_chainmail": {
        "id": "skirt_chainmail", "name": "短裙链甲", "type": "armor",
        "buy_price": 4000, "slot": "armor",
        "ac": 2, "evasion": 1, "charm": 0, "sexiness": 2, "gender": "female",
        "desc": "金属片缝在短裙上，露出一截大腿。",
    },
    "maiden_light_armor": {
        "id": "maiden_light_armor", "name": "少女骑士轻铠", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 3, "evasion": 1, "charm": 0, "sexiness": 3, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "desc": "白与金的轻铠，像童话走错了战场。",
    },
    # ═══════════════════════════════════════════════
    # 商店武器（等级化版本）
    # ═══════════════════════════════════════════════
    # 微风村 Lv 1
    "silk_ribbon_white": {
        "id": "silk_ribbon_white", "name": "丝缎带·白绢", "type": "weapon",
        "buy_price": 150, "slot": "weapon",
        "damage": 0, "magic_hit": 1, "magic_dmg": 3,
        "req_level": 1,
        "desc": "未附魔的素白缎带。魔法命中+1、伤害+3",
    },
    "rapier_training": {
        "id": "rapier_training", "name": "细刺剑·训练用", "type": "weapon",
        "buy_price": 180, "slot": "weapon",
        "damage": 5, "hit_bonus": 1,
        "req_level": 1,
        "desc": "铁匠铺积灰的练习剑。伤害+5、命中+1",
    },
    # 边塞镇 Lv 2-3
    "silk_ribbon_ink": {
        "id": "silk_ribbon_ink", "name": "丝缎带·染墨", "type": "weapon",
        "buy_price": 450, "slot": "weapon",
        "damage": 0, "magic_hit": 1, "magic_dmg": 6,
        "req_level": 2,
        "desc": "染成墨色的升级缎带。魔法命中+1、伤害+6",
    },
    "rapier_iron": {
        "id": "rapier_iron", "name": "细刺剑·铁棘", "type": "weapon",
        "buy_price": 500, "slot": "weapon",
        "damage": 10, "hit_bonus": 2,
        "req_level": 2,
        "desc": "正经刺剑，剑尖淬火。伤害+10、命中+2",
    },
    "moon_fan_paper": {
        "id": "moon_fan_paper", "name": "月影扇·纸面", "type": "weapon",
        "buy_price": 800, "slot": "weapon",
        "damage": 0, "magic_hit": 2, "magic_dmg": 9, "charm": 3,
        "req_level": 3,
        "desc": "纸面竹骨的低配版。魔法命中+2、伤害+9、魅惑+3",
    },
    "butterfly_copper": {
        "id": "butterfly_copper", "name": "蝶刃·铜翼", "type": "weapon",
        "buy_price": 750, "slot": "weapon",
        "damage": 6, "dex_hit": 2, "speed_pct": 5,
        "dual_wield": True,
        "req_level": 3,
        "desc": "铜片打制的练习双刃。伤害+6、DEX命中+2、攻速+5%",
    },
    # 格尔海姆王都 Lv 6-8
    "silk_ribbon_dark": {
        "id": "silk_ribbon_dark", "name": "丝缎带·暗红", "type": "weapon",
        "buy_price": 3200, "slot": "weapon",
        "damage": 0, "magic_hit": 2, "magic_dmg": 18,
        "req_level": 6,
        "desc": "浸过血祭余烬的绸缎。魔法命中+2、伤害+18",
    },
    "rapier_silver": {
        "id": "rapier_silver", "name": "细刺剑·银棘", "type": "weapon",
        "buy_price": 3500, "slot": "weapon",
        "damage": 28, "hit_bonus": 4, "armor_pierce": 3,
        "req_level": 6,
        "desc": "掺银刺剑，对怨灵额外伤害。伤害+28、破甲+3",
    },
    "moon_fan_silver": {
        "id": "moon_fan_silver", "name": "月影扇·银骨", "type": "weapon",
        "buy_price": 4800, "slot": "weapon",
        "damage": 0, "magic_hit": 3, "magic_dmg": 27, "charm": 9,
        "req_level": 7,
        "desc": "银骨真品。魔法命中+3、伤害+27、魅惑+9",
    },
    "butterfly_silver": {
        "id": "butterfly_silver", "name": "蝶刃·银翼", "type": "weapon",
        "buy_price": 4500, "slot": "weapon",
        "damage": 18, "dex_hit": 3, "speed_pct": 12, "crit_pct": 5,
        "dual_wield": True,
        "req_level": 7,
        "desc": "蝶刃标准真品。伤害+18、攻速+12%、会心+5%",
    },
    "chain_blade_iron": {
        "id": "chain_blade_iron", "name": "链刃·铁棘", "type": "weapon",
        "buy_price": 4200, "slot": "weapon",
        "damage": 20, "dex_hit": 2,
        "req_level": 7,
        "desc": "铁质链节淬暗影。伤害+20、DEX命中+2",
    },
    "moon_fan_darksteel": {
        "id": "moon_fan_darksteel", "name": "月影扇·玄铁", "type": "weapon",
        "buy_price": 6200, "slot": "weapon",
        "damage": 0, "magic_hit": 4, "magic_dmg": 34, "charm": 12,
        "req_level": 8,
        "desc": "玄铁高阶版。魔法命中+4、伤害+34、魅惑+12",
    },
    # 阿尔维娅残村 Lv 4-5 特色武器
    "undying_flower_ring": {
        "id": "undying_flower_ring", "name": "不凋花环刃", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 0, "magic_hit": 2, "magic_dmg": 20, "charm": 6, "heal_bonus": 2,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 5,
        "desc": "教堂祭坛下的精灵遗物。魔法伤害+20、魅惑+6、治愈+2",
    },
    # ═══════════════════════════════════════════════
    # 野外独特武器（每件一次获取）
    # ═══════════════════════════════════════════════
    "wind_whisper_dagger": {
        "id": "wind_whisper_dagger", "name": "风吟短匕", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 8, "dex_hit": 1, "speed_pct": 6,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 2,
        "desc": "低语森林精灵哨站中发现的短匕。伤害+8、攻速+6%",
    },
    "sentinel_blade": {
        "id": "sentinel_blade", "name": "哨兵之刃·残光", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 14, "hit_bonus": 2, "holy_dmg": 3,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 3,
        "desc": "遗迹守卫核心中掉落的残光之刃。伤害+14、神圣+3",
    },
    "deserter_blade": {
        "id": "deserter_blade", "name": "逃兵怨刃", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 12, "lifesteal_pct": 2,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 3,
        "desc": "东大道逃兵怨灵遗留的怨恨之刃。伤害+12、吸血+2%",
    },
    "eternal_tear_stinger": {
        "id": "eternal_tear_stinger", "name": "永泣之刺", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 18, "dark_dmg": 2,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 4,
        "desc": "涕泪平原枯井底部的永泣之刺。伤害+18、暗影腐蚀",
    },
    "fortress_scythe": {
        "id": "fortress_scythe", "name": "破关巨镰", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 32, "armor_pierce": 5, "two_handed": True,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 5,
        "desc": "铁之要塞刑具室的沉重巨镰。伤害+32、破甲+5（双手）",
    },
    "mirror_phantom": {
        "id": "mirror_phantom", "name": "镜中幻影", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 0, "magic_hit": 3, "magic_dmg": 24,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 7,
        "desc": "镜湖试炼中战胜心魔后获得。魔法伤害+24、分身",
    },
    "general_broken_sword": {
        "id": "general_broken_sword", "name": "将军的断剑", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 40, "fear_on_hit": True,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 8,
        "desc": "战场遗址将军胸口拔出的断剑。伤害+40、恐惧攻击",
    },
    "memory_wing": {
        "id": "memory_wing", "name": "追忆之翼", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 24, "dex_hit": 3, "speed_pct": 8, "dodge_pct": 10,
        "dual_wield": True,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 8,
        "desc": "精灵长者赠予的蝶刃变体。伤害+24、回避+10%",
    },
    "flesh_devourer_blade": {
        "id": "flesh_devourer_blade", "name": "血肉噬骨刃", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 50, "lifesteal_pct": 10,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 9,
        "desc": "血肉之窟深处拔出的魔刃。伤害+50、击杀恢复10%HP",
    },
    "elf_last_moonlight": {
        "id": "elf_last_moonlight", "name": "精灵最后的月光", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 0, "magic_hit": 5, "magic_dmg": 55, "charm": 18,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 10,
        "desc": "月光井中的月影扇究极体。魔法伤害+55、魅惑+18",
    },
    "new_birth_branch": {
        "id": "new_birth_branch", "name": "新生之枝", "type": "weapon",
        "buy_price": 0, "slot": "weapon",
        "damage": 20, "magic_hit": 3, "magic_dmg": 30, "holy_dmg": 15,
        "all_stats_pct": 15,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 10,
        "desc": "世界树新芽长成时折下的圣枝。全属性+15%、净化之力",
    },
    # ═══════════════════════════════════════════════
    # 野外独特防具
    # ═══════════════════════════════════════════════
    "elven_remnant_garb": {
        "id": "elven_remnant_garb", "name": "精灵遗存轻纱", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 3, "evasion": 12, "charm": 2, "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 2,
        "desc": "低语森林树洞中发现的精灵遗物。闪避+12%、魔物亲和",
    },
    "sentinel_armor": {
        "id": "sentinel_armor", "name": "哨兵残甲", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 12, "evasion": 2, "sexiness": 1, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 3,
        "desc": "遗迹守卫掉落的残破护甲。护甲+12、机关减伤",
    },
    "iron_march_armor": {
        "id": "iron_march_armor", "name": "铁血行军甲", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 18, "evasion": 4, "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 5,
        "desc": "铁之要塞军械库中的行军甲。护甲+18、流血抗性",
    },
    "eternal_tear_veil": {
        "id": "eternal_tear_veil", "name": "永泣怨灵纱", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 5, "evasion": 15, "charm": 5, "sexiness": 3, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 5,
        "desc": "枯井底部发现的怨灵纱裙。闪避+15%、魅惑+5",
    },
    "remnant_mourning_robe": {
        "id": "remnant_mourning_robe", "name": "残民悲怆袍", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 16, "charm": 6, "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 6,
        "desc": "阿尔维娅残村教堂牧师遗体上的悲怆袍。魅惑+6",
    },
    "mirror_lake_dancer": {
        "id": "mirror_lake_dancer", "name": "镜湖舞娘装", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 6, "evasion": 22, "charm": 10, "sexiness": 4, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 7,
        "desc": "镜湖试炼奖励的舞娘装。闪避+22%、魅惑+10",
    },
    "general_bone_cloak": {
        "id": "general_bone_cloak", "name": "骸骨将军的披风", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 24, "charm": 5, "sexiness": 3, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 8,
        "desc": "从将军骸骨上剥下的披风。护甲+24、恐惧免疫",
    },
    "elf_memory_skirt": {
        "id": "elf_memory_skirt", "name": "精灵追忆裙甲", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 24, "evasion": 8, "sexiness": 2, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 8,
        "desc": "精灵长者赠予的追忆裙甲。护甲+24、闪避+8%",
    },
    "flesh_crawling_armor": {
        "id": "flesh_crawling_armor", "name": "蠕行血肉甲", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 10, "evasion": 8, "magic_dmg": 30, "charm": 5, "sexiness": 4, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 9,
        "desc": "血肉之窟中取得的活体甲胄。魔攻+30",
    },
    "moonlight_weave": {
        "id": "moonlight_weave", "name": "月光织衣", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 15, "evasion": 30, "magic_dmg": 20, "charm": 15, "sexiness": 5, "gender": "female",
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 10,
        "desc": "月光井深处的精灵遗物。闪避+30%、缓慢恢复",
    },
    "world_tree_leaf_mantle": {
        "id": "world_tree_leaf_mantle", "name": "世界树叶披肩", "type": "armor",
        "buy_price": 0, "slot": "armor",
        "ac": 40, "evasion": 5, "charm": 10, "sexiness": 3, "gender": "female",
        "all_resist_pct": 15,
        "acquisition_policy": "unique", "sellable": False,
        "req_level": 10,
        "desc": "世界树新芽长成后的剧情奖励。全抗性+15%",
    },
    # ═══════════════════════════════════════════════
    # 特色消耗品
    # ═══════════════════════════════════════════════
    "sleep_powder": {
        "id": "sleep_powder", "name": "睡眠粉", "type": "consumable",
        "buy_price": 80, "req_level": 2,
        "effect": {"apply_status": "sleeping"},
        "desc": "投掷，小型敌人概率睡眠。",
    },
    "charm_incense": {
        "id": "charm_incense", "name": "魅惑熏香", "type": "consumable",
        "buy_price": 350, "req_level": 6,
        "effect": {"charm_boost": 3, "duration_minutes": 60},
        "desc": "使用后魅力检定+3，持续1小时。",
    },
    "dark_magic_boost": {
        "id": "dark_magic_boost", "name": "黑魔法催化药", "type": "consumable",
        "buy_price": 800, "req_level": 6,
        "effect": {"dark_magic_boost_pct": 30},
        "desc": "下次黑魔法伤害+30%。",
    },
    "invisibility_powder": {
        "id": "invisibility_powder", "name": "隐身粉", "type": "consumable",
        "buy_price": 600, "req_level": 7,
        "effect": {"invisible_seconds": 60},
        "desc": "隐身60秒，攻击后失效。",
    },
    "blood_sacrifice_talisman": {
        "id": "blood_sacrifice_talisman", "name": "血祭符咒", "type": "consumable",
        "buy_price": 1000, "req_level": 7,
        "effect": {"sacrifice_hp_pct": 10, "restore_mp_full": True},
        "desc": "献祭10%HP换取MP全恢复。",
    },
    "living_shield": {
        "id": "living_shield", "name": "活体护盾", "type": "consumable",
        "buy_price": 1500, "req_level": 8,
        "effect": {"summon_shield_hp": 200},
        "desc": "召唤血肉护盾吸收200伤害。",
    },
}

# Normalize the Batch 4 acquisition contract for legacy item definitions.
for _item in ITEMS.values():
    _item.setdefault("acquisition_policy", "repeatable")
    _item.setdefault("sellable", _item.get("type") != "quest")
    _item.setdefault(
        "base_value", _item.get("sell_price", _item.get("buy_price", 0)))

# ═══════════════════════════════════════════════
# 各城镇商店库存
# ponytail: 每个城镇列出可购买的物品ID清单
# ═══════════════════════════════════════════════
SHOP_INVENTORIES: dict[str, list[str]] = {
    "village_breeze": [
        "potion_hp", "potion_mp", "energy_drink", "bandage",
        "iron_sword", "dagger", "leather_armor", "wooden_shield",
        "silk_ribbon", "rapier",
    ],
    "border_town": [
        "potion_hp", "potion_mp", "energy_drink", "bandage",
        "iron_sword", "dagger", "magic_wand", "leather_armor",
        "wooden_shield", "silver_ring",
        "moon_shadow_fan", "butterfly_blades", "chain_blade",
        "lace_corset", "skirt_chainmail",
    ],
}

# ============================================================
SKILLS = {
    "basic_attack": {
        "id": "basic_attack", "name": "普通攻击",
        "mp_cost": 0, "energy_cost": 1, "cooldown": 0,
        "hit_attr": "STR", "hit_bonus": 0,
        "damage_formula": "1d6+STR_mod+weapon_damage",
        "target": "enemy",
    },
    "defend": {
        "id": "defend", "name": "防御",
        "mp_cost": 0, "energy_cost": 1, "cooldown": 0,
        "hit_attr": None, "damage_formula": None,
        "effect": "defending",
        "target": "self",
    },
    "wind_blade": {
        "id": "wind_blade", "name": "风刃",
        "mp_cost": 6, "energy_cost": 2, "cooldown": 0,
        "hit_attr": "INT", "hit_bonus": 2,
        "damage_formula": "2d6+INT_mod",
        "damage_type": "wind",
        "target": "enemy",
    },
    "fireball": {
        "id": "fireball", "name": "火球术",
        "mp_cost": 10, "energy_cost": 2, "cooldown": 2,
        "hit_attr": "INT", "hit_bonus": 0,
        "damage_formula": "3d6+INT_mod",
        "status_inflict": "burning",
        "target": "enemy",
    },
    "quick_stab": {
        "id": "quick_stab", "name": "疾刺",
        "mp_cost": 4, "energy_cost": 2, "cooldown": 0,
        "hit_attr": "DEX", "hit_bonus": 2,
        "damage_formula": "1d8+DEX_mod",
        "target": "enemy",
    },
    "heal": {
        "id": "heal", "name": "治愈术",
        "mp_cost": 8, "energy_cost": 2, "cooldown": 1,
        "hit_attr": None, "damage_formula": None,
        "heal_formula": "2d6+WIS_mod",
        "target": "ally",
    },
    "bless": {
        "id": "bless", "name": "祝福",
        "mp_cost": 10, "energy_cost": 2, "cooldown": 4,
        "hit_attr": None, "damage_formula": None,
        "effect": "blessed",
        "target": "ally",
    },
    "dodge_step": {
        "id": "dodge_step", "name": "闪避步法",
        "mp_cost": 3, "energy_cost": 2, "cooldown": 2,
        "hit_attr": None, "damage_formula": None,
        "effect": "dodge_buff",  # Enemies have disadvantage
        "target": "self",
    },
    "charm": {
        "id": "charm", "name": "魅惑",
        "mp_cost": 8, "energy_cost": 2, "cooldown": 4,
        "hit_attr": "CHA", "hit_bonus": 0,
        "damage_formula": None,
        "effect": "charmed",
        "target": "enemy",
    },
    "soul_kiss": {
        "id": "soul_kiss", "name": "夺情之吻",
        "mp_cost": 8, "energy_cost": 3, "cooldown": 2,
        "hit_attr": "CHA", "hit_bonus": 0,
        "damage_formula": "2d6",
        "effect": "drain_hp",
        "target": "enemy",
        "requires_status": "charmed",
    },
    # ── 性战技能 ──
    "seductive_whisper": {
        "id": "seductive_whisper", "name": "魅惑低语",
        "mp_cost": 5, "energy_cost": 2, "cooldown": 3,
        "hit_attr": "CHA", "hit_bonus": -2,
        "effect": "seduce_all",
        "target": "enemy",
        "desc": "对全体敌人发动低成功率的魅惑尝试。觉醒度加成：每20点+1命中。",
    },
    "pleasure_touch": {
        "id": "pleasure_touch", "name": "快乐之触",
        "mp_cost": 6, "energy_cost": 2, "cooldown": 1,
        "hit_attr": "CHA", "hit_bonus": 0,
        "damage_formula": "1d6",
        "effect": "paralyze",
        "status_inflict": "paralyzed",
        "target": "enemy",
        "requires_status": "charmed",
        "desc": "在魅惑目标身上施加快感冲击，使其麻痹1回合。",
    },
    "essence_drain": {
        "id": "essence_drain", "name": "精氣吸收",
        "mp_cost": 12, "energy_cost": 4, "cooldown": 3,
        "hit_attr": "CHA", "hit_bonus": 2,
        "damage_formula": "3d6",
        "effect": "drain_hp",
        "drain_multiplier": 2.0,
        "target": "enemy",
        "requires_status": "charmed",
        "desc": "深度精氣吸收——从魅惑目标身上汲取大量生命力。",
    },
}

# ============================================================
# ENEMIES
# ============================================================
ENEMIES = {
    "giant_rat": {
        "id": "giant_rat", "name": "大老鼠",
        "level": 1, "hp": 7, "ac": 10,
        "hit_bonus": 2, "damage_formula": "1d4",
        "exp": 20, "money_copper": 100,  # 1 银
        "category": "beast",
        "drops": [],
        "libido": 2,
    },
    "goblin": {
        "id": "goblin", "name": "哥布林",
        "level": 1, "hp": 12, "ac": 12,
        "hit_bonus": 3, "damage_formula": "1d6",
        "exp": 35, "money_copper": 300,  # 3 银
        "category": "humanoid",
        "drops": [],
        "libido": 4,
    },
    "forest_wolf": {
        "id": "forest_wolf", "name": "森林狼",
        "level": 2, "hp": 18, "ac": 13,
        "hit_bonus": 4, "damage_formula": "1d6+1",
        "exp": 55, "money_copper": 200,  # 2 银
        "category": "beast",
        "drops": [{"id": "wolf_pelt", "chance": 60, "qty": 1}],
        "libido": 3,
    },
    "skeleton": {
        "id": "skeleton", "name": "骷髅兵",
        "level": 2, "hp": 16, "ac": 13,
        "hit_bonus": 4, "damage_formula": "1d6+1",
        "exp": 60, "money_copper": 400,  # 4 银
        "category": "undead",
        "drops": [],
        "undead": True,  # immune to charm
    },
    "ruin_guardian": {
        "id": "ruin_guardian", "name": "遗迹守卫",
        "level": 3, "hp": 55, "ac": 14,
        "hit_bonus": 5, "damage_formula": "1d8+2",
        "exp": 220, "money_copper": 2500,  # 25 银
        "category": "construct",
        "drops": [],
        "is_boss": True,
    },
    "goblin_shaman": {
        "id": "goblin_shaman", "name": "哥布林萨满",
        "level": 3, "hp": 25, "ac": 10,
        "hit_bonus": 3, "damage_formula": "1d6+1",
        "exp": 80, "money_copper": 300,
        "category": "humanoid",
        "drops": [],
        "spells": ["shadow_bolt"],
        "libido": 5,
    },
    "bandit": {
        "id": "bandit", "name": "强盗",
        "level": 3, "hp": 30, "ac": 12,
        "hit_bonus": 4, "damage_formula": "1d6+2",
        "exp": 70, "money_copper": 200,
        "category": "humanoid",
        "drops": [],
        "libido": 4,
    },
    # ── 格尔海姆敌人 ──
    "gerheim_soldier": {
        "id": "gerheim_soldier", "name": "格尔海姆士兵",
        "level": 5, "hp": 45, "ac": 15,
        "hit_bonus": 5, "damage_formula": "1d8+2",
        "exp": 120, "money_copper": 500,
        "category": "humanoid",
        "drops": [],
        "libido": 5,
    },
    "blood_sacrifice_priest": {
        "id": "blood_sacrifice_priest", "name": "血祭祭司",
        "level": 6, "hp": 35, "ac": 12,
        "hit_bonus": 4, "damage_formula": "1d6+3",
        "exp": 150, "money_copper": 800,
        "category": "humanoid",
        "drops": [],
        "libido": 6,
        "spells": ["shadow_bolt"],
    },
    "skeletal_soldier": {
        "id": "skeletal_soldier", "name": "骸骨士兵",
        "level": 7, "hp": 55, "ac": 14,
        "hit_bonus": 6, "damage_formula": "1d8+3",
        "exp": 180, "money_copper": 300,
        "category": "undead",
        "drops": [],
        "undead": True,
    },
    "war_ghost": {
        "id": "war_ghost", "name": "战争怨灵",
        "level": 7, "hp": 40, "ac": 12,
        "hit_bonus": 7, "damage_formula": "1d8+4",
        "exp": 200, "money_copper": 100,
        "category": "undead",
        "drops": [],
        "undead": True,
        "ethereal": True,
    },
    "resentment_crystal": {
        "id": "resentment_crystal", "name": "怨念结晶",
        "level": 6, "hp": 60, "ac": 16,
        "hit_bonus": 3, "damage_formula": "1d6+2",
        "exp": 160, "money_copper": 600,
        "category": "construct",
        "drops": [],
        "undead": True,
    },
    # ── 阿尔维娅敌人 ──
    "alvea_soldier_ghost": {
        "id": "alvea_soldier_ghost", "name": "阿尔维娅亡魂",
        "level": 4, "hp": 30, "ac": 12,
        "hit_bonus": 4, "damage_formula": "1d6+2",
        "exp": 100, "money_copper": 200,
        "category": "undead",
        "drops": [],
        "undead": True,
    },
    "wandering_soul": {
        "id": "wandering_soul", "name": "游荡怨灵",
        "level": 4, "hp": 25, "ac": 11,
        "hit_bonus": 5, "damage_formula": "1d6+1",
        "exp": 90, "money_copper": 100,
        "category": "undead",
        "drops": [],
        "undead": True,
    },
    "elf_wraith": {
        "id": "elf_wraith", "name": "精灵怨灵",
        "level": 6, "hp": 35, "ac": 13,
        "hit_bonus": 6, "damage_formula": "1d8+2",
        "exp": 160, "money_copper": 100,
        "category": "undead",
        "drops": [],
        "undead": True,
    },
    "slave_hunter": {
        "id": "slave_hunter", "name": "捕奴队",
        "level": 5, "hp": 40, "ac": 13,
        "hit_bonus": 5, "damage_formula": "1d6+3",
        "exp": 130, "money_copper": 700,
        "category": "humanoid",
        "drops": [],
        "libido": 6,
    },
    "water_specter": {
        "id": "water_specter", "name": "水妖",
        "level": 5, "hp": 30, "ac": 12,
        "hit_bonus": 5, "damage_formula": "1d6+2",
        "exp": 140, "money_copper": 400,
        "category": "fey",
        "drops": [],
        "libido": 7,
    },
    "drowned_soul": {
        "id": "drowned_soul", "name": "溺者怨灵",
        "level": 5, "hp": 35, "ac": 11,
        "hit_bonus": 4, "damage_formula": "1d6+2",
        "exp": 120, "money_copper": 100,
        "category": "undead",
        "drops": [],
        "undead": True,
    },
    "flesh_monster": {
        "id": "flesh_monster", "name": "血肉魔物",
        "level": 8, "hp": 70, "ac": 14,
        "hit_bonus": 7, "damage_formula": "1d10+3",
        "exp": 250, "money_copper": 500,
        "category": "aberration",
        "drops": [],
    },
    "living_trap": {
        "id": "living_trap", "name": "活体陷阱",
        "level": 7, "hp": 50, "ac": 10,
        "hit_bonus": 5, "damage_formula": "1d8+2",
        "exp": 200, "money_copper": 200,
        "category": "aberration",
        "drops": [],
    },
    "crawling_flesh": {
        "id": "crawling_flesh", "name": "蠕行血肉",
        "level": 8, "hp": 80, "ac": 12,
        "hit_bonus": 6, "damage_formula": "1d8+4",
        "exp": 220, "money_copper": 300,
        "category": "aberration",
        "drops": [],
    },
    # ── 精灵圣域敌人 ──
    "corrupted_plant": {
        "id": "corrupted_plant", "name": "魔化植物",
        "level": 6, "hp": 50, "ac": 13,
        "hit_bonus": 5, "damage_formula": "1d8+2",
        "exp": 150, "money_copper": 100,
        "category": "plant",
        "drops": [],
    },
    "undead_herbalist": {
        "id": "undead_herbalist", "name": "亡灵药师",
        "level": 6, "hp": 40, "ac": 11,
        "hit_bonus": 5, "damage_formula": "1d6+3",
        "exp": 170, "money_copper": 600,
        "category": "undead",
        "drops": [],
        "undead": True,
        "spells": ["shadow_bolt"],
    },
    "guardian_golem": {
        "id": "guardian_golem", "name": "守护魔像",
        "level": 7, "hp": 80, "ac": 16,
        "hit_bonus": 6, "damage_formula": "1d10+2",
        "exp": 250, "money_copper": 800,
        "category": "construct",
        "drops": [],
    },
    "dark_magic_beast": {
        "id": "dark_magic_beast", "name": "黑魔法兽",
        "level": 9, "hp": 90, "ac": 15,
        "hit_bonus": 8, "damage_formula": "1d10+4",
        "exp": 350, "money_copper": 1000,
        "category": "aberration",
        "drops": [],
    },
    "root_crawler": {
        "id": "root_crawler", "name": "树根蠕行者",
        "level": 8, "hp": 100, "ac": 14,
        "hit_bonus": 6, "damage_formula": "1d8+3",
        "exp": 280, "money_copper": 500,
        "category": "plant",
        "drops": [],
    },
    "void_specter": {
        "id": "void_specter", "name": "虚空幽影",
        "level": 10, "hp": 70, "ac": 14,
        "hit_bonus": 9, "damage_formula": "1d10+5",
        "exp": 400, "money_copper": 1200,
        "category": "undead",
        "drops": [],
        "undead": True,
        "ethereal": True,
    },
    # ── Boss ──
    "fortress_commander": {
        "id": "fortress_commander", "name": "要塞指挥官",
        "level": 6, "hp": 120, "ac": 17,
        "hit_bonus": 7, "damage_formula": "1d10+4",
        "exp": 600, "money_copper": 5000,
        "category": "humanoid",
        "drops": [],
        "is_boss": True,
        "libido": 6,
    },
    "general_remnant": {
        "id": "general_remnant", "name": "将军残骸",
        "level": 8, "hp": 200, "ac": 16,
        "hit_bonus": 8, "damage_formula": "1d12+5",
        "exp": 1200, "money_copper": 10000,
        "category": "undead",
        "drops": [],
        "is_boss": True,
        "undead": True,
    },
    "flesh_cavern_boss": {
        "id": "flesh_cavern_boss", "name": "血肉之核",
        "level": 9, "hp": 250, "ac": 14,
        "hit_bonus": 7, "damage_formula": "1d12+6",
        "exp": 1500, "money_copper": 12000,
        "category": "aberration",
        "drops": [],
        "is_boss": True,
    },
    "elf_guardian_golem": {
        "id": "elf_guardian_golem", "name": "精灵守护者",
        "level": 8, "hp": 180, "ac": 18,
        "hit_bonus": 7, "damage_formula": "1d10+4",
        "exp": 1000, "money_copper": 8000,
        "category": "construct",
        "drops": [],
        "is_boss": True,
    },
}

# ============================================================
# QUESTS
# ============================================================
QUESTS = {
    "rat_problem": {
        "id": "rat_problem", "name": "林边鼠患",
        "description": "微风村附近的农田出现了大量大老鼠，公会悬赏请冒险者前去清理。击败 3 只大老鼠即可。",
        "objectives": [{"type": "kill", "target": "giant_rat", "count": 3}],
        "rewards": {
            "money": 1200,  # 12 银
            "exp": 120,
            "reputation": 5,
        },
        "rewards_items": [{"id": "potion_hp", "qty": 2}],
        "prerequisites": [],
        "giver": "village_guild",
        "location": "village_breeze",
        "is_main": False,
    },
    "goblin_harassment": {
        "id": "goblin_harassment", "name": "哥布林骚扰",
        "description": "低语森林中的哥布林越来越嚣张，需要清理 3 只。",
        "objectives": [{"type": "kill", "target": "goblin", "count": 3}],
        "rewards": {
            "money": 2000,  # 20 银
            "exp": 180,
            "reputation": 8,
        },
        "prerequisites": ["rat_problem"],
        "giver": "village_guild",
        "location": "village_breeze",
        "is_main": False,
    },
    "wolf_pelt_collection": {
        "id": "wolf_pelt_collection", "name": "收集狼皮",
        "description": "边塞镇的皮匠需要 2 张狼皮来做御寒装备。",
        "objectives": [{"type": "collect", "target": "wolf_pelt", "count": 2}],
        "rewards": {
            "money": 1800,  # 18 银
            "exp": 150,
        },
        "prerequisites": [],
        "giver": "border_tanner",
        "location": "border_town",
        "is_main": False,
    },
    "ruin_key_search": {
        "id": "ruin_key_search", "name": "遗迹钥匙",
        "description": "公会提供线索——低语森林深处藏着一把古老的遗迹钥匙。找到它。",
        "objectives": [{"type": "find", "target": "ruin_key", "location": "whispering_forest"}],
        "rewards": {
            "money": 1200,  # 12 银
            "exp": 150,
        },
        "prerequisites": [],
        "giver": "village_guild",
        "location": "village_breeze",
        "is_main": True,
        "requires_level": 2,
    },
    "investigate_ruins": {
        "id": "investigate_ruins", "name": "调查山丘遗迹",
        "description": "用遗迹钥匙进入山丘遗迹，调查祭坛。",
        "objectives": [{"type": "visit", "target": "hill_ruins"}],
        "rewards": {
            "money": 2500,  # 25 银
            "exp": 200,
            "reputation": 10,
        },
        "prerequisites": ["ruin_key_search"],
        "giver": "village_guild",
        "location": "village_breeze",
        "is_main": True,
    },
    "defeat_guardian": {
        "id": "defeat_guardian", "name": "遗迹守卫",
        "description": "击败守护山丘遗迹深处祭坛的遗迹守卫。",
        "objectives": [{"type": "defeat_boss", "target": "ruin_guardian"}],
        "rewards": {
            "money": 6000,  # 60 银
            "exp": 400,
            "reputation": 25,
        },
        "rewards_items": [{"id": "moon_shadow_fan", "qty": 1}],
        "prerequisites": ["investigate_ruins"],
        "giver": "village_guild",
        "location": "hill_ruins",
        "is_main": True,
    },
}

# ============================================================
# LOCATIONS & MAP
# ============================================================
LOCATIONS = {
    "village_breeze": {
        "id": "village_breeze", "name": "微风村",
        "danger": 0,
        "facilities": ["inn", "market", "guild"],
        "recommended_level": 1,
        "safe_rest": True,
    },
    "whispering_forest": {
        "id": "whispering_forest", "name": "低语森林",
        "danger": 1,
        "facilities": ["camp"],
        "recommended_level": 1,
        "safe_rest": False,
        "camp_encounter_chance": 25,
        "search_dc": 12,
        "search_reward": "ruin_key",  # First search success
        "search_reward_flag": "forest_searched",
        "enemies": ["giant_rat", "goblin", "forest_wolf"],
    },
    "hill_ruins": {
        "id": "hill_ruins", "name": "山丘遗迹",
        "danger": 2,
        "facilities": ["checkpoint"],
        "recommended_level": 2,
        "safe_rest": False,
        "camp_encounter_chance": 45,
        "search_dc": 15,
        "is_dungeon": True,
        "requires_key": "ruin_key",
        "enemies": ["skeleton"],
        "boss": "ruin_guardian",
    },
    "border_town": {
        "id": "border_town", "name": "边塞镇",
        "danger": 0,
        "facilities": ["inn", "market", "guild", "brothel"],
        "recommended_level": 2,
        "safe_rest": True,
    },
}

MAP_CONNECTIONS = {
    ("village_breeze", "whispering_forest"): {"direction": "北", "minutes": 60, "day_encounter": 20, "night_encounter": 35},
    ("whispering_forest", "village_breeze"): {"direction": "南", "minutes": 60, "day_encounter": 20, "night_encounter": 35},
    ("whispering_forest", "hill_ruins"): {"direction": "北", "minutes": 90, "day_encounter": 35, "night_encounter": 50},
    ("hill_ruins", "whispering_forest"): {"direction": "南", "minutes": 90, "day_encounter": 35, "night_encounter": 50},
    ("village_breeze", "border_town"): {"direction": "东", "minutes": 180, "day_encounter": 10, "night_encounter": 20},
    ("border_town", "village_breeze"): {"direction": "西", "minutes": 180, "day_encounter": 10, "night_encounter": 20},
}


# ============================================================
# SERVICES
# ============================================================
SERVICES = {
    # Rest
    "rest_sit": {
        "id": "rest_sit", "name": "静坐",
        "facility": None, "condition": "noncombat",
        "duration": 30, "money_delta": 0,
        "hp_delta": 0, "mp_delta": 0, "energy_delta": 5,
        "required_energy": 0,
    },
    "rest_roadside": {
        "id": "rest_roadside", "name": "路边休息",
        "facility": None, "condition": "non_town",
        "duration": 60, "money_delta": 0,
        "hp_delta_pct": 0.10, "mp_delta_pct": 0.10, "energy_delta": 15,
        "required_energy": 0,
    },
    "rest_camp": {
        "id": "rest_camp", "name": "露宿过夜",
        "facility": "camp", "condition": "campable",
        "duration_sleep": True, "money_delta": 0,
        "hp_delta_pct": 0.50, "mp_delta_pct": 0.50, "energy_delta": 60,
        "energy_cap": 80,
    },
    "rest_inn": {
        "id": "rest_inn", "name": "旅店住宿",
        "facility": "inn", "condition": None,
        "duration_sleep": True, "money_delta": -500,  # 5 银
        "hp_full": True, "mp_full": True, "energy_full": True,
    },
    "eat_meal": {
        "id": "eat_meal", "name": "用餐",
        "facility": "inn", "condition": None,
        "duration": 30, "money_delta": -200,  # 2 银
        "hp_delta": 2, "mp_delta": 0, "energy_delta": 10,
        "required_energy": 0,
    },
    # Brothel services
    "brothel_drink": {
        "id": "brothel_drink", "name": "陪酒（风俗店）",
        "facility": "brothel", "service_category": "drinking",
        "venue_type": "brothel",
        "duration": 120, "required_energy": 12, "energy_cost": 12,
        "base_pay": 3000, "entry_type": "brothel",
        "check_attr": "CHA", "check_dc": 10,
        "cooldown": 120, "risk_profile": "low",
        "lewdness_delta": 1,
    },
    "brothel_service": {
        "id": "brothel_service", "name": "性服务（风俗店）",
        "facility": "brothel", "service_category": "sexual",
        "venue_type": "brothel",
        "interaction_origin": "brothel_service",
        "duration": 120, "required_energy": 25, "energy_cost": 25,
        "base_pay": 5000, "entry_type": "brothel",
        "check_attr": "CHA", "check_dc": 13,
        "cooldown": 120, "risk_profile": "low",
        "lewdness_delta": 2,
    },
    "street_oral": {
        "id": "street_oral", "name": "性服务·oral（街头）",
        "facility": None, "service_category": "sexual",
        "venue_type": "street",
        "interaction_origin": "street_oral",
        "duration": 30, "required_energy": 15, "energy_cost": 15,
        "base_pay": 3600, "entry_type": "street",
        "check_attr": "CHA", "check_dc": 11,
        "cooldown": 120, "risk_profile": "high",
        "lewdness_delta": 2,
        "forbidden_statuses": ["in_combat"],
    },
    "street_full": {
        "id": "street_full", "name": "性服务·本番（街头）",
        "facility": None, "service_category": "sexual",
        "venue_type": "street",
        "interaction_origin": "street_full",
        "duration": 60, "required_energy": 25, "energy_cost": 25,
        "base_pay": 6000, "entry_type": "street",
        "check_attr": "CHA", "check_dc": 13,
        "cooldown": 120, "risk_profile": "high",
        "lewdness_delta": 4,
        "forbidden_statuses": ["in_combat"],
    },
}

# Brothel open hours: 18:00-02:00
BROTHEL_HOURS = {"start": (18, 0), "end": (2, 0)}
# Street open hours: 20:00-04:00
STREET_HOURS = {"start": (20, 0), "end": (4, 0)}

# Risk table for street services / critical failures
RISK_TABLE = [
    (60, "none", "无事发生"),
    (81, "trouble", "纠纷：报酬再减 25%"),
    (96, "theft", "盗窃：损失 min(当前金钱10%, 10银)"),
    (101, "danger", "危险预警：DEX DC12 撤离，失败失去 10 HP"),
]
