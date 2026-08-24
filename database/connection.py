"""SQLite connection handling for the Flask app."""

import os
import sqlite3

from flask import current_app, g

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, 'database', 'timer.db')


def connect(db_path=None):
    """Open a standalone connection (startup, backup). Applies PRAGMA settings."""
    path = db_path or DB_PATH
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA journal_mode = WAL')
    return conn


def get_db():
    """Return the request-scoped connection, creating it on first use."""
    if 'db' not in g:
        g.db = connect(current_app.config['DATABASE'])
    return g.db


def close_db(_exc=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_app(app):
    app.config.setdefault('DATABASE', DB_PATH)
    app.teardown_appcontext(close_db)
