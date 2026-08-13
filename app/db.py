import sqlite3
from flask import g, current_app


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DB_PATH'])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db(app):
    with app.app_context():
        db = get_db()
        db.executescript("""
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            ip TEXT NOT NULL,
            token TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            refresh_seconds INTEGER NOT NULL DEFAULT 60,
            cron_expr TEXT,
            last_seen TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            cpu REAL,
            memory_json TEXT,
            storage_json TEXT,
            uptime_json TEXT,
            system_json TEXT,
            network_json TEXT,
            disk_io_json TEXT,
            processes_json TEXT,
            services_json TEXT,
            gpu_json TEXT,
            ssh_sessions_json TEXT,
            who_sessions_json TEXT,
            network_conn_json TEXT,
            raw_json TEXT,
            FOREIGN KEY(agent_id) REFERENCES agents(id)
        );
        CREATE TABLE IF NOT EXISTS schedule_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id INTEGER NOT NULL,
            old_value TEXT,
            new_value TEXT,
            changed_by TEXT,
            changed_at TEXT NOT NULL,
            FOREIGN KEY(agent_id) REFERENCES agents(id)
        );
        CREATE TABLE IF NOT EXISTS agent_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id INTEGER NOT NULL,
            action_type TEXT NOT NULL,
            action_data TEXT,
            status TEXT DEFAULT 'pending',
            created_at TEXT NOT NULL,
            completed_at TEXT,
            FOREIGN KEY(agent_id) REFERENCES agents(id)
        );
        """)
        db.commit()
    app.teardown_appcontext(close_db)


def dict_from_row(row):
    return dict(row) if row else None

