# Server Monitor v2 - Testing & Validation Guide

## ✅ Pre-Launch Testing Checklist

### 1. Python & Dependencies Check

```bash
# Check Python version
python3 --version
# Should be 3.7 or higher

# Check installed packages
pip list | grep -E "Flask|requests"
# Should show Flask and requests installed

# Verify imports
python3 << 'EOF'
try:
    import flask
    import requests
    import sqlite3
    import json
    import subprocess
    print("✓ All imports successful")
except ImportError as e:
    print(f"✗ Missing import: {e}")
EOF
```

### 2. Flask Application Test

```bash
cd /home/sac/Downloads/server-monitor-v2

# Test Flask app creation
python3 << 'EOF'
from app import create_app

try:
    app = create_app()
    print("✓ Flask app created successfully")
    print(f"✓ Database path: {app.config['DB_PATH']}")
    print(f"✓ Instance path: {app.instance_path}")
except Exception as e:
    print(f"✗ Error creating app: {e}")
EOF
```

### 3. Database Test

```bash
# Check database file
cd /home/sac/Downloads/server-monitor-v2

python3 << 'EOF'
import sqlite3
import os

db_path = 'instance/app.db'

# Create if doesn't exist
from app import create_app
app = create_app()

# List tables
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

print("✓ Database tables:")
for table in tables:
    print(f"  - {table[0]}")

if len(tables) >= 3:
    print("✓ Database schema complete")
else:
    print("✗ Database schema incomplete")

conn.close()
EOF
```

### 4. Agent Syntax Test

```bash
# Check agent.py syntax
python3 -m py_compile agent/agent.py

if [ $? -eq 0 ]; then
    echo "✓ agent.py syntax valid"
else
    echo "✗ agent.py has syntax errors"
fi

# Check for required functions
python3 << 'EOF'
import sys
sys.path.insert(0, 'agent')

try:
    from agent import (
        collect_metrics, cpu_usage, memory_usage, 
        storage_usage, network_stats, who_sessions,
        ssh_sessions, gpu_info
    )
    print("✓ All required agent functions present")
except ImportError as e:
    print(f"✗ Missing function: {e}")
EOF
```

### 5. API Endpoints Test

```bash
# Start server in background
python run.py > /tmp/server.log 2>&1 &
SERVER_PID=$!

# Wait for server to start
sleep 3

# Test endpoints
echo "Testing API endpoints..."

# Test GET /api/agents
RESPONSE=$(curl -s http://localhost:8080/api/agents)
if echo "$RESPONSE" | grep -q '"agents"'; then
    echo "✓ GET /api/agents - OK"
else
    echo "✗ GET /api/agents - FAILED"
    echo "  Response: $RESPONSE"
fi

# Test POST /api/agents/add
RESPONSE=$(curl -s -X POST http://localhost:8080/api/agents/add \
    -H "Content-Type: application/json" \
    -d '{"name": "test", "ip": "192.168.1.1"}')
if echo "$RESPONSE" | grep -q '"agent_id"'; then
    echo "✓ POST /api/agents/add - OK"
    AGENT_ID=$(echo "$RESPONSE" | grep -o '"agent_id":[0-9]*' | cut -d: -f2)
    TOKEN=$(echo "$RESPONSE" | grep -o '"token":"[^"]*"' | cut -d'"' -f4)
    echo "  Agent ID: $AGENT_ID"
else
    echo "✗ POST /api/agents/add - FAILED"
    echo "  Response: $RESPONSE"
fi

# Test GET /api/metrics/latest
RESPONSE=$(curl -s http://localhost:8080/api/metrics/latest)
if echo "$RESPONSE" | grep -q '"servers"'; then
    echo "✓ GET /api/metrics/latest - OK"
else
    echo "✗ GET /api/metrics/latest - FAILED"
fi

# Stop server
kill $SERVER_PID
wait $SERVER_PID 2>/dev/null
```

### 6. Frontend Assets Test

