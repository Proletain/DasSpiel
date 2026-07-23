# DasSpiel MVP Phase 5 实施计划

> 计划日期：2026-07-20  
> 前置依据：`GameOC_MVP_Phase4_Acceptance.md`  
> 阶段定位：**Phase 4 收口 + 主角结构化设定 + AI 事件流整合**  
> 修订：以“淫乱度”替代“本地名声”；风俗店、街头与战斗性行为使用统一结算层

## 1. 阶段目标

Phase 5 不直接扩张开放世界或自由文本指令。它首先完成 Phase 4 未通过的确定性规则、存档和 AI 基础设施，然后将 `GameOC.md` 中的主角设定转为程序可用的结构化数据，并让 AI 在不改变游戏数值的前提下为已结算事件生成叙事。

完成后应具备以下体验：

1. 玩家可以稳定移动、战斗、休息、交易、接客、保存和读档。
2. NPC 对话可以读取人格、知识、话题范围和主角在当前城镇的淫乱度。
3. 主角的公开身份、隐私与血统设定能够按知情边界进入提示词。
4. 旅行、搜索、休息、战斗和服务结算后，可选地使用 AI 增强文本。
5. AI 关闭、不可用或输出不合法时，本地模板仍可完成全部玩法。

## 2. 非目标

本阶段暂不实现：

- 完全自由的自然语言行动解析。
- 让 AI 创建或修改任务奖励、敌人属性、掉落和经济数值。
- AI 自行决定 NPC 是否知道主角秘密。
- 长期向量记忆或跨存档云端记忆。
- 程序运行时直接解析整份 `GameOC.md`。
- 大规模新增地图、职业、装备和主线章节。
- 将 AI 作为游戏运行的必需依赖。

## 3. 强制架构边界

所有 AI 接入必须遵守：

```text
玩家指令
  -> 确定性规则层验证
  -> GameState 结算数值并生成结构化事件
  -> 保存确定性结果
  -> 构建最小必要 AI 上下文
  -> AI 或本地模板生成叙事
  -> 验证文本
  -> 显示文本，不回写规则状态
```

以下数据只能由规则层修改：

- HP、MP、精力及上限
- 金、银、铜与背包物品
- 经验、等级、属性与技能
- 时间、地点与天气状态
- 任务、事件标记与结局标记
- NPC 好感和各城镇淫乱度
- 接客次数、风险与恢复量
- 战斗命中、伤害、状态与掉落
- 随机数状态

## 4. 实施门禁

Phase 5 分为三个门禁，必须顺序通过。

### Gate A：Phase 4 确定性收口

没有通过 Gate A 时，不得开始大范围 AI 事件接入。

### Gate B：主角与 NPC 上下文

只有结构化数据、知情边界和本地模板完成后，才允许将上下文交给在线 Provider。

### Gate C：AI 事件流与最终回归

AI 接入必须保持关闭时完整可玩，并通过状态隔离、缓存和安全测试。

## 5. Batch 0：建立回归测试基线

### 5.1 目录与工具

新增：

```text
tests/
  test_inventory.py
  test_transactions.py
  test_services.py
  test_combat_status.py
  test_quests.py
  test_save_migration.py
  test_npc_dialogue.py
  test_ai_service.py
  test_ai_context.py
  test_full_flow.py
```

优先使用 Python 标准库 `unittest`，避免测试框架成为额外安装依赖。

### 5.2 基线要求

- 每个当前已知缺陷先建立失败测试，再修复实现。
- 测试必须使用固定种子。
- 测试不得访问网络。
- 每个测试使用临时存档路径，不覆盖玩家存档。
- 为关键对象增加状态快照辅助函数，便于验证失败前后完全相等。

## 6. Batch 1：修复运行时阻断项

### 6.1 NPC 对话入口

- 将 NPC 数据从正确模块导入。
- `[T]` 和 `/talk` 共用同一个入口函数。
- 当前地点无 NPC 时返回正常提示，不抛异常。
- 话题输入无效时不消耗时间、不改变好感。

### 6.2 AIService 生命周期

- 新游戏始终创建 AIService。
- 读入没有 AI 字段的旧存档时创建默认实例。
- 离线模式不创建网络连接。
- Provider 不可用时自动回退本地模板。

