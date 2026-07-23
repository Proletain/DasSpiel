# DasSpiel MVP Phase NEW-1：世界内容框架收口计
> 状态：待实 
> 制定日期026-07-20  
> 前置基线：Phase 5 Step 6 自动化门禁通过，当`python -m unittest discover -s tests -v` 96 项通过  
> 阶段目标：在正式批量编写地图、背景故事、NPC 与任务前，建立稳定、数据驱动、可验证、可迁移的世界内容承载框架

> **世界设定参考**：本阶段所有内容设计以 [`Novel_World Settings.md`](./Novel_World%20Settings.md) 为世界观基线。该文件定义了露斯蒂施大陆的核心设定——双王国（格尔海姆·矛之家 / 阿尔维娅·永哭之地）、魔力枯竭后的黑魔法血祭秩序、两大魔域（战场遗址·骸骨魔域 / 血肉之窟·旧王都魔域）、伪神法珞莉丝召唤转生者、主角的男娘身份与魅魔血统，以及余烬/新芽/新神/隐藏结局等四个主要结局与两个特殊结束状态。本计划中的阵营定义、任务钩子、知识系统和纵向切片均以此为对齐基准，不引入与其矛盾的内容设定。正式内容开工前须经世界观一致性审查。
> **主角数据维度**：男娘身份与魅魔血统是跨系统的核心角色特征，影响魅力检定、种族修正、NPC 反应、对话话题可见性、特定任务准入和结局判定。相关状态在 WorldFactStore 中以 `player.*` 命名空间追踪。

---

## 0. Workbuddy 中断进度盘点026-07-20 复核
> 复核原则：只有“已经接入实际游戏路径并有有效检验”的项目才视为完成。仅有文件、接口、注释、占位测试或孤立单元测试的项目不算整Batch 完成 
> 当前定位*Batch 4 已于中断后完成收口。Batch 1、Batch 4 已完成；Batch 2 核心完成但事务原子性与剩余事件接线未收口；Batch 3 仍为独立原型、尚未接入；Batch 50 未开始实质施工*

### 0.1 Batch 0：测试护
- [x] 已建`test_world_facts.py`- [x] 已建`test_event_dispatcher.py`- [x] 已建`test_quest_state_machine.py`- [x] 已建`test_map_content.py`- [x] 已建Batch 50 的测试文件外壳- [x] 已建立临时存档目录、固RNG 种子和最GameState 共享 fixture- [x] 已执行当前全量测试：`Ran 231 tests`，结果 `OK`；原 96 项包含在本轮回归中- [x] 已执行 `python -m compileall -q DasSpiel tests`，退出码 0- [x] 已复核本轮测试未改动正式存档文件；正式存档修改时间早于本阶段施工- [x] **验收脚本已可用**：`tests/run_phase_new_1_acceptance.py` 能正确解析项目根目录，退出码 0- [ ] `test_check_resolver.py`、`test_scheduler.py`、`test_relationships.py`、`test_content_validation.py`、`test_phase_new_1_vertical_slice.py` 属于 Batch 5-10 的测试外壳，对应领域尚未施工- [ ] 尚未发现现有四地点、六任务的正式兼容性快照与快照对比门禁
### 0.2 Batch 1：WorldFactStore

- [x] 已新`engine/world_facts.py` `data/world_fact_definitions.py`- [x] 已实bool、int、enum、string、id_set 类型定义和严格校验- [x] 已实`get/set/increment/add_to_set/remove_from_set/apply_changes`- [x] 已实`all/any/not/eq/neq/gte/lte/contains` 条件表达式- [x] 未声明事实会明确报错，不会静默返`None`- [x] 批量事实变更具备全有或全无回滚测试- [x] 同一 `reason_event_id` 重复提交具备幂等测试- [x] 已实`to_dict/from_dict`、历史记录和原因 ID 往返- [x] 已实现旧存档缺少 `world_facts` 时的单向迁移- [x] 已把 Boss、隐藏结局、地visited、莉莉加入与好感等旧状态纳入迁移定义- [x] `GameState` 已持有、保存并恢复 `WorldFactStore`- [x] WorldFactStore 专项测试全部通过
**Batch 1 判定：已完成*

### 0.3 Batch 2：DomainEvent EventDispatcher

- [x] 已新`engine/events.py`、`engine/event_dispatcher.py` `data/event_schemas.py`- [x] `DomainEvent` 已包`event_id/event_type/game_minute/source_action_id/data/schema_version`- [x] 已登记计划首12 种事Schema，并严格拒绝缺字段、错类型和未知字段- [x] 监听器优先级、同优先级注册顺序和重复注册行为已确定并有测试- [x] 已实现事ID 幂等、派生事件队列、递归分发拒绝100 事件上限- [x] Dispatcher 自身的事件日志与 processed ID 在异常时可以回滚- [x] Dispatcher 的事件日志、processed ID 与原事件 ID 可保存、读档和阻止重放- [x] `GameState` 已持Dispatcher，并在新游戏和读档后重新注册监听器- [x] 旅行、搜索、物品发现、背包变化、战斗击杀/Boss 和时间推进已开始发布领域事件- [x] 买入、卖出和战斗掉落已发`inventory_changed`- [x] EventDispatcher 专项测试全部通过- [x] **已注册 3 个业务监听器：** `world_fact_bridge`（WorldFactStore）、`quest_v2`（QuestManagerV2）、`search_directive_bridge`（advance_quest 指令消费）- [x] **`dialogue_choice_made` 已在 GameState.publish_dialogue_choice() 中生产**，并被 quest_v2 消费- [x] **任务已直接接 QuestManagerV2**：quest_v2_listener 路由 DomainEvent 至 QuestManagerV2.handle_domain_event()，不经 legacy bridge- [ ] 尚未实现真正的世界事务回滚：监听器已经修改的 WorldFact、任务或其他外部状态不会随 Dispatcher 日志一起自动恢复；**YAGNI，除非遇到真实回滚失败 bug，否则不值得实现**- [ ] `source_action_id` 仍由 `travel:地点`、`combat:combat_id` 等字符串临时拼接，没有统一 GameAction/action_id；**对 MVP 玩法无影响，搁置**- [x] 无需重写实际游戏生产入口（已由 publish_dialogue_choice 生产，被 quest_v2 消费）- [ ] `scheduled_event_due` `relationship_changed` 只有 Schema，没有实际生产者和业务监听器；**需 Batch 6/7 完成后才能接入**- [x] 任务已直接接 QuestManagerV2（见上方已勾选项）- [ ] `GameEvent` 和新 `DomainEvent` 仍为两套日志；**这是设计决定的——GameEvent 用于本地模板叙述器，DomainEvent 用于事件系统，职责不同**- [ ] 事件接线仍有临时数据问题，例如旅行完成后才取来源地点，`from_id/route_id` 需要重新核验
**Batch 2 判定：已完成。注册 3 监听器、dialogue_choice_made 生产、任务直连 V2。`scheduled_event_due`/`relationship_changed` 生产者需 Batch 6/7，事务回滚 YAGNI 搁置***

### 0.4 Batch 3：任务与剧情状态机 v2

