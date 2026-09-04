# Database schema for the Task Timer

**Purpose of this doc:** Human-readable data model for development and agent threads.
**Source of truth for DDL:** `database/schema.py`
**Schema version:** `2` (`PRAGMA user_version`)

---

## Overview

SQLite file: `database/timer.db` (gitignored).

```
projects ──< tasks ──< time_entries
```

- **projects:** grouping container (client, initiative, etc.).
- **tasks:** the thing you time; open (pausable) or closed (ended).
- **time_entries:** one row per completed Start→Stop segment.

---

## Design rules

### Segment-based timing

While a task runs, elapsed time is **not** stored as a growing row. It lives only in `tasks.running_since`.

A `time_entries` row is written when:

- User clicks **Stop**
- Another task **auto-stops** this one (single-active-timer rule)

**End task** is disabled while a timer is running. The user must Stop first; End then sums existing segments and closes the task. (`timing.end()` can still persist a leftover `running_since` if `/end_task` is called while running — a server-side guard, not the UI path.)

**Backup implication:** Downloading `.db` excludes the in-progress segment. It is not a row yet.

### Single active timer

Only one task may have `running_since` set at a time.

- **Primary enforcement:** `database/timing.py` — `stop_running()` before every start.
- **Safety net:** `running_flag` generated column + unique index, SQLite rejects a second runner if app code regresses.

### Task totals

- `time_entries.duration_seconds` — per segment (floored whole seconds).
- `tasks.total_seconds` — set **only on End task**, sum of segments at that moment.
- Open-task UI elapsed = sum(segments) + live segment from `running_since`.

### Open task reuse

Starting with the same **project + name** as an existing **open** task resumes that row (case-insensitive name match).

### Project names

Unique case-insensitively via `idx_projects_name_unique` (`COLLATE NOCASE`).

### Deletion

| Action         | Rule                                                                |
| -------------- | ------------------------------------------------------------------- |
| Delete project | Allowed only when it has no tasks (app check).                      |
| Delete task    | `DELETE FROM tasks` — entries removed via `ON DELETE CASCADE`. |

---

## Tables

### `projects`

| Column         | Role           |
| -------------- | -------------- |
| `id`         | Primary key    |
| `name`       | Display name   |
| `created_at` | UTC ISO-8601   |
| `status`     | e.g.`active` |

### `tasks`

| Column            | Role                                                            |
| ----------------- | --------------------------------------------------------------- |
| `id`            | Primary key                                                     |
| `project_id`    | →`projects.id`                                               |
| `name`          | Task label                                                      |
| `start_time`    | When task row was first created                                 |
| `end_time`      | Set when task is ended; NULL while open                         |
| `total_seconds` | Set on end                                                      |
| `status`        | `open` \| `closed`                                          |
| `running_since` | Non-NULL while timer running                                    |
| `running_flag`  | Generated:`1` if running; unique index enforces single runner |

### `time_entries`

| Column               | Role                             |
| -------------------- | -------------------------------- |
| `id`               | Primary key                      |
| `task_id`          | →`tasks.id` ON DELETE CASCADE |
| `start_time`       | Segment start (UTC ISO)          |
| `end_time`         | Segment end                      |
| `duration_seconds` | Floored seconds                  |

---

## Connection settings (`database/connection.py`)

- `PRAGMA foreign_keys = ON`
- `PRAGMA journal_mode = WAL`
- One connection per request via Flask `g`
- Timer mutations use `BEGIN IMMEDIATE` (`database/timing.py`)

---

## Schema evolution

- **Version 2** is the current schema (includes `running_flag`, CASCADE, NOCASE project names).
- If `user_version` ≠ 2 on startup, tables are dropped and recreated.
- **No legacy data to preserve** during development. Delete `database/timer.db` manually if you need a clean reset.

---

## Related features (same tables, no extra schema)

| Feature                 | Notes                                                                             |
| ----------------------- | --------------------------------------------------------------------------------- |
| Flat Task Log / sorting | Read-only`fetch_task_log()` over `tasks` ⋈ `projects`                      |
| CSV export              | Same`fetch_task_log()` join; optional `time_entries` rows via `?segments=1` |
| `.db` backup          | File copy via`sqlite3.Connection.backup()`                                      |
