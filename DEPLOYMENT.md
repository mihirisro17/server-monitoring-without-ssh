# Deployment Checklist & Setup Guide

## ✅ Pre-Deployment Checklist

### System Requirements
- [ ] Python 3.7+ installed on central server
- [ ] Python 3.6+ installed on agent servers
- [ ] SSH access available to target servers
- [ ] Network connectivity between central and agents
- [ ] SQLite3 available on central server
- [ ] 100MB+ disk space for database
- [ ] Port 8080 available (or custom port)

### Security
- [ ] Change Flask SECRET_KEY in `run.py` for production
- [ ] Setup firewall rules for port 8080
- [ ] Consider HTTPS with reverse proxy
- [ ] Backup agent tokens securely
- [ ] Setup log rotation for systemd services

## 🚀 Deployment Steps

### Step 1: Prepare Central Server

```bash
# 1. Install dependencies
cd /home/sac/Downloads/server-monitor-v2
pip install -r requirements.txt

# 2. Initialize database (automatic on first run)
python run.py
# Press Ctrl+C after startup message

# 3. Create instance directory for database
mkdir -p instance/

# 4. Verify Flask is working
python -c "from app import create_app; app = create_app(); print('✓ Flask app created successfully')"
```

### Step 2: Test Central Server

```bash
# Start the server
python run.py

# In another terminal, test API
curl http://localhost:8080/api/agents
# Should return: {"agents": []}

# Test adding a server via curl
curl -X POST http://localhost:8080/api/agents/add \
  -H "Content-Type: application/json" \
  -d '{"name": "test-server", "ip": "192.168.1.100", "refresh_seconds": 60}'
```

### Step 3: Prepare Agent for Single Server

```bash
# SSH to target server
ssh user@target-ip

# Create directory
sudo mkdir -p /opt/server-agent
sudo chown $(id -u):$(id -g) /opt/server-agent

# Copy agent files
# From your central server:
cd /home/sac/Downloads/server-monitor-v2
scp -r agent/*.py user@target-ip:/opt/server-agent/

# Create config.json with values from central server
ssh user@target-ip << 'EOF'
cat > /opt/server-agent/config.json << 'CONFIG'
{
  "central_url": "http://central-server-ip:8080",
  "agent_id": 1,
  "token": "your_token_here",
  "refresh_seconds": 60
}
CONFIG
chmod 600 /opt/server-agent/config.json
EOF
```

### Step 4: Test Agent Communication

```bash
# On agent server
python3 /opt/server-agent/agent.py &

# Wait 5 seconds
sleep 5

# On central server, check metrics received
curl http://localhost:8080/api/metrics/latest

# Should show your server's data
kill %1  # Kill the agent
```

### Step 5: Setup Systemd Service (Optional but Recommended)

```bash
# On agent server
sudo tee /etc/systemd/system/server-agent.service > /dev/null << 'EOF'
[Unit]
Description=Server Monitor Agent
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/server-agent/agent.py
Restart=always
RestartSec=10
User=root

[Install]
WantedBy=multi-user.target
EOF

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable server-agent.service
sudo systemctl start server-agent.service

# Verify
sudo systemctl status server-agent.service
```

### Step 6: Bulk Deployment (Multiple Servers)

```bash
# Create servers.txt with your server list
cat > scripts/servers.txt << 'EOF'
web01:192.168.1.10
web02:192.168.1.11
db01:192.168.1.20
EOF

# Run bulk install
cd scripts
chmod +x bulk_install.sh
./bulk_install.sh servers.txt http://central-server-ip:8080 ubuntu 60

# Monitor installation progress
```

### Step 7: Verify Deployment

```bash
# Check central server
curl http://localhost:8080/api/metrics/latest | python -m json.tool

# Should show all servers with metrics

# Check agent status on target
sudo systemctl status server-agent.service

# Check agent logs
sudo journalctl -u server-agent.service -n 20
```

## 🌐 Production Setup with Nginx

### 1. Install Nginx

```bash
sudo apt-get install nginx
```

### 2. Create Nginx Config

