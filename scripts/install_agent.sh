#!/usr/bin/env bash
set -e
TARGET="$1"
if [ -z "$TARGET" ]; then echo "usage: bash scripts/install_agent.sh user@host"; exit 1; fi
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ssh "$TARGET" "mkdir -p /opt/server-agent"
scp "$ROOT_DIR/agent/agent.py" "$TARGET:/opt/server-agent/agent.py"
scp "$ROOT_DIR/agent/utils.py" "$TARGET:/opt/server-agent/utils.py"
scp "$ROOT_DIR/agent/config.example.json" "$TARGET:/opt/server-agent/config.json"
scp "$ROOT_DIR/agent/systemd/server-agent.service" "$TARGET:/opt/server-agent/server-agent.service"
ssh "$TARGET" "python3 -m venv /opt/server-agent/.venv && /opt/server-agent/.venv/bin/pip install requests pyinstaller || true"
ssh "$TARGET" "sudo cp /opt/server-agent/server-agent.service /etc/systemd/system/server-agent.service && sudo systemctl daemon-reload && sudo systemctl enable server-agent && sudo systemctl restart server-agent"