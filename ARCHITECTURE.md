# PsyGames Lab 顶层架构设计

**架构 0.3 · 2026-12-14 · 适用于各模块维护者、游戏开发者与实验负责人**

PsyGames Lab 让不同引擎开发的游戏共用实验设备、数据格式和分析工具。第一条需要跑通的链路是：同一个实验分别用 Godot 和 Web 实现，两个版本都能独立记录行为，也能接入同一个本地服务。研究人员用同一套工具回看事件、核对同步质量、导出分析数据。

**当前实现**　PsySpec、PsyGodot、PsyWeb 与 PsyBridge 已完成首条本地采集链路。执行细节见 [契约与验证命令](README.md) 和 [JSON Schema](contract.json)。本轮仅维护单一 WebSocket 路径，不提供旧 UDP 或录制助手兼容层。第 1 节记录开发前的基线，第 6–8 节保留原拆分计划和后续研究要求。游戏适配、迁移、分析与回放均不在本次实现范围内。

| 阅读目的 | 位置 |
|---|---|
| 判断一项新功能放在哪个仓库 | §1 现状、§2 仓库布局、模块与依赖 |
| 接入新游戏、定义事件、导出一局数据 | §3 数据契约 |
| 接入设备、实现 SDK 客户端 | §4 本机通信、§5 时钟与证据 |
| 迁移旧代码、判断能否切换 | §6 文件归属、§7 迁移与回退、§8 验收 |

## 1. 开发前基线

`psygames-lab/` 是本地工作目录，根目录未初始化 Git。`psygodot/` 保留为独立仓库。游戏按引擎集中维护，迁移前的本地仓库保存在 `.local/legacy/`。本文以 [PsyGodot 工作树](../psygodot/README.md) 为基线，检查时 HEAD 为 `c91ead6`。本地还有已修改、删除和未跟踪的文件，**仅检出该提交无法还原当前录制与校准流程**。

| 当前路径 | 已有行为 | 对迁移的影响 |
|---|---|---|
| [行为记录](../psygodot/architecture.md) | SDK 使用单调时钟，主线程采集快照，后台写 JSONL 与清单。队列满、样本丢失和写盘错误影响完整性 | 纯行为模式继续独立运行，设备或录像故障不得阻塞游戏帧 |
| [事件码表](../psygodot/analysis/EVENT_CATALOG.md) | 游戏维护一个目录，生成运行时匹配规则和离线 HED 映射 | 研究者在游戏或研究仓库分配事件码，设备适配器只验证硬件约束 |
| [运行时](../psygodot/addons/psygodot/psych_runtime.gd) | 普通 `log_event()` 只记录。显式 `log_event_with_marker()` 命中规则后追加 `driver=mock` 的 `marker_sent` 行 | 旧行仅证明模拟关联。不能据此认定设备收码，也不能在导入旧数据时重发 |
| [同步脉冲](../psygodot/addons/psygodot/obs_capture.gd) | Godot 显示色块、播放提示音，记录 `media/sync_pulse`，调用 `send_trigger()` 发信号并可选发 UDP | 当前包只有 `session_id/event_id/event_tag/code`。这条路径独立于模拟行，新增传输时要避免双发 |
| [录制助手](../psygodot/addons/psygodot/capture/record.py) | Godot 启动 Python，以 `capture.ready/stop/stopped` 文件协调 OBS。助手归档录像并调用离线处理 | 录制释放、归档完成、分析完成是三个不同节点 |
| [校准](../psygodot/calibration/calibration.gd) 与 [样本换算](../psygodot/calibration/align_samples.py) | 开始与结束锚点用于拟合，校准场景另有五个检查点。现有软件和串口回环可生成模拟接收记录 | 目前没有经过真实 EEG 验证的设备驱动。具体限制见 [触发设计](../psygodot/docs/eeg_triggers.md) |

各游戏保留了不同版本的 `addons/psygodot/` 副本。修改 SDK 仓库不会自动更新游戏。尤其要区分 [Pacman 的研究模式与纯行为模式](../godotgames/games/pacman/telemetry/recorder.gd)、[GDTaiko 测试中的显式发码](../godotgames/games/gdtaiko/tests/telemetry/obs_hit_trial.gd) 和 [打砖块的事件适配器](../godotgames/games/overload_breakout/scripts/psygodot_bridge.gd)。

## 2. 八个模块与依赖方向

### 2.1 Organization 与本地工作目录

**PsyGames-Lab** 采用两种仓库粒度。SDK、公共规范与科研工具分别发布，每个模块拥有独立仓库。游戏按引擎组织为合集仓库（Monorepo），每个游戏有独立的工程入口、资源、测试和研究定义。组织首页用三类导航展示这些平级仓库。工作目录保持无父级 Git 的结构，游戏目录中不嵌套 Git 仓库或子模块。

