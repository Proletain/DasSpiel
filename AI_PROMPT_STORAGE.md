# DasSpiel AI Prompt 存储位置索引

> 用途：记录所有 AI Prompt 的 Markdown 存储位置，供后续 AI 助手编写、维护和接入主程序。  
> Prompt 根目录：`D:\DasSpiel\DasSpiel\ai\.prompts\`  
> 加载器：`D:\DasSpiel\DasSpiel\ai\prompts.py`

## 1. 存储规则

- 所有发送给 AI 的系统提示和用户提示模板都必须保存为独立 `.md` 文件。
- Python 文件只能负责白名单加载、组合、变量替换和安全过滤，不得硬编码正式 Prompt 正文。
- 文件统一使用 UTF-8 编码。
- 文件名采用 `用途_v版本.md`，当前版本统一为 `v1`。
- 系统/任务提示使用 `xxx_v1.md`。
- 对应的结构化用户模板使用 `xxx_user_v1.md`。
- 模板变量统一使用大写双花括号，例如 `{{PLAYER_NAME}}`。
- Prompt 文件不得包含 API 密钥、真实用户隐私、本机路径或完整存档。
- 新 Prompt 创建后必须加入 `prompts.py` 的 `PROMPT_FILES` 白名单。
- 新请求类型还必须加入 `prompts.py` 的 `REQUEST_PROMPTS` 映射。

## 2. 当前已存在的 Prompt

### 2.1 公共规则

| 用途 | 文件位置 | 状态 |
|---|---|---|
| 所有 AI 请求共用的规则边界 | `DasSpiel/ai/.prompts/system_v1.md` | 已存在 |

公共规则应包含：AI 不是规则引擎、不得修改数字、不得新增奖励/任务/地点/状态、不得输出思考过程。

### 2.2 场景叙事

| 用途 | 文件位置 | 状态 |
|---|---|---|
| 场景叙事任务规则 | `DasSpiel/ai/.prompts/scene_v1.md` | 已存在 |
| 场景叙事结构化输入模板 | `DasSpiel/ai/.prompts/scene_user_v1.md` | 已存在 |

适用事件：旅行、进入地点、搜索、休息、时间段变化。

### 2.3 战斗叙事

| 用途 | 文件位置 | 状态 |
|---|---|---|
| 战斗叙事任务规则 | `DasSpiel/ai/.prompts/combat_v1.md` | 已存在 |
| 战斗事件结构化输入模板 | `DasSpiel/ai/.prompts/combat_user_v1.md` | 已存在 |

适用事件：命中、未命中、伤害、暴击、状态、倒下和战斗结算。

### 2.4 NPC 对话

| 用途 | 文件位置 | 状态 |
|---|---|---|
| NPC 对话任务规则 | `DasSpiel/ai/.prompts/npc_dialogue_v1.md` | 已存在 |
| NPC 对话结构化输入模板 | `DasSpiel/ai/.prompts/npc_dialogue_user_v1.md` | 已存在 |

NPC 对话必须遵守 NPC 的位置、角色、知识标签、话题白名单和当前城镇名声知识边界。

### 2.5 莉莉/伙伴对话

| 用途 | 文件位置 | 状态 |
|---|---|---|
| 莉莉和伙伴叙事规则 | `DasSpiel/ai/.prompts/companion_v1.md` | 已存在 |
| 伙伴对话结构化输入模板 | `DasSpiel/ai/.prompts/companion_user_v1.md` | 已存在 |

AI 只能根据引擎提供的好感等级调整语气，不能修改好感或触发结局。

### 2.6 淡出叙事

| 用途 | 文件位置 | 状态 |
|---|---|---|
| 非露骨淡出叙事规则 | `DasSpiel/ai/.prompts/fade_to_black_v1.md` | 已存在 |
| 淡出事件结构化输入模板 | `DasSpiel/ai/.prompts/fade_to_black_user_v1.md` | 已存在 |

仅在 `content_mode=fade_to_black` 时使用。`off` 模式不得创建此类 AI 请求。

## 3. 主角相关 Prompt 预留位置

以下文件目前作为路径预留，后续由 AI 助手编写。创建前应先确认主角结构化数据字段。

### 3.1 主角通用叙事规则

| 用途 | 预留文件位置 | 状态 |
|---|---|---|
| 主角固定设定、公开/私密信息和叙事边界 | `DasSpiel/ai/.prompts/protagonist_v1.md` | 待创建 |

应包含的规则：

- 主角是男性灵魂转生。
- 外在呈现偏女性化，初见 NPC 通常会误认为女性。
- 声线为中性偏低。
- 固有血统为微量魅魔血统。
- AI 不得让普通 NPC 自动知道男性灵魂、身体真相或魅魔血统。
- 主角设定只影响描述和 NPC 认知，不直接修改属性或状态。

### 3.2 转生开场与法珞莉丝

| 用途 | 预留文件位置 | 状态 |
|---|---|---|
| 转生开场任务规则 | `DasSpiel/ai/.prompts/protagonist_intro_v1.md` | 待创建 |
| 转生开场结构化输入模板 | `DasSpiel/ai/.prompts/protagonist_intro_user_v1.md` | 待创建 |

适用内容：异世界灵魂转生、法珞莉丝登场、角色姓名/年龄/种族确认后的开场叙事。

法珞莉丝只能描述固定祝福和已经由引擎完成的角色创建结果，不能额外赠送物品、属性或技能。

### 3.3 NPC 对主角的认知与第一印象

| 用途 | 预留文件位置 | 状态 |
|---|---|---|
| NPC 第一印象与身份认知规则 | `DasSpiel/ai/.prompts/protagonist_perception_v1.md` | 待创建 |
| NPC 可知主角资料输入模板 | `DasSpiel/ai/.prompts/protagonist_perception_user_v1.md` | 待创建 |

建议变量：

```text
{{PLAYER_NAME}}
{{PUBLIC_APPEARANCE}}
{{VOICE_PROFILE}}
{{NPC_DEFAULT_PERCEPTION}}
{{NPC_KNOWN_PLAYER_FACTS}}
{{BLOODLINE_VISIBILITY_TIER}}
{{CONTENT_MODE}}
```

此 Prompt 必须由知识过滤器提供 `NPC_KNOWN_PLAYER_FACTS`，不得直接接收全部主角私密资料。

### 3.4 主角状态和血统表现

| 用途 | 预留文件位置 | 状态 |
|---|---|---|
| 主角受伤、疲劳、装备和魅魔血统表现规则 | `DasSpiel/ai/.prompts/protagonist_state_v1.md` | 待创建 |
| 主角状态结构化输入模板 | `DasSpiel/ai/.prompts/protagonist_state_user_v1.md` | 待创建 |

只能描述引擎提供的状态等级，不得自行判断伤势、觉醒增长、恢复量或永久身体变化。

建议变量：

```text
{{HP_STATE}}
{{ENERGY_STATE}}
{{EQUIPMENT_SUMMARY}}
{{STATUS_SUMMARY}}
{{SUCCUBUS_AWAKEN_TIER}}
{{VISIBLE_TRAITS}}
```

### 3.5 主角与莉莉的关系叙事

现阶段继续复用：

```text
DasSpiel/ai/.prompts/companion_v1.md
DasSpiel/ai/.prompts/companion_user_v1.md
```

如果后续需要主角专属关系事件，再预留：

```text
DasSpiel/ai/.prompts/protagonist_lily_event_v1.md
DasSpiel/ai/.prompts/protagonist_lily_event_user_v1.md
```

在固定好感事件尚未完成前，不创建自由好感判定 Prompt。

## 4. 主角固定数据不存放在 Prompt 中

主角的权威设定应从 `GameOC.md` 提取为结构化游戏数据，建议位置：

```text
D:\DasSpiel\DasSpiel\data\protagonist.py
```

建议数据层级：

```text
public_profile       # 普通 NPC 可观察的外貌和声线
private_identity     # 男性灵魂等私密事实
supernatural_secrets # 魅魔血统与觉醒相关秘密
fixed_traits         # male_girl、succubus_blood_minor
```

Prompt 只规定“如何描述经过过滤的数据”，不得成为主角属性、血统、年龄或状态的权威来源。主程序不应在运行时解析 `GameOC.md`。

## 5. Prompt 组合方式

主程序调用时按以下顺序组合：

```text
system_v1.md
+ 对应任务规则 xxx_v1.md
+ 经过变量替换的 xxx_user_v1.md
```

未来主角相关请求可以组合：

```text
system_v1.md
+ protagonist_v1.md
+ protagonist_perception_v1.md
+ protagonist_perception_user_v1.md
```

不得把多个无关任务 Prompt 全部拼入同一个请求。

## 6. 加载器登记位置

创建新文件后修改：

```text
D:\DasSpiel\DasSpiel\ai\prompts.py
```

在 `PROMPT_FILES` 中登记文件：

```python
"protagonist_v1": "protagonist_v1.md",
"protagonist_intro_v1": "protagonist_intro_v1.md",
"protagonist_intro_user_v1": "protagonist_intro_user_v1.md",
```

如果新增请求类型，还要在 `REQUEST_PROMPTS` 中登记任务规则和用户模板。不得根据请求参数拼接文件名。

## 7. 热重载

开发期间修改 Markdown 后可以调用：

```python
from DasSpiel.ai.prompts import reload
reload()
```

热重载只用于开发。正式叙事缓存仍必须包含 `prompt_version`，Prompt 版本变化后不能继续复用旧缓存。

## 8. 后续 AI 助手写入检查表

每次新增或修改 Prompt 时检查：

- [ ] 文件位于 `DasSpiel/ai/.prompts/`。
- [ ] 文件为 UTF-8 Markdown。
- [ ] 没有把规则结算权交给 AI。
- [ ] 没有 API 密钥、完整存档或本机信息。
- [ ] 所有变量使用 `{{UPPERCASE_NAME}}`。
- [ ] 文件已加入 `PROMPT_FILES` 白名单。
- [ ] 新请求类型已加入 `REQUEST_PROMPTS`。
- [ ] `off` 和 `fade_to_black` 内容策略明确。
- [ ] NPC 只能获得知识标签允许的主角信息。
- [ ] Prompt 加载和变量替换测试通过。
- [ ] `compileall` 和 AI Fake Provider 测试通过。
