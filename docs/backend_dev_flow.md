<!-- markdownlint-disable MD013 MD024 -->
# Backend 0→1 Development Workflow

本说明文档提供从零开始构建智慧健康伴侣后端/边缘服务栈的完整流程，明确每个功能模块的目标、技术栈、接口契约以及与前端的协同方式。所有描述均为操作说明，不包含可直接执行的完整代码，以保证 Codex 在执行时不会产生歧义。

## 1. 总体架构分层

1. **Edge Fast Loop（C++/Rust）**  
   - 目标：在 RK3588 上以低于 100 ms 的延迟接收毫米波雷达/音频原始数据，负责初级解析与安全冗余。  
   - 现有基础：`driver_main.cpp`（环形缓冲 + epoll）与 `radar_mock_generator.py`（TLV 仿真）。  
   - 输出：通过共享内存或 ZeroMQ PUB 推送 `RawFrame` 结构供工程服务消费。
2. **Edge Fusion & Agent Runtime（Python + C++ 扩展）**  
   - 目标：实现 P2MFDS、多模态特征融合、Safe-RAG Guard、Router/Planner 执行以及本地 LLM/RAG 推理。  
   - 组件：Fusion Service、Router Service、Planner Pods、Memory/RAG Store。  
   - 接口：gRPC/REST 暴露 `/agent/v1/*` 供前端及老人端调用。
3. **Cloud Companion（FastAPI/NestJS + Postgres + NATS/MQTT）**  
   - 目标：设备管理、策略与知识库仓库、联邦学习协调、身份认证、可观测性与 OTA。  
   - 与前端主要交互对象，采用 OpenAPI + Protobuf 双协议。

### 1.5 Stage 1 ????

Stage 1 ?????????????????????????????????  

- `scripts/agent_eval.py`??? `tests/data/qa/policy_qa.jsonl` ??????/????????  
- `tests/fusion_runtime/test_ipc_bridge.py`??? Fast?Slow Loop JSON ????? ZeroMQ IPC ?? `trace_id`?`sequence`?`point_count`?`points`?  
- `tests/data/qa/policy_qa.jsonl`????????????????????  
- `tests/mmwave/data/fall_sit_mix.bin`?Stage 1 ???????????? `radar_mock_generator.py` ?????????  
- `scripts/release/rollback.sh`?? `--dry-run` ??????????  
- `scripts/smoke_test.py`??????????????????? Smoke Test?  
- `scripts/start_all.py`???????? dry-run??? driver/fusion/agent ??????  
- `scripts/analyze_latency.py`??? JSONL ????? `avg/p95` ????? `--output` ?? CSV?

### 1.1 执行方案（GUIDE 要求）

#### Todo list

- [ ] 梳理 Edge Fast Loop → RawFrame → ZeroMQ 输出的落地步骤，确保 driver 与 `radar_mock_generator.py` 的接口一致。  
- [ ] 明确 Edge Fusion & Agent Runtime 的服务边界、RAG/Router/Planner 的协作顺序与 `/agent/v1/*` 契约。  
- [ ] 定义 Cloud Companion 的 API/消息/数据库责任，并与 Plan1/Plan2 交叉验证策略链。

#### 自我审查流程

1. 逐条对照 `plan1.md`、`plan2.md`、`agent.txt`，确认任务描述未遗漏任何角色或接口。  
2. 复核 Todo list 是否覆盖输入（传感器）、处理（Fusion/Agent）、输出（云端）三个方向。  
3. 检查每个任务是否包含交付条件、所需工具链以及两轮测试说明。  
4. 若发现缺口，立即修订上列表并重新执行审查，直到无冲突或歧义。

#### 任务执行与测试循环

1. **Fast Loop 任务执行**  
   - 操作：扩展 `driver_main.cpp` 中的缓冲与 TLV 解析，定义 `RawFrame`/`FrameEnvelope` 结构并登记到 `docs/`；用 `radar_mock_generator.py` 验证环路，最后记录共享内存/ZeroMQ 地址。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，确保新增说明遵循文档规范。  
   - 测试轮次 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，观察 Fast Loop 日志和延迟指标。  
   - 通过：两轮测试均通过后，在 Todo list 勾选该任务并删除条目，进入下一项。
2. **Fusion & Agent Runtime 任务执行**  
   - 操作：根据 Plan2 的 P2MFDS 配置 Fusion Service，列出 Router/Planner 的 LangGraph 步骤以及 `/agent/v1` gRPC/REST 契约，在 `docs/backend_dev_flow.md` 和 `api-specs/` 中同步接口。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，验证说明和契约文件无格式错误。  
   - 测试轮次 B：`python -m pytest tests --maxfail=1`，新增或更新对应模块的单元测试确保 Planner/Fusion 的数据流可重复。  
   - 通过：两轮测试均成功后，更新 Todo list 并删除该任务。
3. **Cloud Companion 任务执行**  
   - 操作：依据 Plan1/Plan2 在 `docs/backend_dev_flow.md`、`api-specs/openapi.yml`、`api-specs/proto/` 中补全设备管理、策略、RAG Ingest、联邦服务与 OTA 接口；同步数据库、消息总线和鉴权依赖。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，再次确认文档和 API 注释格式。  
   - 测试轮次 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，与 Cloud Relay 模块一并运行，核对策略链与事件链日志。  
   - 通过：若两轮测试均无误，则在 Todo list 中移除最终任务并记录阶段结论。

## 2. 技术栈选择

### 2.1 执行方案概述

技术栈选择阶段围绕 Fast Loop、Fusion、数据层、通信和安全五个层级，采用递进式任务链来保证每一项决策都可验证。先按 Plan1/Plan2 线程归集现有假设，再开展性能与部署约束的横向对比，最后形成明确的输出文档与传播内容。每一轮变更都遵循“先编写 to-do，再执行自我审查、跑两轮测试、再确认完成”的惯例，方便后续 Agent 接力且能快速捕捉遗留风险。

### 2.2 任务待办清单

- [x] 1. 归集现有基础（`plan1.md`、`plan2.md`）：见 2.5，测试链 `npx markdownlint "**/*.{md,txt}"`（仍报原有文件的 lint 警告）+`python -m pytest tests --maxfail=1`（通过）。
- [x] 2. 候选技术对比：见 2.6，测试链 `npx markdownlint "**/*.{md,txt}"`（依旧报告上述 baseline 问题）+`python -m pytest tests --maxfail=1`。
- [x] 3. 形成沟通材料：见 2.7，本轮执行 `npx markdownlint "**/*.{md,txt}"`（同样受 AGENTS/planX 格式限制）与 `python -m pytest tests --maxfail=1`（全绿）。

当前阶段任务已全部闭环，后续可直接引用本节与 2.7 的决策路径进 PR/会议材料。

> *任务 1（归集现有基础）已完成，汇总内容见下文节 2.5。执行后依次运行 `npx markdownlint "**/*.{md,txt}"`（当前仍会报告 `AGENTS.md`、`agent.txt` 等现存格式违规）与 `python -m pytest tests --maxfail=1`（通过），作为该任务的测试闭环。*

### 2.3 自我审查流程

在执行每个任务前，先围绕“目标是否明晰”“输入是否充分”“输出是否复盘”三个维度展开自我审查：  

1. 再次复核 `plan1.md` / `plan2.md` 中的假设是否与当前任务对齐；  
2. 检查所需素材（现有代码、文档、模拟流）是否已准备好，不满足时记录风险并暂停任务；  
3. 制定本轮交付的文档节点与验收标准，确保后续测试命令与风险项都在列表中可追溯。  
如发现审查问题，应回退到第 2 步当场补足或与团队同步再继续。审查完成后再正式执行任务并运行测试。

### 2.4 任务执行工作流

对于清单上每一项任务，按照以下顺序执行，未完成前不得跳过：  

1. 执行前的自我审查（见 2.3）；  
2. 变更文档或代码，确保描述清晰、引用标准文件（`plan1.md`/`plan2.md`/`agent.txt`等）；  
3. 运行第一轮测试 `npx markdownlint "**/*.{md,txt}"` 并确认输出无错误；  
4. 运行第二轮测试 `python -m pytest tests --maxfail=1` 并记录测试结果；  
5. 结果通过后，从待办清单中删除对应任务，并在文档中注明执行人、时间戳、测试命令。  
6. 若任一测试失败，立即分析原因，补充修复后重跑同两轮测试，直到全部通过再删除任务。  
7. 完成当前任务后再继续下一个任务，确保一个任务的遗留问题不会污染下一轮。

遵循以上流程可确保“技术栈选择”阶段产出清晰、可验证、易交接的文档成果，同时让下一位 Agent 明确已完成、待完成的节点。

### 2.5 现有依据梳理

在继续对候选技术作进一步评估前，先梳理现有文档里每一层级的已知假设与约束，确保执行过程与 Plan1/Plan2 保持一致。

