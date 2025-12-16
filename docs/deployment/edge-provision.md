# Edge node provisioning checklist

## Scope

Use this checklist when preparing a fresh RK3588 edge node or lab VM that mirrors the gateway-plus-agent stack.
It focuses on three pillars: configuration files (`configs/rk3588.yml`, `configs/connections.yml`) and certificate synchronization for the Edge API Gateway,
plus `.env` values that keep the console locked to WebSocket streaming (`NEXT_PUBLIC_EVENTS_WS`, `NEXT_PUBLIC_EVENTS_MODE=ws`).

## Hardware and OS prep

1. Flash Ubuntu 22.04 (server build) to NVMe/SD. Enable SSH and create an `edge` user with sudo.
2. Install base packages:

   ```bash
   sudo apt update
   sudo apt install -y python3.11 python3.11-venv git tmux net-tools
   ```

3. Clone the repository and copy `configs/rk3588.yml` plus `configs/connections.yml`. Record the `site_id` you assign in both files.

## Certificates and gateway config

1. Generate an mTLS pair for the node (or fetch from Vault):

   ```bash
   openssl req -new -nodes -x509 -days 365 \
     -subj "/CN=edge-gateway.demo" \
     -keyout certs/edge-gateway.key \
     -out certs/edge-gateway.crt
   ```

2. Copy the cert/key to `/opt/v2/certs/` on the node and update `services/edge_gateway/config.yml`:

   ```yaml
   mtls_cert_dir: /opt/v2/certs
   certificate: edge-gateway.crt
   private_key: edge-gateway.key
   ```

3. Sync the trust anchor to the console host so the browser trusts `NEXT_PUBLIC_EVENTS_WS`.

## Environment variables

1. Create `/opt/v2/.env.edge` with:

   ```bash
   NEXT_PUBLIC_EVENTS_WS=wss://edge-gateway.demo/events
   NEXT_PUBLIC_EVENTS_MODE=ws
   AGENT_DISABLE_LLM=${AGENT_DISABLE_LLM:-0}
   JETSTREAM_MODE=${JETSTREAM_MODE:-mock}
   TIMESCALE_ENABLED=${TIMESCALE_ENABLED:-0}
   ```

2. Source the file for every systemd service (`EnvironmentFile=/opt/v2/.env.edge`) so the gateway, fusion runtime, and console share the same policy.
3. When Timescale or NATS credentials change, update `configs/connections.yml` and redeploy so the fusion runtime logs the new mode.

## Validation

1. Run `python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv`.
2. Tail `logs/latest_simulation.jsonl` and confirm each event includes:
   - `metadata.jetstream_mode` reflecting the `JETSTREAM_MODE` env.
   - `metadata.timescale_enabled` honoring `TIMESCALE_ENABLED`.
   - `llm_mode` in the agent payload (`live` when Ollama is healthy, `fallback` otherwise).
3. Open the console with the `.env.local` values copied from `/opt/v2/.env.edge` and ensure it connects to `NEXT_PUBLIC_EVENTS_WS` without dropping to JSONL fallback.
