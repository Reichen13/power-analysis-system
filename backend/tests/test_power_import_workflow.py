import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from app.models import Community, ImportBatch, ImportRow, Meter, PowerRecord
from app.services.import_service import ExcelImportService
from config import Config


class PowerImportWorkflowTestCase(unittest.TestCase):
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

    @staticmethod
    def _template_bytes():
        return ExcelImportService.export_template_to_bytes()

    def _preview(self, payload=None, filename="template.xlsx", community_name=None):
        workbook = payload if payload is not None else self._template_bytes()
        form = {"file": (io.BytesIO(workbook), filename)}
        if community_name:
            form["community_name"] = community_name
        return self.client.post(
            "/api/analysis/import/preview",
            data=form,
            content_type="multipart/form-data",
        )

    def test_standard_template_round_trip_uses_data_sheet(self):
        result = ExcelImportService.parse_excel(io.BytesIO(self._template_bytes()), sheet_name="auto")

        self.assertTrue(result["success"], result)
        self.assertEqual(4, len(result["data"]))
        self.assertEqual("用电数据", result["preview"]["source_sheet"])
        self.assertEqual(
            ["3203006241468", "3203006241469", "3203006241472", "3203006241473"],
            result["data"]["电表编号"].tolist(),
        )
        self.assertEqual(
            ["2024-01-01"] * 4,
            result["data"]["记录日期"].dt.strftime("%Y-%m-%d").tolist(),
        )
        self.assertEqual([2, 3, 4, 5], result["data"]["源行号"].tolist())

    def test_preview_and_confirm_are_batch_owned_and_audited(self):
        preview_response = self._preview()
        self.assertEqual(200, preview_response.status_code, preview_response.get_json())
        preview = preview_response.get_json()

        self.assertTrue(preview["success"])
        self.assertNotIn("temp_file", preview["data"])
        self.assertEqual(4, preview["data"]["valid"])
        self.assertEqual(0, preview["data"]["invalid"])
        batch_id = preview["data"]["batch_id"]
        self.assertEqual(36, len(batch_id))
        self.assertEqual([], list(Path(self.temporary_directory.name).iterdir()))

        batch = db.session.get(ImportBatch, batch_id)
        self.assertEqual("preview_ready", batch.status)
        self.assertEqual(4, batch.total_rows)
        self.assertEqual(4, ImportRow.query.filter_by(batch_id=batch_id).count())
        self.assertEqual(64, len(batch.file_sha256))

        confirm_response = self.client.post(
            "/api/analysis/import/confirm", json={"batch_id": batch_id}
        )
        self.assertEqual(200, confirm_response.status_code, confirm_response.get_json())
        confirmed = confirm_response.get_json()
        self.assertTrue(confirmed["success"])
        self.assertEqual(4, confirmed["results"]["success"])
        self.assertEqual(4, PowerRecord.query.count())
        self.assertEqual(4, Meter.query.count())
        self.assertEqual(1, Community.query.count())
        first_fact = PowerRecord.query.order_by(PowerRecord.id).first()
        self.assertEqual(5487.34, first_fact.previous_reading)
        self.assertEqual(5576.24, first_fact.current_reading)
        self.assertEqual(1.0, first_fact.meter_multiplier)
        self.assertEqual("valid", first_fact.quality_status)
        self.assertIsNotNone(first_fact.source_row_id)
        self.assertEqual({"confirmed"}, {db.session.get(ImportBatch, batch_id).status})
        self.assertEqual(
            {"imported"},
            {row.status for row in ImportRow.query.filter_by(batch_id=batch_id).all()},
        )

        repeated_response = self.client.post(
            "/api/analysis/import/confirm", json={"batch_id": batch_id}
        )
        self.assertEqual(409, repeated_response.status_code)
        self.assertEqual(4, PowerRecord.query.count())

        status_response = self.client.get(f"/api/analysis/import/batches/{batch_id}")
        self.assertEqual(200, status_response.status_code)
        first_row = status_response.get_json()["data"]["rows"][0]
        self.assertNotIn("raw", first_row)
        self.assertEqual("power_record", first_row["target_type"])

    def test_duplicate_meter_month_rows_are_rejected_not_merged(self):
        dataframe = pd.DataFrame({
            "用户编号": ["DUP-001", "DUP-001"],
            "项目名称": ["重复测试小区", "重复测试小区"],
            "用电地址": ["配电间", "配电间"],
            "电量": [100, 20],
            "费用所属月份": ["2024-02-01", "2024-02-01"],
            "应收金额": [55, 11],
        })
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            dataframe.to_excel(writer, index=False, sheet_name="用电数据")

        preview_response = self._preview(output.getvalue(), filename="duplicate.xlsx")
        self.assertEqual(200, preview_response.status_code, preview_response.get_json())
        preview = preview_response.get_json()["data"]
        self.assertEqual(0, preview["valid"])
        self.assertEqual(2, preview["invalid"])
        self.assertTrue(all(
            "不能自动合并" in " ".join(record["errors"])
            for record in preview["records"]
        ))

        confirm_response = self.client.post(
            "/api/analysis/import/confirm", json={"batch_id": preview["batch_id"]}
        )
        self.assertEqual(400, confirm_response.status_code)
        self.assertEqual(0, PowerRecord.query.count())

    def test_legacy_temp_file_and_path_text_cannot_confirm_or_delete(self):
        sentinel = Path(self.temporary_directory.name).parent / "power-import-sentinel.txt"
        sentinel.write_text("keep", encoding="utf-8")
        try:
            response = self.client.post(
                "/api/analysis/import/confirm",
                json={
                    "records": [{"valid": True, "meter_no": "X"}],
                    "temp_file": "../power-import-sentinel.txt",
                },
            )
            self.assertEqual(400, response.status_code)
            self.assertEqual("keep", sentinel.read_text(encoding="utf-8"))
            self.assertEqual(0, PowerRecord.query.count())

            path_response = self.client.post(
                "/api/analysis/import/confirm",
                json={"batch_id": "../../power-import-sentinel.txt"},
            )
            self.assertEqual(400, path_response.status_code)
            self.assertEqual("keep", sentinel.read_text(encoding="utf-8"))
        finally:
            sentinel.unlink(missing_ok=True)

    def test_custom_csv_requires_then_accepts_explicit_mapping(self):
        csv_bytes = (
            "自定义表号,所属项目,结算月,结算度数,供电金额,设备位置\n"
            "CSV-001,CSV测试小区,202403,321.5,188.6,地下车库照明\n"
        ).encode("utf-8-sig")

        mapping_response = self._preview(csv_bytes, filename="custom.csv")
        self.assertEqual(422, mapping_response.status_code)
        mapping_payload = mapping_response.get_json()
        self.assertTrue(mapping_payload["mapping_required"])
        self.assertIn("自定义表号", mapping_payload["data"]["columns"])

        mapping = {
            "meter_no": "自定义表号",
            "community_name": "所属项目",
            "record_month": "结算月",
            "consumption": "结算度数",
            "amount": "供电金额",
            "location": "设备位置",
        }
        response = self.client.post(
            "/api/analysis/import/preview",
            data={
                "file": (io.BytesIO(csv_bytes), "custom.csv"),
                "mapping": json.dumps(mapping, ensure_ascii=False),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(200, response.status_code, response.get_json())
        preview = response.get_json()["data"]
        self.assertEqual(1, preview["valid"])
        self.assertEqual("2024-03-01", preview["records"][0]["record_date"])

        confirm = self.client.post(
            "/api/analysis/import/confirm", json={"batch_id": preview["batch_id"]}
        )
        self.assertEqual(200, confirm.status_code, confirm.get_json())
        self.assertEqual(1, PowerRecord.query.count())


if __name__ == "__main__":
    unittest.main()
