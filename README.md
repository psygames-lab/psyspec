# PsySpec

[顶层架构设计](ARCHITECTURE.md) 是 PsyGames Lab 的架构主版本。第 2 节说明仓库布局，第 3–5 节定义数据和通信草案，第 6–8 节说明迁移与验收。现有事件格式仍由 PsyGodot 的 `event_schema.md` 与验证器约束。

本仓库将维护跨引擎契约和兼容样例。当前尚未发布可执行的协议实现。文档中的相对链接按各仓库并列放置的本地工作目录解析。

在本地 `psygames-lab/psyspec/` 修改主版本后，可在此目录运行以下 PowerShell 命令刷新根目录完整阅读版。若根目录有单独修改，请先合并进主版本。

```powershell
$text = Get-Content -LiteralPath ./ARCHITECTURE.md -Raw -Encoding utf8
$text = $text.Replace('](../psygodot/', '](psygodot/').Replace('](../godotgames/', '](godotgames/')
[System.IO.File]::WriteAllText((Join-Path (Split-Path -Parent $PWD.Path) 'ARCHITECTURE.md'), $text)
```
