# DasSpiel Phase 5 — Step 6 验收报告

> 最新复验：2026-07-20  
> 当前结论：**自动化门禁通过；真实 DeepSeek 联网与玩家实机流程待验，因此 Step 6 暂不关闭**  
> 说明：本节复验结果取代下方“初次验收报告”的旧结论；旧报告保留为整改基线。

## 0. 最新复验结果

本轮已完成初次验收列出的整改项：

- DeepSeek 已存在真实 Provider：从环境变量或仓库外部 Key 文件读取凭据，调用 `https://api.deepseek.com/chat/completions`，默认模型 `deepseek-v4-flash`。
- 未配置密钥时使用明确的 `UnavailableAIProvider`，拒绝开启在线模式；不会用 `FakeAIProvider` 冒充在线 AI。
- `topic/personality/knowledge/allowed_topics` 和搭档会话、摘要、召回记忆、权威状态均进入最终提示词。
- `T` 进入统一对象选择页；隐藏 `/talk` 只路由统一菜单，旧的第二套业务代码已移除。
- 搭档支持直接输入自然语言连续聊天；会话 ID 稳定、轮次 ID 唯一。
- 最近 8 轮、滚动摘要、结构化长期记忆、真实来源校验、批次原子提交和存档往返已接入运行链。
- 上下文按摘要、召回记忆和近期对话分别执行 Token 预算；调试记忆 ID 只报告实际注入项。
- Validator 会拒绝“已经到达、已经使用、任务已接取、装备已更换”等越权完成声明并回退本地文本。
- 战斗击败设置 `combat_over`，只产生一次 `player_defeated` 事件，只结算一次失败，不再继续敌方回合循环。
- Controller 级测试覆盖无效选择留页、NPC 连续两个话题、搭档连续两轮及会话/轮次 ID。
- 战斗测试改用临时存档目录；复跑后正式存档目录没有新增测试文件。

自动化证据：

```text
python -m unittest discover -s tests -v
Ran 92 tests
OK

python -m compileall -q DasSpiel tests
退出码 0
```

尚未完成且必须由实机提供的证据：

1. 使用用户自己的 DeepSeek Key 得到一次真实 `source=ai` 响应。
2. 游戏内完成 `T → 选择莉莉 → 连续自然语言聊天 → Q 返回`。
3. 实机复测一次玩家战败，确认显示一次击败事件后退出战斗并恢复检查点流程。

真实 API 密钥不得写入仓库。配置与实机步骤见 `DEEPSEEK_SETUP.md`。

---

## 初次验收报告（整改前历史基线）

> 验收日期：2026-07-20  
> 验收依据：`GameOC_MVP_Phase5_Step6.md`，重点按 `D06-01～D06-23` 逐项核对  
> 验收方法：静态调用链检查、专项与全量测试、编译检查、存档隔离观察  
> 当时结论：**不通过，继续停留在 Step 6**

## 1. 结论摘要

Step 6 前半部分已有实质进展：

- 主菜单 `T` 已进入交谈对象选择循环。
- 当前地点 NPC、内容模式和已加入搭档的可见性规则已提取为纯函数。
- 普通 NPC 已改为连续话题页。
- Step 5 的结构化 NPC 提示词链仍保留。
- 莉莉已有自然语言连续聊天入口。
- 空输入、退出、本地回退和最近 8 轮窗口已有实现。

但是长对话解决方案尚未进入运行链。`MemoryStore`、`ConversationSummary`、结构化记忆和 `assemble_companion_prompt()` 只有孤立实现及直接单元测试，Controller 和 AIService 完全没有调用它们。实际游戏仍然只是截断为最近 8 轮，早期内容会直接遗忘。

此外还有 `/talk` 旧交互残留、记忆候选验证不符合指挥文件、Token 预算未执行、记忆未进入 GameState/存档、专项测试未覆盖真实 Controller 循环等问题。

## 2. 自动化与编译结果

### Step 5/NPC 专项

```text
Ran 8 tests
OK
```

### 全量测试

```text
Ran 77 tests
OK
```

### 编译检查

```text
python -m compileall -q DasSpiel
退出码 0
```

全量运行期间出现：

```text
存档失败：[WinError 5] 拒绝访问：autosave.tmp -> autosave
```

虽然 unittest 最终返回 OK，但这说明至少一个测试仍触碰真实 `DasSpiel/saves/autosave`，违反测试必须使用临时存档目录的隔离要求。该测试结果不能视为完全干净的全量门禁。

## 3. D06 逐项验收矩阵

