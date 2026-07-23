"""H-scene data: SillyTavern-style keyword-triggered entries.

Each entry has a ``key`` list of trigger keywords and a ``content`` string
that gets injected into the AI prompt when a keyword match occurs.

Separate from the world-building (Novel_World Settings.md) — only the
erotic/adult portrayal parts live here.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class HSceneEntry:
    """One keyword-triggered H scene entry (SillyTavern-style)."""
    key: tuple[str, ...]          # trigger keywords
    content: str                   # descriptive text injected into prompt
    comment: str = ""              # label shown in debug
    selective: bool = True         # only inject when keywords match
    probability: int = 100         # 0-100, chance to include

    def matches(self, keywords: set[str]) -> bool:
        """Check if any keyword in this entry's key set overlaps."""
        if not self.selective:
            return True
        return bool(set(self.key) & keywords)


# ──────────────────────────────────────────────
# Narrative guidance (always injected in explicit mode)
# ──────────────────────────────────────────────

NARRATIVE_GUIDANCE = HSceneEntry(
    key=("narrative", "guidance"),
    comment="H 场景叙事通用规则",
    selective=False,  # always included
    probability=100,
    content="""## H 场景叙事指导

### 核心原则
- 所有 H 描写必须以愉悦和快感为核心，避免恐怖和痛苦的负面情绪
- 聚焦于感官体验的细节描写（视觉/听觉/触觉/嗅觉）
- 采用白描手法，直接呈现所见所感，不进行破坏沉浸感的解释
- 适当展现双方视角，平衡动作与感受

### 感官描写要点
- **视觉**: 身体的反应（潮红、颤抖、弓起）、体液的交融、光影与材质的对比
- **听觉**: 喘息、低吟、呻吟、体液的水声、身体碰撞的声响
- **触觉**: 皮肤的温热度、抚摸的力度、体液滑腻的触感、肌肉的紧绷与放松
- **嗅觉**: 汗水的咸湿味、体液的气味、皮肤的味道

### 禁止事项
- 不得改写游戏已结算的数值（HP/MP/精力/金钱）
- 不得声称造成了游戏机制外的效果
- 不得强制玩家的角色做出违背其意愿的行为
- 不得让已死亡的敌人重新行动
""",
)

# ──────────────────────────────────────────────
# Companion body / personality entries
# ──────────────────────────────────────────────

