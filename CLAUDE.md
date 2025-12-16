# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**智慧健康伴侣** (Smart Health Companion) - An edge AI health monitoring system for elderly care. The project combines:
1. **Edge health monitoring system**: Multi-modal sensing (mmWave radar, audio) with privacy-preserving local processing on RK3588 platform
2. **AMSNetV2 research**: Fall detection neural network for SCI publication (located in `大创/`)

## Build & Development Commands

### Python Backend
```bash
pip install -r requirements.txt
python -m pytest tests --maxfail=1
python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv
python scripts/verify_mvp.py        # MVP acceptance test
```

### Frontend (Next.js 14 Console)
```bash
pnpm install
pnpm --filter frontend/console-app dev
pnpm --filter frontend/console-app lint
pnpm --filter frontend/console-app test
pnpm --filter frontend/console-app typecheck
```

### Markdown Linting (required before PR)
```bash
npx markdownlint "**/*.{md,txt}"
```

### AMSNetV2 Training (`大创/` directory)
```bash
cd 大创
pip install -r requirements.txt

# Quick validation
python DMC_Net_experiments.py --dataset dryrun --profile --epochs 2 --batch-size 4

# Full LOSO training for SCI paper
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 789 1024 --epochs 100 --amp --weighted-loss --use-tfcl

# Ablation studies
python DMC_Net_experiments.py --dataset sisfall --model amsv2 --eval-mode loso \
  --ablation [time_only|freq_only|mspa:False|dks:False|faa:False]
```

## Architecture

### Edge System Components
- **services/fusion_runtime/**: Fall detection state machine (Standing/Falling/Lying/Unknown), sensor fusion with ZeroMQ IPC
- **services/agent_runtime/**: Local LLM agent (Qwen-1.8B/Phi-2 via Ollama) with RAG and MedicalIntentGuard
- **services/cloud_api/**: FastAPI backend with optional cloud sync
- **services/edge_gateway/**: NATS JetStream bridge for edge-cloud communication
- **src/safe_rag/**: Medical intent guardrails and vector store for RAG
- **frontend/console-app/**: Next.js 14 real-time monitoring console (Ant Design, Zustand, React Query)

### AMSNetV2 Architecture (`大创/`)
Dual-stream time-frequency neural network with:
- **DKS** (`models/modules/dks.py`): Physics-aware Dynamic Kernel Selection using biomechanical priors
- **FAA** (`models/modules/faa.py`): Fall-Aware Attention (SVM magnitude, Jerk, Jerk Rate)
- **MSPA** (`models/modules/mspa.py`): Multi-Scale Spectral Pyramid for fall-specific frequency bands
- **TFCL** (`losses/tfcl.py`): Hierarchical Time-Frequency Contrastive Learning

### Communication Stack
- **Edge IPC**: ZeroMQ (driver_main.cpp → fusion_runtime)
- **Edge-Cloud**: NATS JetStream, MQTT
- **Console Events**: WebSocket preferred (`NEXT_PUBLIC_EVENTS_MODE=ws`), JSONL fallback

## Key Conventions

### Naming
- Python: snake_case functions, PascalCase classes, 4-space indent
- Configs: lower-kebab-case filenames (e.g., `mmwave-sensor.cfg`)
- Agent modules: prefix with role (e.g., `router_fall`, `planner_vitals`)

### Commits
Format: `<type>(scope): summary` where type ∈ {docs, feat, fix, chore}

### PR Requirements
1. Run all lint/test commands above
2. Upload `logs/perf.csv` and `logs/latest_simulation.jsonl` from simulator runs
3. Note whether console uses WebSocket or JSONL fallback
4. Cite relevant plan section (plan1.md/plan2.md)

### Error Tracking
Log all errors and unfinished work in `errors.md` for centralized failure tracking.

## Critical Implementation Notes

### AMP + Gradient Accumulation (AMSNetV2)
```python
# MUST unscale before clipping to avoid NaN gradients
scaler.unscale_(optimizer)
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
scaler.step(optimizer)
```

### FFT Operations
```python
# Always use FP32 for FFT to avoid numerical errors
with _amp_autocast(False):
    X = torch.fft.rfft(x.to(torch.float32), norm='ortho')
```

### Logging
Always use `logging` module, never `print()`. Mirror test structure under `tests/` matching runtime layout.