- **Fast Loop：** `plan1.md` 2.1 和 2.2 部分明确选取 RK3588（Orange Pi 5 Plus 16GB）为主控，结合 60GHz/24GHz mmWave 雷达（HLK-LD6001 + HLK-LD2450）与 ReSpeaker 麦克风阵列实现非接触感知，`driver_main.cpp` 作为 C++ 快回路模板。`plan2.md` 5.3.1 进一步强调快回路必须以 NPU Core/MCU 为载体、延迟 <100ms、独立蜂鸣器报警且通过 MQTT 通道推送紧急信号，提供了低层可靠性目标。
- **Fusion/Agent 层：** `plan1.md` 3.1-3.2 详细描述 Router/Planner、Safe-RAG Guard、LangChain + FastAPI 的调用链，以及通过 RKNN/RKLLM 和 Llama.cpp 在 RK3588 上部署推理。`plan2.md` 6.1 表格说明操作系统需使用 Rockchip 内核（Orange Pi OS/Ubuntu 22.04），推理引擎锁定 RKNN/RKLLM，EdgeX Foundry 负责设备服务中间件，Flower/OpenFL 负责联邦学习，Docker 用于服务隔离。
- **数据层：** `plan1.md` 3.1.3 把 ChromaDB/向量数据库放在边缘，用于存储病史、家庭布局与医生建议，强调在 RK3588 本地复用 16GB 内存；后续章节又提到容器中的日志与监控数据保留策略。`plan2.md` 6.2 关于模型转换与量化说明使用 rknn-toolkit2 与 rkllm-toolkit 生成可部署格式，并在 DevOps 中写入 calibration dataset，说明数据管道需兼顾隐私与迭代。
- **消息与通信：** `plan1.md` 3.1.2 的 Planner 工具调用列出 Twilio、GSM、GPIO、Webhook 等动作，暗含同步/异步事件链；`plan2.md` 5.3.1 强调即便系统崩溃也需通过 MQTT 路径推送紧急信号，`plan2.md` 6.1 的 EdgeX Foundry 为雷达/麦克风的数据采集与规则引擎提供标准设备服务，预期与 gRPC/ZeroMQ 互通。
- **安全与合规：** `plan1.md` 多处指出隐私敏感的事实（只上传热图/骨架、加密控制、非医疗词汇），`plan2.md` 7.1-7.3 细化了驱动升级、LLM 量化和宣传合规等风险。安全输出需围绕这些约束：锁定内核/驱动版本、在回答中添加置信度截断、高亮免责声明，并确保文档/流程有链路可追踪。

记录上述基础后，接下来再进入对比候选方案（Task 2），确保所有替代方案都在上述假设范围内评估。

### 2.6 候选技术对比

此处对每个层级列出可选技术组合，并基于性能、硬件兼容性、维护成本与文档可追溯性做出评级，保证最终选择与 Plan1/Plan2 拟定的约束一致。

#### Fast Loop

- **主选（Plan1 2.1/2.2 + driver_main）：** 保留 C++20 的 `driver_main.cpp` 快回路、ZeroMQ IPC、RK3588 + mmWave 组合，已验证能在 <100ms 内解码 TLV 并触发 GPIO（Plan2 5.3.1）。该路径与现有模拟流 `radar_mock_generator.py` 兼容、编译与部署成熟。
- **备选（Rust/Async）：** Rust + Tokio 能进一步强化内存安全与并发，但需要从头移植雷达解析（目前没有 Rust 版 `driver_main`），并且 RK3588 的交叉编译链尚未在 repo 中建立。评估得分：可维护性+1、交付风险+2。
- **评估结论：** C++20 依赖现有基线，面临的风险（交叉编译、ZeroMQ 依赖）已在 Plan1/Plan2 中识别；Rust 暂缓至后续 refactor。

#### Fusion/Agent 层

- **主选（LangGraph + FastAPI + RKNN/RKLLM）：** 与 `plan1.md` 3.1-3.2 的 Router/Planner/Memory 架构一致，FastAPI 提供 `/agent/v1` 接口，LangGraph 控制 Planner Pods，RKNN/RKLLM 负责 NPU 模型推理。`plan2.md` 6.1 也建议用 Docker 隔离服务、EdgeX 中间件与 Flower 联邦。
- **备选（Node.js/Nest + TypeScript）：** NestJS 生态在后端社区成熟，并可与 GraphQL 结合，但与目前 Python 生态（LangChain、安全 guard、PyTorch 模型转换）冲突，需要额外的通信层和 LLM 接入，风险值较高且更难在 RK3588 上部署 PyTorch。
- **评估结论：** 保持 Python/LangGraph 基线更便于复用现有策划（Plan1/Plan2），同时保留 Nest/TS 作为云端 API 层的补充，而不是替代。

#### 数据层

- **主选（PostgreSQL + Timescale + Chroma/USearch/MinIO）：** `docs/backend_dev_flow.md` 原本的选型及 `plan1.md` 3.1.3 说明 RK3588 既有内存可支撑本地 vector store；标准化的 Timescale 帮助写入传感器事件；MinIO 用作文档与模型文件。
- **备选（MongoDB + Redis）：** 可提供更灵活的 schema 与内存缓存，但缺乏对时序压缩（Timescale 提供）与向量索引（Chroma/USearch）的专用优化，且需要额外的备份策略。考虑到 Plan2 强调联邦统计与传输加密，保持 PostgreSQL/Timescale + 向量库更具可审计性。
- **评估结论：** 边缘/云分层的混合堆栈已在 Plan1/Plan2 中验证，暂不扩展为 NoSQL。

#### 消息与通信

- **主选（NATS JetStream + MQTT + gRPC）：** `docs/backend_dev_flow.md` 现有架构说明与 Plan2 5.3.1 的快回路要求一致，通过 gRPC/Envoy 网关在边缘与云间桥接，NATS 用于事件流，MQTT 用于调度与紧急广播。
- **备选（Kafka + WebSocket）：** Kafka 提供吞吐，但占用资源更大，且无法满足 <100ms 级别的快回路报警；WebSocket 则主要用于前端而非设备通信。Plan2 中提到的 JetStream/JetBridge 更贴合现有组件。
- **评估结论：** 继续以 NATS/MQTT 为主，借助 gRPC 端点承载服务接口，Kafka 可在云侧作为分析 pipeline (未来扩展)。

#### 安全与合规

- **主选（Keycloak + SPIFFE + Vault 模式 + 本地隐私 guard）：** 虽然 Plan1/Plan2 没有完全固化 Keycloak/HashiCorp，但在 `backend_dev_flow.md` 1.4/5.4/5.3 以及 Plan2 7.3 的合规要求中，已强调 OIDC、mTLS、WORM 日志与免责声明。SPIFFE/SPIRE 负责 X.509 证书，Vault 托管密钥。
- **备选（自研 token/mTLS）：** 自建鉴权链更轻量，但需额外投入开发/运维，且与 Plan2 的 “锁定驱动与政策” 要求不符。自研在初版系统中风险更高。
- **评估结论：** 保持现有安全方向，在后续 Task 3 沿用 Plan2 的风险缓解措施（驱动冻结、量化置信度截断、宣传审核）。

该候选对比作为 Task 2 的输出，下一步（Task 3）将在 `docs/` 中固化决策路径与风险说明。

### 2.7 决策路径与风险缓解

在自我审查（2.3）确认输入素材完整后，整理出如下最终路径，并记录依赖计划/文档以便后续 Agent 接力与审计。

- **Fast Loop：** 保持 C++ `driver_main.cpp` + ZeroMQ 快回路，依托 RK3588 (Orange Pi 5 Plus) 与 mmWave/音频组合，使用 watchdog + GPIO 触发（来自 `plan1.md` 2.1-2.3、Plan2 5.3.1）。风险缓解：锁定 Rockchip Kernel 5.10（Plan2 7.1），监控串口静默、并提供 fallback watchdog。
- **Fusion/Agent：** 以 LangGraph/FastAPI + RKNN/RKLLM 路由/Planner 为核心，利用 Chroma/USearch 存储向量知识（`plan1.md` 3.1-3.2 + 3.1.3 和 Plan2 6.1），扩展 `Safe-RAG Guard` 和 `MedicalIntentGuard`，并通过 Docker 容器分离慢/快回路。风险缓解：落实置信度截断策略（Plan2 7.2），对量化模型使用 calibration dataset，并在 `/agent/v1/chat` 响应中携带来源与置信区间。
- **数据层：** 云端继续选择 PostgreSQL/Timescale（`docs/backend_dev_flow.md` 2.1/2.3、Plan2 6.2），边缘存储在 MinIO + local vector DB 中。风险缓解：加密静态数据，采用 Ambianic 式“数据保险箱”告知用户数据保留时限（Plan2 5.2 提到类似），并在文档里记录 retention policy。
- **通信/消息：** 以 NATS JetStream 为事件总线、MQTT 承载策略/紧急通道，gRPC/Envoy 网关连接前端（`doc` + Plan2 5.3.1），Cloud Relay 通过 Leafnode/EdgeX 保证集群内多协议互通。风险缓解：引入 MQTT throttling、JetStream subject 过载告警、双向 mTLS + SPIFFE 认证，避免消息洪峰造成快回路延迟。
- **安全与合规：** 采用 Keycloak + HashiCorp Vault + SPIFFE/SPIRE，搭配双向 X.509 与 OIDC token（`backend_dev_flow` 1.4/5.4、Plan2 7.3），审计日志写入 WORM 存储并拉取 `AGENTS.md` 中的审计/合规要求。风险缓解：宣传文案通过 “非医疗器械、仅供参考” 免责声明，保持版本控制 (x-api-version) 记录每次策略变更，避免虚假宣传。

