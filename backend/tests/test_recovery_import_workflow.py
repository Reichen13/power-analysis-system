import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import Community, ImportBatch, IncomeRecord, Meter, PowerRecord
from app.services.recovery_import_workflow import RecoveryImportWorkflow
from config import Config


class RecoveryImportWorkflowTestCase(unittest.TestCase):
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

        community = Community(name="示例小区", area=10000)
        db.session.add(community)
        db.session.flush()
        db.session.add_all([
            Meter(
                meter_no="SHOP-001", community_id=community.id,
                meter_type="商业用电", location="1号商铺", is_active=True,
            ),
            Meter(
                meter_no="CHARGE-001", community_id=community.id,
                meter_type="充电桩", location="充电区", is_active=True,
            ),
        ])
        db.session.commit()
        self.community_id = community.id

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def test_template_import_preserves_receivable_received_and_net_burden(self):
        preview_response = self.client.post(
            "/api/income/excel/preview",
            data={
                "file": (
                    io.BytesIO(RecoveryImportWorkflow.export_template_to_bytes()),
                    "recovery.xlsx",
                )
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(200, preview_response.status_code, preview_response.get_json())
        preview = preview_response.get_json()["data"]
        self.assertEqual(2, preview["valid"])
        self.assertNotIn("temp_file", preview)
        self.assertEqual("部分回款", preview["records"][1]["recovery_status"])

        confirm_response = self.client.post(
            "/api/income/excel/import", json={"batch_id": preview["batch_id"]}
        )
        self.assertEqual(200, confirm_response.status_code, confirm_response.get_json())
        self.assertEqual(2, IncomeRecord.query.count())
        charge = IncomeRecord.query.filter_by(income_type="充电桩").one()
        self.assertEqual(1200.0, charge.receivable_amount)
        self.assertEqual(900.0, charge.received_amount)
        self.assertEqual(900.0, charge.amount)
        self.assertEqual("部分回款", charge.recovery_status)
        self.assertIsNotNone(charge.source_row_id)

        meter = Meter.query.filter_by(meter_no="SHOP-001").one()
        db.session.add(PowerRecord(
            meter_id=meter.id,
            record_date=date(2024, 1, 1),
            consumption=3000,
            amount=2500,
        ))
        db.session.commit()
        burden_response = self.client.get(
            f"/api/analysis/net-burden/{self.community_id}"
        )
        self.assertEqual(200, burden_response.status_code, burden_response.get_json())
        summary = burden_response.get_json()["summary"]
        self.assertEqual(1800.0, summary["total_receivable"])
        self.assertEqual(1500.0, summary["total_received"])
        self.assertEqual(300.0, summary["total_outstanding"])
        self.assertEqual(1000.0, summary["net_burden"])
        self.assertAlmostEqual(83.33, summary["collection_rate"], places=2)

        dashboard_response = self.client.get(
            f"/api/operations-dashboard?record_month=2024-01-01&community_id={self.community_id}"
        )
        self.assertEqual(200, dashboard_response.status_code, dashboard_response.get_json())
        dashboard = dashboard_response.get_json()["data"]
        self.assertEqual(2500.0, dashboard["totals"]["electricity_cost"])
        self.assertEqual(1800.0, dashboard["totals"]["receivable_amount"])
        self.assertEqual(1500.0, dashboard["totals"]["received_amount"])
        self.assertEqual(1000.0, dashboard["totals"]["net_burden"])
        self.assertEqual(50.0, dashboard["communities"][0]["coverage_rate"])

        batch = db.session.get(ImportBatch, preview["batch_id"])
        self.assertEqual("confirmed", batch.status)
        repeated = self.client.post(
            "/api/income/excel/import", json={"batch_id": preview["batch_id"]}
        )
        self.assertEqual(409, repeated.status_code)


if __name__ == "__main__":
    unittest.main()
