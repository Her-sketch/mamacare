"""Role D: database-backed facility directory and health content."""
from datetime import datetime
import sqlite3

DEFAULT_FACILITIES = [
    ("Meru Demo Maternal Clinic", "Meru Town", "Antenatal care, postnatal care", "0700 000 001"),
    ("Green Valley Community Health Centre", "Imenti", "Maternal health education, clinic visits", "0700 000 002"),
    ("Sunrise Family Health Centre", "North Imenti", "Antenatal appointments, newborn care", "0700 000 003"),
]
DEFAULT_ARTICLES = [
    ("Antenatal care", "Preparing for an antenatal visit", "A practical checklist of questions and information to discuss with your healthcare professional.", "Before a routine antenatal visit, consider writing down questions, noting any changes you want to discuss, and bringing the information your clinic has asked you to bring. Your healthcare professional can explain which checks are appropriate for you and when your next visit should be."),
    ("Birth preparation", "Planning for birth with your care team", "Topics you may wish to discuss when preparing for birth.", "Ask your care team about where to go when labour begins, who to contact, transport options, what to bring, and how your support person can help. Plans can change, so follow advice from your qualified care team."),
    ("Postnatal care", "Keeping up with postnatal visits", "Why follow-up appointments and questions matter after birth.", "Postnatal care supports the health and wellbeing of the mother and baby. Ask your healthcare professional which follow-up visits are recommended, what support is available, and who to contact if you have concerns."),
    ("Newborn care", "Questions to ask about newborn care", "A starter list of topics to discuss with a qualified healthcare professional.", "You may wish to ask about feeding support, routine check-ups, immunization schedules, safe sleep, and where to seek help if your baby seems unwell. Use guidance from your local healthcare team."),
]

def init_schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS facilities (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
        location TEXT NOT NULL, services TEXT NOT NULL DEFAULT '',
        phone TEXT NOT NULL DEFAULT '', is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL,
        title TEXT NOT NULL, summary TEXT NOT NULL, body TEXT NOT NULL,
        is_published INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL)""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_facilities_active ON facilities(is_active, name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(is_published, id)")

def seed_defaults(conn):
    now = datetime.now().isoformat(timespec="seconds")
    if conn.execute("SELECT COUNT(*) FROM facilities").fetchone()[0] == 0:
        conn.executemany("""INSERT INTO facilities
            (name, location, services, phone, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)""", [(*row, now, now) for row in DEFAULT_FACILITIES])
    if conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 0:
        conn.executemany("""INSERT INTO articles
            (category, title, summary, body, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)""", [(*row, now, now) for row in DEFAULT_ARTICLES])

def init_db(conn):
    init_schema(conn)
    seed_defaults(conn)

def list_facilities(conn, *, active_only=True):
    sql = "SELECT * FROM facilities" + (" WHERE is_active=1" if active_only else "") + " ORDER BY name"
    return [dict(row) for row in conn.execute(sql).fetchall()]

def get_facility(conn, facility_id):
    row = conn.execute("SELECT * FROM facilities WHERE id=?", (facility_id,)).fetchone()
    return dict(row) if row else None

def create_facility(conn, data):
    name = (data.get("name") or "").strip()
    location = (data.get("location") or "").strip()
    services = (data.get("services") or "").strip()
    phone = (data.get("phone") or "").strip()
    if not name or not location:
        raise ValueError("Facility name and location are required.")
    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute("""INSERT INTO facilities
        (name, location, services, phone, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)""", (name, location, services, phone, now, now))
    return cur.lastrowid

def update_facility(conn, facility_id, data):
    name = (data.get("name") or "").strip()
    location = (data.get("location") or "").strip()
    if not name or not location:
        raise ValueError("Facility name and location are required.")
    cur = conn.execute("""UPDATE facilities SET name=?, location=?, services=?, phone=?,
        is_active=?, updated_at=? WHERE id=?""",
        (name, location, (data.get("services") or "").strip(),
         (data.get("phone") or "").strip(),
         1 if str(data.get("is_active", "1")).lower() not in ("0", "false", "off") else 0,
         datetime.now().isoformat(timespec="seconds"), facility_id))
    return cur.rowcount == 1

def delete_facility(conn, facility_id):
    # Keep historical appointment references valid; deletion is a soft archive.
    cur = conn.execute("UPDATE facilities SET is_active=0, updated_at=? WHERE id=?",
                       (datetime.now().isoformat(timespec="seconds"), facility_id))
    return cur.rowcount == 1

def list_articles(conn, *, published_only=True):
    sql = "SELECT * FROM articles" + (" WHERE is_published=1" if published_only else "") + " ORDER BY id DESC"
    return [dict(row) for row in conn.execute(sql).fetchall()]

def get_article(conn, article_id, *, published_only=True):
    sql = "SELECT * FROM articles WHERE id=?" + (" AND is_published=1" if published_only else "")
    row = conn.execute(sql, (article_id,)).fetchone()
    return dict(row) if row else None

def create_article(conn, data):
    fields = [(data.get(k) or "").strip() for k in ("category", "title", "summary", "body")]
    if not all(fields):
        raise ValueError("Category, title, summary and body are required.")
    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute("""INSERT INTO articles
        (category, title, summary, body, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)""", (*fields, now, now))
    return cur.lastrowid

def update_article(conn, article_id, data):
    fields = [(data.get(k) or "").strip() for k in ("category", "title", "summary", "body")]
    if not all(fields):
        raise ValueError("Category, title, summary and body are required.")
    published = 1 if str(data.get("is_published", "1")).lower() not in ("0", "false", "off") else 0
    cur = conn.execute("""UPDATE articles SET category=?, title=?, summary=?, body=?,
        is_published=?, updated_at=? WHERE id=?""",
        (*fields, published, datetime.now().isoformat(timespec="seconds"), article_id))
    return cur.rowcount == 1

def delete_article(conn, article_id):
    cur = conn.execute("DELETE FROM articles WHERE id=?", (article_id,))
    return cur.rowcount == 1
