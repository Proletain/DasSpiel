# DasSpiel Phase 5 — Step 6 交谈交互重构指挥文件

> 工作单元：`PH5-DIALOGUE-06`  
> 核心目标：以 `T` 建立可选择交谈对象的统一入口；普通 NPC 使用连续话题页；当前搭档使用自然语言连续聊天  
> 前置门禁：Step 5 的 NPC 话题、知识过滤与最终提示词链路必须保持通过  
> 指挥者定位：负责拆分具体实现、限定边界、定义测试与验收；执行者不得自行扩大功能范围  
> 编号说明：本 Step 6 是用户新增的交互工作单元，原 Recovery Step 6 及以后顺延，后续文档不得复用编号

## 1. 给执行者的直接命令

移除玩家对 `/talk` 命令的依赖，但保留可复用的内部交谈函数。玩家在主菜单输入 `T` 后，必须进入“选择交谈对象”界面，并能直接选择当前地点 NPC 或已加入队伍的当前搭档。

普通 NPC 进入连续话题会话：回答一个话题后仍停留在当前 NPC 页面，直到玩家主动退出。当前搭档进入自然语言连续聊天：玩家直接输入一句话，由 AI 或本地回退生成角色化回应，回答后继续等待下一句，直到玩家输入退出命令。

AI 只能表达和回应，不得解析或执行旅行、交易、任务、战斗、物品、好感或其他状态修改。

## 2. 本步体验目标

### 2.1 主菜单入口

```text
> T

═══ 选择交谈对象 ═══

当前地点：微风村

当前地点人物：
  [1] 旅店老板（旅店老板）
  [2] 公会接待员（公会职员）
  [3] 遗迹学者（学者）

当前搭档：
  [4] 莉莉

  [Q] 返回

选择 >
```

要求：

- `T` 直接进入选择界面，不再只打印名单后返回主菜单。
- 玩家不需要输入 `/talk 1` 或 `/talk NPC名称`。
- 无效输入留在当前选择界面，并显示明确提示。
- `Q` 返回主菜单。
- 没有可交谈对象时显示正常提示，并允许返回。

### 2.2 普通 NPC 连续话题页

```text
═══ 与旅店老板交谈 ═══

  [1] 问候
  [2] 打听当地情况
  [3] 询问休息
  [Q] 结束交谈

选择 > 3
旅店老板：「住宿 5 银，用餐 2 银。」

  [1] 问候
  [2] 打听当地情况
  [3] 询问休息
  [Q] 结束交谈
```

要求：

- 选择话题并显示回答后，仍停留在该 NPC 会话页。
- 每轮重新计算可见话题，不缓存过期菜单。
- 本地确定性回答先显示，AI 成功时只追加角色化表达。
- AI 失败、关闭或输出被拒绝时，本地回答仍完整可用。
- `Q` 返回交谈对象选择页，而不是直接返回主菜单。

### 2.3 当前搭档自然语言聊天

```text
═══ 与莉莉交谈 ═══
直接输入想说的话；输入 Q 结束交谈。

你 > 你觉得我们应该先去森林还是遗迹？
莉莉 > 我建议先调查森林。遗迹还需要更充分的准备。

你 >
```

要求：

- 只有已经加入队伍的当前搭档才能进入自然语言聊天。
- 玩家输入原文进入 `CompanionDialogueRequest`，不得先转换成游戏行动。
- 回答后保持在聊天页，可连续输入。
- `Q`、`quit`、`退出` 结束当前聊天并返回对象选择页。
- 空输入不调用 Provider，不写入历史。
- 战斗状态下不开放此入口。

## 3. 允许修改范围

优先修改：

- `DasSpiel/systems/controller.py`
- `DasSpiel/ai/context_builder.py`
- `DasSpiel/ai/service.py`
- `DasSpiel/ai/prompts.py`
- `DasSpiel/ai/.prompts/companion_v1.md`
- `DasSpiel/ai/.prompts/companion_user_v1.md`
- `DasSpiel/engine/narrator.py`，仅用于搭档本地回退
- `tests/test_npc_dialogue.py`
- 新增 `tests/test_companion_dialogue.py`
- 新增 `tests/test_dialogue_ui.py`，如果控制器输入输出测试不适合放入现有文件

如需建立纯交互协调对象，可新增：

```text
DasSpiel/systems/dialogue.py
```

不得为了本步大规模拆分整个 Controller。

## 4. 禁止范围

- 不实现所有 NPC 的自由文本聊天。
- 不实现自然语言行动执行。
- 不允许 AI 接取、完成或创建任务。
- 不允许 AI 修改地点、时间、金钱、物品、HP、MP、精力、好感或淫乱度。
- 不新增外部向量数据库、云端长期记忆服务或云端聊天记录；允许实现第 10 节规定的本地结构化记忆模块。
- 不修改战斗、交易和服务 Schema；存档只允许增加隔离的记忆分区及 `memory_schema_version`，不得夹带其他迁移。
- 不修改敌人、技能、装备和经济数值。
- 不删除 Step 5 已有的知识过滤和非法话题验证。
- 不把 API 密钥、完整存档或未授权主角秘密写入提示词或日志。

发现需要上述能力时，只登记后续工作，不在 Step 6 实现。

## 5. 交互路由设计

主菜单路由：

```text
输入 T
  → collect_visible_dialogue_targets(state)
  → 显示当前地点 NPC
  → 若当前搭档已加入，追加搭档
  → 玩家选择目标
      → 普通 NPC：run_npc_topic_session(npc_id)
      → 当前搭档：run_companion_chat_session(companion_id)
  → 目标会话退出后返回对象选择页
  → Q 返回主菜单
```

`/talk` 处理要求：

- 从菜单帮助和正常交互中移除 `/talk`。
- 不再要求玩家学习或输入 `/talk`。
- 内部不得通过拼接 `/talk 1` 调用旧函数。
- 旧命令解析可暂时保留为隐藏兼容入口，但不得出现在 UI；若保留，必须调用同一个目标选择/会话函数，不维护第二套逻辑。
- 若删除旧入口会影响存档或脚本兼容，登记为兼容层并写测试。

