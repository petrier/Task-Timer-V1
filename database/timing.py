"""Timer business rules: start, stop, end, and segment persistence."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone


class TimerError(Exception):
    """A rule violation that should be returned to the client."""


@contextmanager
def transaction(conn):
    """Serialize timer mutations so two starts cannot race."""
    conn.execute('BEGIN IMMEDIATE')
    try:
        yield
    except Exception:
        conn.execute('ROLLBACK')
        raise
    conn.execute('COMMIT')


def utc_now():
    return datetime.now(timezone.utc)


def format_local_datetime(value):
    """Show a stored UTC ISO timestamp in the machine's local timezone."""
    if not value:
        return '-'
    text = str(value).strip()
    if text.endswith('Z'):
        text = text[:-1] + '+00:00'
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().strftime('%Y-%m-%d %H:%M:%S')


def format_duration(seconds):
    if not seconds:
        return '00:00:00'
    seconds = int(seconds)
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02}:{minutes:02}:{sec:02}'


def _write_segment(conn, task_id, running_since, end_time):
    start_dt = datetime.fromisoformat(running_since)
    duration_seconds = max(0, int((end_time - start_dt).total_seconds()))
    conn.execute(
        'INSERT INTO time_entries (task_id, start_time, end_time, duration_seconds)'
        ' VALUES (?, ?, ?, ?)',
        (task_id, start_dt.isoformat(), end_time.isoformat(), duration_seconds),
    )
    conn.execute('UPDATE tasks SET running_since = NULL WHERE id = ?', (task_id,))


def stop_running(conn, end_time=None):
    """Stop every running task, recording each segment. Returns stopped task ids."""
    end_time = end_time or utc_now()
    rows = conn.execute(
        'SELECT id, running_since FROM tasks WHERE running_since IS NOT NULL'
    ).fetchall()
    stopped = []
    for row in rows:
        _write_segment(conn, row['id'], row['running_since'], end_time)
        stopped.append(row['id'])
    return stopped


def start(conn, project_id, task_name):
    """Start or resume a task, auto-stopping any other running task first."""
    task_name = (task_name or '').strip()
    if not project_id:
        raise TimerError('Project and task name are required')
    if not task_name:
        raise TimerError('Project and task name are required')

    project = conn.execute(
        "SELECT id FROM projects WHERE id = ? AND status = 'active'",
        (project_id,),
    ).fetchone()
    if project is None:
        raise TimerError('Project not found')

    now = utc_now()
    stop_running(conn, now)

    existing = conn.execute(
        "SELECT id FROM tasks WHERE project_id = ? AND status = 'open'"
        " AND name = ? COLLATE NOCASE",
        (project_id, task_name),
    ).fetchone()

    running_since = now.isoformat()
    if existing is not None:
        task_id = existing['id']
        conn.execute(
            'UPDATE tasks SET running_since = ? WHERE id = ?',
            (running_since, task_id),
        )
    else:
        try:
            cur = conn.execute(
                'INSERT INTO tasks (project_id, name, start_time, running_since)'
                ' VALUES (?, ?, ?, ?)',
                (project_id, task_name, running_since, running_since),
            )
            task_id = cur.lastrowid
        except sqlite3.IntegrityError as exc:
            raise TimerError('Could not start task: another timer may already be running') from exc

    return task_id, running_since


def stop(conn, task_id, start_time):
    """Pause a task: save the segment from the client-provided start time."""
    if not task_id or not start_time:
        raise TimerError('task_id and start_time are required')

    task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
    if task is None:
        raise TimerError('Task not found')
    if task['running_since'] is None:
        return 0

    start_dt = datetime.fromisoformat(start_time)
    end_time = utc_now()
    duration_seconds = max(0, int((end_time - start_dt).total_seconds()))
    conn.execute(
        'INSERT INTO time_entries (task_id, start_time, end_time, duration_seconds)'
        ' VALUES (?, ?, ?, ?)',
        (task_id, start_dt.isoformat(), end_time.isoformat(), duration_seconds),
    )
    conn.execute('UPDATE tasks SET running_since = NULL WHERE id = ?', (task_id,))
    return duration_seconds


def end(conn, task_id):
    """Close a task: stop it if running, then finalize its total."""
    if not task_id:
        raise TimerError('task_id is required')

    task = conn.execute('SELECT * FROM tasks WHERE id = ?', (task_id,)).fetchone()
    if task is None:
        raise TimerError('Task not found')

    now = utc_now()
    if task['running_since'] is not None:
        _write_segment(conn, task_id, task['running_since'], now)

    row = conn.execute(
        'SELECT COALESCE(SUM(duration_seconds), 0) AS total FROM time_entries WHERE task_id = ?',
        (task_id,),
    ).fetchone()
    total_seconds = row['total'] or 0
    conn.execute(
        "UPDATE tasks SET end_time = ?, total_seconds = ?, status = 'closed',"
        ' running_since = NULL WHERE id = ?',
        (now.isoformat(), total_seconds, task_id),
    )
    return total_seconds
