"""
The Last-Minute Life Saver
AI-powered productivity companion: proactive task planning, prioritization,
and autonomous scheduling assistance.
"""
import sqlite3
import os
import math
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, g, render_template

DB_PATH = os.path.join(os.path.dirname(__file__), "lifesaver.db")
app = Flask(__name__)

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            category TEXT DEFAULT 'General',
            deadline TEXT NOT NULL,
            estimated_minutes INTEGER DEFAULT 30,
            importance INTEGER DEFAULT 3,
            status TEXT DEFAULT 'pending',
            progress INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT,
            ai_score REAL DEFAULT 0,
            scheduled_start TEXT
        );

        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            streak INTEGER DEFAULT 0,
            last_checked TEXT,
            target_per_week INTEGER DEFAULT 7
        );

        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER,
            action TEXT,
            note TEXT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# AI Engine: prioritization, scheduling suggestions, nudges
# ---------------------------------------------------------------------------

def compute_ai_score(deadline_str, importance, estimated_minutes, progress):
    """Heuristic 'AI' urgency-importance-effort scoring engine.
    Combines time pressure (exponential decay as deadline nears),
    declared importance, effort cost, and current progress to produce
    a 0-100 actionability score driving prioritization."""
    try:
        deadline = datetime.fromisoformat(deadline_str)
    except ValueError:
        deadline = datetime.now() + timedelta(days=1)

    now = datetime.now()
    hours_left = (deadline - now).total_seconds() / 3600.0

    if hours_left <= 0:
        urgency = 100
    else:
        # Exponential urgency curve: spikes hard inside 24h
        urgency = 100 * math.exp(-hours_left / 48.0)
        urgency = min(urgency, 99)

    importance_score = (importance / 5.0) * 100

    # Effort penalty: long tasks need to start sooner -> boost score
    effort_hours = max(estimated_minutes / 60.0, 0.1)
    effort_factor = min(effort_hours / max(hours_left, 0.5), 3) * 15

    # Progress reduces remaining pressure slightly (encourages finishing started tasks less than starting new urgent ones)
    progress_adjust = -((progress / 100.0) * 5)

    score = (urgency * 0.55) + (importance_score * 0.30) + effort_factor + progress_adjust
    return round(max(0, min(score, 100)), 1)


def get_recommendation(task, hours_left):
    title = task["title"]
    if hours_left <= 0:
        return f"⚠️ '{title}' is overdue. Drop other work and finish this now, or reschedule immediately."
    if hours_left < 3:
        return f"🔥 Critical: '{title}' is due in under 3 hours. Start a focused sprint right now."
    if hours_left < 24:
        return f"⏰ '{title}' is due today/tomorrow. Block {task['estimated_minutes']} minutes in your next free slot."
    if hours_left < 72:
        return f"📌 '{title}' is coming up in {int(hours_left/24)} day(s). Break it into 2-3 sub-steps and start one today."
    return f"🗓️ '{title}' has breathing room. Schedule it for a low-energy time slot to stay ahead."


def suggest_schedule(tasks):
    """Autonomous scheduling: greedily place top-priority pending tasks
    into upcoming free time blocks (9am-9pm, 30-min granularity), avoiding
    overlap, today through next 3 days."""
    now = datetime.now()
    blocks = []
    cursor = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    end_window = now + timedelta(days=3)

    sorted_tasks = sorted(
        [t for t in tasks if t["status"] != "completed"],
        key=lambda t: t["ai_score"],
        reverse=True,
    )

    occupied_end = cursor
    for t in sorted_tasks:
        # Skip non-working hours
        start = occupied_end
        while start.hour < 8 or start.hour >= 21:
            start = (start + timedelta(hours=1)).replace(minute=0)
        duration = timedelta(minutes=t["estimated_minutes"])
        finish = start + duration
        deadline = datetime.fromisoformat(t["deadline"]) if t["deadline"] else end_window
        if start > deadline:
            continue  # can't schedule before its own deadline meaningfully
        blocks.append(
            {
                "task_id": t["id"],
                "title": t["title"],
                "start": start.isoformat(timespec="minutes"),
                "end": finish.isoformat(timespec="minutes"),
            }
        )
        occupied_end = finish + timedelta(minutes=10)  # buffer
        if occupied_end > end_window:
            break
    return blocks


# ---------------------------------------------------------------------------
# Routes - pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# API - Tasks
# ---------------------------------------------------------------------------

@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    db = get_db()
    rows = db.execute("SELECT * FROM tasks ORDER BY ai_score DESC").fetchall()
    tasks = []
    for r in rows:
        t = dict(r)
        deadline = datetime.fromisoformat(t["deadline"])
        hours_left = (deadline - datetime.now()).total_seconds() / 3600.0
        t["hours_left"] = round(hours_left, 1)
        t["recommendation"] = get_recommendation(t, hours_left)
        tasks.append(t)
    return jsonify(tasks)