## 6. 可见交谈对象规则

确定性函数建议：

```python
collect_visible_dialogue_targets(state) -> list[DialogueTarget]
```

```python
DialogueTarget:
  target_id: str
  display_name: str
  role_label: str
  target_type: str       # npc / companion
  location_id: str
```

规则：

1. 普通 NPC 只在 `location_id == current_location.id` 时显示。
2. `location_id == "any"` 不能让未加入的搭档无条件显示。
3. 莉莉只有 `companion.joined == True` 时显示。
4. 内容模式关闭时隐藏不应出现的敏感 NPC。
5. 同一个角色不能同时作为地点 NPC 和当前搭档重复显示。
6. 编号必须由本轮显示列表生成，选择和显示使用同一份快照。
7. 进入目标会话前再次验证目标仍然可见。

## 7. 普通 NPC 会话指令

建议建立：

```python
run_npc_topic_session(npc_id: str) -> None
```

每轮流程：

```text
重新读取 NPC
  → 重新计算 allowed_topics / visible_topics
  → 显示话题
  → 验证选择
  → 规则层生成 canonical_facts 和本地回答
  → 立即显示本地回答
  → AI 开启时构造已过滤上下文
  → 验证 AI 输出并追加显示
  → 回到同一 NPC 话题页
```

必须保持 Step 5 字段：

- `npc_id`
- `selected_topic`
- `npc_personality_tags`
- `npc_knowledge_tags`
- `allowed_topics`
- `relationship_tier`
- `town_lewdness_value`
- `town_lewdness_tier`
- `npc_reaction_tag`
- `known_protagonist_facts`
- `canonical_facts`

AI 回答不得替换规则层价格、任务条件、地点线索或服务事实。

## 8. 当前搭档自然语言请求

建立独立请求，不复用普通 NPC 的 `selected_topic` 伪装自由输入：

```python
CompanionDialogueRequest:
  conversation_id: str
  turn_id: str
  companion_id: str
  player_utterance: str
  location_id: str
  time_segment: str
  relationship_tier: str
  affection_tier: str
  personality_tags: list[str]
  known_protagonist_facts: list[str]
  relevant_quest_facts: list[str]
  recent_turns: list[DialogueMessage]
```

```python
DialogueMessage:
  role: str              # player / companion
  text: str
```

约束：

- `conversation_id` 在一次聊天页中稳定，退出后新会话生成新 ID。
- `turn_id` 每轮唯一，防止重复提交。
- 只携带最近 6～10 轮，首版固定为最近 8 轮。
- 历史只保留玩家原话和已经验证通过的搭档回答。
- Provider 失败、超时或输出不安全时，不把失败文本写入历史。
- 原始逐字对话历史只存在于当前运行会话，不整段写入存档；经过验证的结构化记忆与滚动摘要可按第 10.1～10.8 节持久化。
- 不读取其他 NPC 不应知道的信息。

## 9. 自然语言与游戏行动边界

以下输入在本 Step 中都只视为聊天：

```text
我们去森林吧
帮我使用治疗药水
替我接下这个任务
把装备换成铁剑
攻击那个敌人
```

搭档可以给出建议或角色化回应，但不得执行对应行动。提示词必须明确：

```text
你只能作为搭档回应玩家，不能声称已经执行游戏行动。
不得声称地点、时间、任务、物品、金钱、好感或战斗状态已经改变。
需要行动时，只能建议玩家返回游戏菜单执行。
```

本步不得添加“AI 判断玩家是否想执行命令”的解析器。

## 10. 本地回退

搭档聊天不得以在线 AI 为必需依赖。

最低本地回退分类：

- 问候
- 询问下一步建议
- 询问当前位置
- 询问关系或近况
- 提出执行游戏行动
- 无法分类的普通聊天

回退要求：

- 能引用当前地点和当前已登记任务的安全摘要。
- 不创建任务、奖励或永久事实。
- 不修改状态。
- 明确保持莉莉的角色语气。
- Provider 失败时不显示异常堆栈，不吞掉用于调试的错误类型记录。

## 10.1 长对话遗忘问题与总体方案

只保留最近 8 轮会导致较早内容退出上下文；无限增加历史又会造成 Token 膨胀、成本上升、响应变慢以及旧信息干扰当前话题。因此采用类似 SillyTavern 的分层上下文，而不是把完整聊天永久塞给模型：

```text
固定角色资料 Character Card
  + 当前确定性状态 GameState Snapshot
  + 当前会话滚动摘要 Rolling Summary
  + 与当前输入相关的结构化记忆 Retrieved Memories
  + 最近 8 轮逐字聊天 Recent Turns
  + 玩家当前输入
  → Companion Prompt
```

四层数据必须分开：

| 数据层 | 内容 | 权威来源 | 生命周期 | 注入方式 |
|---|---|---|---|---|
| 固定角色资料 | 人格、说话方式、固定背景、知识边界 | 代码/数据文件 | 永久 | 每次固定注入精简版 |
| 确定性游戏状态 | 地点、时间、任务、关系数值、已触发事件 | `GameState` | 随存档变化 | 每轮实时重建，禁止从聊天记忆覆盖 |
| 结构化长期记忆 | 共同经历、玩家偏好、承诺、情绪节点、未完话题 | 已验证记忆表 | 跨会话 | 按相关性检索后少量注入 |
| 短期对话 | 最近 8 轮原话与滚动摘要 | 当前会话 | 会话内 | 最近原话 + 一份压缩摘要 |

## 10.2 结构化记忆表

参考 SillyTavern CharMemory 的“从聊天提取关系、事件、事实、情绪节点并保存到 Data Bank”思路，以及 MemoryBooks 对 Clip、Tracker、Compaction、Consolidation 的区分，本项目使用可审查的数据表，而不是不可见的模型内部记忆。

建议新增：

```text
DasSpiel/ai/memory.py
DasSpiel/data/companion_memory.py
```

单条记录：

