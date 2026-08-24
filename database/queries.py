"""Read queries and simple project/task mutations."""

from datetime import datetime, timezone

from .connection import get_db

PROJECT_SORT_COLUMNS = {
    'id': 'p.id',
    'name': 'p.name COLLATE NOCASE',
    'created': 'p.created_at',
    'tasks': 'COUNT(t.id)',
}

LOG_SORT_COLUMNS = {
    'project': 'p.name COLLATE NOCASE',
    'id': 't.id',
    'name': 't.name COLLATE NOCASE',
    'start': 't.start_time',
    'end': 't.end_time',
    'total': 't.total_seconds',
    'status': 't.status',
}

TASK_LOG_QUERY = """
    SELECT
        p.id AS project_id,
        p.name AS project_name,
        t.id AS task_id,
        t.name AS task_name,
        t.start_time,
        t.end_time,
        t.total_seconds,
        t.status
    FROM tasks t
    JOIN projects p ON p.id = t.project_id
    {where}
    {order}
"""


def parse_sort(sort_by, sort_dir, allowed_fields, default_field, default_dir):
    field = sort_by if sort_by in allowed_fields else default_field
    direction = sort_dir if sort_dir in ('asc', 'desc') else default_dir
    return field, direction


def _task_log_order_clause(sort_by, sort_dir):
    direction = sort_dir.upper()
    tie_break = f't.id {direction}'
    if sort_by == 'end':
        return f'ORDER BY (t.end_time IS NULL) ASC, t.end_time {direction}, {tie_break}'
    column = LOG_SORT_COLUMNS[sort_by]
    return f'ORDER BY {column} {direction}, {tie_break}'


def _default_global_order_clause():
    """Open tasks first, most recently started on top; then closed by latest end time."""
    return (
        'ORDER BY (t.end_time IS NULL) DESC, '
        'CASE WHEN t.end_time IS NULL THEN COALESCE(t.running_since, t.start_time) END DESC, '
        't.end_time DESC, t.id DESC'
    )


def get_project_by_id(project_id):
    conn = get_db()
    row = conn.execute(
        'SELECT id, name FROM projects WHERE id = ?',
        (project_id,),
    ).fetchone()
    return dict(row) if row else None


def fetch_task_log(project_id=None, sort_by=None, sort_dir=None):
    conn = get_db()
    if project_id is not None:
        sort_by, sort_dir = parse_sort(
            sort_by, sort_dir, LOG_SORT_COLUMNS, 'id', 'desc'
        )
        order = _task_log_order_clause(sort_by, sort_dir)
        rows = conn.execute(
            TASK_LOG_QUERY.format(where='WHERE p.id = ?', order=order),
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows], sort_by, sort_dir

    if sort_by is None and sort_dir is None:
        order = _default_global_order_clause()
        rows = conn.execute(
            TASK_LOG_QUERY.format(where='', order=order)
        ).fetchall()
        return [dict(row) for row in rows], None, None

    sort_by, sort_dir = parse_sort(
        sort_by, sort_dir, LOG_SORT_COLUMNS, 'end', 'desc'
    )
    order = _task_log_order_clause(sort_by, sort_dir)
    rows = conn.execute(
        TASK_LOG_QUERY.format(where='', order=order)
    ).fetchall()
    return [dict(row) for row in rows], sort_by, sort_dir


def get_active_projects():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name FROM projects WHERE status = 'active' ORDER BY name"
    ).fetchall()
    return [dict(row) for row in rows]


def fetch_time_entries(task_ids):
    if not task_ids:
        return {}
    placeholders = ','.join('?' * len(task_ids))
    conn = get_db()
    rows = conn.execute(
        f"""
        SELECT id, task_id, start_time, end_time, duration_seconds
        FROM time_entries
        WHERE task_id IN ({placeholders})
        ORDER BY task_id, id
        """,
        tuple(task_ids),
    ).fetchall()
    by_task = {}
    for row in rows:
        by_task.setdefault(row['task_id'], []).append(dict(row))
    return by_task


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


def count_projects_and_tasks():
    conn = get_db()
    project_count = conn.execute('SELECT COUNT(*) AS n FROM projects').fetchone()['n']
    task_count = conn.execute('SELECT COUNT(*) AS n FROM tasks').fetchone()['n']
    return project_count, task_count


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


def delete_tasks(task_ids):
    ids = []
    for raw in task_ids:
        try:
            ids.append(int(raw))
        except (TypeError, ValueError):
            continue
    if not ids:
        return 0
    placeholders = ','.join('?' * len(ids))
    conn = get_db()
    cur = conn.execute(
        f'DELETE FROM tasks WHERE id IN ({placeholders})',
        ids,
    )
    return cur.rowcount