| 编号 | 结果 | 验收说明 |
|---|---|---|
| D06-01 `T` 选择循环 | 通过 | 主菜单 `t` 调用 `_run_dialogue_target_menu()`，函数使用循环保持页面 |
| D06-02 不依赖 `/talk` | 部分通过 | 正常入口已使用 `T`，但旧 `/talk` 解析、函数和玩家可见教学文本仍保留 |
| D06-03 当前地点 NPC | 通过 | `collect_visible_dialogue_targets()` 按当前地点过滤 |
| D06-04 搭档加入与去重 | 通过 | 未加入隐藏，加入后单独追加一次莉莉 |
| D06-05 内容模式可见性 | 通过 | 敏感 NPC 使用稳定角色/标签过滤 |
| D06-06 无效输入留在页面 | 通过 | 解析失败后继续对象选择循环 |
| D06-07 NPC 连续会话 | 通过 | `_run_npc_topic_session()` 回答后继续循环 |
| D06-08 每轮重算话题 | 通过 | 每轮重新调用 `get_visible_topics()` |
| D06-09 保持 Step 5 | 通过 | 8 项 NPC 专项测试通过，非法话题不调用 Provider |
| D06-10 本地事实优先 | 通过 | 先打印本地回答，在线 AI 仅追加 |
| D06-11 搭档连续聊天 | 部分通过 | 有连续输入循环，但没有稳定 turn ID，conversation ID 创建后未使用 |
| D06-12 空输入/退出 | 通过 | 空输入继续；退出词直接返回，不调用服务 |
| D06-13 AI 不执行行动 | 部分通过 | 当前服务没有调用规则动作，状态测试通过；验证器尚未系统拒绝“已执行行动”的叙事声明 |
| D06-14 搭档上下文和知识 | 部分通过 | 地点、关系、授权事实已进入基础提示词；没有独立 `CompanionDialogueRequest`，也未接入记忆层 |
| D06-15 AI 失败回退 | 通过 | off/异常等路径回退到本地搭档叙事器 |
| D06-16 最近 8 轮 | 通过 | Controller 保持最多 16 条消息，渲染器再次截取最近 8 轮 |
| D06-17 滚动摘要 | 不通过 | 只有 `ConversationSummary` 数据类，没有摘要更新服务或运行时调用 |
| D06-18 结构化长期记忆 | 不通过 | 数据类与 `MemoryStore` 存在，但未进入 GameState、AIService、Controller 或存档 |
| D06-19 候选验证/幂等 | 不通过 | 未接入自动提取；`shared_event` 只检查 turn ID 非空，不验证真实 GameEvent；批次中无效候选会被部分提交，与“整批拒绝”要求相反 |
| D06-20 按话题检索 | 不通过 | `query()` 只有孤立测试，实际聊天从未调用；召回结果不会进入最终 Prompt |
| D06-21 GameState 优先 | 部分通过 | 孤立装配器包含状态文本，但实际 companion Prompt 不使用该装配器，冲突优先级没有运行时保证 |
| D06-22 Token 预算 | 不通过 | 常量存在，但没有 Token 计数、预算执行、摘要压缩或规定顺序裁剪 |
| D06-23 全量与人工门禁 | 不通过 | 测试虽为 77 项 OK，但有真实存档写入警告；没有三组人工验收和状态证据 |

## 4. P0 阻断项

### P0-1：长记忆模块未接入实际聊天

实际运行链为：

```text
Controller recent_turns
  → AIService.narrate_companion_turn()
  → build_companion_chat_context()
  → render_user_prompt()
  → Provider / fallback
```

其中没有：

- `ConversationSummary`
- `MemoryStore`
- `MemoryCandidate`
- `assemble_companion_prompt()`
- 记忆检索结果
- Token 预算装配

因此超过 8 轮后，早期对话被直接丢弃。当前不能声称已经解决“聊天太长忘记数据”的问题。

### P0-2：记忆没有进入 GameState 和存档

`GameState` 中不存在 `memory_store`、`companion_memories`、`companion_trackers`、`memory_schema_version` 或等价字段；`to_dict/from_dict` 也没有记忆分区。

即使未来手动向 `MemoryStore` 加入记录，退出游戏后也会全部丢失，无法实现跨会话长期记忆。

### P0-3：没有滚动摘要工作流

指挥文件要求超过 8 轮后将退出窗口的内容纳入 300～500 字滚动摘要，并每新增 4 轮更新一次。当前 Controller 只是：

```python
recent_turns = recent_turns[-16:]
```

被裁掉的内容没有进入任何摘要，也没有版本和回退。

## 5. P1 高优先级问题

### P1-1：`/talk` 旧交互仍存在

控制器仍然：

- 解析 `cmd.startswith("/talk")`
- 保留 `_do_npc_talk(command)` 第二套流程
- 显示“格式：/talk”和示例
- 错误提示要求玩家输入 `/talk`