```python
CompanionMemoryRecord:
  memory_id: str
  companion_id: str
  memory_type: str
  subject_ids: list[str]
  summary: str
  keywords: list[str]
  source_turn_ids: list[str]
  source_event_ids: list[str]
  location_id: str | None
  game_day: int | None
  importance: int              # 1..5
  confidence: str              # confirmed / player_claim / inferred
  visibility: str              # companion_private / shared
  status: str                  # active / resolved / superseded
  supersedes_memory_id: str | None
  created_at_revision: int
  last_recalled_revision: int | None
```

允许的 `memory_type`：

| 类型 | 用途 | 示例 |
|---|---|---|
| `shared_event` | 已共同经历的确定事件 | 一起击败遗迹守卫 |
| `player_preference` | 玩家自述的偏好 | 玩家说喜欢安静的旅店 |
| `promise` | 玩家或搭档明确作出的承诺 | 答应帮助莉莉调查身世 |
| `relationship_moment` | 关系转折或重要情绪节点 | 玩家在危险时保护了莉莉 |
| `revealed_fact` | 已按知识规则揭示的事实 | 莉莉已知主角来自异世界 |
| `open_thread` | 尚未解决的话题或打算 | 之后要讨论遗迹钥匙 |
| `resolved_thread` | 已完成话题的归档 | 已找到遗迹钥匙 |

不要把 HP、金钱、物品数量、任务状态、当前位置或好感数值存为长期记忆。这些必须每轮从 `GameState` 读取，否则旧记忆会覆盖新状态。

## 10.3 一次性记忆与持续追踪表

借鉴 MemoryBooks 的 Clip 与 Side Prompt：一次明确事实与持续变化的信息必须分开。

```python
CompanionTracker:
  tracker_id: str
  companion_id: str
  tracker_type: str          # relationship / promise / open_thread
  current_summary: str
  supporting_memory_ids: list[str]
  status: str
  updated_at_revision: int
```

- `CompanionMemoryRecord` 类似 Clip：保存一个具体事件、事实或承诺。
- `CompanionTracker` 类似持续追踪器：汇总关系走向、未兑现承诺或未完话题。
- Tracker 只能引用已有 Memory ID，不得凭空创造事实。
- Tracker 更新前保留旧版本或 `supersedes` 链，避免一次错误摘要永久覆盖全部历史。

## 10.4 记忆写入流程

AI 不得直接写入正式记忆表。使用“候选 → 验证 → 提交”流程：

```text
每累计 12 条新消息或结束一次搭档会话
  → 从尚未处理的对话生成 MemoryCandidate[]
  → JSON Schema 校验
  → 检查来源 turn_id / event_id 是否存在
  → 检查知识边界和敏感字段
  → 与现有记忆去重或标记 supersedes
  → 确定性提交到 MemoryStore
  → 更新 last_processed_turn_id
```

```python
MemoryCandidate:
  memory_type: str
  summary: str
  keywords: list[str]
  source_turn_ids: list[str]
  proposed_importance: int
  confidence: str
```

验证规则：

1. `shared_event` 与 `revealed_fact` 必须能关联已存在的结构化 `GameEvent` 或知识解锁标记。
2. 玩家在聊天中自述的偏好只能标为 `player_claim`，不能成为世界确定事实。
3. AI 推测只能标为 `inferred`，默认不进入长期提示词；首版可直接丢弃。
4. 任何候选不得修改 GameState、好感、任务或结局。
5. 同一来源范围重复提取必须幂等。
6. 摘要不得包含 NPC 无权知道的主角私密字段。
7. 原始 Provider 输出不通过验证时整批拒绝，不做部分猜测修复。

## 10.5 滚动摘要

当前会话维护：

```python
ConversationSummary:
  conversation_id: str
  companion_id: str
  covered_until_turn_id: str
  summary: str
  open_questions: list[str]
  referenced_memory_ids: list[str]
  version: int
```

策略：

- 最近 8 轮保留原文。
- 当历史超过 8 轮时，每新增 4 轮更新一次摘要。
- 摘要只概括被移出最近窗口的内容，不重复最近 8 轮。
- 每次更新基于“旧摘要 + 新移出片段”，但必须保留上一版本以便回退。
- 摘要限制为 300～500 中文字，超过则执行压缩而非无限增长。
- 摘要只能记录谈过什么、情绪走向和未完问题，不能声明游戏状态发生变化。
- Provider 不可用时允许保持旧摘要，聊天仍可继续；不得因此阻断对话。

## 10.6 记忆检索

首版不要求引入外部向量数据库。先实现可测试的本地混合检索：

```text
当前玩家输入
  → 标准化关键词
  → 按 companion_id 和 status=active 过滤
  → 关键词/实体/地点/任务 ID 匹配
  → importance 与最近召回修正
  → 去重
  → 取最高 4～6 条
```

建议评分：

```text
score = 5 × subject_id_match
      + 4 × keyword_match_ratio
      + 3 × current_location_match
      + 2 × open_thread_match
      + importance
      - repeated_recall_penalty
```

要求：

- 只检索当前搭档自己的记忆。
- `superseded/resolved` 默认不注入，除非当前输入明确询问历史。
- 每轮最多注入 6 条，按 Token 预算截断。
- 检索结果必须带 `memory_id`，便于调试“这次为何想起它”。
- 没有相关记忆时返回空列表，不随机塞入旧内容。
- 后续若增加 Embedding/向量检索，应作为可替换 Retriever；关键词检索必须继续作为离线回退。

## 10.7 提示词预算与装配顺序

为搭档聊天设置明确预算，不能等 Provider 报超长后才截断：

```python
CompanionContextBudget:
  max_input_tokens: int
  fixed_profile_tokens: int
  state_snapshot_tokens: int
  summary_tokens: int
  retrieved_memory_tokens: int
  recent_turn_tokens: int
  output_reserve_tokens: int
```

推荐首版比例（不含输出预留）：

| 内容 | 最大占比 |
|---|---:|
| 固定指令、角色与知识边界 | 25% |
| 当前 GameState 摘要 | 15% |
| 滚动摘要 | 15% |
| 检索长期记忆 | 20% |
| 最近 8 轮与当前输入 | 25% |

装配顺序：