COMPANION_H_DATA: dict[str, list[HSceneEntry]] = {
    # ── 薇洛（狼娘） ──
    "wolf_girl": [
        HSceneEntry(
            key=("wolf_girl", "薇洛", "狼娘", "wolf"),
            comment="薇洛·身体描述",
            content="""薇洛 — 亚人种·狼系兽化人
- 外貌: 灰黑色狼耳（耳尖白毛），蓬松大尾巴。158cm，纤细但四肢肌肉线条清晰，小麦色皮肤
- 身体: 正常B罩杯，锁骨和小腿散布细小疤痕（树杈划伤、兽爪痕）
- 性征: 因狼族本能而异常敏感——耳朵、尾巴根部、后颈为要害区域
- 反应: 接受食物=信任法则；依赖时变得娇软、会蹭人、睡觉要挨着；独占欲强""",
        ),
        HSceneEntry(
            key=("wolf_girl", "薇洛", "性", "sex", "交配"),
            comment="薇洛·性反应",
            content="""薇洛 — 性反应与偏好
- 做爱模式: 狼族本能占主导——喜欢从背后进入的姿势，发情时会翘起尾巴
- 敏感带: 耳朵（耳尖轻咬会腿软）、尾巴根部（触碰即颤抖）、后颈（被咬住即顺从）
- 声音: 平时压低声音，快感累积后会发出压抑的狼嚎般的呻吟
- 特殊: 快感过高时瞳孔会变为竖瞳，本能地想"咬"点什么——通常是你的肩膀或手指
- 事后: 会蜷缩在你身边，尾巴无意识地缠着你的腿""",
        ),
    ],
    # ── 普林西斯（王女） ──
    "alvea_princess": [
        HSceneEntry(
            key=("alvea_princess", "普林西斯", "王女", "princess"),
            comment="普林西斯·身体描述",
            content="""普林西斯·阿尔维娅 — 阿尔维娅末代王室
- 外貌: 银白长发（失去光泽），150cm娇小身材，AA罩杯贫乳，皮肤白得近乎透明
- 身体: 锁骨突出，肩膀窄，瘦弱——深居高塔和地牢的痕迹
- 特征: 银发是王室血统标识；淡紫色眼睛，疲惫但警惕
- 反应: 嘴硬——用命令口吻掩饰恐惧；被碰触会本能闪避""",
        ),
        HSceneEntry(
            key=("alvea_princess", "普林西斯", "王女", "性", "sex"),
            comment="普林西斯·性反应",
            content="""普林西斯 — 性反应与偏好
- 做爱模式: 因缺乏经验而僵硬笨拙——会逞强说"本公主当然知道怎么做"但实际完全不知所措
- 敏感带: 脖颈（亲吻时会发出小动物般的呜咽）、耳后、腰侧
- 声音: 拼命压抑，但快感溢出时会发出可爱的鼻音
- 特殊: 羞耻心极强——最简单的姿势都会脸红到耳根；但如果被称赞"公主好棒"会偷偷开心
- 事后: 蜷成一团，用被子蒙住头，闷声说"今天的事你要是敢说出去……"但手指紧紧抓着你的衣角""",
        ),
    ],
    # ── 布露丝（精灵末裔·男娘） ──
    "elf_remnant": [
        HSceneEntry(
            key=("elf_remnant", "布露丝", "精灵", "male_elf"),
            comment="布露丝·身体描述",
            content="""布露丝 — 精灵末裔（男性）
- 外貌: 银白长发，尖耳（耳尖有细小银环），浅金色眼眸。170cm，纤细到雌雄莫辨
- 身体: 男性——平胸，削瘦的胸膛，锁骨凹陷，身上有愈合不完全的伤痕
- 特征: 说话带刺，笑容轻浮——用嘲讽保持距离。被善待时会手足无措
- 反应: 怕被碰触——不是厌恶，而是太久没有被温柔对待""",
        ),
        HSceneEntry(
            key=("elf_remnant", "布露丝", "精灵", "性", "sex"),
            comment="布露丝·性反应",
            content="""布露丝 — 性反应与偏好
- 做爱模式: 表面上游刃有余（"你们人类啊……"), 实际生疏到令人惊讶
- 敏感带: 尖耳（触碰即全身颤抖——精灵的共感器官）、锁骨、大腿内侧的伤痕印记
- 声音: 努力维持轻浮的语调，但气息不稳，会在关键时候破音
- 特殊: 雄性精灵的反应与人类略有不同——射精量较多但恢复极快；在完全放松后才会展露真实的渴求
- 事后: 用惯常的刻薄话掩饰害羞——但如果被抱紧，会安静下来，把脸埋在你胸口""",
        ),
    ],
    # ── 格萝丝（逃兵·假小子） ──
    "gerheim_deserter": [
        HSceneEntry(
            key=("gerheim_deserter", "格萝丝", "逃兵", "tomboy"),
            comment="格萝丝·身体描述",
            content="""格萝丝 — 格尔海姆逃兵
- 外貌: 短发（参差不齐），眉峰锐利，左边眉尾有断疤。168cm，肩膀比普通女性宽
- 身体: 常以绷带束平B罩杯——不是隐藏性别，是战斗中碍事。手臂肌肉线条清晰，腰腹紧实
- 特征: 笑起来露一颗虎牙，不笑时眼神很沉。左臂有划花的军团烙印
- 反应: 大大咧咧的外表下意外地细心——会记得你随口说的每句话""",
        ),
        HSceneEntry(
            key=("gerheim_deserter", "格萝丝", "逃兵", "性", "sex"),
            comment="格萝丝·性反应",
            content="""格萝丝 — 性反应与偏好
- 做爱模式: 笨拙但认真——把她那套"执行命令"的态度带进了床上，会直白地问"接下来怎么做"
- 敏感带: 脖颈侧面、后背的肌肉线条、手臂上的烙印疤痕
- 声音: 平时嗓门大，在床上反而会压低声音——低沉的、气息不稳的嗓音意外地色情
- 特殊: 安全感极低——害怕被丢下。做爱中途会突然确认你还在不在
- 事后: 大字型躺在床上一脸满足，然后突然爬起来说"我去弄点吃的"——其实是在掩饰害羞""",
        ),
    ],
    # ── 莱樱（村妇·扶她） ──
    "cursed_villager": [
        HSceneEntry(
            key=("cursed_villager", "莱樱", "村妇", "futa"),
            comment="莱樱·身体描述",
            content="""莱樱 — 被黑魔法污染的村妇（扶她）
- 外貌: 小麦色皮肤，巨乳（G罩杯），大屁股粗腿——干农活练出来的结实丰满。162cm
- 身体: 女性器官之外，下体多了一根粗长的阴茎——黑魔法的"副作用"
- 特征: 皮肤上有淡紫色魔力纹路（从下腹部蔓延到大腿根），魔力涌动时会微微发热发光
- 反应: 温柔——说话慢慢的声音软软的，叫你"弟弟"或"妹妹"。对自己多出的部分的态度：认了""",
        ),
        HSceneEntry(
            key=("cursed_villager", "莱樱", "村妇", "性", "sex", "futa_sex"),
            comment="莱樱·性反应",
            content="""莱樱 — 性反应与偏好
- 做爱模式: 温柔主导型——会先确保你舒服，然后才顾自己。动作慢但力道足
- 敏感带: 魔力纹路（触碰即发热，连带下体一起充血）、胸部（G罩杯非常敏感）、大腿内侧
- 声音: 软软的喘息，偶尔发出像叹息一样的低吟——高潮时会拉长声线叫你的名字
- 扶她特性: 勃起后粗长（约18cm），微微上翘，根部有紫色魔力纹路环绕。射精量偏多，略带魔力波动
- 特殊: 对自己的阴茎感到别扭但不厌恶——如果你主动触碰或含住它，她会又惊又喜地红了脸
- 事后: 温柔地抱住你，用那种像在哄小孩的语气说"辛苦了，好好休息"——然后轻轻地拍你的背""",
        ),
    ],
}

