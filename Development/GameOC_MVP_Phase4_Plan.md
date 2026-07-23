# DasSpiel MVP 第四阶段实施计划

> 阶段定位：第三阶段遗留收口 + AI 叙事增强与受控 NPC 互动  
> 前置文档：`GameOC_MVP_Phase3_Plan.md`  
> 建议版本：`schema_version = 3`，`game_version = 0.3.0`  
> 核心原则：AI 只负责表达和受限互动，不参与规则判定；断网时游戏仍可完整运行。

## A. 合并说明与当前实现审计

本文件现为第三、第四阶段的唯一后续施工计划。`GameOC_MVP_Phase3_Plan.md` 保留为历史设计记录，但未完成条目以本文件为准，不再分别施工和验收。

### A.1 当前已完成，不重复施工

- 休息菜单的成功/失败分支缩进已修正，成功后先保存再进入露宿遭遇。
- 消耗品可以拆成最大 20 的堆叠，`count_item()` 能汇总多组，`remove_item()` 可以跨组扣除。
- 任务交付已传入当前地点，支线放弃后恢复为 `available` 并重置目标。
- 风俗店与街头已改用统一的 `service_count_today`，旧分开计数具备初步迁移逻辑。
- 读档后服务系统会重新绑定主 RNG。
- AI Provider、上下文、策略、缓存、验证器和隐藏 `/settings ai` 已有初步骨架。
- AI 系统提示和用户提示已拆分到 `DasSpiel/ai/.prompts/*.md`，并通过白名单加载。

以上内容仍需自动测试覆盖；“已有代码”不等于已通过最终验收。

### A.2 仍未完成，正式并入 Phase4

1. 背包添加缺少真正的无副作用预检：容量不足时会先填充旧堆叠再返回失败。
2. 购买事务没有 `transaction_id`、提交计划和异常回滚。
3. 旅店没有 `rest_until_night` 快进到 18:00 的入口。
4. 角色和服务仍使用 `exposure`，尚未替换为按城镇保存的 `local_fame`。
5. 街头仍存在陪酒和表演，服务价格、时间、风险和 `sexual` 分类未按新方案更新。
6. 性行为尚未按魅魔血统恢复 HP 和精力。
7. 状态系统仍会在施加当回合立即减少持续时间；玩家缺少统一 `begin_turn()`。
8. 零精力扣血仍发生在每个敌人行动后，多敌人会重复触发。
9. `skills.py`、`status.py` 和服务反序列化仍能创建 `GameRandom(0)`。
10. 莉莉固定好感事件、伙伴自身治疗参数和可达的 70 好感路径未完成。
11. 隐藏结局只有布尔标记，没有持久化 `ending_id` 和独立结局展示。
12. 存档仍是 schema 1：没有 V1→V3 迁移、版本拒绝、`.bak` 回退和稳定存档边界。
13. `GameEvent` 仍使用 `uuid4()`，读档无法保持可重现的事件序列。
14. 尚无 `tests/` 自动测试目录和完整流程测试。
15. AI 骨架尚未证明与主游戏完整接线，也没有真实离线/失败/安全回退测试。

### A.3 合并后的两道门

```text
Gate A：确定性核心收口
交易、休息、任务、接客、名声、战斗状态、伙伴、结局、存档和测试全部通过

Gate B：AI 正式启用
在 Gate A 通过后，才允许 online Provider 进入玩家可用状态
```

Gate A 施工期间可以完善 AI 接口、Markdown 提示词和 Fake Provider，但 `online` 必须保持开发禁用。

## B. Gate A：第三阶段遗留的实施方案

### B.1 背包与交易原子性

在 `Character` 中加入纯计算计划：

```text
plan_add_item(item_id, quantity)
  → ok
  → fills: [(stack_index, quantity)]
  → new_stacks: [20, 20, remainder]
  → slots_needed
  → error
```

计划阶段不得修改 `inventory`。`apply_add_plan()` 只接受由当前背包版本生成的有效计划；背包在预检后发生变化时拒绝提交并重新计算。

必须修复当前缺陷：已有药水 18、背包无空槽、尝试加入 3 时，不能先变成 20 再返回失败。

