# Task Timer

A lightweight local time tracker for projects and tasks. You don't need any accounts or external services, you can just use this small Flask app that runs on your machine (you need Python) and stores everything in a local SQLite file/db that sits inside the project folder unless you define another path for it.

I originally built this to track work that needed very specific timing for tasks, with pause and continue option. In a way it was just advanced version of using manual timer and a notepad. I used this mainly in AI training work where I wanted to log very specific work time for tasks. I expanded this with a project/task structure that allows for longer record keeping for projects and tasks. Basically **tasks** are what you time, and you use **projects** to group them so you can keep an easy record of what you worked on.

## Why use this

- This a **local only** project meaning all the data stays on your computer in `database/timer.db`
- You only need a **minimal setup** with Python plus one dependency (Flask). SQLite is included with Python.
- You have **flexible granularity** as you can track long project work or many short micro-tasks in one session.
- **Multiple timers in the UI** means simply that you can add several task rows, but by design only one run at a time.
- **Segment timing** is was key feature for me originally. As you start, stop, and resume tasks, the time entries are saved per segment.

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

Of course using a virtual environment is usually the recommendation, but it's not required:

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

![1782482401705](image/README/1782482401705.png)

### Projects page

Create and manage projects. Project names link to that project’s task log. A project can only be deleted when it has no tasks.

![1782482447975](image/README/1782482447975.png)

### Task Log

View all tasks grouped by project. Click a project name to open its dedicated log page.

![1782482503498](image/README/1782482503498.png)

#### Individual Project Task List

![1782482543658](image/README/1782482543658.png)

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

## HTML templates (optional polish)

The pages in `templates/` work fine in browsers as they are. Here are some low-priority improvements worth considering for further accessibility improvements:

- Wrap table header and body rows in `<thead>` and `<tbody>` (`projects.html`, `_task_table.html`).
- Use a page-level `<h1>` on Projects and Task Log views — those pages currently start at `<h2>`, which skips a heading level for screen readers.
- Add a `<label>` for the “Create project” input on the Projects page (the timer page already labels its fields).
- Replace inline `style="display: inline"` on delete forms with a CSS class.
- Optional table extras: `scope="col"` on `<th>` cells and a `<caption>` where it helps context.

None of this is required for normal use; it mostly helps validators, assistive tech, and long-term maintainability.

## License

No license specified yet. Use and adapt as you see fit for personal use.
