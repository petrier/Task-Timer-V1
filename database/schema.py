"""Database schema creation and version management."""

from .connection import connect

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_projects_name_unique
    ON projects (name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects (id),
    name TEXT NOT NULL,
    start_time TEXT,
    end_time TEXT,
    total_seconds INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    running_since TEXT,
    running_flag INTEGER GENERATED ALWAYS AS (
        CASE WHEN running_since IS NOT NULL THEN 1 END
    ) VIRTUAL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_single_running ON tasks (running_flag);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks (project_id);

CREATE TABLE IF NOT EXISTS time_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    start_time TEXT,
    end_time TEXT,
    duration_seconds INTEGER
);

CREATE INDEX IF NOT EXISTS idx_time_entries_task ON time_entries (task_id);
"""


def init_db(db_path):
    """Create or recreate the schema when the version does not match."""
    conn = connect(db_path)
    try:
        version = conn.execute('PRAGMA user_version').fetchone()[0]
        if version == SCHEMA_VERSION:
            return

        conn.executescript("""
            DROP TABLE IF EXISTS time_entries;
            DROP TABLE IF EXISTS tasks;
            DROP TABLE IF EXISTS projects;
        """)
        conn.executescript(SCHEMA)
        conn.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
    finally:
        conn.close()