购买事务顺序：

```text
校验物品/数量/余额
→ 生成添加计划
→ 创建 transaction_id
→ 提交背包
→ 扣款
→ 写一条交易日志与结构化事件
```

异常时恢复余额和背包快照；重复提交相同 `transaction_id` 返回原结果，不重复给物品或扣款。

### B.2 旅店等待至夜晚

新增 `rest_until_night`：

| 参数 | 值 |
|---|---:|
| 地点要求 | 有 `inn` |
| 费用 | 1 银 / 100 铜 |
| 目标时间 | 18:00 |
| HP/MP | 不恢复 |
| 精力 | +10 |
| 完整睡眠 | 否 |

- 04:00～17:59 使用时前进到当日 18:00。
- 18:00～23:59、00:00～03:59 视为已经入夜，拒绝且不扣钱。
- 不更新 `last_sleep_minute`，不清除睡眠不足。
- 完成后刷新夜间入口，但不自动执行接客或 AI 叙事以外的玩法。

### B.3 服务分类、经济和城镇名声

删除 `Character.exposure`、`ServiceResult.exposure_delta` 和全部 `exposure_gain`。新增：

```text
Character.local_fame: dict[town_id, int]
ServiceResult.local_fame_delta: int
```

名声范围 0～100，只影响当前城镇，不锁玩法、不跨城传播。旧存档的 `exposure` 在 V1→V3 迁移时映射到当前城镇；当前地点不是城镇时映射到 `border_town`。

服务数据调整为：

| 服务 | 类型 | 耗时 | 基础报酬 | 精力消耗 | 风险 | 本地名声 |
|---|---|---:|---:|---:|---|---:|
| 风俗店陪酒 | `social` | 60 分钟 | 600 铜 | 8 | 无街头风险 | +1 |
| 风俗店表演 | `performance` | 90 分钟 | 1000 铜 | 12 | 无街头风险 | +2 |
| 风俗店性服务 | `sexual` | 120 分钟 | 1800 铜 | 12 | 无街头风险 | +4 |
| 街头性服务 | `sexual` | 45 分钟 | 3600 铜 | 8 | 街头风险表 | +8 |

删除 `street_drink`；`street_perform` 不再属于接客。街头只在安全城镇、20:00～04:00 开放。风俗店维持 18:00～02:00。

街头风险：无事 55%、纠纷 25%（报酬 -25%）、盗窃 15%（损失 `min(余额10%, 10银)`）、危险 5%（DEX DC12，失败 -10 HP）。风险先计算，最终只提交一次。

两种入口合计每日最多 3 次；第 3 次收入乘 0.75；同一服务冷却 120 分钟。

### B.4 魅魔血统恢复

只有 `service_category=sexual` 且角色带有 `succubus_blood_minor` 时生效。先扣基础精力，再结算恢复：

| 结果 | HP 恢复 | 精力恢复 |
|---|---:|---:|
| 大成功 | max HP 20% | +30 |
| 普通成功 | max HP 15% | +25 |
| 普通失败 | max HP 10% | +15 |
| 大失败 | max HP 5% | +5 |

HP 百分比使用 `ceil()`，最终由 `clamp_resources()` 限制。陪酒和表演不能恢复。普通性行为带来的觉醒最高为 80。

### B.5 服务预览和幂等提交

确认前显示服务分类、时间、基础报酬、精力消耗、恢复区间、名声变化、今日次数和风险。预览不得消耗 RNG。

使用一次性 `quote_id`：

```text
preview_service() → ServiceQuote
confirm_service(quote_id) → ServiceOutcome
```

取消不修改状态；相同 `quote_id` 只能提交一次；结果与处理标识进入存档，避免读档或重复按键造成二次结算。

### B.6 战斗状态和 RNG

所有实体统一执行：

```text
begin_turn(entity)
→ 回合开始效果/零精力惩罚
→ 行动或跳过
→ 回合结束伤害
→ end_turn(entity)
→ 推进先攻
```