### 6.3 设置解耦

状态中分别保存：

```python
content_mode: str          # off / fade / on
ai_mode: str               # off / online
ai_consent_shown: bool
```

要求：

- `/settings nsfw ...` 只修改 `content_mode`。
- `/settings ai ...` 只修改 `ai_mode`。
- 第一次启用在线 AI 时显示联网提示，确认结果写入存档。
- 禁止在提示词、日志或存档中保存 API 密钥。

## 7. Batch 2：交易与库存原子化

### 7.1 库存写入计划

为添加物品建立两阶段流程：

```text
plan_add_item(item_id, qty)
  -> 验证数量和物品存在
  -> 计算需要填充的现有堆叠
  -> 计算需要的新槽位
  -> 容量不足则返回失败且不修改状态
  -> commit_add_plan(plan)
```

### 7.2 统一交易对象

建议新增：

```python
TransactionResult:
  transaction_id
  success
  reason
  money_delta_copper
  inventory_delta
  state_version_before
  state_version_after
```

购买、出售、任务奖励、战利品和服务收费都使用相同的预检与提交原则。

### 7.3 幂等性

- 同一 `transaction_id` 重复提交只能生效一次。
- 失败交易不得改变金钱、库存、时间、任务或 RNG。
- UI 预览不消耗随机数。

## 8. Batch 3：时间、接客、淫乱度与统一性行为结算

### 8.1 旅店快进到夜晚

新增独立操作 `rest_until_night`：

- 若当前时间早于夜晚开始时间，推进到当天夜晚。
- 若已处于夜晚，明确推进到次日夜晚或拒绝操作；推荐推进到次日夜晚，并在 UI 中清楚提示。
- 推进时间必须触发正常的日期跨越和每日计数重置。
- 恢复数值由服务配置给出，不能只写叙事文本。

建议初始参数：

```yaml
night_start_hour: 20
rest_until_night:
  price_copper: 800
  hp_restore_ratio: 0.35
  mp_restore_ratio: 0.35
  energy_restore: 40
```

最终数值集中放入配置模块，避免散落在控制器。

### 8.2 以淫乱度替代暴露度

删除运行时 `exposure` 和计划中的 `local_fame` 依赖，新增：

```python
town_lewdness: dict[str, int]
```

淫乱度沿用“同一城镇内传播和生效”的边界：键为 `town_id`，值为主角在该城镇的淫乱度。它是持久的社会认知与行为倾向参数，不是即时欲望值，也不取代 NPC 好感。

建议范围：`0..100`。

建议分层：

| 数值 | 层级 |
|---:|---|
| 0 到 9 | 清白无闻 |
| 10 到 29 | 略有传闻 |
| 30 到 49 | 作风开放 |
| 50 到 74 | 淫名在外 |
| 75 到 100 | 声名狼藉 |

淫乱度必须参与确定性规则判断，而不仅是 AI 文本参数。首轮允许影响：

- NPC 对话语气、称呼、传闻内容和可选话题。
- 风俗店与街头相关服务的解锁、报价修正或风险权重。
- 某些 NPC 的好感修正，但具体正负由 NPC 人格和角色规则决定。
- 敌人是否尝试色诱或性战技能，以及相关抵抗难度修正。
- 特定事件、成就和分支条件。

约束：

- NPC 好感、阵营关系和淫乱度保持为不同字段。
- 淫乱度不能替代玩家选择、同意检查、命中判定或技能成功判定。
- AI 只能读取最终的数值、层级和已触发判断，不能自行增减淫乱度或解锁内容。
- 其他城镇默认不读取当前城镇的淫乱度；如需传播，必须由规则层产生明确的传闻传播事件。

### 8.3 服务分类

统一服务字段：

```python
service_category: str      # lodging / drinking / sexual
venue_type: str            # inn / brothel / street
duration_minutes: int
base_price_copper: int
risk_profile: str
lewdness_delta: int
```

约束：

- 街头只允许 `sexual`。
- 街头不得出现陪酒。
- 风俗店可提供陪酒和性服务。
- 风俗店收入偏低但风险低。
- 街头收入更高、耗时更短且风险更高。

建议首轮平衡参数：