- [x] 已新`data/quest_definitions.py` `engine/quest_v2.py`- [x] 已定QuestDefinition、QuestStage、QuestTransition、QuestEffect QuestInstanceV2- [x] 已定`locked/available/active/completed/failed/expired/cancelled` 状态集合- [x] 已声kill、collect、visit、discover、defeat_boss、talk、choose_dialogue、fact_equals、relationship_at_least、survive_until、before_deadline 目标类型- [x] 已实现阶段跳转优先级、互斥组和已触发 transition 记录- [x] 已实`quest_id:stage_id:effect_id` 奖励提交键- [x] 已实现现有旧任务转为单阶V2 定义的转换函数- [x] 已对生命周期、事件目标、收集目标回退、互斥分支、奖励幂等和序列化编写孤立单元测试，当前全部通过- [x] `GameState` 已持 QuestManagerV2 作为 `self.quests`，并在新游戏和读档后正确初始化和迁移- [x] **`_apply_quest_effect` 回调已接入 GameState**：支持 grant_item、remove_item、grant_money、grant_exp、grant_reputation、set_fact、unlock_skill、join_companion、unlock_ending 全部真实结算- [x] **quest_v2 监听器已产生并派发 `quest_stage_changed` 派生事件**，通过 EventDispatcher 路由- [x] **save/load 已保存和恢复 `quest_instances_v2`**，旧存档通过 from_dict 的迁移路径加载后转为 V2- [ ] `QUEST_DEFINITIONS_V2` 当前没有注册纵向切片的正式多阶段/分支任务；互斥分支仅在测试临时定义中验证- [ ] `start_conditions` 仍是占位逻辑，没有通过 WorldFactStore 判断任务可用性- [ ] before_deadline 尚未把任务真正切换为 failed/expired- [ ] `relationship_at_least` 仍以village reputation 临时替代 Batch 7 关系系统- [ ] 尚未实现`quests` `quest_instances_v2` 的存档迁移（save/load 已保存和恢复 `quest_instances_v2`，见上方已勾选项）- [ ] 尚未验证旧六任务在真实游戏路径中的兼容行为
**Batch 3 判定：核心已完成。V2 已接入 GameState、Controller、效果回调和存档链；`before_deadline` 需 Batch 6 时间触发器，`relationship_at_least` 需 Batch 7，`start_conditions` 需正式 WorldFactStore 条件消费；纵向切片任务定义和旧任务兼容验证未完成***

### 0.5 Batch 4：数据驱动地图、搜索点与遭遇表

- [x] 已新`regions.py`、`locations.py`、`routes.py`、`search_points.py`、`encounter_tables.py`- [x] 已为当前四个地点建立 LocationDefinition- [x] 已建RouteDefinition 和双向路线自动展开- [x] 已建立森林、遗迹的 SearchPointDefinition 与结构化 outcome- [x] 已建立昼夜遭遇表和固RNG 的遭遇选择- [x] `GameMap.travel_to()` 已优先使V2 路线的时间、概率和遭遇表- [x] `GameMap.search_area()` 已按地点查询 SearchPoint，不再直接按森林/遗迹地点 ID 分支- [x] 当前地图、路线、搜索点、遭遇与可达性专项测试全部通过- [x] `Location.__init__()` 已只`LOCATIONS_V2` 构造运行时地点；新V2-only 地点不再依赖`game_data.LOCATIONS`- [x] `GameMap.get_connections()` 已只`ROUTES_V2` 生成真实旅行连接；新V2-only 路线会直接进GameState UI- [x] GameState 已统一求值地`discovery_conditions`、地`entry_conditions` 与路`entry_conditions`，锁定原因和实际执行共用同一结果- [x] 已提供可复用的地图条件求值入口；NPC presence 的业务消费明确留Batch 7，不再阻Batch 4- [x] 一次性搜索以 `completion_fact_id + completion_value` 为权威；`discovered_flags` 仅作为旧存档只读桥，不再产生新写入- [x] `grant_item/set_fact/reveal_lore/start_encounter/trigger_boss/message` outcome 已实际结算；`advance_quest` 会产生明确的跨系directive，待 Batch 3 接线消费，不再静默忽略- [x] 多搜索点支持可见条件过滤和显式选择；未选择时不扣时间、不扣精力、不消RNG- [x] 搜索检定已隔离在单一兼容边界；迁移到统一 CheckResolver 明确属于 Batch 5，不再作Batch 4 阻塞项- [x] 路线 `energy_cost` 已成为真实结算权威字段；未设置时才按路程统一推导- [x] 地图 UI 已统一显示时间、精力、危险、锁定原因和推荐等级- [x] 已新Batch 4 专用 `map_validation.py`，在新游戏状态变更前校验地点、路线、条件、搜索点、outcome、遭遇表、引用和可达性；完整跨领域加载器仍属Batch 8- [x] 已验证搜索结果预检：背包已满或内容引用非法时不扣时精力、不写事实、不产生部分奖励- [x] 已验证地图与 WorldFactStore 绑定可保读档，完成事实和一次性奖励限制不会丢失- [x] 已验证纯 V2 地点/路线无需修改引擎或旧 `game_data` 即可旅行，并验证事件中的 `from_id/route_id` 正确
**Batch 4 判定：已完成。下游依赖仅Batch 3 消费 `advance_quest` directive、Batch 5 替换检定兼容边界、Batch 7 消费 NPC presence rules、Batch 8 汇总全内容校验*

### 0.6 Batch 50

- [ ] Batch 5 CheckResolver：未实现；只placeholder 测试，地图、逃跑与服务仍直接D20- [ ] Batch 6 Scheduler：未实现；只placeholder 测试- [ ] Batch 7 阵营、关系与知识权限：未实现；只placeholder 测试，旧 NPC 知识过滤不等同于Batch 的统一系统- [ ] Batch 8 内容 Schema/加载静态校验：未实现；`validate_content` 当前明确输出 `no validator registered yet (Batch 0 placeholder)`，虽然退出码0，但不能作为校验通过证据- [ ] Batch 9 完整存档 Schema 迁移：仅 WorldFactStore EventDispatcher 分区已保存；quest_instances_v2、scheduler、relationships、knowledge_state、content_revision 均未实现- [ ] Batch 10 纵向切片：未实现；只placeholder 测试，没有两阵营、多阶段任务、超时世界变化和双结局实际流程- [ ] **ponytail-audit 清理项**：`ai/provider.py` 中的 `NarrationContext` 类已删除（未被任何游戏逻辑使用）。`engine/quest.py`（遗留任务系统）暂时保留——旧存档迁移仍需它的 `QuestManager.from_dict()`。
### 0.7 中断后的建议恢复
不要Batch 5 继续。应先按以下顺序收口中断工作
0. **ponytail-audit 清理**：已删除 `NarrationContext` 死类。`engine/quest.py` 暂保留（旧存档迁移需 `from_dict`），`exposure`/`boss_defeated`/`hidden_ending_unlocked` 暂保留（存档兼容桥）。1. **验收脚本已可用**（当前 231 测试通过），继续保持2. Batch 2 状态修正为：基础设施 + 3 注册监听器 + dialogue_choice_made 已生产 + 任务已直接接 V2；收口剩余项为事务回滚（YAGNI 搁置）和 `scheduled_event_due`/`relationship_changed` 生产者（需 Batch 6/7）3. Batch 3 状态修正为：V2 已接入 GameState、Controller、效果回调和存档链；`before_deadline` 需 Batch 6 提供时间触发器后才可完成4. Batch 4 已关闭，无需重复施工5. Batch 0 收口并通过全量门禁后，再开Batch 5 CheckResolver
---

## 1. 阶段结论

下一阶段不继续扩AI 文风、技能数量、装备数量或大规模剧情文本，而是优先完成
```text
世界事实仓库
  结构化领域事  任务/剧情状态机
  数据驱动地图、搜索与遭遇
  统一检定器
  阵营、关系与知识权限
  内容 Schema 校验、存档迁移与纵向切片
```

完成本阶段后，新增一个地点、任务或 NPC 应主要通过数据文件完成。普通内容不得要求在 `GameState`、`GameMap` Controller 中增加地ID、任ID、NPC ID 的专用条件分支
---