- `defending` 从防御动作后生效，到下一玩家回合开始移除。
- 新施加的祝福、闪避、燃烧和晕眩不能在施加当回合立即损失一回合。
- 零精力仅在玩家 `begin_turn()` 失去 1 HP，与敌人数量无关。
- 删除 `skills.py`、`status.py` 和 `ServiceTransaction.from_dict()` 中的独立 `GameRandom(0)`。
- 所有随机行为强制注入 `GameState.rng`；缺少 RNG 时显式报错。

### B.7 莉莉、好感和结局

莉莉治疗使用自身参数：

```text
2d6 + companion.WIS_mod + heal_bonus
好感 >= 50 时 heal_bonus = 2
```

治疗消耗莉莉自己的 MP；玩家 HP≤50% 时优先治疗，MP 不足时攻击。

一次性好感事件：加入设为 30；首次并肩胜利 +10；首次营地谈心 +10；守护低血量玩家并获胜 +10；当前城镇名声≥30 后首次在旅店坦白传闻 +10。事件标记全部存档，正常路径可达到 70。

Boss 后保存：

```text
ending_id = "normal" | "hidden_lily"
```

隐藏条件仍为 Boss 已击败、莉莉已加入、好感≥70、觉醒≥60。控制器必须根据 `ending_id` 显示不同结局；普通结局不能依赖接客或伙伴。

### B.8 V1 直接迁移到 V3

本合并阶段不发布中间 V2，使用顺序迁移函数但最终只写 V3：

```text
migrate_v1_to_v2(data)
migrate_v2_to_v3(data)
validate_v3(data)
```

迁移内容至少包括：统一服务次数、`exposure→local_fame`、伙伴事件标记、`ending_id`、`event_sequence`、处理过的事务/quote、`ai_mode` 和叙事缓存。

- 高于当前 schema 的存档必须拒绝。
- 主存档缺失、JSON 损坏、schema 无效或构造失败时尝试 `.bak`。
- 回退成功只提示，不立即覆盖损坏主档。
- 新事件使用 `evt-{event_sequence:08d}`；旧 UUID 保留，之后从迁移得到的序号继续。
- 仅在稳定边界保存，不保存缺失完整 CombatEngine 状态的半成品战斗。

### B.9 Gate A 自动测试

建立：

```text
tests/test_inventory_transactions.py
tests/test_rest_time_energy.py
tests/test_quest_flow.py
tests/test_service_fame_and_recovery.py
tests/test_combat_status_lifecycle.py
tests/test_companion_and_endings.py
tests/test_save_migration_and_determinism.py
tests/test_settings.py
tests/test_full_playthrough.py
```

必须先用失败测试固定现有缺陷，再修改实现。Gate A 全部通过后才允许执行真实在线 Provider 的人工验收。

## 1. 开工门槛

本文件允许先完成 AI 接口和离线测试桩，但只有 Gate A 的第三阶段遗留全部关闭后，才正式启用在线 AI：

1. 第三阶段全部自动测试通过。
2. 新角色可以在无 AI 状态下推进到普通结局。
3. 交易、休息、任务、接客和战斗均只有一个确定性结算入口。
4. 风俗店与街头规则、本地名声和魅魔恢复已经稳定。
5. 相同存档与输入能够产生相同数值、事件 ID 和结局。
6. `TemplateNarrator` 可以在无网络时覆盖全部核心事件。
7. `/settings nsfw off` 能从 UI、叙事请求和日志上下文中屏蔽具体接客内容。

任一条件未满足时，第四阶段只能完善接口、模板和测试桩，不调用在线模型。

## 2. 阶段目标

合并阶段首先完成：

- 无副作用的背包与交易事务。
- 旅店等待至夜晚。
- 风俗店/街头经济、本地名声和魅魔恢复。
- 正确的战斗状态、伙伴好感、双结局和 V3 存档。
- 无 AI 的完整流程自动测试。

Gate A 通过后，AI 可以增强：

- 地点进入、探索和天气氛围描述。
- 已结算战斗动作和战斗结果的文字表现。
- 固定 NPC 的对话措辞和情绪反馈。
- 当前城镇名声对相关人物态度的影响。
- 莉莉根据已确定好感和事件做出的对话反应。
- `fade_to_black` 模式下接洽前和事后的非露骨淡出叙事。

