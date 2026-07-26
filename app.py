"""
CoderSpace — Daily Practice Streak Tracker with Login & Admin Panel
---------------------------------------------------------------------
Every user registers/logs in with credentials stored (hashed) in the
database. Each user gets their own independent streaks per
language + topic. A special admin account can see every registered
user and exactly what they're studying.

Run:
    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000

Default admin account (created automatically on first run):
    username: shridharpatil
    password: prajshri@1103
  -> Change this password after first login (Account page, or edit
     directly in the database) before using this in production.
"""

import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect, url_for, flash, g, session
)
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "coderspace.db"

app = Flask(__name__)
app.secret_key = "change-this-secret-key-in-production"

DEFAULT_ADMIN_USERNAME = "shridharpatil"
DEFAULT_ADMIN_PASSWORD = "prajshri@1103"

LANGUAGE_TOPICS = {
    "Python": ["Basics", "Loops", "Functions", "OOP", "Data Structures",
               "Algorithms", "File Handling", "APIs", "Flask", "Pandas"],
    "PowerBI": ["DAX", "Data Modeling", "Power Query", "Visualizations",
                "Dashboards", "Reports"],
    "JavaScript": ["Basics", "DOM", "Async/Await", "React", "Node.js"],
    "SQL": ["Joins", "Subqueries", "Window Functions", "Indexing", "Schema Design"],
    "Java": ["Basics", "OOP", "Collections", "Streams", "Spring"],
    "C++": ["Basics", "Pointers", "STL", "OOP", "Algorithms"],
    "Other": ["General Practice"],
}

BADGE_MILESTONES = [
    (7, "Week Warrior", "🔥"),
    (14, "Fortnight Fighter", "⚡"),
    (21, "Habit Hacker", "🧠"),
    (30, "Monthly Machine", "🚀"),
    (60, "Unstoppable", "💎"),
    (100, "Century Coder", "👑"),
    (365, "Year-Long Legend", "🏆"),
]


