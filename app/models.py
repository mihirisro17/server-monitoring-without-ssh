from .db import get_db, dict_from_row
from datetime import datetime
import json


def now_iso():
    return datetime.utcnow().isoformat()


def add_agent(name, ip, token, refresh_seconds=60, cron_expr=None):
    db = get_db()
    ts = now_iso()
    cur = db.execute(
        'INSERT INTO agents (name, ip, token, enabled, refresh_seconds, cron_expr, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?, ?, ?)',
        (name, ip, token, refresh_seconds, cron_expr, ts, ts)
    )
    db.commit()
    return cur.lastrowid


def list_agents():
    db = get_db()
    rows = db.execute('SELECT * FROM agents ORDER BY id DESC').fetchall()
    return [dict_from_row(r) for r in rows]


def get_agent(agent_id):
    db = get_db()
    row = db.execute('SELECT * FROM agents WHERE id=?', (agent_id,)).fetchone()
    return dict_from_row(row)


def latest_metrics():
    db = get_db()
    q = (
        'SELECT a.id, a.name, a.ip, a.enabled, a.refresh_seconds, a.last_seen, '
        'm.timestamp, m.cpu, m.memory_json, m.storage_json, m.uptime_json, m.system_json, m.gpu_json '
        'FROM agents a '
        'LEFT JOIN metrics m ON m.id = (SELECT id FROM metrics WHERE agent_id=a.id ORDER BY timestamp DESC LIMIT 1) '
        'ORDER BY a.id DESC'
    )
    rows = db.execute(q).fetchall()
    out = []
    for r in rows:
        d = dict_from_row(r)
        if d.get('memory_json'):
            d['memory'] = json.loads(d.pop('memory_json'))
        if d.get('storage_json'):
            d['storage'] = json.loads(d.pop('storage_json'))
        if d.get('uptime_json'):
            d['uptime'] = json.loads(d.pop('uptime_json'))
        if d.get('system_json'):
            d['system'] = json.loads(d.pop('system_json'))
        if d.get('gpu_json'):
            d['gpu'] = json.loads(d.pop('gpu_json'))
        out.append(d)
    return out

