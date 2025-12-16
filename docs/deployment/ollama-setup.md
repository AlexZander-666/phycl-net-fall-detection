# Ollama setup for RK3588 and lab hosts

## Objectives

This runbook explains how to install and harden Ollama on RK3588 dev boards or lab VMs so the agent runtime can stream fall summaries without touching the public cloud.
It also documents the environment variables that control LLM fallback (`AGENT_DISABLE_LLM`) and the console streaming endpoint (`NEXT_PUBLIC_EVENTS_WS`, `NEXT_PUBLIC_EVENTS_MODE`).

## Prerequisites

- Ubuntu 22.04 (ARM64 for RK3588, x86_64 for lab hosts) with sudo access.
- At least 16 GB of RAM and 20 GB free disk space for model weights.
- Access to the private registry or mirror that contains `qwen2.5:1.5b` or equivalent quantized models.

## Installation steps

1. Update the base packages:

   ```bash
   sudo apt update && sudo apt install -y build-essential curl git
   ```

2. Install Ollama (ARM64 build for RK3588):

   ```bash
   curl -fsSL https://ollama.com/download/ollama-linux-arm64.sh | sh
   sudo systemctl enable --now ollama
   ```

3. Pull the required models (repeat for every quantized variant you plan to ship):

   ```bash
   ollama pull qwen2.5:1.5b
   ollama pull qwen2.5:1.5b-instruct
   ```

4. Harden the runtime:
   - Create `/etc/ollama.env` with `OLLAMA_ORIGINS=http://127.0.0.1:11434` to block remote callers.
   - Set `AGENT_DISABLE_LLM=1` in `/etc/environment` on staging boxes so the agent runtime exercises the fallback path by default.

## Console and agent environment variables

Add the following to the `.env` or `.env.local` files that drive `frontend/console-app` and to the service supervisors on the edge node:

```bash
NEXT_PUBLIC_EVENTS_WS=ws://edge-gateway.local/events
NEXT_PUBLIC_EVENTS_MODE=ws
AGENT_DISABLE_LLM=0            # flip to 1 when Ollama is offline
JETSTREAM_MODE=mock            # override via configs/connections.yml
TIMESCALE_ENABLED=0
```

## Verification

1. Confirm the API is reachable:

   ```bash
   curl http://127.0.0.1:11434/api/generate -d '{"model":"qwen2.5:1.5b","prompt":"hi","stream":false}'
   ```

2. Run the simulator with the new connection profile:

   ```bash
   python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv
   ```

   The logs should show `Fusion JetStream mode=mock` when `JETSTREAM_MODE=mock` and `llm_mode: live` in the agent response payloads.
   If `AGENT_DISABLE_LLM=1`, verify that `llm_mode: fallback` appears and the fallback template text is returned.
