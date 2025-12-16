# Improve2：实验复现与 Codex 操作防呆提示（prompt 模板）

本文档总结此前审查中暴露的常见错误与风险点，并给出一套**可复制、无歧义**的 prompt 模板，用于下次让 Codex 编写分析脚本与执行实验操作时避免重蹈覆辙。

## 适用范围与单一真源

- 运行环境：Windows PowerShell（优先使用 PowerShell 语法与命令习惯）。
- 训练产物根目录：`大创/outputs/`（默认只读；除非明确要求，否则不触发训练）。
- 论文数值“单一真源”：`logs/analysis/`（由分析脚本重生成；不要手工抄写旧数字/旧时间戳）。
- 可视化产物：`logs/vis/error_cases/`（通过脚本生成，并输出 `manifest.csv` 用于对齐引用）。
- 可执行清单：`docs/3.md`；运行指令模板：`docs/4.md`。

## 总原则（必须遵守）

1) 默认不重训  
除非 prompt 明确写了“需要重新训练/补训哪些 run、哪些 seed、哪些 fold、预计耗时”，否则只做**解析现有产物 + 推理级重算 + 出图**。

2) 任何“非预期改动”必须先停下确认  
如果 `git status` 出现与任务无关的 tracked 文件变更、删除或大量 untracked 目录，必须先把它们归类为 A/B 组并询问（见后文模板）。

3) 不做破坏性操作  
未经明确授权：不允许 `git clean`、不允许删除目录、不允许 `git reset --hard`、不允许 `git push`。

4) Windows 兼容优先  
不要假设是 bash；不要用 `ls -a`（PowerShell 会报参数二义性）；读取文件要显式 `-Encoding UTF8`；必要时设置 `PYTHONIOENCODING=utf-8`。

5) 产物必须“可验收”  
任何新增脚本/命令都必须定义：输入、输出路径、成功判据（存在性/行数/列名/图数量/manifest 可追溯）。

## 已踩坑清单与防呆约束

### 1) Git 污染：误改无关文档/配置、误删文件

风险表现：

- 任务只需要补充实验分析，却误改了 `.gitignore`、`docs/config.toml`、`docs/1.md`，甚至删除了 docs。
- 误把大目录（`outputs/`、`大创/`）或临时目录纳入暂存/提交。

防呆约束：

- 任何任务开始先执行：`git status --porcelain=v1` 与 `git diff --stat`。
- 若发现 B 组（非预期）变更：先停下询问“是否恢复/撤销”，默认不清理 untracked。
- 需要提交时只允许用**显式文件清单**做 `git add -- <file...>`，禁止 `git add .`。

### 2) `logs/` 默认 gitignored：以为“已经生成”但实际上不可追踪

风险表现：

- `logs/.gitignore` 通常是 `*`，因此 `logs/analysis/*.csv`、`logs/vis/*.png` 不会进 git。

防呆约束：

- 论文数值可以来自 `logs/analysis`，但若需要“归档进仓库”，必须复制到非忽略目录（建议 `assets/analysis/<YYYY-MM-DD>/` 或 `docs/figures/<YYYY-MM-DD>/`），并生成索引文件（例如 `assets/analysis/<date>/README.md` 或 manifest）。

### 3) YAML 解析崩溃：`TorchVersion` 等未知 tag 导致 `yaml.safe_load` 失败

风险表现：

- `experiment_config.yaml` 可能包含 `!!python/object/new:torch.torch_version.TorchVersion` 等 tag。
- 直接 `yaml.safe_load` 会报错，从而阻断错误图生成/耗时提取。

防呆约束：

- **优先**从 `experiment.log` 的 `Optimized Config: {...}` 解析配置（用 `ast.literal_eval`，并明确失败兜底）。
- 只有在缺少 `Optimized Config` 时，才读取 `experiment_config.yaml`，且必须使用“忽略未知 tag”的 Loader（不能使用 `yaml.unsafe_load`，除非 prompt 明确授权并说明风险）。

### 4) `torch.load(weights_only=...)` 兼容性问题

风险表现：

- 不同 torch 版本/保存格式下，`torch.load(..., weights_only=True)` 可能抛异常。

防呆约束：

- 统一做两阶段加载：先尝试 `weights_only=True`，失败后回退到普通 `torch.load`。

