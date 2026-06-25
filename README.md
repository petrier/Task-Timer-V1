# Timer App

A lightweight, local time tracker for projects and tasks. No accounts, no cloud, no external services — just a small Flask app that runs on your machine and stores everything in a SQLite file.

I originally built this to track work that needed very specific timing: short, repeatable tasks where minutes (and sometimes seconds) matter. That came up in task-based AI training, where you often need to log many small units of work rather than one long session. The recent project/task structure makes that clearer — **tasks** are what you time; **projects** group them so you can keep a readable record of what you worked on.

## Why use this

- **Local only** — data stays on your computer in `database/timer.db`
- **Minimal setup** — Python plus one dependency (Flask). SQLite is included with Python
- **Flexible granularity** — track long project work or many short micro-tasks in one session
- **Multiple timers in the UI** — add several task rows; only one runs at a time
- **Segment timing** — start, stop, and resume tasks; time entries are saved per segment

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

Using a virtual environment is recommended but not required:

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

On first run, the app creates `database/timer.db` automatically. That file is gitignored and holds all your projects, tasks, and time entries.

## How it works

### Timer page

1. Choose a **project** (or create one inline).
2. Enter a **task** name.
3. Click **Start** (or press **Enter** in the task name field).
4. **Stop** pauses and saves a time segment; you can start again on the same task.
5. **End task** closes the task and totals its segments.
6. Use **+ Add task** to track another task in the same view.

Only one timer runs at a time. Starting another task automatically stops the current one.

### Projects page

Create and manage projects. Project names link to that project’s task log. A project can only be deleted when it has no tasks.

### Task Log

View all tasks grouped by project. Click a project name to open its dedicated log page.

## Project structure

```
Timer_app/
├── app.py              # Flask app, routes, database setup
├── requirements.txt
├── database/           # Created at runtime (timer.db)
├── templates/          # HTML pages
└── static/
    ├── css/
    └── js/
```

## Data

All data is stored locally in SQLite. There is no sync, backup, or export built in — copy `database/timer.db` if you want to back up or move your history.

## License

No license specified yet. Use and adapt as you see fit for personal use; add a license file if you plan to share or extend the project further.
