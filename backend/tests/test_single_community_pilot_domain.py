import json
import calendar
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
    CustomerReceivable,
    IncomeRecord,
    LogicalLine,
    Meter,
    PowerRecord,
    ReceivablePayment,
    User,
)
from config import Config
from app.services.analysis_service import AnalysisService


class SingleCommunityPilotDomainTestCase(unittest.TestCase):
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
        self.community = Community(name="试点小区", area=20000)
        db.session.add(self.community)
        db.session.flush()
        self.primary = Meter(
            meter_no="PRIMARY-001", community_id=self.community.id,
            meter_type="供电结算表", is_active=True,
        )
        self.backup = Meter(
            meter_no="BACKUP-001", community_id=self.community.id,
            meter_type="供电结算表", is_active=True,
        )
        self.settlement = Meter(
            meter_no="SETTLEMENT-001", community_id=self.community.id,
            meter_type="代收代付结算表", is_active=True,
        )
        db.session.add_all([self.primary, self.backup, self.settlement])
        db.session.flush()
        for month, primary_kwh, primary_cost in (
            (date(2026, 2, 1), 900, 540),
            (date(2026, 3, 1), 920, 552),
            (date(2026, 4, 1), 950, 570),
            (date(2026, 5, 1), 960, 576),
            (date(2026, 6, 1), 980, 588),
            (date(2026, 7, 1), 1000, 600),
        ):
            db.session.add(PowerRecord(
                meter_id=self.primary.id,
                record_date=month,
                consumption=primary_kwh,
                amount=primary_cost,
                billing_period_start=month,
                billing_period_end=date(
                    month.year, month.month, calendar.monthrange(month.year, month.month)[1]
                ),
                quality_status="valid",
            ))
            db.session.add(PowerRecord(
                meter_id=self.backup.id,
                record_date=month,
                consumption=0,
                amount=0,
                billing_period_start=month,
                billing_period_end=date(
                    month.year, month.month, calendar.monthrange(month.year, month.month)[1]
                ),
                quality_status="valid",
            ))
        db.session.add_all([
            PowerRecord(
                meter_id=self.primary.id, record_date=date(2026, 8, 1),
                consumption=700, amount=490,
                billing_period_start=date(2026, 8, 1),
                billing_period_end=date(2026, 8, 31), quality_status="valid",
            ),
            PowerRecord(
                meter_id=self.backup.id, record_date=date(2026, 8, 1),
                consumption=500, amount=350,
                billing_period_start=date(2026, 8, 1),
                billing_period_end=date(2026, 8, 31), quality_status="valid",
            ),
            PowerRecord(
                meter_id=self.settlement.id, record_date=date(2026, 8, 1),
                consumption=1500, amount=900,
                billing_period_start=date(2026, 8, 1),
                billing_period_end=date(2026, 8, 31), quality_status="valid",
            ),
        ])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    def test_supply_group_cost_decomposition_and_no_simultaneous_inference(self):
        line_response = self.client.post("/api/field-knowledge/lines", json={
            "community_id": self.community.id,
            "code": "L-01",
            "name": "生活水泵及控制柜",
        })
        self.assertEqual(201, line_response.status_code, line_response.get_json())
        line_id = line_response.get_json()["data"]["id"]
        group_response = self.client.post("/api/field-knowledge/supply-groups", json={
            "logical_line_id": line_id,
            "code": "SG-01",
            "name": "1号配电房主备供",
            "primary_meter_id": self.primary.id,
            "backup_meter_id": self.backup.id,
            "mutual_exclusion": True,
        })
        self.assertEqual(201, group_response.status_code, group_response.get_json())
        group_id = group_response.get_json()["data"]["id"]
        for name, equipment_type, quantity in (
            ("生活泵", "水泵", 3),
            ("控制柜", "控制设备", 1),
        ):
            equipment = self.client.post("/api/field-knowledge/equipment", json={
                "logical_line_id": line_id,
                "name": name,
                "equipment_type": equipment_type,
                "quantity": quantity,
                "seasonal_pattern": "夏季用水高峰负荷较高",
                "operating_mode": "液位联动，轮换运行",
            })
            self.assertEqual(201, equipment.status_code, equipment.get_json())
        switched = self.client.post("/api/field-knowledge/switch-events", json={
            "supply_group_id": group_id,
            "switched_at": "2026-08-16T09:30:00",
            "from_meter_id": self.primary.id,
            "to_meter_id": self.backup.id,
            "reason": "主供检修，切换至备供",
            "evidence_reference": "巡检单-WX-20260816",
        })
        self.assertEqual(201, switched.status_code, switched.get_json())

        analysis_response = self.client.get(
            f"/api/pilot-analysis/cost-variance?community_id={self.community.id}&record_month=2026-08-01"
        )
        self.assertEqual(200, analysis_response.status_code, analysis_response.get_json())
        data = analysis_response.get_json()["data"]
        self.assertEqual(1, len(data["lines"]))
        row = data["lines"][0]
        self.assertEqual(1200, row["current"]["consumption_kwh"])
        self.assertEqual(840, row["current"]["electricity_cost"])
        self.assertEqual(240, row["variance"]["cost_change"])
        self.assertEqual(120, row["variance"]["consumption_effect"])
        self.assertEqual(120, row["variance"]["effective_rate_effect"])
        self.assertEqual(0, row["variance"]["billing_period_effect"])
        self.assertIsNone(row["variance"]["switch_effect"])
        self.assertIn("不能证明两路同时运行", row["switch_context"]["monthly_interpretation"])
        self.assertEqual(2, len(row["equipment"]))
        monthly_report = AnalysisService.get_community_monthly_report(
            self.community.id, "2026-07-01", "2026-08-01"
        )
        group_row = next(
            item for item in monthly_report["rows"]
            if item["source_type"] == "supply_group"
        )
        self.assertEqual(
            {"PRIMARY-001", "BACKUP-001"}, set(group_row["physical_meters"])
        )
        self.assertIn("仅按已登记供电组合", monthly_report["grouping_policy"])
        dashboard = self.client.get(
            f"/api/operations-dashboard?community_id={self.community.id}&record_month=2026-08-01"
        ).get_json()["data"]["communities"][0]
        self.assertEqual(1740, dashboard["electricity_cost"])
        self.assertEqual("supply_boundary_and_standalone", dashboard["cost_scope"])
        self.assertEqual(1, dashboard["unmapped_active_meter_count"])
        self.assertEqual("partial", dashboard["line_mapping_status"])
        self.assertEqual(1, dashboard["previous_missing_meter_count"])
        self.assertIsNone(dashboard["cost_mom_pct"])
        self.assertEqual("insufficient_baseline", dashboard["cost_comparison_status"])
        self.assertGreaterEqual(dashboard["quality_issue_count"], 1)

        scan = self.client.post("/api/anomaly-events/scan", json={
            "community_id": self.community.id,
            "record_month": "2026-08-01",
        })
        self.assertEqual(200, scan.status_code, scan.get_json())
        physical_events = [
            item for item in scan.get_json()["data"]["events"]
            if item.get("source_type") == "physical_meter"
            and item["meter_no"] in {"PRIMARY-001", "BACKUP-001"}
        ]
        self.assertEqual([], physical_events)
        self.assertEqual(
            0,
            scan.get_json()["data"]["ineligible"]["supply_group_aggregate_required"],
        )
        self.assertEqual(1, scan.get_json()["data"]["supply_group_scan"]["evaluated_normal"])
        self.assertEqual(2, scan.get_json()["data"]["supply_group_scan"]["deferred_member_records"])

    def test_cost_variance_reconciles_non_decomposable_lines(self):
        explained_meter = Meter(
            meter_no="RECONCILE-EXPLAINED",
            community_id=self.community.id,
            meter_type="公共用电",
            is_active=True,
        )
        unexplained_meter = Meter(
            meter_no="RECONCILE-UNEXPLAINED",
            community_id=self.community.id,
            meter_type="消防设备",
            is_active=True,
        )
        db.session.add_all([explained_meter, unexplained_meter])
        db.session.flush()
        explained_line = LogicalLine(
            community_id=self.community.id,
            code="L-RECONCILE-01",
            name="可完整拆解线路",
            standalone_meter_id=explained_meter.id,
        )
        unexplained_line = LogicalLine(
            community_id=self.community.id,
            code="L-RECONCILE-02",
            name="基期或本期零电量线路",
            standalone_meter_id=unexplained_meter.id,
        )
        db.session.add_all([explained_line, unexplained_line])
        db.session.flush()
        db.session.add_all([
            PowerRecord(
                meter_id=explained_meter.id,
                record_date=date(2026, 6, 1),
                consumption=1000,
                amount=600,
                billing_period_start=date(2026, 6, 1),
                billing_period_end=date(2026, 6, 30),
                quality_status="valid",
            ),
            PowerRecord(
                meter_id=explained_meter.id,
                record_date=date(2026, 7, 1),
                consumption=1200,
                amount=840,
                billing_period_start=date(2026, 7, 1),
                billing_period_end=date(2026, 7, 31),
                quality_status="valid",
            ),
            PowerRecord(
                meter_id=unexplained_meter.id,
                record_date=date(2026, 6, 1),
                consumption=1000,
                amount=612.25,
                billing_period_start=date(2026, 6, 1),
                billing_period_end=date(2026, 6, 30),
                quality_status="valid",
            ),
            PowerRecord(
                meter_id=unexplained_meter.id,
                record_date=date(2026, 7, 1),
                consumption=0,
                amount=0,
                billing_period_start=date(2026, 7, 1),
                billing_period_end=date(2026, 7, 31),
                quality_status="valid",
            ),
        ])
        db.session.commit()

        response = self.client.get(
            f"/api/pilot-analysis/cost-variance?community_id={self.community.id}&record_month=2026-07-01"
        )
        self.assertEqual(200, response.status_code, response.get_json())
        totals = response.get_json()["data"]["totals"]
        self.assertEqual(-372.25, totals["cost_change"])
        self.assertEqual(240, totals["explained_effect_total"])
        self.assertEqual(-612.25, totals["unexplained_cost_change"])
        self.assertEqual(0, totals["rounding_residual"])
        self.assertEqual(-372.25, totals["reconciled_cost_change"])
        self.assertAlmostEqual(
            totals["cost_change"],
            totals["consumption_effect"]
            + totals["effective_rate_effect"]
            + totals["billing_period_effect"]
            + totals["unexplained_cost_change"]
            + totals["rounding_residual"],
            places=2,
        )
        self.assertEqual(1, totals["non_decomposable_line_count"])
        self.assertEqual(1, len(totals["non_decomposable_lines"]))
        unresolved = totals["non_decomposable_lines"][0]
        self.assertEqual(unexplained_line.id, unresolved["logical_line_id"])
        self.assertEqual("L-RECONCILE-02", unresolved["line_code"])
        self.assertEqual(-612.25, unresolved["cost_change"])
        self.assertIn("零", "".join(unresolved["reasons"]))

    def test_supply_group_anomaly_uses_aggregate_and_does_not_infer_simultaneous_operation(self):
        line = self.client.post("/api/field-knowledge/lines", json={
            "community_id": self.community.id,
            "code": "L-GROUP-SCAN",
            "name": "二次供水泵组",
        }).get_json()["data"]
        group = self.client.post("/api/field-knowledge/supply-groups", json={
            "logical_line_id": line["id"],
            "code": "SG-SCAN",
            "name": "二次供水主备供",
            "primary_meter_id": self.primary.id,
            "backup_meter_id": self.backup.id,
            "mutual_exclusion": True,
        }).get_json()["data"]
        equipment = self.client.post("/api/field-knowledge/equipment", json={
            "logical_line_id": line["id"],
            "name": "生活水泵",
            "equipment_type": "水泵",
            "quantity": 3,
            "seasonal_pattern": "夏季用水高峰负荷可能上升",
            "operating_mode": "液位联动、轮换运行",
        })
        self.assertEqual(201, equipment.status_code, equipment.get_json())

        primary_august = PowerRecord.query.filter_by(
            meter_id=self.primary.id, record_date=date(2026, 8, 1)
        ).one()
        backup_august = PowerRecord.query.filter_by(
            meter_id=self.backup.id, record_date=date(2026, 8, 1)
        ).one()
        primary_august.consumption = 1000
        primary_august.amount = 600
        backup_august.consumption = 700
        backup_august.amount = 420
        db.session.commit()

        scan = self.client.post("/api/anomaly-events/scan", json={
            "community_id": self.community.id,
            "record_month": "2026-08-01",
        })
        self.assertEqual(200, scan.status_code, scan.get_json())
        payload = scan.get_json()["data"]
        group_events = [
            item for item in payload["events"]
            if item.get("source_type") == "supply_group"
        ]
        self.assertEqual(
            {"sudden_increase", "supply_switch_context"},
            {item["anomaly_type"] for item in group_events},
        )
        sudden = next(item for item in group_events if item["anomaly_type"] == "sudden_increase")
        self.assertEqual(group["id"], sudden["supply_group_id"])
        self.assertEqual("二次供水主备供", sudden["source_display_name"])
        self.assertEqual(1700, sudden["evidence"]["current_consumption_kwh"])
        self.assertEqual(1000, sudden["evidence"]["previous_consumption_kwh"])
        self.assertEqual(2, len(sudden["evidence"]["member_records"]))
        self.assertEqual("二次供水泵组", sudden["evidence"]["logical_line"]["name"])
        self.assertEqual("生活水泵", sudden["evidence"]["equipment"][0]["name"])
        self.assertEqual(
            "dual_positive_without_recorded_switch",
            sudden["evidence"]["switch_context"]["status"],
        )
        self.assertIn(
            "不能据此推断同时运行",
            sudden["evidence"]["switch_context"]["interpretation"],
        )
        self.assertEqual(1, payload["supply_group_scan"]["evaluated_candidate"])
        self.assertEqual(1, payload["supply_group_scan"]["context_review_candidates"])
        summary = self.client.get(
            f"/api/anomaly-events/summary?community_id={self.community.id}&record_month=2026-08-01"
        ).get_json()["data"]
        self.assertEqual(0, summary["ineligible"])
        self.assertEqual(1, summary["context_review"])

        repeated = self.client.post("/api/anomaly-events/scan", json={
            "community_id": self.community.id,
            "record_month": "2026-08-01",
        }).get_json()["data"]
        self.assertEqual(0, repeated["created_events"])
        self.assertEqual(2, repeated["existing_events"])

    def test_multiple_users_internal_readings_and_multiple_payments(self):
        customers = []
        for code, name, internal_no in (
            ("C-01", "便利店", "INTERNAL-001"),
            ("C-02", "洗衣房", "INTERNAL-002"),
        ):
            response = self.client.post("/api/recovery-ledger/customers", json={
                "community_id": self.community.id,
                "settlement_meter_id": self.settlement.id,
                "customer_code": code,
                "customer_name": name,
                "customer_type": "商户",
            })
            self.assertEqual(201, response.status_code, response.get_json())
            customer = response.get_json()["data"]
            meter = self.client.post(
                f"/api/recovery-ledger/customers/{customer['id']}/meters",
                json={"meter_no": internal_no, "multiplier": 1},
            )
            self.assertEqual(201, meter.status_code, meter.get_json())
            customers.append((customer, meter.get_json()["data"]))

        for (_, meter), consumption in zip(customers, (600, 700)):
            reading = self.client.post("/api/recovery-ledger/readings", json={
                "customer_meter_id": meter["id"],
                "record_month": "2026-08-01",
                "previous_reading": 1000,
                "current_reading": 1000 + consumption,
                "reading_date": "2026-08-31",
            })
            self.assertEqual(201, reading.status_code, reading.get_json())

        receivable_ids = []
        for (customer, _), consumption in zip(customers, (600, 700)):
            response = self.client.post("/api/recovery-ledger/receivables", json={
                "customer_id": customer["id"],
                "record_month": "2026-08-01",
                "unit_price": 0.7,
            })
            self.assertEqual(201, response.status_code, response.get_json())
            self.assertAlmostEqual(
                consumption * 0.7,
                response.get_json()["data"]["receivable_amount"],
                places=2,
            )
            receivable_ids.append(response.get_json()["data"]["id"])

        for amount, reference in ((200, "PAY-1"), (100, "PAY-2")):
            payment = self.client.post(
                f"/api/recovery-ledger/receivables/{receivable_ids[0]}/payments",
                json={
                    "payment_date": "2026-08-20",
                    "amount": amount,
                    "reference": reference,
                },
            )
            self.assertEqual(201, payment.status_code, payment.get_json())
        paid_second = self.client.post(
            f"/api/recovery-ledger/receivables/{receivable_ids[1]}/payments",
            json={"payment_date": "2026-08-25", "amount": 490, "reference": "PAY-3"},
        )
        self.assertEqual(201, paid_second.status_code, paid_second.get_json())

        overview = self.client.get(
            f"/api/recovery-ledger/overview?community_id={self.community.id}&record_month=2026-08-01"
        )
        self.assertEqual(200, overview.status_code, overview.get_json())
        data = overview.get_json()["data"]
        totals = data["totals"]
        self.assertEqual(1500, totals["supply_consumption_kwh"])
        self.assertEqual(1300, totals["internal_consumption_kwh"])
        self.assertEqual(200, totals["unexplained_gap_kwh"])
        self.assertEqual(910, totals["receivable_amount"])
        self.assertEqual(790, totals["received_amount"])
        self.assertEqual(120, totals["outstanding_amount"])
        self.assertEqual(110, totals["property_net_burden"])
        self.assertEqual(1, len(data["settlement_meters"]))
        self.assertEqual(2, ReceivablePayment.query.filter_by(
            receivable_id=receivable_ids[0]
        ).count())
        self.assertEqual("部分回款", db.session.get(
            CustomerReceivable, receivable_ids[0]
        ).recovery_status)
        self.assertIn("不直接等同漏电或偷电", data["definitions"]["unexplained_gap"])

        # 整月迁移期间若新旧台账同时存在，不能相加造成重复统计，也不能静默忽略。
        db.session.add(IncomeRecord(
            community_id=self.community.id,
            record_date=date(2026, 8, 1),
            income_type="代收电费",
            amount=999,
            receivable_amount=999,
            received_amount=999,
        ))
        db.session.commit()
        dashboard = self.client.get(
            f"/api/operations-dashboard?community_id={self.community.id}&record_month=2026-08-01"
        ).get_json()["data"]["communities"][0]
        self.assertEqual(910, dashboard["receivable_amount"])
        self.assertEqual(790, dashboard["received_amount"])
        self.assertTrue(dashboard["recovery_source_conflict"])
        self.assertEqual(
            "normalized_customer_ledger_legacy_ignored",
            dashboard["recovery_source"],
        )


