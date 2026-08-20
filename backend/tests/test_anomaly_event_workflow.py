import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from dateutil.relativedelta import relativedelta

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import AnomalyEvent, AnomalyEventHistory, Community, Meter, PowerRecord
from config import Config


class AnomalyEventWorkflowTestCase(unittest.TestCase):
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

        community = Community(name="异常测试小区", area=20000)
        db.session.add(community)
        db.session.flush()
        self.community_id = community.id
        meters = []
        for index in range(4):
            meter = Meter(
                meter_no=f"LIGHT-{index + 1:03d}",
                community_id=community.id,
                meter_type="公共照明",
                location=f"照明回路{index + 1}",
                is_active=True,
            )
            db.session.add(meter)
            db.session.flush()
            meters.append(meter)
        start_month = date(2024, 1, 1)
        for month_offset in range(7):
            month = start_month + relativedelta(months=month_offset)
            for meter_index, meter in enumerate(meters):
                consumption = 200 if meter_index == 0 and month_offset == 6 else 100
                db.session.add(PowerRecord(
                    meter_id=meter.id,
                    record_date=month,
                    consumption=consumption,
                    amount=consumption * 0.6,
                    quality_status="valid",
                    import_batch=f"batch-{month_offset}",
                ))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def test_scan_is_idempotent_explainable_and_requires_field_evidence(self):
        scan_response = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2024-07-01"},
        )
        self.assertEqual(200, scan_response.status_code, scan_response.get_json())
        scan = scan_response.get_json()["data"]
        self.assertEqual(2, scan["created_events"])
        self.assertIn("排查候选", scan["boundary"])
        self.assertEqual(
            {"sudden_increase", "peer_deviation"},
            {event["anomaly_type"] for event in scan["events"]},
        )
        self.assertTrue(all(event["rule_version"] for event in scan["events"]))
        self.assertTrue(all(event["hypotheses"] for event in scan["events"]))
        self.assertTrue(all(event["suggested_checks"] for event in scan["events"]))

        repeated = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2024-07-01"},
        )
        self.assertEqual(0, repeated.get_json()["data"]["created_events"])
        self.assertEqual(2, repeated.get_json()["data"]["existing_events"])
        self.assertEqual(2, AnomalyEvent.query.count())

        event = AnomalyEvent.query.filter_by(anomaly_type="sudden_increase").one()
        evidence_before = event.evidence_json
        missing_actor = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "assigned", "assigned_to": "张师傅"},
        )
        self.assertEqual(400, missing_actor.status_code)

        assigned = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={
                "status": "assigned",
                "assigned_to": "张师傅",
                "due_date": "2024-07-10",
                "actor": "能耗主管",
            },
        )
        self.assertEqual(200, assigned.status_code, assigned.get_json())
        investigating = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={
                "status": "investigating",
                "actor": "张师傅",
                "inspection_notes": "已核对账单，准备检查照明时控和支路",
            },
        )
        self.assertEqual(200, investigating.status_code)
        invalid_remediation = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "remediated", "actor": "张师傅", "note": "已处理"},
        )
        self.assertEqual(400, invalid_remediation.status_code)
        remediated = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={
                "status": "remediated",
                "actor": "张师傅",
                "note": "现场照片和时控记录已归档",
                "action_taken": "修正照明时控参数并登记新增支路",
            },
        )
        self.assertEqual(200, remediated.status_code)
        invalid_verification = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={
                "status": "verified",
                "actor": "能耗主管",
                "note": "有结果但缺少验证方法和证据编号",
                "verification_result": "次月读数已下降",
                "verified_month": "2024-08-01",
            },
        )
        self.assertEqual(400, invalid_verification.status_code)
        verified = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={
                "status": "verified",
                "actor": "能耗主管",
                "note": "次月用电恢复到同类范围",
                "verification_result": "2024-08用电为108kWh，整改效果已复核",
                "verified_month": "2024-08-01",
                "verification_method": "整改前后同一电表自然月电量对比，未做天气归一化",
                "evidence_reference": "物业档案/异常事件-001/现场照片与抄表记录",
                "verified_reduction_kwh": 92,
                "verified_reduction_amount": 55.2,
                "confirmed_cause_category": "management",
                "confirmed_cause_detail": "时控参数设置不当",
            },
        )
        self.assertEqual(200, verified.status_code, verified.get_json())
        closed = self.client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "closed", "actor": "能耗主管", "note": "证据完整，关闭事件"},
        )
        self.assertEqual(200, closed.status_code)

        db.session.refresh(event)
        self.assertEqual("closed", event.status)
        self.assertEqual("物业档案/异常事件-001/现场照片与抄表记录", event.evidence_reference)
        self.assertEqual(92, event.verified_reduction_kwh)
        self.assertEqual(55.2, event.verified_reduction_amount)
        self.assertEqual(evidence_before, event.evidence_json)
        self.assertEqual(6, AnomalyEventHistory.query.filter_by(event_id=event.id).count())

        summary = self.client.get(
            f"/api/anomaly-events/summary?community_id={self.community_id}&record_month=2024-07-01"
        )
        self.assertEqual(200, summary.status_code)
        self.assertEqual(2, summary.get_json()["data"]["total"])

    def test_zero_consumption_is_a_quality_candidate_even_when_marked_valid(self):
        zero_record = PowerRecord.query.join(Meter).filter(
            Meter.meter_no == "LIGHT-004",
            PowerRecord.record_date == date(2024, 7, 1),
        ).one()
        zero_record.consumption = 0
        zero_record.amount = 0
        zero_record.quality_status = "valid"
        db.session.commit()

        response = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2024-07-01"},
        )
        self.assertEqual(200, response.status_code, response.get_json())
        event = AnomalyEvent.query.filter_by(
            meter_id=zero_record.meter_id,
            anomaly_type="data_quality",
        ).one()
        payload = event.to_dict()
        self.assertEqual("ineligible", payload["eligibility_status"])
        self.assertTrue(payload["evidence"]["zero_consumption"])
        self.assertIn(
            "zero_consumption_requires_confirmation",
            payload["eligibility_reasons"],
        )

    def test_zero_amount_and_invalid_billing_period_are_ineligible_quality_evidence(self):
        record = PowerRecord.query.join(Meter).filter(
            Meter.meter_no == "LIGHT-004",
            PowerRecord.record_date == date(2024, 7, 1),
        ).one()
        record.amount = 0
        record.billing_period_start = date(2024, 7, 31)
        record.billing_period_end = date(2024, 7, 1)
        db.session.commit()

        response = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2024-07-01"},
        )
        self.assertEqual(200, response.status_code, response.get_json())
        event = AnomalyEvent.query.filter_by(
            meter_id=record.meter_id,
            anomaly_type="data_quality",
        ).one()
        payload = event.to_dict()
        self.assertIn("zero_amount_with_consumption", payload["eligibility_reasons"])
        self.assertIn("billing_period_end_before_start", payload["eligibility_reasons"])
        self.assertEqual(0, payload["evidence"]["current_cost"])
        self.assertEqual("2024-07-31", payload["evidence"]["billing_period_start"])
        self.assertEqual("2024-07-01", payload["evidence"]["billing_period_end"])


if __name__ == "__main__":
    unittest.main()