AI 不得成为任何玩法的必要依赖。以下流程必须保持不变：

```text
玩家输入
→ 确定性引擎校验
→ 确定性引擎结算
→ 生成 GameEvent
→ AI 或模板描述已经发生的结果
→ UI 展示
```

禁止流程：

```text
玩家输入
→ AI 自行决定成功、伤害、奖励或状态
→ 直接修改 GameState
```

## 3. 本阶段不做的内容

- 不让 AI 生成新地图、物品、敌人、技能或任务。
- 不让 AI 自行接取、完成、放弃任务。
- 不让 AI 扣款、加钱、增减 HP/MP/精力或城镇名声。
- 不让 AI 决定命中、伤害、暴击、检定 DC、掉落或随机事件。
- 不实现完全开放的自然语言行动。
- 不实现 AI 长期自主代理或后台自动行动。
- 不允许 AI 生成露骨色情内容。
- 不把 API 密钥、完整存档或未经筛选的事件日志发送给模型。

## 4. 总体架构

新增模块建议：

```text
DasSpiel/ai/
├── __init__.py
├── provider.py          # AIProvider 接口与在线实现
├── context_builder.py   # 最小上下文构建
├── policy.py            # 内容模式、隐私和规则过滤
├── prompts.py           # 白名单加载、组合和渲染隐藏 Markdown 提示词
├── validator.py         # 输出长度、禁区和事实检查
├── cache.py             # event_id 对应叙事缓存
└── service.py           # AI 调用、超时、降级和统计
```

所有提示词正文必须保存在 AI 模块内的隐藏目录，不得硬编码在 Python 文件中：

```text
DasSpiel/ai/.prompts/
├── system_v1.md
├── scene_v1.md
├── scene_user_v1.md
├── combat_v1.md
├── combat_user_v1.md
├── npc_dialogue_v1.md
├── npc_dialogue_user_v1.md
├── companion_v1.md
├── companion_user_v1.md
├── fade_to_black_v1.md
└── fade_to_black_user_v1.md
```

`prompts.py` 只负责：

- 通过固定白名单读取 UTF-8 Markdown 文件。
- 组合公共 `system_v1` 与对应任务提示词。
- 使用 `{{VARIABLE}}` 替换结构化上下文。
- 开发阶段热重载。
- 缺失变量写成“无”，不得把变量内容解释为文件路径。

主程序、事件类型和玩家输入均不能指定任意提示词路径，防止目录穿越或加载隐藏目录之外的文件。

调用链：

```text
GameEvent
  → NarrationContextBuilder
  → NarrationPolicy.filter()
  → NarrationRequest
  → TemplateNarrator 或 AIProvider
  → NarrationValidator
  → NarrationCache
  → UI
```

### 4.1 统一 Narrator 接口

建议接口：

```python
class Narrator:
    def describe(self, event, context) -> NarrationResult:
        ...
```

结果结构：

```text
NarrationResult
  text: str
  source: "template" | "ai" | "cache"
  event_id: str
  prompt_version: str
  safe: bool
  fallback_reason: str | null
```

`TemplateNarrator` 与在线 Narrator 必须实现同一接口，控制器不直接判断模型供应商。

### 4.2 AIProvider 接口

```python
class AIProvider:
    def generate(self, request: NarrationRequest, timeout_seconds: float) -> str:
        ...
```

第一版只接一个在线供应商，但接口不得把供应商专属字段扩散到 `GameState`、控制器或事件数据中。

## 5. 设置与运行模式

在隐藏 `/settings` 中新增 AI 设置，但不显示到普通游戏菜单：

```text
/settings ai off
/settings ai template
/settings ai online
/settings ai status
```

模式：

| 模式 | 行为 |
|---|---|
| `off` | 直接显示引擎固定文本，不调用 Narrator |
| `template` | 使用本地 `TemplateNarrator`，默认且完全离线 |
| `online` | 优先在线 AI，失败时自动回退模板 |

规则：

