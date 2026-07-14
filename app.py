from flask import Flask, render_template, request, redirect, jsonify, url_for, flash, send_file
from datetime import datetime, timezone
from io import BytesIO
import sqlite3
import os
import tempfile

# Single-file Flask app with SQLite persistence.
# JSON endpoints for the live timer UI (static/js/timer.js).
# Timer page is a server-rendered shell; timer.js talks to JSON endpoints backed by SQLite.

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database', 'timer.db')
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')


def format_duration(seconds):
    if not seconds:
        return "00:00:00"
    seconds = int(seconds)
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{sec:02}"


app.jinja_env.filters['duration'] = format_duration


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_db_backup() -> BytesIO:
    fd, tmp_path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    try:
        src = sqlite3.connect(DB_PATH)
        dst = sqlite3.connect(tmp_path)
        src.backup(dst)
        dst.close()
        src.close()
        with open(tmp_path, 'rb') as f:
            buffer = BytesIO(f.read())
    finally:
        os.unlink(tmp_path)
    buffer.seek(0)
    return buffer


def init_db():
    # Schema bootstrap: if `tasks` already exists, assume DB is initialized and exit.
    # On first run only, creates projects / tasks / time_entries (see README data model).
    conn = get_db()
    cur = conn.cursor()

    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
    )
    if cur.fetchone():
        conn.close()
        return

    cur.execute("DROP TABLE IF EXISTS time_entries")
    cur.execute("DROP TABLE IF EXISTS projects")

    # Model: Project → Task (open/closed) → TimeEntry (one row per Start/Stop segment).
    # Task.total_seconds is derived from entries when the task is ended, not updated on each stop.
    cur.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        status TEXT DEFAULT 'active'
    );""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY,
        project_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        start_time TEXT,
        end_time TEXT,
        total_seconds INTEGER DEFAULT 0,
        status TEXT DEFAULT 'open',
        FOREIGN KEY (project_id) REFERENCES projects(id)
    );""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY,
        task_id INTEGER NOT NULL,
        start_time TEXT,
        end_time TEXT,
        duration_seconds INTEGER,
        FOREIGN KEY (task_id) REFERENCES tasks(id)
    );""")

    conn.commit()
    conn.close()
    print("DB Initialized")


def migrate_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(tasks)")
    columns = {row['name'] for row in cur.fetchall()}
    if 'running_since' not in columns:
        cur.execute("ALTER TABLE tasks ADD COLUMN running_since TEXT")
        conn.commit()
    conn.close()


def get_active_projects():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name FROM projects WHERE status = 'active' ORDER BY name"
    )
    projects = [dict(row) for row in cur.fetchall()]
    conn.close()
    return projects


PROJECT_SORT_COLUMNS = {'id': 'p.id', 'name': 'p.name COLLATE NOCASE'}
TASK_SORT_COLUMNS = {'id': 't.id', 'name': 't.name COLLATE NOCASE'}


def parse_sort(sort_by, sort_dir, allowed_fields, default_field, default_dir):
    field = sort_by if sort_by in allowed_fields else default_field
    direction = sort_dir if sort_dir in ('asc', 'desc') else default_dir
    return field, direction


# Shared log query; {where} is empty for all projects or "WHERE p.id = ?" for one project.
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


def group_tasks_by_project(rows):
    # Turns flat JOIN rows (one row per task, projects repeated) into nested dicts for templates.
    projects = {}
    for row in rows:
        pid = row['project_id']
        if pid not in projects:
            projects[pid] = {"id": pid, "name": row['project_name'], "tasks": []}
        if row['task_id'] is not None:
            projects[pid]['tasks'].append(dict(row))
    return list(projects.values())


def fetch_log_projects(project_id=None, task_sort_by=None, task_sort_dir=None):
    conn = get_db()
    cur = conn.cursor()
    if project_id is not None:
        sort_by, sort_dir = parse_sort(
            task_sort_by, task_sort_dir, TASK_SORT_COLUMNS, 'id', 'desc'
        )
        order = f"ORDER BY {TASK_SORT_COLUMNS[sort_by]} {sort_dir.upper()}"
        cur.execute(
            TASKS_LOG_QUERY.format(where="WHERE p.id = ?", order=order),
            (project_id,),
        )
    else:
        cur.execute(
            TASKS_LOG_QUERY.format(where="", order="ORDER BY p.name, t.id DESC")
        )
    rows = cur.fetchall()
    conn.close()
    return group_tasks_by_project(rows)


# --- Timer page ---

@app.route('/')
def index():
    return render_template('index.html', projects=get_active_projects())


# --- Timer API (JSON; consumed by timer.js) ---

@app.route('/api/projects', methods=['GET'])
def api_list_projects():
    return jsonify(get_active_projects())


@app.route('/api/projects', methods=['POST'])
def api_create_project():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({"error": "Project name is required"}), 400

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO projects (name, created_at) VALUES (?, ?)",
            (name, datetime.now(timezone.utc).isoformat()),
        )
        project_id = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "A project with that name already exists"}), 409
    conn.close()
    return jsonify({"id": project_id, "name": name}), 201


def stop_other_running_tasks(cur, except_task_id=None):
    """Stop every running task except the one being started, recording each segment."""
    query = "SELECT id, running_since FROM tasks WHERE running_since IS NOT NULL"
    params = ()
    if except_task_id is not None:
        query += " AND id != ?"
        params = (except_task_id,)

    cur.execute(query, params)
    end_time = datetime.now(timezone.utc)
    for row in cur.fetchall():
        start_dt = datetime.fromisoformat(row['running_since'])
        duration_seconds = int((end_time - start_dt).total_seconds())
        cur.execute(
            "INSERT INTO time_entries (task_id, start_time, end_time, duration_seconds) VALUES (?, ?, ?, ?)",
            (row['id'], start_dt.isoformat(), end_time.isoformat(), duration_seconds),
        )
        cur.execute(
            "UPDATE tasks SET running_since = NULL WHERE id = ?",
            (row['id'],),
        )


@app.route('/start_task', methods=['POST'])
def start_task():
    data = request.get_json()
    project_id = data.get('project_id')
    task_name = (data.get('task_name') or '').strip()

    if not project_id or not task_name:
        return jsonify({"error": "Project and task name are required"}), 400

    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT id FROM projects WHERE id = ? AND status = 'active'", (project_id,))
    if not cur.fetchone():
        conn.close()
        return jsonify({"error": "Project not found"}), 404

    cur.execute(
        "SELECT id FROM tasks WHERE project_id = ? AND name = ? AND status = 'open'",
        (project_id, task_name),
    )
    existing = cur.fetchone()

    running_since = datetime.now(timezone.utc).isoformat()

    # Reuse an existing open task with the same name on this project; otherwise create one.
    if existing:
        task_id = existing['id']
    else:
        cur.execute(
            "INSERT INTO tasks (project_id, name, start_time, running_since) VALUES (?, ?, ?, ?)",
            (project_id, task_name, running_since, running_since),
        )
        task_id = cur.lastrowid

    stop_other_running_tasks(cur, except_task_id=task_id)

    cur.execute(
        "UPDATE tasks SET running_since = ? WHERE id = ?",
        (running_since, task_id),
    )

    conn.commit()
    conn.close()
    return jsonify({"task_id": task_id, "running_since": running_since})


# stop_timer: append one segment. end_task: sum segments, set status='closed'.
@app.route('/stop_timer', methods=['POST'])
def stop_timer():
    data = request.get_json()
    task_id = data.get('task_id')
    start_time = data.get('start_time')

    if not task_id or not start_time:
        return jsonify({"error": "task_id and start_time are required"}), 400

    start_dt = datetime.fromisoformat(start_time)
    end_time = datetime.now(timezone.utc)
    duration_seconds = int((end_time - start_dt).total_seconds())

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO time_entries (task_id, start_time, end_time, duration_seconds) VALUES (?, ?, ?, ?)",
        (task_id, start_dt.isoformat(), end_time.isoformat(), duration_seconds),
    )
    cur.execute(
        "UPDATE tasks SET running_since = NULL WHERE id = ?",
        (task_id,),
    )
    conn.commit()
    conn.close()

    return jsonify({"message": "Segment recorded", "duration_seconds": duration_seconds})


@app.route('/end_task', methods=['POST'])
def end_task():
    data = request.get_json()
    task_id = data.get('task_id')

    if not task_id:
        return jsonify({"error": "task_id is required"}), 400

    end_time = datetime.now(timezone.utc)

    conn = get_db()
    cur = conn.cursor()

    cur.execute(
        "SELECT SUM(duration_seconds) FROM time_entries WHERE task_id = ?",
        (task_id,),
    )
    total_seconds = cur.fetchone()[0] or 0

    cur.execute(
        "UPDATE tasks SET end_time = ?, total_seconds = ?, status = 'closed', running_since = NULL WHERE id = ?",
        (end_time.isoformat(), total_seconds, task_id),
    )
    conn.commit()
    conn.close()

    return jsonify({"message": "Task ended", "total_seconds": total_seconds})


@app.route('/api/open_tasks', methods=['GET'])
def api_open_tasks():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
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
    """)
    tasks = [dict(row) for row in cur.fetchall()]
    conn.close()
    return jsonify(tasks)


