from flask import Flask, render_template, request, redirect, jsonify, url_for, flash
from datetime import datetime, timezone
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))       # BASE_DIR is the directory where app.py is located
DB_PATH = os.path.join(BASE_DIR, 'database', 'timer.db')    # DB_PATH is the full path to the SQLite database file
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)        # Ensure the directory for the database exists

app = Flask(__name__, template_folder='templates', static_folder='static')  # Create a Flask application instance with specified template and static folders
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')             # Set the secret key for session management, using an environment variable if available, 
                                                                            # otherwise defaulting to 'dev-secret-key'


def format_duration(seconds):                           # function to format a duration in seconds into a string in the format HH:MM:SS
    if not seconds:
        return "00:00:00"
    seconds = int(seconds)
    minutes, sec = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{sec:02}"


app.jinja_env.filters['duration'] = format_duration     # jinja is a template engine for Python, and this line registers the format_duration 
                                                        # function as a custom filter named 'duration' that can be used in Jinja templates to format durations.

def get_db():                                           # function to get a connection to the SQLite database.
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():                                      
    conn = get_db()
    cur = conn.cursor()                                 # cur is a cursor object that allows us to execute SQL commands and queries on the database.

    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
    )
    if cur.fetchone():
        conn.close()
        return

    cur.execute("DROP TABLE IF EXISTS time_entries")
    cur.execute("DROP TABLE IF EXISTS projects")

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


def get_active_projects():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name FROM projects WHERE status = 'active' ORDER BY name"
    )
    projects = [dict(row) for row in cur.fetchall()]
    conn.close()
    return projects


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
    ORDER BY p.name, t.id DESC
"""                                                             # TASKS_LOG_QUERY is a SQL query that fetches the log of tasks for a given project.


def group_tasks_by_project(rows):
    projects = {}
    for row in rows:
        pid = row['project_id']
        if pid not in projects:
            projects[pid] = {"id": pid, "name": row['project_name'], "tasks": []}
        if row['task_id'] is not None:
            projects[pid]['tasks'].append(dict(row))
    return list(projects.values())


def fetch_log_projects(project_id=None):
    conn = get_db()
    cur = conn.cursor()
    if project_id is not None:
        cur.execute(TASKS_LOG_QUERY.format(where="WHERE p.id = ?"), (project_id,))
    else:
        cur.execute(TASKS_LOG_QUERY.format(where=""))
    rows = cur.fetchall()
    conn.close()
    return group_tasks_by_project(rows)


@app.route('/')                                                 # @app.route('/') is a decorator that registers the index function as a route handler for the root URL (/).
                                                                # further @app.route decorators below are used to register other functions as route handlers for different URLs.
def index():
    return render_template('index.html', projects=get_active_projects())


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

    if existing:
        task_id = existing['id']
    else:
        start_time = datetime.now(timezone.utc).isoformat()
        cur.execute(
            "INSERT INTO tasks (project_id, name, start_time) VALUES (?, ?, ?)",
            (project_id, task_name, start_time),
        )
        task_id = cur.lastrowid

    conn.commit()
    conn.close()
    return jsonify({"task_id": task_id})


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
        "UPDATE tasks SET end_time = ?, total_seconds = ?, status = 'closed' WHERE id = ?",
        (end_time.isoformat(), total_seconds, task_id),
    )
    conn.commit()
    conn.close()

    return jsonify({"message": "Task ended", "total_seconds": total_seconds})


@app.route('/log')
def log_view():
    return render_template('log.html', projects=fetch_log_projects())


@app.route('/log/project/<int:project_id>')
def project_log_view(project_id):
    projects = fetch_log_projects(project_id)
    if not projects:
        flash('Project not found.', 'error')
        return redirect(url_for('log_view'))
    return render_template('log_project.html', project=projects[0])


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
        return redirect(url_for('project_log_view', project_id=project_id))
    return redirect(url_for('log_view'))


@app.route('/projects')
def projects_view():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT p.id, p.name, p.created_at, p.status,
               COUNT(t.id) AS task_count
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        GROUP BY p.id
        ORDER BY p.name
    """)
    projects = [dict(row) for row in cur.fetchall()]
    conn.close()
    return render_template('projects.html', projects=projects)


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


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