- 新游戏默认 `template`。
- 旧存档迁移默认 `template`，不得自动启用联网。
- 切换到 `online` 前显示一次联网与上下文说明，并要求明确确认。
- 模式写入存档；API 密钥、服务地址和错误堆栈不得写入存档。
- `/settings nsfw` 与 `/settings ai` 相互独立，但内容过滤始终优先于 AI 模式。

## 6. 结构化叙事请求

建议请求结构：

```json
{
  "request_type": "npc_dialogue",
  "event_id": "evt-00001234",
  "prompt_version": "phase4-v1",
  "language": "zh-CN",
  "content_mode": "off",
  "location": {
    "id": "border_town",
    "name": "边塞镇",
    "time_period": "night"
  },
  "player_public": {
    "name": "旅人",
    "race": "human",
    "level": 3,
    "hp_state": "healthy",
    "energy_state": "normal"
  },
  "town_fame": {
    "value": 34,
    "tier": "小有名气"
  },
  "npc": {
    "id": "brothel_owner",
    "name": "店主",
    "role": "brothel_staff",
    "knowledge_tags": ["knows_local_fame"]
  },
  "event": {
    "type": "ServiceCompleted",
    "facts": ["服务已完成", "报酬已由引擎结算"]
  },
  "allowed_topics": ["greeting", "local_rumor", "quest_hint"],
  "forbidden_claims": ["new_reward", "new_quest", "state_change"]
}
```

请求中只发送叙事必要信息。不得发送：

- 完整存档 JSON。
- RNG 状态。
- API 密钥或本地文件路径。
- 其他城镇的名声。
- NPC 不可能知道的任务细节。
- `content_mode=off` 时的性行为类型、次数和事件描述。

## 7. 城镇名声与 NPC 互动

### 7.1 名声知识边界

城镇名声继续由确定性引擎维护：

```text
local_fame[town_id]: 0～100
```

AI 只能读取当前城镇名声。不同城镇之间默认不传播：

```text
border_town.local_fame != village_breeze.local_fame
```

只有 NPC 数据带有对应知识标签时才允许读取名声：

```text
knows_local_fame
works_in_adult_industry
regular_customer
hears_local_rumors
companion_confidant
```

普通路人、首次到访的外地人和无相关标签 NPC 不得因为模型推测而知道主角名声。

### 7.2 名声等级与允许反应

| 名声 | 等级 | 允许的互动变化 |
|---:|---|---|
| 0～9 | 默默无闻 | 正常初次见面，不提传闻 |
| 10～29 | 有人听闻 | 相关 NPC 可以含蓄试探 |
| 30～59 | 小有名气 | 相关 NPC 可以认出主角、改变称呼 |
| 60～79 | 广为人知 | 相关 NPC 可表现熟悉、期待或谨慎 |
| 80～100 | 城中焦点 | 相关 NPC 默认知道当地传闻，但仍不能知道具体未公开事件 |

AI 可以改变：

- 称呼。
- 语气。
- 寒暄内容。
- 对已登记服务或任务提示的表达方式。

AI 不可以改变：

- 商品价格。
- 服务基础报酬。
- 任务是否开放。
- 检定难度。
- 好感或通用声望。
- 名声数值本身。

### 7.3 `off` 模式下的名声

关闭 NSFW 不会抹除既有世界状态。`off` 模式下：

- 不发送具体接客事件、性行为类型和恢复明细。
- 对相关 NPC 最多发送当前城镇的名声等级和安全反应标签。
- 输出不得提及具体性行为，只能使用“听说过你”“似乎认出了你”等中性表达。
- 新的接客行为无法执行，因此不会继续增长相关名声。

## 8. NPC 数据模型

为固定 NPC 增加数据定义：

```text
id
name
location_id
role
personality_tags
knowledge_tags
allowed_topics
forbidden_topics
quest_links
relationship_source
fallback_dialogue
```

第一批只支持 5～8 个固定 NPC，例如：

- 微风村旅店老板。
- 微风村公会接待员。
- 边塞镇旅店老板。
- 边塞镇风俗店店主。
- 边塞镇相关服务人员。
- 莉莉。
- 遗迹任务相关委托人。

