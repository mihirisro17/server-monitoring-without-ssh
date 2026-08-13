from flask import Blueprint, jsonify, request, render_template
from .db import get_db, dict_from_row
from .models import add_agent, list_agents, get_agent, latest_metrics, now_iso
import secrets, json, subprocess, signal, os

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return render_template('index.html')

@bp.route('/servers')
def servers_page():
    return render_template('servers.html')

@bp.route('/api/agents', methods=['GET'])
def api_agents():
    return jsonify({'agents': list_agents()})

@bp.route('/api/agents/add', methods=['POST'])
def api_agents_add():
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    ip = (data.get('ip') or '').strip()
    refresh_seconds = int(data.get('refresh_seconds') or 60)
    if not name or not ip:
        return jsonify({'success': False, 'error': 'name and ip required'}), 400
    token = secrets.token_hex(24)
    agent_id = add_agent(name, ip, token, refresh_seconds=refresh_seconds)
    return jsonify({'success': True, 'agent_id': agent_id, 'token': token})

@bp.route('/api/agents/register', methods=['POST'])
def api_agents_register():
    return api_agents_add()

@bp.route('/api/agents/<int:agent_id>/config', methods=['GET'])
def api_agent_config(agent_id):
    agent = get_agent(agent_id)
    if not agent:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'id': agent['id'], 'enabled': bool(agent['enabled']), 'refresh_seconds': agent['refresh_seconds'], 'cron_expr': agent['cron_expr']})

@bp.route('/api/agent/metrics', methods=['POST'])
def api_agent_metrics():
    auth = request.headers.get('Authorization', '')
    token = auth.replace('Bearer ', '').strip()
    data = request.get_json(silent=True) or {}
    agent_id = int(data.get('agent_id') or 0)
    if not agent_id or not token:
        return jsonify({'success': False, 'error': 'auth required'}), 401
    db = get_db()
    row = db.execute('SELECT * FROM agents WHERE id=? AND token=?', (agent_id, token)).fetchone()
    if not row:
        return jsonify({'success': False, 'error': 'invalid token'}), 403
    ts = data.get('timestamp') or now_iso()
    db.execute('UPDATE agents SET last_seen=?, updated_at=? WHERE id=?', (ts, ts, agent_id))
    db.execute(
        'INSERT INTO metrics (agent_id, timestamp, cpu, memory_json, storage_json, uptime_json, system_json, network_json, disk_io_json, processes_json, services_json, gpu_json, ssh_sessions_json, who_sessions_json, network_conn_json, raw_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (agent_id, ts, data.get('cpu'), json.dumps(data.get('memory')), json.dumps(data.get('storage')), json.dumps(data.get('uptime')), json.dumps(data.get('system')), json.dumps(data.get('network')), json.dumps(data.get('disk_io')), json.dumps({'top_cpu': data.get('top_cpu_processes'), 'top_mem': data.get('top_mem_processes'), 'current': data.get('current_processes')}), json.dumps({'running': data.get('running_services'), 'failed': data.get('failed_services')}), json.dumps(data.get('gpu')), json.dumps(data.get('ssh_sessions')), json.dumps(data.get('who_sessions')), json.dumps(data.get('network_connections')), json.dumps(data))
    )
    db.commit()
    return jsonify({'success': True})

@bp.route('/api/admin/agent/<int:agent_id>/schedule', methods=['POST'])
def api_set_schedule(agent_id):
    data = request.get_json(silent=True) or {}
    refresh_seconds = data.get('refresh_seconds')
    cron_expr = data.get('cron_expr')
    db = get_db()
    row = db.execute('SELECT * FROM agents WHERE id=?', (agent_id,)).fetchone()
    if not row:
        return jsonify({'success': False, 'error': 'not found'}), 404
    old = dict_from_row(row)
    db.execute('UPDATE agents SET refresh_seconds=?, cron_expr=?, updated_at=? WHERE id=?', (refresh_seconds or old['refresh_seconds'], cron_expr, now_iso(), agent_id))
    db.execute('INSERT INTO schedule_history (agent_id, old_value, new_value, changed_by, changed_at) VALUES (?, ?, ?, ?, ?)', (agent_id, json.dumps({'refresh_seconds': old['refresh_seconds'], 'cron_expr': old['cron_expr']}), json.dumps({'refresh_seconds': refresh_seconds, 'cron_expr': cron_expr}), 'admin', now_iso()))
    db.commit()
    return jsonify({'success': True})

