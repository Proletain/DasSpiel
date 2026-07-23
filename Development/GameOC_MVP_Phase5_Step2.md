# DasSpiel Phase 5 Recovery — Step 2 指挥文件

> 工作单元：`PH5-RECOVER-02`  
> 唯一目标：关闭 P0-5「玩家被击败后战斗不结束，陷入敌方行动循环」  
> 指挥者定位：给出具体细节、执行顺序、门禁与验收；执行者不得自行扩大范围  
> 前置依据：`WorkflowDiagnosis.md`、`GameOC_MVP_Phase5_Acceptance.md`  
> 当前阶段：Phase 5 Recovery，禁止规划或实现 Phase 6

## 1. 给执行者的直接命令

只处理玩家战败终止链路。先运行指定测试并记录基线，再检查所有可能令玩家 HP 归零的战斗路径。确保首次确认玩家死亡时立即结束战斗、生成一次结构化战败事件、只结算一次失败结果，并让控制器进入失败界面。完成后运行本文件列出的专项测试、全量测试和编译检查。

不要同时修改 AI、NPC 对话、交易、服务、存档迁移、数值平衡或界面风格。发现这些范围的问题只记录，不处理。

## 2. 本步范围

### 允许检查和修改

- `DasSpiel/engine/combat.py`
- `DasSpiel/engine/game_state.py`
- `DasSpiel/systems/controller.py`，仅当失败结果无法正确退出战斗菜单时
- `tests/test_combat_status.py`
- 如确有必要，可新增一个只测试战败事件往返的测试文件；优先继续使用 `test_combat_status.py`

### 禁止修改

- `DasSpiel/ai/` 下的任何文件
- NPC 对话和提示词
- 交易、库存、服务、任务和地图规则
- 装备、敌人数值、伤害公式和命中率
- Schema 版本和迁移逻辑
- Phase 6 或其他新功能
- 为了让测试通过而降低断言强度、删除测试或固定业务 RNG

若完成本步必须修改禁止范围，立即停工并报告阻塞原因，不得自行扩展 Scope。

## 3. 必须维持的规则边界

战败由确定性规则层判断，AI 只能在以后复述已经提交的结果。

```text
战斗伤害或回合末效果结算
  → 同步玩家 HP
  → 检查 player.alive / HP <= 0
  → 首次死亡：设置 combat_over
  → 生成一次 player_defeated 事件
  → 禁止 _next_turn 和后续参战者行动
  → finish_combat 生成一次失败结果
  → GameState 应用一次失败结算
  → Controller 进入战斗失败界面并离开战斗菜单
```

不得把“显示了被击败文案”当作战斗已经结束。完成标志必须是规则状态、事件、结果和 UI 路由同时闭环。

## 4. 分段执行指令

### Segment A — 基线与复现

执行：

```powershell
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m unittest tests.test_combat_status -v
```

如果该路径不可用，使用桌面运行时：

```powershell
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m unittest tests.test_combat_status -v
```

要求：

1. 记录运行的测试数量、通过数和失败数。
2. 确认 `test_player_defeated_ends_combat` 存在并实际执行。
3. 不得把“已有测试通过”直接等同于 P0 已关闭；继续完成 Segment B 的路径审计。
4. 若测试无法导入，先修测试运行入口，不得开始新功能。

Segment A 产出：一段基线结果，包含命令、测试数、结果和失败摘要。

### Segment B — 致死路径审计

逐项检查下列路径，并在交付报告中写明“已覆盖/不适用/仍阻塞”：

1. 敌方普通攻击令玩家 HP 归零。
2. 多敌人场景中，前一个敌人击败玩家。
3. 逃跑失败时敌人反击令玩家 HP 归零。
4. 回合末零精力惩罚令玩家 HP 归零。
5. 状态伤害、反伤或其他延迟伤害令玩家 HP 归零；若当前版本没有该玩家受伤路径，标记“不适用”，不得虚构实现。
6. 玩家已死亡时再次调用 `enemy_turn()` 或 `do_enemy_turn()`。
7. 战败后控制器是否仍显示下一回合或“等待敌人行动”。

重点核查：

- 死亡检查是在所有本回合伤害结算之后进行。
- 死亡后不调用 `_next_turn()`。
- `finish_combat()` 可被上层获取，但失败副作用只应用一次。
- 其他敌人不再消耗 RNG，也不再施加伤害或状态。
- 同一战斗不会重复生成战败事件。

Segment B 产出：路径审计表和需要修改的最小函数列表。

### Segment C — 先补测试

在修改业务实现前，确保以下断言由自动化测试覆盖。已有覆盖可保留，不重复制造同义测试。

必需测试：

```text
T1 普通攻击致死 → combat_over 为 True
T2 普通攻击致死 → combat_result.defeated 为 True
T3 致死后不进入下一回合
T4 多敌人战斗中，首个致死后其余敌人不行动
T5 只生成一个 player_defeated 事件
T6 只应用一次失败结算
T7 逃跑反击致死遵循同一终止规则
T8 零精力惩罚致死遵循同一终止规则
T9 非致死攻击不错误结束战斗
T10 战败结果交给控制器后退出 MENU_COMBAT
```

测试要求：

- 使用固定种子或可控伤害，不依赖概率碰巧致死。
- 不访问网络。
- 不读写真实玩家存档；如需测试检查点，使用临时目录。
- 对事件数量、事件类型、回合号、HP 和 `combat_over` 做明确断言。
- 测试必须能在修复前暴露缺陷，或在当前代码已部分修复时证明所有遗漏路径仍被覆盖。