# ----------------------------------------------------------------------
# Database helpers
# ----------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS streaks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            language TEXT NOT NULL,
            topic TEXT NOT NULL,
            current_streak INTEGER NOT NULL DEFAULT 0,
            longest_streak INTEGER NOT NULL DEFAULT 0,
            total_days INTEGER NOT NULL DEFAULT 0,
            last_practice_date TEXT,
            UNIQUE(user_id, language, topic)
        );

        CREATE TABLE IF NOT EXISTS practice_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            language TEXT NOT NULL,
            topic TEXT NOT NULL,
            content TEXT,
            logged_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS badges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            language TEXT NOT NULL,
            topic TEXT NOT NULL,
            badge_name TEXT NOT NULL,
            milestone INTEGER NOT NULL,
            earned_at TEXT NOT NULL,
            UNIQUE(user_id, language, topic, milestone)
        );
        """
    )
    conn.commit()

    # Seed a default admin account if none exists yet
    existing_admin = conn.execute(
        "SELECT id FROM users WHERE username = ?", (DEFAULT_ADMIN_USERNAME,)
    ).fetchone()
    if not existing_admin:
        conn.execute(
            """INSERT INTO users (username, password_hash, is_admin, created_at)
               VALUES (?, ?, 1, ?)""",
            (
                DEFAULT_ADMIN_USERNAME,
                generate_password_hash(DEFAULT_ADMIN_PASSWORD),
                datetime.now().isoformat(),
            ),
        )
        conn.commit()
    conn.close()


# ----------------------------------------------------------------------
# Auth helpers
# ----------------------------------------------------------------------
def current_user():
    if "user_id" not in session:
        return None
    if "_user_cache" not in g:
        g._user_cache = get_db().execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
    return g._user_cache


@app.context_processor
def inject_user():
    return {"current_user": current_user()}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if user is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        if not user["is_admin"]:
            flash("Admin access only.", "error")
            return redirect(url_for("index"))
        return view(*args, **kwargs)
    return wrapped


# ----------------------------------------------------------------------
# Streak logic (all scoped to a user_id)
# ----------------------------------------------------------------------
def get_streak_row(db, user_id, language, topic):
    return db.execute(
        "SELECT * FROM streaks WHERE user_id = ? AND language = ? AND topic = ?",
        (user_id, language, topic),
    ).fetchone()


def update_streak(user_id, language, topic):
    db = get_db()
    today = date.today()
    row = get_streak_row(db, user_id, language, topic)

    if row is None:
        db.execute(
            """INSERT INTO streaks (user_id, language, topic, current_streak,
               longest_streak, total_days, last_practice_date)
               VALUES (?, ?, ?, 1, 1, 1, ?)""",
            (user_id, language, topic, today.isoformat()),
        )
        db.commit()
        row = get_streak_row(db, user_id, language, topic)
        already_done_today = False
    else:
        last_date = datetime.strptime(row["last_practice_date"], "%Y-%m-%d").date()

        if last_date == today:
            already_done_today = True
        else:
            already_done_today = False
            if last_date == today - timedelta(days=1):
                new_streak = row["current_streak"] + 1
            else:
                new_streak = 1

            new_longest = max(new_streak, row["longest_streak"])
            db.execute(
                """UPDATE streaks SET current_streak = ?, longest_streak = ?,
                   total_days = total_days + 1, last_practice_date = ?
                   WHERE id = ?""",
                (new_streak, new_longest, today.isoformat(), row["id"]),
            )
            db.commit()
            row = get_streak_row(db, user_id, language, topic)

    newly_earned = []
    if not already_done_today:
        for milestone, name, emoji in BADGE_MILESTONES:
            if row["current_streak"] >= milestone:
                existing = db.execute(
                    """SELECT 1 FROM badges WHERE user_id = ? AND language = ?
                       AND topic = ? AND milestone = ?""",
                    (user_id, language, topic, milestone),
                ).fetchone()
                if not existing:
                    db.execute(
                        """INSERT INTO badges (user_id, language, topic, badge_name,
                           milestone, earned_at) VALUES (?, ?, ?, ?, ?, ?)""",
                        (user_id, language, topic, name, milestone, datetime.now().isoformat()),
                    )
                    db.commit()
                    newly_earned.append((name, emoji, milestone))

    return row, newly_earned, already_done_today


def check_and_break_stale_streaks(user_id):
    db = get_db()
    today = date.today()
    rows = db.execute(
        "SELECT * FROM streaks WHERE user_id = ?", (user_id,)
    ).fetchall()
    for row in rows:
        if row["current_streak"] == 0 or not row["last_practice_date"]:
            continue
        last_date = datetime.strptime(row["last_practice_date"], "%Y-%m-%d").date()
        if (today - last_date).days > 1:
            db.execute(
                "UPDATE streaks SET current_streak = 0 WHERE id = ?", (row["id"],)
            )
    db.commit()


def get_activity_heatmap(user_id, weeks=13):
    """Builds a GitHub-style contribution grid: `weeks` columns of 7 days
    each, ending on the current week, showing how many practice sessions
    were logged on each day."""
    db = get_db()
    rows = db.execute(
        """SELECT date(logged_at) AS d, COUNT(*) AS c FROM practice_logs
           WHERE user_id = ? GROUP BY d""",
        (user_id,),
    ).fetchall()
    counts = {r["d"]: r["c"] for r in rows}

    today = date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)

    grid = []
    day = start
    for _ in range(weeks):
        week_col = []
        for _ in range(7):
            iso = day.isoformat()
            c = counts.get(iso, 0)
            if c == 0:
                level = 0
            elif c == 1:
                level = 1
            elif c == 2:
                level = 2
            elif c <= 4:
                level = 3
            else:
                level = 4
            week_col.append({"date": iso, "count": c, "level": level,
                              "is_future": day > today})
            day += timedelta(days=1)
        grid.append(week_col)

    active_days = sum(1 for v in counts.values() if v > 0)
    return grid, active_days


def all_badges_for(db, user_id, language, topic):
    return db.execute(
        """SELECT * FROM badges WHERE user_id = ? AND language = ? AND topic = ?
           ORDER BY milestone ASC""",
        (user_id, language, topic),
    ).fetchall()


# ----------------------------------------------------------------------
# Auth routes
# ----------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not password:
            flash("Username and password are required.", "error")
            return redirect(url_for("register"))
        if len(password) < 4:
            flash("Password must be at least 4 characters.", "error")
            return redirect(url_for("register"))
        if password != confirm:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        db = get_db()
        existing = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            flash("That username is already registered. Please log in instead.", "error")
            return redirect(url_for("login"))

        db.execute(
            """INSERT INTO users (username, password_hash, is_admin, created_at)
               VALUES (?, ?, 0, ?)""",
            (username, generate_password_hash(password), datetime.now().isoformat()),
        )
        db.commit()
        new_user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        session["user_id"] = new_user["id"]
        flash(f"Welcome to CoderSpace, {username}! Account created.", "success")
        return redirect(url_for("index"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user is None:
            flash("No account found with that username. Please register below.", "error")
            return redirect(url_for("register"))

        if not check_password_hash(user["password_hash"], password):
            flash("Incorrect password. Try again.", "error")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        flash(f"Welcome back, {username}! 👋", "success")
        return redirect(url_for("admin_panel") if user["is_admin"] else url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out. See you tomorrow for your streak!", "info")
    return redirect(url_for("login"))


# ----------------------------------------------------------------------
# Main app routes (require login)
# ----------------------------------------------------------------------
@app.route("/")
@login_required
def index():
    user = current_user()
    check_and_break_stale_streaks(user["id"])
    db = get_db()
    streaks = db.execute(
        "SELECT * FROM streaks WHERE user_id = ? ORDER BY current_streak DESC, longest_streak DESC",
        (user["id"],),
    ).fetchall()
    total_badges = db.execute(
        "SELECT COUNT(*) AS c FROM badges WHERE user_id = ?", (user["id"],)
    ).fetchone()["c"]
    heatmap, active_days = get_activity_heatmap(user["id"])
    best_current = max((s["current_streak"] for s in streaks), default=0)
    return render_template(
        "index.html",
        language_topics=LANGUAGE_TOPICS,
        heatmap=heatmap,
        active_days=active_days,
        best_current=best_current,
        streaks=streaks,
        total_badges=total_badges,
        today=date.today().isoformat(),
    )


@app.route("/start", methods=["POST"])
@login_required
def start_practice():
    language = request.form.get("language", "").strip()
    topic = request.form.get("topic", "").strip()
    custom_topic = request.form.get("custom_topic", "").strip()

    if custom_topic:
        topic = custom_topic

    if not language or not topic:
        flash("Please select both a language and a topic to continue.", "error")
        return redirect(url_for("index"))

    return redirect(url_for("practice", language=language, topic=topic))


@app.route("/practice")
@login_required
def practice():
    language = request.args.get("language", "")
    topic = request.args.get("topic", "")
    if not language or not topic:
        return redirect(url_for("index"))

    user = current_user()
    db = get_db()
    row = get_streak_row(db, user["id"], language, topic)
    badges = all_badges_for(db, user["id"], language, topic) if row else []

    return render_template(
        "practice.html",
        language=language,
        topic=topic,
        streak=row,
        badges=badges,
        milestones=BADGE_MILESTONES,
    )


@app.route("/submit", methods=["POST"])
@login_required
def submit_practice():
    user = current_user()
    language = request.form.get("language", "").strip()
    topic = request.form.get("topic", "").strip()
    content = request.form.get("content", "")

    if not language or not topic:
        flash("Missing language/topic.", "error")
        return redirect(url_for("index"))

    db = get_db()
    db.execute(
        """INSERT INTO practice_logs (user_id, language, topic, content, logged_at)
           VALUES (?, ?, ?, ?, ?)""",
        (user["id"], language, topic, content, datetime.now().isoformat()),
    )
    db.commit()

    row, newly_earned, already_done_today = update_streak(user["id"], language, topic)

    if already_done_today:
        flash(
            f"Logged! You already practiced {language}/{topic} today — "
            f"streak holds at {row['current_streak']} 🔒",
            "info",
        )
    else:
        flash(
            f"Nice work! {language}/{topic} streak is now {row['current_streak']} day(s) 🔥",
            "success",
        )
        for name, emoji, milestone in newly_earned:
            flash(f"BADGE UNLOCKED: {emoji} {name} — {milestone}-day streak!", "badge")

    return redirect(url_for("practice", language=language, topic=topic))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    check_and_break_stale_streaks(user["id"])
    db = get_db()
    streaks = db.execute(
        "SELECT * FROM streaks WHERE user_id = ? ORDER BY current_streak DESC, longest_streak DESC",
        (user["id"],),
    ).fetchall()
    badges = db.execute(
        "SELECT * FROM badges WHERE user_id = ? ORDER BY earned_at DESC", (user["id"],)
    ).fetchall()
    logs = db.execute(
        "SELECT * FROM practice_logs WHERE user_id = ? ORDER BY logged_at DESC LIMIT 20",
        (user["id"],),
    ).fetchall()
    heatmap, active_days = get_activity_heatmap(user["id"])
    return render_template(
        "dashboard.html", streaks=streaks, badges=badges, logs=logs,
        heatmap=heatmap, active_days=active_days,
    )


@app.route("/reset/<int:streak_id>", methods=["POST"])
@login_required
def reset_streak(streak_id):
    """Reset a single streak belonging to the current user (for testing/demo)."""
    user = current_user()
    db = get_db()
    db.execute(
        "UPDATE streaks SET current_streak = 0, last_practice_date = NULL WHERE id = ? AND user_id = ?",
        (streak_id, user["id"]),
    )
    db.commit()
    flash("Streak reset.", "info")
    return redirect(url_for("dashboard"))


# ----------------------------------------------------------------------
# Admin routes
# ----------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_panel():
    db = get_db()
    users = db.execute(
        "SELECT * FROM users WHERE is_admin = 0 ORDER BY username ASC"
    ).fetchall()

    user_data = []
    for u in users:
        streaks = db.execute(
            "SELECT * FROM streaks WHERE user_id = ? ORDER BY current_streak DESC",
            (u["id"],),
        ).fetchall()
        badge_count = db.execute(
            "SELECT COUNT(*) AS c FROM badges WHERE user_id = ?", (u["id"],)
        ).fetchone()["c"]
        active_topics = [f"{s['language']}/{s['topic']}" for s in streaks]
        best_streak = max((s["current_streak"] for s in streaks), default=0)
        user_data.append(
            {
                "user": u,
                "streaks": streaks,
                "badge_count": badge_count,
                "active_topics": active_topics,
                "best_streak": best_streak,
            }
        )

    total_users = len(users)
    total_badges_all = db.execute("SELECT COUNT(*) AS c FROM badges").fetchone()["c"]
    total_topics_all = db.execute("SELECT COUNT(*) AS c FROM streaks").fetchone()["c"]

    return render_template(
        "admin.html",
        user_data=user_data,
        total_users=total_users,
        total_badges_all=total_badges_all,
        total_topics_all=total_topics_all,
    )


@app.route("/admin/user/<int:user_id>")
@admin_required
def admin_user_detail(user_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target is None:
        flash("User not found.", "error")
        return redirect(url_for("admin_panel"))

    streaks = db.execute(
        "SELECT * FROM streaks WHERE user_id = ? ORDER BY current_streak DESC",
        (user_id,),
    ).fetchall()
    badges = db.execute(
        "SELECT * FROM badges WHERE user_id = ? ORDER BY earned_at DESC", (user_id,)
    ).fetchall()
    logs = db.execute(
        "SELECT * FROM practice_logs WHERE user_id = ? ORDER BY logged_at DESC LIMIT 30",
        (user_id,),
    ).fetchall()

    return render_template(
        "admin_user.html", target=target, streaks=streaks, badges=badges, logs=logs
    )


@app.route("/admin/delete_user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if target and not target["is_admin"]:
        db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        db.commit()
        flash(f"User '{target['username']}' removed.", "info")
    else:
        flash("Cannot delete this account.", "error")
    return redirect(url_for("admin_panel"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
