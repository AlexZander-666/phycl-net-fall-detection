# 系统性改进与防错指南（面向下次让 Codex 执行）

本文档融合 `docs/5.md` 与 `docs/improve2.md` 的要点，提供一套“可执行、可验证、可复现”的操作规范与 prompt 模板，用于下次让 Codex 写分析脚本、执行实验操作、汇总论文材料时，避免再次出现：

- 消融/配置静默失效（导致论文结论错误）
- 指标口径混乱（AUC=0/NaN、均值/CI 统计错误）
- Git 污染与误改文件（改了无关文档/配置）
- Windows/PowerShell 不兼容导致无法复跑

核心思路：先建立“硬性闸门”（preflight/postflight），再做任何增量实验；任何训练都必须可审计、可追溯、可验收。

## 适用范围与目录约定

- 训练入口：`大创/DMC_Net_experiments.py`
- 训练产物根目录：`大创/outputs/**`（默认只读；除非 prompt 明确允许，否则不触发训练、不覆盖旧结果）
- 分析汇总真源：`logs/analysis/**`（由脚本重生成）
- 错误案例图：`logs/vis/error_cases/**`（必须同时生成 `manifest.csv` 以保证可追溯）
- 可执行清单：`docs/3.md`（建议同时参考 `docs/4.md` 的 runbook）

## 总原则（必须遵守）

1) 默认不重训  
除非 prompt 明确写了“需要训练哪些 run/哪些 seed/哪些 fold、预计耗时、输出目录”，否则只允许：解析现有产物 + 推理级重算 + 出图 + 表格导出。

2) 任何非预期改动必须先停下确认  
任务开始先检查 `git status --porcelain=v1` 与 `git diff --stat`；一旦出现与任务无关的 tracked 变更，必须先解释原因并征询处理方式。

3) 不做破坏性操作  
未经明确授权：不允许 `git clean`、不允许删除目录、不允许 `git reset --hard`、不允许 `git push`、不允许覆盖 `大创/outputs/**`。

4) Windows/PowerShell 兼容优先  
命令示例必须是 PowerShell 可运行的；文件读写显式 UTF-8；不要使用 Bash heredoc。

5) 产物必须可验收  
任何新增脚本/流程都必须定义：输入、输出路径、成功判据（文件存在/行数/列名/图数量/manifest 可追溯）。

## 一票否决项（出现任一项，禁止继续写论文结论或继续跑实验）

1) 消融未生效或无法证明生效  
例如：目录名是 `ablation_no_mspa`，但 `experiment.log` 的最终有效配置仍是 “全开”。

2) 指标口径混用或来源不明  
例如：同一张表混用了 `summary_results.json` 与 `logs/analysis/*.csv` 的数字，却没有明确说明口径差异与来源。

3) 训练产物不完整或不可重建  
例如：缺少 `loso_results_seed*.json`、缺少 `split_stats_seed*.json`、缺少关键 fold 产物，导致无法重算/复核。

4) 执行流程不可复现  
例如：命令依赖临时路径/外部变量未记录，或使用非 PowerShell 语法导致无法在 Windows 上复跑。

## 单一真源（single source of truth）规则

论文中所有数值必须来自以下文件（按用途区分），并在论文/文档中写清楚引用口径：

- per-fold mean/std/CI：`logs/analysis/metrics_summary.csv`
- 配对显著性/效应量：`logs/analysis/significance.csv`
- pooled 概率输出重算的 AUC 与工作点（安全指标）：`logs/analysis/confusion_metrics.csv`（仅用 `*_recalc` 列）
- subject 难点定位：`logs/analysis/subject_recall.csv`
- 典型错误案例：`logs/analysis/top_errors.csv` + `logs/vis/error_cases/manifest.csv`

禁止把 `大创/outputs/**/summary_results.json` 当作论文最终数字来源（字段可能缺失/命名混乱/统计口径不一致）。

## Git 与变更控制防呆

任务开始必须输出并解释：

- `git status --porcelain=v1`
- `git diff --stat`

变更分组规则：

- A 组：本任务明确要求的文件（例如 `scripts/*`、`docs/*`）
- B 组：非预期变更（例如 `.gitignore`、`docs/config.toml`、`docs/1.md`、大目录误改等）

约束：

- 发现 B 组：先停下询问是否 `git restore`，默认不动 untracked（尤其 `大创/outputs`、`logs`、`archive`）。
- 需要暂存/提交时，只允许 `git add -- <显式文件清单>`，禁止 `git add .`。

## logs 产物归档策略（因为 logs 默认忽略）

`logs/` 往往被 gitignore（例如 `logs/.gitignore` 为 `*`），因此：

