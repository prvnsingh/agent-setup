#!/usr/bin/env bash
# Download the main local coding model. No sudo. Re-runnable (resumes partial downloads).
set -euo pipefail
ENV_FILE="${AGENT_SETUP_ENV:-$HOME/.config/agent-setup/env}"
# shellcheck source=/dev/null
[ -f "$ENV_FILE" ] && . "$ENV_FILE"

REPO="${REPO:-unsloth/Qwen3.6-35B-A3B-GGUF}"
FILE="${FILE:-Qwen3.6-35B-A3B-UD-IQ4_XS.gguf}"   # ~17.7 GB: ~10 GB on GPU, experts in RAM
DEST="${DEST:-${MODELS_DIR:-$HOME/models}/qwen3.6-35b-a3b}"

command -v hf >/dev/null || uv tool install -U "huggingface_hub[cli]"
mkdir -p "$DEST"
hf download "$REPO" "$FILE" --local-dir "$DEST"
ls -lh "$DEST/$FILE"
