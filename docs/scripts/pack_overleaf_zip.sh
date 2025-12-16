#!/usr/bin/env bash
set -euo pipefail

# Usage: ./pack_overleaf_zip.sh [staging_dir] [output_zip]
# Defaults match Codex pipeline expectations.
STAGE=${1:-/workspace/overleaf_staging}
OUT_ZIP=${2:-/workspace/artifacts/overleaf_upload.zip}
REPO_DIR=${REPO_DIR:-/workspace/repo}
ARTIFACTS_DIR=${ARTIFACTS_DIR:-/workspace/artifacts}

# Clean staging
rm -rf "$STAGE"
mkdir -p "$STAGE"

copy_dir_filtered() {
  local src="$1"
  local dst="$2"
  if [ -d "$src" ]; then
    mkdir -p "$dst"
    # use tar to preserve structure while excluding common noise
    tar -cf - \
      --exclude='.git' \
      --exclude='.github' \
      --exclude='node_modules' \
      --exclude='venv' \
      --exclude='__pycache__' \
      --exclude='outputs' \
      -C "$src" . | tar -xf - -C "$dst"
  fi
}

# 1) Copy LaTeX / paper sources (or fall back to docs)
if [ -d "$REPO_DIR/paper" ]; then
  copy_dir_filtered "$REPO_DIR/paper" "$STAGE"
elif [ -d "$REPO_DIR/docs" ]; then
  copy_dir_filtered "$REPO_DIR/docs" "$STAGE"
else
  echo "Warning: no paper/ or docs/ directory found under $REPO_DIR"
fi

# 2) Copy generated figures & tables if present
mkdir -p "$STAGE/figures" "$STAGE/tables"
copy_dir_filtered "$ARTIFACTS_DIR/figures" "$STAGE/figures"
copy_dir_filtered "$ARTIFACTS_DIR/tables" "$STAGE/tables"

# 3) Copy stat_results, report, references if they exist
for f in stat_results.json references.bib amsnetv2_report.md TRAINING_RESULTS_SUMMARY.md; do
  if [ -f "$ARTIFACTS_DIR/$f" ]; then
    cp -f "$ARTIFACTS_DIR/$f" "$STAGE/$f"
  fi
done

# Ensure references.bib exists (fallback from paper/)
if [ ! -f "$STAGE/references.bib" ] && [ -f "$REPO_DIR/paper/references.bib" ]; then
  cp "$REPO_DIR/paper/references.bib" "$STAGE/references.bib"
fi

# 4) Create manifest.json with git commit hash if available
GIT_COMMIT="unknown"
if [ -d "$REPO_DIR/.git" ]; then
  GIT_COMMIT=$(git -C "$REPO_DIR" rev-parse --short HEAD 2>/dev/null || echo "unknown")
fi

cat > "$STAGE/manifest.json" <<EOF
{
  "project": "AMSNetV2",
  "manuscript": "main.tex",
  "figures_dir": "figures",
  "tables_dir": "tables",
  "code_version": "$GIT_COMMIT",
  "created_by": "Codex Agent",
  "created_at": "$(date -Iseconds)"
}
EOF

# 5) Clean up unwanted large files before zipping
find "$STAGE" -type f \( -iname '*.pth' -o -iname '*.ckpt' -o -iname '*.pt' -o -iname '*.tar.gz' -o -iname '*.zip' \) -delete || true

# 6) Create zip (exclude git/venv/node_modules/cache/log-heavy patterns)
rm -f "$OUT_ZIP"
pushd "$STAGE" >/dev/null
zip -r -X "$OUT_ZIP" . \
  -x '*.git*' -x '__pycache__/*' -x 'venv/*' -x 'node_modules/*' -x '*/.DS_Store' \
  -x 'outputs/*' -x 'release_bundle/*' -x '*.log' >/dev/null
popd >/dev/null

# 7) Report
echo "Created ZIP: $OUT_ZIP"
du -h "$OUT_ZIP" 2>/dev/null || ls -lh "$OUT_ZIP"
echo "Contents (first 50 entries):"
unzip -l "$OUT_ZIP" | sed -n '1,50p'
