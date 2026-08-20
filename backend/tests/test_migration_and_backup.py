import importlib.util
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MIGRATION = load_module(
    "v2_foundation_migration",
    BACKEND_DIR / "migrations" / "20260819_v2_foundation.py",
)
PILOT_MIGRATION = load_module(
    "v3_pilot_domain_migration",
    BACKEND_DIR / "migrations" / "20260819_v3_pilot_domain.py",
)
RECOVERY_LEDGER_MIGRATION = load_module(
    "v4_recovery_ledger_integrity_migration",
    BACKEND_DIR / "migrations" / "20260819_v4_recovery_ledger_integrity.py",
)
BACKUP = load_module(
    "verified_backup_script",
    BACKEND_DIR / "scripts" / "backup_database.py",
)


class MigrationAndBackupTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.database_path = self.root / "legacy.sqlite3"
        self.database_url = f"sqlite:///{self.database_path.as_posix()}"
        self.engine = None
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.executescript(
                """
                CREATE TABLE communities (
                    id INTEGER PRIMARY KEY, name VARCHAR(100), area FLOAT
                );
                CREATE TABLE meters (
                    id INTEGER PRIMARY KEY, meter_no VARCHAR(50), community_id INTEGER,
                    meter_type VARCHAR(50), location VARCHAR(200), description VARCHAR(500),
                    is_active BOOLEAN, function_tags VARCHAR(200), area_tag VARCHAR(100),
                    control_mode VARCHAR(50), cost_attribute VARCHAR(50),
                    importance_level VARCHAR(20), responsible_person VARCHAR(50),
                    maintenance_cycle VARCHAR(50), created_at DATETIME, updated_at DATETIME
                );
                CREATE TABLE power_records (
                    id INTEGER PRIMARY KEY, meter_id INTEGER, record_date DATE,
                    consumption FLOAT, amount FLOAT, peak_consumption FLOAT,
                    valley_consumption FLOAT, import_batch VARCHAR(100), created_at DATETIME
                );
                CREATE TABLE income_records (
                    id INTEGER PRIMARY KEY, community_id INTEGER, record_date DATE,
                    income_type VARCHAR(50), amount FLOAT, meter_id INTEGER,
                    consumption FLOAT, unit_price FLOAT, customer_name VARCHAR(100),
                    description VARCHAR(500), created_at DATETIME, updated_at DATETIME
                );
                INSERT INTO communities VALUES (1, '迁移测试小区', 10000);
                INSERT INTO meters (
                    id, meter_no, community_id, meter_type, is_active, created_at, updated_at
                ) VALUES (1, 'LEGACY-001', 1, '公共照明', 1, '2026-01-01', '2026-01-01');
                INSERT INTO power_records (
                    id, meter_id, record_date, consumption, amount, import_batch, created_at
                ) VALUES (1, 1, '2026-06-01', 1000, 600, 'legacy', '2026-06-30');
                INSERT INTO income_records (
                    id, community_id, record_date, income_type, amount, created_at, updated_at
                ) VALUES (1, 1, '2026-06-01', '商铺用电', 300, '2026-06-30', '2026-06-30');
                """
            )
            connection.commit()

    def tearDown(self):
        if self.engine is not None:
            self.engine.dispose()
        self.temporary_directory.cleanup()

    def test_migration_is_backed_up_additive_backfilled_and_idempotent(self):
        pre_migration_backup = MIGRATION.backup_sqlite(self.database_url)
        self.assertTrue(pre_migration_backup.is_file())
        with closing(sqlite3.connect(pre_migration_backup)) as connection:
            self.assertEqual("ok", connection.execute("PRAGMA integrity_check").fetchone()[0])
            self.assertEqual(300, connection.execute("SELECT amount FROM income_records").fetchone()[0])

        engine = create_engine(self.database_url)
        self.engine = engine
        plan = MIGRATION.build_plan(engine)
        self.assertTrue(any("meter_role" in item for item in plan))
        MIGRATION.apply_migration(engine)
        MIGRATION.apply_migration(engine)
        pilot_plan = PILOT_MIGRATION.build_plan(engine)
        self.assertTrue(any("logical_lines" in item for item in pilot_plan))
        PILOT_MIGRATION.apply_migration(engine)
        PILOT_MIGRATION.apply_migration(engine)
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO recovery_customers("
                "id, community_id, settlement_meter_id, customer_code, customer_name, "
                "customer_type, is_active, created_at, updated_at) VALUES ("
                "1, 1, 1, 'MIG-C-01', '迁移用户', '商户', 1, :now, :now)"
            ), {"now": "2026-08-01 00:00:00"})
            connection.execute(text(
                "INSERT INTO customer_receivables("
                "id, customer_id, record_month, amount, created_by, created_at, updated_at) "
                "VALUES (1, 1, '2026-08-01', 123.455, 'legacy', :now, :now)"
            ), {"now": "2026-08-01 00:00:00"})
            connection.execute(text(
                "INSERT INTO receivable_payments("
                "id, receivable_id, payment_date, amount, recorded_by, created_at) "
                "VALUES (1, 1, '2026-08-10', 23.455, 'legacy', :now)"
            ), {"now": "2026-08-10 00:00:00"})
        recovery_plan = RECOVERY_LEDGER_MIGRATION.build_plan(engine)
        self.assertTrue(any("BACKFILL" in item for item in recovery_plan))
        RECOVERY_LEDGER_MIGRATION.apply_migration(engine)
        RECOVERY_LEDGER_MIGRATION.apply_migration(engine)

        schema = inspect(engine)
        meter_columns = {item["name"] for item in schema.get_columns("meters")}
        power_columns = {item["name"] for item in schema.get_columns("power_records")}
        income_columns = {item["name"] for item in schema.get_columns("income_records")}
        self.assertTrue({"meter_role", "parent_meter_id", "circuit_name", "equipment_name"} <= meter_columns)
        self.assertTrue({"quality_status", "revision_no", "updated_at"} <= power_columns)
        self.assertTrue({"receivable_amount", "received_amount", "revision_no"} <= income_columns)
        self.assertIn("data_revisions", schema.get_table_names())
        self.assertTrue(PILOT_MIGRATION.PILOT_TABLES <= set(schema.get_table_names()))
        receivable_columns = {
            item["name"] for item in schema.get_columns("customer_receivables")
        }
        payment_columns = {
            item["name"] for item in schema.get_columns("receivable_payments")
        }
        self.assertTrue({"amount_cents", "source_batch_id", "source_row_id"} <= receivable_columns)
        self.assertTrue({
            "amount_cents", "reversed_at", "reversed_by", "reversal_reason",
            "reversal_reference", "source_batch_id", "source_row_id",
        } <= payment_columns)

        with engine.connect() as connection:
            income = connection.execute(text(
                "SELECT receivable_amount, received_amount, recovery_status, revision_no "
                "FROM income_records WHERE id=1"
            )).one()
            power = connection.execute(text(
                "SELECT quality_status, meter_multiplier, revision_no, updated_at "
                "FROM power_records WHERE id=1"
            )).one()
            versions = connection.execute(text(
                "SELECT COUNT(*) FROM schema_migrations WHERE version=:version"
            ), {"version": MIGRATION.VERSION}).scalar_one()
            pilot_versions = connection.execute(text(
                "SELECT COUNT(*) FROM schema_migrations WHERE version=:version"
            ), {"version": PILOT_MIGRATION.VERSION}).scalar_one()
            recovery_versions = connection.execute(text(
                "SELECT COUNT(*) FROM schema_migrations WHERE version=:version"
            ), {"version": RECOVERY_LEDGER_MIGRATION.VERSION}).scalar_one()
            cent_values = connection.execute(text(
                "SELECT r.amount_cents, p.amount_cents "
                "FROM customer_receivables r JOIN receivable_payments p "
                "ON p.receivable_id=r.id WHERE r.id=1"
            )).one()
        self.assertEqual((300, 300, "已收", 0), tuple(income))
        self.assertEqual("legacy_unverified", power.quality_status)
        self.assertEqual(1, power.meter_multiplier)
        self.assertEqual(0, power.revision_no)
        self.assertIsNotNone(power.updated_at)
        self.assertEqual(1, versions)
        self.assertEqual(1, pilot_versions)
        self.assertEqual(1, recovery_versions)
        self.assertEqual((12346, 2346), tuple(cent_values))
        engine.dispose()
        self.engine = None

        backup_dir = self.root / "verified_backups"
        destination, manifest_path, manifest = BACKUP.create_backup(
            self.database_url, backup_dir
        )
        self.assertTrue(destination.is_file())
        self.assertTrue(manifest_path.is_file())
        self.assertEqual("ok", manifest["integrity_check"])
        self.assertEqual(1, manifest["table_counts"]["power_records"])
        self.assertEqual(manifest, json.loads(manifest_path.read_text(encoding="utf-8")))

    def test_empty_database_gets_complete_schema(self):
        empty_path = self.root / "empty.sqlite3"
        empty_url = f"sqlite:///{empty_path.as_posix()}"
        engine = create_engine(empty_url)
        try:
            plan = MIGRATION.build_plan(engine)
            self.assertIn("complete v2 schema", plan[0])
            MIGRATION.apply_migration(engine)
            PILOT_MIGRATION.apply_migration(engine)
            RECOVERY_LEDGER_MIGRATION.apply_migration(engine)
            tables = set(inspect(engine).get_table_names())
            self.assertTrue(MIGRATION.CORE_TABLES <= tables)
            self.assertTrue({"import_batches", "anomaly_events", "data_revisions", "users"} <= tables)
            self.assertTrue(PILOT_MIGRATION.PILOT_TABLES <= tables)
            self.assertIn("amount_cents", {
                item["name"]
                for item in inspect(engine).get_columns("customer_receivables")
            })
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