```text
psygames-lab/
├── ARCHITECTURE.md              本地完整阅读版
├── .github/                     组织首页 profile/README.md
├── psyspec/                     规范与架构文档主版本
├── psygodot/                    现有 Godot SDK
├── psyweb/                      Web SDK 与示例
├── psybridge/                   设备服务与驱动
├── godotgames/                  Godot 游戏合集
│   ├── games/<game_id>/         各项目可分别导入 Godot
│   ├── templates/               可复用起始工程
│   └── docs/                    开发与实验接入说明
├── webgames/                    Web 游戏合集
│   ├── games/<game_id>/
│   ├── templates/
│   └── docs/
└── .local/                      本机迁移清单、旧仓库及备份，禁止发布
```

| 类别 | 首期本地仓库 | 后续仓库 |
|---|---|---|
| 组织与基础设施 | `.github`、`psyspec`、`psygodot`、`psyweb`、`psybridge` | 需要接入相应引擎时建立 `psyunity`、`psyunreal` |
| 科研工具 | 原有实现按 §6 暂留 PsyGodot | 第二阶段独立建立 `psybench`、`psyanalysis` |
| 实验游戏库 | `godotgames`、`webgames` | 配合 SDK 建立 `unitygames`、`unrealgames` |

本地初始化和远端发布分开进行。目录或 README 的存在只表示已确定归属。新仓库不预设远端，也不代表 SDK、服务或协议已经可用。维护者编辑 `psyspec/ARCHITECTURE.md`，按 PsySpec README 的命令刷新工作区根目录阅读版。本文的跨仓库文件链接按上述本地布局解析。

**合集约定**

- 按 `games/<game_id>/` 组织游戏，使用稳定的小写标识，已有名称保留下划线。显示名和实验用 `game_name` 可沿用旧值，目录改名不改变历史会话身份。特殊入口由合集 README 明示，例如 TideCast 使用 `game/project.godot`。
- 每个游戏自带启动说明和素材来源。按研究需要维护 `telemetry/`（目录与生成码表）、`analysis/hed/`（映射）、`docs/`（范式与事件字典）和 `tests/`。每个项目固定其 SDK 来源和版本。模板只放可复用的起始工程。
- 合集发布时按游戏核对代码和素材许可、导出依赖与可运行性。单独记录游戏 ID、合集提交及 SDK 版本。游戏内的 CI 配置迁入子目录后需要在合集根目录配置工作流才会运行。不得把一款游戏的许可证套用到整个合集。
- 大型资源、独立发版需求或许可边界需要分离时，保留独立仓库并在合集登记索引。实验原始数据、录像、本地曲库、下载缓存与构建产物留在本机。研究专用数据与受限资料不得随合集发布。

**迁移约定**　有历史的游戏保留原提交作为合集导入提交的祖先，未提交改动继续留在工作区。无历史的工程保留独立目录。原工作树及外部链接保存在本机归档，原远端配置不继承到合集。迁移验收包括源文件核对、历史可达性、引擎入口、科研脚本相对路径和未提交内容检查。仓库布局调整与 §7 的 SDK 拆分分开验收。

### 2.2 八个模块的职责

| 模块 / 仓库 | 负责的输入与输出 | 边界与依赖 |
|---|---|---|
| **PsySpec** · `psyspec` | 维护事件、清单、码表、消息和派生文件的版本化定义，提供有效样例、反例与预期结果 | 供构建、测试和发布使用。无运行时服务，禁止反向依赖具体 SDK |
| **PsyGodot** · `psygodot` | GDScript 插件从游戏信号或显式调用采集事件，管理会话、输入、轨迹、声光呈现，写原始数据 | 只需 Godot 即可做行为实验。设备模式使用可选 Bridge 客户端 |
| **PsyWeb** · `psyweb` | TypeScript/JavaScript SDK 接受游戏埋点，记录页面单调时间、焦点与可见性变化，导出同格式数据，呈现浏览器内声光刺激 | 无需 Godot。纯网页可本地导出，实验室模式接 Bridge。页面重载开启新会话 |
| **PsyUnity** · `psyunity` | 预留 C# SDK，封装引擎生命周期、输入、渲染与音频回调 | 复用同一契约与验证样例，不依赖其他 SDK。暂不开发 |
| **PsyUnreal** · `psyunreal` | 预留 C++ 插件与 Blueprint 接口，观测游戏事件和引擎时钟 | 与其他 SDK 平级。暂不开发 |
| **PsyBridge** · `psybridge` | Python 本机服务接收控制、对时和打标请求，管理 OBS、设备连接、发送队列、录制归档和传输审计 | 仅在需要设备时启动。先支持模拟和 OBS，再根据设备选定 LSL 或硬件驱动。无需加载游戏、HED 或可视化界面 |
| **PsyAnalysis** · `psyanalysis` | Python 包及命令行验证数据、生成码表、检测录制脉冲、对齐时间轴、转换 HED、生成质控与通用统计结果 | 离线读取文件。BIDS 导出按研究所需模态另行验证。无需引擎、Bridge 或 Bench 进程 |
| **PsyBench** · `psybench` | Web 界面读取事件、媒体、对齐结果和可选生理数据，支持定位、回放、人工标注，保存独立标注文件 | 可离线查看原始事件。缺少对齐结果时展示未对齐状态。无需启动引擎或设备 |

**游戏库中的各个项目**负责玩法、判定、实际刺激呈现、埋点和游戏专属指标。**研究仓库**负责条件分配、研究码表、纳入排除标准、质量阈值与假设检验。跨研究可复用的统计方法进入 PsyAnalysis。游戏、SDK 和 Bridge 均不推断某个行为事件的心理学含义。