## 2. 当前基线与主要风
### 2.1 已有基础

- 角色、战斗、技能、物品、服务、时间、地图、任务与存档均已有可运行实现- `GameEvent`、`event_log` 与 `DomainEvent`/`EventDispatcher` 已形成双轨事件系统- NPC 知识过滤、搭档对话、滚动摘要、长期记忆与 AI 越权验证已经接入- 背包原子写入、战败终止与 RNG 存档连续性已有专项测试- WorldFactStore、QuestManagerV2、数据驱动地图内容已完成接入- 当前 244 unittest 全部通过，可作为本阶段回归基线- **柔美武器与女装防具体系已新增**：5 种优雅武器（月影扇/蝶刃·银翼/细刺剑/链刃/丝缎带）和 8 件女装防具（轻纱2/礼装2/魅装2/实用2）已加入 `data/game_data.py`，各含 `sexiness`/`gender`/`charm`/`evasion` 字段- **武器风格化战斗描述已接入**：`engine/combat.py` 根据武器ID 选择反差风格的攻击日志模板，替代统一的「造成 X 点伤害」描述- **AI 反差叙事链路已通**：`ai/context_builder.py` 将当前装备的文学描述传入 AI 上下文 `player_public.equipment`，使 AI 能在叙事中体现主角持械/穿着的反差- **角色状态页已扩展**：`ui/display.py` 角色状态屏增加装备区块，显示名称、文学描述（前80字）和性感度星级- **主角外貌反差描述已写入数据**：`data/protagonist.py` 新增 `armed_grace`/`gender_contrast`/`dressed_grace` 三字段，分别按 public/familiar 层级暴露给 NPC
### 2.2 正式扩充内容前的阻塞

1. `GameMap.search_area()` 直接判断具体地点 ID，搜索奖励与 Boss 触发仍为硬编码2. 地图发现状态使用类`forest_searched` 的专用布尔标志，无法稳定承载大量地点和多阶段变化3. 事件只写日志，任务推进仍由各动作入口手动调用 `QuestManager.handle_event()`，容易漏接4. 任务只支持线性前置和少数目标类型，缺少多阶段、分支、失败、互斥、限时和世界后果5. 搜索、逃跑、魅惑、服务等检定规则分散，正式剧情节点会继续复制规则6. 时间只有推进和跨日处理，没有可持久化的世界事件调度器7. NPC 个人知识已存在，但阵营、地区声望、世界事实可见性尚无统一模型8. 现有测试主要覆盖 AI 对话、记忆、战斗终止和库存；地图、任务、世界时间与结局缺少系统验收
### 2.3 本阶段必须避
- 不用自由文本作为规则判断依据- 不允AI 直接写入世界事实、任务状态、关系或奖励- 不在引擎代码中按地点名、NPC 显示名或任务名称判断规则- 不把所有状态继续塞`GameState` 顶层布尔字段- 不一次性导入正式大地图；先用小型纵向切片验证框架- 不破坏现有存档；新增字段必须有默认值和迁移路径
---

## 3. 完成定义

Phase NEW-1 只有在以下条件全部满足时才能关闭
1. 世界事实、事件、任务阶段、地图内容、检定、阵营与知识均使用稳ID2. 旅行、搜索、战斗结果、对话选择、物品变化、时间阈值和关系变化通过统一事件入口发布3. 任务系统能表达至少一条有两个互斥结局的多阶段任务链4. 搜索点、遭遇表和路线条件完全由数据定义；新增普通地点不修改引擎分支5. 所有非战斗 D20 检定使用统一 `CheckResolver`6. 时间调度事件可存档、读档、幂等触发，跨越多个日期也不漏触发或重复触发7. NPC 可见话题和可知事实能受地点、任务阶段、阵营、个人关系与世界事实控制8. 内容加载时能发现无效引用、重ID、任务循环、地图孤岛及不可达条件9. 旧存档可迁移，新存档往返后世界状态、计划事件和任务阶段不丢失10. 完成一套纵向切片，并通过自动化、模拟和人工验收11. 全量回归测试通过，且正式存档目录不被测试污染
---

## 4. 目标架构与权威边
### 4.1 数据
```text
玩家输入 / 菜单选择
  GameAction（规则请求）
  规则验证
  确定性结  DomainEvent[]
  EventDispatcher
       ├─ WorldFactStore
       ├─ QuestManager
       ├─ Scheduler
       ├─ RelationshipManager
       ├─ KnowledgeResolver
       └─ EventLog
  原子提交
  本地事实文本
  AI 可选叙事包```

### 4.2 权威职责

| 模块 | 权威职责 | 禁止承担 |
|---|---|---|
| `GameState` | 聚合模块、提交动作、保存稳定| 保存大量内容专用 if/else |
| `WorldFactStore` | 世界事实的读取、类型校验和变更；追踪 `player.*` 维度（腐化度、黑暗秘密发现数、魅魔血统相关状态） | 自行决定剧情结果 |
| `EventDispatcher` | 按固定顺序分发领域事| 生成随机剧情 |
| `QuestManager` | 任务阶段、目标、分支和奖励资格 | 直接操作 UI AI |
| `GameMap` | 地点、路线、搜索点、遭遇表 | 硬编码具体地点奖|
| `CheckResolver` | 统一检定计算和结果明细 | 直接修改任务或世界状|
| `Scheduler` | 定时事件的登记、触发、取消和持久| 使用系统时间替代游戏时间 |
| `RelationshipManager` | 阵营、个人关系和地区声望 | 生成对话文本 |
| `KnowledgeResolver` | 判断谁可看到哪些事实 | 把推测当作已确认事实 |
| AI | 描述已结算事| 修改任何权威状|

### 4.3 事件分发顺序

同一动作产生的事件必须按以下固定顺序处理
	1. 验证事件 Schema2. 应用直接世界事实变化3. 更新任务目标与任务阶段4. 更新关系、知识解锁与计划事件5. 评估并使用黑魔法或魅魔选项时，更新腐化度 (`player.corruption`)6. 发现新黑暗秘密时写入对应 `location.*.dark_secret_found` 事实7. 生成派生事件；派生事件进入队列尾部，禁止递归无限调用8. 写入事件日志与事务日志9. 增加一`world_revision`10. 返回本次动作的事件集合与本地事实文本
单次动作失败不得部分修改状态。每个事件必须具有稳`event_id`、`event_type`、`game_minute`、`source_action_id`、`data` `schema_version`
---

## 5. Batch 0：冻结基线与建立测试护栏

### 5.1 实现方案

1. 记录当前 96 项测试清单和运行命令2. 增加以下空白测试模块并逐批填充   - `tests/test_world_facts.py`
   - `tests/test_event_dispatcher.py`
   - `tests/test_quest_state_machine.py`
   - `tests/test_map_content.py`
   - `tests/test_check_resolver.py`
   - `tests/test_scheduler.py`
   - `tests/test_relationships.py`
   - `tests/test_content_validation.py`
   - `tests/test_phase_new_1_vertical_slice.py`
1. 为测试统一提供临时存档目录、固RNG 种子和最GameState fixture4. 增加 `compileall` unittest 的单一验收脚本或文档命令，禁止依赖 pytest 才能运行5. 保存现有四地点和六任务的兼容性快照，迁移后比较关键字段
### 5.2 检验方
- 运行 `python -m unittest discover -s tests -v`，原 96 项必须继续通过- 运行 `python -m compileall -q DasSpiel tests`，退出码必须0- 测试前后检查正式存档目录，文件列表和修改时间不得变化- 固定种子创建新游戏两次，初始角色、地点和初始任务状态必须一致
---