@bp.route('/api/metrics/latest')
def api_latest_metrics():
    return jsonify({'servers': latest_metrics()})

@bp.route('/api/server/<int:agent_id>/metrics/full', methods=['GET'])
def api_server_full_metrics(agent_id):
    """Get full detailed metrics for a specific server"""
    db = get_db()
    row = db.execute(
        'SELECT * FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row:
        return jsonify({'error': 'no metrics'}), 404
    
    d = dict_from_row(row)
    # Parse JSON fields
    for field in ['memory_json', 'storage_json', 'uptime_json', 'system_json', 'network_json', 'disk_io_json', 'processes_json', 'services_json', 'gpu_json', 'ssh_sessions_json', 'who_sessions_json', 'network_conn_json', 'raw_json']:
        if d.get(field):
            key = field.replace('_json', '')
            d[key] = json.loads(d.pop(field))
        else:
            d.pop(field, None)
    return jsonify(d)

@bp.route('/api/server/<int:agent_id>/processes', methods=['GET'])
def api_server_processes(agent_id):
    """Get process list for a server"""
    db = get_db()
    row = db.execute(
        'SELECT processes_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row or not row[0]:
        return jsonify({'processes': []})
    data = json.loads(row[0])
    return jsonify(data)

@bp.route('/api/server/<int:agent_id>/services', methods=['GET'])
def api_server_services(agent_id):
    """Get services for a server"""
    db = get_db()
    row = db.execute(
        'SELECT services_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row or not row[0]:
        return jsonify({'running': [], 'failed': []})
    data = json.loads(row[0])
    return jsonify(data)

@bp.route('/api/server/<int:agent_id>/gpu', methods=['GET'])
def api_server_gpu(agent_id):
    """Get GPU info for a server"""
    db = get_db()
    row = db.execute(
        'SELECT gpu_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row or not row[0]:
        return jsonify({'gpu': None})
    data = json.loads(row[0])
    return jsonify({'gpu': data})

@bp.route('/api/server/<int:agent_id>/storage', methods=['GET'])
def api_server_storage(agent_id):
    """Get storage details for a server"""
    db = get_db()
    row = db.execute(
        'SELECT storage_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row or not row[0]:
        return jsonify({'storage': []})
    data = json.loads(row[0])
    return jsonify({'storage': data})

@bp.route('/api/server/<int:agent_id>/ssh-sessions', methods=['GET'])
def api_server_ssh_sessions(agent_id):
    """Get SSH sessions for a server"""
    db = get_db()
    row = db.execute(
        'SELECT ssh_sessions_json, who_sessions_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row:
        return jsonify({'ssh_sessions': [], 'who_sessions': []})
    ssh = json.loads(row[0]) if row[0] else []
    who = json.loads(row[1]) if row[1] else []
    return jsonify({'ssh_sessions': ssh, 'who_sessions': who})

@bp.route('/api/server/<int:agent_id>/network', methods=['GET'])
def api_server_network(agent_id):
    """Get network details for a server"""
    db = get_db()
    row = db.execute(
        'SELECT network_json, network_conn_json FROM metrics WHERE agent_id=? ORDER BY timestamp DESC LIMIT 1',
        (agent_id,)
    ).fetchone()
    if not row:
        return jsonify({'interfaces': [], 'connections': {}})
    network = json.loads(row[0]) if row[0] else []
    connections = json.loads(row[1]) if row[1] else {}
    return jsonify({'interfaces': network, 'connections': connections})

@bp.route('/api/server/<int:agent_id>/delete', methods=['POST'])
def api_delete_server(agent_id):
    """Delete a server from monitoring"""
    db = get_db()
    db.execute('DELETE FROM metrics WHERE agent_id=?', (agent_id,))
    db.execute('DELETE FROM schedule_history WHERE agent_id=?', (agent_id,))
    db.execute('DELETE FROM agents WHERE id=?', (agent_id,))
    db.commit()
    return jsonify({'success': True})
