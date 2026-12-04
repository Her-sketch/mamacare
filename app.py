from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from pathlib import Path

from flask import jsonify
from notifications import (
    init_notifications_table,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
    notify_appointment_booked,
    notify_appointment_status_changed,
)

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
        init_notifications_table(conn)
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


@app.route("/api/notifications", methods=["GET"])
def api_notifications():
    """List a patient's notifications. Authenticated-user scoping can replace contact lookup."""
    contact = request.args.get("contact", "").strip()
    if not contact:
        return jsonify({"error": "The contact query parameter is required."}), 400
    try:
        limit = int(request.args.get("limit", 50))
    except ValueError:
        return jsonify({"error": "limit must be an integer."}), 400
    unread_only = request.args.get("unread_only", "false").lower() in ("1", "true", "yes")
    with connect_db() as conn:
        items = list_notifications(conn, contact, limit=limit, unread_only=unread_only)
        unread_count = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE recipient_contact = ? AND is_read = 0",
            (contact,),
        ).fetchone()[0]
    return jsonify({"notifications": items, "unread_count": unread_count})


@app.route("/api/notifications/<int:notification_id>/read", methods=["POST"])
def api_mark_notification_read(notification_id):
    payload = request.get_json(silent=True) or {}
    contact = (request.form.get("contact") or payload.get("contact") or "").strip()
    if not contact:
        return jsonify({"error": "The recipient contact is required."}), 400
    with connect_db() as conn:
        marked = mark_notification_read(conn, notification_id, contact)
        conn.commit()
    if not marked:
        return jsonify({"error": "Notification not found for this recipient."}), 404
    return jsonify({"success": True, "notification_id": notification_id, "is_read": True})


@app.route("/api/notifications/read-all", methods=["POST"])
def api_mark_all_notifications_read():
    payload = request.get_json(silent=True) or {}
    contact = (request.form.get("contact") or payload.get("contact") or "").strip()
    if not contact:
        return jsonify({"error": "The recipient contact is required."}), 400
    with connect_db() as conn:
        updated_count = mark_all_notifications_read(conn, contact)
        conn.commit()
    return jsonify({"success": True, "updated_count": updated_count})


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
    with connect_db() as conn:
        appointments = conn.execute(
            "SELECT * FROM appointments ORDER BY appointment_date ASC, id DESC"
        ).fetchall()
    return render_template("patient_dashboard.html", appointments=appointments[:5])

@app.route("/provider")
def provider_dashboard():
    with connect_db() as conn:
        appointments = conn.execute(
            "SELECT * FROM appointments ORDER BY appointment_date ASC, id DESC"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Pending'").fetchone()[0]
        confirmed = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Confirmed'").fetchone()[0]
    return render_template("provider_dashboard.html", appointments=appointments, total=total, pending=pending, confirmed=confirmed)

@app.route("/appointments", methods=["GET", "POST"])
def appointments():
    if request.method == "POST":
        patient_name = request.form.get("patient_name", "").strip()
        contact = request.form.get("contact", "").strip()
        facility = request.form.get("facility", "").strip()
        visit_type = request.form.get("visit_type", "").strip()
        appointment_date = request.form.get("appointment_date", "").strip()
        notes = request.form.get("notes", "").strip()

        if not all([patient_name, contact, facility, visit_type, appointment_date]):
            flash("Please complete all required fields.", "error")
            return redirect(url_for("appointments"))

        try:
            chosen_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()
            if chosen_date < datetime.now().date():
                flash("Please choose today or a future date.", "error")
                return redirect(url_for("appointments"))
        except ValueError:
            flash("Please enter a valid appointment date.", "error")
            return redirect(url_for("appointments"))

        allowed_facilities = {f["name"] for f in FACILITIES}
        if facility not in allowed_facilities:
            flash("Please select a facility from the list.", "error")
            return redirect(url_for("appointments"))

        with connect_db() as conn:
            cursor = conn.execute("""INSERT INTO appointments
                (patient_name, contact, facility, visit_type, appointment_date, notes, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)""",
                (patient_name, contact, facility, visit_type, appointment_date, notes, datetime.now().isoformat(timespec="minutes")))
            appointment = conn.execute(
                "SELECT * FROM appointments WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            notify_appointment_booked(conn, appointment)
            conn.commit()
        flash("Your demo appointment request has been submitted.", "success")
        return redirect(url_for("patient_dashboard"))

    return render_template("appointments.html", facilities=FACILITIES)

@app.route("/provider/appointment/<int:appointment_id>/status", methods=["POST"])
def update_status(appointment_id):
    status = request.form.get("status")
    if status not in ("Pending", "Confirmed", "Reschedule requested", "Completed"):
        flash("That status is not valid.", "error")
    else:
        with connect_db() as conn:
            appointment = conn.execute(
                "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
            ).fetchone()
            if appointment is None:
                flash("Appointment not found.", "error")
                return redirect(url_for("provider_dashboard"))
            old_status = appointment["status"]
            if old_status != status:
                conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appointment_id))
                updated_appointment = conn.execute(
                    "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
                ).fetchone()
                notify_appointment_status_changed(conn, updated_appointment, old_status, status)
                conn.commit()
        flash("Appointment status updated.", "success")
    return redirect(url_for("provider_dashboard"))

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

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
