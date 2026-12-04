"""Maternal care records and coordination for MamaCare.

This module stores structured maternal-care records. It deliberately does not
calculate diagnoses, risk scores, fetal-growth interpretations, or treatment advice.
Clinical entries must be reviewed by qualified health professionals.
"""
from datetime import date, datetime
from functools import wraps
import csv
import io
import sqlite3

from flask import Blueprint, jsonify, render_template, request, session, Response


def init_schema(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS maternal_profiles (
        user_id INTEGER PRIMARY KEY,
        anc_number TEXT UNIQUE NOT NULL,
        lmp_date TEXT NOT NULL DEFAULT '',
        due_date TEXT NOT NULL DEFAULT '',
        gravida INTEGER,
        parity INTEGER,
        pregnancy_status TEXT NOT NULL DEFAULT 'pregnant'
            CHECK (pregnancy_status IN ('pregnant','delivered','closed')),
        preferred_facility_id INTEGER,
        language TEXT NOT NULL DEFAULT 'en' CHECK(language IN ('en','sw')),
        updated_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(preferred_facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS care_access_grants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        granted_at TEXT NOT NULL,
        revoked_at TEXT,
        UNIQUE(patient_user_id, provider_user_id),
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS anc_visits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        facility_id INTEGER,
        provider_user_id INTEGER NOT NULL,
        visit_date TEXT NOT NULL,
        visit_type TEXT NOT NULL,
        gestational_age_weeks INTEGER,
        notes TEXT NOT NULL DEFAULT '',
        follow_up_date TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id),
        FOREIGN KEY(facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS maternal_vitals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        recorded_at TEXT NOT NULL,
        systolic_bp REAL,
        diastolic_bp REAL,
        weight_kg REAL,
        haemoglobin_g_dl REAL,
        temperature_c REAL,
        pulse_bpm INTEGER,
        notes TEXT NOT NULL DEFAULT '',
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS fetal_measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        recorded_at TEXT NOT NULL,
        gestational_age_weeks INTEGER,
        fundal_height_cm REAL,
        fetal_heart_rate_bpm INTEGER,
        presentation TEXT NOT NULL DEFAULT '',
        estimated_weight_g REAL,
        clinician_notes TEXT NOT NULL DEFAULT '',
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS maternal_vaccinations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        vaccine_name TEXT NOT NULL,
        dose_label TEXT NOT NULL DEFAULT '',
        due_date TEXT NOT NULL DEFAULT '',
        administered_date TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'scheduled'
            CHECK(status IN ('scheduled','administered','deferred','missed')),
        facility_id INTEGER,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id),
        FOREIGN KEY(facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS birth_plans (
        patient_user_id INTEGER PRIMARY KEY,
        preferred_facility_id INTEGER,
        birth_companion TEXT NOT NULL DEFAULT '',
        emergency_contact_name TEXT NOT NULL DEFAULT '',
        emergency_contact_phone TEXT NOT NULL DEFAULT '',
        transport_plan TEXT NOT NULL DEFAULT '',
        important_notes TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(preferred_facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS care_referrals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        referring_provider_id INTEGER NOT NULL,
        receiving_facility_id INTEGER NOT NULL,
        reason TEXT NOT NULL,
        urgency TEXT NOT NULL DEFAULT 'routine'
            CHECK(urgency IN ('routine','urgent','emergency')),
        status TEXT NOT NULL DEFAULT 'issued'
            CHECK(status IN ('issued','accepted','attended','closed')),
        referral_date TEXT NOT NULL,
        follow_up_note TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(referring_provider_id) REFERENCES users(id),
        FOREIGN KEY(receiving_facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS postnatal_visits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        visit_date TEXT NOT NULL,
        maternal_notes TEXT NOT NULL DEFAULT '',
        follow_up_date TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS newborn_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_user_id INTEGER NOT NULL,
        provider_user_id INTEGER NOT NULL,
        birth_date TEXT NOT NULL DEFAULT '',
        newborn_name TEXT NOT NULL DEFAULT '',
        birth_weight_kg REAL,
        sex TEXT NOT NULL DEFAULT '',
        vaccination_notes TEXT NOT NULL DEFAULT '',
        care_notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY(patient_user_id) REFERENCES users(id),
        FOREIGN KEY(provider_user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS facility_geo (
        facility_id INTEGER PRIMARY KEY,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        verified INTEGER NOT NULL DEFAULT 0,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(facility_id) REFERENCES facilities(id)
    );
    CREATE TABLE IF NOT EXISTS care_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_user_id INTEGER NOT NULL,
        patient_user_id INTEGER NOT NULL,
        action TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        entity_id INTEGER,
        created_at TEXT NOT NULL,
        FOREIGN KEY(actor_user_id) REFERENCES users(id),
        FOREIGN KEY(patient_user_id) REFERENCES users(id)
    );
    CREATE INDEX IF NOT EXISTS idx_anc_patient_date ON anc_visits(patient_user_id, visit_date DESC);
    CREATE INDEX IF NOT EXISTS idx_vitals_patient_date ON maternal_vitals(patient_user_id, recorded_at DESC);
    CREATE INDEX IF NOT EXISTS idx_fetal_patient_date ON fetal_measurements(patient_user_id, recorded_at DESC);
    CREATE INDEX IF NOT EXISTS idx_vax_patient_due ON maternal_vaccinations(patient_user_id, due_date);
    CREATE INDEX IF NOT EXISTS idx_referral_patient_date ON care_referrals(patient_user_id, referral_date DESC);
    CREATE INDEX IF NOT EXISTS idx_care_grants_provider ON care_access_grants(provider_user_id, revoked_at);
    """)


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _audit(conn, patient_id, action, entity_type, entity_id=None):
    conn.execute("""INSERT INTO care_audit
        (actor_user_id, patient_user_id, action, entity_type, entity_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (session["user_id"], patient_id, action, entity_type, entity_id, _now()))


def _roles(*roles):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return jsonify({"error": "Authentication required."}), 401
            if session.get("role") not in roles:
                return jsonify({"error": "You do not have permission for this action."}), 403
            return fn(*args, **kwargs)
        return wrapped
    return decorate


def _can_access(conn, patient_id):
    if session.get("role") == "patient":
        return int(patient_id) == int(session["user_id"])
    if session.get("role") == "provider":
        return bool(conn.execute("""SELECT 1 FROM care_access_grants
            WHERE patient_user_id=? AND provider_user_id=? AND revoked_at IS NULL""",
            (patient_id, session["user_id"])).fetchone())
    return False


def _patient_id(conn, requested=None):
    if session.get("role") == "patient":
        return int(session["user_id"])
    if session.get("role") == "provider" and requested:
        try:
            ident = int(requested)
        except (TypeError, ValueError):
            return None
        if _can_access(conn, ident):
            return ident
    return None


def _json_body():
    return request.get_json(silent=True) or request.form


def _number(data, key, *, minimum=None, maximum=None, integer=False):
    raw = data.get(key)
    if raw in (None, ""):
        return None
    try:
        value = int(raw) if integer else float(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{key.replace('_', ' ').capitalize()} must be a number.")
    if minimum is not None and value < minimum:
        raise ValueError(f"{key.replace('_', ' ').capitalize()} is below the allowed range.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{key.replace('_', ' ').capitalize()} is above the allowed range.")
    return value


def create_blueprint(connect_db):
    bp = Blueprint("maternal_care", __name__)

    @bp.get("/care")
    @_roles("patient", "provider")
    def workspace():
        with connect_db() as conn:
            if session["role"] == "patient":
                patient = conn.execute("""SELECT u.id, u.username, p.full_name,
                    mp.anc_number, mp.due_date, mp.lmp_date, mp.gravida, mp.parity,
                    mp.language FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id
                    LEFT JOIN maternal_profiles mp ON mp.user_id=u.id WHERE u.id=?""",
                    (session["user_id"],)).fetchone()
                shared = []
            else:
                patient = None
                shared = [dict(r) for r in conn.execute("""SELECT u.id, u.username,
                    p.full_name, mp.anc_number FROM care_access_grants g
                    JOIN users u ON u.id=g.patient_user_id
                    LEFT JOIN user_profiles p ON p.user_id=u.id
                    LEFT JOIN maternal_profiles mp ON mp.user_id=u.id
                    WHERE g.provider_user_id=? AND g.revoked_at IS NULL
                    ORDER BY p.full_name""", (session["user_id"],)).fetchall()]
            facilities = [dict(r) for r in conn.execute(
                "SELECT id, name, location FROM facilities WHERE is_active=1 ORDER BY name")]
        return render_template("maternal_care.html", patient=dict(patient) if patient else None,
                               shared_patients=shared, facilities=facilities)

    @bp.get("/care/map")
    def care_map():
        with connect_db() as conn:
            places = [dict(r) for r in conn.execute("""SELECT f.id, f.name, f.location,
                f.phone, f.services, g.latitude, g.longitude, COALESCE(g.verified, 0) AS verified
                FROM facilities f LEFT JOIN facility_geo g ON g.facility_id=f.id
                WHERE f.is_active=1 ORDER BY f.name""")]
        return render_template("care_map.html", facilities=places)

    @bp.post("/api/care/profile")
    @_roles("patient")
    def save_profile():
        data = _json_body()
        lmp = str(data.get("lmp_date", "")).strip()
        due = str(data.get("due_date", "")).strip()
        try:
            for value, label in ((lmp, "LMP date"), (due, "Due date")):
                if value:
                    date.fromisoformat(value)
            gravida = _number(data, "gravida", minimum=1, maximum=30, integer=True)
            parity = _number(data, "parity", minimum=0, maximum=30, integer=True)
            if gravida is not None and parity is not None and parity > gravida:
                raise ValueError("Parity cannot exceed gravida.")
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            existing = conn.execute("SELECT anc_number FROM maternal_profiles WHERE user_id=?",
                                    (session["user_id"],)).fetchone()
            anc = existing["anc_number"] if existing else f"MC-{date.today().year}-{session['user_id']:06d}"
            conn.execute("""INSERT INTO maternal_profiles
                (user_id, anc_number, lmp_date, due_date, gravida, parity, language, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET lmp_date=excluded.lmp_date,
                due_date=excluded.due_date, gravida=excluded.gravida,
                parity=excluded.parity, language=excluded.language, updated_at=excluded.updated_at""",
                (session["user_id"], anc, lmp, due, gravida, parity,
                 "sw" if data.get("language") == "sw" else "en", _now()))
            if due:
                conn.execute("UPDATE user_profiles SET due_date=? WHERE user_id=?",
                             (due, session["user_id"]))
            _audit(conn, session["user_id"], "updated", "maternal_profile")
            conn.commit()
        return jsonify({"success": True, "anc_number": anc})

    @bp.post("/api/care/access")
    @_roles("patient")
    def manage_access():
        data = _json_body()
        username = str(data.get("provider_username", "")).strip()
        action = data.get("action", "grant")
        if not username or action not in ("grant", "revoke"):
            return jsonify({"error": "Enter a provider username and a valid action."}), 400
        with connect_db() as conn:
            provider = conn.execute("SELECT id FROM users WHERE username=? AND role='provider'",
                                    (username,)).fetchone()
            if not provider:
                return jsonify({"error": "Provider account not found."}), 404
            if action == "grant":
                conn.execute("""INSERT INTO care_access_grants
                    (patient_user_id, provider_user_id, granted_at, revoked_at)
                    VALUES (?, ?, ?, NULL) ON CONFLICT(patient_user_id, provider_user_id)
                    DO UPDATE SET granted_at=excluded.granted_at, revoked_at=NULL""",
                    (session["user_id"], provider["id"], _now()))
            else:
                conn.execute("""UPDATE care_access_grants SET revoked_at=?
                    WHERE patient_user_id=? AND provider_user_id=? AND revoked_at IS NULL""",
                    (_now(), session["user_id"], provider["id"]))
            _audit(conn, session["user_id"], action + "_provider_access", "care_access")
            conn.commit()
        return jsonify({"success": True})

    @bp.post("/api/care/facilities/<int:facility_id>/verify-location")
    @_roles("admin")
    def verify_facility_location(facility_id):
        with connect_db() as conn:
            cur = conn.execute("UPDATE facility_geo SET verified=1, updated_at=? WHERE facility_id=?",
                               (_now(), facility_id))
            conn.commit()
        return jsonify({"success": True}) if cur.rowcount else (jsonify({"error": "Facility coordinates not found."}), 404)

    @bp.get("/api/care/records")
    @_roles("patient", "provider")
    def records():
        requested = request.args.get("patient_id")
        with connect_db() as conn:
            patient_id = _patient_id(conn, requested)
            if not patient_id:
                return jsonify({"error": "Patient access has not been granted."}), 403
            result = {}
            queries = {
                "profile": """SELECT mp.*, p.full_name, p.phone, p.blood_type FROM maternal_profiles mp
                    JOIN user_profiles p ON p.user_id=mp.user_id WHERE mp.user_id=?""",
                "visits": "SELECT * FROM anc_visits WHERE patient_user_id=? ORDER BY visit_date DESC",
                "vitals": "SELECT * FROM maternal_vitals WHERE patient_user_id=? ORDER BY recorded_at DESC",
                "fetal": "SELECT * FROM fetal_measurements WHERE patient_user_id=? ORDER BY recorded_at DESC",
                "vaccinations": "SELECT * FROM maternal_vaccinations WHERE patient_user_id=? ORDER BY due_date",
                "birth_plan": "SELECT * FROM birth_plans WHERE patient_user_id=?",
                "referrals": "SELECT * FROM care_referrals WHERE patient_user_id=? ORDER BY referral_date DESC",
                "postnatal": "SELECT * FROM postnatal_visits WHERE patient_user_id=? ORDER BY visit_date DESC",
                "newborns": "SELECT * FROM newborn_records WHERE patient_user_id=? ORDER BY birth_date DESC"
            }
            for key, sql in queries.items():
                rows = conn.execute(sql, (patient_id,)).fetchall()
                result[key] = dict(rows[0]) if key in ("profile", "birth_plan") and rows else (
                    None if key in ("profile", "birth_plan") else [dict(r) for r in rows])
            result["appointments"] = [dict(r) for r in conn.execute(
                "SELECT id, facility, visit_type, appointment_date, status FROM appointments WHERE user_id=? ORDER BY appointment_date DESC LIMIT 30",
                (patient_id,)).fetchall()]
            if session["role"] == "patient":
                _audit(conn, patient_id, "viewed", "maternal_records")
                conn.commit()
        return jsonify(result)

    @bp.post("/api/care/visits")
    @_roles("provider")
    def add_visit():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            weeks = _number(data, "gestational_age_weeks", minimum=0, maximum=45, integer=True)
            visit_date = str(data.get("visit_date") or date.today().isoformat())
            date.fromisoformat(visit_date)
            visit_type = str(data.get("visit_type", "")).strip()
            if not visit_type:
                raise ValueError("Visit type is required.")
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc) or "Invalid visit details."}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO anc_visits
                (patient_user_id, facility_id, provider_user_id, visit_date, visit_type,
                gestational_age_weeks, notes, follow_up_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, data.get("facility_id") or None, session["user_id"],
                 visit_date, visit_type, weeks, str(data.get("notes", ""))[:2000],
                 str(data.get("follow_up_date", "")), _now()))
            _audit(conn, patient_id, "created", "anc_visit", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/vitals")
    @_roles("provider")
    def add_vitals():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            systolic = _number(data, "systolic_bp", minimum=40, maximum=300)
            diastolic = _number(data, "diastolic_bp", minimum=20, maximum=200)
            weight = _number(data, "weight_kg", minimum=0.5, maximum=400)
            hb = _number(data, "haemoglobin_g_dl", minimum=1, maximum=30)
            temp = _number(data, "temperature_c", minimum=25, maximum=45)
            pulse = _number(data, "pulse_bpm", minimum=20, maximum=250, integer=True)
            if systolic is not None and diastolic is not None and diastolic >= systolic:
                raise ValueError("Diastolic blood pressure must be lower than systolic.")
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO maternal_vitals
                (patient_user_id, provider_user_id, recorded_at, systolic_bp, diastolic_bp,
                weight_kg, haemoglobin_g_dl, temperature_c, pulse_bpm, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], _now(), systolic, diastolic, weight,
                 hb, temp, pulse, str(data.get("notes", ""))[:1500]))
            _audit(conn, patient_id, "created", "maternal_vital", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/fetal")
    @_roles("provider")
    def add_fetal_measurement():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            weeks = _number(data, "gestational_age_weeks", minimum=0, maximum=45, integer=True)
            fundal = _number(data, "fundal_height_cm", minimum=1, maximum=60)
            heart = _number(data, "fetal_heart_rate_bpm", minimum=30, maximum=250, integer=True)
            estimated = _number(data, "estimated_weight_g", minimum=1, maximum=8000)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO fetal_measurements
                (patient_user_id, provider_user_id, recorded_at, gestational_age_weeks,
                fundal_height_cm, fetal_heart_rate_bpm, presentation, estimated_weight_g, clinician_notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], _now(), weeks, fundal, heart,
                 str(data.get("presentation", ""))[:80], estimated,
                 str(data.get("clinician_notes", ""))[:1500]))
            _audit(conn, patient_id, "created", "fetal_measurement", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/vaccinations")
    @_roles("provider")
    def add_vaccination():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            name = str(data.get("vaccine_name", "")).strip()
            status = data.get("status", "scheduled")
            due = str(data.get("due_date", "")).strip()
            administered = str(data.get("administered_date", "")).strip()
            if not name or status not in ("scheduled", "administered", "deferred", "missed"):
                raise ValueError("Enter a vaccine name and valid status.")
            for value in (due, administered):
                if value:
                    date.fromisoformat(value)
            if status == "administered" and not administered:
                raise ValueError("Enter the administration date.")
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO maternal_vaccinations
                (patient_user_id, provider_user_id, vaccine_name, dose_label, due_date,
                administered_date, status, facility_id, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], name, str(data.get("dose_label", ""))[:60],
                 due, administered, status, data.get("facility_id") or None,
                 str(data.get("notes", ""))[:1000], _now()))
            _audit(conn, patient_id, "created", "maternal_vaccination", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/birth-plan")
    @_roles("patient")
    def save_birth_plan():
        data = _json_body()
        with connect_db() as conn:
            conn.execute("""INSERT INTO birth_plans
                (patient_user_id, preferred_facility_id, birth_companion, emergency_contact_name,
                emergency_contact_phone, transport_plan, important_notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(patient_user_id) DO UPDATE SET
                preferred_facility_id=excluded.preferred_facility_id,
                birth_companion=excluded.birth_companion,
                emergency_contact_name=excluded.emergency_contact_name,
                emergency_contact_phone=excluded.emergency_contact_phone,
                transport_plan=excluded.transport_plan,
                important_notes=excluded.important_notes, updated_at=excluded.updated_at""",
                (session["user_id"], data.get("preferred_facility_id") or None,
                 str(data.get("birth_companion", ""))[:120],
                 str(data.get("emergency_contact_name", ""))[:120],
                 str(data.get("emergency_contact_phone", ""))[:40],
                 str(data.get("transport_plan", ""))[:500],
                 str(data.get("important_notes", ""))[:1000], _now()))
            _audit(conn, session["user_id"], "updated", "birth_plan")
            conn.commit()
        return jsonify({"success": True})

    @bp.post("/api/care/referrals")
    @_roles("provider")
    def add_referral():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            facility_id = int(data.get("receiving_facility_id", ""))
            reason = str(data.get("reason", "")).strip()
            urgency = data.get("urgency", "routine")
            if not reason or urgency not in ("routine", "urgent", "emergency"):
                raise ValueError("Enter a referral reason and valid urgency.")
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            if not conn.execute("SELECT 1 FROM facilities WHERE id=? AND is_active=1", (facility_id,)).fetchone():
                return jsonify({"error": "Receiving facility not found."}), 404
            cur = conn.execute("""INSERT INTO care_referrals
                (patient_user_id, referring_provider_id, receiving_facility_id, reason,
                urgency, referral_date, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], facility_id, reason[:2000], urgency,
                 date.today().isoformat(), _now()))
            _audit(conn, patient_id, "created", "care_referral", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.patch("/api/care/referrals/<int:referral_id>")
    @_roles("provider")
    def update_referral(referral_id):
        data = _json_body()
        status = data.get("status")
        if status not in ("issued", "accepted", "attended", "closed"):
            return jsonify({"error": "Invalid referral status."}), 400
        with connect_db() as conn:
            row = conn.execute("SELECT patient_user_id FROM care_referrals WHERE id=?", (referral_id,)).fetchone()
            if not row or not _can_access(conn, row["patient_user_id"]):
                return jsonify({"error": "Referral not found or access denied."}), 404
            conn.execute("""UPDATE care_referrals SET status=?, follow_up_note=?, updated_at=?
                WHERE id=?""", (status, str(data.get("follow_up_note", ""))[:1000], _now(), referral_id))
            _audit(conn, row["patient_user_id"], "updated", "care_referral", referral_id)
            conn.commit()
        return jsonify({"success": True})

    @bp.post("/api/care/postnatal")
    @_roles("provider")
    def add_postnatal():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            visit_date = str(data.get("visit_date") or date.today().isoformat())
            date.fromisoformat(visit_date)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO postnatal_visits
                (patient_user_id, provider_user_id, visit_date, maternal_notes, follow_up_date, created_at)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], visit_date,
                 str(data.get("maternal_notes", ""))[:2000],
                 str(data.get("follow_up_date", "")), _now()))
            _audit(conn, patient_id, "created", "postnatal_visit", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/newborns")
    @_roles("provider")
    def add_newborn():
        data = _json_body()
        try:
            patient_id = int(data.get("patient_id", ""))
            weight = _number(data, "birth_weight_kg", minimum=0.2, maximum=8)
            birth_date = str(data.get("birth_date", "")).strip()
            if birth_date:
                date.fromisoformat(birth_date)
        except (ValueError, TypeError) as exc:
            return jsonify({"error": str(exc)}), 400
        with connect_db() as conn:
            if not _can_access(conn, patient_id):
                return jsonify({"error": "Patient access has not been granted."}), 403
            cur = conn.execute("""INSERT INTO newborn_records
                (patient_user_id, provider_user_id, birth_date, newborn_name, birth_weight_kg,
                sex, vaccination_notes, care_notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (patient_id, session["user_id"], birth_date,
                 str(data.get("newborn_name", ""))[:120], weight,
                 str(data.get("sex", ""))[:30], str(data.get("vaccination_notes", ""))[:1000],
                 str(data.get("care_notes", ""))[:1500], _now()))
            _audit(conn, patient_id, "created", "newborn_record", cur.lastrowid)
            conn.commit()
        return jsonify({"id": cur.lastrowid}), 201

    @bp.post("/api/care/facilities/<int:facility_id>/location")
    @_roles("admin")
    def set_facility_location(facility_id):
        data = _json_body()
        try:
            lat = float(data.get("latitude"))
            lon = float(data.get("longitude"))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordinates are outside valid ranges.")
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc) or "Valid coordinates are required."}), 400
        with connect_db() as conn:
            if not conn.execute("SELECT 1 FROM facilities WHERE id=? AND is_active=1", (facility_id,)).fetchone():
                return jsonify({"error": "Facility not found."}), 404
            conn.execute("""INSERT INTO facility_geo(facility_id, latitude, longitude, verified, updated_at)
                VALUES (?, ?, ?, 0, ?) ON CONFLICT(facility_id) DO UPDATE SET
                latitude=excluded.latitude, longitude=excluded.longitude, verified=0,
                updated_at=excluded.updated_at""", (facility_id, lat, lon, _now()))
            conn.commit()
        return jsonify({"success": True, "verified": False})

    @bp.get("/api/care/export.csv")
    @_roles("patient", "provider")
    def export_records():
        requested = request.args.get("patient_id")
        with connect_db() as conn:
            patient_id = _patient_id(conn, requested)
            if not patient_id:
                return jsonify({"error": "Patient access has not been granted."}), 403
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["record_type", "recorded_at", "details"])
            exports = [
                ("ANC visit", "SELECT visit_date, visit_type || '; ' || notes FROM anc_visits WHERE patient_user_id=? ORDER BY visit_date",),
                ("Vital signs", "SELECT recorded_at, 'BP ' || COALESCE(systolic_bp,'') || '/' || COALESCE(diastolic_bp,'') || '; weight ' || COALESCE(weight_kg,'') || ' kg; Hb ' || COALESCE(haemoglobin_g_dl,'') FROM maternal_vitals WHERE patient_user_id=? ORDER BY recorded_at",),
                ("Fetal measurement", "SELECT recorded_at, 'GA ' || COALESCE(gestational_age_weeks,'') || ' weeks; fundal height ' || COALESCE(fundal_height_cm,'') || ' cm; FHR ' || COALESCE(fetal_heart_rate_bpm,'') FROM fetal_measurements WHERE patient_user_id=? ORDER BY recorded_at",),
                ("Vaccination", "SELECT COALESCE(administered_date,due_date), vaccine_name || '; ' || status || '; ' || dose_label FROM maternal_vaccinations WHERE patient_user_id=? ORDER BY due_date",),
                ("Referral", "SELECT referral_date, reason || '; ' || urgency || '; ' || status FROM care_referrals WHERE patient_user_id=? ORDER BY referral_date",),
                ("Postnatal visit", "SELECT visit_date, maternal_notes FROM postnatal_visits WHERE patient_user_id=? ORDER BY visit_date",),
                ("Newborn", "SELECT birth_date, newborn_name || '; weight ' || COALESCE(birth_weight_kg,'') || ' kg; ' || care_notes FROM newborn_records WHERE patient_user_id=? ORDER BY birth_date",)
            ]
            for label, sql in exports:
                for row in conn.execute(sql, (patient_id,)).fetchall():
                    writer.writerow([label, row[0], row[1]])
            _audit(conn, patient_id, "exported", "maternal_records")
            conn.commit()
        return Response(output.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=mamacare-records.csv"})

    @bp.post("/api/care/assistant")
    @_roles("patient", "provider")
    def health_assistant():
        question = str(_json_body().get("question", "")).strip().lower()[:500]
        if not question:
            return jsonify({"error": "Enter a question."}), 400
        emergency_terms = ("heavy bleeding", "severe bleeding", "convulsion", "seizure",
                           "difficulty breathing", "cannot breathe", "unconscious",
                           "severe headache", "blurred vision", "baby not moving")
        if any(term in question for term in emergency_terms):
            answer = ("This may need urgent medical attention. Please contact your maternity "
                      "facility or local emergency services now. Do not wait for an online reply. "
                      "Hii inaweza kuhitaji msaada wa haraka wa kitabibu. Wasiliana na kituo chako "
                      "cha afya au huduma za dharura sasa.")
        elif any(term in question for term in ("appointment", "anc", "clinic", "checkup", "check-up")):
            answer = ("ANC visits help your care team monitor your pregnancy and plan follow-up. "
                      "Use your provider's schedule and contact the facility if you may miss a visit. "
                      "Hudhuria kliniki ya wajawazito kulingana na ratiba uliyopewa.")
        elif any(term in question for term in ("vaccine", "vaccination", "chanjo")):
            answer = ("Ask your qualified provider which vaccines are recommended for your pregnancy "
                      "and when to receive them. Your schedule depends on your clinical history and "
                      "current national guidance. Muulize mhudumu wa afya kuhusu ratiba yako ya chanjo.")
        elif any(term in question for term in ("food", "nutrition", "diet", "lishe")):
            answer = ("Aim for varied meals, safe drinking water, and foods available locally. Ask "
                      "your provider about supplements or dietary changes for your circumstances. "
                      "Kula vyakula mbalimbali na salama; zungumza na mhudumu kuhusu mahitaji yako.")
        elif any(term in question for term in ("after birth", "postnatal", "newborn", "breastfeed", "kunyonyesha")):
            answer = ("Keep the postnatal appointments recommended by your care team. Seek help "
                      "from a qualified provider for concerns about recovery, feeding, or your baby. "
                      "Endelea na kliniki baada ya kujifungua na utafute ushauri wa mhudumu wa afya.")
        else:
            answer = ("I can share general education, but I cannot diagnose, interpret measurements, "
                      "or recommend treatment. Please ask your maternity provider about personal "
                      "symptoms or clinical results. Naweza kutoa elimu ya jumla tu; kwa dalili au "
                      "majibu ya vipimo, wasiliana na mhudumu wako wa afya.")
        return jsonify({"answer": answer, "disclaimer": "Educational information only; not a diagnosis or medical advice."})

    return bp
