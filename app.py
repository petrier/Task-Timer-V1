from flask import Flask, current_app, render_template, request, redirect, jsonify, url_for, flash, send_file
from datetime import datetime
import sqlite3
import os

from database.connection import DB_PATH, get_db, init_app as init_db_app
from database.schema import init_db
from database.backup import create_db_backup
from database.export import csv_filename, export_tasks_csv
from database import timing
from database.timing import TimerError, transaction, format_duration, format_local_datetime
from database import queries
from database.queries import LOG_SORT_COLUMNS

def create_app(db_path=None):
    """Create and configure the Flask application."""
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')
    app.config['DATABASE'] = db_path or DB_PATH

    app.jinja_env.filters['duration'] = format_duration
    app.jinja_env.filters['localdt'] = format_local_datetime

    init_db_app(app)
    init_db(app.config['DATABASE'])
    register_routes(app)
    return app


# --- Timer page ---

def index():
    return render_template('index.html', projects=queries.get_active_projects())


# --- Timer API (JSON; consumed by timer.js) ---

def api_list_projects():
    return jsonify(queries.get_active_projects())


def api_create_project():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Project name is required'}), 400

    try:
        project_id = queries.create_project(name)
    except sqlite3.IntegrityError:
        return jsonify({'error': 'A project with that name already exists'}), 409
    return jsonify({'id': project_id, 'name': name}), 201


def start_task():
    data = request.get_json() or {}
    project_id = data.get('project_id')
    task_name = data.get('task_name')

    conn = get_db()
    try:
        with transaction(conn):
            task_id, running_since = timing.start(conn, project_id, task_name)
    except TimerError as exc:
        message = str(exc)
        status = 404 if message == 'Project not found' else 400
        return jsonify({'error': message}), status
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Could not start task: timer conflict'}), 409

    return jsonify({'task_id': task_id, 'running_since': running_since})


def stop_timer():
    data = request.get_json() or {}
    task_id = data.get('task_id')
    start_time = data.get('start_time')

    conn = get_db()
    try:
        with transaction(conn):
            duration_seconds = timing.stop(conn, task_id, start_time)
    except TimerError as exc:
        return jsonify({'error': str(exc)}), 400

    return jsonify({'message': 'Segment recorded', 'duration_seconds': duration_seconds})


def end_task():
    data = request.get_json() or {}
    task_id = data.get('task_id')

    conn = get_db()
    try:
        with transaction(conn):
            total_seconds = timing.end(conn, task_id)
    except TimerError as exc:
        return jsonify({'error': str(exc)}), 400

    return jsonify({'message': 'Task ended', 'total_seconds': total_seconds})


def api_open_tasks():
    return jsonify(queries.fetch_open_tasks())


# --- Log views (server-rendered HTML) ---

def log_view():
    tasks, sort_by, sort_dir = queries.fetch_task_log(
        sort_by=request.args.get('sort'),
        sort_dir=request.args.get('dir'),
    )
    project_count, task_count = queries.count_projects_and_tasks()
    return render_template(
        'log.html',
        tasks=tasks,
        sort_by=sort_by,
        sort_dir=sort_dir,
        project_count=project_count,
        task_count=task_count,
    )


def project_log_view(project_id):
    project = queries.get_project_by_id(project_id)
    if project is None:
        flash('Project not found.', 'error')
        return redirect(url_for('log_view'))
    tasks, sort_by, sort_dir = queries.fetch_task_log(
        project_id=project_id,
        sort_by=request.args.get('sort'),
        sort_dir=request.args.get('dir'),
    )
    return render_template(
        'log_project.html',
        project=project,
        tasks=tasks,
        sort_by=sort_by,
        sort_dir=sort_dir,
        task_count=len(tasks),
    )


def _log_redirect_after_delete():
    project_id = request.form.get('project_id')
    sort_by = request.form.get('sort')
    sort_dir = request.form.get('dir')
    sort_kwargs = {}
    if sort_by in LOG_SORT_COLUMNS and sort_dir in ('asc', 'desc'):
        sort_kwargs = {'sort': sort_by, 'dir': sort_dir}

    if project_id:
        return redirect(url_for('project_log_view', project_id=project_id, **sort_kwargs))
    return redirect(url_for('log_view', **sort_kwargs))


def delete_task():
    task_id = request.form.get('task_id')
    queries.delete_task(task_id)
    return _log_redirect_after_delete()