### 2.3 数据流

下图实线表示运行时消息或文件流，虚线表示规范约束。每局只选一个 SDK。多个模块共同产出会话数据，每个文件只有一个写入方。

```mermaid
flowchart TB
    Games["游戏或实验任务"] --> SDK["PsyGodot / PsyWeb / PsyUnity / PsyUnreal"]
    Spec["PsySpec"] -.-> SDK
    Spec -.-> Bridge["PsyBridge"]
    Spec -.-> Analysis["PsyAnalysis"]
    Spec -.-> Bench["PsyBench"]
    SDK -->|事件与清单| Raw["原始会话文件"]
    SDK <-->|可选的控制、打标和对时| Bridge
    Bridge <-->|设备接口| Devices["OBS / 触发器 / 采集系统"]
    Bridge -->|录像、时钟观测、发送记录| Raw
    Devices -->|采集端导出| Raw
    Raw --> Analysis
    Raw --> Bench
    Analysis -->|时间映射与质控| Derived["派生文件"]
    Derived --> Bench
    Bench -->|独立保存| Labels["人工标注"]
    Labels -->|可选输入| Analysis
```

### 2.4 最小运行组合

| 使用场景 | 运行期间 | 结束后 |
|---|---|---|
| 纯行为实验，含远程网页 | 游戏 + 一个 SDK | 导出事件与清单，可直接验证 |
| 实验室录像 | 游戏 + SDK + Bridge + OBS | Analysis 计算录像对齐，Bench 回放 |
| 仅 EEG 打标 | 游戏 + SDK + Bridge + 已验证的设备适配器与采集端 | 用采集端记录核对事件。无录像时不依赖 OBS 或视频锚点 |
| 录像与 EEG 联合实验 | 在上一组合中启用 OBS 与声光校准 | 分别验证行为、音频、视频和采集样本的关系 |
| 旧数据复核 | 无需启动游戏或 Bridge | Bench 与 Analysis 可独立使用 |

首期只支持一台实验电脑上的单个活动设备会话。远程网页招募、云端数据托管、多机调度和在线神经反馈没有纳入首期设备协议。网页游戏需要提供可用的事件接口或允许埋点。

## 3. 数据契约与文件所有权

### 3.1 会话与事件

保留 [事件格式 0.2.0](../psygodot/event_schema.md) 作为首批兼容样例。SDK 在会话开始时生成不含身份信息的 `session_id`，同局所有文件共享此标识。旧事件行通过配套清单取得会话 ID。跨文件关联使用 `(session_id, event_id)`，不可单独使用数值码、行号或时间戳。

| 数据 | 约定 |
|---|---|
| 会话清单 | 保留 `schema_version`、`session_id`、游戏与研究标识、构建版本、化名、`time_origin_usec`、UTC 参考和记录统计。新 SDK 在 `metadata` 中附 SDK 及版本、`clock_id`、码表 ID 与版本、启用的能力和校准引用 |
| 原始事件 | UTF-8 JSONL，每行一个对象。必填 `event_id`、`event_type`、`event_tag`、`timestamp_usec`、`session_elapsed_usec`、`payload`。时间为非负整数，按源时间非递减写入 |
| 作用域 | 一局一组开始和结束事件。可选 `block_index`、`episode_id`、`probe_id` 标识实验分段、游戏片段和探测任务。休息保持时钟连续，结束前闭合活动作用域 |
| 事件语义 | 类型和标签允许游戏扩展。分数、对象、正确性与曲目时间等放在 `payload`。相同标签跨任务比较前须核对操作定义 |
| 研究码表 | 游戏或研究的 `telemetry/event_catalog.json` 是可编辑源。生成 `marker_config.json` 供 SDK 匹配，生成 `mapping.json` 和 `events.json` 供 HED 转换。每局锁定一个版本，不在游戏帧中解析 HED |

以下是可供现有验证器读取的最小事件流。第二行在 §4 用作打标请求的来源。数值码 17 只属于示例研究。

```jsonl
{"event_id":"EV_00000001","event_type":"session","event_tag":"session_start","timestamp_usec":5000000,"session_elapsed_usec":0,"payload":{}}
{"event_id":"EV_00000002","event_type":"gameplay","event_tag":"target_hit","timestamp_usec":6250000,"session_elapsed_usec":1250000,"payload":{"target_id":12}}
{"event_id":"EV_00000003","event_type":"session","event_tag":"session_end","timestamp_usec":7000000,"session_elapsed_usec":2000000,"payload":{"reason":"completed"}}
```

### 3.2 文件分工（拟议）

以 `<sid>` 代表会话 ID。旧数据可原地只读打开。下表是新会话归档后的相对路径，未启用的功能不要求生成对应文件。

