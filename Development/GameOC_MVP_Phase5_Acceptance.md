# DasSpiel MVP Phase 5 验收报告

> 验收日期：2026-07-20  
> 验收依据：`GameOC_MVP_Phase5_Plan.md`  
> 验收方式：静态代码核对、入口/调用链检查、Python 编译检查、`unittest` 自动发现、AI 冒烟测试  
> 总结论：**不通过（存在 P0 阻断项）**
> ### ⚠️ 仍待完成

Phase 5 验收报告中指出的以下项暂未在本轮覆盖：

- AI 事件流接入旅行/搜索/休息/战斗（骨架已有 `narrate_scene`/`narrate_combat`/`narrate_service`，缺少业务调用点）
- 真实 AI Provider 装配（当前仅 FakeAIProvider）
- NPC 连续交谈循环（当前为单次话题→返回）
- 主角知识按知情级别过滤注入
- Schema 1→2→3 逐级迁移链
- `.bak` 自动回退
- 莉莉固定好感事件（`companion_events` 字段已预留）
- 完整人工验收流程

## 1. 结论摘要

Phase 5 已实现一批底层结构，包括 Schema 3 字段、城镇淫乱度、统一性行为结算、部分交易/服务与战斗改造、主角资料文件、NPC 数据、AI Service/Policy/Cache/Prompt 的基本骨架，以及 NPC 对话入口。

但当前实现尚未达到计划中的完成定义，主要原因如下：

1. `tests/` 中没有计划要求的测试源码，`unittest discover` 实际结果为 `Ran 0 tests`，不能视为测试通过。
2. AI 事件流除 NPC 对话外没有接入主游戏流程；旅行、搜索、休息、战斗和服务均未调用 AI 叙事入口。
3. NPC 对话不是连续交谈，只是“选择 NPC → 选择一个固定话题 → 输出一次 → 返回主菜单”。
4. NPC AI 请求没有携带所选话题、NPC ID、人格、知识范围、关系层级、规则反应标签或经过知情过滤的主角事实。
5. `online` 模式仍默认使用 `FakeAIProvider`，仓库中没有真实 Provider，UI 文案与实际能力不一致。
6. AI 安全、缓存、存档迁移和备份回退与计划要求仍有明显差距。
7. 玩家被击败后没有可靠结束战斗，会继续进入敌方回合并反复输出“被击败”，属于核心循环阻断缺陷。

因此当前更接近“Phase 5 核心规则的部分实现 + AI 原型骨架”，不应标记为 Phase 5 完成。

## 2. 验收结果矩阵

| 范围 | 结果 | 说明 |
|---|---|---|
| Batch 0 回归测试基线 | 不通过 | 计划列出的 10 个测试文件均不存在，自动发现 0 项测试 |
| Batch 1 运行时阻断 | 部分通过 | NPC 入口和 AIService 生命周期存在；设置枚举、首次同意记录仍不完全符合计划 |
| Batch 2 交易与库存原子化 | 部分通过 | 已有计划/事务结构，但无测试证明回滚、幂等和 RNG 不变性 |
| Batch 3 时间、服务、淫乱度、统一结算 | 部分通过 | 主要对象与入口已出现；仍保留 legacy exposure，且缺少完整规则回归 |
| Batch 4 战斗、RNG、伴侣、结局 | 部分通过 | 有相关实现痕迹，但没有计划测试矩阵和人工流程证据 |
| Batch 5 Schema 3 与恢复 | 不通过 | 版本号正确，但缺少逐级迁移、严格校验、未来 Schema 拒绝及 `.bak` 自动回退 |
| Batch 6 主角结构化设定 | 部分通过 | `protagonist.py` 已建立；专用提示词文件和按知情级别加载未完成 |
| Batch 7 NPC 对话上下文与玩法 | 不通过 | 固定话题可选，但请求结构、知识过滤、淫乱度人格反应和连续交谈未完成 |
| Batch 8 AI 事件流 | 不通过 | 只有 NPC 单点调用；其他要求事件均未接入 |
| Batch 9 AI 安全、缓存、Provider | 不通过 | Fake Provider 可用于测试，但真实 Provider、完整缓存键和完整验证器未完成 |