def delete_tasks():
    deleted = queries.delete_tasks(request.form.getlist('task_id'))
    if deleted == 1:
        flash('Deleted 1 task.', 'success')
    elif deleted > 1:
        flash(f'Deleted {deleted} tasks.', 'success')
    else:
        flash('No tasks were deleted.', 'error')
    return _log_redirect_after_delete()


def project_log_legacy_redirect(project_id):
    return redirect(
        url_for('project_log_view', project_id=project_id, **request.args)
    )


def project_log_nested_legacy_redirect(project_id):
    return redirect(
        url_for('project_log_view', project_id=project_id, **request.args)
    )


# --- Database backup ---

def backup_view():
    return render_template(
        'backup.html', projects=queries.get_active_projects()
    )


def download_db():
    db_path = current_app.config['DATABASE']
    if not os.path.isfile(db_path):
        flash('Database file not found.', 'error')
        return redirect(url_for('backup_view'))
    try:
        buffer = create_db_backup(db_path)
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


def export_csv():
    raw_project = (request.args.get('project') or '').strip()
    include_segments = request.args.get('segments') == '1'
    project_id = None
    project_name = None

    if raw_project:
        try:
            project_id = int(raw_project)
        except ValueError:
            flash('Invalid project.', 'error')
            return redirect(url_for('backup_view'))
        project = queries.get_project_by_id(project_id)
        if project is None:
            flash('Project not found.', 'error')
            return redirect(url_for('backup_view'))
        project_name = project['name']

    try:
        buffer = export_tasks_csv(
            project_id=project_id, include_segments=include_segments
        )
        return send_file(
            buffer,
            mimetype='text/csv',
            as_attachment=True,
            download_name=csv_filename(project_name),
        )
    except Exception:
        flash('Could not create export. Please try again.', 'error')
        return redirect(url_for('backup_view'))


# --- Project management (form POST + redirect) ---

def projects_view():
    projects, sort_by, sort_dir = queries.fetch_projects_with_counts(
        request.args.get('sort'),
        request.args.get('dir'),
    )
    return render_template(
        'projects.html', projects=projects, sort_by=sort_by, sort_dir=sort_dir
    )


def create_project():
    name = (request.form.get('name') or '').strip()
    if not name:
        flash('Project name is required.', 'error')
        return redirect(url_for('projects_view'))

    try:
        queries.create_project(name)
        flash(f'Project "{name}" created.', 'success')
    except sqlite3.IntegrityError:
        flash('A project with that name already exists.', 'error')
    return redirect(url_for('projects_view'))


def delete_project():
    project_id = request.form.get('project_id')
    if queries.delete_project(project_id):
        flash('Project deleted.', 'success')
    else:
        flash('Cannot delete project: it still has tasks. Delete all tasks first.', 'error')
    return redirect(url_for('projects_view'))


def register_routes(app):
    app.add_url_rule('/', 'index', index)
    app.add_url_rule('/api/projects', 'api_list_projects', api_list_projects, methods=['GET'])
    app.add_url_rule('/api/projects', 'api_create_project', api_create_project, methods=['POST'])
    app.add_url_rule('/start_task', 'start_task', start_task, methods=['POST'])
    app.add_url_rule('/stop_timer', 'stop_timer', stop_timer, methods=['POST'])
    app.add_url_rule('/end_task', 'end_task', end_task, methods=['POST'])
    app.add_url_rule('/api/open_tasks', 'api_open_tasks', api_open_tasks, methods=['GET'])
    app.add_url_rule('/log', 'log_view', log_view)
    app.add_url_rule('/projects/<int:project_id>', 'project_log_view', project_log_view)
    app.add_url_rule('/delete_task', 'delete_task', delete_task, methods=['POST'])
    app.add_url_rule('/delete_tasks', 'delete_tasks', delete_tasks, methods=['POST'])
    app.add_url_rule('/log/project/<int:project_id>', 'project_log_legacy_redirect', project_log_legacy_redirect)
    app.add_url_rule('/projects/project/<int:project_id>', 'project_log_nested_legacy_redirect', project_log_nested_legacy_redirect)
    app.add_url_rule('/backup', 'backup_view', backup_view)
    app.add_url_rule('/download-db', 'download_db', download_db)
    app.add_url_rule('/export/csv', 'export_csv', export_csv)
    app.add_url_rule('/projects', 'projects_view', projects_view)
    app.add_url_rule('/projects/create', 'create_project', create_project, methods=['POST'])
    app.add_url_rule('/projects/delete', 'delete_project', delete_project, methods=['POST'])

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