- 论文数值可以引用 `logs/analysis/**`，但若需要“纳入仓库可追踪归档”，必须复制到非忽略目录，例如：
  - `assets/analysis/<YYYY-MM-DD>/`
  - `docs/figures/<YYYY-MM-DD>/`
- 归档目录必须包含：CSV、manifest、被引用的 PNG，以及一个 `README.md` 说明生成命令（引用 `docs/3.md`）、生成日期、环境摘要。
- 不要归档/提交：`*.pth`、大数据集目录、任何可能含隐私的大日志。

## 训练配置与消融的“合同”（必须同时满足）

### 允许的 ablation 输入格式（强制）

下次执行时，要求 Codex 只能使用以下两种格式之一：

1) 预设名：`full`、`no_mspa`、`no_dks`、`no_faa`、`no_tfcl`、`no_center`、`time_only`、`freq_only`
2) 显式开关：`mspa=false,dks=true,faa=true,tfcl=true,center=true`（统一 `=`，禁止 `:`）

任何不在此列表中的写法一律视为高风险，必须在 preflight 阶段报错并停止训练。

### 目录名必须与“预期消融”一一对应（强制）

对所有 `大创/outputs/ablation_*` 目录，目录名必须能唯一推断“预期消融”。示例：

- `ablation_no_mspa` => 预期 `mspa=false`
- `ablation_no_tfcl` => 预期 `use_tfcl=false` 或 `ablation['tfcl']=false`（必须固定一条判定规则并写入审计）
- `ablation_time_only` / `ablation_freq_only` => 必须在论文方法中明确“到底是分支关闭、还是损失项/模块近似”，禁止用不准确措辞冒充“分支消融”

### 有效配置以 experiment.log 为准（强制）

原因：`experiment_config.yaml` 可能含未知 YAML tag（如 TorchVersion），且更可能记录“输入参数”而非“最终生效配置”。因此：

- “最终生效配置”的唯一权威来源是 `experiment.log` 的最后一次 `Optimized Config: {...}`。
- 任何脚本优先解析 `experiment.log`（用 `ast.literal_eval`）；缺失时才读取 YAML，且必须使用“忽略未知 tag”的 loader（禁止默认 `yaml.safe_load` 直接崩溃）。

## 兼容性与健壮性约定（写脚本必须遵守）

1) YAML 解析  
`experiment_config.yaml` 可能包含 TorchVersion 等未知 tag：

- 优先用 `experiment.log` 的 `Optimized Config`（`ast.literal_eval`）作为配置来源。
- 只有在缺失日志配置时才读 YAML，且必须“忽略未知 tag”（不要用 `yaml.unsafe_load`，除非 prompt 明确授权并说明风险）。

2) `torch.load` 兼容  
当脚本需要读取 `*.pth`（例如统计参数量、推理基准）时：

- 必须兼容不同 torch 版本：先尝试 `weights_only=True`，失败后回退普通 `torch.load`。
- 必须使用 `map_location='cpu'`，避免在无 GPU 环境下崩溃。

## Preflight（训练前闸门）：必须先过关再允许训练

下次让 Codex 跑任何训练/消融前，必须先完成并展示以下检查结果（缺一不可）：

1) Git 清洁与变更分组  
必须输出 `git status --porcelain=v1` 与 `git diff --stat`，并声明 A/B 分组。

2) 解析并打印“预期消融”和“实际生效消融”  
必须从最终 `Optimized Config` 提取并展示：

- `ablation`（dict）
- `use_tfcl`（bool）
- 与消融相关的损失开关（例如 center loss 的 beta 是否归零）

3) 严格对齐目录名与实际生效配置（不一致则直接停止）  
示例判定规则（必须写入检查输出）：

- 若目录名含 `no_mspa`，则实际 `ablation['mspa']` 必须为 `False`。
- 若目录名含 `no_tfcl`，则实际 `use_tfcl` 必须为 `False` 或 `ablation['tfcl']` 为 `False`（只能选一种规则并固定）。

4) 防止“静默回退为默认全开”  
若用户输入了非空 `--ablation`，但解析后仍得到默认全 `True`，必须视为错误（或至少 warning + 需要人工确认），不能继续训练。

5) 防止覆盖历史结果  
若目标输出目录已存在且包含 `loso_results_seed*.json`，必须要求人工显式确认后才能覆盖（默认拒绝）。

## Postflight（训练后闸门）：必须验收通过才允许写论文结论

每个新跑的实验目录都必须满足：

1) 产物齐全  
每个 seed 至少包含：

- `loso_results_seed<seed>.json`
- `split_stats_seed<seed>.json`
- 12 个 fold 的 `ckpt_best_seed<seed>_loso_*.pth`（若你的实现确实保存每 fold ckpt）
- 若干 `errors_seed<seed>_loso_*.csv`

