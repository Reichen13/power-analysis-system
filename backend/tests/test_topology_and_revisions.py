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
    AnomalyEvent,
    Community,
    DataRevision,
    IncomeRecord,
    Meter,
    PowerRecord,
)
from config import Config


class TopologyAndRevisionTestCase(unittest.TestCase):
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

        community = Community(name="拓扑测试小区", area=18000)
        db.session.add(community)
        db.session.flush()
        self.community_id = community.id

        parent = Meter(
            meter_no="BOUNDARY-001",
            community_id=community.id,
            meter_type="配电设备",
            meter_role="boundary",
            circuit_name="1号配电房总路",
            is_active=True,
        )
        db.session.add(parent)
        db.session.flush()
        self.parent_id = parent.id
        children = []
        for index, consumption in enumerate((600, 500), start=1):
            child = Meter(
                meter_no=f"SUB-{index:03d}",
                community_id=community.id,
                meter_type="公共照明",
                meter_role="submeter",
                parent_meter_id=parent.id,
                circuit_name=f"照明分路{index}",
                equipment_name=f"车库照明{index}区",
                is_active=True,
            )
            db.session.add(child)
            db.session.flush()
            children.append((child, consumption))

        month = date(2026, 7, 1)
        parent_record = PowerRecord(
            meter_id=parent.id,
            record_date=month,
            consumption=2000,
            amount=1200,
            quality_status="valid",
        )
        db.session.add(parent_record)
        db.session.flush()
        self.parent_record_id = parent_record.id
        for child, consumption in children:
            db.session.add(PowerRecord(
                meter_id=child.id,
                record_date=month,
                consumption=consumption,
                amount=consumption * 0.6,
                quality_status="valid",
            ))

        income = IncomeRecord(
            community_id=community.id,
            record_date=month,
            income_type="商铺用电",
            amount=300,
            receivable_amount=500,
            received_amount=300,
            recovery_status="部分回款",
        )
        db.session.add(income)
        db.session.commit()
        self.income_id = income.id

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def test_energy_balance_candidate_and_versioned_power_correction(self):
        response = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2026-07-01"},
        )
        self.assertEqual(200, response.status_code, response.get_json())
        scan = response.get_json()["data"]
        events = [
            item for item in scan["events"]
            if item["anomaly_type"] == "energy_balance_gap"
        ]
        self.assertEqual(1, len(events))
        self.assertEqual(1, scan["topology_balance"]["evaluated_candidate"])
        self.assertEqual(900, events[0]["evidence"]["unexplained_gap_kwh"])
        self.assertEqual(2, len(events[0]["evidence"]["children"]))
        event = AnomalyEvent.query.filter_by(anomaly_type="energy_balance_gap").one()
        evidence_before = event.evidence_json

        missing_evidence = self.client.post(
            f"/api/data-revisions/power-records/{self.parent_record_id}",
            json={
                "actor": "能耗主管",
                "reason": "供电账单复核后修正录入电量",
                "changes": {"consumption": 1200, "amount": 720, "quality_status": "valid"},
            },
        )
        self.assertEqual(400, missing_evidence.status_code, missing_evidence.get_json())

        invalid_period = self.client.post(
            f"/api/data-revisions/power-records/{self.parent_record_id}",
            json={
                "actor": "能耗主管",
                "reason": "计费期间只填了一端",
                "evidence_reference": "供电账单-202607-复核件-01",
                "changes": {"billing_period_start": "2026-07-01"},
            },
        )
        self.assertEqual(400, invalid_period.status_code, invalid_period.get_json())

        correction = self.client.post(
            f"/api/data-revisions/power-records/{self.parent_record_id}",
            json={
                "actor": "能耗主管",
                "reason": "供电账单复核后修正录入电量",
                "evidence_reference": "供电账单-202607-复核件-01",
                "changes": {"consumption": 1200, "amount": 720, "quality_status": "valid"},
            },
        )
        self.assertEqual(200, correction.status_code, correction.get_json())
        self.assertEqual(1, correction.get_json()["data"]["revision_no"])
        self.assertEqual(
            "供电账单-202607-复核件-01",
            correction.get_json()["revision"]["evidence_reference"],
        )
        self.assertEqual(1, DataRevision.query.filter_by(resource_type="power_record").count())

        db.session.refresh(event)
        self.assertEqual(evidence_before, event.evidence_json)
        event_detail = self.client.get(f"/api/anomaly-events/{event.id}").get_json()["data"]
        self.assertEqual(1200, event_detail["fact"]["consumption"])
        self.assertEqual(2000, event_detail["evidence"]["parent_consumption_kwh"])
        self.assertEqual(1, len(event_detail["fact_revisions"]))
        self.assertEqual(
            "供电账单-202607-复核件-01",
            event_detail["fact_revisions"][0]["evidence_reference"],
        )

        rescanned = self.client.post(
            "/api/anomaly-events/scan",
            json={"community_id": self.community_id, "record_month": "2026-07-01"},
        ).get_json()["data"]
        self.assertEqual(0, rescanned["created_events"])
        self.assertEqual(1, rescanned["topology_balance"]["evaluated_normal"])

    def test_income_correction_retains_old_and_new_values(self):
        corrected = self.client.put(
            f"/api/income/{self.income_id}",
            json={
                "community_id": self.community_id,
                "record_date": "2026-07-01",
                "income_type": "商铺用电",
                "receivable_amount": 500,
                "received_amount": 450,
                "correction_actor": "收费主管",
                "correction_reason": "银行回款流水复核",
            },
        )
        self.assertEqual(200, corrected.status_code, corrected.get_json())
        data = corrected.get_json()["data"]
        self.assertEqual(450, data["received_amount"])
        self.assertEqual(450, data["amount"])
        self.assertEqual(1, data["revision_no"])
        revision = DataRevision.query.filter_by(resource_type="income_record").one()
        self.assertEqual(300, revision.to_dict()["before"]["received_amount"])
        self.assertEqual(450, revision.to_dict()["after"]["received_amount"])

        history = self.client.get(
            f"/api/data-revisions/income_record/{self.income_id}"
        )
        self.assertEqual(200, history.status_code)
        self.assertEqual(1, len(history.get_json()["data"]))


if __name__ == "__main__":
    unittest.main()