| 场所  | 类型      |     耗时 |   基础收入 | 风险  | 淫乱度变化 |
| --- | ------- | -----: | -----: | --- | ---: |
| 风俗店 | 陪酒      | 120 分钟 | 1800 铜 | 低   |   +1 |
| 风俗店 | 性服务     | 120 分钟 | 2600 铜 | 低   |   +2 |
| 街头  | 性服务oral |   30分钟 |  2100铜 | 重   |   +2 |
| 街头  | 性服务本番   |  60 分钟 | 3600 铜 | 高   |   +4 |

这些是测试用初始值，实际平衡应通过模拟和试玩调整。

### 8.4 风险结算

风险必须生成结构化结果，例如：

```python
ServiceRiskResult:
  outcome_id
  payment_delta
  hp_delta
  energy_delta
  status_added
  lewdness_delta
```

同一次服务只进行一次风险结算，禁止重复扣钱。

### 8.5 统一性行为结算层

风俗店、街头以及战斗中的色诱/性战不能各自维护一套恢复和状态逻辑。新增唯一入口，例如：

```python
resolve_sexual_interaction(state, request, rng) -> SexualInteractionResult
```

请求至少包含：

```python
SexualInteractionRequest:
  interaction_id
  origin                 # brothel / street / combat_seduction / combat_sexual
  actor_id
  target_ids
  location_id
  action_id
  outcome                # completed / resisted / interrupted / failed
  intensity_tier
  duration_minutes
  payment_copper
  risk_profile
```

结算结果至少包含：

```python
SexualInteractionResult:
  interaction_id
  success
  origin
  hp_delta
  mp_delta
  energy_delta
  lewdness_delta
  status_added
  status_removed
  payment_delta_copper
  time_advanced_minutes
  event_id
```

统一流程：

```text
来源系统完成前置判定
  -> 构造 SexualInteractionRequest
  -> 统一结算淫乱度、魅魔血统和资源变化
  -> 来源系统处理自身特有结果
  -> 生成一个结构化事件
  -> AI 或本地模板仅描述结果
```

来源系统仍负责各自特有规则：

- 风俗店、街头负责报价、收费、收入、耗时和场所风险。
- 战斗系统负责行动顺序、命中/抵抗、敌我目标、伤害、胜负和逃跑。
- 统一性行为层只处理所有来源共有的淫乱度、魅魔血统、资源恢复、通用状态与事件字段。

约束：

- 同一 `interaction_id` 只能提交一次，避免重复恢复或重复增加淫乱度。
- `resisted`、`interrupted`、`failed` 是否产生部分影响必须由配置明确，不能由 AI 判断。
- 战斗色诱成功不必然等于性行为完成；只有进入配置允许的完成阶段才调用完整结算。
- 服务次数只由风俗店和街头服务增加；战斗性战不占用每日接客次数。
- 战斗性战不产生服务收入，除非另有明确的剧情奖励事件。
- 所有资源变化和状态变化发生在 AI 叙事之前。

### 8.6 魅魔血统影响

任何来源的性行为完成后，若主角具有魅魔血统，统一性行为结算层对主角执行恢复。因此风俗店、街头、战斗色诱和战斗性战遵循同一基础公式。

建议初始公式：

```text
HP 恢复 = max(2, floor(max_hp × 0.10))
精力恢复 = max(8, floor(max_energy × 0.20))
```

约束：

- 不超过各自上限。
- 非性行为不触发。
- 被抵抗、失败或中止时默认不触发完整恢复；若设计部分恢复，必须配置明确倍率。
- 战斗来源的恢复在对应行动结算点生效，并立即影响后续回合。
- 每个 `interaction_id` 只能触发一次血统效果。
- 恢复量写入结构化事件，AI 只能复述。

建议为不同结果提供倍率配置：

```yaml
succubus_effect_multipliers:
  completed: 1.0
  interrupted: 0.0
  resisted: 0.0
  failed: 0.0
```

## 9. Batch 4：战斗状态、随机数与伴侣

### 9.1 状态生命周期

定义统一阶段：

```text
round_start
actor_turn_start
actor_action
actor_turn_end
round_end
```

每个状态声明触发阶段和持续时间递减阶段。防御至少要覆盖下一次敌方攻击。

### 9.2 零精力惩罚

- 每个完整回合最多触发一次。
- 由全局回合结算器执行。
- 多敌人不得增加触发次数。