### 5) 错误案例索引歧义：`top_errors.csv idx` 与 `errors_seed*_loso_*.csv` 不是同一个索引体系

风险表现：

- `top_errors.csv` 的 `idx` 常是全局预测数组位置（global idx），并非每个 subject 的本地行号。
- 手动“按 idx 去找错误样本”容易对错样本或对错 fold。

防呆约束：

- 必须由脚本完成映射，并输出 `manifest.csv`，其中至少包含：`run/seed/subject/fold/global_idx/local_index/figure_path`。
- 文档引用错误图时，只引用 `manifest.csv` 中的 `figure_path`，避免手抄路径。

### 6) AUC 口径混乱：训练侧 NaN/缺失导致汇总表出现 0/NaN

风险表现：

- `summary_results.json` 或 per-fold 指标里可能 AUC 为 NaN；在二次汇总时被置 0 或丢失。
- 论文误引用“未重算”的 AUC 字段，导致出现 0/NaN 的灾难性数值。

防呆约束：

- 明确规定：ROC-AUC/PR-AUC 等采用从 `predictions.(y_true,y_prob)` **重算**得到的字段（例如 `*_recalc`），并在文档中写清“为什么要重算”。

### 7) PowerShell 与编码：`ls -a`、GBK 输出、中文路径

风险表现：

- PowerShell 下 `ls -a` 可能因参数二义性报错。
- Python 在 GBK 控制台输出遇到 `−`（U+2212）等字符会报 `UnicodeEncodeError`。
- `git status` 可能把中文路径显示为转义（例如 `\345...`），误判为乱码目录。
- 仓库可能存在名为 `nul` 的文件（Windows 保留名），导致 `rg`/某些工具扫描时报错。

防呆约束：

- 列目录用：`Get-ChildItem -Force`；读文件用：`Get-Content -Raw -Encoding UTF8`。
- 运行 python 前设置：`$env:PYTHONIOENCODING='utf-8'`（或在脚本内避免输出非 ASCII 特殊符号）。
- 遇到 `\345...` 这类路径显示，先用 PowerShell 实际 `Test-Path` 验证其真实目录名，禁止直接清理/删除。
- 使用 `rg` 搜索时避免扫描 `nul`：优先加 glob 排除（例如 `rg --glob '!nul' --glob '!大创/nul' <pattern>`）；若仍异常，改用 `Select-String`。

### 8) “消融是否生效”必须审计：避免把“配置变体”写成“模块消融结论”

风险表现（典型）：

- `experiment_config.yaml` 里记录了某种消融写法，但 `experiment.log` 的 `Optimized Config` 里实际 `ablation` 仍是全开。
- 论文表格写成 “No MSPA/No DKS/Time-only/Frequency-only”，但配置没有按预期生效。

防呆约束：

- 写任何消融结论前必须做“消融生效审计表”：以 `experiment.log` 的 `Optimized Config` 为准，逐 run 逐 seed 检查关键开关是否真变了。
- 审计不通过的实验：只能称为“训练配置变体”，不能写成“模块有效/无效”的结论；必要时触发最小重训（需显式授权）。

## 可复制的 prompt 模板

下面的模板用于你把任务交给 Codex 时直接复制粘贴。把尖括号内容替换为你的实际需求即可。

### 模板 1：只读分析 + 出图（默认模板）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：不重新训练；只解析现有 `大创/outputs/` 产物，重生成 `logs/analysis/` 与 `logs/vis/`，并更新文档引用。不要 git clean、不要删除目录、不要 git push。

0) 预检（必须贴出输出）：
- git status --porcelain=v1
- git diff --stat
- python -c "import sys; print(sys.version)"
- python -c "import torch; print(torch.__version__); print('cuda', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu')"

1) 若发现与任务无关的 tracked 变更/删除（B 组），先停下并询问是否 git restore；默认不动 untracked（尤其 outputs/、大创/、logs/）。

2) 严格按 `docs/3.md` 的“一键重生成”顺序执行命令，必要时重试避免超时。

3) 生成后必须做验收：检查关键 CSV 是否存在、行数/列名是否符合、错误图是否>=4 且 manifest 的 figure_path 全部存在。

