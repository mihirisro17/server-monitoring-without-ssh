// Global state
let servers = [];
let currentServerId = null;
let refreshInterval = null;

// Initialize on load
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('addServerForm').addEventListener('submit', handleAddServer);
    refreshAll();
    // Auto refresh every 30 seconds
    refreshInterval = setInterval(refreshAll, 30000);
});

// Toggle Add Server Modal
function toggleAddServer() {
    const modal = document.getElementById('addServerModal');
    modal.classList.toggle('hidden');
    if (!modal.classList.contains('hidden')) {
        document.getElementById('serverName').focus();
    }
}

// Close Server Details Modal
function closeServerDetails() {
    document.getElementById('serverDetailsModal').classList.add('hidden');
    currentServerId = null;
}

// Refresh all data
async function refreshAll() {
    try {
        const res = await fetch('/api/metrics/latest');
        const data = await res.json();
        servers = data.servers || [];
        updateStats();
        renderServersList();
    } catch (e) {
        console.error('Failed to refresh:', e);
    }
}

// Update statistics
function updateStats() {
    const total = servers.length;
    const online = servers.filter(s => s.last_seen && isOnline(s)).length;
    const offline = total - online;
    const highCpu = servers.filter(s => s.cpu && s.cpu > 80).length;

    document.getElementById('totalServers').textContent = total;
    document.getElementById('onlineServers').textContent = online;
    document.getElementById('offlineServers').textContent = offline;
    document.getElementById('highCpuServers').textContent = highCpu;
}

// Check if server is online
function isOnline(server) {
    if (!server.last_seen) return false;
    const lastSeen = new Date(server.last_seen);
    const now = new Date();
    const diffMinutes = (now - lastSeen) / 1000 / 60;
    return diffMinutes < 5; // Online if seen within 5 minutes
}