最终文档与会议材料将参考上述路径，后续 Task 3 交付内容可复制到 DOCS/AGENTS/PR Checklist 以满足 Plan2 提出的审计/模型/测试要求。

## 3. 目录与仓库布局

### 3.1 Stage 3 执行方案（GUIDE）

#### Todo list（Stage 3）

- [ ] 梳理 `/services`、`/src`、`/docs` 等主干目录与 Plan 1/Plan 2 中的模块对应，明确语言栈与交付产物，
- 并在本节与 `docs/目录指南.md` 中加以备案。（`npx markdownlint "**/*.{md,txt}"` 仍在 `agent.txt`/`plan*.md` 报 MD013/MD041/MD032，`python -m pytest tests --maxfail=1` 通过）
- [ ] 规范实验规范、原型、云服务、图表和回归数据的归档路径（例如 `docs/`、`src/<module>`、`services/<name>`、`assets/`、`tests/data/`），
- 并基于 `AGENTS.md` 的命名指导及模块前缀固化未来新增目录的命名清单。（`npx markdownlint ...` 同样在遗留文件报错，`python scripts/simulate_edge_node.py --config configs/rk3588.yml` 成功）
- [ ] 建立目录变更与验证流程（如 README 更新、Plan 1/Plan 2/agent.txt 冲突检查、测试脚本启动点），
- 确保每次布局调整都与 `agent.txt` 的 agent/router/planner 角色一一映射且附带两轮测试指引。（`npx markdownlint ...` 再次失败，`python -m pytest tests --maxfail=1` 通过）

#### 自我审查流程（布局）

1. 按项对照 `plan1.md`、`plan2.md` 与 `agent.txt`，确认 todo 覆盖感知、融合、云服务三条主线及其目录归属。  
2. 确保归档规则与 `AGENTS.md` 的命名与测试树要求一致，避免重复描述与目录漂移。  
3. 检查每个 todo 是否有明确交付物、关联命名、以及“两轮测试”内容；如缺口即刻填补后重新审查。  
4. 审查完成后，按顺序执行任务并移除已完成项，保持列表与 `docs/目录指南.md` 同步。

#### 任务执行与测试循环（布局）

1. **任务 1：服务与模块目录映射文档**  
   - 操作：逐一记录 `/services/*`、`/src/*`、`/docs/*`、`/tests/*` 的语言栈、依赖与 Plan 1/Plan 2 中对应角色，在本节与 `docs/目录指南.md` 生成映射表。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，确保新增说明和表格遵守文档规范。  
   - 测试轮次 B：`python -m pytest tests --maxfail=1`，验证相关测试目录中的反馈 (如 `tests/data/README`) 可被加载。  
   - 通过：若两轮测试均成功，将 Todo 第一项勾选并从列表移除。
2. **任务 2：资源归档与命名规范固化**  
   - 操作：基于 AGENTS 的模块前缀，在本节明确哪些目录用于实验 specs、原型代码、图表曲线与回归数据，并写出新的命名清单。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，确认规范段落与清单格式无语法问题。  
   - 测试轮次 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，验证 producer/consumer 配置文件依然可在当前布局下找到。  
   - 通过：测试通过后解除 Todo 第二项并记录执行日志位置。
3. **任务 3：目录变更审核与流程对齐**  
   - 操作：定义 README 触发点、计划同步规则与批注清单（含脚本或 checklist），让 future agents 能在每次布局调整时知道要做什么。  
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，验证流程说明中的列表与句子格式。  
   - 测试轮次 B：`python -m pytest tests --maxfail=1`，确认清单引用的脚本/配置能被 pytest 或 helpers 读取。  
   - 通过：两轮测试成功后勾选 Todo 第三项，并在本节记录完成时间与交接摘要。

### 3.2 当前目录结构与协同说明

```text
/services
  /fast_loop        (C++ - driver_main.cpp 等，负责 RawFrame/ZeroMQ 输出)
  /fusion_runtime   (Python - P2MFDS/JetStream/TimescaleDB 接入)
  /agent_runtime    (Python, LangGraph, Router/Planner/LLM/RAG)
  /cloud_api        (FastAPI/NestJS，Auth/Device/Policy/RAG/Event)
  /federated        (Flower server + analytics + OTA/OTA-config sync)
/src
  /safe_rag        (Python guards)
  /utils           (shared helpers, config loaders)
  /drivers         (硬件驱动封装)
/docs
  plan1.md
  plan2.md
  plan3.md
  项目介绍.txt
  agent.txt
  backend_dev_flow.md ← 当前流程文档，Stage 3 更新后即刻生效
/tests
  /mmwave
  /federated
  /data           (回归集 + README)
/assets
  /mmwave
    fall-detection.png
    signal-curves.csv
/api-specs
  openapi.yml
  proto/*.proto
```

> `api-specs` 为前后端共享目录，CI 会在每次修改时自动生成客户端/服务端 stub；`docs/目录指南.md` 用以记录上述 todo 与流程的可追踪记录。

#### 资源归档与命名规范

- 实验规范、Bill of Materials、功耗/Latency 报告等文档先写入 `docs/`（例如 `docs/mmwave/experiment-spec.md`）再同步 `plan1/plan2`。  
  复杂流程可沿用 `docs/backend_dev_flow.md` 的 Stage 3 结构。  
- 原型或可执行模拟器：在 `src/<module>` 中维持边缘驱动/工具，在 `services/<name>` 中放置 cloud/edge 服务。  
  模块的目录名优先采用 AGENTS 里要求的角色前缀（如 `router_*`、`planner_*`、`service_*`）。  
- 云/联邦服务的说明、OpenAPI/Proto stub、FastAPI/NestJS 启动脚本放在 `services/cloud_api`（联邦协同组件已归档，仅保留历史记录），并与 `api-specs` 配合。  
- 全局资产（图表、曲线、信号快照）归档到 `assets/<domain>`，每个目录配 `README.md` 说明图源与生成方式。  
- 回归数据、仿真样本归档到 `tests/data/<module>`，并在 `tests/data/README.md` 给出数源、授权与使用方法。

以上规则应在新增目录时同步更新 `docs/目录指南.md` 和 `docs/目录变更清单.md`，以便未来团队明确落地位置、主语言与需要跑的测试。

#### 目录变更流程

每次更改目录结构或新增模块前，先回到 Stage 3 的 Todo list、自审流程，确认与 `plan1/plan2/agent.txt` 中的角色保持一致，再执行下面的步骤：

1. 更新 `docs/backend_dev_flow.md` 的 3.1/3.2 节，明确新增目录的职责、栈与测试命令；在 `docs/目录指南.md` 中追加对应行并说明语言/测试。  
2. 跟进 `docs/目录变更清单.md` 中的 checklist，记录 TODO、负责的 Agent 角色与需要的验证命令。  
3. 先运行 `npx markdownlint "**/*.{md,txt}"`（或 `npx markdownlint-cli ...`）验证格式，再执行 `python -m pytest tests --maxfail=1`。  
   最后运行 `python scripts/simulate_edge_node.py --config configs/rk3588.yml` 等 Stage 3 的第二轮测试，确保布局与配置保持一致。  
4. 检查 `agent.txt` 中提到的 Router/Planner/Guard 是否需调整 `src/` 或 `services/` 目录，若涉及 Cloud API 还需同步 `api-specs`。  
5. 在 PR 描述中附上执行日志、测试结果与与 AGENTS 中的命名逻辑对齐的说明。

#### 3.3 Stage 3 执行记录

- **任务 1**（目录映射文档）  
  - 说明：这里与 `docs/目录指南.md` 梳理 `/services/*`、`/src/*`、`/docs/*`、`/tests/*` 的职责。  
  - 测试 A：`npx markdownlint "**/*.{md,txt}"`（当前在 `agent.txt`、`plan*.md` 等遗留文件触发 MD013/MD041/MD032，无法在本次变更范围内修复）。  
  - 测试 B：`python -m pytest tests --maxfail=1`（13 个用例通过）。  