@app.route("/api/tasks", methods=["POST"])
def create_task():
    data = request.get_json(force=True)
    title = data.get("title", "").strip()
    if not title:
        return jsonify({"error": "Title required"}), 400
    deadline = data.get("deadline")
    if not deadline:
        return jsonify({"error": "Deadline required"}), 400
    description = data.get("description", "")
    category = data.get("category", "General")
    estimated_minutes = int(data.get("estimated_minutes", 30))
    importance = int(data.get("importance", 3))

    score = compute_ai_score(deadline, importance, estimated_minutes, 0)

    db = get_db()
    cur = db.execute(
        """INSERT INTO tasks (title, description, category, deadline, estimated_minutes,
           importance, ai_score) VALUES (?,?,?,?,?,?,?)""",
        (title, description, category, deadline, estimated_minutes, importance, score),
    )
    db.execute(
        "INSERT INTO activity_log (task_id, action, note) VALUES (?,?,?)",
        (cur.lastrowid, "created", title),
    )
    db.commit()
    return jsonify({"id": cur.lastrowid, "ai_score": score}), 201


@app.route("/api/tasks/<int:task_id>", methods=["PATCH"])
def update_task(task_id):
    data = request.get_json(force=True)
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404

    fields = {}
    for key in ["title", "description", "category", "deadline", "estimated_minutes", "importance", "progress", "status"]:
        if key in data:
            fields[key] = data[key]

    if "progress" in fields and int(fields["progress"]) >= 100:
        fields["status"] = "completed"
        fields["completed_at"] = datetime.now().isoformat()

    merged = dict(row)
    merged.update(fields)
    score = compute_ai_score(
        merged["deadline"], int(merged["importance"]), int(merged["estimated_minutes"]), int(merged.get("progress", 0))
    )
    fields["ai_score"] = score

    set_clause = ", ".join(f"{k}=?" for k in fields.keys())
    values = list(fields.values()) + [task_id]
    db.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", values)
    db.execute(
        "INSERT INTO activity_log (task_id, action, note) VALUES (?,?,?)",
        (task_id, "updated", ", ".join(fields.keys())),
    )
    db.commit()
    return jsonify({"ok": True, "ai_score": score})


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    db.commit()
    return jsonify({"ok": True})


@app.route("/api/schedule", methods=["GET"])
def schedule():
    db = get_db()
    rows = [dict(r) for r in db.execute("SELECT * FROM tasks").fetchall()]
    return jsonify(suggest_schedule(rows))


@app.route("/api/insights", methods=["GET"])
def insights():
    db = get_db()
    rows = [dict(r) for r in db.execute("SELECT * FROM tasks").fetchall()]
    pending = [t for t in rows if t["status"] != "completed"]
    completed = [t for t in rows if t["status"] == "completed"]
    overdue = [
        t for t in pending if datetime.fromisoformat(t["deadline"]) < datetime.now()
    ]
    critical = [
        t for t in pending
        if 0 < (datetime.fromisoformat(t["deadline"]) - datetime.now()).total_seconds() / 3600 < 24
    ]

    completion_rate = round((len(completed) / len(rows) * 100), 1) if rows else 0

    top_task = max(pending, key=lambda t: t["ai_score"]) if pending else None

    tips = []
    if overdue:
        tips.append(f"You have {len(overdue)} overdue task(s) — tackle the most overdue one immediately to regain control.")
    if critical:
        tips.append(f"{len(critical)} task(s) are due within 24 hours. Consider blocking focus time now.")
    if not overdue and not critical and pending:
        tips.append("You're on track. Use today to get ahead on a high-effort upcoming task.")
    if completion_rate >= 70 and rows:
        tips.append("Great consistency! Your completion rate is strong — keep the momentum.")
    if not tips:
        tips.append("Add a task to get personalized AI recommendations.")

    return jsonify(
        {
            "total": len(rows),
            "pending": len(pending),
            "completed": len(completed),
            "overdue": len(overdue),
            "critical_24h": len(critical),
            "completion_rate": completion_rate,
            "top_priority": dict(top_task) if top_task else None,
            "tips": tips,
        }
    )


# ---------------------------------------------------------------------------
# API - Habits
# ---------------------------------------------------------------------------

@app.route("/api/habits", methods=["GET"])
def list_habits():
    db = get_db()
    rows = db.execute("SELECT * FROM habits").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/habits", methods=["POST"])
def create_habit():
    data = request.get_json(force=True)
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"error": "Name required"}), 400
    target = int(data.get("target_per_week", 7))
    db = get_db()
    cur = db.execute(
        "INSERT INTO habits (name, target_per_week) VALUES (?,?)", (name, target)
    )
    db.commit()
    return jsonify({"id": cur.lastrowid}), 201


@app.route("/api/habits/<int:habit_id>/check", methods=["POST"])
def check_habit(habit_id):
    db = get_db()
    row = db.execute("SELECT * FROM habits WHERE id=?", (habit_id,)).fetchone()
    if not row:
        return jsonify({"error": "Not found"}), 404
    today = datetime.now().date().isoformat()
    last = row["last_checked"]
    streak = row["streak"]
    if last == today:
        pass  # already checked today
    elif last == (datetime.now().date() - timedelta(days=1)).isoformat():
        streak += 1
    else:
        streak = 1
    db.execute(
        "UPDATE habits SET streak=?, last_checked=? WHERE id=?", (streak, today, habit_id)
    )
    db.commit()
    return jsonify({"streak": streak})


@app.route("/api/habits/<int:habit_id>", methods=["DELETE"])
def delete_habit(habit_id):
    db = get_db()
    db.execute("DELETE FROM habits WHERE id=?", (habit_id,))
    db.commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
