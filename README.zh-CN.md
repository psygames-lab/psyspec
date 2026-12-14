<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/psygames-lab/.github/main/profile/assets/marks/dark/psyspec.png">
    <img align="absmiddle" src="https://raw.githubusercontent.com/psygames-lab/.github/main/profile/assets/marks/psyspec.png?v=2" width="56" height="56" alt="">
  </picture>
  PsySpec
</h1>

[English](README.md) · [官网](https://psygames-lab.github.io/) · [PsyGames Lab](https://github.com/psygames-lab/.github/blob/main/profile/README.zh-CN.md)

[架构与模块边界](https://github.com/psygames-lab/.github/blob/main/profile/README.zh-CN.md#系统架构) · [JSON Schema](contract.json) · [示例码表](examples/marker_config.json) · [独立审查记录](REVIEW.md)

文件格式 `0.2.0`，通信协议 `0.1`。PsySpec 提供契约和离线核对命令。两个 SDK 和设备服务在运行时各自独立，验证工具在会话结束后读取文件。

[Study Tools 设计指南](STUDY_TOOLS.md) 说明跨游戏交互原则、SDK 职责和共用事件定义。新增游戏可直接使用[接入与验收清单](STUDY_TOOLS.md#new-game-checklist)。指南中的通用控制器和可选界面仍处于设计阶段。

[状态与输入回放规范](REPLAY.md) 定义可选的状态记录、输入可视化和输入模拟。两套 SDK 使用[同一份样例](examples/replay/)核对时间、按键、手柄和模拟结果。旧会话可按已有数据回放，没有逐步指令时不能保证重新模拟。

## 第一次使用

1. **只采行为**　打开 [PsyGodot](https://github.com/psygames-lab/psygodot/blob/main/README.zh-CN.md) 的 Node 示例，或运行 [PsyWeb](https://github.com/psygames-lab/psyweb/blob/main/README.zh-CN.md) 的本地网页。Web 示例不需要 npm。纯行为任务直接跳至第 3 步保存数据，无需配对。
2. **增加设备**　按 [PsyBridge](https://github.com/psygames-lab/psybridge/blob/main/README.zh-CN.md) 启动服务。使用默认 mock，复制控制台配对码。在 Godot 校准场景按 F5 或在网页选择 mock，粘贴配对码。两个客户端按先后顺序使用同一服务。配对码仅在本次服务运行中有效。
3. **保存并核对**　Web 点击「End」，再点击「Save to folder」。Godot 点击「Open session folder」。找到 Bridge 控制台打印的同名目录，在本仓库执行以下命令，将两处路径改为实际会话目录。输出的 `codes` 应与任务一致。Godot 校准应为 241、五个 243、242。网页点击 Hit、Miss、Hit时应为 241、17、17、242。纯行为局没有 codes，省略 `--bridge`。

```powershell
python -m pip install -r requirements.txt
python check.py "SDK会话目录" --bridge "Bridge会话目录"
```

### 如何处理未通过的会话

| 操作或检查结果 | 下一步 |
|---|---|
| 找不到 `bridge.json` | `--bridge` 后指定控制台中 Active 打印的完整目录，末级是本局 ID。网页逐文件下载时，把同一局的四个文件放在一起，保留原文件名 |
| `Incomplete recording` | 查看清单的 `recording`。Web 有丢样时检查采样回调与控制台警告。Godot 有写入错误时检查存储目录和剩余空间 |
| `Incomplete session` 或 `Interrupted or pending` | 对照清单 `transport.reason` 和服务端 `bridge.json` 的 `reason`。例如 `obs_paused` 表示只录到了部分内容 |
| 两端标记数量、顺序或来源不同 | 先核对两个目录的会话 ID。保留原始文件，不要重放触发码。解决连接或设备问题后另开一局校准 |

## 在四个并列仓库上验证

从 `psyspec/` 运行以下命令。需要 Python 3.11+、Godot 4.6.2 及 Chrome。使用环境变量 `GODOT_PATH` 或 `--godot` 指向 Godot 可执行文件。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt playwright -e "../psybridge[devices]"
.\.venv\Scripts\python verify_clients.py --output output/first
```

验证程序在两个临时回环端口启动 Bridge 和本地网页，驱动真实 Godot 与 Chrome。两个客户端执行同一组分段、探测、命中和未命中事件，逐行核对非时间字段，并核对两侧的标记轨迹。预期每局 18 条事件，研究码依次为 `241,17,17,243,242`。输出路径使用新目录，省略时自动采用临时目录。可选 `--driver loop` 或 `--driver lsl`。LSL 模式会建立单独的接收端，逐局实收并比较五个码值。

只核对现有文件时安装 `requirements.txt`，用 `python check.py SDK_SESSION_DIR --bridge BRIDGE_SESSION_DIR`。两端文件已在同一目录，或只有行为数据时省略 `--bridge`。退出状态 0 表示通过软件一致性检查。不能据此声称物理同步精度。可附 `--rules examples/marker_config.json` 核对码表身份及已打标事件的规则、标签和数值。

## 契约速查

[设备通信时序](https://github.com/psygames-lab/psybridge/blob/main/README.zh-CN.md#服务架构)

`contract.json` 默认验证 WebSocket 消息。通过 `#/$defs/<name>` 引用其中的文件契约。

| 定义 | 文件或边界 |
|---|---|
| event、manifest | SDK 的 `<sid>_raw_events.jsonl` 与 `<sid>_session_manifest.json`。同一目录只放一局。事件时间为单调整数微秒，局内时间等于源时间减清单起点 |
| marker_config | 游戏给 SDK 的匹配规则。只调用显式打标接口时匹配。点号只遍历嵌套 JSON 对象的自有字段，不索引数组。布尔和数字不混用。声光会话保留 241、242、243 供开始、结束、检查 |
| message | `ws://127.0.0.1:18761/v1`，每条消息一个 JSON 对象，服务上限 16 KiB。两端分别写 `marker_requests.jsonl` 与 `markers.jsonl`，不记录握手凭据 |
| clock_pair | SDK 的 `clock_pairs.jsonl`。t0、t3 属于 SDK，t1、t2 属于 Bridge。每局首尾及中间每五秒采样，不直接相减不同时钟的数值 |
| bridge | 服务端 `bridge.json`。行为完整性、传输、录像与设备实收分别判断 |

先用 `hello` 配对，再用 `session.open` 指定设备和录制要求，收到 `session.ready` 才启用游戏。发送端与服务各限制 256 个未决或排队项。事件 ID 在一局内唯一，协议请求 ID 在连接内唯一。重复请求只返回已有状态，重复码对应不同事件。每个有效请求经历 `marker.request → marker.accepted → marker.result`，或直接收到 `marker.rejected`。本地排队失败记录为 `local.rejected`，不进入网络。拒绝、失败、未决、缺源、会话中断均使整局核对失败。没有自动重发。

结束时先停止输入和帧采样，依次结束 probe、episode 和 block，再记录结束锚点并发送 `session.close`。Bridge 按顺序结清、释放设备、归档录像后回复 `session.closed`。客户端收到终态后关闭连接。无 Bridge 的显式模拟行只代表 SDK 观测。LSL 和串口输出属于驱动层证据。
