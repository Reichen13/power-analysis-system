import io
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db
from config import Config


class DownloadableTemplateTestCase(unittest.TestCase):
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

    def test_all_templates_have_compatible_names_and_open_as_xlsx(self):
        cases = [
            (
                "/api/analysis/import/template",
                "power-data-import-template.xlsx",
                "用电数据导入模板.xlsx",
                "用电数据",
            ),
            (
                "/api/income/excel/template",
                "legacy-recovery-import-template.xlsx",
                "代收代付导入模板.xlsx",
                "回款数据",
            ),
            (
                "/api/recovery-ledger/import/template",
                "customer-meter-reading-payment-template.xlsx",
                "用户月度抄表与回款导入模板.xlsx",
                "用户月度抄表与回款",
            ),
        ]

        for endpoint, ascii_name, display_name, first_sheet in cases:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)
                self.assertEqual(200, response.status_code)
                self.assertEqual(
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    response.mimetype,
                )
                self.assertEqual(b"PK\x03\x04", response.data[:4])

                disposition = response.headers["Content-Disposition"]
                self.assertIn(f'filename="{ascii_name}"', disposition)
                self.assertIn(
                    f"filename*=UTF-8''{quote(display_name, safe='')}",
                    disposition,
                )
                self.assertNotIn("filename=.xlsx", disposition)
                self.assertEqual("nosniff", response.headers["X-Content-Type-Options"])

                workbook = load_workbook(io.BytesIO(response.data), read_only=True)
                try:
                    self.assertEqual(first_sheet, workbook.sheetnames[0])
                    self.assertGreaterEqual(len(workbook.sheetnames), 2)
                finally:
                    workbook.close()


if __name__ == "__main__":
    unittest.main()