| 文件 | 唯一写入方 | 使用规则 |
|---|---|---|
| `<sid>_raw_events.jsonl`、`<sid>_session_manifest.json` | SDK | 原始事件及其记录统计。结束后只读。Bridge 不补写事件或修改行为完整性 |
| `marker_requests.jsonl` | SDK | 仅在设备打标模式启用。按请求记录源事件引用、发送尝试、本地拒绝和已知结果。断线时仍能核对哪些请求缺少回复 |
| `bridge.json`、`markers.jsonl` | Bridge | 会话能力、设备配置摘要、录制及归档状态、发送计数、逐条请求与结果。排除设备密钥 |
| `clock_pairs.jsonl` | SDK | 完整对时往返观测，带双方时钟 ID。SDK 收到回复后才有最后一个时间点 |
| `gameplay.<ext>` | Bridge | 保留实际录制格式和文件。OBS 已在录制时拒绝接管，不停止他人的录制 |
| 采集端原始文件、`receipts.json` | 采集软件或其导出适配器 | 明确来源、采样率、时钟段、样本索引与匹配依据。模拟回环必须保留模拟来源 |
| `media.json`、`calibration.json`、`sample_alignment.json` | Analysis | 兼容现有读取器的默认对齐结果。新架构中录制失败由 `bridge.json` 描述，旧版 `media.json` 仍可读 |
| `derivatives/<run_id>/` | Analysis | 新一轮分析单独保存参数、工具与输入版本、质控、HED/TSV 和统计结果。重算时保留此前结果 |
| `annotations/<revision>.jsonl`、可选 `bench.html` | Bench | 每版标注保留会话、事件引用或时间区间、时间轴、标签与修订来源。离线页面可重建 |

实验室模式按 `session_id` 汇合数据。Godot 可在同一配置目录写入自有文件。浏览器在本地缓冲并导出 SDK 文件，首期允许在分析时选择两个目录配对，不要求浏览器直接写入服务目录。Bridge 自行决定受控输出根目录。导入时校验会话 ID、版本和引用，冲突时停止合并并保留双方原件。

### 3.3 发布与兼容

PsySpec 分开发布文件格式与消息协议。各模块在发布说明中声明可读、可写、可连接的版本，并运行相同样例。现有 [验证器](../psygodot/analysis/validate_events.py) 严格检查 `0.2.0`。先发布兼容读取器，再启用新格式写入。字段含义、单位或必填项变化要升级契约并提供转换样例。未知可选字段保留，未知必需能力或不支持的版本明确拒绝。

研究归档同时保存游戏构建、SDK、Bridge、分析工具、码表和协议的实际版本。仓库独立发布，跨仓库依赖通过版本和样例验证，运行时禁止通过相邻仓库的源码路径导入实现。

## 4. SDK 与 PsyBridge 通信协议（0.1）

### 4.1 传输与连接

首期采用一条本机 WebSocket 长连接，地址形式为 `ws://127.0.0.1:<port>/v1`，端口默认 18761。路径用于区分服务入口，消息的 `v` 决定协议版本。选择同一传输是为了让 Web 和 Godot 共用控制、反馈和测试工具。首期只传控制、小型 Marker 请求与时钟观测，不转发逐帧轨迹、录像或原始 EEG 流。测出排队问题后再决定是否拆分连接。

- Bridge 仅监听回环地址。实验室 Web 首先采用本机受信页面。浏览器来源按允许列表校验，所有客户端用本机提供的短期配对凭据完成握手。配对值、OBS 密码和被试身份不进入审计文件、URL 或事件包。
- 设备类型、可用码值及输出根目录由本机配置确定。只接受受限的会话标识，不接受网页提供的任意文件路径、可执行命令或设备连接参数。
- 同一事件只有一个发送入口。SDK 通过 Bridge 申请打标，设备适配器由实验室操作员选择。

### 4.2 生命周期与消息

每条消息使用一个 UTF-8 JSON 对象。固定字段为 `v`（字符串）、`type`、`session_id`、`request_id`（均为非空字符串）和 `body`（对象）。请求由 SDK 编号，在会话内唯一。响应沿用对应的两个 ID。下表中左列由 SDK 发出，右列由 Bridge 返回。任何拒绝均包含机器可读的 `body.reason`。

| 请求 | 响应 | 约束 |
|---|---|---|
| `hello` | `hello.ok` 或 `error` | 携带配对值、SDK 名称与版本、源时钟 ID。协商协议与可用能力，返回设备类型、录制能力和时钟 ID。模拟能力不能满足真实设备要求 |
| `session.open` | `session.ready` 或 `error` | 声明本局能力、码表版本、是否录制。Bridge 预检并初始化设备，若启用 OBS 则确认录制已启动。全部必需资源就绪才返回 ready |
| `clock.ping` | `clock.pong` | 连接建立后可多次交换。请求带 `t0_usec`，响应回显并附 `t1_usec/t2_usec`，SDK 补记 `t3_usec` |
| `marker.request` | `marker.accepted` 后跟 `marker.result`，或直接 `marker.rejected` | 活动会话内按到达顺序处理。一次请求对应一个源事件、一个码和一个已选发送端。接纳只代表排队成功 |
| `session.close` | `session.closed` 或 `error` | 携带 SDK 当前的请求统计。停止接纳、结清或取消待发项、释放本局设备并完成归档，返回分项状态与计数。保留未决项的失败原因 |

