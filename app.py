from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from pathlib import Path
from functools import wraps

from flask import jsonify
from notifications import (
    init_notifications_table, list_notifications, mark_all_notifications_read,
    mark_notification_read, notify_appointment_booked,
    notify_appointment_status_changed, notify_appointment_booked_to_providers,
    notify_appointment_proposed, notify_appointment_cancelled_with_suggestions,
    suggest_free_dates,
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

from contextlib import contextmanager


@contextmanager
def connect_db():
    """Yield a row-aware SQLite connection and always close it afterwards."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()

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
            CREATE TABLE IF NOT EXISTS user_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                phone TEXT DEFAULT '',
                date_of_birth TEXT DEFAULT '',
                address TEXT DEFAULT '',
                due_date TEXT DEFAULT '',
                blood_type TEXT DEFAULT '',
                emergency_contact TEXT DEFAULT '',
                emergency_phone TEXT DEFAULT '',
                avatar_initial TEXT DEFAULT '',
                facility TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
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
        columns = [row[1] for row in conn.execute("PRAGMA table_info(appointments)").fetchall()]
        if "user_id" not in columns:
            conn.execute("ALTER TABLE appointments ADD COLUMN user_id INTEGER")
        # Add facility column to user_profiles if missing
        profiles_cols = [row[1] for row in conn.execute("PRAGMA table_info(user_profiles)").fetchall()]
        if "facility" not in profiles_cols:
            conn.execute("ALTER TABLE user_profiles ADD COLUMN facility TEXT DEFAULT ''")

        init_notifications_table(conn)

        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            demo_users = [
                ("demo_patient", "patient@example.test", generate_password_hash("password123"), "patient", "Amina Demo", "0700 000 001", "1992-03-14", "Meru Town, Kenya", "2026-08-15", "O+", "John Demo", "0700 000 002"),
                ("demo_provider", "provider@example.test", generate_password_hash("password123"), "provider", "Dr. Care Team Demo", "0700 000 010", "1985-06-20", "Meru Demo Maternal Clinic, Meru Town", "", "A-", "Clinic Reception", "0700 000 011"),
            ]
            for u in demo_users:
                conn.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (u[0], u[1], u[2], u[3], datetime.now().isoformat(timespec="minutes")))
                new_user = conn.execute("SELECT id FROM users WHERE username=?", (u[0],)).fetchone()
                conn.execute("""INSERT INTO user_profiles
                    (user_id, full_name, phone, date_of_birth, address, due_date, blood_type, emergency_contact, emergency_phone, avatar_initial, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (new_user[0], u[4], u[5], u[6], u[7], u[8], u[9], u[10], u[11], u[4][0].upper(), datetime.now().isoformat(timespec="minutes")))
        demo_patient = conn.execute("SELECT id FROM users WHERE role='patient' ORDER BY id LIMIT 1").fetchone()
        if demo_patient:
            conn.execute("UPDATE appointments SET user_id=? WHERE user_id IS NULL", (demo_patient[0],))

        # Backfill profiles for users created before this migration
        demo_profile_names = {
            "demo_patient": "Amina Demo",
            "demo_provider": "Dr. Care Team Demo",
        }
        users_without_profile = conn.execute("""
            SELECT u.id, u.username FROM users u
            LEFT JOIN user_profiles p ON p.user_id = u.id
            WHERE p.id IS NULL
        """).fetchall()
        for row in users_without_profile:
            full = demo_profile_names.get(row["username"], row["username"])
            conn.execute("""INSERT INTO user_profiles
                (user_id, full_name, phone, date_of_birth, address, due_date, blood_type, emergency_contact, emergency_phone, avatar_initial, created_at)
                VALUES (?, ?, '', '', '', '', '', '', '', ?, ?)""",
                (row["id"], full, full[0].upper(), datetime.now().isoformat(timespec="minutes")))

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
        appt_cols = [row[1] for row in conn.execute("PRAGMA table_info(appointments)").fetchall()]
        if "proposed_date" not in appt_cols:
            conn.execute("ALTER TABLE appointments ADD COLUMN proposed_date TEXT")
        if "proposal_status" not in appt_cols:
            conn.execute("ALTER TABLE appointments ADD COLUMN proposal_status TEXT NOT NULL DEFAULT 'pending'")
        if "appointment_time" not in appt_cols:
            conn.execute("ALTER TABLE appointments ADD COLUMN appointment_time TEXT DEFAULT ''")

        # Ensure each facility has its own provider login
        facility_providers = [
            ("meru_provider", "meru_provider@example.test", "Meru Provider", FACILITIES[0]["name"], "0700 000 101"),
            ("greenvalley_provider", "greenvalley_provider@example.test", "Green Valley Provider", FACILITIES[1]["name"], "0700 000 102"),
            ("sunrise_provider", "sunrise_provider@example.test", "Sunrise Provider", FACILITIES[2]["name"], "0700 000 103"),
        ]
        for username, email, full_name, facility_name, phone in facility_providers:
            conn.execute("""INSERT OR IGNORE INTO users (username, email, password_hash, role, created_at)
                VALUES (?, ?, ?, 'provider', ?)""",
                (username, email, generate_password_hash("password123"), datetime.now().isoformat(timespec="minutes")))
            new_user = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
            if new_user:
                conn.execute("""INSERT OR IGNORE INTO user_profiles
                    (user_id, full_name, phone, date_of_birth, address, due_date, blood_type, emergency_contact, emergency_phone, avatar_initial, facility, created_at)
                    VALUES (?, ?, ?, '', '', '', '', '', '', ?, ?, ?)""",
                    (new_user[0], full_name, phone, full_name[0].upper(), facility_name, datetime.now().isoformat(timespec="minutes")))



def authenticated_notification_contact():
    """Return the contact bound to the authenticated account session."""
    contact = session.get("user_contact")
    return str(contact).strip() if contact else None


@app.route("/api/notifications", methods=["GET"])
def api_notifications():
    contact = authenticated_notification_contact()
    if not contact:
        return jsonify({"error": "Authentication is required to view notifications."}), 401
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
    contact = authenticated_notification_contact()
    if not contact:
        return jsonify({"error": "Authentication is required to update notifications."}), 401
    with connect_db() as conn:
        marked = mark_notification_read(conn, notification_id, contact)
        conn.commit()
    if not marked:
        return jsonify({"error": "Notification not found for this user."}), 404
    return jsonify({"success": True, "notification_id": notification_id, "is_read": True})


@app.route("/api/notifications/read-all", methods=["POST"])
def api_mark_all_notifications_read():
    contact = authenticated_notification_contact()
    if not contact:
        return jsonify({"error": "Authentication is required to update notifications."}), 401
    with connect_db() as conn:
        updated_count = mark_all_notifications_read(conn, contact)
        conn.commit()
    return jsonify({"success": True, "updated_count": updated_count})


def notification_recipient_appointment(conn, appointment):
    """Use the authenticated account email rather than a form-supplied contact."""
    record = dict(appointment)
    user_id = record.get("user_id")
    if user_id:
        user = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
        if user:
            record["contact"] = user["email"]
    return record

@app.context_processor
def inject_globals():
    profile = None
    if "user_id" in session:
        with connect_db() as conn:
            profile = conn.execute("SELECT * FROM user_profiles WHERE user_id=?", (session["user_id"],)).fetchone()
    return {"current_role": session.get("role", "patient"), "current_user": session.get("username"), "current_profile": profile}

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
        full_name = request.form.get("full_name", "").strip() or username
        phone = request.form.get("phone", "").strip()
        try:
            with connect_db() as conn:
                conn.execute("INSERT INTO users (username, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (username, email, generate_password_hash(password), role, datetime.now().isoformat(timespec="minutes")))
                new_user = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
                conn.execute("""INSERT INTO user_profiles
                    (user_id, full_name, phone, date_of_birth, address, due_date, blood_type, emergency_contact, emergency_phone, avatar_initial, created_at)
                    VALUES (?, ?, ?, '', '', '', '', '', '', ?, ?)""",
                    (new_user[0], full_name, phone, full_name[0].upper() if full_name else username[0].upper(), datetime.now().isoformat(timespec="minutes")))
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
            session["user_contact"] = user["email"]
            flash(f"Welcome back, {user['username']}!", "success")
            if user["role"] == "provider":
                with connect_db() as conn:
                    profile = conn.execute("SELECT facility FROM user_profiles WHERE user_id=?", (user["id"],)).fetchone()
                facility = profile["facility"] if profile else ""
                if facility:
                    return redirect(url_for("provider_facility_dashboard", facility_name=facility))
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
    with connect_db() as conn:
        profile = conn.execute("SELECT * FROM user_profiles WHERE user_id=?", (session["user_id"],)).fetchone()
        appointments = conn.execute(
            "SELECT * FROM appointments WHERE user_id=? ORDER BY appointment_date ASC, id DESC",
            (session["user_id"],)
        ).fetchall()
    suggestions = {}
    for appt in appointments:
        if appt["proposal_status"] == "rejected" and appt["proposed_date"]:
            with connect_db() as conn2:
                suggestions[appt["id"]] = suggest_free_dates(conn2, appt["facility"], appt["proposed_date"])
    return render_template("patient_dashboard.html", appointments=appointments[:5], profile=profile, suggestions=suggestions)

def get_provider_dashboard_data(facility=None, status_filter="", date_from="", date_to=""):
    """Fetch appointments and stats for provider dashboard, optionally filtered."""
    query = "SELECT * FROM appointments WHERE 1=1"
    params = []
    if status_filter:
        query += " AND status=?"
        params.append(status_filter)
    if facility:
        query += " AND facility=?"
        params.append(facility)
    if date_from:
        query += " AND appointment_date>=?"
        params.append(date_from)
    if date_to:
        query += " AND appointment_date<=?"
        params.append(date_to)
    query += " ORDER BY appointment_date ASC, id DESC"

    with connect_db() as conn:
        appointments = conn.execute(query, params).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Pending'").fetchone()[0]
        confirmed = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Confirmed'").fetchone()[0]
        cancelled = conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Cancelled'").fetchone()[0]
    return {
        "appointments": appointments,
        "total": total,
        "pending": pending,
        "confirmed": confirmed,
        "cancelled": cancelled,
    }

@app.route("/provider")
@login_required
def provider_dashboard():
    if session.get("role") != "provider":
        flash("Provider access only.", "error")
        return redirect(url_for("patient_dashboard"))
    status_filter = request.args.get("status", "").strip()
    facility_filter = request.args.get("facility", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    with connect_db() as conn:
        profile = conn.execute("SELECT * FROM user_profiles WHERE user_id=?", (session["user_id"],)).fetchone()

    if not facility_filter and profile and profile["facility"]:
        facility_filter = profile["facility"]
    data = get_provider_dashboard_data(
        facility=facility_filter or None,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
    )
    active_facility = next((f for f in FACILITIES if f["name"] == facility_filter), None) if facility_filter else None
    return render_template("provider_dashboard.html",
                           appointments=data["appointments"], total=data["total"], pending=data["pending"],
                           confirmed=data["confirmed"], cancelled=data["cancelled"], profile=profile,
                           status_filter=status_filter, facility_filter=facility_filter, date_from=date_from, date_to=date_to,
                           facilities=FACILITIES, active_facility=active_facility)

@app.route("/provider/facility/<path:facility_name>")
@login_required
def provider_facility_dashboard(facility_name):
    if session.get("role") != "provider":
        flash("Provider access only.", "error")
        return redirect(url_for("patient_dashboard"))
    with connect_db() as conn:
        profile = conn.execute("SELECT facility FROM user_profiles WHERE user_id=?", (session["user_id"],)).fetchone()
    if not profile or profile["facility"] != facility_name:
        flash("You can only view your own facility's dashboard.", "error")
        return redirect(url_for("provider_dashboard"))
    facility = next((f for f in FACILITIES if f["name"] == facility_name), None)
    if facility is None:
        flash("Unknown facility.", "error")
        return redirect(url_for("provider_dashboard"))

    status_filter = request.args.get("status", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    with connect_db() as conn:
        profile = conn.execute("SELECT * FROM user_profiles WHERE user_id=?", (session["user_id"],)).fetchone()

    data = get_provider_dashboard_data(
        facility=facility_name,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
    )
    return render_template("provider_dashboard.html",
                           appointments=data["appointments"], total=data["total"], pending=data["pending"],
                           confirmed=data["confirmed"], cancelled=data["cancelled"], profile=profile,
                           status_filter=status_filter, facility_filter=facility_name, date_from=date_from, date_to=date_to,
                           facilities=FACILITIES, active_facility=facility)

@app.route("/appointments", methods=["GET", "POST"])
@login_required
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
                (user_id, patient_name, contact, facility, visit_type, appointment_date, notes, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)""",
                (session["user_id"], patient_name, contact, facility, visit_type, appointment_date, notes, datetime.now().isoformat(timespec="minutes")))
            appointment = conn.execute("SELECT * FROM appointments WHERE id = ?", (cursor.lastrowid,)).fetchone()
            notify_appointment_booked(conn, notification_recipient_appointment(conn, appointment))
            notify_appointment_booked_to_providers(conn, notification_recipient_appointment(conn, appointment))
            conn.commit()
        flash("Your demo appointment request has been submitted.", "success")
        return redirect(url_for("patient_dashboard"))

    return render_template("appointments.html", facilities=FACILITIES)

@app.route("/provider/appointment/<int:appointment_id>/status", methods=["POST"])
@login_required
def update_status(appointment_id):
    if session.get("role") != "provider":
        flash("Provider access only.", "error")
        return redirect(url_for("home"))
    status = request.form.get("status")
    if status not in ("Pending", "Confirmed", "Reschedule requested", "Completed", "Cancelled"):
        flash("That status is not valid.", "error")
    else:
        with connect_db() as conn:
            appointment = conn.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
            if appointment is None:
                flash("Appointment not found.", "error")
                return redirect(url_for("provider_dashboard"))
            old_status = appointment["status"]
            if old_status != status:
                conn.execute("UPDATE appointments SET status=? WHERE id=?", (status, appointment_id))
                updated = conn.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
                notify_appointment_status_changed(
                    conn, notification_recipient_appointment(conn, updated), old_status, status
                )
                conn.commit()
        flash("Appointment status updated.", "success")
    return redirect(url_for("provider_dashboard"))

@app.route("/appointment/<int:appointment_id>/cancel", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):
    if session.get("role") != "patient":
        flash("Patient access only.", "error")
        return redirect(url_for("home"))
    with connect_db() as conn:
        appointment = conn.execute("SELECT * FROM appointments WHERE id=? AND user_id=?", (appointment_id, session["user_id"])).fetchone()
        if not appointment:
            flash("Appointment not found or access denied.", "error")
            return redirect(url_for("patient_dashboard"))
        conn.execute("UPDATE appointments SET status='Cancelled' WHERE id=?", (appointment_id,))
        conn.commit()
    flash("Your appointment has been cancelled.", "info")
    return redirect(url_for("patient_dashboard"))

@app.route("/appointment/<int:appointment_id>/reschedule", methods=["POST"])
@login_required
def reschedule_appointment(appointment_id):
    if session.get("role") != "patient":
        flash("Patient access only.", "error")
        return redirect(url_for("home"))
    with connect_db() as conn:
        appointment = conn.execute("SELECT * FROM appointments WHERE id=? AND user_id=?", (appointment_id, session["user_id"])).fetchone()
        if not appointment:
            flash("Appointment not found or access denied.", "error")
            return redirect(url_for("patient_dashboard"))
        conn.execute("UPDATE appointments SET status='Reschedule requested' WHERE id=?", (appointment_id,))
        conn.commit()
    flash("Reschedule requested. Provider will review and update the appointment date.", "info")
    return redirect(url_for("patient_dashboard"))

def parse_time(value):
    """Validate and return a time string in HH:MM or HH:MM:SS format, or None if invalid."""
    value = value.strip()
    if not value:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            datetime.strptime(value, fmt)
            return value
        except ValueError:
            continue
    return None

@app.route("/provider/appointment/<int:appointment_id>/propose", methods=["POST"])
@login_required
def propose_appointment(appointment_id):
    """Provider proposes a new appointment date and time."""
    if session.get("role") != "provider":
        flash("Provider access only.", "error")
        return redirect(url_for("home"))
    data = request.form.get("date", "").strip()
    if not data:
        flash("Please choose a proposed date.", "error")
        return redirect(url_for("provider_dashboard"))
    try:
        chosen = datetime.strptime(data, "%Y-%m-%d").date()
        if chosen <= datetime.now().date():
            flash("The proposed date must be in the future.", "error")
            return redirect(url_for("provider_dashboard"))
    except ValueError:
        flash("Please enter a valid date.", "error")
        return redirect(url_for("provider_dashboard"))
    time = parse_time(request.form.get("time", ""))
    if time is None and request.form.get("time", "").strip():
        flash("Please enter a valid time (HH:MM or HH:MM:SS).", "error")
        return redirect(url_for("provider_dashboard"))

    with connect_db() as conn:
        appointment = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        if appointment is None:
            flash("Appointment not found.", "error")
            return redirect(url_for("provider_dashboard"))
        if appointment["status"] not in ("Pending", "Reschedule requested", "Confirmed"):
            flash("This appointment can no longer be proposed.", "error")
            return redirect(url_for("provider_dashboard"))
        conn.execute("UPDATE appointments SET proposed_date=?, appointment_time=?, proposal_status='pending' WHERE id=?", (data, time or "", appointment_id))
        conn.commit()
        updated = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        notify_appointment_proposed(conn, notification_recipient_appointment(conn, updated))
        conn.commit()
    flash(f"Proposed {data}" + (f" at {time}" if time else "") + " for this appointment.", "success")
    return redirect(url_for("provider_dashboard"))

@app.route("/appointment/<int:appointment_id>/accept", methods=["POST"])
@login_required
def accept_appointment(appointment_id):
    """Patient accepts the provider's proposed date."""
    if session.get("role") != "patient":
        flash("Patient access only.", "error")
        return redirect(url_for("home"))
    with connect_db() as conn:
        appointment = conn.execute("SELECT * FROM appointments WHERE id=? AND user_id=?", (appointment_id, session["user_id"])).fetchone()
        if not appointment:
            flash("Appointment not found or access denied.", "error")
            return redirect(url_for("patient_dashboard"))
        if appointment["proposed_date"] is None or appointment["proposal_status"] != "pending":
            flash("There is no pending proposal to accept.", "error")
            return redirect(url_for("patient_dashboard"))
        new_date = appointment["proposed_date"]
        conn.execute("UPDATE appointments SET status='Confirmed', appointment_date=?, proposal_status='accepted' WHERE id=?", (new_date, appointment_id))
        updated = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        notify_appointment_status_changed(conn, notification_recipient_appointment(conn, updated), appointment["status"], "Confirmed")
        conn.commit()
    flash(f"Your appointment is confirmed for {new_date}.", "success")
    return redirect(url_for("patient_dashboard"))

@app.route("/appointment/<int:appointment_id>/reject", methods=["POST"])
@login_required
def reject_appointment(appointment_id):
    """Patient rejects the provider's proposed date; suggest free dates."""
    if session.get("role") != "patient":
        flash("Patient access only.", "error")
        return redirect(url_for("home"))
    with connect_db() as conn:
        appointment = conn.execute("SELECT * FROM appointments WHERE id=? AND user_id=?", (appointment_id, session["user_id"])).fetchone()
        if not appointment:
            flash("Appointment not found or access denied.", "error")
            return redirect(url_for("patient_dashboard"))
        if appointment["proposed_date"] is None or appointment["proposal_status"] != "pending":
            flash("There is no pending proposal to reject.", "error")
            return redirect(url_for("patient_dashboard"))
        conn.execute("UPDATE appointments SET status='Cancelled', proposal_status='rejected' WHERE id=?", (appointment_id,))
        conn.commit()
        suggestions = suggest_free_dates(conn, appointment["facility"], appointment["proposed_date"])
        updated = conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()
        notify_appointment_cancelled_with_suggestions(conn, notification_recipient_appointment(conn, updated), suggestions)
        conn.commit()
    flash("Your appointment was declined and cancelled. Suggestions will appear below.", "info")
    return redirect(url_for("patient_dashboard"))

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