```bash
sudo tee /etc/nginx/sites-available/server-monitor << 'EOF'
upstream server_monitor {
    server 127.0.0.1:8080;
}

server {
    listen 80;
    server_name monitoring.example.com;
    client_max_body_size 10M;

    location / {
        proxy_pass http://server_monitor;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        proxy_buffering off;
    }

    location /static/ {
        alias /home/sac/Downloads/server-monitor-v2/app/static/;
        expires 30d;
    }
}
EOF

# Enable site
sudo ln -s /etc/nginx/sites-available/server-monitor /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 3. Setup HTTPS with Let's Encrypt

```bash
sudo apt-get install certbot python3-certbot-nginx
sudo certbot --nginx -d monitoring.example.com
# Follow prompts
```

## 🔧 Configuration Management

### Central Server Settings

Edit `run.py`:
```python
# Change these for production
app.config['SECRET_KEY'] = 'your-secret-key-here'  # Generate a random key
app.run(host='0.0.0.0', port=8080, debug=False)   # Set debug=False in production
```

### Agent Settings

Edit `agent/config.json`:
```json
{
  "central_url": "https://monitoring.example.com",  // Use HTTPS in production
  "agent_id": 1,
  "token": "your_secure_token",
  "refresh_seconds": 60  // Adjust based on your needs
}
```

## 📊 Database Management

### Backup Database

```bash
# Backup database
cp instance/app.db instance/app.db.backup-$(date +%Y%m%d)

# Backup before major upgrades
```

### Archive Old Metrics

```bash
# Keep only last 30 days of metrics
sqlite3 instance/app.db << EOF
DELETE FROM metrics 
WHERE timestamp < datetime('now', '-30 days');
VACUUM;
EOF
```

## 🔍 Monitoring the Monitor

### Check Central Server Health

```bash
# Check if service is running
systemctl status server-monitor

# Check disk usage
df -h /home/sac/Downloads/server-monitor-v2/instance/

# Check database size
du -sh instance/app.db

# Check for errors
grep -i error /var/log/server-monitor.log
```

### Check Agent Health

```bash
# On each agent server
systemctl status server-agent.service

# Check connectivity
curl http://central-server:8080/api/agents | grep YOUR_SERVER_IP

# Monitor logs
journalctl -u server-agent.service -f
```

## 🚨 Troubleshooting Deployment

### Agent Won't Start

```bash
# Check config syntax
python3 -m json.tool /opt/server-agent/config.json

# Check permissions
ls -la /opt/server-agent/

# Test directly
python3 /opt/server-agent/agent.py

# Check logs
sudo journalctl -u server-agent.service -n 50
```

### Metrics Not Appearing

```bash
# Verify connectivity
ping central-server-ip
curl http://central-server:8080/api/agents

# Check agent logs
journalctl -u server-agent.service -f

# Monitor network traffic
tcpdump -i any port 8080

# Check central server logs
tail -f /var/log/server-monitor.log
```

### High CPU Usage

```bash
# Reduce refresh interval
# Edit config.json: increase refresh_seconds

# Restart agent
sudo systemctl restart server-agent.service

# Monitor resource usage
top -p $(pidof python3)
```

## 📈 Scaling Considerations

### For 10-50 Servers
- Single central server sufficient
- Database: SQLite fine
- Memory: 512MB+ recommended
- Storage: 1GB/month per server (approximate)

### For 50-200 Servers
- Consider database archival
- Increase refresh intervals
- Monitor central server resources
- Consider PostgreSQL instead of SQLite

### For 200+ Servers
- Distribute agents across regions
- Use load balancer
- Archive metrics daily
- Consider enterprise monitoring (Prometheus, Grafana)

## ✅ Post-Deployment Verification

- [ ] Central server running and accessible
- [ ] Database initialized successfully
- [ ] At least one agent connected
- [ ] Metrics appearing in dashboard
- [ ] SSH session killing works
- [ ] Process list displays correctly
- [ ] GPU info shows (if available)
- [ ] Storage metrics accurate
- [ ] Network stats updating
- [ ] All services monitoring

## 🔒 Security Checklist

- [ ] Changed Flask SECRET_KEY
- [ ] Firewall rules configured
- [ ] HTTPS enabled (in production)
- [ ] Tokens stored securely
- [ ] Regular database backups
- [ ] Log rotation enabled
- [ ] SSH key-based auth required
- [ ] Network segmentation (optional)
- [ ] Monitoring access logs

## 📝 Documentation Created

- [x] README.md - Complete project documentation
- [x] QUICKSTART.md - Quick start guide
- [x] FEATURES.md - Feature list
- [x] This file - Deployment checklist
- [x] Inline code comments
- [x] API endpoint documentation
- [x] Configuration examples

## 🎯 Final Steps

1. [ ] Test the entire system end-to-end
2. [ ] Backup all configurations
3. [ ] Document your setup
4. [ ] Setup monitoring alerts (future enhancement)
5. [ ] Train team on using the dashboard
6. [ ] Schedule regular backups
7. [ ] Plan for capacity growth

---

**Deployment complete! Your monitoring system is ready to use.** 🎉

For issues, refer to the README.md and FEATURES.md files.
