# Frontend 0→1 Development Workflow

This guide describes the concrete steps, technology decisions, and deliverables required to
implement the智慧健康伴侣前端（运营控制台、调测平板、老年人交互终端）from scratch while staying aligned
with Plan 1/Plan 2、agent.txt、以及项目介绍.txt 中的能力要求。
所有阶段都以“隐私优先、低延迟、多角色协作”为核心设计原则，
不包含任何可直接执行的完整代码，确保 Codex 能够依据本文清单精准落地。

## 1. 角色与使用场景明确

- **运营/照护人 Web 控制台**：PC 端查看实时事件、处理告警、配置策略、上传政策文档、查看联邦分析统计。
- **上门调测平板 App**：Android/iOS 平板离线部署工具，用于设备开通、环境建模、雷达自检、凭据下发。
- **老人端语音/可视交互终端**：接入 FunASR + VITS，本地语音唤醒、情感灯光提示、健康提醒卡片。
- 每个界面都需要遵循相同的事件数据模型（见 §4）以便与后端无缝对接。

## 2. 前端技术栈与基础设施

| 模块 | 技术栈 | 目的 |
| --- | --- | --- |
| 控制台 | Next.js 14（App Router）+ TypeScript + Ant Design + Zustand/TanStack Query | SSR 以提升首屏性能，TypeScript 保证 API 类型安全，AntD 提供可访问性符合适老化规范。 |
| 调测端 | Flutter 3 + Riverpod + gRPC | 单一代码仓构建 Android/iOS，离线缓存和 gRPC 原生支持，方便与 Edge Gateway 建立局域网通信。 |
| 老人端 | Tauri （Rust + WebView）或 Qt Quick + Web 技术 | 可直接运行在 RK3588 Ubuntu 桌面环境，通过本地 HTTP/gRPC 与 Agent 层交互，同时可嵌入 FunASR 流式识别。 |
| 可视化 | ECharts + Mapbox GL | 呈现住宅平面、雷达覆盖区域、事件热力图。 |
| 实时通信 | native WebSocket + MQTT over WebSocket（控制台），gRPC streaming（调测端），本地域 Socket（老人端） | 统一订阅慢回路输出与策略推送。 |

## 3. 目录结构建议

```text
/frontend
  /console-app (Next.js)
  /technician-app (Flutter，2025-11-20 起冻结，记录见 `docs/目录变更清单.md`)
  /elder-client (Tauri/QML)
  /shared
      /proto (gRPC/Protobuf 定义，只含接口描述)
      /design-tokens (主题、字体、色板)
```

> 所有 Protobuf/JSON Schema 通过 Git 子模块指向 `/api-specs`，和后端共用，避免接口漂移。

## 4. 数据契约与状态模型

### 4.1 实时事件 Topic

- **事件字段**：`event_id`、`severity`（green/yellow/red）、`timestamp_utc`、`location_id`、`sensor_bundle`（mmWave/Audio/Env）、`router_decision`、`planner`、`actions`.
- 控制台通过 WebSocket 订阅 `edge/<site_id>/events`；调测端订阅 `edge/<device_id>/diagnostics`; 老人端只接本地 gRPC `StreamAlerts`.

> 实现对应：`frontend/console-app/src/lib/eventStream.ts`、（已冻结）
> `frontend/technician-app/lib/events/event_stream.dart`、`frontend/elder-client/src/eventStream.ts`
> 均保持同一事件结构并附带 trace id。
> 调测端若需恢复工作，请参考 `docs/目录变更清单.md` 中的冻结说明并建立独立分支。

### 4.2 配置对象

- **策略模板**：JSON Schema 定义阈值、例外场景、Human-in-the-loop 流程，前端提供表单校验。
- **知识库上传**：控制台支持 Markdown/PDF 拖放，前端负责 chunk metadata（来源、有效期），经 `/api/v1/rag/upload` 上传并触发 Safe-RAG 校验。

### 4.3 设备与空间信息

- 调测端采集房间长宽高、雷达安装高度、障碍物清单；生成 `room_profile` JSON 附地图像，用以矫正多雷达融合。提交到 `/edge/onboarding` 并在控制台回显。

## 5. 阶段性开发流程
>
> 调测（technician-app）相关阶段自 2025-11-20 起冻结，仅保留历史说明，执行任务时请勿重新启动该线程，必要时参考 `docs/目录变更清单.md`。
>
### Phase A：基础框架与设计系统（Week 0-1）

1. 初始化 Next.js + ESLint + Stylelint；配置 CI（markdownlint、type-check、lint）。
2. 搭建 Flutter 项目与平台 channel；内置 Riverpod 状态树。
3. 老人端创建 Tauri skeleton，确认 Rust toolchain、WebView 渲染能力。
4. 建立共享设计语言（色板、字号、组件规范），确保所有端一致。

### Phase B：身份与设备视图（Week 2-3）