### Segment D — 最小实现

实现必须满足：

1. 建立一个统一的玩家死亡终止点，避免每条路径各写一套不一致逻辑。可使用私有辅助函数，例如 `_check_player_defeated(...)`，但不要为了本步进行大规模战斗引擎重构。
2. 首次死亡时：
   - 将玩家 HP 保持在 0，不允许负数；
   - 设置 `combat_over = True`；
   - 记录击败者和发生回合；
   - 生成一次结构化 `player_defeated` 事件；
   - 设置当前动作事件的 `fatal = True`，如果现有显示逻辑依赖该字段。
3. 重复调用终止检查必须幂等，不得重复追加事件或重复失败结算。
4. 死亡确认后不得调用 `_next_turn()`。
5. `GameState.do_enemy_turn()` 必须能在该次调用中取得 `combat_result`，不能等到下一次循环。
6. 控制器拿到失败结果后立即调用失败处理并退出本次 `_combat_loop()`。
7. 失败惩罚仍由既有规则层处理，不在事件或 UI 中重复扣钱。

建议的结构化事件字段：

```python
{
    "event_type": "player_defeated",
    "actor": defeated_by,
    "target": player_name,
    "round": round_number,
    "player_hp": 0,
    "fatal": True,
}
```

若当前 `CombatEvent` 暂不支持 `round` 或额外数据，不要擅自扩充整个事件系统。至少保证稳定的 `event_type="player_defeated"`、击败者、目标、致死标志和单次追加；缺少的通用事件字段登记为后续债务。

### Segment E — 专项验证

执行：

```powershell
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m unittest tests.test_combat_status -v
```

专项门禁：

- 所有战败终止测试通过。
- 原有防御、零精力惩罚和 RNG 连续性测试保持通过。
- 输出中没有 `skipped`，除非 Segment B 明确证明该路径当前不存在并说明原因。

任何一项失败：停在 Step 2 修复，不得进入全量回归或下一工作单元。

### Segment F — 全量回归与编译

执行：

```powershell
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m unittest discover -s tests -v
& 'C:\Users\Administrator\AppData\Local\Programs\Python\Python312\python.exe' -m compileall -q DasSpiel
```

若系统 Python 不可用，使用 Segment A 中给出的桌面运行时路径执行同样命令。

全量门禁：

- 测试发现数量不得为 0。
- 所有测试为 `OK`。
- 编译命令退出码为 0。
- 不得出现新的未处理异常或导入错误。

## 5. 人工验收脚本

使用一个不会污染正式存档的测试角色，执行以下场景：

```text
1. 进入一场可控战斗。
2. 将玩家 HP 降至敌人下一击可击败的范围。
3. 让敌人将玩家 HP 降为 0。
4. 观察当前攻击只显示一次“被击败”。
5. 确认不出现下一回合。
6. 确认不再次出现“等待敌人行动”。
7. 确认进入“战斗失败”界面。
8. 确认失败惩罚和检查点恢复只执行一次。
9. 多敌人场景重复一次，确认其余敌人不再行动。
```

人工验收不得只提交截图。必须同时提供状态证据：战斗结束标志、事件数量和失败结果。

## 6. Step 2 完成定义

只有以下全部成立，指挥者才可宣布 Step 2 完成：

- [ ] 普通攻击致死立即结束战斗。
- [ ] 多敌人场景不会在玩家死亡后继续行动。
- [ ] 逃跑反击和回合末惩罚致死已覆盖。
- [ ] `player_defeated` 事件只生成一次。
- [ ] 失败结算只应用一次。
- [ ] Controller 不再进入下一回合。
- [ ] `tests.test_combat_status` 全绿。
- [ ] 全量测试全绿且测试数不为 0。
- [ ] `compileall` 通过。
- [ ] 人工验收脚本通过。
- [ ] 没有修改禁止范围。

任一项未满足，状态只能是 `IN PROGRESS` 或 `BLOCKED`，不得写“基本完成”“大致通过”或“已解决”。

## 7. 执行者交付格式

执行结束后只按以下格式汇报，避免散文式自评：

```markdown
# PH5-RECOVER-02 执行报告

## 状态
PASS / FAIL / BLOCKED

## 修改文件
- 文件：修改目的

## 路径审计
- 普通攻击致死：已覆盖/失败
- 多敌人致死：已覆盖/失败
- 逃跑反击致死：已覆盖/失败
- 零精力惩罚致死：已覆盖/失败
- 延迟伤害致死：已覆盖/不适用/失败

## 自动化证据
- 专项命令：
- 专项结果：运行 N 项，N 项通过
- 全量命令：
- 全量结果：运行 N 项，N 项通过
- 编译结果：退出码 0/非 0

## 人工验收
- 单敌人：PASS/FAIL
- 多敌人：PASS/FAIL
- 重复事件检查：PASS/FAIL
- 重复结算检查：PASS/FAIL

## 未解决问题
- 无 / 精确描述
```

## 8. 指挥门禁

执行者提交报告后，指挥者只做以下判断：

```text
证据完整且全部通过
  → 关闭 P0-5
  → 允许进入 Phase 5 Recovery Step 3

测试失败、测试数为 0、人工流程失败或超 Scope
  → 驳回交付
  → 继续停留在 Step 2
```

在 Step 2 被正式关闭前，不得开始 `P0-2 AI 事件流`、`P0-3 Provider`、`P0-4 NPC 上下文` 或其他后续工作。
