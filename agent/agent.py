import json, os, socket, subprocess, time, requests, shutil, platform, re
from datetime import datetime, timedelta

CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'config.json')


def now_iso():
    return datetime.utcnow().isoformat()


def run_cmd(cmd, timeout=12):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        if p.returncode == 0:
            return p.stdout.strip()
        return None
    except Exception:
        return None


def hostname():
    return socket.gethostname()


def cpu_usage():
    out = run_cmd(r"top -bn1 | awk '/Cpu\(s\)/{print 100-$8}'")
    try:
        return round(float(out), 1) if out else None
    except:
        return None


def memory_usage():
    out = run_cmd("free -b | awk '/Mem:/ {print $2,$3,$4,$5,$6,$7}'")
    if not out:
        return None
    try:
        total, used, free, shared, buffers, cached = map(int, out.split())
        return {'total': total, 'used': used, 'free': free, 'shared': shared, 'buffers': buffers, 'cached': cached, 'usage_percent': round((used/total)*100, 1) if total else 0}
    except:
        return None


def storage_usage():
    out = run_cmd("df -B1 -x tmpfs -x devtmpfs")
    items = []
    if out:
        for line in out.splitlines()[1:]:
            p = line.split()
            if len(p) >= 6:
                try:
                    total, used, avail, pct = int(p[1]), int(p[2]), int(p[3]), float(p[4].strip('%'))
                    items.append({'filesystem': p[0], 'size': total, 'used': used, 'available': avail, 'percent': pct, 'mountpoint': p[5]})
                except:
                    pass
    return items


def uptime_info():
    return {'uptime_human': run_cmd('uptime -p') or 'unknown', 'boot_time': run_cmd('uptime -s') or 'unknown'}


def load_average():
    out = run_cmd('cat /proc/loadavg')
    if not out:
        return None
    p = out.split()
    try:
        return {'load_1min': float(p[0]), 'load_5min': float(p[1]), 'load_15min': float(p[2]), 'running_processes': int(p[3].split('/')[0]), 'total_processes': int(p[3].split('/')[1])}
    except:
        return None


def network_stats():
    out = run_cmd("cat /proc/net/dev | tail -n +3")
    arr = []
    if out:
        for line in out.splitlines():
            p = line.split()
            if len(p) >= 17:
                iface = p[0].rstrip(':')
                if iface == 'lo':
                    continue
                arr.append({'interface': iface, 'rx_bytes': int(p[1]), 'rx_packets': int(p[2]), 'tx_bytes': int(p[9]), 'tx_packets': int(p[10])})
    return arr


def who_sessions():
    out = run_cmd('who')
    sessions = []
    if out:
        for line in out.splitlines():
            p = line.split()
            if len(p) >= 5:
                sessions.append({'user': p[0], 'tty': p[1], 'login_time': ' '.join(p[2:5]), 'ip': p[5] if len(p) > 5 else 'local', 'raw': line})
    return sessions


def ssh_sessions():
    """Get active SSH sessions with detailed info"""
    sessions = []
    try:
        out = run_cmd("ps aux | grep sshd | grep -v grep")
        if out:
            for line in out.splitlines():
                parts = line.split()
                if 'sshd:' in line and 'pts' in line:
                    # Extract user from sshd process
                    match = re.search(r'sshd:\s+(\w+)', line)
                    if match:
                        user = match.group(1)
                        pid = parts[1] if len(parts) > 1 else '?'
                        sessions.append({'user': user, 'pid': pid, 'command': ' '.join(parts[10:]) if len(parts) > 10 else ''})
    except:
        pass
    return sessions


def last_logins():
    out = run_cmd('last -w -F -a | head -n 50')
    return out.splitlines() if out else []


def current_processes(limit=25):
    out = run_cmd(f"ps -eo user,pid,ppid,etime,cmd --sort=-%cpu | head -n {limit + 1}")
    return out.splitlines() if out else []


def top_cpu_processes(limit=10):
    out = run_cmd(f"ps aux --sort=-%cpu | head -n {limit + 1} | tail -n {limit}")
    procs = []
    if out:
        for line in out.splitlines():
            p = line.split(None, 10)
            if len(p) >= 11:
                try:
                    procs.append({'user': p[0], 'pid': p[1], 'cpu': float(p[2]), 'mem': float(p[3]), 'command': p[10][:120]})
                except:
                    pass
    return procs