# ──────────────────────────────────────────────
# Scene-specific entries
# ──────────────────────────────────────────────

SCENE_H_DATA: dict[str, list[HSceneEntry]] = {
    "combat_sexual": [
        HSceneEntry(
            key=("combat", "战斗", "魅惑", "charm", "seduction"),
            comment="战斗·魅惑描写",
            content="""战斗魅惑场景:
- 魅惑成功时: 敌人的眼神变得迷离，武器从手中滑落，身体开始不自觉地迎合你的动作
- 魅惑持续中: 敌人会主动靠近你，卸下防备，渴望你的触碰
- 对敏感/淫乱度高的敌人: 效果更强，甚至会主动求欢""",
        ),
        HSceneEntry(
            key=("combat", "战斗", "soul_kiss", "夺情之吻", "drain"),
            comment="战斗·夺情之吻描写",
            content="""夺情之吻（魅魔榨取）场景:
- 发动时: 你吻上被魅惑的敌人，从唇舌交缠中汲取对方的生命力和魔力
- HP榨取: 温暖的能量从结合处涌入体内，修复伤口、恢复体力
- MP榨取: 魔力如细流般被抽出，补充你消耗的法力
- 精力榨取: 敌人的精力被转化为你的活力
- 效果随魅魔觉醒度增强: 觉醒度越高，榨取效率和感官反馈越强烈
- 榨取过程中敌人会露出既痛苦又愉悦的复杂表情""",
        ),
        HSceneEntry(
            key=("combat", "战斗", "seductive_whisper", "魅惑低语"),
            comment="战斗·魅惑低语描写",
            content="""魅惑低语场景:
- 发动时: 你用充满魔力的声音低语，魅惑的低语萦绕整个战场
- 效果: 全体敌人进行意志检定——失败者眼神涣散，武器垂落，不由自主地向你靠近
- 持续时间: 魅惑持续1回合（Boss仅1回合）
- 觉醒度加成: 每20点觉醒+1命中""",
        ),
        HSceneEntry(
            key=("combat", "战斗", "pleasure_touch", "快乐之触", "paralyze"),
            comment="战斗·快乐之触描写",
            content="""快乐之触场景:
- 发动条件: 目标必须处于魅惑状态
- 效果: 你的指尖划过被魅惑的敌人最敏感的部位——强烈的快感冲击让TA浑身痉挛，动弹不得
- 游戏效果: 目标麻痹1回合
- 每次接触都让敌人既期待又害怕——痛苦与快感的边界在消融""",
        ),
        HSceneEntry(
            key=("combat", "战斗", "essence_drain", "精氣吸收", "drain"),
            comment="战斗·精氣吸收描写",
            content="""精氣吸收（深度榨取）场景:
- 发动条件: 目标必须处于魅惑状态
- 过程: 比夺情之吻更深、更彻底的榨取——不仅是唇舌，你的全身都在汲取对方的精气
- 效果: 3d6基础伤害，榨取倍率×2.0，觉醒度加成×5
- 感官: 对方会感到被抽空般的虚弱与极致的快感交织——榨取完成后往往瘫软在地""",
        ),
    ],
    "brothel": [
        HSceneEntry(
            key=("brothel", "风俗店", "brothel_staff", "接客"),
            comment="风俗店·服务描写",
            content="""风俗店服务场景（explicit 模式）:
- 允许详细描写性行为过程（接吻、抚摸、口交、插入等）
- 需要体现魅魔血统的恢复效果（HP/精力恢复伴随即时感）
- 尊重服务者的职业态度——她们是专业人士
- 不得强迫或贬低服务者""",
        ),
    ],
    "defeat": [
        HSceneEntry(
            key=("defeat", "战败", "game_over", "捕获"),
            comment="战败·魔物侵犯描写",
            content="""战败场景:
- 战斗失败后，魔物可能会侵犯失去抵抗能力的你
- 描写重点在于无力感和感官刺激的交织
- 魅魔血统的觉醒度会影响战败后的遭遇——高觉醒度下你甚至可能反过来控制局面
- 腐化度会影响事件走向——高腐化度时可能转变为自愿""",
        ),
    ],
}


def get_matching_entries(
    keywords: set[str],
    companion_id: Optional[str] = None,
    scene_type: Optional[str] = None,
) -> list[HSceneEntry]:
    """Collect all H scene entries whose keywords overlap with the given set."""
    results: list[HSceneEntry] = []

    # Narrative guidance is always included (selective=False)
    results.append(NARRATIVE_GUIDANCE)

    # Companion-specific entries
    if companion_id and companion_id in COMPANION_H_DATA:
        for entry in COMPANION_H_DATA[companion_id]:
            if entry.matches(keywords):
                results.append(entry)

    # Scene-specific entries
    if scene_type and scene_type in SCENE_H_DATA:
        for entry in SCENE_H_DATA[scene_type]:
            if entry.matches(keywords):
                results.append(entry)
    else:
        # Check all scene types
        for entries in SCENE_H_DATA.values():
            for entry in entries:
                if entry.matches(keywords):
                    results.append(entry)

    return results


__all__ = [
    "HSceneEntry",
    "NARRATIVE_GUIDANCE",
    "COMPANION_H_DATA",
    "SCENE_H_DATA",
    "get_matching_entries",
]