1. 接入后端 OIDC（/auth/login）拿到 token；实现多角色权限守卫。
2. 控制台：完成站点选择器、设备列表、状态标签（在线/离线/警报）。
3. 调测端：实现本地扫描（mDNS + BLE 可选）、设备绑定流程；写死 mock API 直至后端上线。（已冻结，仅留档）
4. 老人端：实现欢迎界面 + 语音唤醒状态指示，调用本地 `/agent/v1/session` 获取情境。

> 对应实现：`frontend/technician-app/lib/onboarding/*`（目录已冻结，冻结记录见 `docs/目录变更清单.md`）负责 mDNS 扫描、房型采集、雷达快照、凭据托管的历史 stub，现阶段仅供参考。

### Phase C：事件中心与策略配置（Week 4-6）

1. 控制台事件流：WebSocket 连接 + 虚拟化表格 + 详情侧栏展示 P2MFDS 证明（雷达高度曲线、音频置信度）。
2. 策略编辑：基于 JSON Schema 的表单生成器（react-jsonschema-form）；提交前执行本地验证→调用 `/api/v1/policies/draft`.
3. 调测端：提供实时雷达热力图/点云预览（从后端 `mmwave_snapshot` API 拉取），附自动自检按钮。（已冻结，仅留档）
4. 老人端：实现“主动确认对话” UI，可通过 WebRTC/本地视频与子女通话（仅骨架/热图）。

> 现已在 `frontend/console-app/src/app/(devices|policies|events|rag|ota|analytics)` 中提供骨架页面，并在 `src/schemas/*.json` 通过 AJV 校验 RAG/Policy payload。
> 老人端 `frontend/elder-client/src/App.tsx` + `src/voice.ts` 已挂接唤醒词模拟、免责声明确认以及照护人呼叫/灯光提示动作。

### Phase D：知识库管理与联邦任务（Week 7-8）

1. 控制台提供 RAG 文档上传、版本历史、Safe-RAG 检测结果可视化。
2. 联邦任务页面：展示本地训练窗口、差分隐私级别、Flower 聚合日志。（已归档）
3. 调测端加上“现场数据集标注”功能：录入误报标签并上传 `/api/v1/datasets/anomaly`。（调测端冻结，仅留档）
4. 老人端推送健康总结卡片，引用最新 RAG 建议，强调“非医疗诊断”。

### Phase E：可观测性与运维（Week 9+）

1. 控制台集成 Grafana iframe 或自研图表，展示 CPU/NPU/传感器健康。
2. 调测端允许导出本地日志 bundle（zip）供工单使用。（已冻结，仅留档）
3. 老人端加入“隐私提示与撤回授权”面板，配合 PIPL 合规。

## 6. 前后端对接规范

- 全量 API 定义在 `/api-specs/openapi.yml` + `/api-specs/proto/*.proto`，前端通过 OpenAPI Generator（console）与 protoc_plugin（Flutter/Tauri）生成类型。
- 事件/策略/房型等关键对象在提交前必须执行本地 JSON Schema 校验，避免无效请求进入后端。
- 所有文件上传走多段流程：`/uploads/presign` → S3 直传 → `/api/v1/uploads/commit`，上传成功后方可触发 RAG/联邦任务。
- 实时链路使用统一的 `x-scope-id` 头携带 site/device 过滤条件，后端反向推送时原样返回。

### 6.1 Identity & session kit

- JavaScript/Tauri 客户端通过 `@v2/session-kit`（存放于 `frontend/shared/session`）封装 Keycloak 密码/refresh token 与 `/agent/v1/session` 握手逻辑，自动附带 `x-api-version` 与 `x-scope-id`。
- Flutter 调测端在 `lib/session/session_client.dart` 中实现相同 payload，以免各端重复实现身份校验、token 刷新与能力协商。
- `.env.example` 文件统一暴露 `KEYCLOAK_BASE_URL`、`KEYCLOAK_REALM`、`KEYCLOAK_CLIENT_ID`，并要求各端在运行前对齐版本号（`2024-11-25` 起步）。

## 7. 测试与验收

- 单元测试：React Testing Library + Vitest；Flutter `flutter test`；Tauri Rust 单测 + Playwright 端到端脚本（仅模拟 UI 交互）。
- 集成测试：利用 `mock_radar_stream.bin` 和 `driver_main.cpp` 的模拟事件，后端发出标准事件 JSON，前端 Cypress/Detox 脚本断言 UI 呈现与操作流程。
- 性能指标：控制台事件流首字延迟 < 1 s；调测端雷达视图刷新率 ≥ 5 Hz；老人端语音响应 500 ms 内给出确认提示。
- 验收 Checklist：隐私合规文案、Human-in-loop 手动确认入口、策略保存审计日志、不同角色权限隔离等。

> 详见 `docs/frontend_release_checklist.md`，其中列出 CI 命令、夜间模拟任务以及截图/日志的存储位置。

## 8. 移交与版本策略

- 采用 Git Monorepo，所有前端包统一使用 Changeset 管理版本。
- 每次 release 必须附带：测试报告、关键 UI 截图（事件流、策略页面、语音端）、与后端联调日志。
- 交付物包括：设计稿（Figma）、API Mock（MSW/Flutter fake gRPC server）、操作手册（Markdown）、可复现的 `.env.example`。