def top_mem_processes(limit=10):
    out = run_cmd(f"ps aux --sort=-%mem | head -n {limit + 1} | tail -n {limit}")
    procs = []
    if out:
        for line in out.splitlines():
            p = line.split(None, 10)
            if len(p) >= 11:
                try:
                    procs.append({'user': p[0], 'pid': p[1], 'cpu': float(p[2]), 'mem': float(p[3]), 'command': p[10][:120]})
                except:
                    pass
    return procs


def running_services():
    out = run_cmd("systemctl list-units --type=service --state=running --no-legend --no-pager | awk '{print $1}'")
    return out.splitlines() if out else []


def failed_services():
    out = run_cmd("systemctl list-units --type=service --state=failed --no-legend --no-pager | awk '{print $1}'")
    return out.splitlines() if out else []


def system_logs():
    out = run_cmd("journalctl -n 50 --no-pager")
    return out.splitlines() if out else []


def gpu_info():
    if not shutil.which('nvidia-smi'):
        return None
    out = run_cmd('nvidia-smi --query-gpu=name,index,uuid,utilization.gpu,memory.total,memory.used,memory.free,temperature.gpu --format=csv,noheader,nounits')
    if not out:
        return {'present': True, 'raw': run_cmd('nvidia-smi')}
    gpus = []
    for line in out.splitlines():
        p = [x.strip() for x in line.split(',')]
        if len(p) >= 8:
            gpus.append({'index': p[1], 'name': p[0], 'uuid': p[2], 'utilization_gpu': float(p[3]) if p[3] else 0, 'memory_total': int(p[4]) if p[4] else 0, 'memory_used': int(p[5]) if p[5] else 0, 'memory_free': int(p[6]) if p[6] else 0, 'temperature': float(p[7]) if p[7] else 0})
    return {'present': True, 'gpus': gpus, 'raw': run_cmd('nvidia-smi')}


def system_info():
    """Get basic system information"""
    return {
        'hostname': hostname(),
        'os': platform.platform(),
        'kernel': platform.release(),
        'architecture': platform.machine(),
        'processor': platform.processor() or 'Unknown'
    }


def disk_io():
    """Get disk I/O statistics"""
    out = run_cmd("cat /proc/diskstats | head -20")
    if not out:
        return []
    items = []
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 14:
            try:
                items.append({
                    'device': p[2],
                    'reads_completed': int(p[3]),
                    'reads_merged': int(p[4]),
                    'sectors_read': int(p[5]),
                    'time_reading_ms': int(p[6]),
                    'writes_completed': int(p[7]),
                    'writes_merged': int(p[8]),
                    'sectors_written': int(p[9]),
                    'time_writing_ms': int(p[10])
                })
            except:
                pass
    return items


def network_connections():
    """Get network connections statistics"""
    out = run_cmd("netstat -an 2>/dev/null | tail -n +3")
    if not out:
        out = run_cmd("ss -an 2>/dev/null | tail -n +2")
    
    connections = {}
    if out:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 6:
                state = parts[-1].upper()
                connections[state] = connections.get(state, 0) + 1
    return connections


def kernel_logs():
    """Get recent kernel logs"""
    out = run_cmd("dmesg | tail -20")
    return out.splitlines() if out else []


def collect_metrics():
    return {
        'timestamp': now_iso(),
        'hostname': hostname(),
        'system': system_info(),
        'cpu': cpu_usage(),
        'memory': memory_usage(),
        'storage': storage_usage(),
        'disk_io': disk_io(),
        'uptime': uptime_info(),
        'load_average': load_average(),
        'network': network_stats(),
        'network_connections': network_connections(),
        'who_sessions': who_sessions(),
        'ssh_sessions': ssh_sessions(),
        'last_logins': last_logins(),
        'running_services': running_services(),
        'failed_services': failed_services(),
        'top_cpu_processes': top_cpu_processes(limit=15),
        'top_mem_processes': top_mem_processes(limit=15),
        'current_processes': current_processes(limit=50),
        'journal': system_logs(),
        'kernel_logs': kernel_logs(),
        'gpu': gpu_info(),
    }


def process_durations():
    return []


def load_config():
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)


def send_payload(cfg, payload):
    try:
        r = requests.post(cfg['central_url'].rstrip('/') + '/api/agent/metrics', json=payload, headers={'Authorization': 'Bearer ' + cfg['token']}, timeout=20)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f'[agent] send failed: {e}')
        return False


def main():
    cfg = load_config()
    while True:
        payload = collect_metrics()
        payload['agent_id'] = cfg['agent_id']
        send_payload(cfg, payload)
        time.sleep(int(cfg.get('refresh_seconds', 60)))

if __name__ == '__main__':
    main()