Bridge 状态按 `idle → paired → opening → active → closing → closed` 转换。握手失败不占用设备。打开失败时释放本次已申请的资源并记录失败。错序请求返回 `invalid_state`，并发占用返回 `busy`，版本不兼容返回 `unsupported_version`。运行时必需资源丢失按中断收尾。已结束的会话禁止重新打标。

```mermaid
sequenceDiagram
    participant S as 游戏与 SDK
    participant B as PsyBridge
    participant D as 已选设备或 OBS
    S->>B: hello
    B-->>S: hello.ok
    S->>B: session.open
    B->>D: 预检并启动所需资源
    D-->>B: 就绪
    B-->>S: session.ready
    S->>B: clock.ping
    B-->>S: clock.pong
    Note over S: 记录开始锚点，按需呈现声光
    loop 需要打标的源事件，含已启用的同步锚点
        S->>S: 固定源时间并取得事件 ID
        S->>B: marker.request
        B-->>S: marker.accepted
        B->>D: 调用驱动
        B-->>S: marker.result
    end
    Note over S: 结束锚点先于关闭请求
    S->>B: session.close
    B->>D: 结清请求并释放资源
    B-->>S: session.closed
    Note over S,B: 各自关闭文件，离线工具核对两侧结果
```

SDK 可在准备期创建清单并记录 `session_start`，须等到 `session.ready` 且刺激通道就绪才开始正式任务。校准与录制模式保留开始、结束脉冲。纯 EEG 可只记事件锚点。Block 间休息仅暂停任务，采集时钟继续运行。关闭时 SDK 独立排空事件写入队列，Bridge 不等待 Analysis 或 Bench。离线任务要等所需原始文件关闭并可读后再启动。

### 4.3 打标示例与故障语义

以下三条消息对应 §3.1 的命中事件。第一条由 SDK 发出，后两条由模拟 Bridge 返回。两个时钟各自计时，数字仅用于说明字段。

```jsonl
{"v":"0.1","type":"marker.request","session_id":"demo_01","request_id":"r7","body":{"event_id":"EV_00000002","event_tag":"target_hit","code":17,"clock_id":"game_01","source_usec":6250000,"requested_usec":6250030}}
{"v":"0.1","type":"marker.accepted","session_id":"demo_01","request_id":"r7","body":{"clock_id":"bridge_01","received_usec":9000040}}
{"v":"0.1","type":"marker.result","session_id":"demo_01","request_id":"r7","body":{"clock_id":"bridge_01","driver":"mock","status":"simulated","send_started_usec":9000080,"send_returned_usec":9000100}}
```

- **来源与选择**　保留普通记录接口。显式打标路径按本局规则选码。源事件入队被拒时不发码，单独累计 `suppressed`。已入队的事件无需等待磁盘落盘即可请求发送。后续写盘失败须报告失去源记录的请求。旧 `mock` 模式不产生真实发送。
- **去重**　Bridge 用 `(session_id, request_id)` 查重。相同内容返回已有状态，内容冲突返回 `id_conflict`，均不再次调用驱动。SDK 对同一事件只选一个发码入口。不同事件可使用同一码，必须分别记录。
- **背压**　SDK 发送与 Bridge 设备队列均有界。队列满明确拒绝并计数，如 `queue_full`。拒绝的请求无后续发送。不得在游戏主线程等待驱动，禁止静默丢弃、合并、补发或借用较晚时间冒充原时刻。
- **结果**　`marker.result` 的 `status` 取 `simulated`、`driver_returned`、`failed` 或 `cancelled`。后两者带原因。驱动返回只能证明对应 API 返回。真实收码另由采集端数据证明。
- **断线与超时**　SDK 标记缺失结果为 `unknown`，保留本地事件和未决 ID，不自动重试。Bridge 发现连接中断后终止本局、释放自有资源并保存可恢复的记录。重连后重新建局，离线按双方记录复核旧局。必需能力故障中止本局正式任务，禁止无提示降为纯行为模式。
- **核账**　SDK 在 `marker_requests.jsonl` 中保存实际发出的请求 ID、拒绝和未决项。Bridge 在 `markers.jsonl` 中保存请求、回执与驱动结果。正常关闭要求每个已发请求都有拒绝或终态，每个接纳项都有且仅有一个终态。按 ID 核对，不能只比较总数。

## 5. 时钟、校准与研究证据

### 5.1 一条事件对应哪些时间

| 观测 | 来源 | 可解释的量 |
|---|---|---|
| `timestamp_usec`、`session_elapsed_usec` | SDK 的源时钟 | 游戏观测时间与局内相对时间。Godot 取 `Time.get_ticks_usec()`，Web 约定将 `performance.now()` 毫秒转换为整数微秒 |
| `requested_usec` | 同一 SDK 时钟 | 发起请求的时间。减去 `source_usec` 得 SDK 内部处理时长 |
| `received_usec`、`send_started_usec`、`send_returned_usec` | 同一 Bridge 时钟 | 接收、排队和驱动调用时长。不得直接减去 SDK 时钟读数 |
| 音视频轨道时间 | 录制文件解码结果 | 采集画面和音轨内可定位的起点。音轨和视频轨分别拟合 |
| `sample`、`sample_rate_hz` | 采集端记录 | 该采集时钟段上的样本位置。没有采集端证据时只给出估计并标记来源 |
| 光电信号、音频回环 | 与采集端一起记录的外部测量 | 分别验证屏幕亮起和声音输出。游戏回调、录制帧与驱动调用均不能代替物理观测 |