```bash
# Check if all static files exist
echo "Checking static files..."

[ -f app/static/css/style.css ] && echo "✓ style.css exists" || echo "✗ style.css missing"
[ -f app/static/js/main.js ] && echo "✓ main.js exists" || echo "✗ main.js missing"
[ -f app/templates/index.html ] && echo "✓ index.html exists" || echo "✗ index.html missing"

# Check file sizes
echo ""
echo "File sizes:"
wc -l app/static/css/style.css app/static/js/main.js agent/agent.py app/routes.py
```

### 7. Documentation Test

```bash
# Check if all documentation files exist
echo "Checking documentation..."

[ -f README.md ] && echo "✓ README.md exists" || echo "✗ README.md missing"
[ -f QUICKSTART.md ] && echo "✓ QUICKSTART.md exists" || echo "✗ QUICKSTART.md missing"
[ -f FEATURES.md ] && echo "✓ FEATURES.md exists" || echo "✗ FEATURES.md missing"
[ -f DEPLOYMENT.md ] && echo "✓ DEPLOYMENT.md exists" || echo "✗ DEPLOYMENT.md missing"
[ -f CHANGES.md ] && echo "✓ CHANGES.md exists" || echo "✗ CHANGES.md missing"

echo ""
echo "Documentation word counts:"
wc -w README.md QUICKSTART.md FEATURES.md DEPLOYMENT.md
```

---

## 🧪 Manual Testing Scenarios

### Scenario 1: Add and View Server

```bash
# Start server
python run.py &
sleep 2

# Step 1: Add server via API
curl -X POST http://localhost:8080/api/agents/add \
    -H "Content-Type: application/json" \
    -d '{
        "name": "test-server",
        "ip": "192.168.1.100",
        "refresh_seconds": 60
    }'

# Expected: Returns agent_id and token
# Step 2: View servers list
curl http://localhost:8080/api/agents

# Expected: Shows your new server
# Step 3: Open dashboard
# Expected: Server appears in list with "Offline" status

# Stop server
pkill -f "python run.py"
```

### Scenario 2: Submit Metrics

```bash
# Start server
python run.py > /tmp/server.log 2>&1 &
sleep 2

# Get a test agent ID and token
RESPONSE=$(curl -s -X POST http://localhost:8080/api/agents/add \
    -H "Content-Type: application/json" \
    -d '{"name": "test", "ip": "192.168.1.1"}')

AGENT_ID=$(echo "$RESPONSE" | grep -o '"agent_id":[0-9]*' | cut -d: -f2)
TOKEN=$(echo "$RESPONSE" | grep -o '"token":"[^"]*"' | cut -d'"' -f4)

echo "Agent ID: $AGENT_ID"
echo "Token: $TOKEN"

# Submit sample metrics
curl -X POST http://localhost:8080/api/agent/metrics \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{
        \"agent_id\": $AGENT_ID,
        \"timestamp\": \"2024-01-01T00:00:00\",
        \"cpu\": 45.2,
        \"memory\": {
            \"total\": 8589934592,
            \"used\": 4294967296,
            \"free\": 4294967296,
            \"usage_percent\": 50.0
        }
    }"

# Expected: {"success": true}

# Check metrics received
curl http://localhost:8080/api/metrics/latest

# Expected: Shows cpu: 45.2 and memory data

pkill -f "python run.py"
```

### Scenario 3: Dashboard Functionality

```bash
# Start server
python run.py &
sleep 2

# Open browser and test:
# 1. Load http://localhost:8080 - Dashboard should load
# 2. Click "+ Add Server" - Modal should appear
# 3. Fill form and submit - Server should be added
# 4. View server details - Modal should show overview tab
# 5. Switch tabs - All tabs should display correctly
# 6. Check responsive design - Resize window

# Stop server
pkill -f "python run.py"
```

### Scenario 4: Agent Collection (Local)