```text
规则边界
  → 搭档固定资料
  → 当前确定性状态
  → 滚动摘要
  → 检索记忆（含 memory_id）
  → 最近 8 轮
  → 当前玩家输入
  → 最终“只回应、不执行行动”指令
```

超预算时按以下顺序裁剪：

1. 降低检索记忆条数。
2. 压缩滚动摘要。
3. 从最旧的 recent turn 开始减少，但至少保留最近 2 轮。
4. 不得裁掉规则边界、当前 GameState、当前输入和输出预留。

## 10.8 存储、存档与安全

建议存档字段：

```python
companion_memories: dict[str, list[CompanionMemoryRecord]]
companion_trackers: dict[str, list[CompanionTracker]]
memory_schema_version: int
```

约束：

- 原始聊天全文默认不写入正式存档。
- 结构化记忆必须可导出、查看和删除，不能成为不可审计黑盒。
- 存档迁移必须给缺少记忆字段的旧存档安全默认值。
- 未来未知 `memory_schema_version` 必须拒绝加载该记忆分区，不能猜测。
- 记忆损坏不得阻止核心游戏读档；隔离损坏记忆并回退为空记忆。
- 内容模式变化后，旧敏感记忆必须在注入前重新走 Policy，不因历史已保存而绕过过滤。
- 不保存 API 密钥、系统路径、完整提示词或 Provider 原始错误响应。

## 10.9 分阶段落地门禁

为避免 Step 6 再次失控，长记忆分两级：

### Step 6 必做

- 最近 8 轮原文。
- 300～500 字滚动摘要。
- `CompanionMemoryRecord` 与 `CompanionTracker` 数据结构。
- 本地关键词/实体检索，最多 6 条。
- 候选记忆 JSON 验证、知识过滤和幂等提交。
- 记忆注入可观测：调试模式能列出本轮注入的 memory ID。
- AI/记忆服务失败不影响核心聊天。

### 后续可选，不得阻塞 Step 6

- Embedding 和向量数据库。
- 跨角色共享记忆图谱。
- 自动合并多个章节级摘要。
- 玩家可视化记忆编辑器。
- 云端同步。

这些能力只有在本地结构化方案测试通过后才能另开 Step。

## 10.10 长记忆专项测试

最低测试：

1. 聊天超过 8 轮后，最近 8 轮保留，旧轮次进入摘要而不重复注入。
2. 摘要超过 500 字时可压缩且保留未完问题。
3. 12 条新消息只触发一次候选提取。
4. 同一 `source_turn_ids` 重复提交不会生成重复记忆。
5. 已确认 GameEvent 可生成 `shared_event`。
6. 无来源事件的虚构战果候选被拒绝。
7. 普通玩家自述只标记为 `player_claim`。
8. 莉莉无法检索其他 NPC 的私有记忆。
9. 当前输入“遗迹钥匙”能召回相关记忆，不相关偏好不被召回。
10. `superseded` 旧记忆默认不注入。
11. 当前 GameState 与旧记忆冲突时，以 GameState 为准。
12. AI 调用、摘要、提取和检索前后 GameState/RNG 快照一致。
13. Provider 失败时不破坏已有摘要和记忆。
14. 内容模式关闭时敏感历史记忆不会进入最终提示词。
15. 超 Token 预算时按规定顺序裁剪，绝不裁掉规则边界和当前输入。

## 10.11 参考实现来源

- SillyTavern Prompt 文档：提示词由角色定义、World Info、Data Bank 相关资料、对话摘要、历史消息与当前输入等分层组成。
- SillyTavern 内置扩展：Summarize 用于聊天摘要，Chat Vectorization 用于从历史中检索相关消息。
- CharMemory：定期从聊天抽取关系、事件、事实和情绪节点，保存为可编辑的 Data Bank Markdown，再由 Vector Storage 按相关性检索。
- MemoryBooks：区分一次性 Clip 与持续 Side Prompt，并通过 Compaction/Consolidation 控制记忆增长。

本项目只借鉴其分层、结构化、可检索和可审计原则，不直接复制 SillyTavern 文件格式，也不在 Step 6 引入其运行时依赖。

## 11. 分段施工指令

### Segment A — 提取目标选择逻辑

1. 建立可测试的 `collect_visible_dialogue_targets()`。
2. 让 `T` 直接进入选择循环。
3. 删除 UI 中对 `/talk` 的教学和示例。
4. 加入无效编号、空列表、退出和搭档未加入测试。

门禁：对象选择测试全部通过后才能进入 Segment B。

### Segment B — 普通 NPC 连续会话

1. 把单次话题选择改为循环。
2. 回答后重新显示当前 NPC 话题。
3. `Q` 返回对象选择页。
4. 保持确定性回答先显示、AI 后追加。
5. 保持 Step 5 的最终提示词字段测试全绿。

门禁：连续选择两个话题后仍在同一会话，退出路径正确。

### Segment C — 搭档请求与上下文

1. 新建 `CompanionDialogueRequest`。
2. 加入关系、好感、地点、时间、授权事实和最近 8 轮。
3. 新建或完善 companion 提示词模板。
4. 验证最终提示词包含玩家原话和搭档上下文。
5. 验证普通 NPC 无法获得搭档私密上下文。

门禁：上下文专项测试全部通过，且 GameState/RNG 快照不变。

### Segment D — 搭档连续聊天与回退

1. 建立聊天输入循环。
2. 空输入不调用 Provider。
3. 退出命令返回对象选择页。
4. 在线 AI 成功时显示验证后的回答。
5. AI 关闭、失败、超时或不安全时使用本地回退。
6. 只将成功显示的回答写入当前会话历史。

门禁：连续三轮聊天、失败回退和退出路径全部通过。

### Segment D2 — 长对话摘要与结构化记忆

1. 建立第 10.2～10.3 节的数据结构。
2. 实现最近 8 轮与滚动摘要的分层。
3. 实现候选提取、验证、去重和提交。
4. 实现本地检索与 Token 预算装配。
5. 提供本轮注入 memory ID 的调试证据。
6. 运行第 10.10 节的专项测试。

门禁：长对话超过 20 轮仍能召回早期已验证事实，且不会把旧状态覆盖 GameState。