微秒是存储单位。实际分辨率、延迟和抖动需在实验配置上测量。UTC 用于追溯场次。SDK、Bridge、LSL 和采集设备各自保留时钟定义。采用 LSL 时另行记录其时钟映射或用 LSL 端打时并保留源时刻，禁止直接把游戏时间换成秒后当作 LSL 时间。

### 5.2 对齐流程

1. **局内时间**　`session_elapsed_usec = timestamp_usec - time_origin_usec`。源时钟重置或网页重载开启新会话。设备计数器重置时切分时钟段，禁止跨断点拟合。
2. **进程对时**　在开始、运行中和结束附近重复采样。SDK 发送、Bridge 收到、Bridge 回复、SDK 收到分别记作 `t0/t1/t2/t3`。保存原始四元组，用 `(t3-t0)-(t2-t1)` 记录扣除处理时间后的往返时长。以两侧中点配对估计偏移和漂移，报告异常与不确定性。单向路径不对称会影响估计。
3. **录制对齐**　兼容旧码表中的 241（开始）、242（结束）、243（独立检查）。启用这些码前检查研究码冲突和设备支持范围。用首尾锚点拟合 `track_seconds = offset + scale × session_elapsed_usec / 1e6`，分别保存音频与视频结果。中间检查点不得参与拟合。
4. **样本对齐**　按会话、事件、码值和顺序关联采集端记录。设备只给码值时保留原始顺序与匹配依据，歧义标成未匹配。对有效区间拟合 `sample = intercept + slope × seconds`。有录像可用轨道时间，无录像时需独立的事件与采集样本锚点。缺少足够锚点时不输出该映射。
5. **质控**　分别报告行为丢失、发送拒绝、漏码、额外码、重复码、实际或估计延迟、抖动、P99、漂移、检查点残差与有效区间。没有独立检查点时明示“仅已拟合”。研究负责人在试验前规定阈值和必需通道，不能用拟合成功代替研究验收。

**完整性分项判断**　`recording.complete` 只说明行为记录。录像归档、声音检测、触发传输、设备收码与对齐质量分别判定。缺少音频提示音时保留可用的视频映射。软件与串口回环只验证软件链路。HED 导出保留会话起点，只有建立 EEG 参考系后才另行导出 EEG 相对起点及映射依据。

## 6. PsyGodot 拆分清单

以下路径相对 `psygodot/`。表中“保留”指代码仍由 SDK 仓库维护。“拆分”按职责提取，迁移期间同一局只能启用一套实现。

| 现有文件或目录 | 归属 | 迁移动作 |
|---|---|---|
| [event_schema.md](../psygodot/event_schema.md)、[docs/eeg_triggers.md](../psygodot/docs/eeg_triggers.md) | PsySpec + SDK 文档 | 提取通用字段、时钟、错误、码表与通信定义到 Spec。保留 Godot API、安装和兼容说明 |
| [behavior_logger.gd](../psygodot/addons/psygodot/behavior_logger.gd)、[psych_clock.gd](../psygodot/addons/psygodot/psych_clock.gd)、[session_manager.gd](../psygodot/addons/psygodot/session_manager.gd) | PsyGodot 保留 | 维持快照、后台写入、单调时间和原清单语义。扩展会话元数据，单独记录 SDK 传输统计 |
| [episode_manager.gd](../psygodot/addons/psygodot/episode_manager.gd)、[probe_manager.gd](../psygodot/addons/psygodot/probe_manager.gd) | PsyGodot 保留 | SDK 管理作用域，游戏决定何时进入或退出 |
| [trigger_manager.gd](../psygodot/addons/psygodot/trigger_manager.gd) | PsyGodot 保留 | 只匹配研究规则和选择码值。逐步将 `driver=mock` 移到旧模拟记录路径，真实驱动由 Bridge 选择 |
| [psych_runtime.gd](../psygodot/addons/psygodot/psych_runtime.gd) | 拆分 | 保留采集 API、Block、输入与帧采样。将连接、请求队列、回执和对时放入轻量 SDK 客户端。Bridge 承担设备 I/O。兼容期保留显式旧 UDP 模式 |
| [obs_capture.gd](../psygodot/addons/psygodot/obs_capture.gd) 与 [校准场景](../psygodot/calibration/calibration.tscn) | 拆分 | 色块、音调、呈现时机、校准交互和源时间留在 Godot。新路径通过 Bridge 请求录制，移除对 Python 路径、进程和旗标文件的硬依赖 |
| [capture/record.py](../psygodot/addons/psygodot/capture/record.py) | PsyBridge | 提取 OBS 预检、启动、停止、状态、异常释放与归档。去掉对 `analyze.finalize()` 的直接调用。就绪和归档状态通过协议及 `bridge.json` 提供 |
| [software_receiver.py](../psygodot/calibration/software_receiver.py)、[serial_mock.py](../psygodot/calibration/serial_mock.py) | PsyBridge 测试 | 迁入模拟接收测试，保留旧 UDP 输入及报告样例。串口回环参数仅限模拟测试 |
| [capture/analyze.py](../psygodot/addons/psygodot/capture/analyze.py) | PsyAnalysis + PsyBench | 音视频解码、脉冲检测、拟合和校准报告交 Analysis。事件按钮、页面模板填充交 Bench |
| [align_samples.py](../psygodot/calibration/align_samples.py) | PsyAnalysis | 保留样本映射和独立检查点误差，停止用正则修改 HTML。Bench 读取对齐文件或自行打包 |
| [capture/bench.html](../psygodot/addons/psygodot/capture/bench.html) | PsyBench | 保留按事件跳转录像的离线入口，兼容旧会话。游戏内专属轨迹渲染先留在游戏仓库 |
| [analysis/](../psygodot/analysis/README.md) 与 [HED 转换](../psygodot/analysis/HED.md) | PsyAnalysis | 迁移验证器、码表生成器、HED 转换、依赖与测试。旧命令短期提供兼容入口。具体游戏目录、码表和研究脚本留在原仓库 |