// Format bytes to readable size
function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Format uptime
function formatUptime(seconds) {
    if (!seconds) return 'N/A';
    const d = Math.floor(seconds / 86400);
    const h = Math.floor((seconds % 86400) / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    return `${d}d ${h}h ${m}m`;
}

// Format last seen time
function formatLastSeen(timestamp) {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    const now = new Date();
    const diffSeconds = (now - date) / 1000;
    
    if (diffSeconds < 60) return 'Now';
    if (diffSeconds < 3600) return Math.floor(diffSeconds / 60) + 'm ago';
    if (diffSeconds < 86400) return Math.floor(diffSeconds / 3600) + 'h ago';
    return Math.floor(diffSeconds / 86400) + 'd ago';
}

// Get CPU percentage bar
function renderCpuBar(cpu) {
    if (!cpu) return '<div class="progress-bar"><div class="progress-fill" style="width: 0%"></div></div>';
    const percentage = Math.min(cpu, 100);
    const className = percentage > 80 ? 'danger' : percentage > 60 ? 'warning' : '';
    return `<div class="progress-bar"><div class="progress-fill ${className}" style="width: ${percentage}%"></div></div>`;
}

// Get memory percentage bar
function renderMemoryBar(memory) {
    if (!memory || !memory.usage_percent) return '<div class="progress-bar"><div class="progress-fill" style="width: 0%"></div></div>';
    const percentage = Math.min(memory.usage_percent, 100);
    const className = percentage > 80 ? 'danger' : percentage > 60 ? 'warning' : '';
    return `<div class="progress-bar"><div class="progress-fill ${className}" style="width: ${percentage}%"></div></div>`;
}

// Render servers list
function renderServersList() {
    const container = document.getElementById('serversList');
    
    if (servers.length === 0) {
        container.innerHTML = '<div class="alert info">No servers configured. Click "Add Server" to get started.</div>';
        return;
    }

    container.innerHTML = servers.map(server => {
        const online = isOnline(server);
        const statusClass = online ? '' : 'offline';
        const statusText = online ? 'Online' : 'Offline';
        const statusClass2 = server.cpu > 80 ? 'warning' : '';

        return `
            <div class="server-item ${statusClass}" onclick="viewServerDetails(${server.id})">
                <div class="server-header">
                    <div class="server-name">
                        <span class="status-dot ${statusClass}"></span>
                        ${server.name}
                    </div>
                    <div class="server-status ${statusClass2}">
                        <span class="status-dot ${statusClass}"></span>
                        ${statusText}
                    </div>
                </div>
                
                <div class="server-info">
                    <div class="info-item">
                        <span class="info-label">IP Address</span>
                        <span class="info-value">${server.ip}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">Last Seen</span>
                        <span class="info-value">${formatLastSeen(server.last_seen)}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">CPU</span>
                        <span class="info-value">${server.cpu ? server.cpu.toFixed(1) + '%' : 'N/A'}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">Memory</span>
                        <span class="info-value">${server.memory ? (server.memory.usage_percent ? server.memory.usage_percent.toFixed(1) + '%' : 'N/A') : 'N/A'}</span>
                    </div>
                </div>

                ${server.cpu ? renderCpuBar(server.cpu) : ''}
                ${server.memory ? renderMemoryBar(server.memory) : ''}
                
                <div class="server-actions">
                    <button class="btn btn-secondary" onclick="event.stopPropagation(); viewServerDetails(${server.id})">View Details</button>
                    <button class="btn btn-danger" onclick="event.stopPropagation(); deleteServer(${server.id})">Delete</button>
                </div>
            </div>
        `;
    }).join('');
}

// View server details
async function viewServerDetails(serverId) {
    currentServerId = serverId;
    const modal = document.getElementById('serverDetailsModal');
    const content = document.getElementById('serverDetailsContent');
    
    content.innerHTML = '<div class="loading" style="margin: 20px auto"></div>';
    modal.classList.remove('hidden');

    try {
        const metricsRes = await fetch(`/api/server/${serverId}/metrics/full`);
        const metrics = await metricsRes.json();
        
        const server = servers.find(s => s.id === serverId);
        const online = isOnline(server);

        let html = `
            <div class="server-details-header">
                <div class="server-details-title">
                    <span class="status-dot ${online ? '' : 'offline'}"></span>
                    <div>
                        <h2>${server.name}</h2>
                        <p style="color: var(--muted); margin: 0;">${server.ip}</p>
                    </div>
                </div>
                <div style="text-align: right;">
                    <div style="color: var(--muted); font-size: 0.85rem;">Last updated</div>
                    <div>${formatLastSeen(metrics.timestamp)}</div>
                </div>
            </div>

            <div class="tabs">
                <button class="tab active" onclick="switchTab(event, 'overview')">Overview</button>
                <button class="tab" onclick="switchTab(event, 'storage')">Storage</button>
                <button class="tab" onclick="switchTab(event, 'network')">Network</button>
                <button class="tab" onclick="switchTab(event, 'processes')">Processes</button>
                <button class="tab" onclick="switchTab(event, 'services')">Services</button>
                <button class="tab" onclick="switchTab(event, 'ssh')">SSH Sessions</button>
                ${metrics.gpu ? '<button class="tab" onclick="switchTab(event, \'gpu\')">GPU</button>' : ''}
            </div>

            <!-- Overview Tab -->
            <div id="overview" class="tab-content active">
                ${renderOverviewTab(metrics)}
            </div>

            <!-- Storage Tab -->
            <div id="storage" class="tab-content">
                ${renderStorageTab(metrics)}
            </div>

            <!-- Network Tab -->
            <div id="network" class="tab-content">
                ${renderNetworkTab(metrics)}
            </div>

            <!-- Processes Tab -->
            <div id="processes" class="tab-content">
                ${renderProcessesTab(metrics)}
            </div>

            <!-- Services Tab -->
            <div id="services" class="tab-content">
                ${renderServicesTab(metrics)}
            </div>

            <!-- SSH Sessions Tab -->
            <div id="ssh" class="tab-content">
                ${renderSSHTab(metrics)}
            </div>

            ${metrics.gpu ? '<div id="gpu" class="tab-content">' + renderGPUTab(metrics) + '</div>' : ''}
        `;

        content.innerHTML = html;
    } catch (e) {
        console.error('Failed to load details:', e);
        content.innerHTML = '<div class="alert error">Failed to load server details</div>';
    }
}

// Switch tabs
function switchTab(e, tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
    document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
    
    // Show selected tab
    document.getElementById(tabName).classList.add('active');
    e.target.classList.add('active');
}

// Render Overview Tab
function renderOverviewTab(metrics) {
    const system = metrics.system || {};
    const uptime = metrics.uptime || {};
    const loadAvg = metrics.load_average || {};

    return `
        <h3>System Information</h3>
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">CPU Usage</div>
                <div class="metric-value">${metrics.cpu ? metrics.cpu.toFixed(1) : 'N/A'}</div>
                <div class="metric-unit">%</div>
                ${renderCpuBar(metrics.cpu)}
            </div>

            <div class="metric-card">
                <div class="metric-label">Memory Usage</div>
                <div class="metric-value">${metrics.memory ? metrics.memory.usage_percent.toFixed(1) : 'N/A'}</div>
                <div class="metric-unit">%</div>
                ${renderMemoryBar(metrics.memory)}
            </div>

            <div class="metric-card">
                <div class="metric-label">CPU Load (1min)</div>
                <div class="metric-value">${loadAvg.load_1min ? loadAvg.load_1min.toFixed(2) : 'N/A'}</div>
            </div>

            <div class="metric-card">
                <div class="metric-label">Hostname</div>
                <div class="metric-value" style="font-size: 1.2rem">${system.hostname || 'N/A'}</div>
            </div>
        </div>

        <h3>Memory Details</h3>
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">Total Memory</div>
                <div class="metric-value">${metrics.memory ? formatBytes(metrics.memory.total) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Used Memory</div>
                <div class="metric-value">${metrics.memory ? formatBytes(metrics.memory.used) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Free Memory</div>
                <div class="metric-value">${metrics.memory ? formatBytes(metrics.memory.free) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Cached Memory</div>
                <div class="metric-value">${metrics.memory ? formatBytes(metrics.memory.cached) : 'N/A'}</div>
            </div>
        </div>

        <h3>System Stats</h3>
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">OS</div>
                <div class="metric-value" style="font-size: 1rem">${system.os ? system.os.split('-')[0] : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Kernel</div>
                <div class="metric-value" style="font-size: 1rem">${system.kernel || 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Architecture</div>
                <div class="metric-value" style="font-size: 1rem">${system.architecture || 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Uptime</div>
                <div class="metric-value" style="font-size: 1rem">${uptime.uptime_human || 'N/A'}</div>
            </div>
        </div>

        <h3>Load Average</h3>
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">1 Minute</div>
                <div class="metric-value">${loadAvg.load_1min ? loadAvg.load_1min.toFixed(2) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">5 Minutes</div>
                <div class="metric-value">${loadAvg.load_5min ? loadAvg.load_5min.toFixed(2) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">15 Minutes</div>
                <div class="metric-value">${loadAvg.load_15min ? loadAvg.load_15min.toFixed(2) : 'N/A'}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Running Processes</div>
                <div class="metric-value">${loadAvg.running_processes || 'N/A'}</div>
            </div>
        </div>
    `;
}

// Render Storage Tab
function renderStorageTab(metrics) {
    const storage = metrics.storage || [];
    if (!storage || storage.length === 0) {
        return '<div class="alert info">No storage information available</div>';
    }

    return `
        <h3>Disk Usage</h3>
        <table class="table">
            <thead>
                <tr>
                    <th>Filesystem</th>
                    <th>Mount Point</th>
                    <th>Size</th>
                    <th>Used</th>
                    <th>Available</th>
                    <th>Usage</th>
                </tr>
            </thead>
            <tbody>
                ${storage.map(disk => `
                    <tr>
                        <td><code>${disk.filesystem}</code></td>
                        <td>${disk.mountpoint}</td>
                        <td>${formatBytes(disk.size)}</td>
                        <td>${formatBytes(disk.used)}</td>
                        <td>${formatBytes(disk.available)}</td>
                        <td>
                            ${renderCpuBar(disk.percent)}
                            ${disk.percent.toFixed(1)}%
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

// Render Network Tab
function renderNetworkTab(metrics) {
    const network = metrics.network || [];
    const connections = metrics.network_connections || {};

    let html = '';

    if (network.length > 0) {
        html += `
            <h3>Network Interfaces</h3>
            <table class="table">
                <thead>
                    <tr>
                        <th>Interface</th>
                        <th>RX Bytes</th>
                        <th>RX Packets</th>
                        <th>TX Bytes</th>
                        <th>TX Packets</th>
                    </tr>
                </thead>
                <tbody>
                    ${network.map(iface => `
                        <tr>
                            <td><strong>${iface.interface}</strong></td>
                            <td>${formatBytes(iface.rx_bytes)}</td>
                            <td>${iface.rx_packets.toLocaleString()}</td>
                            <td>${formatBytes(iface.tx_bytes)}</td>
                            <td>${iface.tx_packets.toLocaleString()}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    if (Object.keys(connections).length > 0) {
        html += `
            <h3>Connection States</h3>
            <div class="metrics-grid">
                ${Object.entries(connections).map(([state, count]) => `
                    <div class="metric-card">
                        <div class="metric-label">${state}</div>
                        <div class="metric-value">${count}</div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    return html || '<div class="alert info">No network information available</div>';
}

// Render Processes Tab
function renderProcessesTab(metrics) {
    const processes = metrics.processes || {};
    const topCpu = processes.top_cpu || [];
    const topMem = processes.top_mem || [];

    let html = '<h3>Top CPU Processes</h3>';
    
    if (topCpu.length > 0) {
        html += `
            <table class="table">
                <thead>
                    <tr><th>User</th><th>PID</th><th>CPU %</th><th>Memory %</th><th>Command</th></tr>
                </thead>
                <tbody>
                    ${topCpu.map(p => `
                        <tr>
                            <td>${p.user}</td>
                            <td><code>${p.pid}</code></td>
                            <td>${p.cpu.toFixed(2)}%</td>
                            <td>${p.mem.toFixed(2)}%</td>
                            <td><small>${p.command}</small></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        html += '<div class="alert info">No process information</div>';
    }

    html += '<h3>Top Memory Processes</h3>';
    if (topMem.length > 0) {
        html += `
            <table class="table">
                <thead>
                    <tr><th>User</th><th>PID</th><th>CPU %</th><th>Memory %</th><th>Command</th></tr>
                </thead>
                <tbody>
                    ${topMem.map(p => `
                        <tr>
                            <td>${p.user}</td>
                            <td><code>${p.pid}</code></td>
                            <td>${p.cpu.toFixed(2)}%</td>
                            <td>${p.mem.toFixed(2)}%</td>
                            <td><small>${p.command}</small></td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        html += '<div class="alert info">No process information</div>';
    }

    return html;
}

// Render Services Tab
function renderServicesTab(metrics) {
    const services = metrics.services || {};
    const running = services.running || [];
    const failed = services.failed || [];

    let html = '';

    html += `<h3>Running Services</h3>`;
    if (running.length > 0) {
        html += `
            <div style="margin-bottom: 20px;">
                ${running.slice(0, 20).map(s => `
                    <div style="padding: 8px; background: rgba(34, 197, 94, 0.1); margin: 4px 0; border-radius: 4px; border-left: 3px solid var(--accent2);">
                        <strong>${s}</strong>
                    </div>
                `).join('')}
                ${running.length > 20 ? `<p style="color: var(--muted);">... and ${running.length - 20} more</p>` : ''}
            </div>
        `;
    } else {
        html += '<div class="alert info">No running services</div>';
    }

    html += `<h3>Failed Services</h3>`;
    if (failed.length > 0) {
        html += `
            <div>
                ${failed.map(s => `
                    <div style="padding: 8px; background: rgba(239, 68, 68, 0.1); margin: 4px 0; border-radius: 4px; border-left: 3px solid var(--danger);">
                        <strong>${s}</strong>
                    </div>
                `).join('')}
            </div>
        `;
    } else {
        html += '<div class="alert success">No failed services</div>';
    }

    return html;
}

// Render SSH Tab
function renderSSHTab(metrics) {
    const whoSessions = metrics.who_sessions || [];
    const sshSessions = metrics.ssh_sessions || [];

    let html = '<h3>Current SSH/Login Sessions</h3>';

    if (whoSessions.length > 0) {
        html += `
            <table class="table">
                <thead>
                    <tr><th>User</th><th>TTY</th><th>Login Time</th><th>From IP</th><th>Action</th></tr>
                </thead>
                <tbody>
                    ${whoSessions.map(s => `
                        <tr>
                            <td><strong>${s.user}</strong></td>
                            <td><code>${s.tty}</code></td>
                            <td>${s.login_time}</td>
                            <td>${s.ip}</td>
                            <td>
                                <button class="btn btn-danger" style="padding: 4px 8px; font-size: 0.8rem;" onclick="killSSHSession('${s.user}', '${s.tty}')">
                                    Logout
                                </button>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    } else {
        html += '<div class="alert info">No active sessions</div>';
    }

    return html;
}

// Render GPU Tab
function renderGPUTab(metrics) {
    const gpu = metrics.gpu;
    if (!gpu || !gpu.gpus) {
        return '<div class="alert info">No GPU information available</div>';
    }

    const gpus = gpu.gpus || [];
    
    if (gpus.length === 0) {
        return '<div class="alert info">No NVIDIA GPUs detected</div>';
    }

    return `
        <h3>GPU Devices</h3>
        <div class="metrics-grid">
            ${gpus.map(g => `
                <div class="metric-card">
                    <div class="metric-label">${g.name}</div>
                    <div style="margin: 8px 0;">
                        <strong>Index:</strong> ${g.index}<br>
                        <strong>Utilization:</strong> ${g.utilization_gpu}%<br>
                        <strong>Memory:</strong> ${g.memory_used}/${g.memory_total} MB<br>
                        <strong>Temperature:</strong> ${g.temperature}°C
                    </div>
                    ${renderCpuBar(parseFloat(g.utilization_gpu))}
                </div>
            `).join('')}
        </div>
    `;
}

// Handle add server form
async function handleAddServer(e) {
    e.preventDefault();
    const form = e.target;
    const statusEl = document.getElementById('addServerStatus');
    
    try {
        const body = {
            name: form.name.value,
            ip: form.ip.value,
            refresh_seconds: Number(form.refresh_seconds.value || 60)
        };

        const res = await fetch('/api/agents/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });

        const data = await res.json();

        if (data.success) {
            statusEl.innerHTML = `
                <div class="alert success" style="margin-top: 16px;">
                    Server added successfully! Configuration generated:
                    <code style="display: block; margin-top: 8px; padding: 8px; background: var(--panel); border-radius: 4px; font-size: 0.85rem;">
Agent ID: ${data.agent_id}
Token: ${data.token}
                    </code>
                </div>
            `;
            form.reset();
            setTimeout(() => {
                toggleAddServer();
                refreshAll();
                statusEl.innerHTML = '';
            }, 2000);
        } else {
            statusEl.innerHTML = `<div class="alert error">${data.error || 'Failed to add server'}</div>`;
        }
    } catch (e) {
        statusEl.innerHTML = `<div class="alert error">Error: ${e.message}</div>`;
    }
}

// Delete server
async function deleteServer(serverId) {
    if (!confirm('Are you sure you want to delete this server from monitoring?')) return;
    
    try {
        const res = await fetch(`/api/server/${serverId}/delete`, { method: 'POST' });
        const data = await res.json();
        
        if (data.success) {
            refreshAll();
        } else {
            alert('Failed to delete server');
        }
    } catch (e) {
        alert('Error deleting server: ' + e.message);
    }
}

// Kill SSH session
async function killSSHSession(user, tty) {
    if (!confirm(`Kill SSH session for ${user} on ${tty}?`)) return;
    
    try {
        const res = await fetch('/api/ssh/session/kill', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ user, tty })
        });
        
        const data = await res.json();
        if (data.success) {
            alert(`Session killed for ${user}`);
            viewServerDetails(currentServerId);
        } else {
            alert('Failed to kill session: ' + data.error);
        }
    } catch (e) {
        alert('Error: ' + e.message);
    }
}