## 3. P0 阻断项

### P0-1：没有自动化测试基线

`tests/` 目录只有 `__pycache__`，没有 `test_*.py`。执行：

```text
python -m unittest discover -s tests -v
----------------------------------------------------------------------
Ran 0 tests in 0.000s

NO TESTS RAN
```

这直接违反 Batch 0、测试矩阵和完成定义。当前无法证明交易失败回滚、RNG 连续性、统一性行为幂等、AI 状态隔离、Schema 迁移与备份恢复等高风险规则。

### P0-2：AI 事件流没有接入主要玩法

仓库中的 `narrate_scene`、`narrate_combat` 和 `narrate_brothel` 只有定义，没有业务调用点。控制器仅在 NPC 对话中调用 `narrate_npc`。

计划要求接入的旅行、搜索、普通休息、快进夜晚、战斗摘要、战斗回合、风俗店、街头服务和统一性行为叙事均未完成。

### P0-3：在线 AI 实际不在线

`AIService()` 默认创建 `FakeAIProvider()`；项目中没有真实 Provider 实现或从环境变量装配 Provider 的代码。把设置切到 `online` 后，实际得到的仍是固定假文本。

这会使玩家误以为已启用真实 AI，也使“断网回退”“真实超时”“凭据读取”等验收项无法验证。上线前应将 UI 改为“模拟/开发模式”，或在真实 Provider 未配置时明确显示不可用并自动保持模板模式。

### P0-4：NPC AI 不知道玩家问了什么

控制器在玩家选择话题后生成本地文本，但调用 `narrate_npc` 时只传入 NPC 名称、角色和事件日志最后一条事件。所选 `topic` 没有传入；最后一条事件通常还与本次对话无关。

当前请求也缺少计划规定的：

- `npc_id`
- `selected_topic`
- `npc_personality_tags`
- `npc_knowledge_tags`
- `allowed_topics`
- `relationship_tier`
- `known_protagonist_facts`
- 规则层确定的淫乱度反应标签

因此 AI 只能给出泛化问候，不能可靠回答“休息价格”“任务线索”“当地传闻”或莉莉关系话题。

### P0-5：玩家被击败后战斗不会结束，陷入敌方行动循环

人工试玩已复现：玩家 HP 从 5 降到 0 并显示“被击败了”后，界面仍进入下一回合的“等待敌人行动”，敌人继续对 0 HP 玩家造成伤害，并重复显示“被击败了”。该状态可持续循环，玩家无法正常回到失败结算或检查点恢复流程。

代码层原因是敌方攻击结束后虽然把角色 HP 同步为 0，但 `enemy_turn()` 没有在玩家死亡时设置 `combat_over = True`，也没有生成并提交一次性的战败结果。`GameState.do_enemy_turn()` 只在 `combat_over` 已经为真时调用 `finish_combat()`，因此失败结算永远无法进入。

这是必须优先更正的核心玩法阻断项。修复要求：

- 敌方攻击及所有回合末伤害结算完成后，统一检查玩家是否存活。
- 首次确认玩家 HP 为 0 时立即设置战斗结束，停止推进回合和后续敌人行动。
- 生成一次且仅一次的稳定结构化击败事件，例如：

```python
GameEvent(
    event_type="player_defeated",
    description="玩家在战斗中被击败",
    data={
        "combat_id": combat_id,
        "defeated_by": enemy_id,
        "round": round_number,
        "player_hp": 0,
    },
)
```