### 6.1 从旧助手过渡到独立工具

现有校准界面会等待 `calibration.json`，录制助手还会自动生成 `bench.html`。试点切换时保留这两个使用习惯。每局开始前选定下列一条路径，整局不切换。

| 路径 | 录制与归档 | 谁生成 `media.json`、校准报告和回放页面 |
|---|---|---|
| 旧版 | 原 `record.py` | 继续由原脚本调用 `analyze.finalize()`，保留现有文件协调方式 |
| M3–M4 过渡 | Bridge 只写原始录像和 `bridge.json` 等自有文件 | 兼容命令等待归档完成且行为清单关闭，再将录制元数据交给现有离线逻辑，保存结果。此路径不启动旧录制助手 |
| M5 以后 | Bridge 同上 | 同一后处理入口依次调用 Analysis 与 Bench。Analysis 只写对齐和质控结果，Bench 独占回放页面写入权 |

后处理入口由实验启动脚本或校准任务调用。界面分别显示“归档中”“待分析”“校准失败”与“已完成”。归档已经成功时，离线分析失败可在新目录重跑，不再次启动 OBS 或触发设备。

## 7. 原迁移规划（兼容与迁移工作已搁置）

每一阶段交付可独立验证的结果。推荐先做一条小规模纵向验证：在同一台电脑上用 Godot 和 Web 发出同一组研究事件，让同一模拟接收端逐条核账。通过后再扩展更多游戏或设备。

| 阶段 | 交付内容与前置条件 | 进入下一阶段的依据 | 回退办法 |
|---|---|---|---|
| **M0 保存基线** | 盘点各仓库状态、游戏内 SDK 版本及导出脚本。保存当前工作树快照，覆盖未跟踪的 OBS、校准代码和相关改动。排除真实被试数据与密钥 | 可在独立位置还原现有代码。保存脱敏的纯行为、录制校准、模拟丢码和 HED 输出样例 | 仅做盘点与复制。保留原工作树和现有运行方式 |
| **M1 定义 PsySpec** | 从 M0 样例整理 `0.2.0` 数据规范和拟议通信协议。定义消息字段类型、状态、错误、版本矩阵与反例 | 旧完整样例通过。重复事件、逆序时间、错配会话、不兼容版本和模拟冒充硬件均被识别 | 继续使用旧写入器及旧验证器，不重写历史数据 |
| **M2 建立 PsyBridge** | 依据 M1 实现本机握手、模拟驱动、对时、审计，再提取 OBS 控制。用测试客户端独立运行 | 请求去重、拒绝、断线、取消与关闭可核账。OBS 忙时不接管，启动失败不遗留本局设备占用 | 原 UDP 模拟接收端和录制助手维持可用。一次只启用一条路径 |
| **M3 接入 PsyGodot** | 保持 `start_session()`、`start_recorded_session()`、`finish_recorded_session()` 和现有事件调用兼容。先迁移 SDK 校准场景，再用 Pacman 与 GDTaiko 试点 | 不装 Bridge 能完成纯行为实验。桥接模式通过五个检查点、Block 休息、手动发码与异常退出测试。旧离线入口能处理新归档 | 下局切回旧 SDK 或兼容模式。先确认设备已释放，严禁同局切换或重放请求 |
| **M4 验证 PsyWeb** | 以 M1/M2 为前置，可与 M3 并行。先做与 Godot 相同的短任务和码表，例如命中、未命中、连续同码与暂停 | 同一验证器接受两端数据。脚本化输入下对比语义、顺序、关联和码值。各自测量时序，另测失焦、重载及浏览器导出 | 暂停 Web 设备试验，保留网页行为导出和 Godot 实验 |
| **M5 提取离线工具** | 用 M0 样例先迁 Analysis 再迁 Bench，更新校准任务、命令入口及文档引用。原始文件始终只读 | 旧局和两种 SDK 的新局都能回放。对比事件计数、HED 输出、时间映射、检查点残差、标注引用。重新生成页面不改变原始数据 | 固定上一版工具，用原始文件在新目录重算，保留之前结果 |
| **M6 逐游戏切换** | 为游戏锁定已验收的 SDK 版本，逐个游戏替换插件副本、检查导出物和相关命令。真实 EEG 按下文单独验收 | 所有仍受支持的游戏完成回归和一次回退演练，公布兼容矩阵及旧入口停用版本 | 按游戏目录回退到上一个通过验收的版本。验证完毕后再删除重复实现 |

