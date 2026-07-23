# DasSpiel 项目长期记忆

## 项目概览
DasSpiel 是一个 Python 文字 RPG 游戏，采用数据驱动架构。当前处于 Phase NEW-1（世界内容框架收口计划）阶段。

## Phase NEW-1 进度（截至 2026-07-20）
- **Batch 0** ✅ 测试护栏：9 个空白测试模块 + phase_new_1_fixtures.py + validate_content CLI + run_phase_new_1_acceptance.py
- **Batch 1** ✅ WorldFactStore：engine/world_facts.py + data/world_fact_definitions.py，已接入 GameState
- **Batch 2** ✅ DomainEvent + EventDispatcher：engine/events.py + event_dispatcher.py + data/event_schemas.py，已接入 GameState，12 类事件 + quest_bridge 监听器
- **Batch 3** ✅ 任务状态机 v2：data/quest_definitions.py + engine/quest_v2.py，阶段图 + 互斥组 + 幂等奖励
- **Batch 4-10** 待实施

## 关键架构决策
- WorldFactStore 是世界事实唯一权威，旧字段（boss_defeated/hidden_ending_unlocked/visited/companion）通过 apply_legacy_state 单向迁移
- EventDispatcher 按固定优先级分发，同 event_id 只应用一次，派生事件上限 100，失败回滚
- QuestManagerV2 与旧 QuestManager 并存；V2 优先，legacy QUESTS dict 自动转换为单阶段 V2 定义
- terminal stage 不自动完成，需 complete() 手动交付（满足 §8.4 collect 卖出回退要求）
- 测试用 phase_new_1_fixtures.py 的 _TempSavesDirTestCase 隔离存档目录

## 测试基线
- 原 96 项 + Batch 0 占位 + Batch 1(37) + Batch 2(22) + Batch 3(22) = 183 项全通过
- compileall 退出码 0
- 正式存档目录不被污染
