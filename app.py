from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
import os
from datetime import date

# ---------------- DATABASE PATH ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

# ---------------- INIT DATABASE ----------------
conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    name TEXT,
    done INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0,
    last_done TEXT
)
""")
columns = [col[1] for col in cur.execute("PRAGMA table_info(habits)")]
if "streak" not in columns:
    cur.execute("ALTER TABLE habits ADD COLUMN streak INTEGER DEFAULT 0")

if "last_done" not in columns:
    cur.execute("ALTER TABLE habits ADD COLUMN last_done TEXT")
conn.commit()
conn.close()

print("Database ready!")

# ---------------- FLASK ----------------
app = Flask(__name__)
app.secret_key = "secret123"

# ---------------- DB CONNECTION ----------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- STREAK FUNCTION ----------------
def update_streak(habit):
    today = date.today()
    today_str = str(today)

    if habit["last_done"] == today_str:
        return habit["streak"], today_str

    if habit["last_done"] is None:
        return 1, today_str

    last_date = date.fromisoformat(habit["last_done"])
    diff = (today - last_date).days

    if diff == 1:
        return habit["streak"] + 1, today_str
    else:
        return 1, today_str
    
def reset_streak(habit):
    conn = get_db()
    today = str(date.today())
    habits = conn.execute("SELECT * FROM habits WHERE user_id=?", (session["user_id"],)).fetchall()
    for h in habits:
        if h["last_done"]  != today:
            conn.execute("UPDATE habits SET streak=0 WHERE id=?", (h["id"],))
    conn.commit()

# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect(url_for("login"))

# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, password)
            )
            conn.commit()
            
            user_id = cursor.lastrowid
            default_habits = ["Sleep 7-8 hours", "Eat Healthy Food"]
            for habit in default_habits:
                conn.execute(
                    "INSERT INTO habits (user_id, name) VALUES (?, ?)",
                    (user_id, habit)
                )
            conn.commit()
        except:
            return "❌ User already exists"

        return redirect(url_for("login"))

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username, password)
        ).fetchone()

        if user:
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard"))

        return "❌ Invalid credentials"

    return render_template("login.html")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    habits = conn.execute(
        "SELECT * FROM habits WHERE user_id=?",
        (session["user_id"],)
    ).fetchall()

    return render_template("dashboard.html", habits=habits)
#----------------- SMART SUGGESTIONS-----------------
@app.route("/suggest")
def suggest():
    if "user_id" not in session:
        return redirect(url_for("login"))
    
    suggestions = [
        "Drink 8 glasses of water",
        "Take a 30-minute walk",
        "Read for 20 minutes",
        "Meditate for 10 minutes",
        "Write in a journal"
    ]
    return render_template("suggest.html", suggestions=suggestions)


# ---------------- ADD HABIT ----------------
@app.route("/add", methods=["POST"])
def add():
    if "user_id" not in session:
        return redirect(url_for("login"))

    habit = request.form["habit"]

    conn = get_db()
    conn.execute(
        "INSERT INTO habits (user_id, name) VALUES (?, ?)",
        (session["user_id"], habit)
    )
    conn.commit()

    return redirect(url_for("dashboard"))
# ---------------- STATS ----------------
@app.route("/stats")
def stats():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    habits = conn.execute(
        "SELECT * FROM habits WHERE user_id=?",
        (session["user_id"],)
    ).fetchall()

    total = len(habits)
    done = len([h for h in habits if h["done"] == 1])

    return render_template("stats.html", total=total, done=done)

# ---------------- MARK DONE ----------------
@app.route("/done/<int:id>")
def done(id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    # ✅ Get habit safely
    habit = conn.execute(
        "SELECT * FROM habits WHERE id=? AND user_id=?",
        (id, session["user_id"])
    ).fetchone()

    # 🚨 If habit not found
    if habit is None:
        return "❌ Habit not found (check ID)"
    today = str(date.today())

    # 🔥 SAFE STREAK LOGIC
    try:
        if habit["last_done"] == today:
            new_streak = habit["streak"]

        elif habit["last_done"] is None:
            new_streak = 1

        else:
            last_date = date.fromisoformat(habit["last_done"])
            diff = (date.today() - last_date).days

            if diff == 1:
                new_streak = habit["streak"] + 1
            else:
                new_streak = 1

    except Exception as e:
        print("ERROR:", e)
        new_streak = 1   # fallback (prevents crash)

    # ✅ Update DB
    conn.execute("""
        UPDATE habits 
        SET done=1, streak=?, last_done=? 
        WHERE id=? AND user_id=?
    """, (new_streak, today, id, session["user_id"]))

    conn.commit()

    return redirect(url_for("dashboard"))

# ---------------- DELETE HABIT ----------------
@app.route("/delete/<int:id>")
def delete(id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    conn.execute("DELETE FROM habits WHERE id=?", (id,))
    conn.commit()

    return redirect(url_for("dashboard"))

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)