4) 更新文档时：所有数字以 `logs/analysis/` 最新输出为准；不要手填旧时间戳；引用错误图只能引用 manifest 中的路径。

5) 输出：列出你执行的命令、验收结果、以及如果失败下一条“可直接运行”的修复命令。
```

### 模板 2：需要让 Codex 编写“新分析脚本”（不含训练）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：新增一个分析脚本 `scripts/<name>.py`（只读分析 + 可视化/汇总，不训练），并写清楚输入/输出/验收标准；同时更新 `docs/3.md` 让它变成可执行清单。

硬约束：
- 输入只允许读取：`大创/outputs/**`、`logs/analysis/**`（如有）。
- 输出必须写到：`logs/analysis/` 或 `logs/vis/<subdir>/`，并生成一个 CSV manifest（包含足够字段追溯来源）。
- 不能依赖 `experiment_config.yaml` 的 `yaml.safe_load`（可能含 TorchVersion tag）；优先从 `experiment.log` 的 “Optimized Config: {...}” 解析配置；缺失时才用“忽略未知 tag”的 YAML Loader。
- Windows 兼容：所有文件 IO 使用 UTF-8；命令行示例必须是 PowerShell 可运行的。
- 不要改动与任务无关的 tracked 文件；不要引入新依赖（尽量用标准库 + 已有依赖）。

交付要求：
- 给出脚本 CLI：参数名、默认值、示例命令、输出文件列表。
- 运行 `python -m py_compile scripts/<name>.py` 必须通过。
- 给出最小验收：输出 CSV 的列名/行数断言，输出图数量断言。
```

### 模板 3：消融生效审计（避免论文结论错误）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：对 `大创/outputs/ablation_*` 做“消融是否生效”审计，输出一张审计表，并据此更新文档表述（不重新训练）。

规则：
- 以每个 run 目录下 `experiment.log` 的 “Optimized Config: {...}” 为单一可信来源，提取 ablation 相关字段（例如 mspa/dks/faa/tfcl/center/time_only/freq_only 等实际开关）。
- 不要相信 `experiment_config.yaml` 的原始字段（可能记录形式不一致且含未知 YAML tag）。
- 审计表必须包含：run_dir、run_name、seed、关键开关字段、以及“通过/不通过”的判定列。
- 审计不通过的实验：文档中不得称为“模块消融结论”，只能称为“训练配置变体/不确定生效”。

输出：
- `logs/analysis/ablation_effect_audit.csv`
- `docs/3.md` 中新增“消融生效审计”小节，明确写出审计结论与引用该 CSV。
```

### 模板 4：把 logs 产物归档进仓库（因为 logs 默认忽略）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：把本次复现产物从 `logs/analysis/` 与 `logs/vis/error_cases/` 复制归档到仓库可追踪目录（例如 `assets/analysis/<YYYY-MM-DD>/`），并生成索引文件，便于论文提交与复查。

规则：
- 不修改 `logs/.gitignore`；归档采用“复制”而不是改 gitignore。
- 归档目录必须包含：所有 CSV、manifest、以及被引用的 PNG；并额外写一个 `README.md` 说明产物来源、生成命令（引用 `docs/3.md` 的一键命令）、生成日期、环境摘要。
- 复制完成后必须校验：索引中的每个路径都存在。

注意：
- 不要复制/提交大型训练权重（*.pth）与大数据集目录。
```

### 模板 5：提交变更（只提交指定文件，避免误 add）

```text
你在 Windows PowerShell，仓库根目录 <repo_root>。

目标：只提交以下文件（不要提交 outputs/、大创/、logs/、archive/、.claude/ 等大目录或临时目录）：
<显式列出要提交的文件路径清单>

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

## 最终验收清单（写在 prompt 里也不会错）

- `docs/3.md` 从头执行无歧义，且只需要“重生成分析与出图”，不需要训练。
- `logs/analysis/` 至少包含：per-fold 指标、均值/CI、显著性、AUC 重算/混淆、split 审计、参数量、耗时统计、top errors。
- `logs/vis/error_cases/` 至少包含：>=4 张 png + `manifest.csv`，且 manifest 内所有 `figure_path` 都存在。
- 文档中的 AUC 明确引用重算字段；错误图引用来自 manifest；消融结论有“生效审计”支撑（若需要写消融结论）。