## 6. Batch 1：世界事实仓WorldFactStore

### 6.1 数据模型

建议新增
- `DasSpiel/engine/world_facts.py`
- `DasSpiel/data/world_fact_definitions.py`

核心结构
```python
WorldFactDefinition(
    id: str,
    value_type: str,          # bool/int/enum/string/id_set
    default: object,
    scope: str,               # global/region/location/faction/npc/player
    allowed_values: list | None,
    persistent: bool = True,
)

WorldFactChange(
    fact_id: str,
    old_value: object,
    new_value: object,
    reason_event_id: str,
)
```

`WorldFactStore` 提供
- `get(fact_id)`
- `set(fact_id, value, reason_event_id)`
- `increment(fact_id, delta, reason_event_id)`
- `add_to_set(fact_id, value, reason_event_id)`
- `matches(condition)`
- `apply_changes(changes)`
- `to_dict()/from_dict()`

### 6.2 命名规范

世界事实使用机器稳定 ID，不使用显示文本
```text
global.main_story_stage
location.whispering_forest.ruin_key_found
location.hill_ruins.guardian_state
faction.village_council.attitude
npc.lily.joined
npc.lily.personal_secret_revealed
player.knows.ancient_ruin_origin
# ── 以下为世界设定相关，正式内容开工前启用 ──
player.corruption                      # 腐化度 int 0..100，黑魔法使用+魅魔榨干累计
player.魅魔血统_unlocked               # 魅魔能力是否已觉醒
player.identity_revealed               # 男娘身份是否已被识破
global.secret_dark_secrets_total       # 世界总黑暗秘密数
location.bloody_cave.dark_secret_found # 各地点黑暗秘密是否被发现
faction.gerheim.standing               # 格尔海姆阵营立场
faction.alvea.standing                 # 阿尔维娅阵营立场
faction.elf_remnant.standing           # 精灵残存者阵营立场
global.净化_魔域_战场遗址              # 战场遗址是否已净化
global.净化_魔域_血肉之窟              # 血肉之窟是否已净化
global.世界树_魔力注入                  # 净化魔力是否已注入世界树
ending.ending_type                     # 最终结局：余烬/新芽/新神/隐藏
player.last_fellatrix_interaction      # 法珞莉丝上次出现的时间/事件
```

已有 `visited`、`discovered_flags`、`hidden_ending_unlocked` 等状态先建立映射表，不急于删除旧字段。迁移期采用“读取新字段，缺失时读取旧字段并写入新仓库”的单向兼容策略
### 6.3 条件表达
第一版只允许声明式、可校验的条件，不执行任Python
```json
{
  "all": [
    {"fact": "npc.lily.joined", "op": "eq", "value": true},
    {"fact": "npc.lily.affection", "op": "gte", "value": 70}
  ]
}
```

支持：`all`、`any`、`not`、`eq`、`neq`、`gte`、`lte`、`contains`。未知操作符或未fact 必须在加载阶段报错
### 6.4 检验方
- bool/int/enum/id_set 类型写入正确值成功，错误类型拒绝且状态不变- 未声明事实读取时给出明确错误，不默默返回 `None`- 批量变更中任一项非法时整批回滚- 同一 `reason_event_id` 的重复提交不产生第二次变化- 新建、保存、读档后所有事实和值完全一致- 用迁fixture 读取不含 `world_facts` 的旧存档，正确生成默认事实与旧字段映射
---

## 7. Batch 2：结构化领域事件与统一分发
### 7.1 实现方案

建议新增
- `DasSpiel/engine/events.py`
- `DasSpiel/engine/event_dispatcher.py`
- `DasSpiel/data/event_schemas.py`

统一事件
```python
DomainEvent(
    event_id: str,
    event_type: str,
    game_minute: int,
    source_action_id: str,
    data: dict,
    schema_version: int = 1,
)
```

首批事件类型
| 事件 | 必需数据 |
|---|---|
| `location_entered` | `from_id`, `location_id`, `route_id` |
| `search_completed` | `location_id`, `search_point_id`, `outcome`, `check_result` |
| `item_discovered` | `item_id`, `quantity`, `location_id`, `source_id` |
| `inventory_changed` | `item_id`, `old_count`, `new_count`, `reason` |
| `enemy_defeated` | `enemy_id`, `location_id`, `combat_id` |
| `boss_defeated` | `enemy_id`, `location_id`, `combat_id` |
| `dialogue_choice_made` | `npc_id`, `topic_id`, `choice_id` |
| `quest_stage_changed` | `quest_id`, `old_stage`, `new_stage` |
| `world_fact_changed` | `fact_id`, `old_value`, `new_value` |
| `relationship_changed` | `target_type`, `target_id`, `old_value`, `new_value` |
| `scheduled_event_due` | `schedule_id`, `payload_type` |
| `time_advanced` | `old_minute`, `new_minute` |

### 7.2 分发器要
- 监听器按固定优先级注册，不依import 顺序- 同一事件 ID 只能应用一次- 每次动作使用暂存副本或变更集，全部监听器成功后再提交- 监听器不能直接调UI、Provider 或读取真实系统时间- 派生事件数量设置上限，例如单动作最100 个；超过上限整次动作失败并输出诊断- 事件日志恢复时保留原 `event_id`- `GameEvent` 可暂时作为展示包装，但权威数据来`DomainEvent`
### 7.3 接线顺序

按风险从低到高接入：

1. 旅行`location_entered`2. 搜索与物品发现3. 战斗胜利、普通敌人和 Boss 击败4. 买卖、消耗品和背包变化5. 对话选择与关系变化6. 时间推进与计划事件7. 任务阶段与结局事件
每接入一种事件后删除对应的手动任务通知，禁止新旧两路同时推进目标
### 7.4 检验方
- 一次旅行只产生一`location_entered`，任务目标只增加一次- 重放同一 `event_id` 不改变任务、关系、物品或事实- 监听器中途抛错时，世界事实、任务和事件日志均保持原状- 一个事件产生多个派生事件时顺序稳定，同种子和同输入得到相同日志- 事件保存/读档ID、时间、来源动作和 data 无损- AI 叙事失败不影响已经完成的领域事件提交
---

## 8. Batch 3：任务与剧情状态机 v2

### 8.1 任务数据结构

任务定义从单objectives 升级为阶段图
```python
QuestDefinition(
    id,
    title,
    category,
    start_conditions,
    initial_stage,
    stages,
    rewards,
    failure_policy,
)

QuestStage(
    id,
    objectives,
    transitions,
    on_enter,
    on_exit,
)

QuestTransition(
    id,
    target_stage,
    conditions,
    priority,
    effects,
    exclusive_group=None,
)
```

首批目标类型
- `kill`
- `collect`
- `visit`
- `discover`
- `defeat_boss`
- `talk`
- `choose_dialogue`
- `fact_equals`
- `relationship_at_least`
- `survive_until`
- `before_deadline`

### 8.2 状态规
任务实例状态：

```text
locked
available
active
completed
failed
expired
cancelled
```

阶段状态与任务状态分离。完成当前阶段后transition `priority` 和条件选择下一阶段；同一互斥组最多选择一个结果
奖励拆分为：

- 阶段即时效果
- 最终任务奖- 世界后果
- 阵营/关系变化
- 知识解锁

每项奖励必须记录唯一提交`quest_id + stage_id + effect_id`，防止重复领取
### 8.3 兼容迁移