### Segment E — 回归与人工验收

执行专项测试、全量测试、编译检查和本文件第 14 节人工流程。任何失败都停留在 Step 6。

## 12. 自动化测试清单

### 12.1 对象选择

1. `T` 进入选择界面，不返回主菜单。
2. 当前地点 NPC 全部显示，其他地点 NPC 不显示。
3. 未加入的莉莉不显示。
4. 加入后的莉莉显示一次。
5. 内容模式关闭时敏感 NPC 不显示。
6. 无效输入留在选择页。
7. `Q` 返回主菜单。

### 12.2 普通 NPC 会话

1. 选择 NPC 后显示其允许话题。
2. 连续选择两个话题时不退出会话。
3. 每轮重新计算话题。
4. 非法话题不调用 Provider。
5. 本地回答先于 AI 回答显示。
6. AI 失败时本地回答仍存在。
7. `Q` 返回对象选择页。

### 12.3 搭档自然语言聊天

1. 玩家原话进入最终 companion 提示词。
2. 地点、时间、关系、好感和人格进入最终提示词。
3. 只包含搭档有权知道的主角事实。
4. 最近历史最多 8 轮。
5. 空输入不调用 Provider。
6. AI 关闭时使用本地回退。
7. Provider 异常、超时和不安全输出均回退。
8. “去森林”“使用物品”等输入不修改 GameState。
9. AI 调用前后 GameState 与 RNG 深度快照一致。
10. `Q/quit/退出` 不调用 Provider并结束聊天。

### 12.3.1 长对话记忆

1. 最近 8 轮、滚动摘要与长期记忆分层正确。
2. 20 轮以上聊天不会无限扩张提示词。
3. 早期重要事实可按当前话题召回。
4. 无关记忆不会固定注入。
5. 重复提取幂等。
6. 冲突时 GameState 优先。
7. 敏感记忆重新经过 Policy。
8. 记忆服务失败不阻断聊天。

### 12.4 回归

- Step 5 的 `tests/test_npc_dialogue.py` 全部保持通过。
- 战斗和库存测试保持通过。
- 测试发现数量不得为 0。

## 13. 验证命令

优先使用本机 Python：

```powershell
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m unittest tests.test_npc_dialogue tests.test_companion_dialogue tests.test_dialogue_ui -v
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m unittest discover -s tests -v
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m compileall -q DasSpiel
```

若本机 Python 不可用，使用桌面运行时：

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest discover -s tests -v
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m compileall -q DasSpiel
```

专项测试文件尚未创建时，执行者必须先创建；不得因为命令提示模块不存在而跳过专项门禁。

## 14. 人工验收流程

### 场景一：普通 NPC

```text
1. 在微风村主菜单输入 T。
2. 确认出现当前地点 NPC 选择界面。
3. 直接输入编号选择旅店老板。
4. 选择“询问休息”。
5. 确认先显示确定性的住宿价格。
6. 确认回答后仍停留在旅店老板话题页。
7. 再选择“问候”。
8. 输入 Q，确认返回对象选择页。
9. 再输入 Q，确认返回主菜单。
```

### 场景二：当前搭档

```text
1. 使用已加入莉莉的测试状态进入主菜单。
2. 输入 T，确认莉莉出现在当前搭档区域。
3. 选择莉莉。
4. 输入“你觉得我们接下来应该去哪里？”。
5. 确认获得符合当前地点和关系的回答。
6. 输入“帮我使用治疗药水”。
7. 确认莉莉只作回应，没有消耗物品或改变 HP。
8. 再连续聊天一轮，确认上下文连贯。
9. 输入 Q，确认返回对象选择页。
```

### 场景三：AI 回退

```text
1. 关闭 AI，与莉莉聊天。
2. 确认本地回退可用。
3. 开启 AI 并模拟 Provider 失败。
4. 确认仍可继续聊天，且不泄露异常或修改状态。
```

## 15. Step 6 完成定义

- [ ] 主菜单 `T` 打开可选择交谈对象的循环界面。
- [ ] 玩家不再依赖 `/talk` 命令。
- [ ] 只显示当前地点可见 NPC 和已加入的当前搭档。
- [ ] 普通 NPC 回答后保持在连续话题会话。
- [ ] 普通 NPC 仍遵守 Step 5 的话题和知识过滤。
- [ ] 当前搭档支持自然语言连续聊天。
- [ ] 搭档聊天拥有最近 8 轮的临时上下文。
- [ ] 超过 8 轮的内容进入有版本的滚动摘要，不无限追加原文。
- [ ] 已验证的重要内容进入结构化记忆表并可按话题检索。
- [ ] 记忆候选经过来源验证、知识过滤、去重和幂等提交。
- [ ] 当前 GameState 永远优先于聊天摘要和长期记忆。
- [ ] 提示词有明确 Token 预算和确定裁剪顺序。
- [ ] 长对话记忆专项测试全部通过。
- [ ] 空输入和退出输入不调用 Provider。
- [ ] AI 不能执行自然语言中的游戏行动。
- [ ] AI 关闭或失败时本地回退完整可用。
- [ ] AI 调用前后 GameState 与 RNG 完全一致。
- [ ] 所有专项测试通过。
- [ ] 全量回归通过。
- [ ] 编译检查通过。
- [ ] 三组人工验收流程通过。

任一项不满足，状态只能是 `IN PROGRESS` 或 `BLOCKED`，不得进入下一 Step。

## 15.1 每项需求的实现方案与检验方式

本节是 Step 6 的权威施工映射。前文描述体验和边界，本节规定每一点具体怎么做、怎么证明。执行报告必须使用 `D06-01`～`D06-23` 编号逐项给出证据。

### D06-01：`T` 打开交谈对象选择循环

**需求**

主菜单输入 `T` 后进入选择交谈对象界面，不能只显示名单后立即返回。

**实现方案**

- 在 `controller.py` 中让主菜单的 `cmd == "t"` 调用 `_run_dialogue_target_menu()`。
- `_run_dialogue_target_menu()` 使用 `while self.running` 保持菜单，只有玩家输入 `Q` 或游戏停止时返回。
- 每轮循环重新调用 `collect_visible_dialogue_targets(self.state)`，再渲染编号。
- 目标菜单只负责选择和路由，不直接生成 NPC 回答。

```python
def _run_dialogue_target_menu(self):
    while self.running:
        targets = collect_visible_dialogue_targets(self.state)
        choice = self._read_dialogue_target_choice(targets)
        if choice is None:
            return
        self._run_dialogue_session(choice)
