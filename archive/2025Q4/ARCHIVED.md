# 2025Q4 archive tracker

> 当前迭代聚焦跌倒检测 MVP，以下模块因超出 `MVP_SCOPE.md` 范围而暂停；恢复前需在 plan1/plan2 上重新立项并指派负责人。

| Module | Location | Pause reason | Resume conditions |
| :----- | :------- | :----------- | :---------------- |
| `elder-client` | `archive/2025Q4/elder-client/` | 面向老年人的 Tauri 应用仍缺 UX 校验与分发渠道，且不属于 MVP Console 的必须交付 | 补齐 accessibility 设计稿、端到端联调计划，并在 `frontend/console-app` 内提供共享状态层 |
| `services_federated` | `archive/2025Q4/services_federated/` | 联邦学习与多站点同步尚未排期，依赖 DevOps 凭据和边缘节点升级 | DevOps 提供 NATS/Timescale 配额、定义站点安全策略，并在 `plan2.md` 的数据治理章节重新确认范围 |

## How to restore

1. 在 `plan.md` 更新对应阶段 deliverable，并引用新的 issue/PR。
2. 于 `docs/目录变更清单.md` 记录恢复过程和目录调整。
3. 重新运行 `python scripts/verify_mvp.py`，确保归档模块不会破坏现有 Gate 校验。
