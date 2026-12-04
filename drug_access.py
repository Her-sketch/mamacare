"""Role F / Track 4: medicine-access directory and request coordination.

This module records catalogue entries and facility-reported availability. It does
not prescribe, dispense, verify stock, or recommend treatment.
"""
from datetime import datetime

def init_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS medicines (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '', access_note TEXT NOT NULL DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL, UNIQUE(name))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS medicine_stock_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT, medicine_id INTEGER NOT NULL,
        facility_id INTEGER NOT NULL, availability TEXT NOT NULL
        CHECK(availability IN ('reported_available','reported_unavailable','unknown')),
        quantity_note TEXT NOT NULL DEFAULT '', reported_by INTEGER,
        reported_at TEXT NOT NULL,
        FOREIGN KEY(medicine_id) REFERENCES medicines(id),
        FOREIGN KEY(facility_id) REFERENCES facilities(id),
        FOREIGN KEY(reported_by) REFERENCES users(id))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS medicine_access_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT, medicine_id INTEGER NOT NULL,
        facility_id INTEGER NOT NULL, patient_user_id INTEGER NOT NULL,
        note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'received'
        CHECK(status IN ('received','contacted','resolved','closed')),
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        FOREIGN KEY(medicine_id) REFERENCES medicines(id),
        FOREIGN KEY(facility_id) REFERENCES facilities(id),
        FOREIGN KEY(patient_user_id) REFERENCES users(id))""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_stock_latest ON medicine_stock_reports(medicine_id, facility_id, reported_at DESC, id DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_access_requests_status ON medicine_access_requests(status, created_at DESC)")

def list_medicines(conn, *, active_only=True):
    sql = "SELECT * FROM medicines" + (" WHERE is_active=1" if active_only else "") + " ORDER BY name"
    return [dict(r) for r in conn.execute(sql).fetchall()]

def catalogue(conn):
    return [dict(r) for r in conn.execute("""
        SELECT m.id, m.name, m.description, m.access_note, f.id AS facility_id,
               f.name AS facility, f.location,
               COALESCE(s.availability, 'unknown') AS availability,
               COALESCE(s.quantity_note, '') AS quantity_note,
               s.reported_at
        FROM medicines m CROSS JOIN facilities f
        LEFT JOIN medicine_stock_reports s ON s.id=(
            SELECT sr.id FROM medicine_stock_reports sr
            WHERE sr.medicine_id=m.id AND sr.facility_id=f.id
            ORDER BY sr.reported_at DESC, sr.id DESC LIMIT 1)
        WHERE m.is_active=1 AND f.is_active=1
        ORDER BY m.name, f.name
    """).fetchall()]

def create_medicine(conn, data):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("Medicine name is required.")
    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute("""INSERT INTO medicines(name, description, access_note, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?)""", (name, (data.get("description") or "").strip(),
        (data.get("access_note") or "").strip(), now, now))
    return cur.lastrowid


def update_medicine(conn, medicine_id, data):
    name = (data.get("name") or "").strip()
    if not name:
        raise ValueError("Medicine name is required.")
    active = 1 if str(data.get("is_active", "1")).lower() not in ("0", "false", "off") else 0
    cur = conn.execute("""UPDATE medicines SET name=?, description=?, access_note=?,
        is_active=?, updated_at=? WHERE id=?""",
        (name, (data.get("description") or "").strip(),
         (data.get("access_note") or "").strip(), active,
         datetime.now().isoformat(timespec="seconds"), medicine_id))
    return cur.rowcount == 1

def delete_medicine(conn, medicine_id):
    # Archive instead of deleting; stock reports and enquiries retain their history.
    cur = conn.execute("UPDATE medicines SET is_active=0, updated_at=? WHERE id=?",
        (datetime.now().isoformat(timespec="seconds"), medicine_id))
    return cur.rowcount == 1

def report_availability(conn, medicine_id, facility_id, availability, quantity_note="", reported_by=None):
    if availability not in ("reported_available", "reported_unavailable", "unknown"):
        raise ValueError("Availability must be reported_available, reported_unavailable or unknown.")
    if not conn.execute("SELECT 1 FROM medicines WHERE id=? AND is_active=1", (medicine_id,)).fetchone():
        raise ValueError("Medicine not found.")
    if not conn.execute("SELECT 1 FROM facilities WHERE id=? AND is_active=1", (facility_id,)).fetchone():
        raise ValueError("Facility not found.")
    cur = conn.execute("""INSERT INTO medicine_stock_reports
        (medicine_id, facility_id, availability, quantity_note, reported_by, reported_at)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (medicine_id, facility_id, availability, (quantity_note or "").strip()[:250],
         reported_by, datetime.now().isoformat(timespec="seconds")))
    return cur.lastrowid

def create_access_request(conn, medicine_id, facility_id, patient_user_id, note=""):
    for table, ident in (("medicines", medicine_id), ("facilities", facility_id)):
        active = " AND is_active=1"
        if not conn.execute(f"SELECT 1 FROM {table} WHERE id=?{active}", (ident,)).fetchone():
            raise ValueError("Selected medicine or facility is unavailable.")
    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute("""INSERT INTO medicine_access_requests
        (medicine_id, facility_id, patient_user_id, note, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)""",
        (medicine_id, facility_id, patient_user_id, (note or "").strip()[:500], now, now))
    return cur.lastrowid

def list_access_requests(conn, *, patient_user_id=None):
    where, args = (" WHERE r.patient_user_id=?", [patient_user_id]) if patient_user_id is not None else ("", [])
    return [dict(r) for r in conn.execute("""
        SELECT r.*, m.name AS medicine, f.name AS facility, u.username
        FROM medicine_access_requests r JOIN medicines m ON m.id=r.medicine_id
        JOIN facilities f ON f.id=r.facility_id JOIN users u ON u.id=r.patient_user_id
    """ + where + " ORDER BY r.created_at DESC, r.id DESC", args).fetchall()]

def update_request_status(conn, request_id, status):
    if status not in ("received", "contacted", "resolved", "closed"):
        raise ValueError("Invalid request status.")
    cur = conn.execute("UPDATE medicine_access_requests SET status=?, updated_at=? WHERE id=?",
        (status, datetime.now().isoformat(timespec="seconds"), request_id))
    return cur.rowcount == 1