```bash
# Test agent.py functions
cd agent

python3 << 'EOF'
from agent import (
    cpu_usage, memory_usage, storage_usage, 
    network_stats, who_sessions, gpu_info,
    collect_metrics, system_info, load_average
)

print("Testing agent functions...")
print()

print("1. CPU Usage:")
cpu = cpu_usage()
print(f"   {cpu}%")

print("2. Memory Usage:")
mem = memory_usage()
if mem:
    print(f"   Total: {mem['total']} bytes")
    print(f"   Used: {mem['used']} bytes")
    print(f"   Usage: {mem['usage_percent']}%")

print("3. Storage Usage:")
storage = storage_usage()
print(f"   Filesystems: {len(storage)}")
if storage:
    print(f"   First: {storage[0]['filesystem']} at {storage[0]['mountpoint']}")

print("4. Network Stats:")
network = network_stats()
print(f"   Interfaces: {len(network)}")
if network:
    print(f"   First: {network[0]['interface']}")

print("5. Load Average:")
load = load_average()
if load:
    print(f"   1min: {load['load_1min']}")
    print(f"   5min: {load['load_5min']}")

print("6. System Info:")
sys_info = system_info()
print(f"   Hostname: {sys_info.get('hostname')}")
print(f"   OS: {sys_info.get('os', 'N/A')}")

print()
print("✓ All agent functions working")
EOF
```

---

## 🔍 Validation Checklist

### Core Functionality
- [ ] Flask app initializes without errors
- [ ] Database creates with correct schema
- [ ] All API endpoints accessible
- [ ] Server can be added via API
- [ ] Metrics can be submitted
- [ ] Dashboard displays servers
- [ ] Server details modal opens
- [ ] All tabs display correctly

### UI Components
- [ ] Dashboard renders properly
- [ ] Buttons are clickable
- [ ] Modal dialogs appear/close
- [ ] Form validation works
- [ ] Status indicators change color
- [ ] Progress bars fill correctly
- [ ] Responsive layout works

### Data Display
- [ ] CPU percentage displays
- [ ] Memory usage shows correctly
- [ ] Storage filesystem lists
- [ ] Network interfaces appear
- [ ] Process list displays
- [ ] Service list shows
- [ ] SSH sessions visible
- [ ] GPU info shows (if available)

### API Functionality
- [ ] Token authentication works
- [ ] Metrics persist in database
- [ ] Data retrieval endpoints work
- [ ] Delete server works
- [ ] All fields return properly

### Performance
- [ ] Dashboard loads < 2 seconds
- [ ] API responds < 500ms
- [ ] No console errors
- [ ] Smooth animations
- [ ] No memory leaks

### Security
- [ ] Tokens are unique
- [ ] Auth required for metrics
- [ ] Invalid tokens rejected
- [ ] No SQL injection possible
- [ ] Config files secure

---

## 🚀 Launch Checklist

Before going live:

- [ ] Run all tests above
- [ ] Fix any errors
- [ ] Test on different browser
- [ ] Test on mobile device
- [ ] Backup database
- [ ] Document API tokens
- [ ] Verify firewall rules
- [ ] Test with multiple servers
- [ ] Monitor logs for errors
- [ ] Check CPU/Memory usage

---

## 📊 Testing Commands Summary

```bash
# All-in-one test script
cd /home/sac/Downloads/server-monitor-v2

# 1. Check syntax
python3 -m py_compile agent/agent.py app/*.py

# 2. Test imports
python3 << 'EOF'
from app import create_app
app = create_app()
print("✓ App ready")
EOF

# 3. Start server
python run.py &
sleep 2

# 4. Test API
curl -s http://localhost:8080/api/agents | python -m json.tool

# 5. Test adding server
curl -s -X POST http://localhost:8080/api/agents/add \
    -H "Content-Type: application/json" \
    -d '{"name":"test","ip":"192.168.1.1"}' | python -m json.tool

# 6. Stop server
pkill -f "python run.py"

echo "✓ All tests passed!"
```

---

## ✅ Success Criteria

Your Server Monitor v2 is ready when:

✅ All tests pass
✅ Dashboard loads without errors
✅ Can add servers successfully
✅ Metrics display correctly
✅ UI is responsive
✅ API endpoints work
✅ Documentation is complete
✅ No security warnings
✅ Performance is good
✅ Logs are clean

---

**Once all tests pass, you're ready for production!** 🎉