**试点分工**

- [Pacman](../godotgames/games/pacman/README.md) 检查 `--events-only`、录制、分段休息、事件跳转及历史数据读取。
- [GDTaiko](../godotgames/games/gdtaiko/tests/telemetry/obs_hit_trial.gd) 检查 `player_response`、`note_hit` 与实际游戏音频，特别核对显式调用与自动匹配是否重复发送。
- [Overload Breakout](../godotgames/games/overload_breakout/README.md) 适合复用事件目录做 Web 对照。先实现最小任务，避免将完整游戏移植变成验证通信协议的前置条件。
- 其余游戏先盘点本地改动再升级。兼容方式可以是固定版本的插件包或仓库内副本，记录来源版本，禁止用批量目录覆盖抹去游戏专有修改。

**真实设备独立验收**　设备路线可在 M2 后推进。选定一个实际型号和采集软件，确认其协议、支持的码值与可用回执，再实现对应适配器。在实验机上按实际负载测试重复码、突发事件、长会话、OBS 同录和设备中断。保存采集端原始记录、独立物理测量和质控报告。只有满足该研究事先规定的阈值后，才对该设备和配置声明可用于正式研究。硬件未定时不阻塞两个 SDK 的模拟联调。

## 8. 验收清单与维护

### 8.1 最小回归矩阵

| 测试 | 预期结果 |
|---|---|
| 无 Python、无 Bridge 的纯行为任务 | 正常产出配对文件，事件有序，作用域闭合，清单计数与实际行数一致 |
| SDK 队列满、写盘失败、浏览器导出中断 | 可识别不完整状态。缺失文件和未闭合清单均不得视为成功 |
| 相同请求重复提交、相同码对应两个事件 | 前者最多调用一次驱动，后者保留两个不同来源和两个独立结果 |
| 错误版本、无效配对、来源不允许、会话冲突 | 不进入活动状态，设备无副作用，不泄露配对值 |
| 连接在接纳后中断 | SDK 保留未决 ID，Bridge 留存已知结果，禁止自动重发。离线核对后仍无证据则标为未知 |
| 录制资源被占用、缺少结束锚点、未检测到音调 | 不接管他人录制，保留可恢复的文件。无效轨道不得产生看似有效的对齐结果 |
| 仅 EEG、无录像 | 可按事件和独立采集样本对齐，Bench 无需视频也能查看事件 |
| 校准场景与长时间运行 | 五个检查点独立于首尾拟合，报告预期数、观察数、残差与漂移。模拟来源在所有报告和界面明确可见 |
| 旧数据导入与重复分析 | 原始文件哈希保持一致。事件引用、码表、HED 映射和派生版本可追溯，复核时可重建同一结果 |

### 8.2 已有测试入口

以下命令从 `psygodot/` 执行，需准备 Godot 和 [分析环境](../psygodot/analysis/requirements.txt)。它们只覆盖现有能力。新消息协议、跨 SDK 一致性和真实设备测试随相应阶段交付。

```powershell
godot --headless --path . --script tests/runtime/test_capture.gd
godot --headless --path . --script tests/runtime/test_markers.gd
python -m unittest discover -s analysis/tests -p 'test_*.py' -v
```

另用 [导出包检查](../psygodot/tests/runtime/test_marker_pack.gd) 核对游戏包内的码表 ID，确保离线研究目录与 HED 映射未进入运行包。跨仓库发布时，先更新 PsySpec 样例与兼容矩阵，再让相关生产方和消费方运行同一批测试。

### 8.3 仍需实测或确定的事项

| 决策 | 负责方 | 最晚确定时间 |
|---|---|---|
| 协议字段的精确限制、配对流程、请求大小、超时和队列容量 | PsySpec 与 PsyBridge 维护者 | M2 联调前确定测试值，M3/M4 压测后定发布值 |
| 浏览器、实验机、显示器、音频路径与设备组合，允许的丢失、时延和漂移 | 研究负责人和实验室技术人员 | 试验前预设标准，正式采集前复核 |
| EEG 型号、采集端证据、LSL 或硬件触发路线 | 设备负责人 | 实现真实适配器之前 |
| 脱敏、参与者对应表、访问权限、录像和生理数据的保存周期 | 研究负责人 | 收集参与者数据之前。原始研究数据不进入代码仓库 |
| 架构文档的长期版本归属 | 模块维护者 | 由 PsySpec 维护。架构变更时同步更新根目录阅读版 |

**首个里程碑**　完成 M0 和 M1 的共享样例，随后用一个模拟 Bridge 接收两个 SDK 的同一组事件。评审时应能从任一命中事件追溯到对应请求、发送结果、可用的设备证据和离线分析行，并能解释每个缺失环节。通过这项验证后，再决定新增游戏引擎的优先级。