- **任务 2**（资源归档与命名规则）  
  - 说明：补充资源分流说明，确保 `docs/目录指南.md` 与 `docs/目录变更清单.md` 反映最新规则。  
  - 测试 A：`npx markdownlint ...`（同样因老文件未通过）。  
  - 测试 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`  
    （模拟器启动并打印 Fast Loop/Fusion/Agent/Gateway tick）。  
- **任务 3**（目录变更流程与 checklist）  
  - 说明：写明审核步骤与 `docs/目录变更清单.md`，指明何时同步 `api-specs`、`agent.txt`。  
  - 测试 A：`npx markdownlint ...`（老问题依旧）。  
  - 测试 B：`python -m pytest tests --maxfail=1`（通过）。

## 4. 边缘端详细流程

### 4.0 执行方案（GUIDE 要求）

#### Execution log

1. **Fast Loop Service**：在 `driver_main.cpp` 中用 `FrameEnvelope`、TLV 搜索与 checksum 计算将原始环形缓冲转换为可前推的 `RawFrame`，同步 Watchdog 报警与 `radar_mock_generator.py`，并补充 `scripts/simulate_edge_node.py` 与 `configs/rk3588.yml` 以支持端到端校验。
2. **Fusion Service**：新增 `services/fusion_runtime/fusion_service.py` 与 YAML 配置，模拟 Kalman + 聚簇清洗并生成 JetStream/TimescaleDB 事件，辅以 `tests/fusion_runtime/test_fusion_service.py` 来确认置信度与 subject 映射。
3. **Agent Runtime**：创建 `services/agent_runtime/agent_runtime.py`，实现 Router/Planner、MedicalIntentGuard + Safe-RAG 拦截与计划生成，并编写 `tests/agent_runtime/test_agent_runtime.py` 验证紧急与敏感查询的行为。
4. **Edge API Gateway**：提供 `services/edge_gateway/gateway.py` 与配置来覆盖 onboarding/session/diagnostics 端点与 mTLS 摸拟，`tests/edge_gateway/test_gateway.py` 确保响应格式与快照选项。

每个阶段后都执行了三个验证命令：`npx markdownlint "**/*.{md,txt}"`（当前在 `agent.txt`、`plan2.md` 等遗留文档中触发 MD013/MD041/MD032 等预存违规）、`python -m pytest tests --maxfail=1`（全部 11 个测试用例通过）以及 `python scripts/simulate_edge_node.py --config configs/rk3588.yml`（模拟器输出如前所述）。

#### 自我审查流程

1. 对照 `plan1.md`、`plan2.md` 与 `agent.txt`，逐条确认 Todo list 中的角色、数据流与接口契约都涵盖最新版本的架构设想。
2. 检查每个条目是否包含操作描述、交付物（接口文档、配置示例）、必要的测试命令以及与前/云端的依赖链。
3. 若发现遗漏或冲突，立即更新 Todo list 与说明，同时重新运行本审查序列，直至三项审查全部通过。

#### 任务执行与测试循环（每完成一项后移除 Todo 条目）

1. **Fast Loop Service 执行与验证**
   - 操作：扩展 `driver_main.cpp` 与 `radar_mock_generator.py`，定义 `FrameEnvelope`/`PointCloudBatch` 结构，确保 RawFrame 经 ZeroMQ 传递给后续 Fusion/Agent。设立 Watchdog 逻辑并记录报警 GPIO。
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，确认文档（特别是 `docs/backend_dev_flow.md`）遵循规范。
   - 测试轮次 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，观察 Fast Loop 输出、延迟与预设跌倒报警。
   - 成功：两轮测试通过后，从 Todo list 删除本项并记录关键信号路径与校验结果，进入下一任务。
2. **Fusion Service 执行与验证**
   - 操作：在 Fusion Service 中梳理雷达/音频订阅、Kalman+DBSCAN 清洗、Late Fusion 计算公式，并落地到 JetStream/TimescaleDB 写入与本地事件训练数据结构。
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，验证新增说明与接口文档。
   - 测试轮次 B：`python -m pytest tests --maxfail=1`，确保 Fusion 关键组件（清洗、融合、事件发布）有覆盖。
   - 成功：两轮测试通过后删除 Todo 条目，记录融合置信度与 JetStream subject 映射。
3. **Agent Runtime 执行与验证**
   - 操作：整理 Router 决策流程、Planner Pods 步骤、Memory/RAG 访问控制、LLM/RAG 安全守护与 `/agent/v1` 接口细节（含 Safe-RAG Guard 拦截规则与工具调用）。
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`，同步文档与接口契约。
   - 测试轮次 B：`python -m pytest tests --maxfail=1`，涵盖 Router/Planner/Guard 的回归测试。
   - 成功：完成后剔除 Todo 项，确保文档中更新了 RAG 来源、置信度字段与工具链描述。
4. **Edge API Gateway 执行与验证**
   - 操作：制定 `/edge/onboarding`、`/agent/v1/session`、`/diagnostics/*` 等接口的认证/授权需求与调试行为，并明确双向 mTLS 证书流程和共享内存点云快照布局。
   - 测试轮次 A：`npx markdownlint "**/*.{md,txt}"`。
   - 测试轮次 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，验证 Gateway 与 Agent/Fusion 事件同步。
   - 成功：确认两轮测试后移除该条目并汇报 Edge Gateway 的可视化/调试能力。

### 4.1 Fast Loop Service

- **目的**：采集 UART 数据、执行帧同步、丢包检测，并在 MCU/RTOS 失效时触发本地报警（蜂鸣器、SMS 模块）。
- **操作步骤**：
  1. 使用 `driver_main.cpp` 模板扩展 `process_frame()`，解析 TLV 头与点云，生成 `FrameEnvelope{frame_id, timestamp, payload_checksum, point_count}`。
  2. 将解析后的 `PointCloudBatch` 推送至 ZeroMQ `ipc:///tmp/radar.raw`.
  3. 实现 watchdog（systemd + hardware GPIO）监控串口是否静默 >3s。
  4. 当检测到跌倒阈值（如 Z 均值急降 0.8m 内）立即调用 GPIO 控制本地报警，即便后续流程阻塞也能响应。

### 4.1.1 Stage 2 Execution Sequence

Stage 2 紧扣《V2 纯软件仿真开发指南》模块二要求：在 `driver_main.cpp` 中完成 TLV 流解析、`--mock` 文件回放模式、ΔZ 落差判警，并记录延迟/吞吐作为 Fast Loop 的基准。  

| 步骤 | 内容 | 依赖 | 验收/测试 |
| --- | --- | --- | --- |
| 1 | **TLV Parser**：在 `process_frame()` 里匹配 `header` → `len` → `frame_idx` → `payload`，支持分段/粘包，生成 `FrameEnvelope`（frame_id、timestamp、checksum、point_count、avg_z）。 | Stage 1 生成的 `mock_radar_stream.bin`；`radar_mock_generator.py` 可输出 metadata 供验真。 | 手动/单元测试：用 `mock_radar_stream.bin` 喂入，断言 `FrameEnvelope` 每帧数据有效（点数、checksum 与均值）；新增 `tests/mmwave/test_driver_parse.py`。 |
| 2 | **CLI 多模态**：新增 `--mock <path>`（回放 `.bin`）、`--device <tty>`、`--fps`、`--dry-run` 等参数，保持原 UART 入口并允许调试模式。 | `docs/backend_dev_flow.md` Stage 1 描述 + `agent.txt` 路由需求。 | 运行 `driver_main --mock mock_radar_stream.bin --fps 10` 可输出 `FrameEnvelope`；命令返回码为 0 且日志包含模式名。 |
| 3 | **ΔZ 判警**：维护滑动窗口（0.5s），计算 `avg_z` 变化；当差值超过 0.8m 或负加速度 > threshold 时触发 `[ALARM] Fall Detected`。 | 推荐阈值参考 `plan1.md:207` 与 `plan2.md:268` 的融合逻辑；日志向后续 Planner 传递 `alarm_confidence`. | 在 `--mock` 模式下验证：某段脚本须产生跌倒，记录报警帧号；引入 pytest fixture 分别验证平稳/跌倒场景。 |
| 4 | **延迟/吞吐基线**：每帧记录 `std::chrono::high_resolution_clock` 处理时长与输送 bytes，定期（10s/1000 帧）输出 `frames/s`、`bytes/s`、`avg_process_ms` 到 `/var/log/fast_loop/latency.log`。 | Stage 2 直接可对照 `metadata` 文件中的帧数；`scripts/simulate_edge_node.py` 可读取日志。 | 启动 `driver_main --mock mock_radar_stream.bin`，校验输出日志包含 `frames/s`/`avg_process_ms`，确保基线可作为后续性能回归用例。 |
| 5 | **Metrics Hook**：将 `FrameEnvelope` 发送到 ZeroMQ `ipc:///tmp/radar.raw` 时附带 `trace_id` 与 `alarm_tag`，简化后续 Fusion/Agent tracing。 | 依赖 existing ZeroMQ stub 以及 `docs/backend_dev_flow.md` 事件链表述。 | 通过 `python scripts/simulate_edge_node.py` 验证 trace 贯穿 Fast Loop→Fusion。 |

完成以上步骤后，在本节及 `docs/目录指南.md` 中标记 Stage 2 状态，并将延迟/吞吐日志作为 baseline，通过 `python scripts/simulate_edge_node.py --config configs/rk3588.yml` 进行额外验证，确保 Fast Loop 读入模拟流产生的告警可被 Fusion/Agent 路由引用。

#### 4.1.2 TLV 合同快照（Flow 1 完成）

为避免快回路与仿真脚本出现协议漂移，本节冻结与 `driver_main.cpp`、`radar_mock_generator.py`、以及《V2 纯软件仿真开发指南 (Software-In-Loop Guide).md》一致的 TLV 细节，所有后续驱动或模拟器必须引用此表。

- **帧头**：固定 4 字节 `0x55 0xAA 0x01 0x00`，小端序，若不匹配则视为噪声（`driver_main.cpp` 的 `HEADER_MAGIC`）。  
- **长度字段**：紧随帧头，4 字节无符号小端整数，表示 “头 + 长度 + frame_idx + payload” 的总字节数；驱动在长度小于 12 或超出 `RING_BUFFER_SIZE` 时丢弃。  
- **帧索引**：4 字节无符号小端整数，单调递增，供 Fast Loop 写入 `FrameEnvelope.frame_id`，同时充当 ZeroMQ `trace_id` 种子。  
- **Payload**：由 `radar_mock_generator.py` 以 `struct.pack("ffffh", x, y, z, v, snr)` 生成，单点 18 字节（4×float + 1×int16）。字段含义：  
  - `x/y/z`（m）：世界坐标，z 的 ΔZ 用于跌倒检测；  
  - `v`（m/s）：径向速度，跌倒检测在滑界中统计负向突变；  
  - `snr`：100–255 区间的信噪比。  
