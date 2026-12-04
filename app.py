from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import appointments as appts
from pathlib import Path
from functools import wraps

app = Flask(__name__)
app.secret_key = "change-this-demo-secret-before-deployment"
DB_PATH = Path(__file__).with_name("mamacare.db")

FACILITIES = [
    {"name": "Meru Demo Maternal Clinic", "location": "Meru Town", "services": "Antenatal care, postnatal care", "phone": "0700 000 001"},
    {"name": "Green Valley Community Health Centre", "location": "Imenti", "services": "Maternal health education, clinic visits", "phone": "0700 000 002"},
    {"name": "Sunrise Family Health Centre", "location": "North Imenti", "services": "Antenatal appointments, newborn care", "phone": "0700 000 003"},
]

ARTICLES = [
    {"category": "Antenatal care", "title": "Preparing for an antenatal visit", "summary": "A practical checklist of questions and information to discuss with your healthcare professional.", "body": "Before a routine antenatal visit, consider writing down questions, noting any changes you want to discuss, and bringing the information your clinic has asked you to bring. Your healthcare professional can explain which checks are appropriate for you and when your next visit should be."},
    {"category": "Birth preparation", "title": "Planning for birth with your care team", "summary": "Topics you may wish to discuss when preparing for birth.", "body": "Ask your care team about where to go when labour begins, who to contact, transport options, what to bring, and how your support person can help. Plans can change, so follow advice from your qualified care team."},
    {"category": "Postnatal care", "title": "Keeping up with postnatal visits", "summary": "Why follow-up appointments and questions matter after birth.", "body": "Postnatal care supports the health and wellbeing of the mother and baby. Ask your healthcare professional which follow-up visits are recommended, what support is available, and who to contact if you have concerns."},
    {"category": "Newborn care", "title": "Questions to ask about newborn care", "summary": "A starter list of topics to discuss with a qualified healthcare professional.", "body": "You may wish to ask about feeding support, routine check-ups, immunization schedules, safe sleep, and where to seek help if your baby seems unwell. Use guidance from your local healthcare team."},
]

def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "error")
                return redirect(url_for("login"))
            if session.get("role") != role:
                flash("You do not have access to that page.", "error")
                return redirect(url_for("home"))
            return f(*args, **kwargs)
        return decorated
    return decorator

def init_db():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'patient',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                patient_name TEXT NOT NULL,
                contact TEXT NOT NULL,
                facility TEXT NOT NULL,
                visit_type TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        appts.ensure_schema(conn)

        columns = [row[1] for row in conn.execute("PRAGMA table_info(appointments)").fetchall()]
        if "user_id" not in columns:
            conn.execute("ALTER TABLE appointments ADD COLUMN user_id INTEGER")

        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            demo_users = [
                ("demo_patient", "patient@example.test", generate_password_hash("password123"), "patient"),
                ("demo_provider", "provider@example.test", generate_password_hash("password123"), "provider"),
            ]
            for u in demo_users:
                conn.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (*u, datetime.now().isoformat(timespec="minutes")))
        demo_patient = conn.execute("SELECT id FROM users WHERE role='patient' ORDER BY id LIMIT 1").fetchone()
        if demo_patient:
            conn.execute("UPDATE appointments SET user_id=? WHERE user_id IS NULL", (demo_patient[0],))
        count = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        if count == 0:
            patient_row = conn.execute("SELECT id FROM users WHERE role='patient' LIMIT 1").fetchone()
            patient_id = patient_row[0] if patient_row else None
            demo = [
                (patient_id, "Amina Demo", "amina@example.test", FACILITIES[0]["name"], "Antenatal visit", "2026-12-08", "Routine appointment request", "Pending"),
                (patient_id, "Grace Sample", "grace@example.test", FACILITIES[1]["name"], "Postnatal visit", "2026-12-10", "Follow-up discussion", "Confirmed"),
                (patient_id, "Lydia Example", "lydia@example.test", FACILITIES[2]["name"], "Antenatal visit", "2026-12-12", "First visit", "Pending"),
            ]
            for row in demo:
                conn.execute("""INSERT INTO appointments
                    (user_id, patient_name, contact, facility, visit_type, appointment_date, notes, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (*row, datetime.now().isoformat(timespec="minutes")))
        conn.commit()

@app.context_processor
def inject_globals():
    return {"current_role": session.get("role", "patient"), "current_user": session.get("username")}

@app.route("/")
def home():
    return render_template("index.html", facilities=FACILITIES)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "patient")
        if role not in ("patient", "provider"):
            role = "patient"
        if not all([username, email, password]):
            flash("All fields are required.", "error")
            return redirect(url_for("register"))
        try:
            with connect_db() as conn:
                conn.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (username, email, generate_password_hash(password), role, datetime.now().isoformat(timespec="minutes")))
                conn.commit()
            flash("Account created successfully. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username or email already exists.", "error")
            return redirect(url_for("register"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        with connect_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("patient_dashboard" if user["role"] == "patient" else "provider_dashboard"))
        flash("Invalid username or password.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/choose-role/<role>")
def choose_role(role):
    if "user_id" not in session:
        return redirect(url_for("login"))
    return redirect(url_for("patient_dashboard" if session.get("role") == "patient" else "provider_dashboard"))


@app.route("/patient")
@login_required
def patient_dashboard():
    if session.get("role") != "patient":
        flash("Patient access only.", "error")
        return redirect(url_for("provider_dashboard"))
    show_all = request.args.get("all") == "1"
    with connect_db() as conn:
        appointments, _ = appts.search(conn, user_id=session["user_id"],
                                       limit=500 if show_all else 5)
    return render_template("patient_dashboard.html", appointments=appointments,
                           show_all=show_all, today=datetime.now().date().isoformat())

@app.route("/provider")
@login_required
def provider_dashboard():
    if session.get("role") != "provider":
        flash("Provider access only.", "error")
        return redirect(url_for("patient_dashboard"))
    # filters via query string: /provider?status=Pending&facility=...&date_from=2026-12-01&q=amina
    with connect_db() as conn:
        appointments, _ = appts.search(conn, **appts.filters_from_request(request.args))
        counts = appts.status_counts(conn)
    return render_template("provider_dashboard.html", appointments=appointments,
                           total=counts["total"], pending=counts["Pending"], confirmed=counts["Confirmed"],
                           filters=appts.filters_from_request(request.args), facilities=FACILITIES,
                           statuses=appts.ALL_STATUSES, transitions=appts.TRANSITIONS)

@app.route("/facilities")
def facilities():
    return render_template("facilities.html", facilities=FACILITIES)

@app.route("/library")
def library():
    return render_template("library.html", articles=ARTICLES)

@app.route("/library/<int:article_id>")
def article(article_id):
    if article_id < 1 or article_id > len(ARTICLES):
        return redirect(url_for("library"))
    return render_template("article.html", article=ARTICLES[article_id - 1])

@app.route("/about")
def about():
    return render_template("about.html")

# Role B: appointment routes (/appointments, status, cancel, reschedule, /api/appointments)
appts.register(app, connect_db, lambda: FACILITIES, login_required=login_required)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)