每个 NPC 至少准备三组本地模板：初见、普通重复交谈、特殊状态反馈。在线 AI 失败时直接使用这些模板。

## 9. 第一批 AI 玩法

### 9.1 场景叙事

触发事件：

- `TravelCompleted`
- `SearchResolved`
- `RestCompleted`
- `TimePeriodChanged`

输出限制：

- 40～120 个汉字。
- 只描述数据中存在的地点、时间和结果。
- 不新增出口、敌人、物品或可交互设施。

### 9.2 战斗叙事

AI 输入已经结算的 `CombatActionResolved`：

- 动作者、目标。
- 命中/未命中。
- 伤害值。
- 暴击、状态和倒下标记。

AI 不得改写数字。建议输出 30～100 个汉字。若输出出现与事件不一致的数字，验证器拒绝并回退模板。

### 9.3 NPC 对话

玩家从固定主题中选择：

```text
[1] 问候
[2] 打听当地情况
[3] 询问已登记任务
[4] 谈论当前发生的事件
[Q] 离开
```

AI 只负责生成 NPC 回答。主题是否出现由引擎根据地点、任务状态和 NPC 数据决定。

### 9.4 莉莉互动

AI 可读取：

- 好感等级，不必发送精确数值。
- 已触发的一次性关系事件。
- 当前地点和最近一条允许公开的事件。
- 玩家当前 HP/精力状态等级。

AI 不能增加好感或触发隐藏结局。固定好感事件仍由第三阶段规则结算。

### 9.5 接客淡出叙事

仅在 `content_mode=fade_to_black` 时启用：

- 可以描述接洽、环境、检定后的情绪和魅魔血统恢复感受。
- 过程必须淡出，不描述具体性行为细节。
- 叙事只能引用引擎提供的报酬、HP/精力恢复、名声变化和风险结果。
- 街头应体现快速、高价和危险；风俗店应体现低收入、时间较长但安全。
- `off` 模式下完全不创建此类在线请求。

## 10. 提示词与规则边界

系统提示必须包含：

```text
你是 DasSpiel 的叙事层，不是规则引擎。
所有事实和数值已经由游戏引擎确定。
不得新增奖励、任务、地点、敌人、物品、状态或关系变化。
不得修改输入中的数字和结果。
只输出游戏内叙事文本，不输出 JSON、规则说明或思考过程。
```

不同任务使用独立 Markdown 模板：

- `scene_v1`
- `combat_v1`
- `npc_dialogue_v1`
- `companion_v1`
- `fade_to_black_v1`

提示词版本必须进入缓存键和诊断日志。更新提示词后不得悄悄复用旧版本缓存。

Python 代码中不得再保留系统提示或用户提示正文；测试用 Fake Provider 的固定返回文本不属于提示词。

## 11. 输出验证

`NarrationValidator` 至少检查：

- 输出非空且在长度上限内。
- 不包含控制字符、Markdown 代码块或系统提示泄露。
- 不宣称获得输入中不存在的金钱、物品、经验、等级或任务。
- 战斗数字与事件一致。
- 不出现不存在的地点、NPC 或敌人专名。
- `off` 模式不出现接客和性行为细节。
- `fade_to_black` 不出现露骨过程描述。

验证失败处理：

```text
拒绝 AI 文本
→ 记录安全错误码
→ 使用 TemplateNarrator
→ 不影响 GameState
```

第一版不做第二次自动重试，避免延迟、费用和重复不安全输出。

## 12. 超时、缓存与离线降级

### 12.1 调用限制

建议默认值：

| 参数 | 值 |
|---|---:|
| 单次超时 | 8 秒 |
| 输入目标上限 | 1200 tokens |
| 输出目标上限 | 180 tokens |
| 同一事件重试 | 0 次 |
| 连续失败熔断 | 3 次 |
| 熔断时间 | 10 分钟 |

熔断后当前会话自动使用模板，不反复等待在线服务。

### 12.2 叙事缓存

缓存键：

```text
event_id
+ request_type
+ prompt_version
+ content_mode
+ relevant_context_hash
```

缓存 AI 已通过验证的文本，保证读档后重复查看同一事件时不重新生成不同描述。

