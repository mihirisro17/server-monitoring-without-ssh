#!/bin/bash

###############################################################################
# Server Monitor v2 - Bulk Installation Script
# This script installs and configures the monitoring agent on multiple servers
# 
# Usage: ./bulk_install.sh <server_list_file> <central_server_url> <username>
# 
# server_list_file format (one per line):
#   hostname:ip
#   example: web01:192.168.1.10
#
###############################################################################

set -e

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
AGENT_DIR="$PROJECT_DIR/agent"
CENTRAL_SERVER="${2:-http://127.0.0.1:8080}"
SSH_USER="${3:-root}"
REFRESH_SECONDS="${4:-60}"

# Check arguments
if [ $# -lt 1 ]; then
    echo -e "${RED}Usage: $0 <server_list_file> [central_server_url] [ssh_username] [refresh_seconds]${NC}"
    echo ""
    echo "Example:"
    echo "  $0 servers.txt http://monitoring.example.com:8080 ubuntu 60"
    echo ""
    echo "Server list file format (one entry per line):"
    echo "  hostname:ip"
    echo "  web01:192.168.1.10"
    echo "  db01:192.168.1.20"
    exit 1
fi

SERVER_LIST_FILE="$1"

if [ ! -f "$SERVER_LIST_FILE" ]; then
    echo -e "${RED}Error: Server list file not found: $SERVER_LIST_FILE${NC}"
    exit 1
fi

SUDO_PASS=""
if [ "$SSH_USER" != "root" ]; then
    echo ""
    read -s -p "Enter sudo password for $SSH_USER: " SUDO_PASS
    echo ""
fi

# Function to print colored output
print_header() {
    echo -e "${BLUE}===================================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}===================================================${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

run_remote_sudo() {
    local cmd="$1"
    if [ "$SSH_USER" = "root" ]; then
        ssh -o StrictHostKeyChecking=no "$SSH_USER@$ip" "$cmd"
    else
        printf '%s\n' "$SUDO_PASS" | ssh -tt -o StrictHostKeyChecking=no "$SSH_USER@$ip" "sudo -S bash -lc '$cmd'"
    fi
}

# Function to install agent on a single server
install_agent() {
    local hostname="$1"
    local ip="$2"
    
    echo ""
    print_header "Installing on: $hostname ($ip)"
    
    # Check if server is reachable
    if ! ping -c 1 "$ip" &> /dev/null; then
        print_error "Server unreachable: $hostname ($ip)"
        return 1
    fi
    print_success "Server is reachable"
    
    # Check SSH access
    if ! ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no "$SSH_USER@$ip" "echo 'SSH connection OK'" &> /dev/null; then
        print_error "Cannot SSH into $hostname ($ip) as user $SSH_USER"
        return 1
    fi
    print_success "SSH connection successful"
    
    # Create remote directory (with sudo if needed)
    if ! run_remote_sudo "mkdir -p /opt/server-agent && chown $SSH_USER:$SSH_USER /opt/server-agent"; then
        print_error "Failed to create directory on $hostname"
        return 1
    fi
    print_success "Created agent directory"
    
    # Copy agent files
    scp -r -o StrictHostKeyChecking=no "$AGENT_DIR"/*.py "$SSH_USER@$ip:/opt/server-agent/" 2>/dev/null || {
        print_error "Failed to copy agent files to $hostname"
        return 1
    }
    print_success "Copied agent files"
    
    # Copy systemd service file to temp location first
    scp -r -o StrictHostKeyChecking=no "$AGENT_DIR/systemd/"* "$SSH_USER@$ip:/tmp/" 2>/dev/null || {
        print_warning "Could not copy systemd service file"
    }
    
    # Register server on central server and get config
    echo ""
    echo "Registering server on central server..."
    
    local response=$(curl -s -X POST "$CENTRAL_SERVER/api/agents/add" \
        -H "Content-Type: application/json" \
        -d "{\"name\": \"$hostname\", \"ip\": \"$ip\", \"refresh_seconds\": $REFRESH_SECONDS}")

    local agent_id=$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("agent_id", ""))' <<< "$response")
    local token=$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("token", ""))' <<< "$response")
    
    if [ -z "$agent_id" ] || [ -z "$token" ]; then
        print_error "Failed to register server on central server"
        echo "Response: $response"
        return 1
    fi
    
    print_success "Server registered: Agent ID=$agent_id"
    
    # Create config.json on remote server
    cat > "/tmp/agent_config.json" << EOF
{
  "central_url": "$CENTRAL_SERVER",
  "agent_id": $agent_id,
  "token": "$token",
  "refresh_seconds": $REFRESH_SECONDS
}
EOF
    
    scp -o StrictHostKeyChecking=no "/tmp/agent_config.json" "$SSH_USER@$ip:/opt/server-agent/config.json" || {
        print_error "Failed to copy config to $hostname"
        rm -f "/tmp/agent_config.json"
        return 1
    }
    
    rm -f "/tmp/agent_config.json"
    print_success "Configured agent"
    
    # Create systemd service file locally and copy it to the remote host
    cat > "/tmp/server-agent.service" << 'SYSTEMD_EOF'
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
SYSTEMD_EOF

    scp -o StrictHostKeyChecking=no "/tmp/server-agent.service" "$SSH_USER@$ip:/tmp/" || {
        print_warning "Could not copy systemd service file to $hostname"
        rm -f "/tmp/server-agent.service"
        return 0
    }
    rm -f "/tmp/server-agent.service"

    if run_remote_sudo "mv /tmp/server-agent.service /etc/systemd/system/server-agent.service && systemctl daemon-reload && systemctl enable server-agent.service && systemctl restart server-agent.service"; then
        print_success "Systemd service configured and started"
    else
        print_warning "Could not setup systemd service, agent may not auto-start"
    fi
    
    return 0
}

# Main execution
print_header "Server Monitor v2 - Bulk Installation"

echo -e "${BLUE}Configuration:${NC}"
echo "  Central Server: $CENTRAL_SERVER"
echo "  SSH User: $SSH_USER"
echo "  Refresh Interval: ${REFRESH_SECONDS}s"
echo "  Server List: $SERVER_LIST_FILE"
echo ""

# Count total servers
TOTAL_SERVERS=$(wc -l < "$SERVER_LIST_FILE")
echo -e "${BLUE}Total servers to configure: $TOTAL_SERVERS${NC}"
echo ""

# Read and process each server
SUCCESSFUL=0
FAILED=0
SKIPPED=0

while IFS=: read -r hostname ip || [ -n "$hostname" ]; do
    # Skip empty lines and comments
    [[ -z "$hostname" || "$hostname" =~ ^[[:space:]]*# ]] && continue
    
    # Trim whitespace
    hostname=$(echo "$hostname" | xargs)
    ip=$(echo "$ip" | xargs)
    
    # Validate format
    if [ -z "$hostname" ] || [ -z "$ip" ]; then
        print_warning "Invalid line format (expected hostname:ip): $hostname:$ip"
        ((SKIPPED++))
        continue
    fi
    
    if install_agent "$hostname" "$ip"; then
        ((SUCCESSFUL++))
    else
        ((FAILED++))
    fi
    
done < "$SERVER_LIST_FILE"

# Summary
echo ""
print_header "Installation Summary"
echo -e "${GREEN}Successful: $SUCCESSFUL${NC}"
echo -e "${RED}Failed: $FAILED${NC}"
echo -e "${YELLOW}Skipped: $SKIPPED${NC}"
echo ""

if [ $FAILED -eq 0 ]; then
    print_success "All servers installed successfully!"
    echo ""
    echo "Next steps:"
    echo "  1. Visit: $CENTRAL_SERVER"
    echo "  2. Check that all servers appear in the dashboard"
    echo "  3. Verify metrics are being collected"
else
    print_warning "Some installations failed. Please check the errors above."
    echo ""
    echo "To retry failed servers, create a new server list with only those IPs"
    echo "and run this script again."
fi

exit $([ $FAILED -eq 0 ] && echo 0 || echo 1)