这造成新旧两套交谈逻辑并存，后续话题可见性、知识过滤和连续会话容易再次分叉。

### P1-2：conversation ID 和 turn ID 没有实际作用

Controller 创建了 `conversation_id`，但没有传入请求、历史或摘要。每轮也没有生成稳定 `turn_id`。因此无法：

- 可靠标识记忆来源
- 幂等提取
- 记录摘要覆盖范围
- 防止重复提交

### P1-3：记忆来源验证不足

`shared_event/revealed_fact` 只要求 `source_turn_ids` 非空，并未确认 ID 真实存在，更没有验证 `source_event_ids` 指向 GameState 中的稳定事件。任意伪造的 `t1` 就可提交“击败遗迹守卫”。

### P1-4：批次验证与文档相反

指挥文件规定 Provider 输出中任一候选验证失败时整批拒绝，不能部分猜测提交。当前 `MemoryStore.propose()` 逐条提交；测试 `test_partial_writes_rejected` 实际断言“一条合法记录仍被提交”，测试名称与行为也不一致。

### P1-5：Token 预算只是常量

`COMPANION_CONTEXT_BUDGET` 没有被 Token 计数器使用。`assemble_companion_prompt()` 只限制最近消息数量与检索条数，并不限制：

- 固定资料长度
- 状态文本长度
- 摘要长度
- 单条/总记忆长度
- 总输入 Token
- 输出预留

也没有实现“先减少记忆 → 压缩摘要 → 减少旧 recent”的裁剪顺序。

### P1-6：专项测试没有覆盖真实交互循环

`test_dialogue_ui.py` 主要测试纯函数，没有模拟：

- `T → 无效输入 → 仍在选择页`
- `NPC → 连续两个话题 → Q 返回对象页`
- `搭档 → 连续三轮 → Q 返回对象页`
- 本地文本显示顺序

因此 Controller 层的交互闭环仍主要依赖静态阅读。

### P1-7：测试触碰真实存档

全量测试出现 autosave 拒绝访问，说明存档测试隔离未完成。必须定位调用方并改为临时目录，测试不得污染或依赖玩家存档。

## 6. 必须整改的执行顺序

### FIX-06-01：先接通会话标识和滚动摘要

1. 每次搭档会话创建并实际使用 `conversation_id`。
2. 每条玩家/搭档消息具有稳定 `turn_id`。
3. 最近窗口移出的消息进入有版本 `ConversationSummary`。
4. 摘要失败保持上一版本，不能阻断聊天。
5. 增加 20 轮真实会话测试。

### FIX-06-02：接通 MemoryStore

1. `GameState` 持有 MemoryStore 或隔离记忆分区。
2. `to_dict/from_dict` 完成记忆往返。
3. 会话结束或达到阈值时提取候选。
4. 验证后提交，下一轮按当前输入检索。
5. 将召回内容和 memory ID 送入最终 companion Prompt。

### FIX-06-03：修正验证原子性和来源真实性

1. Provider 批次先完整验证，再统一提交。
2. `shared_event/revealed_fact` 必须关联真实事件或知识解锁。
3. `source_turn_ids` 必须属于当前/已知会话。
4. 修正与新增测试，拒绝任意伪造 ID。

### FIX-06-04：实现实际 Token 预算

1. 引入统一 Token 估算/计数入口。
2. 最终 Prompt 装配只走一个函数。
3. 实现固定区块、状态、摘要、记忆、recent 和输出预留预算。
4. 实现并测试规定的裁剪顺序。

### FIX-06-05：删除或收口旧 `/talk`

删除玩家可见教学文本和第二套业务逻辑；如保留隐藏兼容命令，必须路由至新会话函数。

### FIX-06-06：补 Controller 与存档隔离测试

使用 mock input/output 和临时保存目录验证完整交互路径，并消除全量测试中的真实 autosave 写入。

## 7. Step 6 复验门禁

只有以下全部满足才可通过：

- [ ] D06-01～D06-23 全部 PASS，不存在“部分通过”。
- [ ] 运行时 companion Prompt 实际包含摘要和召回记忆。
- [ ] 超过 20 轮后可召回早期已验证事实。
- [ ] 记忆可随存档往返，旧存档安全默认为空记忆。
- [ ] 虚构来源、越权秘密和任一无效候选不会产生部分写入。
- [ ] Token 预算和裁剪顺序有自动化证据。
- [ ] `/talk` 不再形成第二套玩家交互。
- [ ] Controller 三条完整交互路径有测试。
- [ ] 全量测试没有真实存档写入或权限警告。
- [ ] 三组人工验收均附输入、输出和状态快照。

当前状态：**FAIL — 不允许进入下一 Step。**