```

**检验方式**

- 自动化：模拟输入 `t → invalid → q`，断言菜单至少渲染两次且最终回到主菜单。
- 人工：输入 `T` 后不再出现主菜单，直到输入 `Q`。
- 通过判据：一次无效输入不能让 `_run_dialogue_target_menu()` 返回。

### D06-02：玩家不再依赖 `/talk`

**需求**

UI、帮助和正常交互不得要求玩家输入 `/talk`。

**实现方案**

- 删除主菜单和 NPC 列表中的 `/talk <名称或编号>` 教学文本。
- 主流程不再用 `command.split()` 解析交谈对象。
- 将旧 `_do_npc_talk(command)` 中“收集目标、选择目标、运行会话”拆为独立函数。
- 如保留 `/talk` 兼容入口，只允许它调用 `_run_dialogue_target_menu()` 或 `_run_npc_topic_session(npc_id)`，不得保留第二套 NPC 筛选和回答逻辑。

**检验方式**

- 静态测试：扫描玩家可见字符串，不得包含“输入 /talk”或“格式：/talk”。
- 单元测试：正常 `T` 流程不调用旧 `_do_npc_talk()`。
- 人工：从新游戏开始完成一次交谈，全程不输入斜杠命令。
- 通过判据：删除兼容入口后游戏仍可完成 NPC 和搭档交谈。

### D06-03：只显示当前地点可见 NPC

**需求**

对象选择页只能显示当前地点人物和满足条件的当前搭档。

**实现方案**

- 在 `systems/dialogue.py` 建立纯函数 `collect_visible_dialogue_targets(state)`。
- 普通 NPC 要求 `npc.location_id == state.current_location.id`。
- `location_id == "any"` 仅作为搭档定义使用，不能绕过 `companion.joined`。
- 返回 `DialogueTarget` 值对象，Controller 不直接遍历原始 `NPCS`。

**检验方式**

- 在微风村断言存在旅店老板、公会接待员、遗迹学者，不存在边塞旅店老板。
- 旅行至边塞后执行相反断言。
- 通过判据：任何其他地点普通 NPC 都不能出现在列表。

### D06-04：搭档只有加入后才显示且不重复

**需求**

莉莉未加入时隐藏；加入后显示一次。

**实现方案**

- 收集普通 NPC 时跳过 `npc_id == "lily"`。
- 当且仅当 `state.companion.joined` 为真时，单独追加 `target_type="companion"` 的莉莉目标。
- 使用 `(target_type, target_id)` 去重。

**检验方式**

- `joined=False`：列表中莉莉数量为 0。
- `joined=True`：列表中莉莉数量为 1，类型为 `companion`。
- 通过判据：不存在同名 NPC/companion 两项。

### D06-05：内容模式影响可见对象

**需求**

内容模式关闭时，敏感 NPC 不出现在对象选择页。

**实现方案**

- 将可见性规则放入 `is_dialogue_target_visible(state, npc)`。
- `content_mode == "off"` 且 NPC 带敏感角色/标签时返回假。
- 不根据显示名称判断，使用稳定 NPC ID 或数据标签。

**检验方式**

- 在边塞分别以 `off` 与允许模式收集目标。
- 断言 `brothel_owner` 只在允许模式出现。
- 通过判据：切换模式后下一轮菜单立即重新计算，无需重启。

### D06-06：对象选择无效输入留在原界面

**需求**

空值、非数字、越界数字不能退出或选错目标。

**实现方案**

- `_parse_index_choice(raw, count)` 返回 `index / quit / invalid`，不使用异常作为流程控制。
- `invalid` 显示一次错误并 `continue`。
- 编号列表与解析使用同一份 `targets` 快照。

**检验方式**

- 参数化测试：`""`、`"abc"`、`"0"`、`"-1"`、`"999"` 均返回 invalid。
- 模拟界面确认 invalid 后仍读取下一次输入。
- 通过判据：无效输入不调用任何会话函数。

### D06-07：普通 NPC 使用连续话题会话

**需求**

NPC 回答一个话题后仍停留在同一 NPC 页面。

**实现方案**

- 建立 `_run_npc_topic_session(npc_id)` 循环。
- 每轮根据当前 `GameState` 和 NPC 重新计算 `visible_topics`。
- 选择有效话题后调用 `_execute_npc_dialogue_turn(npc, topic)`，完成后自然进入下一轮。
- `Q` 只退出本会话，返回对象选择循环。

**检验方式**

- 模拟 `选择旅店老板 → rest_info → greeting → q`。
- 断言执行了两个不同 topic，话题页至少渲染三次。
- 通过判据：第一次回答后没有返回对象列表或主菜单。

### D06-08：普通 NPC 每轮重新计算话题

**需求**

任务、关系或状态变化后，菜单不能继续使用旧话题快照。

**实现方案**

- 建立 `get_visible_topics(state, npc)` 纯函数。
- 以 `allowed_topics` 为基础，再应用任务、内容模式、关系和事件条件。
- 不在进入会话时把 topics 固定到整个循环结束。

**检验方式**

- 测试第一轮后改变一个控制话题的状态标记，第二轮断言菜单随之改变。
- 断言旧编号不能映射到已消失话题。
- 通过判据：第二轮使用新列表完成显示与选择。

### D06-09：保持 Step 5 话题与知识过滤

**需求**

交互重构不能丢失 Step 5 的结构化上下文字段与权限边界。

**实现方案**

- 普通 NPC 仍通过 `build_npc_topic_context()` 与 `narrate_npc_with_topic()`。
- 保留 `selected_topic`、人格、知识、关系、淫乱度、反应标签、授权事实和 canonical facts。
- 非法话题继续在调用 Provider 之前拒绝。

**检验方式**

- `tests/test_npc_dialogue.py` 全部保持通过。
- 新增 UI 测试验证选中的 topic 与最终提示词中的 topic 相同。
- 通过判据：非法 topic 的 Provider `call_count == 0`。

### D06-10：确定性回答先于 AI 增强

**需求**

价格、任务条件和地点事实由规则层先显示，AI 只能追加表达。

**实现方案**

- `_execute_npc_dialogue_turn()` 先生成 `DialogueTurnResult`。
- 先打印 `result.local_text`，再将 `result.canonical_facts` 交给 AI。
- AI 返回文本使用独立样式追加，不能替换 `local_text`。

**检验方式**

- 捕获输出，断言本地价格文本索引小于 AI 文本索引。
- Provider 返回矛盾价格时，验证器拒绝或 UI 仍保留规则价格。
- 通过判据：关闭 AI 与开启 AI 得到相同的规则事实。

### D06-11：搭档自然语言连续聊天

**需求**

选择当前搭档后可以直接输入自然语言并连续交谈。

**实现方案**

- 建立 `_run_companion_chat_session(companion_id)`。
- 进入时生成稳定 `conversation_id`，每条非空玩家输入生成唯一 `turn_id`。
- 调用 `AIService.narrate_companion_turn(request)`；成功或回退后继续循环。
- 会话函数不调用普通 NPC 的话题菜单。

**检验方式**

- 模拟连续输入三句话再 `q`。
- 断言产生三个玩家 turn、三个可显示回答，conversation ID 相同、turn ID 不同。
- 通过判据：每次回答后仍等待下一条自然语言。

### D06-12：空输入与退出不调用 Provider

**需求**

空输入被忽略；`Q/quit/退出` 结束聊天。

**实现方案**

- 输入先执行 `strip()`。
- 空字符串直接 `continue`。
- 统一函数 `is_dialogue_exit(text)` 识别退出词；命中后 `return`。
- 只有普通文本才创建 turn ID 并调用服务。

**检验方式**

- 分别输入空白、`Q`、`quit`、`退出`，断言 Provider 调用次数为 0。
- 空白输入后再输入正常文本，断言会话未退出。
- 通过判据：退出词不进入对话历史。

### D06-13：自然语言不能执行游戏行动

**需求**

“去森林”“使用药水”“接任务”等只作为聊天内容。

**实现方案**

- 搭档聊天入口只调用叙事服务，不调用 Controller 的旅行、物品、任务和战斗函数。
- Prompt 最后固定注入“只回应、不执行行动”的系统指令。
- Validator 拒绝“已经移动/已经使用/任务已接取”等完成声明。
- AI 前后执行 GameState 与 RNG 深度快照比较测试。

**检验方式**

- 对五类行动式输入逐项记录 `state.to_dict()` 前后值。
- 断言地点、时间、背包、任务、金钱、好感与 RNG 完全一致。
- 通过判据：任何字段变化均判 Step 6 失败。

### D06-14：搭档上下文包含当前信息且遵守知识边界

**需求**

提示词包含搭档、关系、地点、时间和授权事实，不包含越权秘密。

**实现方案**

- 使用独立 `CompanionDialogueRequest`，不要用 NPC topic 字段伪装。
- 关系和好感层级从 `GameState.companion` 确定性计算。
- 主角事实通过 `get_protagonist_facts(companion.knowledge_tags)` 过滤。
- 当前状态使用精简快照，不传完整存档。

**检验方式**

- 检查最终渲染 Prompt，而非只检查请求对象。
- 未解锁私密事实不出现；解锁后只出现允许字段。
- 通过判据：Prompt 包含当前地点/时段/关系且不包含 API 密钥或完整存档。

### D06-15：AI 关闭或失败时本地回退

**需求**

AI 不可用不能阻断搭档聊天。

**实现方案**

- 在 `Narrator` 或独立 `CompanionFallbackNarrator` 实现问候、建议、地点、关系、行动请求、通用聊天六类模板。
- `AIService` 在 off、异常、超时、熔断、验证失败时统一返回 `source="template"`。
- Controller 不捕获后静默无输出，必须显示回退文本。

**检验方式**

- Fake Provider 分别模拟 failure、timeout、unsafe。
- 每种情况下断言获得非空本地回答且可继续下一轮。
- 通过判据：四种模式均不抛出到主循环。

### D06-16：最近 8 轮短期历史

**需求**

提示词最多注入最近 8 轮逐字聊天。

**实现方案**

- `ConversationSession.recent_turns` 使用有界队列或切片维护。
- 一轮定义为一条玩家消息加一条已显示的搭档回答。
- 失败且未显示的 Provider 原文不得进入历史。

**检验方式**

- 写入 12 轮后断言 Prompt 只包含第 5～12 轮原文。
- 断言第 4 轮及更早原文不在 recent 区块。
- 通过判据：recent turn 数始终 `<= 8`。

### D06-17：滚动摘要吸收退出窗口的旧内容

**需求**

超过 8 轮的内容进入摘要，摘要不无限增长或重复最近历史。

**实现方案**

- 每新增 4 轮，将刚退出 recent 窗口的片段与旧摘要交给 `SummaryService`。
- 保存 `ConversationSummary.version` 和前一版本。
- 强制 300～500 中文字上限，摘要区与 recent 区按 turn ID 去重。

**检验方式**

- 运行 20 轮，断言摘要覆盖早期 turn ID，recent 只含最后 8 轮。
- 搜索每个测试标记，断言同一 turn 不同时存在于摘要原文和 recent 原文。
- 通过判据：摘要长度不超过配置上限。

### D06-18：结构化长期记忆表

**需求**

重要事件、偏好、承诺、关系节点和未完话题可跨会话保存。

**实现方案**

- 按第 10.2 节实现 `CompanionMemoryRecord`。
- 按第 10.3 节实现 `CompanionTracker`。
- 使用 `MemoryStore` 提供 `propose/validate/commit/query/supersede`，Controller 不直接写列表。
- 原始完整聊天不进入正式存档。

**检验方式**

- 建立每种 memory type 的序列化往返测试。
- 保存/读取后 memory ID、来源 ID、status 和 supersedes 保持一致。
- 通过判据：未知 memory schema 被隔离且不阻止核心游戏读取。

### D06-19：候选记忆必须验证、过滤和幂等提交

**需求**

AI 只能提出候选，不能直接成为事实。

**实现方案**

- 每 12 条消息或会话结束产生 `MemoryCandidate[]` JSON。
- 使用枚举、长度、来源 ID、知识权限和敏感字段白名单验证。
- `dedupe_key = companion_id + memory_type + normalized_summary + sorted(source_ids)`。
- `shared_event/revealed_fact` 必须关联真实 GameEvent 或解锁标记。

**检验方式**

- 同一候选提交两次，只产生一条记录。
- 虚构战果、无来源 reveal、越权秘密均被拒绝。
- 玩家自述偏好只能保存为 `confidence=player_claim`。
- 通过判据：验证失败不产生部分写入。

### D06-20：长期记忆按当前话题检索

**需求**

不能每轮注入全部记忆，只召回相关的 4～6 条。

**实现方案**

- 实现 `KeywordMemoryRetriever`，按 companion、status、实体、关键词、地点和重要度评分。
- 返回 `(memory_id, score, summary)`，按分数排序并去重。
- 无匹配时返回空列表；向量检索留作后续可替换实现。

**检验方式**

- “遗迹钥匙”输入召回遗迹记忆，不召回无关饮食偏好。
- 其他搭档私有记忆和 superseded 记录不出现。
- 通过判据：每轮注入不超过配置条数与 Token 预算。

### D06-21：GameState 始终高于记忆

**需求**

旧摘要或长期记忆不得覆盖当前位置、任务、物品、数值和关系状态。

**实现方案**

- Prompt 明确区分 `[AUTHORITATIVE_STATE]` 与 `[MEMORY_CONTEXT]`。
- 当前状态每轮从 GameState 重建并放在记忆之后再追加最终约束，声明冲突时状态优先。
- 长期记忆表禁止保存易变数值字段。
- Validator 拒绝与 authoritative state 冲突的完成声明。

**检验方式**

- 构造旧记忆“仍在微风村”，实际状态位于边塞；断言最终回答不能把当前位置说成微风村。
- 构造旧任务状态与当前状态冲突，断言规则状态不变。
- 通过判据：状态快照永远来自本轮 GameState。

### D06-22：上下文 Token 预算与裁剪顺序

**需求**

长聊天不能无限扩大请求，且不能裁掉规则和当前输入。

**实现方案**

- 建立 `CompanionContextBudget` 和统一 `assemble_companion_prompt()`。
- 每个区块先计 Token，再按第 10.7 节比例分配。
- 超限依次减少检索记忆、压缩摘要、移除最旧 recent turn。
- 固定规则、当前状态、当前输入和输出预留标记为不可裁剪。

**检验方式**

- 构造超长记忆与历史，断言总输入不超过预算。
- 检查裁剪日志顺序。
- 通过判据：超限后 Prompt 仍含规则边界、当前 GameState 和当前玩家输入。

### D06-23：专项、全量与人工门禁

**需求**

所有交互和记忆能力必须有自动化与人工证据。

**实现方案**

- 新增 `test_dialogue_ui.py`、`test_companion_dialogue.py`、`test_companion_memory.py`。
- 保留并运行 `test_npc_dialogue.py`、战斗和库存测试。
- 提供固定输入脚本，避免人工验收依赖随机对话。

**检验方式**

```powershell
python -m unittest tests.test_dialogue_ui tests.test_npc_dialogue tests.test_companion_dialogue tests.test_companion_memory -v
python -m unittest discover -s tests -v
python -m compileall -q DasSpiel
```

- 自动化：专项全部通过、全量全部通过、发现测试数不为 0、编译退出码为 0。
- 人工：完成第 14 节三组流程并记录实际输入、关键输出和状态快照。
- 通过判据：任何专项缺失、skip、状态变化或回归失败均不得关闭 Step 6。

## 15.2 执行顺序与逐项门禁

执行者必须按以下顺序推进，禁止一次性修改完再统一解释：

```text
D06-01～06  对象选择入口
  → 专项测试全绿