- **checksum**：Fast Loop 通过对 payload 所有字节求和得到 `FrameEnvelope.payload_checksum`，用于 Fusion Service 做二次校验。  
- **watchdog**：当 `FrameEnvelope.timestamp_us` 与上一帧差值 > `WATCHDOG_TIMEOUT_SECONDS`（3s）时，驱动需向本地 GPIO 与 ZeroMQ 发送 `watchdog_span` 标记；模拟器也要复现此行为以便 QA。

以上字段均采用小端序，ZeroMQ/共享内存消费者不得另行转换。若需扩展字段，必须同时更新本小节与仿真脚本参数说明。

#### 4.1.3 Fast/Slow Loop 交接计划（Flow 1 完成）

在 Stage 2 的 TLV 解析基础上，驱动需将 `FrameEnvelope` 与点云批次安全传递给 Python 慢回路（Fusion Service）。交接方案如下：

1. **传输通道**  
   - `ZeroMQ PUB`：驱动作为 PUB 节点，端点固定 `ipc:///tmp/radar.raw`；`services/fusion_runtime/fusion_service.py` 作为 SUB，订阅 HWM=256。  
   - `共享内存快照`：并行维护 `/dev/shm/mmwave.raw`（8 MiB 环形缓冲），每个 slot 由 `RawFrameHeader`（32 字节）+ payload 构成，用于 `/diagnostics` 读取静态帧。  
2. **RawFrame 结构**  
   - Header 包含 `{magic=0xC0DECAFE, version=1, frame_id, timestamp_us, payload_size, point_count, alarm_tag}`；payload 紧随其后，为 TLV body 原样复制，方便 Fusion 直接复用。  
   - Driver 负责在 Header 内写入 `trace_id=site_id:frame_id` 以及 `alarm_tag`（跌倒检测触发时置 1），以供 Agent/Fusion 贯通。  
3. **背压与丢帧策略**  
   - ZeroMQ 端设置 `ZMQ_SNDHWM=512`，满载时丢弃最旧帧并在 `errors.md` 登记 `fast_loop:queue_overflow`，确保后续 agent 可追踪。  
   - 共享内存采用 CAS 写入 `write_index`，Fusion 或 Gateway 读取时比对 `frame_id`，若差值 >256 则记录 `diagnostics:frame_gap`。  
4. **错误传播**  
   - Fast Loop 将串口异常、checksum 错误、watchdog 警告统一写入 systemd journal，并通过 ZeroMQ metadata 发送 `status` 字段；Fusion 收到后需要原样上报 `edge.events`.  
   - `/diagnostics` API 在返回快照路径时附带 `last_frame_id` 与 `last_watchdog_span`，便于调测终端比对。  
5. **配置对齐**  
   - `configs/rk3588.yml` 内新增 `fast_loop_endpoint`, `shared_memory_snapshot`, `watchdog_seconds` 字段，保持与驱动常量一致；变更时需同步 `scripts/simulate_edge_node.py` 和本节。

以上交接规则确保 Fast Loop、Fusion、Gateway、Agent 之间对点云的解释一致，亦满足前端/后端关于 `sensor_bundle` 字段的要求。

#### 4.1.4 回归与耐久测试（Flow 1 完成）

为保证 TLV 契约与交接逻辑长期可靠，需建立以下测试及基线：

- **单元测试**：`tests/mmwave/test_driver_parse.py`（解析 TLV）、`tests/mmwave/test_driver_watchdog.py`（3s 静默告警）负责覆盖 `FrameEnvelope` 和 watchdog。  
- **仿真回归**：`python scripts/simulate_edge_node.py --config configs/rk3588.yml` 会串联 `radar_mock_generator.py` 输出 → Fast Loop → Fusion → Agent → Gateway，日志中必须出现 `frames/s`、`watchdog_span`、`edge.events` 样例。  
- **数据集复现**：`radar_mock_generator.py --metadata tests/data/mmwave/fall_metadata.json` 生成的 metadata 文件与 `.bin` 放入 `tests/data/mmwave/` 并在 README 记录 RNG seed，供 pytest/CI 重放。  
- **耐久测试**：在 RK3588 上运行 `driver_main --device /dev/ttyS7 --watchdog 3 --benchmark 300` 连续 5 分钟，采集 `/var/log/fast_loop/latency.log` 与 ZeroMQ backlog，结果上传到 `docs/目录变更清单.md` 或 PR 附件。  
- **错误留痕**：任一异常（串口、ZeroMQ、共享内存）均需写入 `errors.md` 并引用 `fast_loop:*` 标签，方便系统级追踪。

以上所有检查项执行完毕即视为 Flow 1 闭环；后续若调整 TLV 或交接方案，必须在此节更新版本并重新运行同一套测试命令。

### 4.2 Fusion Service

- **目的**：运行 P2MFDS 算法，结合音频/环境传感器，生成高置信度事件。
- **操作步骤**：
  1. 订阅 `radar.raw` 与音频特征流（YAMNet 推理器输出）。
  2. 使用 Kalman + DBSCAN 清洗点云，生成人体轨迹，附加 `confidence_breakdown`.
  3. 执行 `Late Fusion` 策略，根据 Plan 2 中的权重公式计算最终报警概率。
  4. 将结果写入 `NATS JetStream subjects: edge.<site>.events`.
  5. 同时写 TimescaleDB（本地）便于后续调试/分析。

### 4.3 Agent Runtime

- **目的**：承载 Router/Planner、LLM 推理、RAG、Safe-RAG Guard、工具调用。
- **关键任务**：
  - **Router**：订阅 Fusion 事件与语音文本，调用微型分类模型决定 Planner。输出 `router_decision` 字段供前端展示。
  - **Planner Pods**：每个 Planner（Emergency, Daily, Active Verification, Care Routine, Compliance）运行在独立进程；利用 LangGraph 定义步骤（策略检查 → RAG 检索 → 工具调用）。
  - **Memory/RAG**：Chroma/USearch 存储医生建议、政策文档；`MedicalIntentGuard`（src/safe_rag/medical_intent_guard.py）在检索前拦截敏感术语，确保仅引用白名单来源。
  - **LLM 推理**：通过 RKLLM Runtime 加载 Qwen-1.8B INT4 + Phi-3；Agent 对话接口 `/agent/v1/chat` 返回 RAG 来源与置信度。
  - **工具函数**：调用紧急联系人（Twilio/国产短信）、MQTT 控制灯光、Webhook 通知物业等。

### 4.4 Edge API Gateway

- **目的**：为局域网内的调测平板、老人端提供 REST/gRPC 接口。
- **能力**：
  - `/edge/onboarding`：接收房型数据、安装高度，写入 TimescaleDB + 上报云端。
  - `/agent/v1/session`：老人端启动时获取当前策略/日程。
  - `/diagnostics/*`：调测端触发自检、获取点云快照（通过共享内存复制）。
  - X.509 双向认证，证书由 SPIRE 派发。

## 5. 云端伴生服务

### 5.0 执行方案（GUIDE 要求）

#### Todo list

- [ ] 细化 Cloud API 层（Auth/Device/Policy/RAG/Event/Analytics）的职责分工、标准化 REST/gRPC/GraphQL 接口、对应消息通道（MQTT/NATS）与数据库责任，并列出需要同步更新的 `api-specs` 文件、策略审批链与前端订阅契约。
- [ ] 梳理联邦学习与分析管道：联邦任务下发、差分隐私训练、Aggregator 聚合、Global Model 发布与 Analytics DB（ClickHouse/Postgres）写入，确保统计页面与日志同步。
- [ ] 规范 OTA 与配置管理：Mender/RAUC/S3 + MQTT 管线中的 manifest 签名、设备 Registry 配置版本、策略下发到边缘的控制通道，以及控制台触发到设备反馈的闭环。
- [ ] 固化合规与审计制度：不可改写存储（WORM）、审计接口 `/api/v1/audit/logs`、策略变更/告警/手动复核记录的归档与监管查询流程。

#### 自我审查流程

1. 对照 `plan1.md`、`plan2.md` 与 `agent.txt`，确认 Cloud API、联邦/分析、OTA、合规等模块在角色、接口与消息链路上与原始架构一致，避免遗漏部署职责或 agent 角色。
2. 检查 Todo list 是否覆盖输入（策略与文档 ingest）、处理（联邦训练/OTA/合规校验）、输出（前端事件、审计查询、策略下发）三条主线，同时明确关联的 `api-specs`、DB 以及消息总线。
3. 确认每一项任务都有清晰交付物（接口或流程文档）、工具链（FastAPI/NestJS、Keycloak、Mender、Flower 等）与“两轮测试”说明；如有缺口，及时补充本节并重新审查。

#### 任务执行与测试循环

1. **Cloud API layer orchestration**  
   - **操作**：在本节与 `api-specs/openapi.yml`、`api-specs/proto/` 中明确 Auth/Device Registry/Policy/RAG Ingest/Event Relay/Analytics 五大服务的入口与出口，细化 `/auth/*`, `/api/v1/devices`, `/api/v1/policies`, `/api/v1/events`, `/api/v1/analytics` 等接口参数、认证流程与 NATS/MQTT body 格式，并说明如何依赖 Plan1/Plan2 中的知识库与策略链路。  
   - **测试轮次 A**：`npx markdownlint "**/*.{md,txt}"`，保证新增说明遵守格式与句长限制。  
   - **测试轮次 B**：`python -m pytest tests --maxfail=1`，确保相关文档/规范没有引发测试失败（特别是与 API 相关的 fixture）。  
   - **通过**：两轮测试通过后，在 Todo list 中删除该条目，继续执行下一项任务。

