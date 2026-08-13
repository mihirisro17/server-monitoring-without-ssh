# Server Monitor v2 - Quick Start Guide

## 🎯 Get Started in 5 Minutes

### Step 1: Start the Central Server

```bash
cd /home/sac/Downloads/server-monitor-v2
pip install -r requirements.txt
python run.py
```

Open browser: **http://localhost:8080**

### Step 2: Add Your First Server

1. Click **"+ Add Server"** button
2. Fill in:
   - **Server Name**: web-server-01
   - **IP Address**: 192.168.1.100
   - **Refresh Interval**: 60 (seconds)
3. Click "Add Server"
4. **Copy the generated Agent ID and Token** - you'll need these!

### Step 3: Install Agent on Target Server

```bash
# SSH to target server
ssh user@192.168.1.100

# Create directory
sudo mkdir -p /opt/server-agent

# Copy agent files from your monitoring server
# (Option 1: Via SCP from your local machine)
scp -r /home/sac/Downloads/server-monitor-v2/agent/* user@192.168.1.100:/opt/server-agent/

# Create config file with your Agent ID and Token
sudo tee /opt/server-agent/config.json > /dev/null << 'EOF'
{
  "central_url": "http://192.168.1.50:8080",
  "agent_id": 1,
  "token": "your_token_here",
  "refresh_seconds": 60
}
EOF

# Test the agent
python3 /opt/server-agent/agent.py

# Press Ctrl+C after 5 seconds to stop

# Install as systemd service
sudo cp /opt/server-agent/systemd/server-agent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable server-agent.service
sudo systemctl start server-agent.service

# Verify it's running
sudo systemctl status server-agent.service
```

### Step 4: View Your Server in Dashboard

1. Refresh the browser at **http://localhost:8080**
2. You should see your server in the list
3. Click on it to view detailed metrics!

## 🚀 Bulk Installation (Multiple Servers)

### Create Server List

Create `/home/sac/Downloads/server-monitor-v2/scripts/servers.txt`:

```
web01:192.168.1.10
web02:192.168.1.11
db01:192.168.1.20
cache01:192.168.1.30
```

### Run Bulk Install

```bash
cd /home/sac/Downloads/server-monitor-v2/scripts
chmod +x bulk_install.sh

./bulk_install.sh servers.txt http://192.168.1.50:8080 ubuntu 60
```

The script will:
- ✅ Validate connectivity to each server
- ✅ Register servers in the central system
- ✅ Copy agent files
- ✅ Configure and start the agent
- ✅ Setup systemd service for auto-start

## 📊 Dashboard Features

### Server List View
- **Status Indicator**: Green dot = Online, Red = Offline
- **Quick Stats**: CPU %, Memory %, IP Address, Last Seen
- **Progress Bars**: Visual CPU and Memory usage

### Server Details (Click a Server)

#### Overview Tab
- System info (Hostname, OS, Kernel)
- CPU and Memory usage with charts
- Load average
- Uptime information

#### Storage Tab
- Disk usage per filesystem
- Mount points and percentages
- Free/Used space

#### Network Tab
- Network interface stats
- RX/TX bytes and packets
- Active connection states

#### Processes Tab
- Top 15 CPU-using processes
- Top 15 Memory-using processes
- PID and command details

#### Services Tab
- Running services list
- Failed services (highlighted in red)

#### SSH Sessions Tab
- Active user sessions
- Login time and source IP
- **Logout/Kill button** to disconnect users

#### GPU Tab (if available)
- GPU device information
- Utilization percentage
- Memory usage
- Temperature

## 🔧 Configuration

### Change Refresh Interval

Edit `config.json` on agent:
```json
{
  "central_url": "http://monitoring-server:8080",
  "agent_id": 1,
  "token": "your_token",
  "refresh_seconds": 30   // Change this (lower = more frequent)
}
```

Then restart: `sudo systemctl restart server-agent`

### Change Central Server Port

Edit `run.py`:
```python
app.run(host='0.0.0.0', port=8000, debug=True)  # Change port here
```

## 🐛 Quick Troubleshooting

### Agent not showing in dashboard?

```bash
# On target server
journalctl -u server-agent -n 20  # View last 20 log lines

# Or run directly to see errors
python3 /opt/server-agent/agent.py
```

### Check agent config
```bash
cat /opt/server-agent/config.json
# Verify central_url is reachable
curl http://monitoring-server:8080/api/agents
```

### Agent can't connect to central server?

```bash
# On target server, test connectivity
ping <central-server-ip>
curl http://<central-server>:8080/api/agents
```

## 📈 What Gets Monitored

| Metric | Update Frequency | What You Get |
|--------|------------------|--------------|
| **CPU** | Every refresh | Real-time usage % |
| **Memory** | Every refresh | Total/Used/Free/Cached |
| **Storage** | Every refresh | Disk usage per filesystem |
| **Network** | Every refresh | Interface stats, bytes/packets |
| **Processes** | Every refresh | Top CPU & Memory consumers |
| **Services** | Every refresh | Running/Failed services |
| **SSH Sessions** | Every refresh | Active users & login info |
| **GPU** | Every refresh | Utilization & memory (if NVIDIA) |

## 🎨 Customization

### Change Dark Theme Colors

Edit `app/static/css/style.css` - Look for `:root` section:
```css
:root{
  --bg:#07111f;              /* Background color */
  --accent:#60a5fa;          /* Primary accent */
  --accent2:#22c55e;         /* Success/online color */
  --danger:#ef4444;          /* Error/offline color */
}
```

### Add More Servers

Just click **"+ Add Server"** and repeat steps 2-4 above.

## 🚀 Production Deployment

### Use Reverse Proxy (Nginx)

```nginx
server {
    listen 80;
    server_name monitoring.example.com;
    
    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### Use HTTPS

```bash
sudo certbot certonly --standalone -d monitoring.example.com
# Update nginx to use SSL certificate
```

### Run as Service

```bash
sudo tee /etc/systemd/system/server-monitor.service > /dev/null << 'EOF'
[Unit]
Description=Server Monitor Dashboard
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/home/sac/Downloads/server-monitor-v2
ExecStart=/usr/bin/python3 /home/sac/Downloads/server-monitor-v2/run.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable server-monitor.service
sudo systemctl start server-monitor.service
```

## 📞 Need Help?

1. Check logs: `journalctl -u server-agent -f`
2. Verify connectivity: `ping <server>` and `curl <central-url>`
3. Check config files for typos
4. Ensure Python 3.6+ is installed on target servers

---

**🎉 You're all set! Happy monitoring!**