# --- Log views (server-rendered HTML) ---

@app.route('/log')
def log_view():
    return render_template('log.html', projects=fetch_log_projects())


@app.route('/log/project/<int:project_id>')
def project_log_view(project_id):
    sort_by, sort_dir = parse_sort(
        request.args.get('sort'),
        request.args.get('dir'),
        TASK_SORT_COLUMNS,
        'id',
        'desc',
    )
    projects = fetch_log_projects(project_id, sort_by, sort_dir)
    if not projects:
        flash('Project not found.', 'error')
        return redirect(url_for('log_view'))
    return render_template(
        'log_project.html',
        project=projects[0],
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@app.route('/delete_task', methods=['POST'])
def delete_task():
    task_id = request.form.get('task_id')
    project_id = request.form.get('project_id')
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM time_entries WHERE task_id = ?", (task_id,))
    cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    if project_id:
        sort_by = request.form.get('sort')
        sort_dir = request.form.get('dir')
        if sort_by in TASK_SORT_COLUMNS and sort_dir in ('asc', 'desc'):
            return redirect(
                url_for('project_log_view', project_id=project_id, sort=sort_by, dir=sort_dir)
            )
        return redirect(url_for('project_log_view', project_id=project_id))
    return redirect(url_for('log_view'))


# --- Database backup ---

@app.route('/backup')
def backup_view():
    return render_template('backup.html')


@app.route('/download-db')
def download_db():
    if not os.path.isfile(DB_PATH):
        flash('Database file not found.', 'error')
        return redirect(url_for('backup_view'))
    try:
        buffer = create_db_backup()
        filename = f"timer-{datetime.now().strftime('%Y-%m-%d')}.db"
        return send_file(
            buffer,
            mimetype='application/octet-stream',
            as_attachment=True,
            download_name=filename,
        )
    except Exception:
        flash('Could not create backup. Please try again.', 'error')
        return redirect(url_for('backup_view'))


# --- Project management (form POST + redirect) ---

@app.route('/projects')
def projects_view():
    sort_by, sort_dir = parse_sort(
        request.args.get('sort'),
        request.args.get('dir'),
        PROJECT_SORT_COLUMNS,
        'name',
        'asc',
    )
    conn = get_db()
    cur = conn.cursor()
    order_col = PROJECT_SORT_COLUMNS[sort_by]
    cur.execute(f"""
        SELECT p.id, p.name, p.created_at, p.status,
               COUNT(t.id) AS task_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY {order_col} {sort_dir.upper()}
    """)
    projects = [dict(row) for row in cur.fetchall()]
    conn.close()
    return render_template(
        'projects.html', projects=projects, sort_by=sort_by, sort_dir=sort_dir
    )


@app.route('/projects/create', methods=['POST'])
def create_project():
    name = (request.form.get('name') or '').strip()
    if not name:
        flash('Project name is required.', 'error')
        return redirect(url_for('projects_view'))

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO projects (name, created_at) VALUES (?, ?)",
            (name, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
        flash(f'Project "{name}" created.', 'success')
    except sqlite3.IntegrityError:
        flash('A project with that name already exists.', 'error')
    conn.close()
    return redirect(url_for('projects_view'))


@app.route('/projects/delete', methods=['POST'])
def delete_project():
    project_id = request.form.get('project_id')
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM tasks WHERE project_id = ?", (project_id,))
    task_count = cur.fetchone()[0]
    if task_count > 0:
        flash('Cannot delete project: it still has tasks. Delete all tasks first.', 'error')
    else:
        cur.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()
        flash('Project deleted.', 'success')
    conn.close()
    return redirect(url_for('projects_view'))


init_db()
migrate_db()

if __name__ == '__main__':
    app.run(debug=True)
