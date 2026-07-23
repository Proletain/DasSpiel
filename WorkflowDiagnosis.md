# DasSpiel 工作流诊断报告

> 生成日期：2026-07-20  
> 诊断目标：分析"ChatGPT 指挥+验收 + Autoclaw 执行"工作流卡住的原因  
> 诊断方法：事实核查（读文件、跑测试、查环境）

## 二、根因分析

### 根因 1：验收→执行断层

ChatGPT 的验收报告是详尽的评估文档（14KB），但**不是可执行的任务清单**。它说"这里坏了"但没有说"请按步骤 1→2→3 修，修完后跑 X 验证"。Autoclaw 收到的是散文，不是指令。

### 根因 2：Scope 过大，无门禁执行

每个 Phase 计划包含 6~10 个 Batch，覆盖 10+ 子系统。文档中写了 Gate 条件（"先修复前一轮再推进"），但**实际执行从未遵守**——Phase 4 未通过 → Phase 5 仍然推进到淫乱度和 AI 事件流。

### 根因 3：无运行时自检能力

`python` 命令被 Store 别名截获，导致 autoclaw 无法直接运行测试和编译检查。每次改代码后无法验证，只能"盲写"。

### 根因 4：修复验证回路太长

```text
旧回路：写代码 → 等ChatGPT验收（小时级）→ 翻译为任务 → 再写代码
新回路：写测试(红灯) → 修代码 → 跑测试(绿灯)（秒级）→ 下一项
```

### 根因 5：没有测试安全网

在仅 8 个测试的基座上叠加新功能，任何改动都可能破坏已有代码而无人知晓。

### 根因 6：Phase 积累债务

从 Phase 2 到 Phase 5，没有一个 Phase 通过验收。每个新 Phase 都在"未完成"的基座上叠加，P0 问题逐轮累积。

---

## 三、Phase 逐轮状态

```text
Phase 2 ── 不通过 ──→ 遗留 P0 问题
                          ↓
Phase 3 ── 合并进 Phase 4 (从未独立验收)
              ↓
Phase 4 ── 不通过 ──→ 遗留 P0 + P1 问题
                          ↓
Phase 5 ── 不通过 ──→ 当前状态 (5 个 P0 + 7 个 P1)
                          ↓
                ┌─────────────────────┐
                │  停！先做 Recovery   │
                └─────────────────────┘
```

---

## 四、Recovery Sprint 修复清单


### Step 2~7 — 逐一修复 P0

```text
顺序：P0-5 → P0-2 → P0-3 → P0-4 → P0-1 → P0-6
理由：战败死循环是最高优先级阻断，任务链是主线闭环前提，库存和状态是基础正确性，升级和菜单是体验
```

每个 P0 的完成标准：

1. 对应测试文件**全部绿灯**
2. 已有 8 个回归测试**保持绿灯**
3. ChatGPT 确认该 P0 关闭

### Step 8 — 全量回归

```powershell
python -m unittest discover -s tests -v
# 预期：所有测试 OK
```

### Step 9 — ChatGPT 轻量验收

确认 P0 全部关闭，验收通过后，才允许规划 Phase 6（新功能）。

---

## 五、工作流改进建议

### 5.1 验收报告附加可执行清单

验收报告末尾增加：

```markdown
## 可执行修复清单

### RECOVER-01 修复战败死循环
- 文件：`DasSpiel/engine/combat.py`
- 改动：enemy_turn() 结束后检查 player.hp ≤ 0，设 combat_over=True
- 验证：`python -m unittest tests/test_combat_status.py -v`
- 验收：玩家 HP 归零后不出现下一回合
```

### 5.2 控制 Phase Scope

- 每个 Phase 控制在 **3~5 个工作单元**
- Gate 条件是 **CI 门禁**（前序测试全绿才允许开始下一项），不是文档里的散文条件
- Scope 指标：新文件 ≤5 个、改动文件 ≤8 个、Plan 文档 ≤300 行

### 5.3 测试先行（TDD）

```text
每轮工作单元：
  1. ChatGPT 给出一个失败的测试用例（红灯）
  2. Autoclaw 确认测试确实失败
  3. Autoclaw 修代码
  4. 测试变绿
  5. ChatGPT 确认通过
```

### 5.4 可执行的验收标准

验收标准不再是散文，而是：

```text
验收标准 = python -m unittest discover -s tests -v → OK
          + ChatGPT 人工确认清单 → 全部通过
```

---

## 六、当前环境信息

| 项目 | 值 |
|---|---|
| Python 版本 | 3.12.10 |
| Python 路径 | `C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe` |
| pip 版本 | 25.0.1 |
| 现有测试 | 8 个（全部通过） |
| 测试文件 | `tests/test_combat_status.py`、`tests/test_inventory.py` |
| 主入口 | `main.py` / `DasSpiel/__main__.py` |
| 核心包 | `DasSpiel/`（engine/、ai/、data/、systems/、ui/） |
| 存档版本 | Schema 3 |
| 游戏版本 | 0.3.0 |
| 验收状态 | Phase 5：不通过 |
