# DasSpiel Phase 5 Recovery — Step 5 重新验收报告

> 验收日期：2026-07-20  
> Step 映射依据：`WorkflowDiagnosis.md` 的顺序 `P0-5 → P0-2 → P0-3 → P0-4 → P0-1 → P0-6`  
> 本次验收对象：Step 5 / P0-4「NPC AI 不知道玩家所选话题与上下文」  
> 结论：**不通过，继续停留在 Step 5**

## 1. 验收结论

本轮实现有部分进展：控制器已把所选 `topic` 传给新入口 `narrate_npc_with_topic()`；上下文构建器也把 NPC ID、话题、允许话题、人格标签、知识标签和城镇淫乱度写入 `NarrationRequest`。

但这些字段没有进入最终提示词，真实 Provider 实际仍看不到玩家问了什么，也看不到 NPC 人格、知识范围、允许话题或主角可知事实。Step 5 的核心目标没有闭环，因此不能关闭 P0-4。

## 2. 自动化结果

执行：

```powershell
python -m unittest discover -s tests -v
```

结果：

```text
Ran 18 tests in 0.082s
OK
```

执行：

```powershell
python -m compileall -q DasSpiel
```

结果：退出码 0。

上述 18 项测试只覆盖战斗和库存，没有任何 NPC 对话、AI 上下文、知识过滤或提示词渲染测试。因此“全量测试通过”不能证明 Step 5 通过。

## 3. 门禁检查

| Step 5 要求               | 结果   | 证据                                                        |
| ----------------------- | ---- | --------------------------------------------------------- |
| 所选话题进入请求对象              | 部分通过 | `event["topic"]` 已写入 `NarrationRequest`                   |
| 所选话题进入 Provider 提示词     | 不通过  | `request_variables()` 未映射 topic，模板无 topic 占位符             |
| NPC ID 进入 Provider 提示词  | 不通过  | 请求中存在，渲染后丢失                                               |
| NPC 人格标签进入 Provider 提示词 | 不通过  | `location.npc.personality` 存在，但渲染器不读取                     |
| NPC 知识标签进入 Provider 提示词 | 不通过  | `location.npc.knowledge` 存在，但渲染器不读取                       |
| `allowed_topics` 被规则层验证 | 不通过  | 构建器只复制列表，没有拒绝越权 topic                                     |
| 关系层级进入上下文               | 不通过  | 请求结构和构建逻辑均没有 `relationship_tier`                          |
| 主角事实按知识标签过滤             | 不通过  | `GameState.get_protagonist_facts()` 不存在，`known_facts` 未生成 |
| 主角可知事实进入提示词             | 不通过  | 提示词仍读取 `EVENT_FACTS`，而话题请求没有 `facts`                      |
| 城镇淫乱度原值与层级进入提示词         | 部分通过 | 通用 `town_fame` 被渲染，但命名仍是 fame，缺少规则反应标签                    |
| 确定性事实先显示，AI 只追加表达       | 通过   | 控制器先打印本地答案，再追加安全 AI 文本                                    |
| Step 5 专项测试             | 不通过  | 不存在 NPC/AI 对话测试                                           |

## 4. 运行时证据

以旅店老板和 `rest_info` 构造请求时，请求对象包含：

```python
{
    "type": "npc_talk",
    "topic": "rest_info",
    "npc_id": "village_innkeeper",
    "allowed_topics": ["greeting", "local_rumor", "rest_info"],
    "lewdness_value": 0,
    "lewdness_tier": "清白无闻",
}
```

但最终渲染提示词只有：

```text
- NPC：旅店老板
- NPC 身份：innkeeper
- 事件类型：npc_talk
- NPC 可知事实：无
```

其中没有 `rest_info`、人格、知识标签、允许话题或已过滤主角事实。Provider 无法判断玩家是在问住宿，仍只能生成泛化回应。

## 5. 必须修正项

### STEP5-FIX-01：补齐明确的 NPC 对话请求字段

不要继续把不同语义塞进 `location`、`event` 和 `town_fame`。建立明确字段或独立数据类，至少包含：

```python
npc_id
selected_topic
npc_personality_tags
npc_knowledge_tags
allowed_topics
relationship_tier
town_lewdness_value
town_lewdness_tier
npc_reaction_tag
known_protagonist_facts
canonical_facts
```

### STEP5-FIX-02：在规则层验证话题

`selected_topic` 不在 `allowed_topics` 时必须拒绝构建在线请求，并返回确定性的“不知道/拒绝/转移话题”结果。不能只依赖 UI 菜单保证输入合法。

### STEP5-FIX-03：实现主角事实知识过滤

实现可测试的知识过滤入口。NPC 只能收到其 `knowledge_tags` 有权访问的 `PROTAGONIST_PROFILE` 条目；不得因为字段存在于本地文件就全部注入。

### STEP5-FIX-04：补齐提示词映射与模板

`request_variables()` 和 `npc_dialogue_user_v1.md` 必须显式渲染所选话题、人格、知识范围、关系层级、城镇淫乱度、规则反应标签、已过滤主角事实和确定性事实。

重点是验证最终 `render_user_prompt()` 的字符串，而不只是检查中间请求对象。

### STEP5-FIX-05：补专项测试

至少新增并通过：

1. `rest_info` 明确出现在最终提示词。
2. 两个不同话题生成不同提示词。
3. NPC 人格和知识标签出现在最终提示词。
4. 未授权话题被规则层拒绝且不调用 Provider。
5. 普通 NPC 看不到 private/supernatural 主角事实。
6. 莉莉只在满足知情条件时收到 familiar/private 事实。
7. 不同城镇只读取当前城镇淫乱度。
8. 关系层级和规则反应标签进入提示词。
9. AI 失败时仍显示正确的本地话题回答。
10. AI 调用前后 GameState 与 RNG 快照一致。

## 6. 复验门禁

Step 5 只有在以下条件全部满足时才能关闭：

- [ ] 最终提示词包含玩家所选话题。
- [ ] 最终提示词包含 NPC 人格、知识范围和关系层级。
- [ ] 主角事实经过真实、可测试的知情过滤。
- [ ] 非法话题不能调用 Provider。
- [ ] 城镇淫乱度和规则反应标签准确进入请求。
- [ ] 确定性事实先显示，AI 不替换或改写规则结果。
- [ ] NPC/AI 专项测试全部通过。
- [ ] 全量回归与编译检查通过。

当前状态：**FAIL — 不允许进入 Step 6。**
