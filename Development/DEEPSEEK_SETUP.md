# DeepSeek 在线 AI 实机测试

项目已接入 DeepSeek 的 `POST /chat/completions`。密钥只从进程环境或仓库外部文件读取，不写入存档、项目配置、提示词或日志。

## 1. 凭据读取顺序

程序按以下优先级读取，找到第一项后停止：

1. `DEEPSEEK_API_KEY` 环境变量。
2. `DEEPSEEK_API_KEY_FILE` 指向的外部文本文件。
3. 当前用户的 `Documents\DEEPSEEK_API_KEY.txt`。

本机已有的 `C:\Users\Administrator\Documents\DEEPSEEK_API_KEY.txt` 会被第三项自动发现，无需把密钥复制进项目。

发行版推荐让用户使用环境变量或自选外部文件：

```powershell
$env:DEEPSEEK_API_KEY="你的 DeepSeek API Key"
```

或者：

```powershell
$env:DEEPSEEK_API_KEY_FILE="D:\private\DEEPSEEK_API_KEY.txt"
```

可选配置：

```powershell
$env:DEEPSEEK_MODEL="deepseek-v4-flash"
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
```

密钥文件必须只包含 Key 本身，可以带末尾换行。不要把真实密钥或密钥文件提交到 GitHub。关闭 PowerShell 窗口后，临时环境变量会失效。

## 2. 从该窗口启动游戏

```powershell
python main.py
```

必须在启动游戏前准备好环境变量或外部文件；已经运行的游戏不会自动重建 Provider。

## 3. 游戏内验证

1. 输入 `/settings ai status`。
2. 应显示 `Provider：deepseek:deepseek-v4-flash` 和 `在线状态：可用`。
3. 输入 `/settings ai online`，阅读说明并确认 `y`。
4. 在主菜单输入 `T`，选择已经加入的莉莉。
5. 直接输入自然语言，连续聊两轮；不需要输入 `talk`。

真实 AI 成功时回答来自 DeepSeek。断网、超时、输出越权或 API 错误时会显示本地莉莉回退文本，游戏状态不会由聊天修改；可再次使用 `/settings ai status` 查看最近错误类型。

## 4. 未配置密钥时的预期行为

- `/settings ai status` 显示在线状态不可用。
- `/settings ai online` 拒绝开启并提示设置 `DEEPSEEK_API_KEY`。
- 搭档聊天仍能使用本地回退，不会使用 `FakeAIProvider` 冒充联网 AI。