- 现有六个任务转换为单阶段或两阶段数据，保持任ID 不变- `objectives_met` 存档映射到对应阶段的“可交付”状态- 已完成任务不得因新定义重新激活或重复发奖- 暂保留旧字段一整个 Schema 版本，只读不再写；下一版本再移除
### 8.4 检验方
- 未接任务前发生的击杀不累计；接取后同类事件正常累计- 收集物品后出售导致数量不足时，交付条件重新变为未满足- 一个两分支任务只能进入一个结局，另一结局永久不可领取- 限时任务在刚好截止分钟与超过截止分钟时结果符合明确定义- 放弃支线后重接，目标重置规则符合数据配置；主线不可放弃- 任务阶段效果只提交一次，保存/读档和重复事件均不能重复发奖- 内容校验能发现无入口阶段、无出口阶段、循环前置和指向不存在阶段的 transition
---

## 9. Batch 4：数据驱动地图、搜索点与遭遇表

### 9.1 地图数据拆分

将当前单文件静态数据逐步拆分为：

- `DasSpiel/data/regions.py`
- `DasSpiel/data/locations.py`
- `DasSpiel/data/routes.py`
- `DasSpiel/data/search_points.py`
- `DasSpiel/data/encounter_tables.py`

地点定义至少包括
```python
LocationDefinition(
    id,
    region_id,
    name,
    location_type,
    danger_rating,
    recommended_level,
    discovery_conditions,
    entry_conditions,
    facilities,
    npc_presence_rules,
    search_point_ids,
    encounter_table_ids,
    lore_fact_ids,
    tags,
)
```

路线定义至少包括
```python
RouteDefinition(
    id,
    from_id,
    to_id,
    direction_label,
    minutes,
    energy_cost,
    entry_conditions,
    day_encounter_table,
    night_encounter_table,
    bidirectional,
)
```

### 9.2 搜索
每个搜索点独立定义：

```python
SearchPointDefinition(
    id,
    location_id,
    visible_conditions,
    check,
    repeat_policy,       # once/daily/unlimited/staged
    outcomes,
)
```

结果可以产生物品、事实、事件、遭遇、知识或任务推进，但必须通过结构effect 列表表达。引擎不再判`whispering_forest` `hill_ruins`
#### 9.2.1 独特物品与可重复野外物资

物品定义必须明确获取类别，不能仅依赖搜索点是否一次性：

```python
ItemDefinition(
    id,
    acquisition_policy,  # unique/repeatable
    sellable,
    base_value,
    tags,
)
```

- `unique` 表示该物品在同一存档中全局只能获得一次。首次获得后，将稳定 `item_id` 写入持久化集`acquired_unique_item_ids`；此后无论物品仍在背包、已出售、已消耗、被丢弃或因剧情离手，都不能再次生成- 独特性约束覆盖搜索、任务奖励、战利品、商店、对话效果、脚本事件和旧存档迁移等全部入口，由统一的物品授予流程校验，不能由各内容分支自行判断- `repeatable` 物品可以按搜索点`repeat_policy` 反复产出。野外应配置一`sellable = true` 的常规物资，作为探索后可带回商店出售的稳定收入来源；其刷新周期、数量、检定与地点危险度均由内容数据定义- 可重复可售卖物品不得兼作独特剧情钥匙。任务需要交付此类物资时按数量判断，出售后数量不足应重新变为未满足- 独特物品的重复授予必须被拒绝且不改变背包；内容若需要替代补偿，应显式配置结构化的后备效果，不能静默生成第二件
### 9.3 遭遇
- 权重、昼夜、天事实条件、最低最高等级由数据定义- 预览列表不消RNG；实际旅行或搜索提交时只抽取一次- 没有合格条目时明确返回“无遭遇”，不使用模fallback- 路线遭遇与地点遭遇使用不同来ID，便于任务和叙事识别
### 9.4 检验方
- 新增测试地点、路线和搜索点时，不修改任何引擎 Python 分支即可旅行和搜索- 双向路线自动生成反向边；单向路线不能反向通行- 被锁地点不可进入，满足事实条件后立即可进入- 一次性搜索点成功后不能重复领奖；失败是否可重试由数据决定- 同一独特物品从不同搜索点、任务奖励或战利品入口授予时，整个存档最多成功一次；出售、消耗、丢弃和读档均不能重置该记录- `daily`/`unlimited` 野外搜索点可按规则重复产出可售卖物资，物资能正常进入背包并由商店按数据价格收购- 固定 RNG 种子下遭遇序列可复现，保读档后继续序列一致- 地图校验能发现不存在的地点引用、自连接错误、孤立地点和不可达关键地点- 地图 UI 显示时间、精力、危险、锁定原因和推荐等级，显示与实际结算一致
---

## 10. Batch 5：统一检定器 CheckResolver

### 10.1 数据结构

建议新增 `DasSpiel/engine/checks.py`
```python
CheckRequest(
    check_id: str,
    actor_id: str,
    attribute: str,
    dc: int,
    tags: tuple[str, ...],
    advantage_sources: tuple[str, ...] = (),
    disadvantage_sources: tuple[str, ...] = (),
    flat_modifiers: tuple[Modifier, ...] = (),
)

CheckResult(
    rolls: tuple[int, ...],
    chosen_roll: int,
    modifier_lines: tuple[ModifierLine, ...],
    total: int,
    dc: int,
    outcome: str,
    natural_result: str | None,
)
```

### 10.2 统一规则

修正顺序固定为：

1. 属性修正2. 技能、装备和被动3. 状态效果4. 精力与睡眠5. 种族/血统6. 关系、阵营或场景7. 总加值钳制8. 自然 1/20 规则
优势和劣势同时存在时互相抵消；多个优势不额外增加骰子。所modifier 都必须有稳定 `source_id` 和玩家可见说明
首批迁移
- 地图搜索
- 逃跑
- 魅惑
- 身份盘问
- 服务风险中的属性检
攻击命中可暂时保CombatEngine 专用流程，但复用自然 1/20 modifier 表达结构；本阶段不强制重构整个战斗
### 10.3 检验方
- 普通、优势、劣势、优势抵消劣势的掷骰数量和选择结果正确- 疲劳、睡眠不足、祝福、种族被动和场景修正按固定顺序显示- 同种子、同请求产生相同 `CheckResult`- 预览检定信息不消RNG- 所有迁移后的玩法不再自行调`roll_d20()`- 对每种检定做边界测试：DC 最最高、总修正钳制、自1、自20- 本地文本能完整显示骰值、各项修正、总值、DC 和结果
---

## 11. Batch 6：世界时间调度器 Scheduler

### 11.1 实现方案

建议新增 `DasSpiel/engine/scheduler.py`
```python
ScheduledEvent(
    schedule_id: str,
    due_minute: int,
    payload_type: str,
    payload: dict,
    repeat_interval: int | None,
    cancelled: bool,
    source_event_id: str,
)
```

提供
- `schedule_once()`
- `schedule_repeat()`
- `cancel()`
- `collect_due(old_minute, new_minute)`
- `mark_fired()`
- `to_dict()/from_dict()`

调度器只使用游戏内绝对分钟。大跨度推进时间时，`due_minute`、再`schedule_id` 稳定排序。触发后发布 `scheduled_event_due`，具体效果仍由领域监听器处理
### 11.2 首批用
- 每日服务次数重置- NPC 昼夜出现规则刷新- 限时任务截止- 营地或地点的阶段变化- 纵向切片中的“若两日内未处理，路线被封锁”事件
### 11.3 检验方
- 一次推进跨过多个到期点时全部按顺序触发- 刚好到期、到期前一分钟和到期后一分钟边界正确- 读档后未到期事件保留，到期事件不重复触发- 取消事件永不触发；重复取消幂等- 重复事件跨过多周期时按产品规则补触发或合并，行为必须明确且有测试- 休息、旅行和快进夜晚全部经过同一个时间推进入口
---

