from flask import Blueprint, request, jsonify
import os, signal, json, subprocess

bp_process = Blueprint('process', __name__)

@bp_process.route('/api/process/kill', methods=['POST'])
def kill_process():
    """Kill a process by PID (local only)"""
    data = request.get_json(silent=True) or {}
    pid = int(data.get('pid') or 0)
    if pid <= 0:
        return jsonify({'success': False, 'error': 'pid required'}), 400
    try:
        os.kill(pid, signal.SIGTERM)
        return jsonify({'success': True, 'pid': pid})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@bp_process.route('/api/ssh/session/kill', methods=['POST'])
def kill_ssh_session():
    """Kill SSH session (requires root)"""
    data = request.get_json(silent=True) or {}
    user = (data.get('user') or '').strip()
    tty = (data.get('tty') or '').strip()
    
    if not user or not tty:
        return jsonify({'success': False, 'error': 'user and tty required'}), 400
    
    try:
        # Kill all processes for this user on the TTY
        subprocess.run(['pkill', '-f', f'{tty}.*{user}'], check=False)
        return jsonify({'success': True, 'user': user, 'tty': tty})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@bp_process.route('/api/service/action', methods=['POST'])
def service_action():
    """Control services (start/stop/restart)"""
    data = request.get_json(silent=True) or {}
    service = (data.get('service') or '').strip()
    action = (data.get('action') or '').strip().lower()
    
    if not service or action not in ['start', 'stop', 'restart', 'status']:
        return jsonify({'success': False, 'error': 'service and action (start/stop/restart/status) required'}), 400
    
    try:
        result = subprocess.run(['systemctl', action, service], capture_output=True, text=True, timeout=10)
        return jsonify({'success': result.returncode == 0, 'service': service, 'action': action, 'output': result.stdout or result.stderr})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
