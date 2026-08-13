# Server Monitor v2

A lightweight server monitoring system with a central Flask app and a small agent on each server. It collects live system metrics, SSH session info, running services, failed services, process lists, and GPU data when available.

## Overview

```mermaid
flowchart LR
    A[Central Flask App] --> B[Add Server / Register Agent]
    B --> C[Generate agent_id + token]
    C --> D[Copy agent files to target server]
    D --> E[Write config.json]
    E --> F[Start agent service]
    F --> G[Agent collects metrics]
    G --> H[POST metrics to central app]
    H --> I[Dashboard / API]
```

## Components

| Component | Purpose | Main files |
|---|---|---|
| Central app | Stores servers, receives metrics, shows dashboard | `run.py`, `app/` |
| Agent | Collects metrics on each server and sends them | `agent/agent.py`, `agent/utils.py` |
| Installer | Automates registration and deployment | `scripts/auto_install.sh` |
| Database | Stores agents, metrics, and history | `instance/app.db` |

## What it collects

| Category | Example fields |
|---|---|
| CPU | usage percent |
| RAM | total, used, free, cached, usage percent |
| Storage | filesystem, size, used, available, mountpoint |
| Uptime | human uptime, boot time |
| Load | 1m, 5m, 15m averages |
| Network | interfaces, RX/TX bytes and packets |
| SSH sessions | `who` output, login history from `last` |
| Services | running services, failed services |
| Processes | top CPU, top memory, current process list |
| GPU | `nvidia-smi` output if NVIDIA GPU is present |

## How it works

| Step | What happens |
|---|---|
| 1 | You start the central Flask app on one machine. |
| 2 | You register a server manually or with the installer. |
| 3 | The app creates an `agent_id` and a token. |
| 4 | The installer copies the agent files to the target host. |
| 5 | The installer writes `config.json` with the central URL and token. |
| 6 | The agent starts as a user service. |
| 7 | The agent gathers metrics every refresh interval. |
| 8 | The agent sends JSON to `/api/agent/metrics`. |
| 9 | The central app saves the metrics in SQLite. |
| 10 | The dashboard reads data from the API and shows it. |

## Folder structure

```text
server-monitor-v2/
├─ app/
│  ├─ __init__.py
│  ├─ db.py
│  ├─ models.py
│  ├─ routes.py
│  ├─ utils.py
│  ├─ static/
│  │  └─ js/
│  │     └─ main.js
│  └─ templates/
│     ├─ index.html
│     └─ servers.html
├─ agent/
│  ├─ agent.py
│  ├─ utils.py
│  ├─ config.example.json
│  └─ systemd/
│     └─ server-agent.service
├─ scripts/
│  ├─ init_db.py
│  ├─ auto_install.sh
│  └─ install_agent.sh
├─ instance/
│  └─ app.db
├─ run.py
├─ requirements.txt
└─ README.md
```

## Central app setup

### 1) Go to the project root
```bash
cd ~/Downloads/server-monitor-v2
```

### 2) Create a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3) Install dependencies
```bash
pip install -r requirements.txt
```

### 4) Initialize the database
```bash
python scripts/init_db.py
```

### 5) Start the app
```bash
python run.py
```

### 6) Open the dashboard
Go to:

```text
http://<central-ip>:8080
```

## Manual server add

Use the API to create a server record and get the token:

```bash
curl -X POST http://192.168.3.202:8080/api/agents/add \
  -H "Content-Type: application/json" \
  -d '{"name":"server-v","ip":"192.168.3.100","refresh_seconds":60}'
```

Example response:

```json
{
  "success": true,
  "agent_id": 2,
  "token": "b8806a1f0066d992d1ae05874a45bde297db3cc6f798e182"
}
```

## Auto install

The auto installer does everything in one command:

```bash
CENTRAL_URL=http://192.168.3.202:8080 bash scripts/auto_install.sh sac@192.168.3.100 server-v 192.168.3.100
```

### What it does internally

| Action | Result |
|---|---|
| Calls `/api/agents/add` | Creates `agent_id` and token |
| Copies `agent.py` and `utils.py` | Places agent files on target server |
| Writes `config.json` | Stores central URL, token, and agent ID |
| Installs user service | Starts agent on boot/login |
| Restarts service | Agent begins sending metrics |

## Agent config

`~/server-agent/config.json` looks like this:

```json
{
  "central_url": "http://192.168.3.202:8080",
  "agent_id": 2,
  "token": "your-token-here",
  "refresh_seconds": 60
}
```

## Agent behavior

| Interval | What the agent does |
|---|---|
| On start | Reads config and collects first snapshot |
| Every refresh interval | Collects metrics again |
| Each send | POSTs data to central app |
| If GPU exists | Includes `nvidia-smi` data |
| If SSH users exist | Includes `who` and `last` details |

## API endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | GET | Dashboard home |
| `/servers` | GET | Server list page |
| `/api/agents` | GET | List registered agents |
| `/api/agents/add` | POST | Create a new agent and token |
| `/api/agents/register` | POST | Alias for add |
| `/api/agents/<id>/config` | GET | Fetch agent config |
| `/api/agent/metrics` | POST | Receive metrics from agent |
| `/api/metrics/latest` | GET | Get latest metrics for all servers |
| `/api/server_details` | GET | Alias for latest metrics |

## Dashboard data layout

| Section | Typical data shown |
|---|---|
| Server header | name, IP, refresh interval, last seen |
| CPU | percentage usage |
| RAM | total, used, free, usage percent |
| Storage | mountpoints and usage |
| Uptime | human uptime, boot time |
| Load | 1m, 5m, 15m load |
| Network | interfaces, RX/TX bytes and packets |
| SSH sessions | current `who` entries |
| Login history | `last` output |
| Services | running and failed services |
| Processes | top CPU and memory processes |
| GPU | `nvidia-smi` summary |

## Visual flow

```mermaid
sequenceDiagram
    participant U as User
    participant C as Central App
    participant I as Installer
    participant S as Server Agent

    U->>C: Register server
    C-->>U: agent_id + token
    I->>C: POST /api/agents/add
    I->>S: Copy files + config
    S->>S: Collect metrics locally
    S->>C: POST /api/agent/metrics
    C->>C: Store in SQLite
    U->>C: Open dashboard
```

## Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `Connection refused` | Central app not reachable | Start app on `0.0.0.0:8080`, open firewall |
| `name and ip required` | Installer sent empty fields | Pass both name and IP explicitly |
| `scp: No such file or directory` | Wrong local path | Run installer from project root |
| Agent not starting | User service issue | Check `systemctl --user status server-agent` |
| No GPU info | No NVIDIA tools or GPU | Install NVIDIA tools or ignore |

## Recommended workflow

1. Start the central app.
2. Add one server manually and verify data appears.
3. Use the auto installer for the rest of the servers.
4. Confirm the agent service is running on each host.
5. Open the dashboard and verify all sections.
6. Extend the UI later with charts or process kill actions.

## Example server lifecycle

| Phase | What you do | What happens |
|---|---|---|
| Register | Add server in central app | Agent ID and token created |
| Deploy | Run installer | Files copied to target server |
| Configure | Save config.json | Agent knows where to send data |
| Start | Start service | Agent begins monitoring |
| View | Open dashboard | Latest metrics are displayed |

## Security notes

- The token identifies the agent to the central app.
- Keep `config.json` private on each server.
- Use SSH access only for deployment.
- For production, put Flask behind a real web server.

## Next improvements

- Add charts for CPU, RAM, and storage history.
- Add process kill buttons in the UI.
- Add audit logging for SSH session tracking.
- Build a standalone compiled agent binary.