缓存只保存叙事文本、来源和提示词版本，不保存 API 密钥、完整请求或供应商内部信息。

### 12.3 降级顺序

```text
有效缓存
→ 在线 AI
→ TemplateNarrator
→ 引擎固定 message
```

任何一级失败都不能阻塞保存、战斗结算、任务推进和退出游戏。

## 13. 隐私与安全

- 联网必须由玩家主动开启。
- 第一次开启时说明会发送“经过筛选的游戏事件和当前场景信息”。
- 默认不发送玩家自由输入；第一版 NPC 对话只使用固定主题。
- API 密钥从环境变量或本机独立配置读取，不写入仓库和存档。
- 诊断日志只记录请求类型、事件 ID、耗时、结果来源和错误码。
- 不记录完整提示词、AI 原始不安全输出或用户本机路径。
- NPC 名称、地点和剧情数据视为游戏内容，不包含真实个人信息。
- 所有角色创建仍要求年龄不低于 18。

## 14. 存档 V3 迁移

实现与 B.8 共用同一迁移管线。当前正式存档仍为 V1，因此必须支持 V1→V2→V3；若开发期间存在 V2 测试存档，也必须能从 V2 继续迁移。

V3 的 AI 字段新增：

```text
ai_mode: "template"
narration_cache: dict
prompt_versions: dict
ai_consent_shown: false
```

不进入存档：

```text
api_key
provider_endpoint
raw_request
raw_unsafe_response
exception_stack
```

迁移旧存档时默认 `ai_mode=template`。迁移函数同时处理 Gate A 的接客次数、城镇名声、伙伴事件、结局、事件序号和事务幂等字段。加载未来版本必须安全拒绝。

## 15. 自动测试计划

除 B.9 的 Gate A 测试外，新增 AI 测试：

```text
tests/test_narration_context.py
tests/test_narration_policy.py
tests/test_narration_validator.py
tests/test_narration_cache.py
tests/test_ai_fallback.py
tests/test_npc_fame_context.py
tests/test_ai_settings.py
tests/test_phase4_offline_playthrough.py
```

使用 `FakeAIProvider`，自动测试不得访问真实网络。

### 15.1 必测场景

#### 规则隔离

- AI 返回“获得 999 金”时被拒绝，余额不变。
- AI 宣称任务完成时被拒绝，任务状态不变。
- AI 超时、抛异常、返回空文本时回退模板。
- AI 输出是否成功均不改变 RNG 状态。

#### 城镇名声

- 边塞镇名声不会进入微风村 NPC 上下文。
- 没有 `knows_local_fame` 的 NPC 收不到名声字段。
- 相关 NPC 按 0、10、30、60、80 边界获得正确反应标签。
- AI 输出不能直接修改名声。

#### 内容模式

- `off` 模式不创建接客叙事请求。
- `off` 模式只允许相关 NPC 获得中性名声等级，不含来源事件。
- `fade_to_black` 请求可包含已结算恢复和名声变化，但不包含露骨过程。
- 验证器拒绝越界文本并回退模板。

#### 缓存与存档

- 同一事件、相同上下文重复请求命中缓存。
- 提示词版本变化后不命中旧缓存。
- V2 存档迁移后默认模板模式。
- 缓存往返保存后文本和来源不变。
- 存档中不存在 API 密钥和原始请求。

#### 离线完整流程

- Provider 不可用时，从新角色推进到普通结局。
- 所有核心事件均有模板输出。
- 断网不会增加菜单等待或产生未处理异常。

## 16. 施工批次

### 批次 0：测试基线

- 建立 Gate A 自动测试目录。
- 用失败用例固定部分添加背包、零精力重复扣血、旧暴露度和损坏存档等现状。
- 保持现有 AI Prompt 加载冒烟测试。

### 批次 1：交易与休息

- 无副作用背包预检、事务 ID 和回滚。
- `rest_until_night` 数据、引擎和菜单。
- 交易与休息测试全部通过。

### 批次 2：接客、城镇名声和魅魔恢复

