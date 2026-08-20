import tempfile
import unittest
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import User
from app.public_demo import DEMO_ACCOUNTS, prepare_demo_database, seed_demo_accounts
from config import Config


REPO_ROOT = Path(__file__).resolve().parents[2]


class PublicDemoDeploymentTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(prefix="power-analysis-demo-test-")
        runtime_root = Path(self.temp_dir.name)
        database_path = prepare_demo_database(
            REPO_ROOT / "backend" / "public_demo_seed.sql",
            runtime_root=runtime_root,
        )

        class DemoTestConfig(Config):
            TESTING = True
            APP_ENV = "public-demo"
            APP_HOST = "demo.example"
            AUTH_REQUIRED = True
            PUBLIC_DEMO_MODE = True
            ALLOW_DESTRUCTIVE_OPERATIONS = False
            AUTO_CREATE_SCHEMA = False
            RETURN_ERROR_DETAILS = False
            SECRET_KEY = "test-only-public-demo-secret-key-123456789"
            SESSION_COOKIE_SECURE = False
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{database_path.as_posix()}"
            UPLOAD_FOLDER = str(runtime_root / "uploads")
            EXPORT_DIR = str(runtime_root / "exports")
            CORS_ORIGINS = []

        self.app = create_app(DemoTestConfig)
        seed_demo_accounts(self.app)
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.temp_dir.cleanup()

    def login(self, role):
        account = DEMO_ACCOUNTS[role]
        response = self.client.post(
            "/api/auth/login",
            json={"username": account["username"], "password": account["password"]},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()["data"]["csrf_token"]

    def test_fixture_has_only_non_admin_public_accounts(self):
        with self.app.app_context():
            users = User.query.order_by(User.username).all()
            self.assertEqual({item.role for item in users}, {
                "energy_admin", "project_manager", "viewer"
            })
            self.assertFalse(any(item.role == "admin" for item in users))

    def test_remote_demo_allows_reads_and_blocks_business_mutations(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertTrue(health.get_json()["public_demo_read_only"])

        csrf_token = self.login("energy_admin")
        communities = self.client.get("/api/community/?page_size=20")
        self.assertEqual(communities.status_code, 200, communities.get_json())
        self.assertEqual(len(communities.get_json()["data"]), 1)

        blocked = self.client.post(
            "/api/community/",
            json={"name": "不应创建", "area": 1},
            headers={"X-CSRF-Token": csrf_token},
        )
        self.assertEqual(blocked.status_code, 403)
        self.assertIn("只读模式", blocked.get_json()["message"])

        logout = self.client.post(
            "/api/auth/logout", headers={"X-CSRF-Token": csrf_token}
        )
        self.assertEqual(logout.status_code, 200, logout.get_json())

    def test_project_manager_scope_stays_restricted(self):
        self.login("project_manager")
        communities = self.client.get("/api/community/?page_size=20")
        self.assertEqual(len(communities.get_json()["data"]), 1)
        customer_details = self.client.get(
            "/api/recovery-ledger/customers?community_id=1"
        )
        self.assertEqual(customer_details.status_code, 403)


if __name__ == "__main__":
    unittest.main()
