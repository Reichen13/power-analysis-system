import sys
import tempfile
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import Community, Meter, PowerRecord
from config import Config


class PilotEndToEndTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()

        class TestConfig(Config):
            TESTING = True
            AUTH_REQUIRED = False
            SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            SECRET_KEY = "test-only"

        TestConfig.UPLOAD_FOLDER = self.temporary_directory.name
        self.app = create_app(TestConfig)
        self.context = self.app.app_context()
        self.context.push()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def _upload_csv(self, endpoint, path):
        with path.open("rb") as stream:
            return self.client.post(
                endpoint,
                data={"file": (stream, path.name)},
                content_type="multipart/form-data",
            )

    def test_fictional_pilot_reaches_dashboard_and_investigation_queue(self):
        power_path = REPO_DIR / "examples" / "pilot_power_2026.csv"
        power_preview_response = self._upload_csv(
            "/api/analysis/import/preview", power_path
        )
        self.assertEqual(200, power_preview_response.status_code, power_preview_response.get_json())
        power_preview = power_preview_response.get_json()["data"]
        self.assertEqual(28, power_preview["valid"])
        confirmed = self.client.post(
            "/api/analysis/import/confirm", json={"batch_id": power_preview["batch_id"]}
        )
        self.assertEqual(200, confirmed.status_code, confirmed.get_json())
        self.assertEqual(28, PowerRecord.query.count())

        community = Community.query.filter_by(name="演示花园").one()
        parent = Meter.query.filter_by(meter_no="BOUNDARY-001").one()
        parent_update = self.client.put(
            f"/api/meter/{parent.id}",
            json={
                "meter_role": "boundary",
                "circuit_name": "1号配电房总路",
                "equipment_name": "小区公共用电总边界",
            },
        )
        self.assertEqual(200, parent_update.status_code, parent_update.get_json())
        for meter_no, circuit, equipment in (
            ("SUB-LIGHT-001", "地下车库照明回路", "车库照明"),
            ("SUB-PUMP-001", "生活水泵回路", "生活水泵"),
            ("SUB-ELEVATOR-001", "1-3号电梯回路", "1-3号电梯"),
        ):
            child = Meter.query.filter_by(meter_no=meter_no).one()
            response = self.client.put(
                f"/api/meter/{child.id}",
                json={
                    "meter_role": "submeter",
                    "parent_meter_id": parent.id,
                    "circuit_name": circuit,
                    "equipment_name": equipment,
                },
            )
            self.assertEqual(200, response.status_code, response.get_json())

        recovery_path = REPO_DIR / "examples" / "pilot_recovery_2026-07.csv"
        recovery_preview_response = self._upload_csv(
            "/api/income/excel/preview", recovery_path
        )
        self.assertEqual(200, recovery_preview_response.status_code, recovery_preview_response.get_json())
        recovery_preview = recovery_preview_response.get_json()["data"]
        self.assertEqual(3, recovery_preview["valid"])
        recovery_confirmed = self.client.post(
            "/api/income/excel/import",
            json={"batch_id": recovery_preview["batch_id"]},
        )
        self.assertEqual(200, recovery_confirmed.status_code, recovery_confirmed.get_json())

        dashboard_response = self.client.get(
            f"/api/operations-dashboard?community_id={community.id}&record_month=2026-07-01"
        )
        self.assertEqual(200, dashboard_response.status_code, dashboard_response.get_json())
        dashboard = dashboard_response.get_json()["data"]
        self.assertEqual(1950, dashboard["totals"]["electricity_cost"])
        self.assertEqual(2200, dashboard["totals"]["receivable_amount"])
        self.assertEqual(1800, dashboard["totals"]["received_amount"])
        self.assertEqual(400, dashboard["totals"]["outstanding_amount"])
        self.assertEqual(150, dashboard["totals"]["net_burden"])
        self.assertEqual(100, dashboard["communities"][0]["coverage_rate"])

        db.session.add(Meter(
            meter_no="MISSING-JULY-001",
            community_id=community.id,
            meter_type="其他",
            location="待补数回路",
            is_active=True,
        ))
        db.session.commit()
        gap_dashboard_response = self.client.get(
            f"/api/operations-dashboard?community_id={community.id}&record_month=2026-07-01"
        )
        self.assertEqual(200, gap_dashboard_response.status_code)
        gap_dashboard = gap_dashboard_response.get_json()["data"]["communities"][0]
        self.assertEqual(50, gap_dashboard["coverage_rate"])
        self.assertEqual(1, gap_dashboard["missing_meter_count"])
        self.assertEqual(1, gap_dashboard["quality_issue_count"])

        scan_response = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": community.id, "record_month": "2026-07-01"},
        )
        self.assertEqual(200, scan_response.status_code, scan_response.get_json())
        events = scan_response.get_json()["data"]["events"]
        event_pairs = {(item["meter_no"], item["anomaly_type"]) for item in events}
        self.assertIn(("BOUNDARY-001", "energy_balance_gap"), event_pairs)
        self.assertIn(("BOUNDARY-001", "sudden_increase"), event_pairs)
        self.assertIn(("SUB-ELEVATOR-001", "sudden_increase"), event_pairs)
        balance = next(item for item in events if item["anomaly_type"] == "energy_balance_gap")
        self.assertEqual(800, balance["evidence"]["unexplained_gap_kwh"])


if __name__ == "__main__":
    unittest.main()