### 9.3 唯一随机源

- 所有命中、伤害、状态、掉落、服务风险和事件选择都从 `GameState.rng` 获取随机值。
- 业务模块不得自行构造 `GameRandom(0)`。
- 读档后 RNG 状态必须连续。

### 9.4 莉莉好感事件

加入固定事件 ID，例如：

```text
lily_joined
lily_first_heal
lily_ruins_truth
lily_trust_confession
lily_hidden_ending_ready
```

每个事件必须有：

- 明确触发条件
- 是否只能触发一次
- 好感变化
- 结构化事件数据
- 本地模板文本

AI 不得自行增加好感或解锁结局。

### 9.5 战斗色诱与性战接入

战斗系统新增或整理两类动作：

```text
seduction       色诱：施加诱惑、削弱、控制或进入性战前置状态
sexual_combat   性战：在前置条件成立时执行性行为类战斗动作
```

推荐判定顺序：

```text
检查技能与内容模式
  -> 检查目标类型、免疫、状态和前置条件
  -> 消耗行动资源
  -> 使用 GameState.rng 进行命中或抵抗判定
  -> 结算战斗特有效果
  -> 若达到性行为完成阶段，调用统一性行为结算层
  -> 将 SexualInteractionResult 合并进 CombatEvent
```

战斗系统不得复制魅魔恢复公式或淫乱度计算。它只传入来源、结果、强度、目标和位置，然后消费统一结算结果。

至少配置以下参数：

- 色诱命中使用的属性与目标抵抗属性。
- 可被色诱/性战的目标标签和免疫标签。
- 前置状态及其持续时间。
- 行动消耗的 MP、精力或冷却。
- 完成、中断、抵抗分别对应的统一结算倍率。
- 淫乱度对敌方行为选择和抵抗难度的修正上限。
- 魅魔血统恢复在单回合、单场战斗中的触发上限。

为防止恢复循环破坏战斗平衡，建议首版加入：

```yaml
sexual_combat:
  succubus_recovery_per_round_limit: 1
  succubus_recovery_per_battle_limit: 3
  lewdness_modifier_cap: 3
```

具体上限后续通过战斗模拟调整，但首版不得无限触发。

### 9.6 结局标识

用稳定 ID 替代单一布尔值：

```python
unlocked_endings: set[str]
selected_ending_id: str | None
```

隐藏结局必须有独立判定、独立展示和存档字段。

## 10. Batch 5：Schema 3 存档与恢复

### 10.1 目标版本

Phase 5 完成时：

```text
schema_version = 3
game_version = 0.3.0
```

### 10.2 迁移链

使用逐级迁移：

```text
Schema 1 -> Schema 2 -> Schema 3
```

Schema 3 至少包含：

- `town_lewdness`
- 已提交的统一性行为 `interaction_id`
- 统一的每日服务次数
- `content_mode`
- `ai_mode`
- `ai_consent_shown`
- 稳定事件 ID
- 交易幂等记录
- 伴侣固定事件标记
- 结局 ID 集合
- AI 缓存版本信息

### 10.3 迁移验证

迁移后检查：

- 必填字段存在。
- 枚举值合法。
- HP/MP/精力未超过上限。
- 货币与物品数量非负。
- 地点、任务和 NPC ID 可解析。
- 未来未知 Schema 明确拒绝，不尝试猜测。

### 10.4 备份回退

- 保存前保留上一份有效存档为 `.bak`。
- 主存档解析或校验失败时尝试 `.bak`。
- 回退成功时明确提示玩家。
- 不得静默覆盖损坏文件。

## 11. Batch 6：导入主角结构化设定

### 11.1 数据源原则

`GameOC.md` 是设计来源，不是运行时配置。由开发者人工提取稳定字段到代码或数据文件，避免大纲措辞变化破坏程序。

建议新增：

```text
DasSpiel/data/protagonist.py
```

### 11.2 建议数据结构

```python
PROTAGONIST_PROFILE = {
    "identity": {...},
    "appearance": {...},
    "public_background": {...},
    "private_background": {...},
    "bloodline": {...},
    "personality_baseline": {...},
    "speech_style": {...},
    "boundaries": {...},
}
```

### 11.3 知情级别