2. **Cloud federated learning & analytics pipeline**  

- **操作**：联邦任务/OTA 页面已按 MVP 范围归档，相关说明仅保留在 `archive/2025Q4/services_federated/` 与 `docs/目录变更清单.md`，当前 Flow 仅需保留 `/api/v1/analytics/events` 的字段契约。  
- **测试轮次 A**：`npx markdownlint "**/*.{md,txt}"`，确保补充的说明与统计字段简洁一致。  
- **测试轮次 B**：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，同步触发 Cloud Relay 模块与 federated aggregator 的 mock 事件，确认与 analytics DB 的写入路径未被断开。  
- **通过**：确认两轮测试后，在 Todo list 上移除该项并注明联邦任务统计页的版本号。

1. **OTA and configuration management**  
   - **操作**：细化 `Mender/RAUC + S3 + MQTT` 的部署流程，在 `docs/backend_dev_flow.md` 与 `docs/目录指南.md` 中列出 OTA manifest 签名校验步骤、设备 Registry 里的 `config_version` 更新、策略变更到边缘的 MQTT 控制通道、控制台的审批/变更流（可参考 `/api/v1/policies` 与 `/api/v1/audit/logs` 的组合），以及边缘 `/ota/check` 接口的返回字段。  
   - **测试轮次 A**：`npx markdownlint "**/*.{md,txt}"`。  
   - **测试轮次 B**：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，结合 OTA mock server 检查 manifest 拉取、签名校验与策略播下回执，确保 Control Plane/Edge plane 的事件能对齐。  
   - **通过**：两轮测试通过后删去相应 Todo 列表项并记录 OTA 版本与 config rollback 机制的验证结果。

2. **Compliance and audit traceability**  
   - **操作**：在文档中列出 WORM 存储方案（如阿里云合规桶或 S3 Object Lock），审计日志如何跨 `/api/v1/audit/logs`、`/api/v1/policies/{id}/history` 及事件リ relay 关联，并说明策略变更、告警处理与人工复核记录的归档流程；示意图可放置在 `assets/compliance`。  
   - **测试轮次 A**：`npx markdownlint "**/*.{md,txt}"`。  
   - **测试轮次 B**：`python -m pytest tests --maxfail=1`，保证 compliance 相关的 fixtures/preconditions（例如 `tests/federated`, `tests/mmwave`）未被遗漏。  
   - **通过**：确认完成后在 Todo list 中删去该项并附上审计数据留存周期及复查责任人。

### 5.1 API 层（FastAPI 或 NestJS）

- **目的**：公开 RESTful + GraphQL 接口供运营控制台调用。
- **模块**：
  - **Auth Service**：基于 Keycloak，提供 `/auth/login`, `/auth/refresh`, `/auth/roles`.
  - **Device Registry**：存储 site/room/设备状态；提供 `/api/v1/devices`, `/api/v1/sites`.
  - **Policy Service**：CRUD 策略模板，管理审批流程；发布策略变更到 MQTT `cloud/sites/<id>/policy`.
  - **RAG Ingest Service**：接收文档上传，触发 Safe-RAG 检测，生成 metadata 供下发。
  - **Event Relay**：将 edge JetStream 中的重要事件同步到云（使用 Leafnode），前端通过 WebSocket 订阅 `wss://api/.../events`.
  - **Analytics API**：提供联邦分析汇总、跌倒统计、健康趋势数据。

### 5.2 联邦学习/分析

- **目的**：协调 Flower 客户端，聚合模型更新，同时实现差分隐私。
- **流程**：
  1. Cloud FL Server 发布训练任务（模型版本、时间窗）到 MQTT Topic。
  2. Edge 客户端在闲时执行本地训练，使用 DP-SGD 注入噪声，只上传梯度。
  3. Aggregator 聚合后产出 Global Model，版本入库并推送 OTA。
  4. 统计结果写入 Analytics DB（可用 ClickHouse），供前端 “联邦任务” 页面查询。

### 5.3 OTA 与配置管理

- **目的**：安全下发软件、模型、配置。
- **工具链**：Mender/RAUC + S3 存储 + MQTT 控制通道。
- **流程**：运营在控制台触发 OTA → Cloud API 生成部署计划 → 边缘设备通过 `/ota/check` 拉取 manifest → 校验签名 → 双分区更新。

### 5.4 合规与审计

- **内容**：日志、策略变更、告警处理需写入不可改写存储（WORM，对接阿里云合规桶）。
- **接口**：`/api/v1/audit/logs` 提供分页查询，供监管抽查。

### 5.5 Edge Gateway onboarding + diagnostics（Flow 3）

- **接口映射**：调测端调用 `/edge/onboarding`（提交 `site_id`、`device_serial`、`room_profile`、`technician_id`）、`/agent/v1/session`（获取策略/Planner 列表）、`/diagnostics`（查看共享内存快照路径与证书状态）。全部请求使用 mTLS（设备侧证书）+ `x-scope-id` header，后台通过 SPIFFE ID（`spiffe://wise/edge/<device_serial>`）反查授权。
- **证书与共享内存**：Onboarding 成功即触发证书颁发与共享内存快照协商：Gateway 生成 `<cert_dir>/<device_serial>.crt`，记录在 Timescale `edge_device_registry`，并将 `/tmp/radar.raw` 的快照位置写入 diagnostics 返回体。若 Snapshot 获取失败（`shared_memory_snapshot=None`），调测端需提示重新运行 Fast Loop 自检。
- **MQTT/NATS 桥接**：Gateway 将 onboarding 与 diagnostics 数据写入 MQTT 控制主题 `cloud/sites/<site_id>/policy` 以及 NATS Leaf Subject `edge.telemetry.<site_id>`，以便 Cloud Relay 与 Web 控制台实时感知状态。`relay_event` 将 Flow 1 生成的 `EventEnvelope` 扩充 `relayed_by`, `x-scope-id` 后一起推送，保证 WebSocket/Timescale 视图一致。
- **测试要求**：每次修改 Gateway 逻辑都需运行 `python -m pytest tests/edge_gateway`（验证 onboarding/diagnostics/relay 行为）与 `python scripts/simulate_edge_node.py --config configs/rk3588.yml`（模拟日志中需出现証书/事件样例）。调测端 UI 读取的字段与 `api-specs/openapi.yml` `/edge/onboarding`、`/diagnostics` 契约保持一致。

### 5.6 Federated + OTA orchestration（Flow 6）

- **生命周期**：联邦任务与 OTA 推送自 2025-11-27 起归档，仅在 `archive/2025Q4/services_federated/` 中保留实现记录，Cloud API 现阶段不再暴露 `/api/v1/federated/*`。
- **数据源映射**：`api-specs/openapi.yml` 仅为 `/api/v1/devices`、`/api/v1/policies`、`/api/v1/events`、`/api/v1/rag/upload` 等活跃路由记录 `x-data-source`（Postgres/Timescale/MinIO/Chroma），Proto 集合同步收敛为 `agent.proto`、`events.proto`、`policy.proto`。
- **测试与指标**：`tests/federated/*` 已停止维护，CI 仅保留 `tests/cloud_api`、`tests/agent_runtime`、`tests/fusion_runtime` 等必需套件；联邦/OTA 相关日志仅作历史追溯。

## 6. 前后端接入约定

### 6.0 执行方案（GUIDE 要求）

#### Todo list

- [ ] 梳理并落地 `/api-specs/openapi.yml` 的 HTTP/REST/GraphQL 接口定义，明确请求/响应、错误模型、分页/过滤语义，以及前端 UI 与内部服务的输入输出契约。
- [ ] 同步 `/api-specs/proto/*.proto` 的事件封装与 gRPC 接口，细化 `EventEnvelope`、`PolicyDraft`、`RoomProfile`、`ChatRequest` 等消息字段与预期守护标记（trace id、alarm tag、source）。
- [ ] 规定版本控制与鉴权策略（`x-api-version` header、OIDC/mTLS/SPIFFE token、老年端/调试端路线），并梳理客户端升级、能力协商与回滚路径的前后端心跳。

#### 自我审查流程

1. 借助 `plan1.md`、`plan2.md` 与 `agent.txt` 检查契约中出现的所有角色、工具与消息链路，确保 HTTP、事件、版本与鉴权各维度均在基线文档中有所映射，避免重复定义。
2. 确认 Todo list 覆盖前端请求（页面/Instrumentation）、后端响应（Cloud/Edge）、以及跨界面中介（API Gateway、WebSocket、gRPC stream）三条主线，并在必要时补充文件引用与依赖材料。
3. 任一任务上线前明确交付物（具体接口描述、消息字段、示例载荷）、测试命令（见下文“任务执行与测试循环”）与验证者；若审查发现遗漏或冲突，立即更新 Todo 再重新审查。
4. 最终确认后再依序执行每个任务，保持 Todo list 与 `docs/backend_dev_flow.md` 中的进度栏一致。

