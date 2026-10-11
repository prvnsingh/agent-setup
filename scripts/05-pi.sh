#!/usr/bin/env bash
# Install the pi coding agent and link its config from this repo into ~/.pi/agent.
# No sudo. Safe to re-run: existing real files are moved to ~/.pi/agent/backup-<timestamp>/ once,
# then replaced by symlinks (backups live outside extensions/ so pi never loads them).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/pi"
DEST="$HOME/.pi/agent"
BACKUP="$DEST/backup-$(date +%Y%m%d-%H%M%S)"
export PATH="$HOME/.local/bin:$HOME/.local/share/mise/shims:$PATH"

command -v pi >/dev/null || curl -fsSL https://pi.dev/install.sh | sh
mkdir -p "$DEST/extensions"

link() {  # repo-relative path
  local from="$SRC/$1" to="$DEST/$1"
  if [ -e "$to" ] && [ ! -L "$to" ]; then
    mkdir -p "$(dirname "$BACKUP/$1")"; mv "$to" "$BACKUP/$1"; echo "backed up $to -> $BACKUP/$1"
  fi
  ln -sfn "$from" "$to"
  echo "linked $to"
}
for f in settings.json models.json AGENTS.md extensions/guard.ts extensions/langfuse.ts \
         extensions/sandbox.json extensions/sandbox; do
  link "$f"
done
chmod 600 "$SRC/extensions/sandbox.json"

# The sandbox extension's only dependency. No install scripts are needed (or run).
npm ci --prefix "$SRC/extensions/sandbox" --ignore-scripts --no-fund --no-audit

pi --version
echo "Done. Secrets are not linked: create ~/.config/llm/api-key (and run bin/langfuse init for tracing)."