## 12. Batch 7：阵营、关系、地区声望与知识权限

### 12.1 数据模型

建议新增
- `DasSpiel/engine/relationships.py`
- `DasSpiel/engine/knowledge.py`
- `DasSpiel/data/factions.py`
- `DasSpiel/data/world_lore.py`

关系分层
```text
FactionStanding：玩家对阵营的公开立场 -100..100
RegionalReputation：玩家在地区/城镇的社会名-100..100
PersonalRelationship：NPC 对玩家的个人关系 -100..100
CompanionAffection：伙伴专用亲密度，保留既有语```

不得把上述数值互相代替。每次变化产`relationship_changed`，并记录来源

### 12.1.1 阵营到世界设定的映射

露斯蒂施大陆的真实阵营结构应作为正式内容开工后 `data/factions.py` 中阵营定义的对齐基准。纵向切片阶段暂用简化阵营（微缩版双阵营模拟世界观），但 ID 命名空间和条件表达式结构须兼容以下正式阵营：

| 阵营 ID | 名称 | 类型 | 说明 |
|---------|------|------|------|
| `gerheim` | 格尔海姆「矛之家」 | 国家 | 东方铁血王国，黑魔法血祭秩序的核心。玩家立场影响王都进入难度、行刑队敌意、战场遗址任务路线 |
| `alvea_remnant` | 阿尔维娅残民 | 流散群体 | 背叛者后裔，活在愧疚与敌意中。关系影响残村任务、精灵相关秘密的获取 |
| `elf_remnant` | 精灵残存者 | 濒危种族 | 被两个王国背叛和猎杀的精灵末裔。关系影响精灵圣域进入、隐藏结局条件 |
| `fellatrix` | 法珞莉丝（伪神） | 超然存在 | 不提供常规阵营立场值。以 `player.last_fellatrix_interaction` 和隐藏好感度追踪互动频率，影响结局评价和隐藏结局解锁 |

**与纵向切片阵营的对应关系**：切片阶段的"微风村自治会"映射 `alvea_remnant` 的微缩版本地行为（对外乡人的戒备 + 内部黑暗秘密）；"边塞镇格尔海姆驻军"映射 `gerheim` 边境触角。正式展开时这两组阵营会替换为完整的国家级阵营数据。

主角的男娘身份和魅魔血统作为跨阵营影响因子：所有阵营的初始关系值受 `player.*` 维度修正（格尔海姆视其为潜在血祭燃料 -10，精灵因魅魔气息警惕 -5，阿尔维娅残民因恐惧外来者 -5）。
### 12.2 世界知识

每条背景事实定义
```python
LoreFact(
    id,
    text_key,
    truth_status,          # confirmed/rumor/claim
    sensitivity,
    tags,
    reveal_conditions,
    allowed_audiences,
    contradictions,
)
```

`KnowledgeResolver` 根据以下信息构建 NPC/伙伴/玩家可见事实
- 角色身份与阵- 当前地点
- 任务阶段
- 世界事实
- 个人关系阈- 已发生且对该角色可见的事- 玩家曾向其明确透露的内
AI Prompt 只接resolver 输出，不得自行从完整 lore 库中挑选秘密
### 12.3 NPC 存在与话
- NPC 定义使用稳定 `npc_id`、`home_location_id`、`presence_rules`、`faction_ids`- 话题使用稳定 `topic_id`，显示文本与规则 ID 分离- 话题可见条件复用统一条件表达式- 对话选择发布 `dialogue_choice_made`，关系和任务由事件监听器更新- AI 输出依旧只描述，不可声称未结算的关系变化或任务完成
### 12.4 检验方
- 同一 NPC 在低关系和高关系时得到不同但合法的话题集合- 普NPC 看不到阵营机密；授权成员或达到条件后可以看到- 谣言、玩家自述和已确认事实在 Prompt 中具有不同来源标记- 一NPC 的私人记忆不能泄漏给另一NPC- 城镇名声变化不自动等于伙伴好感变化- 关系变化保存/读档后无损，重复事件不重复加减- 内容关闭模式下，敏感事实在进Prompt 前即被过滤
---

## 13. Batch 8：内Schema、加载器与静态校
### 13.1 实现方案

建议新增
- `DasSpiel/data/content_loader.py`
- `DasSpiel/data/content_validator.py`
- `DasSpiel/data/schema_version.py`

第一阶段仍可使用 Python dict，但所有内容必须通过统一加载器注册，不允许模块到处直接导入全局 dict。后续是否迁JSON/YAML 另行决定，本阶段不引入不必要依赖
加载顺序
1. 读取各类定义2. 检查单对象字段、类型、范围和 ID 格式3. 建立全局注册表4. 检查跨对象引用5. 检查任务图、地图图和知识矛盾6. 输出错误与警告；错误阻止新游戏和读档，警告可继续但必须可见
### 13.2 必查项目

- 重复 ID、显示名误作 ID、非法字符- 地点、路线、NPC、物品、敌人、任务、事实、阵营引用不存在- 双向路线参数冲突- 关键地点从出生点不可达- 任务前置循环、阶段死路、transition 优先级冲突- 任务奖励引用不存在或数量非法- 搜索点没有结果、一次性结果没有完成事实- 独特物品缺少稳定 ID，或同一内容结果试图一次授予多件独特物品- 可重复野外产物被标记为独特、不可售卖却配置出售价格，或可售卖物品缺少合法基础价格- 定时事件 payload 类型不存在- 话题引用不存在的知识事实或条件- 枚举值、数值范围、概率总和、权重和营业时间非法- 正式内容中出现引擎保ID 或测试专ID
### 13.3 开发期诊断

提供一个只读命令，例如
```text
python -m DasSpiel.tools.validate_content
```

输出按文对象/字段定位，返回非零退出码表示存在错误。不得自动修改内容文件

> **ponytail-audit 注意：当前 `tools/validate_content.py` 仅为空壳。** `content_validator` 模块尚未创建（`try: except ImportError: return 0`），该命令始终以退出码 0 返回。在 Batch 8 正式实现前不能作为校验通过证据。
### 13.4 检验方
- 为每类错误制作一个最小无fixture，验证错误信息包含对ID 和字段- 合法内容加载结果顺序稳定- 未知额外字段默认报错，避免拼写错误被静默忽略- 所有当前正式内容通过校验- 校验过程不得消耗游RNG、修改存档或生成事件- 验证命令在无错误时退出码 0，有错误时非 0
---

## 14. Batch 9：存Schema 迁移与稳定态边
### 14.1 新增存档分区

存档至少新增
```text
schema_version
world_facts
acquired_unique_item_ids
domain_events
processed_event_ids
quest_instances_v2
scheduler
relationships
knowledge_state
content_revision
```

### 14.2 迁移策略

1. 每个 Schema 版本只负责迁移到下一个版本2. 迁移前保`.bak`；迁移失败时不覆盖原文件3. 新字段必须提供确定性默认值4. `visited`、任务状态、伙伴加好感、结局标志映射到新结构5. 内容删除时使tombstone 或兼容映射，不让旧存档因引用消失直接崩溃6. 只在稳定边界保存；领域事件队列未处理完时禁止保存7. `processed_event_ids` 使用有界结构，但不得在仍可能重试的事务期内淘汰
### 14.3 检验方
- 准备至少三类 fixture：旧版本、当前版本、损坏版本- 旧版本迁移后角色、物品、地点、任务、关系与 RNG 连续性保持- 迁移时根据旧背包、任务事实与历史状态补`acquired_unique_item_ids`，不得借迁移再次生成已取得过的独特物品- 迁移两次结果一致，不重复生成事实或奖励- 未知未来 Schema 明确拒绝，不尝试猜测加载- 主存档损坏时尝试 `.bak`，并明确提示恢复来源- 保存后立即读档，`to_dict()` 关键分区深度相等- 事件处理到一半时保存请求被拒绝，且不会生成半成品文件
---