2) 统计汇总可重生成  
必须能按 `docs/3.md` 一键重生成出：`logs/analysis/*` 与 `logs/vis/error_cases/*`。

3) AUC 口径自检  
必须验证：

- per-fold AUC/PR-AUC：进入 `logs/analysis/metrics_summary.csv` 的 `roc_auc_mean/pr_auc_mean`（不允许为 0）
- pooled AUC/PR-AUC：进入 `logs/analysis/confusion_metrics.csv` 的 `roc_auc_recalc/pr_auc_recalc`
- 文档明确写出二者区别，论文表格不得混用。

4) 错误案例可追溯  
`logs/vis/error_cases/manifest.csv` 必须存在，且 manifest 内所有 `figure_path` 必须实际存在；文档只能引用 manifest 中的路径。

## 指标与统计口径规范（写论文必须遵守）

1) “折”为统计样本单位  
LOSO 下以 12 folds 为基本统计单位；多 seed 时应先对同一 fold 的多 seed 做聚合（例如 fold 内求均值），再对 12 folds 计算 mean/std/CI，避免把 seed×fold 当作 24 个独立样本造成夸大显著性。

2) AUC 的两种口径必须显式区分  

- per-fold AUC：每 fold 单独从该 fold 的预测计算 AUC，再对 12 folds 做 mean/std/CI（用于论文主表与配对检验）
- pooled AUC：拼接预测后算一次 AUC（用于补充说明与工作点指标），必须标注为 pooled

3) 优先报告安全工作点指标  
若差异不显著或提升很小，论文主结论应优先围绕：

- `TPR@FPR=1%/5%`
- `FPR@TPR=95%/99%`
- `PR-AUC`
- fall 类 `Precision/Recall/F1`

## 错误案例与可视化引用规范

常见坑：`top_errors.csv` 的 `idx` 往往是全局预测数组索引（global idx），与 `errors_seed*_loso_*.csv` 的行号不是同一体系。

强制约束：

- 错误样本到图的映射必须由脚本完成，并输出 `manifest.csv`。
- manifest 至少包含：`run,seed,subject,fold,global_idx,local_index,figure_path`。
- 文档引用错误图时，只能引用 `manifest.csv` 中的 `figure_path`，禁止手抄路径/手工按 idx 查找。

## 文档一致性规范（避免“写着写着和产物对不上”）

1) 文档只引用单一真源  
`docs/res.md`、`docs/training_results_overview.md`、论文表格必须从 `logs/analysis/*` 派生，禁止手工抄写旧数字/旧时间戳。

2) 过期文档必须显式标注  
例如 `docs/TRAINING_RESULTS_SUMMARY.md` 若为阶段性监控产物，应在文件顶部明确标注“已过期/不作为最终结果引用”，避免与最终结果冲突。

3) 对 seed 与 split 的描述必须可验证  
任何类似“seed 42/123 split 完全一致”的陈述都必须先由 `split_stats_seed*.json` 或 `logs/analysis/split_audit.csv` 验证；否则不要写。

## 给 Codex 的 prompt 模板（复制即用）

### 模板 0：只重生成分析与出图（不训练）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。
目标：只做“重生成分析与出图”，不训练、不覆盖 outputs。

