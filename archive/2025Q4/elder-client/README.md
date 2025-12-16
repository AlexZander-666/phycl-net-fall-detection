# Elder client skeleton

Tauri + React desktop shell that lives next to the RK3588 agent runtime. It connects
to `/agent/v1/session`, `/agent/v1/chat`, and the local gRPC relay documented in
`docs/backend_dev_flow.md`.

## Commands

```bash
pnpm install
pnpm dev          # vite dev server for UI development
pnpm tauri        # launches tauri-shell once Rust toolchain is installed
pnpm build
```

## Environment

Duplicate `.env.example` and point the variables to the on-device Agent Runtime.
The app expects an embedded gRPC/WebSocket bridge to stream router/planner results
and to render the privacy disclaimers defined in `docs/frontend_dev_flow.md` §7.