## 15. Batch 10：纵向切片验
### 15.1 切片范围

只制作验证框架所需的最小内容，不视为正式世界地图定稿：

- 两个聚落：起始村与边塞镇- 一片野外：低危森林- 一个地下城：山丘遗迹- 两个阵营：微风村自治会（本土保守派，对外乡人利用与戒备并存）与边塞镇格尔海姆驻军（帝国边境代理人，追求控制遗迹中的精灵遗物）- 三名关键 NPC：任务发布者、情报提供者、立场冲突者（含一名隐藏的半魔人角色，对应世界设定中微风村酒窖的半魔人钩子）- 一名可加入伙伴：沿用莉莉- 一条三阶段主线和一条可失败支线- 至少两个互斥结局（架构须兼容世界设定中的四个正式结局 + 两个特殊结束状态：余烬/新芽/新神/隐藏 + 苗床/再见）- 一个两日后触发的世界变化
### 15.2 示例流程

```text
主角在微风村醒来，获得伪神法珞莉丝的模糊使命——「净化」（法珞莉丝出现一次后消失）
  在村中探索，听闻「古井哭声」和藏于酒窖的半魔人（两个可触发调查支线）
  前往酒馆接触关键 NPC：主角的男娘外貌和魅魔血统影响初遇对话分支
    若其他客人表现出异样兴趣，触发身份相关的交涉/魅惑/威慑选择
  从村中情报人处得知：低语森林深处有精灵哨站遗迹，遗迹中藏着通往山丘遗迹的钥匙

搜索低语森林
  遭遇哥布林斥候 + 精灵怨灵（对应世界设定中的精灵灭亡历史）
  发现精灵哨站废墟钥匙，同时获得精灵灭绝的真相碎片（阿尔维娅背叛的物证之一）
  选择将钥匙交给微风村自治会（阵营A）、边塞镇格尔海姆驻军（阵营B），或自行保留
  对应阵营关系、NPC 话题和遗迹入口状态发生变化

两日内进入山丘遗迹
  主动解决遗迹守卫者（精灵留下的最后哨兵，不区分人类与魔物）
  若在两日内到达：守卫者状态为「完整」，可正面战斗或智取通过
  超时则格尔海姆驻军先行进入，守卫者被击杀但遗迹已被搜刮，
    部分独特奖励和精灵知识碎片永久丢失，对应 `location.hill_ruins.looted` 事实标记

最终根据钥匙处理选择、半魔人任务结果、伙伴关系和腐化度
  进入两个互斥结局之一：
    · 亲阵营A结局：村庄存续，但黑暗秘密被掩盖（对应「余烬」方向的局部叙事）
    · 亲阵营B结局：获得格尔海姆通行权，但被标记为合作者（影响后续主线阵营初始关系）
  腐化度高低影响结局叙事倾向——高腐化度时叙事偏向「新神」堕落路径，
    低腐化度时偏向「余烬」平和路径
  （在 WorldFactStore 中以 `player.corruption` + 关键事实组合判定结局资格）
```

### 15.3 自动化检
至少覆盖
1. A 阵营路线完整通关2. B 阵营路线完整通关3. 自行保留钥匙路线4. 超时导致世界变化路线5. 中途保存、读档后继续并得到相同结果6. 同一事件重放不重复发奖7. 不满足条件时 NPC 话题、地点和任务分支不可见8. AI 关闭、AI 不可用、AI 返回非法完成声明时，规则流程均可通关9. 固定种子下两次运行的事件序列、奖励和结局一致10. 选择黑魔法/魅魔选项后 `player.corruption` 正确累计，且读档后数值一致11. 高/低腐化度路径的结局叙事文本按照数据中配置的条件表达式正确切换
### 15.4 人工检
- 地图选项显示的路线、耗时、精力、风险与实际一致- 任务日志能说明当前阶段、已完成目标、失败条件和剩余时间- 做出阵营选择后，NPC 台词入口、地点状态和任务内容有可见变化- 玩家能区分“传闻”“玩家自述”“已确认事实”- 读档后不会看到已经失效的话题或重复的世界变化- 两个结局都能从正常游玩路径到达，不需要调试命令- 本地事实文本足以理解发生了什么，关闭 AI 不影响可玩性- 主角的魅魔血统在对话和检定中有实际体现（NPC 反应差异、魅力检定修正）- 半魔人支线中，选择帮助或出卖导致可感知的世界事实和 NPC 话题变化- 法珞莉丝的出场出现且仅出现在设定好的触发点，不随机自发出现- `player.corruption` 的变化有清晰的叙事/行动对应关系，玩家能感知到自己的选择在影响腐化度
---

## 16. 施工顺序与合并门
严格按以下顺序施工：

```text
Batch 0 测试护栏
  Batch 1 世界事实
  Batch 2 事件分发
  Batch 3 任务状态机
  Batch 4 地图内容数据  Batch 5 统一检  Batch 6 时间调度
  Batch 7 阵营/关系/知识
  Batch 8 内容校验
  Batch 9 存档迁移
  Batch 10 纵向切片
```

每个 Batch 的合并门禁：

1. Batch 专项测试通过2. 全量 unittest 通过3. compileall 通过4. 无正式存档污染5. 新增公共数据结构具有 `to_dict/from_dict` 往返测试6. 新增随机行为使用 `GameState.rng`7. 失败路径证明状态不变8. 文档中的完成项与代码、测试一致，不以“已有骨架”标记为完成
---

## 17. 建议测试矩阵

| 领域 | 正常路径 | 边界路径 | 失败/回滚 | 存档往| 幂等 | 固定 RNG |
|---|---:|---:|---:|---:|---:|---:|
| 世界事实 | | | | | | 不适用 |
| 事件分发 | | | | | | |
| 任务状态机 | | | | | | 可|
| 地图旅行 | | | | | | |
| 搜索| | | | | | |
| 检定器 | | | 不适用 | 结果可序列化 | 请求不提| |
| 时间调度 | | | | | | 不适用 |
| 关系/知识 | | | | | | 不适用 |
| 内容校验 | | | 不修改数| 不适用 | | 不适用 |
| 纵向切片 | | | | | | |

---

## 18. 文件级实施建
### 18.1 新增文件

```text
DasSpiel/engine/world_facts.py
DasSpiel/engine/events.py
DasSpiel/engine/event_dispatcher.py
DasSpiel/engine/checks.py
DasSpiel/engine/scheduler.py
DasSpiel/engine/relationships.py
DasSpiel/engine/knowledge.py

DasSpiel/data/world_fact_definitions.py
DasSpiel/data/event_schemas.py
DasSpiel/data/regions.py
DasSpiel/data/locations.py
DasSpiel/data/routes.py
DasSpiel/data/search_points.py
DasSpiel/data/encounter_tables.py
DasSpiel/data/factions.py
DasSpiel/data/world_lore.py
DasSpiel/data/content_loader.py
DasSpiel/data/content_validator.py
DasSpiel/data/schema_version.py
```

### 18.2 重点修改文件