每条设定必须标注可见性：

```text
public      所有人可以知道
familiar    熟人或达到条件的 NPC 可以知道
private     只有主角与已授权剧情知道
supernatural  仅特定感知、调查或事件解锁后知道
```

NPC 提示词只能收到其当前有权知道的字段。

### 11.4 可变状态与固定设定分离

固定设定存放于 `PROTAGONIST_PROFILE`；会变化的内容继续放在 GameState，例如：

- 当前装备和外观状态
- HP、精力和金钱
- 当前地点与时间
- 已揭示的身份信息
- 各城镇淫乱度
- NPC 好感与知情标记

### 11.5 主角提示词文件

按 `AI_PROMPT_STORAGE.md` 的约定，为主角相关提示词预留独立文件，例如：

```text
DasSpiel/ai/.prompts/protagonist_public.md
DasSpiel/ai/.prompts/protagonist_private.md
DasSpiel/ai/.prompts/protagonist_voice.md
DasSpiel/ai/.prompts/protagonist_bloodline.md
```

注意：

- 私密文件存在不代表每次请求都加载。
- 加载器根据知情级别选择片段。
- 所有新文件加入明确白名单。
- 提示词版本升级为 `phase5-v1`。

## 12. Batch 7：NPC 对话上下文与玩法

### 12.1 对话请求

NPC 请求至少包含：

```python
NPCDialogueRequest:
  event_id
  npc_id
  selected_topic
  location_id
  time_segment
  npc_personality_tags
  npc_knowledge_tags
  allowed_topics
  relationship_tier
  town_lewdness_value
  town_lewdness_tier
  known_protagonist_facts
```

### 12.2 知识过滤

- 玩家选择的话题必须在 `allowed_topics` 中。
- NPC 只能谈论其 `knowledge_tags` 允许的事实。
- 主角秘密由事件标记解锁，不能由模型猜中后自动变成事实。
- 对越权话题使用角色化的“不知道、拒绝或转移话题”模板。

### 12.3 淫乱度影响

当前城镇的淫乱度影响互动语气和相关确定性判断，但不直接替代 NPC 人格或好感：

- 同一城镇内的相关 NPC 可表现出认识、议论或偏见。
- 其他城镇默认不知道，除非有传播事件。
- 风俗店店主、公会接待员和旅店老板对相同淫乱度可以有不同态度。
- AI 请求同时接收原始数值、层级和规则层已经选定的反应标签，不能自行决定价格、解锁或好感变化。
- 对话模板必须允许 NPC 因人格不同而表现为赞赏、利用、担忧、冷淡或排斥，避免所有 NPC 使用同一种反应。

### 12.4 本阶段 NPC 玩法范围

允许：

- 问候
- 打听地点或任务线索
- 询问休息和服务
- 与莉莉交谈
- 触发预定义好感事件

暂不允许：

- AI 自由生成新任务。
- AI 自由修改价格。
- AI 直接决定 NPC 加入队伍。
- AI 生成永久世界事实。

## 13. Batch 8：AI 事件流接入

### 13.1 统一叙事请求

规则层生成 `GameEvent` 后，由适配器映射为叙事类型：

| 游戏事件 | 叙事入口 |
|---|---|
| 旅行抵达、地点变化 | `narrate_scene` |
| 搜索结果 | `narrate_scene` |
| 休息、快进到夜晚 | `narrate_scene` |
| 命中、伤害、状态、胜败 | `narrate_combat` |
| 风俗店或街头非性服务 | `narrate_service` |
| 风俗店、街头或战斗性行为 | `narrate_sexual_interaction` |
| NPC 话题选择 | `narrate_npc` |

可将旧 `narrate_brothel` 重命名为更通用的 `narrate_service`。性行为叙事再统一进入 `narrate_sexual_interaction`，根据 `origin` 选择场所或战斗模板，避免在不同系统重复实现内容模式与提示词路由。

### 13.2 接入顺序

1. 旅行与抵达。
2. 搜索。
3. 普通休息与快进到夜晚。
4. 战斗结束摘要。
5. 单回合战斗叙事。
6. 风俗店和街头服务。
7. 统一性行为叙事，包括战斗来源。
8. NPC 对话。

先接低频、易验证的结果摘要，再接高频战斗文本，避免输出速度影响核心循环。