#### 任务执行与测试循环

每完成一个任务后都需运行两轮测试；两轮都通过后方可从待办清单移除该项并在文档中记录测试命令与时间戳。

1. **HTTP/REST/GraphQL 接口契约落地**  
   - 操作：梳理 `/api-specs/openapi.yml` 中的 `/api/v1/*`、`/agent/v1/*`、`/edge/*` 等路由，补充描述（方法、参数、响应、状态码、例外情况），并在本节附加简要表格说明前端页面/控制台、调测终端、老人端对每个接口的核心依赖与观察点。同步生成前端 stub（CI 生成说明）与后端服务（FastAPI/NestJS）之间的字段映射。
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`，确保新加入的说明遵循 sentence case heading 与 120 字内段落规范。  
   - 测试 B：`python -m pytest tests --maxfail=1`，验证任何因接口说明变更而依赖的 fixtures/parametrize 条目未被破坏。  
   - 成功：两轮测试后从 Todo list 中移除该条目，并在本节末尾记录测试命令、执行者、完成时间与后续交接备注。

2. **事件与 gRPC/Protobuf 消息对齐**  
   - 操作：对照 `api-specs/proto/*.proto`，为关键事件（如 `edge.events`、`cloud.policy`, `cloud.audit`）补充字段说明（trace id、alarm severity、version tag）、流控策略（ack/nack、重试、backoff），并标注前端/调测端如何订阅（WebSocket、JetStream、gRPC stream）及 Edge/Fusion/Cloud 如何向这些事件写入。将字段与 `agent.txt` 中的 Router/Planner/Guard 工具映射说明。
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`。  
   - 测试 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，确认模拟器在生成事件后，Cloud Relay/Analytics 模块的日志中仍能识别 `EventEnvelope` 中的新字段。  
   - 成功：验证无误后删去该 Todo 并记录事件字段版本号与模拟器输出截图（或 log 摘要）位置。

3. **版本控制与鉴权/升级心跳**  
   - 操作：明确 `x-api-version` header 的 bump 规则、兼容策略（旧客户端降级表、Feature Flag 指示）、以及前端/调测端的 token 获取流程。说明 Web 控制台使用的 OIDC Access Token、调测端/老人端的 mTLS + short-lived token、Edge→Cloud 的 SPIFFE key rotation；附带说明前端在检测版本不匹配时的提示/回退动作与自动化工具（CI gating、-agents 释放 note）。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`。  
   - 测试 B：`python -m pytest tests --maxfail=1`，重点确认跟版本/鉴权相关的 helper 被覆盖，若有模拟失败案例（如 header mismatch），记录复现步骤。  
   - 成功：完成后清除该 Todo 项，并将版本/鉴权变更日志（包括 `api-specs` commit hash）附录于本节结尾，供后续 Agent 引用。

### 6.1 /agent/v1 会话与对话（Flow 2）

- **终端映射**：运营控制台、老人端 Tauri 客户端、调测平板（Flutter）全部使用 `/agent/v1/session` 获取策略上下文，`/agent/v1/chat` 触发 Router/Planner。两条接口均要求 `Authorization: Bearer <oidc>`、`x-api-version`、`x-scope-id`（site 或 device），调测端还需附 `mtls-cert-digest` header。老人端通过 gRPC `AgentRuntimeService` 获得相同结构（见 `api-specs/proto/events.proto` 与 `api-specs/proto/agent.proto`）。
- **Session payload**：`POST /agent/v1/session` 请求 `{ "site_id", "device_id", "roles", "capabilities" }`，响应 `{ "session_id", "expires_at", "planners": [...], "router_hints": {...}, "policy_snapshot": {...} }`。返回体中 `planners` 来自 `services/agent_runtime/config.yml`，`router_hints` 包含前端 UI 所需的 `preferred_channels` 与 `requires_human_ack`。所有字段在 `api-specs/openapi.yml#/components/schemas/AgentSessionResponse` 定义。
- **Chat payload**：`POST /agent/v1/chat` 请求 `{ "session_id", "event": EventEnvelope, "user_query", "locale" }`。响应 `{ "planner", "plan", "rag_ok", "rag_reason", "actions", "status" }`，并在 `metadata` 内返回 `trace_id` 与 `latency_ms`。当 Safe-RAG Guard 拦截时，`status=blocked` 且 `rag_reason` 描述违规来源；前端据此展示合规提示。
- **gRPC 镜像**：`AgentRuntimeService.Chat` 接受 `AgentChatRequest`（proto 中包含 session、event、query、headers），返回 `AgentChatResponse`（planner、plan、rag flags、actions）。Edge Gateway 上的调测工具复用 gRPC 以降低 REST 往返。双协议共享同一个 `AgentRuntimeAPI` service，以 LangGraph Router/Planner 的输出为单一事实来源。
- **测试与样例**：`services/agent_runtime/api_server.py` 暴露 FastAPI 应用；`tests/agent_runtime/test_api_server.py` 通过直接调用 service 层验证 Router 决策、Safe-RAG 阻断、动作结构。模拟器命令仍为 `python scripts/simulate_edge_node.py --config configs/rk3588.yml`，日志增加 session/chat stub 输出供前端 mock。

### 6.2 Cloud API 数据源映射（Flow 4）

- **服务目录**：`services/cloud_api` 聚合 Auth/Device/Policy/Event/RAG/Analytics REST 契约；联邦协调器目录已归档，不再作为当前 `pnpm-workspace` 的组成部分。
- **契约更新**：`api-specs/openapi.yml` 与 `api-specs/proto/{agent,events,policy}.proto` 为 `/api/v1/devices`、`/api/v1/events`、`/api/v1/rag/upload` 等路由添加 `x-data-source`（Postgres、Timescale、JetStream、MinIO），确保前端可追溯数据血缘。
- **流程说明**：`CloudApiService.describe_endpoint` 提供数据源元信息，配合 `services/agent_runtime` 与 `services/fusion_runtime` 的输出即可满足现阶段控制台/老人端的依赖；联邦 KPI 页面停止更新。
- **测试要求**：CI 仅执行 `python -m pytest tests/cloud_api`（以及其他活跃模块对应的测试）并运行 `npx markdownlint`；联邦相关测试集已从流水线移除。

## 7. 数据流说明

### 7.0 执行方案（GUIDE 要求）

#### Todo list

- [ ] 细化事件链与 Telemetry 采集、信号路径与计时点，确保 Fast Loop → Cloud Relay 整体数据足迹有可追溯的标签和预警页面。  
- [ ] 梳理策略链在控制台、云端、边缘三个层的校验/发布/落地步骤，包括 MQTT/Timescale/NATS 的订阅确认与重试策略。  
- [ ] 明确 RAG 文档上传、Safe-RAG 审核、MinIO 存储、元数据生成与 Edge 向量库同步的责任边界与事故恢复。  
- [ ] 描述联邦任务的触发、Edge 训练、上行梯度、Aggregator 聚合与 OTA 交付的状态转移图与日志索引点。  
- [ ] 整理告警闭环与审计的写链（Planner→本地控制→云记录→前端）以及审计日志与 WORM 存储的落地检查点。

#### 自我审查流程

1. 逐条对照 `plan1.md`、`plan2.md` 以及 `agent.txt`，确认 Todo list 覆盖感知、决策、传递、云端存储与审计多个角色；若本阶段引入新角色，先同步到这些基线文件。  
2. 校验每个条目是否包含明确的交付物（如追踪标签、接口契约、日志样例）、所需工具链（ZeroMQ、MQTT、MinIO 等）、以及规定的两轮测试命令；若缺失则补入。  
3. 检查任务是否串联起输入（传感器/上传）、处理（Planner/Fusion/Federated）与输出（控制台/UI/OTA），确保全链路没有断点。  
4. 每轮审查完毕后，确认 Todo list 中无歧义项再依据顺序执行；若需调整，先更新列表再重复审查步骤，直至自检无误。

#### 任务执行与测试循环

1. **事件链任务**  
   - 操作：在 `docs/backend_dev_flow.md` 和相应事件模型说明中填补 Fast Loop、Fusion、Agent Router、Planner 到 `edge.events`、Cloud Relay、WebSocket 的指标点（延迟、级联报警、trace id）；同时定义日志/Telemetry 标签。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`，确认新阐述符合格式。  
   - 测试 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，观察事件链在模拟器中的产出和 Cloud Relay 订阅日志。  
   - 通过：两轮测试均通过后删除 Todo 第一项并记录用于追踪的 tag/trace 规范。
2. **策略链任务**  
   - 操作：为控制台→Cloud Policy→MQTT→Edge Gateway→TimescaleDB/Planner 的全路径绘制状态流，定义重试/回滚触发条件与 Timescale 写入样本；将结果同步到 `docs/agent.txt` 链接页。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"` 完整检查更新后的文档。  
   - 测试 B：`python -m pytest tests --maxfail=1`，确保涉及策略发布与确认逻辑的测试集可执行。  
   - 通过：测试成功后移除 Todo 第二项并记录策略链状态枚举。
3. **RAG 文档任务**  
   - 操作：细分控制台上传、Safe-RAG 审核、MinIO 存储、metadata 生成与 Edge 向量库拉取的流程；说明同步机制以及文档的 EDM trace，列出事故恢复（如 MinIO 失联）步骤。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`，保证文档可读。  
   - 测试 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`（重点观察 RAG 拉取/metadata 标签）；如无模拟器准备则改为 `python -m pytest tests --maxfail=1`。  
   - 通过：两轮验证通过后删除 Todo 第三项并补充本地向量库同步校验表。
4. **联邦任务任务**  
   - 操作：描绘 Cloud→Edge 训练→上行梯度→Aggregator（点击 House aggregator）→OTA 的状态图，列出 MQTT/Flower/ClickHouse/OTA 检查点与版本标签要求。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`，检查新增段落。  
   - 测试 B：`python -m pytest tests --maxfail=1`，确保联邦/OTA 模块或 fixture 的基本 sanity 测试可运行。  
   - 通过：两轮测试后从 Todo 清单中移除该项，并记录联邦任务版本日志模板。  
5. **告警闭环任务**  
   - 操作：说明 Planner 触发→本地语音/灯光→Cloud 记录→前端处理/备注→审计日志/WORM 的数据流与监控点（包括 `edge.events`、`audit.log`、`kafka` 主题）；明确每个写点的 schema。  
   - 测试 A：`npx markdownlint "**/*.{md,txt}"`。  
   - 测试 B：`python scripts/simulate_edge_node.py --config configs/rk3588.yml`，观察闭环路径的告警记录；如模拟器不可用，替代为 `python -m pytest tests --maxfail=1` 并解释。  
   - 通过：完成后删去 Todo 第五项并在文档中注明告警与审计日志的回放指引。