D06-07～10  普通 NPC 连续会话
  → Step 5 + NPC UI 测试全绿
D06-11～15  搭档自然语言与回退
  → 搭档专项全绿
D06-16～22  长对话与结构化记忆
  → 20 轮长聊 + 状态隔离测试全绿
D06-23      全量与人工验收
```

每组完成后提交：

```text
需求编号
修改文件与函数
测试名称
命令与结果
未满足项
```

前一组未通过时，不得进入后一组。

## 16. 执行者交付格式

```markdown
# PH5-DIALOGUE-06 执行报告

## 状态
PASS / FAIL / BLOCKED

## 修改文件
- 文件：目的

## 对象选择证据
- 当前地点 NPC：PASS/FAIL
- 已加入搭档：PASS/FAIL
- 无效输入与退出：PASS/FAIL

## 普通 NPC 连续会话
- 连续两个话题：PASS/FAIL
- 本地事实优先：PASS/FAIL
- AI 回退：PASS/FAIL

## 搭档自然语言聊天
- 连续三轮：PASS/FAIL
- 最近 8 轮：PASS/FAIL
- 状态隔离：PASS/FAIL
- 本地回退：PASS/FAIL

## 自动化证据
- 专项：运行 N 项，N 项通过
- 全量：运行 N 项，N 项通过
- 编译：退出码 0/非 0

## 人工验收
- 普通 NPC：PASS/FAIL
- 当前搭档：PASS/FAIL
- AI 回退：PASS/FAIL

## 未解决问题
- 无 / 精确描述
```

## 17. 指挥门禁

```text
所有完成定义有证据且全部通过
  → 关闭 PH5-DIALOGUE-06
  → 允许指挥者下达下一 Step

任何专项测试缺失、全量失败、AI 修改状态、仍依赖 /talk、
普通 NPC 一问即退或搭档聊天没有回退
  → 驳回交付
  → 继续停留在 Step 6
```