- `player_defeated` 事件必须有稳定事件 ID，可写入事件日志、存档并交给本地模板或 AI 叙事，但 AI 不得决定失败惩罚。
- 失败惩罚、金钱损失、检查点恢复和游戏阶段切换只结算一次。
- 事件提交后立即返回 `combat_result.defeated = True`，由控制器进入“战斗失败”界面，不再显示下一回合。
- 同样检查逃跑反击、燃烧/中毒、零精力惩罚、反伤等非普通攻击伤害导致 HP 归零的路径，避免只修复敌人普通攻击。

最低回归测试应覆盖：

1. 敌方普通攻击令玩家 HP 归零后立即结束战斗。
2. 玩家不会再获得后续回合或受到第二次攻击。
3. 只产生一个 `player_defeated` 事件和一次失败结算。
4. 失败恢复后 `game_phase`、菜单状态与检查点状态正确。
5. 多敌人场景中，第一个敌人击败玩家后其余敌人不再行动。
6. 回合末状态伤害或零精力惩罚致死时行为一致。

## 4. 对话与 AI 交互专项评审

### 4.1 当前交互链路

```text
主菜单按 T
  → 显示 NPC 列表
  → 返回主菜单
  → 玩家另行输入 /talk 1
  → 选择一个预设话题
  → 输出一次固定模板或泛化 AI 文本
  → 按回车返回主菜单
```

该设计的主要问题：

- 按 `T` 只展示列表，不能在同一个界面直接选择 NPC，产生一次不必要的往返。
- 每次只能问一个话题，回答后退出，无法形成自然的交谈会话。
- AI 输出会替换本地确定性回答，而计划建议“先显示确定性结果，再追加增强叙事”；替换可能丢失价格、任务提示等必要信息。
- AI 没有接收玩家选择，不具备真正的问答语义。
- 话题可见性完全取自静态 `allowed_topics`，没有根据任务、关系、时间、地点、淫乱度或已知事件动态计算。
- 没有清晰区分“规则信息回答”和“角色风格表达”。价格、可用服务、任务状态等应由规则层生成事实，AI 只负责角色化措辞。
- 异常被 `except Exception: pass` 静默吞掉，玩家和开发者都无法知道为何回退。

### 4.2 建议的新交谈循环

```text
主菜单 T
  → 直接显示当前地点可见 NPC 并允许选择
  → 进入该 NPC 的会话页
  → 动态生成可用话题
  → 规则层解析所选话题并生成 DialogueTurnResult
  → 立即显示必要事实/状态变化
  → AI 按上下文生成角色化补充；失败则用本地角色模板
  → 留在同一 NPC 会话页，可继续选话题或离开
```

建议建立确定性的 `DialogueTurnRequest/DialogueTurnResult`：

```python
DialogueTurnRequest:
  dialogue_id
  npc_id
  topic_id
  location_id

DialogueTurnResult:
  success
  reason
  canonical_facts
  visible_topics_after
  relationship_delta
  triggered_event_ids
  npc_reaction_tag
  consumes_time_minutes
```

随后由上下文构建器把 `DialogueTurnResult`、NPC 人格、知识标签、关系层级和经过过滤的主角事实交给 AI。AI 不应决定事实、解锁、价格、任务或好感变化。

### 4.3 AI 模式建议

建议只保留玩家容易理解的两级设置：

- `off`：只使用完整本地文本。
- `online`：确定性文本照常显示，再追加 AI 角色化叙事；不可用时自动回退本地文本。

`template` 是实现细节，不必作为与 `off` 并列的玩家模式。若确实保留，应明确：`off` 是引擎简报，`template` 是本地角色化文本，`online` 是本地事实 + 在线增强。

内容模式应与 AI 模式完全独立，并统一使用计划中的枚举；当前代码只支持 `off/fade_to_black`，而计划不同位置出现 `off/fade/on`，需要先统一产品定义再写测试。

## 5. 其他高优先级缺陷

### P1-1：Policy 原地修改请求

`NarrationPolicy._filter_off` 和 `_filter_fade` 会直接改写 `request`、`request.event` 和 `request.player_public`，违反计划的请求不可变要求，也可能导致缓存、日志和调用方观察到不同上下文。