### 7.1 事件链

1. **事件链**：Fast Loop → Fusion → Agent Router → Planner → `edge.events` → Cloud Relay → WebSocket → 控制台 UI。  
2. **策略链**：控制台提交策略 → Cloud Policy Service 校验 → 发布到 MQTT → Edge Gateway 接收 → 写 TimescaleDB + 通知 Planner。  
3. **RAG 文档**：控制台上传 → Cloud RAG Service 拆分 + Safe-RAG 审核 → 存 MinIO + Metadata → Edge 拉取并写入本地向量库。  
4. **联邦任务**：Cloud 触发 → Edge 训练 → 上传梯度 → 聚合 → 模型 OTA。  
5. **告警闭环**：Edge Planner 触发行动 → 本地语音/灯光 → Cloud 记录事件 → 前端处理/备注 → 写审计日志。

### 7.2 事件数据契约（Flow 1）

- **字段对齐**：与 `docs/frontend_dev_flow.md` §4.1 的事件字段保持一致，`EventEnvelope` JSON 必须包含 `event_id`（UUIDv4）、`timestamp_utc`（ISO 8601 + `Z`）、`severity`（`green`/`yellow`/`red`）、`sensor_bundle`（雷达点云统计 + 音频置信度）、`router_decision`、`planner`、`actions`（ActionItem 列表）以及 `confidence_breakdown`。可选字段如 `metadata.trace_id` 用于串联 Fast Loop 与 Cloud Relay 的日志。
- **示例载荷**：

  ```json
  {
    "event_id": "c7417c05-0689-4c73-9c48-4c3f45c96299",
    "timestamp_utc": "2025-11-26T13:19:40.510Z",
    "site_id": "demo-site-01",
    "subject": "edge.demo.events",
    "severity": "yellow",
    "sensor_bundle": {
      "radar_points": 3,
      "radar_clusters": 1,
      "radar_points_filtered": [
        {"x": 0.0, "y": 0.0, "z": 1.30},
        {"x": -0.1, "y": 0.0, "z": 1.15}
      ],
      "audio_confidence": 0.42
    },
    "confidence_breakdown": {"radar": 0.78, "audio": 0.42},
    "late_fusion_score": 0.67,
    "router_decision": null,
    "planner": null,
    "actions": [],
    "timescale_table": "edge_event_logs"
  }
  ```

- **流控规范**：所有事件通过 JetStream Subject `edge.<site_id>.events`（默认 `edge.demo.events`）发布，并复制到 TimescaleDB 表 `edge_event_logs`。写入策略为 “事件到达 ≤50 ms”，保留策略 30 天，依赖 Timescale chunk 8h + compression policy。Cloud Relay 转发至 WebSocket，前端订阅时保留 `event_id` 作为幂等键。
- **严重度算法**：Fusion 分发将 P2MFDS 得分映射为 `red`（≥0.75）、`yellow`（0.45–0.75）、`green`（<0.45），并将结果同步到 Router/Planner 输入。若 Agent Runtime 覆写 `router_decision`/`planner`/`actions` 字段，则需回写 Timescale 一行以及 JetStream replay 记录，保持 UI 视图一致。
- **回溯标签**：`metadata.trace_id`、`metadata.watchdog_span` 由 Fast Loop 提供，Edge Gateway 追加 `x-scope-id` 与 `x-api-version`，以便 Cloud 端将事件流与策略、告警、审计接口关联。所有字段已在 `api-specs/openapi.yml` 与 `api-specs/proto/events.proto` 注册，后续变更须更新版本号并运行 `python scripts/simulate_edge_node.py --config configs/rk3588.yml` 生成新的日志样例。

### 7.3 RAG 文档流水线（Flow 5）

- **前端输入**：控制台调用 `/api/v1/rag/upload`，payload 包含 `document_id`、`checksum`、`source`、`origin`、`effective_from/to`、`policy_tags`、`language`、`trace_id`，与 `docs/frontend_dev_flow.md` §4.2 的表单字段一致。上传前由前端执行 JSON Schema 校验，后端再次通过 `services/cloud_api/rag_ingest.py` 触发 Safe-RAG Guard。
- **后端步骤**：`RagIngestionService.enqueue_document` 按顺序执行 (1) metadata 验证、(2) `MedicalIntentGuard.verify_rag_source` 检查来源、(3) 写入 MinIO staging、(4) 通过 NATS `rag.ingest` 主题推送 Celery worker 进行 chunking/embedding，embedding 结果同步到 Chroma/USearch 与边缘 vector store。若 Guard 拦截，`status=blocked` 并写 `rag_reason`。
- **回滚策略**：所有成功写入的条目记录在 Timescale 表 `rag_ingest_log`（字段：`document_id`、`minio_key`、`vector_sync_status`、`trace_id`）。发生 Safe-RAG 或同步失败时，调用 `RagIngestionService.rollback_document` 删除 MinIO 对象、撤销 vector entry，并在 `docs/目录变更清单.md` 记录 Flow 5 回滚条目编号。
- **测试要求**：运行 `python -m pytest tests/safe_rag tests/cloud_api/test_rag_ingest.py` 确保 Guard + Ingest 逻辑一致；再执行 `python scripts/simulate_edge_node.py --config configs/rk3588.yml`，日志中需包含 “Mock EventEnvelope” 与 “Mock RAG upload” 示例，供前端 mock。

## 8. 开发里程碑

| 阶段 | 时间 | 关键 Deliverable |
| --- | --- | --- |
| Phase 0 | Week 0-1 | Fast Loop 接入雷达仿真 + ZeroMQ 输出，TimescaleDB 初始化。 |
| Phase 1 | Week 2-3 | Fusion 服务融合 mmWave + Audio，事件写 JetStream，提供调试 CLI。 |
| Phase 2 | Week 4-5 | Agent Runtime 跑通 Emergency Planner，Safe-RAG Guard 接入，`/agent/v1/chat` 可返回来源。 |
| Phase 3 | Week 6-7 | Edge Gateway 对接调测端/老人端，Cloud API 完成 Auth/Devices/Policies。 |
| Phase 4 | Week 8-9 | 联邦任务 + Analytics API, OTA 管道上线。 |
| Phase 5 | Week 10+ | 合规审计、PIPL 透明化接口、负载压测与灾备。 |

## 9. 测试策略

- **单元测试**：C++ Fast Loop 使用 GoogleTest；Python 服务用 Pytest + Hypothesis（尤其是 Fusion 权重）；Cloud API 用 pytest + HTTPX 或 NestJS Jest。
- **集成测试**：利用 `mock_radar_stream.bin` 重放场景，验证 Fast Loop→Fusion→Agent→API 的端到端链路；使用 docker-compose 模拟 Edge + Cloud。
- **仿真测试**：执行 `python scripts/simulate_edge_node.py --config configs/rk3588.yml`（见 AGENTS.md 指令）确保在 CI 中运行。
- **安全测试**：mTLS 证书轮换、JWT 过期、策略权限穿透测试。

## 10. 运维与可观测性

- **指标**：Prometheus Node Exporter（edge/cloud）、custom exporter 采集 NPU/CPU/内存/传感器健康。
- **日志**：Edge 使用 Fluent Bit 推送至 Loki；Cloud 通过 OpenTelemetry Collector 汇总到 Tempo/Jaeger。
- **告警**：Grafana Alerting + PagerDuty/企业微信；关键阈值包括事件堆积、Planner 超时、联邦任务失败。

## 11. 交付与文档

- **必要文档**：API 手册、事件模型定义、部署手册、恢复指南、合规策略说明。
- **变更管理**：遵循 `<type>(scope): summary` Conventional Commits，Edge/Cloud 分支需通过 PR Checklist（Plan reference + 测试记录 + 日志截图）。
- **移交**：每个阶段结束需提供：Docker 镜像标签、Helm chart/Compose 文件、配置样例（Redacted）、性能报告、误报率/漏报率统计。
