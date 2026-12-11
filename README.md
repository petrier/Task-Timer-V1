# Task Timer

> **Status: not actively maintained.** The app works as described below (last tested with Python 3.13 and Flask 3.1), but no further updates are planned, and issues or pull requests will not get a response.

## The App Summary

- A lightweight local time tracker for projects and tasks. Track your projects and tasks locally without external services, you only need to have Python running.
- This small Flask app runs on your machine and stores everything in a local SQLite file/db that sits inside the project folder.
- Tasks are what you time, and you use projects to group them.
- It's a simple app, but you control all the data. You easily backup your whole db, and store that anywhere you want.
- You also have a CSV export option, that can be used for archiving projects and for integrating data with almost any other tool. CSV export offers also the option to include individual segment times, if you need very granular data.
- The app is also very light to run.

Below is a description of the development of the app, and related agentic dev experiments. If you want to **skip it**, you can continue reading about the main specs of the app from **[Why use this](#why-use-this-app)** onwards.

---

## Short story of the process

I originally built a much simpler version of this app to track work that needed very specific task durations. The original app was basically just a quickly mocked up tool with pause and continue option on single tasks. In a way the first version was just an advanced version of using a manual timer and a notepad to jot down work time. I used that tool mainly in AI training work where I wanted to log very specific work time for tasks.

Since I found this app useful in general, the idea of expanding it further with a wider projects/tasks structure seemed like a good idea. This expansion was also a good chance to experiment with the iterative and collaborative human/agent development process. I also wanted to experiment with creating a greenfield one-shot version of the app.

Since the project was constantly growing, as I was coming up with new ideas for functions and extensions all the time, I did not know when a "ready" version of the app would arrive. At the same time I needed a fixed point for extracting the specs for the greenfield agent one-shot run. I needed to pause the development process for a moment and freeze a version to have a clear one-to-one comparison point between the two versions. I did this before I had done the database foundation refactoring, or changed the Task Log structure or created the CSV export. At this stage the project was complex enough that it was valuable to test various things and see other solutions.

### What this repo contains

- The application in this repo is the version that I've been developing feature by feature, layer by layer, from the ground up. I've worked so far primarily with the Cursor agent, mostly running with the Composer 2.5 model, switching later to Grok 4.6. My usual set-up is running the Cursor agent in its own window while I monitor and manually edit the code in VS Code. I use VS Code because of habit, and it's lighter to run than the Cursor IDE.
- This repo contains the main development line of the project, and has been developed considerably further than the monolith snapshot or the greenfield agent run.
- The comparison between versions was done between the agent-run version and the monolith snapshot. See details below.

### Monolith vs the greenfield one-shot agent-run

- The core idea of the greenfield one-shot run experiment was that the agent/harness was presented with a very detailed, but stack-agnostic [spec doc](https://github.com/petrier/task-timer-claude-oneshot-supervised/blob/main/docs/FUNCTIONAL_SPEC.md), so it could decide the architecture of the app on its own.
- This [monolith snapshot tag](https://github.com/petrier/Task-Timer-V1/tree/snapshot/monolith) is the earlier version of the app that was used as the baseline for the detailed spec docs, which were the base for the greenfield one-shot Claude Code run.
- This [independent repo](https://github.com/petrier/task-timer-claude-oneshot-supervised) contains the app that Claude Code (running solely Opus 5) came up with. I used a Docker Container restricting the agent to work within set boundaries. The .devcontainer was a modified version of the Anthropic's own [.devcontainer template](https://github.com/anthropics/claude-code/tree/main/.devcontainer) (downloaded/accessed Aug 9, 2026).

### Greenfield one-shot results and learnings

- Claude Code decided on a stack that was almost identical to the original app (Flask, SQLite).
- Once presented with a clear structure, detailed functions and behaviours, data model, etc, the agent/harness opted for a neatly modularized structure. While this is informative for future development, I felt it was still unneeded for an app of this size, at least for the time being.
- The app created by Claude also gave other valuable pointers, mainly for reinforcing or improving certain functions or parameters, many of which I did decide to adopt. The details can be found mainly from this [commit](https://github.com/petrier/Task-Timer-V1/commit/b19afec109f566d7a6feecb51a0f746f484dd589).
- The agent-run repo has also extensive [documentation](https://github.com/petrier/task-timer-claude-oneshot-supervised/blob/main/docs/EXPERIMENT_LOG.md) of the agent's dev process, and a [comparison](https://github.com/petrier/task-timer-claude-oneshot-supervised/blob/main/docs/COMPARISON.md) with the monolith snapshot.

### Notes on the overall process

- In most cases the traditional iterative dev process working layer by layer, expanding the structure and adding functionality as you go, is the only solution. It's hard to write out a detailed spec (like [this](https://github.com/petrier/task-timer-claude-oneshot-supervised/blob/main/docs/FUNCTIONAL_SPEC.md)) right off the bat if you don't know exactly what you want down to the last detail, which is usually not possible. A one-shot run can obviously work with much less detail. This spec was extracted from a working app, so it goes a lot further than it strictly needed to.
- Using greenfield one-shot builds can, once you have reached a sufficient level of complexity, either reinforce or challenge your stack or architecture choices or offer various other ideas for improvements.

---

## Why use this app

- This is a locally run application, meaning all the data stays on your computer in `database/timer.db`.
- You only need a **minimal setup** with Python plus one dependency (Flask). SQLite is included with Python.
- You have a **reasonable level of flexibility** for a small app of this scale with unlimited tasks for any amount of projects, and clear overviews of the projects and tasks in the UI.
- You can have **multiple timers** in the main timer UI, but by design you can **run only one at a time**.
- Segment timing was a key feature from the get go. As you start, stop, and resume tasks, the time entries are saved per segment. These are aggregated to total time in the end, but the segments are accessible data as well.
- There's a simple backup function that creates a copy of your whole database.
- You have also a CSV export option, both for individual projects or all of them, with the additional option of including segment times separately.

## Requirements

- Python **3.11 or newer** (developed and tested with 3.13.2; any recent 3.x close to that should work)
- pip

## Installation

Clone the repository, then install the required libraries from `requirements.txt`:

```bash
git clone https://github.com/petrier/Task-Timer-V1
cd Task-Timer-V1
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

For development, you can turn on Flask debug mode (auto-reload on code changes and the interactive debugger) by setting `FLASK_DEBUG=1`:

```bash
# Windows (PowerShell)
$env:FLASK_DEBUG = "1"; python app.py

# macOS / Linux
FLASK_DEBUG=1 python app.py
```

Debug mode is off by default. Never turn it on when the app is reachable from a network.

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

![1787906592243](image/README/1787906592243.png)

### Projects page

Create and manage projects. Project names link to that project’s task log. A project can only be deleted when it has no tasks.

![1787906641043](image/README/1787906641043.png)

### Task Log

View all tasks in one sortable table across every project. By default, open tasks appear first (the most recently started first), then closed tasks with the most recently closed first. Sort by project, task ID, name, start, end, total time, or status. Project names link to that project’s task log.

![1787906672160](image/README/1787906672160.png)

### Individual Project View with Task List

View project specifc tasks in one sortable table. By default, open tasks appear first (the most recently started first), then closed tasks with the most recently closed first. Sort by task ID, name, start, end, total time, or status.

![1787906819634](image/README/1787906819634.png)

### Backup & Export

Backup downloads a copy of the SQLite database that can be used for backup and restore. Stop a running timer if you want the current segment to be included. Paused tasks are stored.

![1787906930566](image/README/1787906930566.png)

## Project structure

```
Task-Timer-V1/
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

All data is stored locally in SQLite at `database/timer.db`. Use **Backup & Export** in the nav to download a dated `.db` copy (for example `timer-2026-07-10.db`) or a CSV of one project or all projects. Restore from the `.db` file only. CSV file export is only for archiving projects or integrating data with other apps. You can't import CSV files. Your live database is not modified by either download. Stop any running timers first if you want the current segment included; only completed Start→Stop cycles are written to the database.

To reset the database during development, delete `database/timer.db` and restart the app. Schema version 2 is applied automatically on startup (see `docs/SCHEMA.md`).

## Important notes about the scope of the project

This is a personal local tool, not a production web service. It assumes you run it on your own machine (default: `127.0.0.1`). It has no authentication, CSRF protection, or other hardening for internet or LAN deployment. The default `SECRET_KEY` is for local development only. Do not expose the app to a network without treating that as a deliberate, unsafe choice.

Also, the supported way to run this is `python app.py` from the project root. Timer and database logic live in `database/`; routes stay in `app.py`. The database is initialized on that path only, not when loaded via WSGI or a production server.

## License

Copyright © 2026 Petri Ilmari Hoffrén (formerly Ruikka). All rights reserved.

The source is public for viewing only. Beyond what GitHub's Terms of Service allow (viewing and forking on GitHub), no permission is granted to use, copy, modify, or distribute it.The source is public for viewing only. No permission is granted to use, copy, modify, or distribute it.
