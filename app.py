from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
import appointments as appts
from pathlib import Path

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

def init_db():
    with connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_name TEXT NOT NULL,
                contact TEXT NOT NULL,
                facility TEXT NOT NULL,
                visit_type TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL
            )
        """)
        appts.ensure_schema(conn)
        count = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        if count == 0:
            demo = [
                ("Amina Demo", "amina@example.test", FACILITIES[0]["name"], "Antenatal visit", "2026-12-08", "Routine appointment request", "Pending"),
                ("Grace Sample", "grace@example.test", FACILITIES[1]["name"], "Postnatal visit", "2026-12-10", "Follow-up discussion", "Confirmed"),
                ("Lydia Example", "lydia@example.test", FACILITIES[2]["name"], "Antenatal visit", "2026-12-12", "First visit", "Pending"),
            ]
            for row in demo:
                conn.execute("""INSERT INTO appointments
                    (patient_name, contact, facility, visit_type, appointment_date, notes, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (*row, datetime.now().isoformat(timespec="minutes")))
        conn.commit()

@app.context_processor
def inject_globals():
    return {"current_role": session.get("role", "patient")}

@app.route("/")
def home():
    return render_template("index.html", facilities=FACILITIES)

@app.route("/choose-role/<role>")
def choose_role(role):
    if role not in ("patient", "provider"):
        role = "patient"
    session["role"] = role
    return redirect(url_for("patient_dashboard" if role == "patient" else "provider_dashboard"))


@app.route("/patient")
def patient_dashboard():
    show_all = request.args.get("all") == "1"
    # demo mode (no login yet): shows everyone. Once Role A sets session["user_id"], only that patient's own.
    with connect_db() as conn:
        appointments, _ = appts.search(conn, patient_id=session.get("user_id"),
                                       limit=500 if show_all else 5)
    return render_template("patient_dashboard.html", appointments=appointments,
                           show_all=show_all, today=datetime.now().date().isoformat())

@app.route("/provider")
def provider_dashboard():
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

appts.register(app, connect_db, lambda: FACILITIES)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