### 13.3 本地模板始终保留

每种事件必须先有完整本地模板。AI 文本是增强层，不是唯一显示文本。

推荐策略：

```text
规则结算成功
  -> 立即显示简短确定性结果
  -> AI 开启时请求增强叙事
  -> 成功则追加显示
  -> 失败则显示本地模板
```

### 13.4 统一性行为叙事上下文

`narrate_sexual_interaction` 只接收已经提交的 `SexualInteractionResult` 和经过过滤的角色上下文：

```python
SexualNarrationContext:
  event_id
  interaction_id
  origin
  outcome
  actor_display_name
  target_display_names
  location_name
  hp_delta
  mp_delta
  energy_delta
  lewdness_before
  lewdness_after
  lewdness_tier
  statuses_changed
  content_mode
```

提示词可按 `origin` 选择不同任务模板，但必须复用同一上下文构建器、内容策略和验证器。AI 不得补写未发生的动作、改变完成阶段、扩大恢复量或推断未公开的主角设定。

NPC 普通对话则读取当前城镇淫乱度及规则层给出的反应标签；模型负责表现语气，不负责决定阈值判断。

## 14. Batch 9：AI 安全、缓存与 Provider

### 14.1 内容模式

- `off`：敏感事件不调用 Provider，直接使用安全淡出模板。
- `fade`：可调用 Provider，但只允许含蓄摘要。
- `on`：仍受项目内容策略和年龄前提限制。

过滤必须发生在 Provider 调用之前。

### 14.2 请求不可变

Policy 不应原地修改共享请求对象。应返回过滤后的副本，避免缓存键、日志和调用方观察到不一致状态。

### 14.3 缓存键

```text
event_id
request_type
prompt_version
content_mode
normalized_context_hash
provider_model_id
```

上下文改变必须生成不同缓存项。

### 14.4 输出验证

验证器至少检查：

- 输出长度。
- 禁止内容。
- 不得出现输入中不存在的角色名。
- 不得篡改结算数字。
- 不得宣称获得未结算的物品、金钱、任务或好感。
- 不得泄露 NPC 无权知道的主角信息。

验证失败时只回退本地模板，不尝试从 AI 文本解析规则结果。

### 14.5 真实 Provider

在前述测试全部通过后，才加入可选在线 Provider：

- 使用环境变量读取凭据。
- 设置明确超时。
- 记录错误类型，不记录密钥和完整私密上下文。
- 支持 Fake Provider 用于测试。
- 无网络时游戏完全可玩。

## 15. 数值与配置清单

Phase 5 必须把以下参数集中到可审查的配置中：

### 角色资源

- `max_hp`
- `max_mp`
- `max_energy`
- 普通休息恢复量
- 快进到夜晚恢复量
- 零精力惩罚
- 魅魔性行为恢复公式
- 魅魔效果的完成/中断/抵抗倍率
- 战斗中每回合、每场的魅魔恢复触发上限

### 服务经济

- 每日服务次数上限
- 各服务耗时
- 各服务基础收入
- 各服务风险概率
- 失败、偷窃、受伤的损失范围
- 各服务的淫乱度变化

### 淫乱度与统一性行为

- 淫乱度数值范围和层级阈值
- 各来源、行为和结果对应的淫乱度变化
- 淫乱度对 NPC、价格、事件与战斗判断的修正表及修正上限
- 传闻跨城镇传播条件
- 性行为来源、完成阶段和结果倍率
- 统一结算的幂等记录容量
- 色诱命中、目标抵抗、免疫标签和前置状态

### 时间

- 白天、傍晚、夜晚分界
- 休息推进分钟数
- 跨日重置项目

### AI

- 请求超时
- 最大输出长度
- 缓存容量
- 提示词版本
- 各事件是否允许调用 AI

任何恢复行为都必须明确依赖 HP、MP 或精力字段，不能只存在“恢复了”这一文本效果。

## 16. 测试矩阵

### 16.1 确定性测试

- 相同种子和相同输入得到相同结算。
- 开启或关闭 AI 不影响结算结果和 RNG 状态。
- 保存、读档后继续操作与不中断流程一致。
- 背包满时所有失败交易完全回滚。
- 多敌人时零精力伤害每轮一次。
- 防御影响下一次有效攻击。
- 同一 `interaction_id` 重复提交不会重复恢复或增加淫乱度。
- AI 开关不影响统一性行为结算结果。

