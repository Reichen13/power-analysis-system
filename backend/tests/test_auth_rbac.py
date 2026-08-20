import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from flask import jsonify

from app import create_app, db
from app.models import (
    AuditLog,
    Community,
    Meter,
    RecoveryCustomer,
    User,
    UserCommunityAccess,
)
from config import Config


class AuthRbacTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()

        class TestConfig(Config):
            TESTING = True
            AUTH_REQUIRED = True
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            SECRET_KEY = "test-secret-key-not-for-production"

        TestConfig.UPLOAD_FOLDER = self.temporary_directory.name
        self.app = create_app(TestConfig)
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()
        for username, role in (("admin", "admin"), ("operator", "operator"), ("viewer", "viewer")):
            user = User(
                username=username,
                display_name=username.title(),
                role=role,
                is_active=True,
            )
            user.set_password(f"{username}-password-123")
            db.session.add(user)
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    @staticmethod
    def _login(client, username):
        response = client.post(
            "/api/auth/login",
            json={"username": username, "password": f"{username}-password-123"},
        )
        return response, response.get_json().get("data", {}).get("csrf_token")

    def test_sessions_csrf_roles_and_redacted_audit(self):
        anonymous = self.client.get("/api/community/")
        self.assertEqual(401, anonymous.status_code)

        bad_login = self.client.post(
            "/api/auth/login", json={"username": "operator", "password": "wrong"}
        )
        self.assertEqual(401, bad_login.status_code)

        login, csrf = self._login(self.client, "operator")
        self.assertEqual(200, login.status_code)
        self.assertTrue(csrf)
        self.assertEqual("operator", login.get_json()["data"]["user"]["role"])
        self.assertEqual(200, self.client.get("/api/auth/me").status_code)

        missing_csrf = self.client.post("/api/anomaly-events/scan", json={})
        self.assertEqual(403, missing_csrf.status_code)
        authorized_mutation = self.client.post(
            "/api/anomaly-events/scan",
            json={},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(400, authorized_mutation.status_code)
        delete_blocked = self.client.delete(
            "/api/income/999", headers={"X-CSRF-Token": csrf}
        )
        self.assertEqual(403, delete_blocked.status_code)

        viewer_client = self.app.test_client()
        viewer_login, viewer_csrf = self._login(viewer_client, "viewer")
        self.assertEqual(200, viewer_login.status_code)
        viewer_write = viewer_client.post(
            "/api/anomaly-events/scan",
            json={},
            headers={"X-CSRF-Token": viewer_csrf},
        )
        self.assertEqual(403, viewer_write.status_code)

        admin_client = self.app.test_client()
        admin_login, admin_csrf = self._login(admin_client, "admin")
        self.assertEqual(200, admin_login.status_code)
        created = admin_client.post(
            "/api/auth/users",
            json={
                "username": "auditor",
                "display_name": "审计员",
                "role": "viewer",
                "password": "auditor-password-123",
            },
            headers={"X-CSRF-Token": admin_csrf},
        )
        self.assertEqual(201, created.status_code, created.get_json())
        audit_response = admin_client.get("/api/auth/audit-logs")
        self.assertEqual(200, audit_response.status_code)
        self.assertIn("不保存上传行", audit_response.get_json()["privacy_boundary"])
        self.assertGreaterEqual(AuditLog.query.count(), 7)
        self.assertFalse(hasattr(AuditLog, "request_body"))

    def test_unsafe_production_configuration_is_rejected(self):
        class UnsafeProductionConfig(Config):
            TESTING = True
            APP_ENV = "production"
            AUTH_REQUIRED = False
            AUTO_CREATE_SCHEMA = True
            SESSION_COOKIE_SECURE = False
            SECRET_KEY = "short"

        with self.assertRaisesRegex(RuntimeError, "生产配置不安全"):
            create_app(UnsafeProductionConfig)

    def test_viewer_without_assignment_sees_nothing_and_assignment_is_scoped(self):
        first = Community(name="查看者授权小区", area=10000)
        second = Community(name="查看者未授权小区", area=12000)
        db.session.add_all([first, second])
        db.session.flush()
        first_meter = Meter(
            meter_no="VIEWER-SETTLEMENT-001",
            community_id=first.id,
            meter_type="代收代付结算表",
            is_active=True,
        )
        second_meter = Meter(
            meter_no="VIEWER-SETTLEMENT-002",
            community_id=second.id,
            meter_type="代收代付结算表",
            is_active=True,
        )
        db.session.add_all([first_meter, second_meter])
        db.session.flush()
        db.session.add_all([
            RecoveryCustomer(
                community_id=first.id,
                settlement_meter_id=first_meter.id,
                customer_code="VIEWER-C-001",
                customer_name="授权范围用户",
                customer_type="商户",
            ),
            RecoveryCustomer(
                community_id=second.id,
                settlement_meter_id=second_meter.id,
                customer_code="VIEWER-C-002",
                customer_name="未授权范围用户",
                customer_type="商户",
            ),
        ])
        db.session.commit()

        viewer_client = self.app.test_client()
        login, viewer_csrf = self._login(viewer_client, "viewer")
        self.assertEqual(200, login.status_code, login.get_json())

        no_scope = viewer_client.get("/api/community/?page_size=100")
        self.assertEqual(200, no_scope.status_code, no_scope.get_json())
        self.assertEqual([], no_scope.get_json()["data"])
        self.assertEqual(403, viewer_client.get(
            f"/api/recovery-ledger/customers?community_id={first.id}"
        ).status_code)

        viewer = User.query.filter_by(username="viewer").one()
        db.session.add(UserCommunityAccess(
            user_id=viewer.id,
            community_id=first.id,
        ))
        db.session.commit()
        db.session.expire_all()

        scoped = viewer_client.get("/api/community/?page_size=100")
        self.assertEqual(200, scoped.status_code, scoped.get_json())
        self.assertEqual([first.id], [item["id"] for item in scoped.get_json()["data"]])
        allowed_customers = viewer_client.get(
            f"/api/recovery-ledger/customers?community_id={first.id}"
        )
        self.assertEqual(200, allowed_customers.status_code, allowed_customers.get_json())
        self.assertEqual(
            ["VIEWER-C-001"],
            [
                item["customer_code"]
                for item in allowed_customers.get_json()["data"]["customers"]
            ],
        )
        self.assertEqual(403, viewer_client.get(
            f"/api/recovery-ledger/customers?community_id={second.id}"
        ).status_code)
        logout = viewer_client.post(
            "/api/auth/logout",
            headers={"X-CSRF-Token": viewer_csrf},
        )
        self.assertEqual(200, logout.status_code, logout.get_json())

    def test_data_management_is_admin_read_only_and_legacy_delete_is_retired(self):
        community = Community(name="旧清理入口保护小区", area=8000)
        db.session.add(community)
        db.session.commit()

        operator_client = self.app.test_client()
        operator_login, _ = self._login(operator_client, "operator")
        self.assertEqual(200, operator_login.status_code)
        self.assertEqual(403, operator_client.get("/api/data-management/stats").status_code)

        admin_client = self.app.test_client()
        admin_login, admin_csrf = self._login(admin_client, "admin")
        self.assertEqual(200, admin_login.status_code)
        stats = admin_client.get("/api/data-management/stats")
        self.assertEqual(200, stats.status_code, stats.get_json())
        retired = admin_client.delete(
            f"/api/data-management/community/{community.id}/clear",
            headers={"X-CSRF-Token": admin_csrf},
        )
        self.assertEqual(410, retired.status_code, retired.get_json())
        self.assertIn("旧版清理入口已停用", retired.get_json()["message"])
        self.assertIsNotNone(db.session.get(Community, community.id))


class LocalDestructiveGuardTestCase(unittest.TestCase):
    def test_non_loopback_listener_requires_authentication(self):
        class UnsafeNetworkConfig(Config):
            TESTING = True
            APP_ENV = "development"
            APP_HOST = "0.0.0.0"
            AUTH_REQUIRED = False
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            SECRET_KEY = "test-only"

        with self.assertRaisesRegex(RuntimeError, "非本机监听.*AUTH_REQUIRED"):
            create_app(UnsafeNetworkConfig)

    def test_auth_disabled_still_blocks_delete_by_default(self):
        temporary_directory = tempfile.TemporaryDirectory()

        class LocalConfig(Config):
            TESTING = True
            AUTH_REQUIRED = False
            ALLOW_DESTRUCTIVE_OPERATIONS = False
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            SECRET_KEY = "test-only"

        LocalConfig.UPLOAD_FOLDER = temporary_directory.name
        app = create_app(LocalConfig)

        @app.get('/test-only/internal-error')
        def simulated_internal_error():
            return jsonify({
                'success': False,
                'message': 'sqlite error at C:\\private\\business.db',
                'detail': 'SELECT secret FROM customer',
            }), 500

        with app.app_context():
            client = app.test_client()
            self.assertEqual(200, client.get("/api/community/").status_code)
            blocked = client.delete("/api/income/999")
            self.assertEqual(403, blocked.status_code)
            self.assertIn("默认禁止删除", blocked.get_json()["message"])
            redacted = client.get('/test-only/internal-error')
            self.assertEqual(500, redacted.status_code)
            self.assertEqual('服务器内部错误，请联系管理员', redacted.get_json()['message'])
            self.assertNotIn('detail', redacted.get_json())
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        temporary_directory.cleanup()


if __name__ == "__main__":
    unittest.main()