class ProjectManagerScopedAccessTestCase(unittest.TestCase):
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
        self.community = Community(name="授权小区", area=10000)
        self.other_community = Community(name="其他小区", area=12000)
        db.session.add_all([self.community, self.other_community])
        db.session.flush()
        self.meter = Meter(
            meter_no="AUTH-001", community_id=self.community.id,
            meter_type="公共用电", is_active=True,
        )
        self.other_meter = Meter(
            meter_no="OTHER-001", community_id=self.other_community.id,
            meter_type="公共用电", is_active=True,
        )
        db.session.add_all([self.meter, self.other_meter])
        db.session.flush()
        self.fact = PowerRecord(
            meter_id=self.meter.id, record_date=date(2026, 8, 1),
            consumption=1000, amount=600, quality_status="valid",
        )
        db.session.add(self.fact)
        for username, role in (("admin", "admin"), ("energy", "energy_admin")):
            user = User(
                username=username, display_name=username, role=role, is_active=True
            )
            user.set_password(f"{username}-password-123")
            db.session.add(user)
        db.session.commit()

        admin_client = self.app.test_client()
        _, admin_csrf = self._login(admin_client, "admin")
        invalid = admin_client.post("/api/auth/users", json={
            "username": "bad-pm", "display_name": "错误项目经理",
            "role": "project_manager", "password": "bad-pm-password-123",
            "community_ids": [self.community.id, self.other_community.id],
        }, headers={"X-CSRF-Token": admin_csrf})
        self.assertEqual(400, invalid.status_code, invalid.get_json())
        created = admin_client.post("/api/auth/users", json={
            "username": "pm", "display_name": "项目经理",
            "role": "project_manager", "password": "pm-password-12345",
            "community_ids": [self.community.id],
        }, headers={"X-CSRF-Token": admin_csrf})
        self.assertEqual(201, created.status_code, created.get_json())

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()
        self.temporary_directory.cleanup()

    @staticmethod
    def _login(client, username):
        response = client.post("/api/auth/login", json={
            "username": username,
            "password": f"{username}-password-123" if username != "pm" else "pm-password-12345",
        })
        return response, response.get_json().get("data", {}).get("csrf_token")

    def test_project_manager_is_scoped_and_cannot_close_or_change_bills(self):
        client = self.app.test_client()
        login, csrf = self._login(client, "pm")
        self.assertEqual(200, login.status_code, login.get_json())
        self.assertEqual([self.community.id], login.get_json()["data"]["user"]["community_ids"])

        communities = client.get("/api/community/?page_size=100")
        self.assertEqual(200, communities.status_code)
        self.assertEqual([self.community.id], [item["id"] for item in communities.get_json()["data"]])
        self.assertEqual(403, client.get(
            f"/api/community/{self.other_community.id}"
        ).status_code)
        self.assertEqual(403, client.get(f"/api/meter/{self.other_meter.id}").status_code)

        line = client.post("/api/field-knowledge/lines", json={
            "community_id": self.community.id,
            "code": "PM-LINE", "name": "项目经理维护线路",
            "standalone_meter_id": self.meter.id,
        }, headers={"X-CSRF-Token": csrf})
        self.assertEqual(201, line.status_code, line.get_json())
        equipment = client.post("/api/field-knowledge/equipment", json={
            "logical_line_id": line.get_json()["data"]["id"],
            "name": "排风机", "equipment_type": "风机", "quantity": 2,
            "operating_mode": "时控",
        }, headers={"X-CSRF-Token": csrf})
        self.assertEqual(201, equipment.status_code, equipment.get_json())

        blocked_revision = client.post(
            f"/api/data-revisions/power-records/{self.fact.id}",
            json={"changes": {"amount": 1}, "reason": "不应允许"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(403, blocked_revision.status_code)
        blocked_recovery = client.post("/api/recovery-ledger/customers", json={}, headers={
            "X-CSRF-Token": csrf
        })
        self.assertEqual(403, blocked_recovery.status_code)
        self.assertEqual(403, client.get(
            f"/api/recovery-ledger/customers?community_id={self.community.id}"
        ).status_code)
        self.assertEqual(403, client.get(
            "/api/recovery-ledger/import/template"
        ).status_code)
        self.assertEqual(403, client.get(
            "/api/recovery-ledger/import/batches/not-a-real-batch"
        ).status_code)
        self.assertEqual(403, client.post(
            "/api/recovery-ledger/import/preview",
            headers={"X-CSRF-Token": csrf},
        ).status_code)
        self.assertEqual(403, client.post(
            "/api/recovery-ledger/import/confirm",
            json={"batch_id": "not-a-real-batch"},
            headers={"X-CSRF-Token": csrf},
        ).status_code)
        self.assertEqual(403, client.post(
            "/api/recovery-ledger/payments/1/reverse",
            json={"reason": "不应允许"},
            headers={"X-CSRF-Token": csrf},
        ).status_code)
        manager_overview = client.get(
            f"/api/recovery-ledger/overview?community_id={self.community.id}&record_month=2026-08-01"
        )
        self.assertEqual(200, manager_overview.status_code, manager_overview.get_json())
        self.assertIn("仅查看小区汇总", manager_overview.get_json()["data"]["access_scope"])
        self.assertTrue(all(
            item["customers"] == []
            for item in manager_overview.get_json()["data"]["settlement_meters"]
        ))
        blocked_scan = client.post("/api/anomaly-events/scan", json={}, headers={
            "X-CSRF-Token": csrf
        })
        self.assertEqual(403, blocked_scan.status_code)
        blocked_delete = client.delete(f"/api/meter/{self.meter.id}", headers={
            "X-CSRF-Token": csrf
        })
        self.assertEqual(403, blocked_delete.status_code)

        event = AnomalyEvent(
            event_key="pm-event", meter_id=self.meter.id,
            power_record_id=self.fact.id, record_month=date(2026, 8, 1),
            anomaly_type="sudden_increase", severity="normal", status="candidate",
            eligibility_status="eligible", rule_version="test",
            evidence_json=json.dumps({"kind": "candidate"}),
        )
        db.session.add(event)
        db.session.commit()
        investigating = client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "investigating", "note": "已到现场核对线路"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(200, investigating.status_code, investigating.get_json())
        event.status = "verified"
        db.session.commit()
        closed = client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "closed", "note": "项目经理无权关闭"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(403, closed.status_code, closed.get_json())

        energy_client = self.app.test_client()
        energy_login, energy_csrf = self._login(energy_client, "energy")
        self.assertEqual(200, energy_login.status_code)
        energy_close = energy_client.post(
            f"/api/anomaly-events/{event.id}/transition",
            json={"status": "closed", "note": "能耗管理员复核后关闭"},
            headers={"X-CSRF-Token": energy_csrf},
        )
        self.assertEqual(200, energy_close.status_code, energy_close.get_json())

    def test_open_queue_filter_excludes_dismissed_and_closed_events(self):
        for status in ("candidate", "investigating", "remediated", "dismissed", "closed"):
            db.session.add(AnomalyEvent(
                event_key=f"pm-open-filter-{status}",
                meter_id=self.meter.id,
                power_record_id=self.fact.id,
                record_month=date(2026, 8, 1),
                anomaly_type="sudden_increase",
                severity="normal",
                status=status,
                eligibility_status="eligible",
                rule_version="test",
                evidence_json=json.dumps({"kind": status}),
            ))
        db.session.commit()

        client = self.app.test_client()
        login, _ = self._login(client, "pm")
        self.assertEqual(200, login.status_code, login.get_json())
        open_queue = client.get("/api/anomaly-events?status=open&page_size=100")
        self.assertEqual(200, open_queue.status_code, open_queue.get_json())
        self.assertEqual(3, open_queue.get_json()["pagination"]["total"])
        self.assertEqual(
            {"candidate", "investigating", "remediated"},
            {item["status"] for item in open_queue.get_json()["data"]},
        )
        all_events = client.get("/api/anomaly-events?page_size=100")
        self.assertEqual(200, all_events.status_code, all_events.get_json())
        self.assertEqual(5, all_events.get_json()["pagination"]["total"])


if __name__ == "__main__":
    unittest.main()
