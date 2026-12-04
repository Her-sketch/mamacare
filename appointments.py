"""Role B - Appointments (backend only).

Owns: appointment rules, cancel, reschedule, search/filter, JSON API, audit events.
app.py only calls ensure_schema(), register() and search()/status_counts().
"""
from datetime import datetime, date
from flask import request, redirect, url_for, flash, render_template, session, jsonify

ACTIVE = ("Pending", "Confirmed", "Reschedule requested")
ALL_STATUSES = ACTIVE + ("Completed", "Cancelled", "No-show")
TRANSITIONS = {
    "Pending": {"Confirmed", "Reschedule requested", "Cancelled"},
    "Confirmed": {"Completed", "No-show", "Reschedule requested", "Cancelled"},
    "Reschedule requested": {"Pending", "Confirmed", "Cancelled"},
    "Completed": set(), "Cancelled": set(), "No-show": set(),
}
DAILY_CAPACITY = 20  # max active appointments per facility per day
SORTS = {
    "date_asc": "appointment_date ASC, id DESC",
    "date_desc": "appointment_date DESC, id DESC",
    "newest": "id DESC",
    "status": "status ASC, appointment_date ASC",
}

_listeners = []  # Role C (notifications) subscribes with: appointments.on_event(fn)  where fn(conn, payload)


def on_event(fn):
    """fn(conn, payload) runs inside the same transaction, right after the change.
    payload keys: appointment_id, event ('created'|'status'|'cancelled'|'rescheduled'), detail,
    plus old_status/new_status (and old_date/new_date for reschedules) where relevant."""
    _listeners.append(fn)