### 16.2 服务测试

- 街头列表没有陪酒。
- 风俗店与街头使用不同收益、耗时和风险。
- 每日次数跨两种场所统一计数。
- 淫乱度只修改行为发生的城镇。
- 风俗店、街头和战斗性行为共用同一结算入口。
- 魅魔恢复只在达到配置定义的性行为完成阶段后发生。
- 战斗性战不增加每日接客次数，也不产生服务收入。
- 被抵抗、中断和失败的性行为按配置倍率结算。
- HP 与精力不会超过上限。

### 16.3 NPC 与主角上下文测试

- 未加入时不显示莉莉。
- NSFW off 隐藏敏感 NPC。
- NPC 无法收到不在其知识范围内的主角秘密。
- 选择的话题准确进入请求。
- 同一角色在不同城镇的淫乱度不串用。
- 同一淫乱度下，不同人格 NPC 可以获得不同的规则反应标签。
- AI 失败时仍能完成本地对话。

### 16.4 AI 测试

- off 模式敏感事件 Provider 调用次数为 0。
- Provider 异常、超时、不安全文本均回退。
- 两个不同上下文不共享错误缓存。
- AI 调用前后 GameState 深度快照一致。
- 输出虚构数字或奖励时被验证器拒绝。

### 16.5 存档测试

- Schema 1、2 示例存档迁移到 Schema 3。
- 未知未来 Schema 被拒绝。
- 主存档损坏时读取 `.bak`。
- `event_id` 和 `transaction_id` 往返保持不变。
- AI 设置、同意状态、各城镇淫乱度、性行为幂等记录和伴侣事件正确保存。

## 17. 人工验收流程

至少完整执行一次：

1. 创建新游戏。
2. 查看状态并购买物品。
3. 移动、搜索并触发战斗。
4. 使用防御、消耗品、色诱或性战动作完成战斗回归。
5. 在旅店普通休息并快进到夜晚。
6. 分别体验风俗店和街头服务。
7. 验证收入、耗时、风险、次数和当前城镇淫乱度。
8. 与当前地点 NPC 对话。
9. 开启在线 AI 并确认联网提示。
10. 分别测试 content mode off/fade/on。
11. 招募莉莉并触发至少一个固定好感事件。
12. 保存、退出、读档后重复一项随机操作。
13. 断开 Provider，再确认核心流程继续可玩。

## 18. 完成定义

Phase 5 只有在以下条件全部满足时才算完成：

- Phase 4 验收报告中的 P0 和高优先级缺陷全部关闭。
- `tests/` 自动化测试全部通过。
- 不再存在运行时暴露度逻辑。
- 各城镇淫乱度已进入规则层、存档、NPC 上下文和相关玩法判断。
- 街头只提供性行为类服务。
- 风俗店、街头和战斗性行为共用唯一的统一结算入口。
- 魅魔血统影响由统一规则层实际修改 HP/精力，并有战斗触发上限。
- 色诱成功与性行为完成是两个可独立验证的阶段。
- 主角设定已结构化，并按知情级别过滤。
- NPC 对话入口、话题和可见性可用。
- 旅行、搜索、休息、战斗和服务至少拥有结果级 AI 叙事接入。
- AI 关闭或失败时全部玩法可完成。
- AI 调用不修改确定性状态或 RNG。
- Schema 3 迁移、事件 ID、备份恢复测试通过。
- 完整人工验收流程无阻断问题。

## 19. 推荐施工顺序

```text
测试基线
  -> NPC/AI 初始化阻断修复
  -> 原子交易
  -> 时间/服务/淫乱度/统一性行为结算
  -> 战斗状态与统一 RNG
  -> Schema 3 与备份恢复
  -> 莉莉事件与结局
  -> 主角结构化设定
  -> NPC 知识上下文
  -> AI 事件流
  -> 真实 Provider
  -> 全量自动化与人工验收
```

主角设定可以在本阶段导入，但应位于确定性收口之后、AI 事件流接入之前。这样既能尽早建立角色语气和知识边界，又不会让新增提示词掩盖底层规则缺陷。