### P1-2：缓存键不完整且调用时未传上下文

缓存类虽然预留了 `context` 参数，但 `AIService` 的 `get/set` 没有传入上下文。实际键只有 `event_id + request_type + prompt_version`，缺少 `content_mode`、规范化上下文哈希和 Provider 模型 ID，存在跨上下文复用错误文本的风险。

### P1-3：输出验证器不满足计划

当前仅检查空文本、长度、少量关键词和淡出模式词表；未验证：

- 新出现的角色名
- 篡改结算数字
- 未结算物品、金钱、任务、好感的更广泛表达
- NPC 越权获知主角秘密

长度超限时当前直接截断并判安全，也可能产生残句；更稳妥的是按明确策略拒绝并回退。

### P1-4：主角结构化设定没有进入 AI 上下文

虽然存在 `PROTAGONIST_PROFILE` 和 `KNOWLEDGE_ACCESS`，但上下文构建器没有读取它们，也没有 `protagonist_public/private/voice/bloodline` 提示词文件。当前只传姓名、种族、等级、HP 和精力状态。

### P1-5：同意状态未实际使用

`ai_consent_shown` 被保存和读取，但首次开启在线 AI 时没有检查或写为 `True`。当前逻辑只根据 `ai_mode != online` 重复询问，字段成为无效数据。

### P1-6：Schema 3 迁移与备份恢复不完整

保存中写入了 Schema 3，但读取没有执行 `1 → 2 → 3` 迁移、枚举/资源/地点校验或未来 Schema 拒绝；主存档损坏时也不会尝试 `.bak`。

另外，事件读档时重新构造 `GameEvent` 会生成新 UUID，没有恢复存档中的事件 ID，违反事件 ID 往返稳定要求。

### P1-7：版本仍标记为 Phase 4 提示词

`PROMPT_VERSION` 和请求默认值仍为 `phase4-v1`，未升级到计划要求的 `phase5-v1`。

## 6. 已确认完成或有实质进展的部分

- `GameState.SCHEMA_VERSION = 3`、`GAME_VERSION = "0.3.0"`。
- 新游戏和旧存档缺少 AI 字段时会创建 `AIService`。
- `town_lewdness`、统一性行为 ID、结局 ID 和伴侣事件字段已进入状态与存档。
- 已有 `SexualInteractionRequest/Result` 和统一结算入口。
- 已建立结构化主角资料和 NPC 人格/知识/话题数据。
- 提示词通过白名单文件加载，没有让请求直接选择任意路径。
- AI 失败后有模板回退和简单熔断骨架。
- Python 编译检查通过，没有发现语法错误。

这些成果可作为下一轮整改的基础，不建议推倒重做。

## 7. 建议整改顺序

1. 立即修复战败终止逻辑，加入一次性的 `player_defeated` 结构化事件和对应回归测试。
2. 补齐计划中的自动化测试文件，优先覆盖现有 P0/P1，不要继续扩展 AI 功能面。
3. 重构 NPC 对话为连续会话循环，并建立确定性的 `DialogueTurnResult`。
4. 完成 NPC 知识过滤、动态话题和主角结构化设定注入。
5. 实现真实 Provider 装配；未配置时禁止把 Fake Provider 显示成在线 AI。
6. 按计划顺序接入旅行、搜索、休息、战斗和服务事件，保持“事实文本先显示、AI 只追加表达”。
7. 修复 Policy 不可变、缓存键、验证器和错误可观测性。
8. 完成 Schema 迁移、校验、事件 ID 恢复和 `.bak` 回退。
9. 执行完整自动化测试和 17 节人工验收后再复验。

## 8. 最终判定

**Phase 5：不通过。**

建议将当前里程碑标记为：

```text
Phase 5 implementation in progress
核心规则：部分完成
NPC 对话：原型可用，交互与上下文需重构
AI 叙事：骨架完成，主流程接入与真实 Provider 未完成
测试与迁移：未达到验收门槛
```