# ---------------------------------------------------------------- schema
def ensure_schema(conn):
    """Idempotent. Safe on old databases, so nobody has to delete mamacare.db."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(appointments)")}
    if "user_id" not in cols:
        conn.execute("ALTER TABLE appointments ADD COLUMN user_id INTEGER")
    if "updated_at" not in cols:
        conn.execute("ALTER TABLE appointments ADD COLUMN updated_at TEXT")
    conn.execute("""CREATE TABLE IF NOT EXISTS appointment_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER NOT NULL,
        event TEXT NOT NULL,
        detail TEXT DEFAULT '',
        actor TEXT DEFAULT '',
        created_at TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_appt_date ON appointments(appointment_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_appt_status ON appointments(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_appt_patient ON appointments(user_id)")
    conn.commit()


def _now():
    return datetime.now().isoformat(timespec="minutes")


def log_event(conn, appointment_id, event, detail="", **extra):
    actor = f"{session.get('role', 'anon')}:{session.get('user_id', '-')}"
    conn.execute("INSERT INTO appointment_events (appointment_id, event, detail, actor, created_at) VALUES (?,?,?,?,?)",
                 (appointment_id, event, detail, actor, _now()))
    payload = {"appointment_id": appointment_id, "event": event, "detail": detail, **extra}
    for fn in _listeners:
        try:
            fn(conn, payload)
        except Exception as exc:  # a broken listener must never break booking
            print("appointment listener error:", exc)
# ---------------------------------------------------------------- helpers
def parse_date(value):
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _is_provider():
    return session.get("role") == "provider"


def can_modify(appt):
    """Until Role A's login is merged there is no user_id, so demo mode allows everything."""
    uid = session.get("user_id")
    if uid is None or _is_provider():
        return True
    return appt["user_id"] == uid


def facility_load(conn, facility, day, exclude_id=None):
    sql = "SELECT COUNT(*) FROM appointments WHERE facility=? AND appointment_date=? AND status IN (?,?,?)"
    params = [facility, day, *ACTIVE]
    if exclude_id:
        sql += " AND id<>?"
        params.append(exclude_id)
    return conn.execute(sql, params).fetchone()[0]


def get_appointment(conn, appointment_id):
    return conn.execute("SELECT * FROM appointments WHERE id=?", (appointment_id,)).fetchone()


# ---------------------------------------------------------------- core actions
def create(conn, user_id, name, contact, facility, visit_type, date_str, notes, facility_names):
    name, contact, notes = (name or "").strip(), (contact or "").strip(), (notes or "").strip()
    if not all([name, contact, facility, visit_type, date_str]):
        return False, "Please complete all required fields.", None
    day = parse_date(date_str)
    if not day:
        return False, "Please enter a valid appointment date.", None
    if day < date.today():
        return False, "Please choose today or a future date.", None
    if facility not in facility_names:
        return False, "Please select a facility from the list.", None
    iso = day.isoformat()
    dup = conn.execute("""SELECT id FROM appointments WHERE contact=? AND facility=? AND appointment_date=?
                          AND status IN (?,?,?)""", (contact, facility, iso, *ACTIVE)).fetchone()
    if dup:
        return False, "You already have an active request for this facility and date.", None
    if facility_load(conn, facility, iso) >= DAILY_CAPACITY:
        return False, "That facility is fully booked on this date. Please pick another day.", None
    cur = conn.execute("""INSERT INTO appointments (user_id, patient_name, contact, facility, visit_type,
                          appointment_date, notes, status, created_at, updated_at)
                          VALUES (?,?,?,?,?,?,?,'Pending',?,?)""",
                       (user_id, name, contact, facility, visit_type, iso, notes, _now(), _now()))
    log_event(conn, cur.lastrowid, "created", f"{visit_type} on {iso}")
    conn.commit()
    return True, "Your appointment request has been submitted.", cur.lastrowid


def cancel(conn, appointment_id, reason=""):
    appt = get_appointment(conn, appointment_id)
    if not appt:
        return False, "Appointment not found.", 404
    if not can_modify(appt):
        return False, "You can only cancel your own appointments.", 403
    if appt["status"] not in ACTIVE:
        return False, f"This appointment is already {appt['status'].lower()}, so it cannot be cancelled.", 409
    day = parse_date(appt["appointment_date"])
    if day and day < date.today():
        return False, "Past appointments cannot be cancelled.", 409
    conn.execute("UPDATE appointments SET status='Cancelled', updated_at=? WHERE id=?", (_now(), appointment_id))
    log_event(conn, appointment_id, "cancelled", (reason or "").strip()[:200],
              old_status=appt["status"], new_status="Cancelled")
    conn.commit()
    return True, "Appointment cancelled.", 200


def reschedule(conn, appointment_id, new_date_str):
    appt = get_appointment(conn, appointment_id)
    if not appt:
        return False, "Appointment not found.", 404
    if not can_modify(appt):
        return False, "You can only reschedule your own appointments.", 403
    if appt["status"] not in ACTIVE:
        return False, f"This appointment is already {appt['status'].lower()}, so it cannot be rescheduled.", 409
    day = parse_date(new_date_str)
    if not day:
        return False, "Please enter a valid date.", 400
    if day < date.today():
        return False, "Please choose today or a future date.", 400
    iso = day.isoformat()
    if iso == appt["appointment_date"]:
        return False, "That is already the appointment date.", 400
    if facility_load(conn, appt["facility"], iso, exclude_id=appointment_id) >= DAILY_CAPACITY:
        return False, "That facility is fully booked on this date.", 409
    conn.execute("UPDATE appointments SET appointment_date=?, status='Pending', updated_at=? WHERE id=?",
                 (iso, _now(), appointment_id))
    log_event(conn, appointment_id, "rescheduled", f"{appt['appointment_date']} -> {iso}",
              old_date=appt["appointment_date"], new_date=iso)
    conn.commit()
    return True, "Appointment rescheduled. It is awaiting provider confirmation.", 200


def set_status(conn, appointment_id, new_status):
    appt = get_appointment(conn, appointment_id)
    if not appt:
        return False, "Appointment not found.", 404
    if new_status not in ALL_STATUSES:
        return False, "That status is not valid.", 400
    if new_status == appt["status"]:
        return True, "No change.", 200
    if new_status not in TRANSITIONS[appt["status"]]:
        return False, f"Cannot change from {appt['status']} to {new_status}.", 409
    conn.execute("UPDATE appointments SET status=?, updated_at=? WHERE id=?", (new_status, _now(), appointment_id))
    log_event(conn, appointment_id, "status", f"{appt['status']} -> {new_status}",
              old_status=appt["status"], new_status=new_status)
    conn.commit()
    return True, "Appointment status updated.", 200


# ---------------------------------------------------------------- search / counts
def filters_from_request(args):
    return {
        "status": args.get("status") or None,
        "facility": args.get("facility") or None,
        "date_from": args.get("date_from") or None,
        "date_to": args.get("date_to") or None,
        "q": args.get("q") or None,
        "sort": args.get("sort") or "date_asc",
    }


def search(conn, status=None, facility=None, date_from=None, date_to=None, q=None,
           user_id=None, sort="date_asc", limit=200, offset=0):
    where, params = [], []
    if status in ALL_STATUSES:
        where.append("status=?"); params.append(status)
    if facility:
        where.append("facility=?"); params.append(facility)
    if date_from and parse_date(date_from):
        where.append("appointment_date>=?"); params.append(date_from)
    if date_to and parse_date(date_to):
        where.append("appointment_date<=?"); params.append(date_to)
    if q:
        where.append("(patient_name LIKE ? OR contact LIKE ?)"); params += [f"%{q}%", f"%{q}%"]
    if user_id is not None:
        where.append("user_id=?"); params.append(user_id)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = conn.execute(f"SELECT COUNT(*) FROM appointments{clause}", params).fetchone()[0]
    order = SORTS.get(sort, SORTS["date_asc"])
    rows = conn.execute(f"SELECT * FROM appointments{clause} ORDER BY {order} LIMIT ? OFFSET ?",
                        [*params, max(1, min(int(limit), 500)), max(0, int(offset))]).fetchall()
    return rows, total


def status_counts(conn):
    counts = {s: 0 for s in ALL_STATUSES}
    for row in conn.execute("SELECT status, COUNT(*) c FROM appointments GROUP BY status"):
        counts[row["status"]] = row["c"]
    counts["total"] = sum(counts[s] for s in ALL_STATUSES)
    return counts


# ---------------------------------------------------------------- routes
def register(app, connect_db, get_facilities, login_required=lambda f: f):
    """Keeps the endpoint names the existing templates use: 'appointments' and 'update_status'."""

    def respond(ok, message, status_code, endpoint, **extra):
        if request.is_json or request.args.get("format") == "json":
            return jsonify({"ok": ok, "message": message, **extra}), (200 if ok else status_code)
        flash(message, "success" if ok else "error")
        return redirect(url_for(endpoint))

    def home_endpoint():
        return "provider_dashboard" if _is_provider() else "patient_dashboard"

    def body():
        return request.get_json(silent=True) or request.form

    def appointments():
        facilities = get_facilities()
        if request.method == "POST":
            data = body()
            with connect_db() as conn:
                ok, msg, new_id = create(
                    conn, session.get("user_id"), data.get("patient_name"), data.get("contact"),
                    (data.get("facility") or "").strip(), (data.get("visit_type") or "").strip(),
                    data.get("appointment_date"), data.get("notes"), {f["name"] for f in facilities})
            if ok:
                return respond(True, msg, 201, "patient_dashboard", id=new_id)
            return respond(False, msg, 400, "appointments")
        return render_template("appointments.html", facilities=facilities)

    def update_status(appointment_id):
        if session.get("user_id") is not None and not _is_provider():
            return respond(False, "Only providers can change appointment status.", 403, "patient_dashboard")
        with connect_db() as conn:
            ok, msg, code = set_status(conn, appointment_id, body().get("status"))
        return respond(ok, msg, code, "provider_dashboard")

    def cancel_route(appointment_id):
        with connect_db() as conn:
            ok, msg, code = cancel(conn, appointment_id, body().get("reason", ""))
        return respond(ok, msg, code, home_endpoint())

    def reschedule_route(appointment_id):
        with connect_db() as conn:
            ok, msg, code = reschedule(conn, appointment_id, body().get("appointment_date"))
        return respond(ok, msg, code, home_endpoint())

    def api_list():
        filters = filters_from_request(request.args)
        pid = session.get("user_id") if (session.get("user_id") is not None and not _is_provider()) else None
        with connect_db() as conn:
            rows, total = search(conn, user_id=pid, limit=request.args.get("limit", 50, type=int),
                                 offset=request.args.get("offset", 0, type=int), **filters)
        return jsonify({"total": total, "items": [dict(r) for r in rows]})

    def api_detail(appointment_id):
        with connect_db() as conn:
            appt = get_appointment(conn, appointment_id)
            if not appt:
                return jsonify({"ok": False, "message": "Appointment not found."}), 404
            if not can_modify(appt):
                return jsonify({"ok": False, "message": "Not allowed."}), 403
            events = conn.execute("SELECT event, detail, actor, created_at FROM appointment_events "
                                  "WHERE appointment_id=? ORDER BY id", (appointment_id,)).fetchall()
        return jsonify({"appointment": dict(appt), "events": [dict(e) for e in events]})

    app.add_url_rule("/appointments", "appointments", login_required(appointments), methods=["GET", "POST"])
    app.add_url_rule("/provider/appointment/<int:appointment_id>/status", "update_status", login_required(update_status), methods=["POST"])
    app.add_url_rule("/appointments/<int:appointment_id>/cancel", "cancel_appointment", login_required(cancel_route), methods=["POST"])
    app.add_url_rule("/appointments/<int:appointment_id>/reschedule", "reschedule_appointment", login_required(reschedule_route), methods=["POST"])
    app.add_url_rule("/api/appointments", "api_appointments", login_required(api_list))
    app.add_url_rule("/api/appointments/<int:appointment_id>", "api_appointment", login_required(api_detail))