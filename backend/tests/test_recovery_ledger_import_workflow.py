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
from app.models import (
    Community,
    CustomerMeter,
    CustomerMeterReading,
    CustomerReceivable,
    ImportBatch,
    Meter,
    PowerRecord,
    ReceivablePayment,
    RecoveryCustomer,
)
from app.services.recovery_ledger_import_workflow import RecoveryLedgerImportWorkflow
from config import Config


class NormalizedRecoveryLedgerImportTestCase(unittest.TestCase):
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
        self.community = Community(name="示例小区", area=10000)
        self.other_community = Community(name="其他小区", area=12000)
        db.session.add_all([self.community, self.other_community])
        db.session.flush()
        self.settlement = Meter(
            meter_no="SETTLEMENT-001",
            community_id=self.community.id,
            meter_type="代收供电结算表",
            meter_role="boundary",
            is_active=True,
        )
        self.other_meter = Meter(
            meter_no="OTHER-SETTLEMENT",
            community_id=self.other_community.id,
            meter_type="代收供电结算表",
            meter_role="boundary",
            is_active=True,
        )
        db.session.add_all([self.settlement, self.other_meter])
        db.session.flush()
        db.session.add(PowerRecord(
            meter_id=self.settlement.id,
            record_date=date(2026, 8, 1),
            consumption=1500,
            amount=900,
            quality_status="valid",
        ))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def _preview_bytes(self, content, filename="normalized-recovery.xlsx", **fields):
        data = {"file": (io.BytesIO(content), filename), **fields}
        return self.client.post(
            "/api/recovery-ledger/import/preview",
            data=data,
            content_type="multipart/form-data",
        )

    def test_standard_template_creates_two_users_readings_and_three_payments(self):
        template = RecoveryLedgerImportWorkflow.export_template_to_bytes()
        preview_response = self._preview_bytes(template)
        self.assertEqual(200, preview_response.status_code, preview_response.get_json())
        preview = preview_response.get_json()["data"]
        self.assertEqual(3, preview["valid"])
        self.assertEqual(0, preview["invalid"])
        self.assertEqual(2, preview["customer_month_groups"])
        self.assertEqual(2, preview["planned_new_customers"])
        self.assertEqual(2, preview["planned_new_internal_meters"])
        self.assertEqual(2, preview["planned_readings"])
        self.assertEqual(3, preview["planned_payments"])
        self.assertNotIn("temp_file", preview)

        confirmed = self.client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": preview["batch_id"]},
        )
        self.assertEqual(200, confirmed.status_code, confirmed.get_json())
        results = confirmed.get_json()["results"]
        self.assertEqual(2, results["customers_created"])
        self.assertEqual(2, results["internal_meters_created"])
        self.assertEqual(2, results["readings_created"])
        self.assertEqual(2, results["receivables_created"])
        self.assertEqual(3, results["payments_created"])

        self.assertEqual(2, RecoveryCustomer.query.count())
        self.assertEqual(2, CustomerMeter.query.count())
        self.assertEqual(2, CustomerMeterReading.query.count())
        self.assertEqual(2, CustomerReceivable.query.count())
        self.assertEqual(3, ReceivablePayment.query.count())
        convenience = RecoveryCustomer.query.filter_by(customer_code="C-001").one()
        receivable = CustomerReceivable.query.filter_by(
            customer_id=convenience.id, record_month=date(2026, 8, 1)
        ).one()
        self.assertEqual(42000, receivable.amount_cents)
        self.assertEqual(30000, receivable.received_amount_cents)
        self.assertEqual(2, len(receivable.payments))
        self.assertIsNotNone(receivable.source_batch_id)
        self.assertTrue(all(item.source_row_id for item in receivable.payments))

        overview = self.client.get(
            f"/api/recovery-ledger/overview?community_id={self.community.id}&record_month=2026-08-01"
        ).get_json()["data"]
        self.assertEqual(1500, overview["totals"]["supply_consumption_kwh"])
        self.assertEqual(1300, overview["totals"]["internal_consumption_kwh"])
        self.assertEqual(200, overview["totals"]["unexplained_gap_kwh"])
        self.assertEqual(910, overview["totals"]["receivable_amount"])
        self.assertEqual(790, overview["totals"]["received_amount"])
        self.assertEqual(120, overview["totals"]["outstanding_amount"])

        repeated = self.client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": preview["batch_id"]},
        )
        self.assertEqual(409, repeated.status_code)
        self.assertEqual("confirmed", db.session.get(ImportBatch, preview["batch_id"]).status)

    def test_custom_csv_requires_mapping_then_accepts_explicit_fields(self):
        csv_bytes = (
            "项目,总表,代码,对象,期间,内部表,期初,期末,应收,到账日,到账,凭证\n"
            "示例小区,SETTLEMENT-001,C-003,快递柜,2026-08,INTERNAL-003,10,110,70,2026-08-28,50,PAY-C003-01\n"
        ).encode("utf-8-sig")
        mapping_required = self._preview_bytes(csv_bytes, filename="custom.csv")
        self.assertEqual(422, mapping_required.status_code, mapping_required.get_json())
        self.assertTrue(mapping_required.get_json()["mapping_required"])
        mapping = {
            "community_name": "项目",
            "settlement_meter_no": "总表",
            "customer_code": "代码",
            "customer_name": "对象",
            "record_month": "期间",
            "internal_meter_no": "内部表",
            "previous_reading": "期初",
            "current_reading": "期末",
            "receivable_amount": "应收",
            "payment_date": "到账日",
            "payment_amount": "到账",
            "payment_reference": "凭证",
        }
        preview = self._preview_bytes(
            csv_bytes,
            filename="custom.csv",
            mapping=__import__("json").dumps(mapping, ensure_ascii=False),
        )
        self.assertEqual(200, preview.status_code, preview.get_json())
        data = preview.get_json()["data"]
        self.assertEqual(1, data["valid"])
        confirmed = self.client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": data["batch_id"]},
        )
        self.assertEqual(200, confirmed.status_code, confirmed.get_json())
        receivable = CustomerReceivable.query.one()
        self.assertEqual(7000, receivable.amount_cents)
        self.assertEqual(5000, receivable.received_amount_cents)

    def test_inconsistent_or_duplicate_rows_block_the_entire_batch(self):
        csv_bytes = (
            "小区名称,供电结算表编号,用户编码,用户名称,费用所属月份,应收金额,回款日期,本次回款金额,回款流水号\n"
            "示例小区,SETTLEMENT-001,C-004,广告位,2026-08,100,2026-08-20,40,DUP-001\n"
            "示例小区,SETTLEMENT-001,C-004,广告位,2026-08,120,2026-08-21,40,DUP-001\n"
        ).encode("utf-8-sig")
        preview = self._preview_bytes(csv_bytes, filename="conflict.csv")
        self.assertEqual(200, preview.status_code, preview.get_json())
        data = preview.get_json()["data"]
        self.assertEqual(0, data["valid"])
        self.assertEqual(2, data["invalid"])
        messages = "；".join(
            message
            for item in data["records"]
            for message in item["errors"]
        )
        self.assertIn("应收金额不一致", messages)
        self.assertIn("回款流水/单据号重复", messages)
        blocked = self.client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": data["batch_id"]},
        )
        self.assertEqual(409, blocked.status_code)
        self.assertEqual(0, RecoveryCustomer.query.count())
        self.assertEqual(0, CustomerReceivable.query.count())

    def test_payment_reversal_preserves_history_and_allows_corrected_entry(self):
        template = RecoveryLedgerImportWorkflow.export_template_to_bytes()
        preview = self._preview_bytes(template).get_json()["data"]
        self.client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": preview["batch_id"]},
        )
        payment = ReceivablePayment.query.filter_by(reference="PAY-001").one()
        reversed_response = self.client.post(
            f"/api/recovery-ledger/payments/{payment.id}/reverse",
            json={"reason": "银行流水登记金额有误", "reference": "REV-001"},
        )
        self.assertEqual(200, reversed_response.status_code, reversed_response.get_json())
        self.assertEqual("reversed", reversed_response.get_json()["data"]["status"])
        db.session.refresh(payment)
        self.assertEqual("银行流水登记金额有误", payment.reversal_reason)
        self.assertEqual(10000, payment.receivable.received_amount_cents)

        corrected = self.client.post(
            f"/api/recovery-ledger/receivables/{payment.receivable_id}/payments",
            json={
                "payment_date": "2026-08-20",
                "amount": "200.01",
                "reference": "PAY-001",
                "notes": "冲销后重新登记",
            },
        )
        self.assertEqual(201, corrected.status_code, corrected.get_json())
        self.assertEqual(20001, corrected.get_json()["data"]["amount_cents"])
        self.assertEqual(30001, payment.receivable.received_amount_cents)
        self.assertEqual(4, ReceivablePayment.query.count())
        self.assertEqual(1, ReceivablePayment.query.filter(
            ReceivablePayment.reversed_at.is_not(None)
        ).count())


if __name__ == "__main__":
    unittest.main()
