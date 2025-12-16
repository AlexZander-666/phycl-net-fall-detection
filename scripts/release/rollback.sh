#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: scripts/release/rollback.sh [--dry-run]

This Stage 1 placeholder simulates the rollback pipeline so that higher
level automation can be wired while the actual release packaging is still
under construction.
EOF
}

DRY_RUN=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

log() {
  printf '[rollback] %s\n' "$*"
}

log "starting rollback workflow (dry_run=${DRY_RUN})"

if [[ "${DRY_RUN}" == "true" ]]; then
  log "dry-run enabled, printing planned steps only"
fi

log "Step 1: stopping running services (placeholder)"
log "Step 2: restoring previous release artifacts (placeholder)"
log "Step 3: running smoke tests (placeholder)"

log "rollback simulation completed"
