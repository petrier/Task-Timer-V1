# Task Timer

A lightweight local time tracker for projects and tasks. You don't need any accounts or external services, just Python running. This small Flask app runs on your machine and stores everything in a local SQLite file/db that sits inside the project folder.

I originally built a simpler version of this app to track work that needed very specific timing for tasks, with just pause and continue option on single **tasks**. In a way the first version was just an advanced version of using timer and a notepad. I used this mainly in AI training work where I wanted to log very specific work time for tasks. I expanded this with a project/tasks structure that allows for more comprehensive record keeping for projects and tasks.

Basically **tasks** are what you time, and you use **projects** to group them so you can keep an easy record of what you worked on. It's a simple app, but the point is you control all the data, you can backup the database anywhere you want super easy, and it's very light to run.

## Why use this

- This a **local only** project meaning all the data stays on your computer in `database/timer.db`
- You only need a **minimal setup** with Python plus one dependency (Flask). SQLite is included with Python.
- You have **reasonable level of flexibility** for a small app of this scale with unlimited tasks for any amount of projects, and clear overviews of the projects and tasks in UI.
- **You also have multiple timers in the main timer UI** which simply means that you can add several task rows, but crucially, and by design, **you can run only one at a time**.
- **Segment timing** is was key feature for me from the get go. As you start, stop, and resume tasks, the time entries are saved per segment.
- There's a simple backup function that creates a copy of your whole database, plus CSV export for a project or everything.

## Requirements

- Python **3.10 or newer** (developed and tested with 3.13.2; any recent 3.x close to that should work)
- pip

## Installation

Clone the repository, then install the required libraries from `requirements.txt`:

```bash
git clone https://github.com/petrier/Timer_app.git
cd Timer_app
pip install -r requirements.txt
```

Using a virtual environment is usually the recommendation, but it's not required:

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Running the app

From the project root:

```bash
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

On first run, the app creates `database/timer.db` automatically within the project folder. That file is gitignored and holds all your projects, tasks, and time entries.

## How it works

### Timer page

1. Choose a **project** (or create one inline).
2. Enter a **task** name.
3. Click **Start** (or press **Enter** in the task name field).
4. **Stop** pauses and saves a time segment; you can start again on the same task.
5. **End task** closes the task and totals its segments.
6. Use **+ Add task** to track another task in the same view.

Only one timer runs at a time. Starting another task automatically stops the current one.

![1785910583107](image/README/1785910583107.png)

### Projects page

Create and manage projects. Project names link to that project’s task log. A project can only be deleted when it has no tasks.

![1785910642379](image/README/1785910642379.png)

### Task Log

View all tasks in one sortable table across every project. By default, open tasks appear first (the most recently started first), then closed tasks with the most recently closed first. Sort by project, task ID, name, start, end, total time, or status. Project names link to that project’s task log.

![1785910701331](image/README/1785910701331.png)

### Individual Project View with Task List

![1785910736203](image/README/1785910736203.png)

## Project structure

```
Timer_app/
├── app.py              # Flask routes (thin handlers)
├── database/           # Connection, schema, queries, timing; timer.db at runtime
│   ├── connection.py
│   ├── schema.py
│   ├── queries.py
│   ├── timing.py
│   ├── backup.py
│   └── export.py
├── docs/
│   └── SCHEMA.md       # Data model reference
├── requirements.txt
├── templates/          # Jinja HTML (shared layout)
└── static/
    ├── css/
    └── js/
```

## Data

All data is stored locally in SQLite at `database/timer.db`. Use **Backup & Export** in the nav to download a dated `.db` copy (for example `timer-2026-07-10.db`) or a CSV of one project or all projects. Restore from the `.db` file only — CSV is a human-readable archive, not an import. Your live database is not modified by either download. Stop any running timers first if you want the current segment included; only completed Start→Stop cycles are written to the database.

To reset the database during development, delete `database/timer.db` and restart the app. Schema version 2 is applied automatically on startup (see `docs/SCHEMA.md`).

## Important notes about the scope of the project

This is a personal local tool, not a production web service. It assumes you run it on your own machine (default: `127.0.0.1`). It has no authentication, CSRF protection, or other hardening for internet or LAN deployment. The default `SECRET_KEY` is for local development only. Do not expose the app to a network without treating that as a deliberate, unsafe choice.

Also, the supported way to run this is `python app.py` from the project root. Timer and database logic live in `database/`; routes stay in `app.py`. The database is initialized on that path only, not when loaded via WSGI or a production server.

## License

No license specified yet. Use and adapt as you see fit for personal use.
