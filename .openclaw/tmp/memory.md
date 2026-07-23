# MEMORY.md — DasS 长期记忆

---

## 编码乱码（`�?`）问题根因分析（2026-07-21）

### 环境背景
- 本机 Windows 系统代码页：**936 (GBK/ANSI)**
- PowerShell 5.1 `$OutputEncoding`：**US-ASCII** (CodePage 20127)
- AutoClaw Gateway 为 Node.js 进程，内部使用 **UTF-8**
- `write` 工具实测输出为 **UTF-8 without BOM**（正常）

### `�?` 出现的三层根因

#### 第 1 层：边界编码错配（最底层原因）
Windows 原生工具链（console/cmd/Git/PowerShell 子进程的输出流）默认使用 **GBK**，而 AutoClaw Gateway（Node.js）和 Web UI 假设 **UTF-8**。当 GBK 编码的中文字节流传入期待 UTF-8 的组件时：

| 字节来源 | 解码方式 | 结果 |
|----------|----------|------|
| UTF-8 中文字节 | GBK 解码 | `涓枃娴嬭瘯`（乱码 CJK 字符） |
| GBK 中文字节 | UTF-8 解码 | `����`（每个非 ASCII 字节 → U+FFFD `�`） |
| GBK 中文字节 | ASCII 通道 | `??`（每个 > 0x7F 字节 → `?` U+003F） |

**核心机制**：GBK 的多字节序列（如 `D6 D0 CE C4` = "中文"）在 UTF-8 解码器看来是 **非法字节序列**，每个非法字节 → U+FFFD (`�`)。

#### 第 2 层：子进程管道编码（运行时乱码）
AutoClaw 的 `exec` 工具在 Windows 上实际调用 `powershell.exe`（或直接执行 .exe），子进程 stdout 输出受制于：
1. **PowerShell `$OutputEncoding` 为 ASCII**：管道输出中文时会发生丢失
2. **Node.js `child_process` 默认 encoding**：若指定为 `'utf8'` 而子进程输出 GBK → 直接产生 `�`
3. **命令行 chcp 936**：当在 PowerShell 中先切到 GBK 再执行命令，输出就是 GBK 字节流

#### 第 3 层：文件编码推测失配（持久化乱码）
UTF-8 without BOM 的文件在 Windows 上打开时，许多编辑器（包括旧版 Notepad、部分 Git 工具、VS Code 未正确配置时）**会按系统 ANSI 代码页（936 GBK）猜测编码**：
- UTF-8 的 3 字节中文字符 `E4 B8 AD` 被按 GBK 双字节序列解析 → 产生 `涓` 等乱码 CJK
- 用户保存时可能以 GBK 重新编码 → **双重编码破坏**，不可恢复

### 最终产物 `�?` 的三条生成路径

| 路径 | 场景 | 结果 |
|------|------|------|
| GBK输出 → Node.js UTF-8解码 | `exec` 工具捕获 Git/系统命令输出 | 中文变 `�` |
| UTF-8文件 → GBK编辑器打开 → 保存 | 在记事本/特定工具中编辑 .md/.py | 文件被破坏，再次 UTF-8 打开显示 `�?` |
| ASCII管道过滤 + UTF-8最终展示 | PowerShell `$OutputEncoding=ASCII` 管道过滤后 Node 重组 | 部分中文变 `?`，部分保留成 `�` 混合 |

### 避免方案
1. **文件创建**：始终用 UTF-8，`write` 工具已默认 UTF-8 without BOM → 不需要额外处理
2. **exec 命令**：避免触发 GBK 输出；如必须执行 GBK 输出命令，用 `[Console]::OutputEncoding = [Text.Encoding]::UTF8` 或 `chcp 65001` 切换
3. **读取外部文件**：显式指定编码 `Get-Content -Encoding UTF8`
4. **Git 配置**：`git config --global core.autocrlf false` + `i18n.commitEncoding utf-8` + `i18n.logOutputEncoding utf-8`
5. **编辑器**：VS Code 右下角确认编码为 UTF-8，不要用 Windows 记事本编辑代码文件
