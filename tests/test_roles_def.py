import sqlite3
import unittest
from datetime import date

import analytics
import drug_access
import facilities


class RoleDDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("""CREATE TABLE users (
            id INTEGER PRIMARY KEY, username TEXT NOT NULL, email TEXT NOT NULL)""")
        self.conn.execute("INSERT INTO users(id, username, email) VALUES (1, 'provider', 'provider@test')")
        facilities.init_db(self.conn)
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_facility_create_update_and_archive(self):
        ident = facilities.create_facility(self.conn, {
            "name": "Test Clinic", "location": "Meru", "services": "Antenatal", "phone": "0700"
        })
        self.conn.commit()
        self.assertEqual(facilities.get_facility(self.conn, ident)["name"], "Test Clinic")
        self.assertTrue(facilities.update_facility(self.conn, ident, {
            "name": "Updated Clinic", "location": "Imenti", "services": "Postnatal",
            "phone": "0711", "is_active": "1"
        }))
        self.assertEqual(facilities.get_facility(self.conn, ident)["name"], "Updated Clinic")
        self.assertTrue(facilities.delete_facility(self.conn, ident))
        self.assertNotIn(ident, [r["id"] for r in facilities.list_facilities(self.conn)])

    def test_article_create_publish_update_and_delete(self):
        ident = facilities.create_article(self.conn, {
            "category": "Care", "title": "Test", "summary": "Summary", "body": "Body"
        })
        self.assertIsNotNone(facilities.get_article(self.conn, ident))
        self.assertTrue(facilities.update_article(self.conn, ident, {
            "category": "Care", "title": "Updated", "summary": "Summary", "body": "Body",
            "is_published": "0"
        }))
        self.assertIsNone(facilities.get_article(self.conn, ident))
        self.assertIsNotNone(facilities.get_article(self.conn, ident, published_only=False))
        self.assertTrue(facilities.delete_article(self.conn, ident))


class RoleFDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("""CREATE TABLE users (
            id INTEGER PRIMARY KEY, username TEXT NOT NULL, email TEXT NOT NULL)""")
        self.conn.execute("INSERT INTO users(id, username, email) VALUES (1, 'patient', 'patient@test')")
        facilities.init_db(self.conn)
        drug_access.init_schema(self.conn)
        self.medicine_id = drug_access.create_medicine(self.conn, {"name": "Demo medicine"})
        self.facility_id = facilities.list_facilities(self.conn)[0]["id"]

    def tearDown(self):
        self.conn.close()

    def test_access_request_and_status_lifecycle(self):
        ident = drug_access.create_access_request(
            self.conn, self.medicine_id, self.facility_id, 1, "Please confirm access options"
        )
        self.assertEqual(drug_access.list_access_requests(self.conn, patient_user_id=1)[0]["id"], ident)
        self.assertTrue(drug_access.update_request_status(self.conn, ident, "contacted"))
        self.assertEqual(drug_access.list_access_requests(self.conn)[0]["status"], "contacted")

    def test_latest_facility_report_is_used(self):
        drug_access.report_availability(
            self.conn, self.medicine_id, self.facility_id, "reported_available", "Demo report", 1
        )
        rows = drug_access.catalogue(self.conn)
        row = next(item for item in rows if item["id"] == self.medicine_id and item["facility_id"] == self.facility_id)
        self.assertEqual(row["availability"], "reported_available")
        self.assertEqual(row["quantity_note"], "Demo report")


class RoleEAnalyticsTests(unittest.TestCase):
    def test_aggregates_and_no_show_rate(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE appointments (
                id INTEGER PRIMARY KEY, appointment_date TEXT, status TEXT, facility TEXT);
            CREATE TABLE appointment_events (
                id INTEGER PRIMARY KEY, appointment_id INTEGER, event TEXT,
                detail TEXT, actor TEXT, created_at TEXT);
        """)
        today = date.today().isoformat()
        conn.executemany("INSERT INTO appointments VALUES (?, ?, ?, ?)", [
            (1, today, "Completed", "Clinic A"),
            (2, today, "No-show", "Clinic A"),
            (3, today, "Confirmed", "Clinic B"),
        ])
        conn.executemany("INSERT INTO appointment_events VALUES (?, ?, ?, '', ?, ?)", [
            (1, 1, "status", "provider:7", today),
            (2, 2, "status", "provider:7", today),
        ])
        result = analytics.provider_analytics(conn, 7, days=30)
        self.assertEqual(result["total_appointments"], 3)
        self.assertEqual(result["no_show_rate"], 50.0)
        self.assertEqual(result["provider_workload"]["appointments_touched"], 2)
        self.assertEqual(result["facility_load"][0]["facility"], "Clinic A")
        conn.close()


if __name__ == "__main__":
    unittest.main()
