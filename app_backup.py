from flask import Flask, render_template, request, redirect, jsonify
from datetime import datetime, timezone
import math
import sqlite3

app = Flask(__name__, template_folder='templates', static_folder='static')
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # os.path.abspath(__file__) gets the absolute path of the current file
DB_PATH = os.path.join(BASE_DIR, '..', 'database', 'timer.db')  # adjust based on where your script is
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)    # os.makedirs creates the directory if it doesn't exist


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    start_time TEXT,
    end_time TEXT,
    total_minutes INTEGER DEFAULT 0,
    status TEXT DEFAULT 'open'
);""")                                          # cur.execute creates a table if it doesn't exist
    cur.execute("""
CREATE TABLE IF NOT EXISTS time_entries (
    id INTEGER PRIMARY KEY,
    project_id INTEGER,
    start_time TEXT,
    end_time TEXT,
    duration_minutes INTEGER,
    FOREIGN KEY(project_id) REFERENCES projects(id)
);""")
    conn.commit()                              # conn.commit saves changes to the database
    conn.close()                               # conn.close closes the database connection

# @app.before_first_request                   # @app.before_first_request runs before the first request to the app
# def setup():                                #    # This function initializes the database when the app starts
#     init_db()                               # note that before_first_request is deprecated in Flask 2.2 and later, 
#                                             # so we explicitly call init_db() in the main block instead

@app.route('/')                          # @app.route('/') defines the route for the index page             
def index():
    return render_template('index.html')    # # render_template renders the index.html template

# More routes for start, stop, end project will go here.

@app.route('/start_project', methods=['POST'])
def start_project():
    data = request.get_json()
    project_name = data.get('project_name')
    start_time = datetime.now().isoformat()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT INTO projects (name, start_time) VALUES (?, ?)", (project_name, start_time))
    project_id = cur.lastrowid
    conn.commit()
    conn.close()

    return jsonify({"project_id": project_id})

@app.route('/stop_timer', methods=['POST'])
def stop_timer():
    data = request.get_json()
    project_id = data.get('project_id')
    start_time = data.get('start_time')

    start_dt = datetime.fromisoformat(start_time)  # timezone-aware
    end_time = datetime.now(timezone.utc)          # make end_time also aware

    duration_minutes = math.ceil((end_time - start_dt).total_seconds() / 60)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO time_entries (project_id, start_time, end_time, duration_minutes) VALUES (?, ?, ?, ?)",
        (project_id, start_dt.isoformat(), end_time.isoformat(), duration_minutes)
    )
    conn.commit()
    conn.close()

    return jsonify({"message": "Segment recorded", "duration_minutes": duration_minutes})


@app.route('/end_project', methods=['POST'])
def end_project():
    data = request.get_json()
    project_id = data.get('project_id')
    end_time = datetime.now(timezone.utc)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Sum durations from time_entries
    cur.execute("SELECT SUM(duration_minutes) FROM time_entries WHERE project_id = ?", (project_id,))
    total = cur.fetchone()[0] or 0

    # Optional: round up to full minutes
    total_minutes = math.ceil(total)

    # Update the project
    cur.execute(
        "UPDATE projects SET end_time = ?, total_minutes = ?, status = 'closed' WHERE id = ?",
        (end_time.isoformat(), total_minutes, project_id)
    )
    conn.commit()
    conn.close()

    return jsonify({"message": "Project ended", "total_minutes": total_minutes})



if __name__ == '__main__':
    init_db()  # ✅ explicitly run setup code
    app.run(debug=True)
