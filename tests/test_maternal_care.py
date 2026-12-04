import os
import tempfile
import unittest

import app as app_module


class MaternalCareIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_path = app_module.DB_PATH
        app_module.DB_PATH = os.path.join(self.tmp.name, "test.db")
        app_module.init_db()
        self.client = app_module.app.test_client()
        with app_module.connect_db() as conn:
            self.patient = conn.execute("SELECT id FROM users WHERE username='demo_patient'").fetchone()["id"]
            self.provider = conn.execute("SELECT id FROM users WHERE username='demo_provider'").fetchone()["id"]
            self.provider_username = conn.execute("SELECT username FROM users WHERE id=?", (self.provider,)).fetchone()["username"]

    def tearDown(self):
        app_module.DB_PATH = self.old_path
        self.tmp.cleanup()

    def login(self, username):
        with self.client.session_transaction() as sess:
            with app_module.connect_db() as conn:
                user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            sess["user_id"] = user["id"]
            sess["username"] = username
            sess["role"] = user["role"]
            sess["user_contact"] = user["email"]

    def test_patient_can_create_profile_grant_access_and_export(self):
        self.login("demo_patient")
        response = self.client.post("/api/care/profile", json={
            "lmp_date": "2026-01-01", "due_date": "2026-10-08",
            "gravida": 2, "parity": 1, "language": "sw"
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["anc_number"].startswith("MC-"))
        response = self.client.post("/api/care/access", json={
            "provider_username": self.provider_username, "action": "grant"
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/api/care/records").status_code, 200)
        self.assertEqual(self.client.get("/api/care/export.csv").status_code, 200)

    def test_provider_cannot_read_records_without_patient_consent(self):
        self.login("demo_provider")
        response = self.client.get(f"/api/care/records?patient_id={self.patient}")
        self.assertEqual(response.status_code, 403)

    def test_provider_can_add_clinical_records_after_consent(self):
        self.login("demo_patient")
        self.client.post("/api/care/access", json={
            "provider_username": self.provider_username, "action": "grant"
        })
        self.login("demo_provider")
        response = self.client.post("/api/care/vitals", json={
            "patient_id": self.patient, "systolic_bp": 120, "diastolic_bp": 80,
            "weight_kg": 65.5, "haemoglobin_g_dl": 11.2
        })
        self.assertEqual(response.status_code, 201)
        records = self.client.get(f"/api/care/records?patient_id={self.patient}")
        self.assertEqual(records.status_code, 200)
        self.assertEqual(len(records.json["vitals"]), 1)

    def test_invalid_vital_signs_are_rejected(self):
        self.login("demo_patient")
        self.client.post("/api/care/access", json={
            "provider_username": self.provider_username, "action": "grant"
        })
        self.login("demo_provider")
        response = self.client.post("/api/care/vitals", json={
            "patient_id": self.patient, "systolic_bp": 70, "diastolic_bp": 100
        })
        self.assertEqual(response.status_code, 400)

    def test_health_assistant_returns_urgent_guidance_without_diagnosis(self):
        self.login("demo_patient")
        response = self.client.post("/api/care/assistant", json={"question": "I have heavy bleeding"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("urgent medical attention", response.json["answer"])
