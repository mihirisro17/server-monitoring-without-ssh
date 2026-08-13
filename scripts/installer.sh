#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "usage: CENTRAL_URL=http://x.x.x.x:8080 bash scripts/auto_install.sh user@host name [ip]"
  exit 1
fi

TARGET="$1"
NAME="$2"
IP="${3:-$(echo "$TARGET" | cut -d@ -f2)}"
CENTRAL_URL="${CENTRAL_URL:-http://127.0.0.1:8080}"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TMP_JSON="$(mktemp)"
trap 'rm -f "$TMP_JSON" /tmp/server-agent-config.json' EXIT

curl -sS -X POST "$CENTRAL_URL/api/agents/add"   -H 'Content-Type: application/json'   --data-binary "$(cat <<EOF
{"name":"$NAME","ip":"$IP","refresh_seconds":60}
EOF
)" > "$TMP_JSON"

AGENT_ID=$(python3 - <<'PY' "$TMP_JSON"
import json,sys
with open(sys.argv[1]) as f:
    d=json.load(f)
print(d.get('agent_id',''))
PY
)
TOKEN=$(python3 - <<'PY' "$TMP_JSON"
import json,sys
with open(sys.argv[1]) as f:
    d=json.load(f)
print(d.get('token',''))
PY
)

if [ -z "$AGENT_ID" ] || [ -z "$TOKEN" ]; then
  echo "Failed to create agent"
  cat "$TMP_JSON"
  exit 1
fi

echo "Created agent_id=$AGENT_ID"
ssh "$TARGET" "mkdir -p ~/server-agent"
scp "$ROOT_DIR/agent/agent.py" "$TARGET:~/server-agent/agent.py"
scp "$ROOT_DIR/agent/utils.py" "$TARGET:~/server-agent/utils.py"
cat > /tmp/server-agent-config.json <<EOF
{"central_url":"$CENTRAL_URL","agent_id":$AGENT_ID,"token":"$TOKEN","refresh_seconds":60}
EOF
scp /tmp/server-agent-config.json "$TARGET:~/server-agent/config.json"
ssh "$TARGET" "python3 -m venv ~/server-agent/.venv && ~/server-agent/.venv/bin/pip install --quiet requests && mkdir -p ~/.config/systemd/user && cat > ~/.config/systemd/user/server-agent.service <<'EOF'
[Unit]
Description=Server Agent
After=network.target

[Service]
Type=simple
WorkingDirectory=%h/server-agent
ExecStart=%h/server-agent/.venv/bin/python %h/server-agent/agent.py
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload && systemctl --user enable server-agent && systemctl --user restart server-agent"

echo "Done. Agent installed and started on $TARGET"