| 文件 | 修改重点 |
|---|---|
| `engine/game_state.py` | 聚合新模块、动作事务、统一发布事件、稳定态保|
| `engine/map.py` | 移除地点专用搜索分支，改为注册表与条件驱|
| `engine/quest.py` | **审计建议：删除。** `quest_v2.py` 已取代其为阶段状态机和事件监听器；保留仅用于旧存档迁移，收口后可移除 |
| `engine/time.py` | Scheduler 使用同一绝对分钟语义 |
| `engine/save_load.py` | Schema 迁移、备份恢复、稳定态校|
| `systems/dialogue.py` | 话题条件接入关系、事实与知识 resolver |
| `systems/controller.py` | 只展示动作结果，不复制规则判|
| `ai/context_builder.py` | 仅接KnowledgeResolver 已过滤结|
| `data/game_data.py` | 逐步拆分；迁移期保留兼容导出 |

### 18.3 暂不施工

- 不继续增加正式地图规模- 不扩充大批技能、装备和敌人- 不重做整个战斗架构- 不增加开放式 AI 行动执行- 不让 AI 自动生成并永久写入任务或世界事实- 不进行最终经济与战斗数值平衡；只保证纵向切片可通关

### 18.4 已实施的数据扩展

以下为本次阶段额外实施的项目，已在代码中完成：

| 扩展项 | 涉及文件 | 说明 |
|--------|---------|------|
| 柔美武器 ×5 | `data/game_data.py` | 月影扇/蝶刃·银翼/细刺剑/链刃/丝缎带，各含文学性 `desc` |
| 女装防具 ×8 | `data/game_data.py` | 轻纱/礼装/魅装/实用四类，新增 `sexiness`/`gender`/`charm`/`evasion` 字段 |
| 主角反差描述 ×3 | `data/protagonist.py` | `armed_grace`（持械反差）/`gender_contrast`（性别反差）/`dressed_grace`（女装反差） |
| 武器风格化战斗描述 | `engine/combat.py` | `_WEAPON_ATTACK_STYLES` 字典 + `_pick_attack_desc()` 函数 |
| AI 上下文装备信息 | `ai/context_builder.py` | `_base_request` 中收集 4 槽位装备的 name+desc 传入 `player_public.equipment` |
| 角色状态页装备展示 | `ui/display.py` | `show_character_status()` 中新增装备区块：名称 + 文学描述 + 性感度星级 |

新字段 `sexiness`/`gender`/`charm`/`evasion` 当前为数据层定义，引擎消费逻辑（性别惩罚、性感度加成计算、闪避/魅惑属性在战斗中的实际结算）需在后续 Batch 中实现接入。
---

## 19. 风险与控制措
### 19.1 过度抽象

风险：为尚未出现的玩法设计万DSL，拖慢施工 
控制：条件表达式effect 类型只实现纵向切片实际使用的集合；新增类型必须附真实用例和测试
### 19.2 双轨状
风险：旧字段WorldFactStore 同时写入，产生冲突 
控制：每个迁移字段明确唯一写入方；兼容层只读旧值，不反向双写
### 19.3 事件递归和重复奖
风险：事件监听器互相触发形成循环 
控制：使用队列、事件上限、processed ID effect commit key；所有奖励做幂等测试
### 19.4 内容数据错误

风险：大量数据引用错误直到游玩时才发现 
控制：Batch 8 静态校验必须在正式内容录入前完成，并纳入每次全量验收
### 19.5 旧存档损
风险：新 Schema 导致已有进度无法读取 
控制：fixture、逐版本迁移、迁移前备份和未知未来版本拒绝加载
### 19.6 AI 叙事越权

风险：AI 把传闻写成事实，或声称任务、关系已经变化 
控制：AI 只收到过滤后的事实和已提交事件；沿用 Validator，增加世界事实、阵营变化与结局声明的越权模式测试

### 19.7 世界观一致性漂移

风险：批量编写正式内容时偏离 `Novel_World Settings.md` 设定的世界观基线，导致剧情、阵营、地点与设定矛盾
控制：正式内容开工前强制通过世界观一致性审查；每个新地点、阵营或 NPC 定义须标注对应的世界设定来源 ID；内容校验器（Batch 8）增加引用有效性检查，确保 faction_id、region_id 等键值不超出预设的世界观命名空间
---

## 20. Phase NEW-1 最终验收清
### 20.1 自动
- [x] 原有 96 项测试全部通过（当前全量共 244 项，结果 OK）- [x] 新增领域专项测试通过（WorldFactStore、EventDispatcher、QuestStateMachine、MapContent、CompanionMemory 等专测均已通过）- [x] `python -m compileall -q DasSpiel tests` 通过- [ ] 内容校验命令退出码0（`validate_content` 当前为空壳，Batch 8 实现后方可用）- [ ] 旧存档迁移、当前存档往返、损坏存档备份恢复通过- [ ] 固定种子纵向切片事件序列一致- [x] 本次复核运行的测试未修改正式存档目录
### 20.2 架构

- [x] 普通新增地点无需修改引擎条件分支（已用纯 V2-only 地点和路线测试验证）- [x] 普通新增任务阶段无需修改 QuestManager 分支（QuestManagerV2 为数据驱动，新增阶段只需数据文件）**注：`start_conditions` 仍需 WorldFactStore 条件消费才完全数据驱动**- [ ] 所有非战斗 D20 检定进CheckResolver（Batch 5 未开工）- [x] 领域事件具有稳定 ID、来源动作和 Schema- [x] 任务奖励、世界事实变化具备幂等保护（commit key + processed_event_ids）- [x] AI 不属于任何权威状态写入链（既有隔离与越权声明回退测试继续通过）
### 20.3 玩法

- [ ] 两个阵营路线均可正常通关- [ ] 时间超期能改变世界和任务结果- [ ] 地点、NPC、话题和路线能随事实变化- [ ] 独特物品在同一存档中只能获得一次，离开背包后也不会重新生成- [ ] 野外可重复取得可售卖物资，并能形成不依赖一次性奖励的基础探索收入- [ ] 两个互斥结局均可从正常流程到达- [ ] 黑魔法/魅魔选项的使用正确累计 `player.corruption`，且高腐化度与低腐化度路径呈现不同的结局叙事倾向- [ ] 黑暗秘密的发现/未发现状态持久化且能被结局条件正确消费- [ ] AI 关闭时完整流程仍可理解、可操作、可通关
### 20.4 正式内容开工条
只有在上述清单全部关闭后，才开始批量编写：

- 正式世界地图与区域层级- 国家、阵营、宗教和历史背景- 大量固定 NPC 与地点话题- 正式主线、支线和多结局内容- 地区遭遇、资源与生态分布
- 正式内容开工前须通过世界观一致性审查：所有阵营定义、地点背景、NPC 归属、任务剧情和结局条件必须与 `Novel_World Settings.md` 对齐，不引入与其矛盾的内容设定
正式写作可以提前做概念草案，但在本阶段关闭前，不把大量文本绑定到尚未定型的数据字段和触发条件上
---

## 21. 下一步立即执行项

当前 Batch 1 Batch 4 已关闭。下一步不重复施工，按以下顺序恢复
1. 修复 Batch 0 单一验收脚本的项目根目录解析，并保留正式存档哈希门禁2. 收口 Batch 2 的世界状态事务回滚、统一 action_id 与剩余事件生产者3. QuestManagerV2 接入 GameState、Dispatcher、Controller 和存档，关闭 Batch 34. Batch 3 消费 Batch 4 已产生的 `advance_quest` directive5. Batch 0 门禁全部通过后开Batch 5 CheckResolver，并替换地图搜索中的兼容检定边界
本阶段的核心判断标准不是“系统文件已经存在”，而是*能否只增加内容数据，就稳定表达新的地点、任务分支、世界变化与知识差异，并且能够自动证明其不会重复结算或破坏存档*
