import tempfile
import unittest
from pathlib import Path

import app as mama_app


class ProviderDashboardRouteTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = mama_app.DB_PATH
        mama_app.DB_PATH = Path(self.temp_dir.name) / "mamacare-test.db"
        mama_app.init_db()
        with mama_app.connect_db() as conn:
            provider = conn.execute(
                "SELECT id FROM users WHERE username='demo_provider'"
            ).fetchone()
        self.provider_id = provider["id"]
        self.client = mama_app.app.test_client()

    def tearDown(self):
        mama_app.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_provider_dashboard_loads_facilities_with_live_connection(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.provider_id
            session["username"] = "demo_provider"
            session["role"] = "provider"
            session["user_contact"] = "provider@example.test"

        response = self.client.get("/provider")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Meru Demo Maternal Clinic", response.data)


if __name__ == "__main__":
    unittest.main()