硬约束：
- 默认不重训；只允许读取 大创/outputs/** 并写入 logs/analysis/**、logs/vis/error_cases/**。
- 不要改动与任务无关的 tracked 文件；如发现非预期变更（B 组），先停下询问。
- 不做破坏性操作：不允许 git clean/reset/push，不允许删除目录。

步骤：
1) 输出 git status --porcelain=v1 与 git diff --stat，并把变更分为 A/B 两组。
2) 严格按 docs/3.md 的“一键重生成”顺序执行命令；若失败给出下一条可直接运行的修复命令。
3) 验收：关键 CSV 都存在；行数/列名合理；错误图>=4 且 manifest 的 figure_path 全部存在。

输出：列出你执行的命令、验收结果（通过/失败原因）、以及必要的下一步命令。
```

### 模板 1：新增一个消融实验（先做 preflight，不训练）

```text
请在不运行训练的前提下，先完成“训练前闸门（preflight）改造”，目标是禁止消融静默失效：
1) 训练开始前打印并写入日志：目录名推断的 expected_ablation，以及 Optimized Config 的 effective_ablation/use_tfcl。
2) 若 expected_ablation 与 effective_ablation 不一致，直接报错退出（退出码非 0），禁止继续训练。
3) 只允许 ablation 预设名或 key=value 形式；其它形式一律拒绝。
4) 输出 resolved_config.json（只含 JSON 可序列化字段），避免 YAML TorchVersion tag 影响后续解析。

完成后只展示你修改的文件与我需要运行的命令；等我确认 preflight 输出正确后，我再让你真正启动训练。
```

### 模板 2：新增分析脚本（不训练）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：新增一个分析脚本 scripts/<name>.py（只读分析 + 出图/汇总，不训练），并更新 docs/3.md 让它变成可执行清单。

硬约束：
- 输入只允许读取：大创/outputs/**（必要时可读 logs/analysis/**）。
- 输出必须写到：logs/analysis/** 或 logs/vis/<subdir>/**，并生成一个 CSV manifest 方便追溯引用。
- 不要依赖 experiment_config.yaml 的 yaml.safe_load（可能含 TorchVersion tag）；优先解析 experiment.log 的 “Optimized Config: {...}”，缺失时才用“忽略未知 tag”的 YAML loader。
- 不要引入新依赖（尽量用标准库 + 已有依赖）。
- 若需要读取 *.pth：必须兼容 torch.load 的 weights_only 差异（先 weights_only=True，失败再回退），并使用 map_location='cpu'。
- Windows 兼容：所有 IO 使用 UTF-8；命令行示例必须 PowerShell 可运行。

交付要求：
- 给出脚本 CLI（参数/默认值/示例命令/输出文件列表）。
- python -m py_compile scripts/<name>.py 必须通过。
- 给出最小验收：输出 CSV 列名/行数断言，输出图数量断言。
```

### 模板 3：消融生效审计（不训练）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。
目标：对 大创/outputs/ablation_* 做“消融是否生效”审计，输出审计表，并据此更新文档表述（不重新训练）。

规则：
- 以 experiment.log 的 “Optimized Config: {...}” 为唯一可信来源；不要相信 experiment_config.yaml 的原始字段。
- 审计表必须包含：run_dir、run_name、seed、关键开关字段、以及通过/不通过判定与原因。
- 审计不通过的实验：文档不得称为“模块消融结论”，只能称为“训练配置变体/不确定生效”。
```

### 模板 4：归档 logs 产物到可追踪目录（因为 logs 默认忽略）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。
目标：把 logs/analysis 与 logs/vis/error_cases 的产物复制归档到仓库可追踪目录（例如 assets/analysis/<YYYY-MM-DD>/），并生成索引 README.md。

规则：
- 不修改 logs/.gitignore；归档采用“复制”。
- 归档目录包含：所有 CSV、manifest、被引用的 PNG、README.md（写清生成命令/日期/环境摘要）。
- 不要复制/提交：*.pth、数据集目录、超大日志、含隐私内容。
- 复制后必须校验：README/索引中的每个路径都存在。
```

### 模板 5：提交变更（只提交指定文件，避免误 add）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。
目标：只提交以下文件（显式清单，不要提交 outputs/、大创/、logs/、archive/、.claude/ 等大目录或临时目录）：
<在这里列出要提交的文件路径清单>

流程：
1) git status --porcelain=v1
2) python -m py_compile <如有 python 脚本>
3) git add -- <同上显式文件清单>
4) git diff --cached --stat
5) git diff --cached
6) git commit -m "<type>(<scope>): <summary>"
7) git status --porcelain=v1

禁止：
- git add .
- git clean
- git push
```

## Windows/PowerShell 注意事项（避免工具链踩坑）

- 仓库存在名为 `nul` 的文件/目录，ripgrep 可能报错；需要搜索时使用：`rg --glob '!**/nul' ...`，或改用 PowerShell 的 `Select-String`。
- 不要使用 Bash heredoc（`python - <<'PY'`）；PowerShell 下用 `python -c "..."` 或写临时 `.py` 文件再运行。
- 读取/写入文本文件建议显式 UTF-8（PowerShell：`Get-Content -Encoding UTF8` / `Set-Content -Encoding UTF8`）；必要时设置 `PYTHONIOENCODING=utf-8`。
- 避免使用 `ls -a` 这类 bash 风格参数；用 `Get-ChildItem -Force`。

## 最终验收清单（写在 prompt 里也不会错）

- `docs/3.md` 从头执行无歧义，且只需要“重生成分析与出图”，不需要训练。
- `logs/analysis/` 至少包含：per-fold 指标、均值/CI、显著性、AUC 重算/混淆、split 审计、参数量、耗时统计、top errors。
- `logs/vis/error_cases/` 至少包含：>=4 张 PNG + `manifest.csv`，且 manifest 内所有 `figure_path` 都存在。
- 文档中的 AUC 明确引用重算字段；错误图引用来自 manifest；消融结论有“生效审计”支撑（需要写消融结论时）。
