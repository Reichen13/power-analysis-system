import os
import subprocess
import sys
import unittest
from pathlib import Path


REPO_DIR = Path(__file__).resolve().parents[2]


class LegacyScriptGuardTestCase(unittest.TestCase):
    def test_legacy_destructive_clis_fail_closed_without_backup_gate(self):
        cases = (
            ("migrate_to_postgresql.py", [], "已停用旧 PostgreSQL 迁移脚本"),
            ("verify_migration.py", [], "已停用旧迁移验证脚本"),
            ("clear_community_data.py", ["clear-all"], "拒绝执行"),
            ("clear_test_data.py", ["--type", "all", "--confirm"], "拒绝执行"),
        )
        environment = os.environ.copy()
        environment.pop("LEGACY_DESTRUCTIVE_BACKUP_CONFIRMED", None)
        environment["PYTHONUTF8"] = "1"

        for script_name, arguments, expected_message in cases:
            with self.subTest(script=script_name):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(REPO_DIR / "backend" / "scripts" / script_name),
                        *arguments,
                    ],
                    cwd=REPO_DIR,
                    env=environment,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=20,
                    check=False,
                )
                self.assertNotEqual(0, result.returncode)
                self.assertIn(expected_message, result.stdout)


if __name__ == "__main__":
    unittest.main()
