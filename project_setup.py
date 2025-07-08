import os
import pandas as pd

# Define project structure relative to current working directory
project_root = os.path.join(os.getcwd(), 'timer_app')
structure = {
    '': ['app.py'],
    'templates': ['layout.html', 'index.html'],
    'static/css': ['style.css'],
    'static/js': ['timer.js'],
    'database': ['timer.db']
}

# Create directories and files
for folder, files in structure.items():
    dir_path = os.path.join(project_root, folder)     # os.path.join creates a path relative to the project root
    os.makedirs(dir_path, exist_ok=True)              #  Create directories if they don't exist
    for filename in files:
        file_path = os.path.join(dir_path, filename)    # Create file paths relative to the directory
        if not os.path.exists(file_path):               # Check if the file already exists  
            with open(file_path, 'w') as f:
                if filename == 'app.py':
                    f.write("""from flask import Flask, render_template, request, redirect, jsonify
from datetime import datetime
import sqlite3

app = Flask(__name__, template_folder='templates', static_folder='static')
DB_PATH = 'database/timer.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(\"\"\"
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    start_time TEXT,
    end_time TEXT,
    total_minutes INTEGER DEFAULT 0,
    status TEXT DEFAULT 'open'
);\"\"\")
    cur.execute(\"\"\"
CREATE TABLE IF NOT EXISTS time_entries (
    id INTEGER PRIMARY KEY,
    project_id INTEGER,
    start_time TEXT,
    end_time TEXT,
    duration_minutes INTEGER,
    FOREIGN KEY(project_id) REFERENCES projects(id)
);\"\"\")
    conn.commit()
    conn.close()

@app.before_first_request
def setup():
    init_db()

@app.route('/')
def index():
    return render_template('index.html')

# More routes for start, stop, end project will go here.

if __name__ == '__main__':
    app.run(debug=True)
""")
                elif filename == 'layout.html':
                    f.write("""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Timer</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
    <script src="{{ url_for('static', filename='js/timer.js') }}" defer></script>
</head>
<body>
    {% block content %}{% endblock %}
</body>
</html>
""")
                elif filename == 'index.html':
                    f.write("""{% extends 'layout.html' %}
{% block content %}
<div id="app">
  <h1>Timer App</h1>
  <input id="project-name" placeholder="Project Name"/>
  <button id="start-btn">Start</button>
  <button id="stop-btn" disabled>Stop</button>
  <button id="end-btn" disabled>End Project</button>
  <div id="timer-display">00:00:00</div>
</div>
{% endblock %}
""")
                elif filename == 'style.css':
                    f.write("""body {
    font-family: Arial, sans-serif;
    margin: 40px;
}
#timer-display {
    font-size: 2em;
    margin-top: 20px;
}
button {
    margin: 5px;
}
""")
                elif filename == 'timer.js':
                    f.write("""let startTime, elapsed = 0, timerInterval;

function updateDisplay() {
    const display = document.getElementById('timer-display');
    let diff = Date.now() - startTime + elapsed;
    let date = new Date(diff);
    display.textContent = date.toISOString().substr(11, 8);
}

document.getElementById('start-btn').addEventListener('click', () => {
    startTime = Date.now();
    timerInterval = setInterval(updateDisplay, 1000);
    document.getElementById('start-btn').disabled = true;
    document.getElementById('stop-btn').disabled = false;
    document.getElementById('end-btn').disabled = true;
});

document.getElementById('stop-btn').addEventListener('click', () => {
    clearInterval(timerInterval);
    elapsed += Date.now() - startTime;
    document.getElementById('start-btn').disabled = false;
    document.getElementById('stop-btn').disabled = true;
    document.getElementById('end-btn').disabled = false;
});

document.getElementById('end-btn').addEventListener('click', () => {
    clearInterval(timerInterval);
    elapsed = 0;
    document.getElementById('timer-display').textContent = '00:00:00';
    document.getElementById('start-btn').disabled = false;
    document.getElementById('stop-btn').disabled = true;
    document.getElementById('end-btn').disabled = true;
});
""")

