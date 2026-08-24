"""Flat CSV export of tasks, optionally with time-entry segments."""

import csv
import io
import re
from datetime import datetime

from .queries import fetch_task_log, fetch_time_entries
from .timing import format_local_datetime

TASK_COLUMNS = [
    'project_id',
    'project_name',
    'task_id',
    'task_name',
    'start_time',
    'end_time',
    'total_seconds',
    'status',
]

SEGMENT_COLUMNS = [
    'row_type',
    *TASK_COLUMNS,
    'segment_id',
    'segment_start',
    'segment_end',
    'duration_seconds',
]


def csv_filename(project_name=None):
    date = datetime.now().strftime('%Y-%m-%d')
    if project_name:
        return f'project-{_slug(project_name)}-{date}.csv'
    return f'timer-{date}.csv'


def export_tasks_csv(project_id=None, include_segments=False):
    if project_id is not None:
        tasks, _, _ = fetch_task_log(project_id=project_id, sort_by='id', sort_dir='asc')
    else:
        tasks, _, _ = fetch_task_log(sort_by='project', sort_dir='asc')

    output = io.StringIO()
    if include_segments:
        _write_with_segments(output, tasks)
    else:
        _write_tasks(output, tasks)

    buffer = io.BytesIO(output.getvalue().encode('utf-8-sig'))
    buffer.seek(0)
    return buffer


def _csv_time(value):
    if not value:
        return ''
    return format_local_datetime(value)


def _slug(name):
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', name).strip('-').lower()
    return slug or 'project'


def _task_fields(task):
    return {
        'project_id': task['project_id'],
        'project_name': task['project_name'],
        'task_id': task['task_id'],
        'task_name': task['task_name'],
        'start_time': _csv_time(task['start_time']),
        'end_time': _csv_time(task['end_time']),
        'total_seconds': task['total_seconds'] if task['total_seconds'] is not None else '',
        'status': task['status'],
    }


def _write_tasks(output, tasks):
    writer = csv.DictWriter(output, fieldnames=TASK_COLUMNS, lineterminator='\n')
    writer.writeheader()
    for task in tasks:
        writer.writerow(_task_fields(task))


def _write_with_segments(output, tasks):
    writer = csv.DictWriter(output, fieldnames=SEGMENT_COLUMNS, lineterminator='\n')
    writer.writeheader()
    segments = fetch_time_entries([task['task_id'] for task in tasks])
    empty_segment = {
        'segment_id': '',
        'segment_start': '',
        'segment_end': '',
        'duration_seconds': '',
    }
    for task in tasks:
        fields = _task_fields(task)
        writer.writerow({'row_type': 'task', **fields, **empty_segment})
        for entry in segments.get(task['task_id'], []):
            writer.writerow({
                'row_type': 'segment',
                **fields,
                'total_seconds': '',
                'segment_id': entry['id'],
                'segment_start': _csv_time(entry['start_time']),
                'segment_end': _csv_time(entry['end_time']),
                'duration_seconds': entry['duration_seconds'],
            })