- 删除 exposure，迁移为 `local_fame`。
- 重做风俗店/街头服务数据、分类、收入和风险。
- ServiceQuote、幂等确认与性行为恢复。
- 同城名声隔离测试通过。

### 批次 3：战斗、伙伴与结局

- 统一实体回合生命周期和 RNG 注入。
- 修复零精力、状态持续时间和伙伴治疗。
- 固定好感事件与 `ending_id`。

### 批次 4：V3 存档与 Gate A 全流程

- V1→V2→V3 顺序迁移、版本校验和 `.bak` 回退。
- 事件序号、稳定存档边界和确定性回归。
- 无 AI 完整通关测试通过；至此 Gate A 才算完成。

### 批次 5：AI 接口与模板收口

- 复核统一 `Narrator`、`NarrationResult` 和现有 AIService 接线。
- 补齐全部核心事件的 `TemplateNarrator`。
- 保持所有提示词位于隐藏 Markdown 文件，Python 只做白名单加载和变量渲染。

### 批次 6：上下文、策略、验证与缓存

- NPC 知识标签和城镇名声隔离。
- `off` / `fade_to_black` 过滤。
- 输出验证、上下文哈希缓存和 `/settings ai` V3 持久化。

### 批次 7：在线 Provider 与固定 NPC

- Gate A 通过后才启用单一在线 Provider。
- 超时、熔断、错误码和模板回退。
- 接入 5～8 个固定 NPC 和莉莉；只提供固定主题，不接自由输入。
- 自动测试继续使用 Fake Provider，不访问真实网络。

### 批次 8：合并全流程验收

- 确定性核心路径。
- 在线成功路径。
- 在线失败和完全离线路径。
- NSFW 两种模式与 AI 三种模式组合。

## 17. 第四阶段完成定义

以下条件必须全部满足：

1. 所有 Gate A 与 AI 自动测试通过，`compileall` 无错误。
2. 失败购买不会部分填充堆叠、扣钱或写成功日志；重复事务不重复结算。
3. 旅店可从白天快进到 18:00，夜间请求不扣钱、不改时间。
4. 全局 `exposure` 已从运行时模型删除，V1 存档可迁移为按城镇保存的 `local_fame`。
5. 风俗店低收入且安全；街头只有快速高价的 `sexual` 服务并使用风险表。
6. 性行为按结果恢复魅魔血统角色的 HP/精力，陪酒和表演不恢复。
7. 两种入口合计每日最多 3 次，预览不消耗 RNG，同一 quote 只提交一次。
8. 玩家与敌人的状态按精确回合数结算；零精力每个玩家回合只扣 1 HP。
9. 所有随机行为共享主 RNG，相同存档和输入产生相同数值与事件序列。
10. 莉莉使用自身 MP/属性治疗，固定事件可令好感正常达到 70。
11. 普通与隐藏结局分别保存 `ending_id` 并显示不同文本。
12. V1 存档可迁移到 V3，未来版本安全拒绝，主档损坏可读取 `.bak`。
13. AI 无法直接或间接修改任何 `GameState` 数值。
14. 所有在线请求都经过最小上下文、同城知识边界和内容策略过滤。
15. `off` 模式不发送具体接客事件；`fade_to_black` 不生成露骨内容。
16. AI 超时、异常、越界输出和断网均能立即回退模板。
17. 相同事件与上下文优先读取已验证缓存。
18. API 密钥、完整存档和原始敏感上下文不进入存档或诊断日志。
19. 固定 NPC 对话不能发奖励、完成任务、改变价格或修改名声。
20. 在线 AI 关闭时仍可从新角色完整推进到普通结局。
21. 自动测试使用 Fake Provider，不访问真实网络。
22. 玩家可以通过隐藏 `/settings ai` 查看和修改 AI 模式。

## 18. 第五阶段候选方向

第四阶段稳定后再评估：

- 受白名单约束的自然语言意图解析。
- 更丰富但仍固定主题的 NPC 对话。
- 城镇间传闻传播的确定性规则。
- 对叙事风格的玩家偏好设置。
- 可选的流式文本显示。

这些功能应另建第五阶段计划，不得在第四阶段施工时顺带加入。
