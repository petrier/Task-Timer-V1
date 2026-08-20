"""Read queries and simple project/task mutations."""

from datetime import datetime, timezone

from .connection import get_db

PROJECT_SORT_COLUMNS = {'id': 'p.id', 'name': 'p.name COLLATE NOCASE'}
TASK_SORT_COLUMNS = {'id': 't.id', 'name': 't.name COLLATE NOCASE'}

TASKS_LOG_QUERY = """
    SELECT
        p.id AS project_id,
        p.name AS project_name,
        t.id AS task_id,
        t.name AS task_name,
        t.start_time,
        t.end_time,
        t.total_seconds,
        t.status
    FROM projects p
    LEFT JOIN tasks t ON t.project_id = p.id
    {where}
    {order}
"""


def parse_sort(sort_by, sort_dir, allowed_fields, default_field, default_dir):
    field = sort_by if sort_by in allowed_fields else default_field
    direction = sort_dir if sort_dir in ('asc', 'desc') else default_dir
    return field, direction


def get_active_projects():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name FROM projects WHERE status = 'active' ORDER BY name"
    ).fetchall()
    return [dict(row) for row in rows]


def fetch_open_tasks():
    conn = get_db()
    rows = conn.execute("""
        SELECT
            t.id,
            t.project_id,
            t.name,
            t.running_since,
            COALESCE(SUM(te.duration_seconds), 0) AS elapsed_seconds
        FROM tasks t
        LEFT JOIN time_entries te ON te.task_id = t.id
        WHERE t.status = 'open'
        GROUP BY t.id
        ORDER BY t.id
    """).fetchall()
    return [dict(row) for row in rows]


def fetch_projects_with_counts(sort_by, sort_dir):
    sort_by, sort_dir = parse_sort(
        sort_by, sort_dir, PROJECT_SORT_COLUMNS, 'name', 'asc'
    )
    order_col = PROJECT_SORT_COLUMNS[sort_by]
    conn = get_db()
    rows = conn.execute(f"""
        SELECT p.id, p.name, p.created_at, p.status,
               COUNT(t.id) AS task_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY {order_col} {sort_dir.upper()}
    """).fetchall()
    return [dict(row) for row in rows], sort_by, sort_dir


def group_tasks_by_project(rows):
    projects = {}
    for row in rows:
        pid = row['project_id']
        if pid not in projects:
            projects[pid] = {'id': pid, 'name': row['project_name'], 'tasks': []}
        if row['task_id'] is not None:
            projects[pid]['tasks'].append(dict(row))
    return list(projects.values())


def fetch_log_projects(project_id=None, task_sort_by=None, task_sort_dir=None):
    conn = get_db()
    if project_id is not None:
        sort_by, sort_dir = parse_sort(
            task_sort_by, task_sort_dir, TASK_SORT_COLUMNS, 'id', 'desc'
        )
        order = f"ORDER BY {TASK_SORT_COLUMNS[sort_by]} {sort_dir.upper()}"
        rows = conn.execute(
            TASKS_LOG_QUERY.format(where='WHERE p.id = ?', order=order),
            (project_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            TASKS_LOG_QUERY.format(where='', order='ORDER BY p.name, t.id DESC')
        ).fetchall()
    return group_tasks_by_project(rows)


def create_project(name):
    conn = get_db()
    cur = conn.execute(
        'INSERT INTO projects (name, created_at) VALUES (?, ?)',
        (name, datetime.now(timezone.utc).isoformat()),
    )
    return cur.lastrowid


def delete_project(project_id):
    conn = get_db()
    row = conn.execute(
        'SELECT COUNT(*) AS n FROM tasks WHERE project_id = ?',
        (project_id,),
    ).fetchone()
    if row['n'] > 0:
        return False
    conn.execute('DELETE FROM projects WHERE id = ?', (project_id,))
    return True


def delete_task(task_id):
    conn = get_db()
    conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
