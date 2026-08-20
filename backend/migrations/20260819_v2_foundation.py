"""Additive v2 foundation migration for monthly facts and recovery records.

The script is intentionally opt-in. It prints a plan by default and requires
``--apply`` before changing a database. SQLite files are backed up beside the
source database before any DDL is executed.
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import db
from app.models import (
    AnomalyEvent,
    AnomalyEventHistory,
    AuditLog,
    DataRevision,
    ImportBatch,
    ImportRow,
    User,
)
from config import Config


VERSION = "20260819_v2_foundation"
CORE_TABLES = {"communities", "meters", "power_records", "income_records"}

METER_COLUMNS = {
    "meter_role": "VARCHAR(30) DEFAULT 'standalone'",
    "parent_meter_id": "INTEGER",
    "circuit_name": "VARCHAR(120)",
    "equipment_name": "VARCHAR(200)",
}

POWER_COLUMNS = {
    "previous_reading": "FLOAT",
    "current_reading": "FLOAT",
    "meter_multiplier": "FLOAT DEFAULT 1",
    "billing_period_start": "DATE",
    "billing_period_end": "DATE",
    # 旧库行不能因新增列默认值而被误判为已核验有效；回填阶段统一标记 legacy_unverified。
    "quality_status": "VARCHAR(30)",
    "quality_notes": "TEXT",
    "source_row_id": "INTEGER",
    "source_sheet": "VARCHAR(120)",
    "source_row_number": "INTEGER",
    "revision_no": "INTEGER DEFAULT 0",
    "updated_at": "DATETIME",
}

INCOME_COLUMNS = {
    "receivable_amount": "FLOAT",
    "received_amount": "FLOAT",
    "recovery_status": "VARCHAR(30)",
    "received_date": "DATE",
    "external_reference": "VARCHAR(100)",
    "source_batch_id": "VARCHAR(36)",
    "source_row_id": "INTEGER",
    "source_sheet": "VARCHAR(120)",
    "source_row_number": "INTEGER",
    "revision_no": "INTEGER DEFAULT 0",
}

ANOMALY_EVENT_COLUMNS = {
    "evidence_reference": "TEXT",
    "verification_method": "VARCHAR(200)",
    "verified_reduction_kwh": "FLOAT",
    "verified_reduction_amount": "FLOAT",
}

INDEXES = [
    ("idx_meters_meter_role", "meters", "meter_role"),
    ("idx_meters_parent_meter_id", "meters", "parent_meter_id"),
    ("idx_meters_circuit_name", "meters", "circuit_name"),
    ("idx_power_records_quality_status", "power_records", "quality_status"),
    ("idx_power_records_source_row_id", "power_records", "source_row_id"),
    ("idx_income_records_recovery_status", "income_records", "recovery_status"),
    ("idx_income_records_source_batch_id", "income_records", "source_batch_id"),
    ("idx_income_records_source_row_id", "income_records", "source_row_id"),
    ("idx_income_records_external_reference", "income_records", "external_reference"),
]


def sqlite_path(database_url):
    prefix = "sqlite:///"
    if not database_url.startswith(prefix) or database_url.endswith(":memory:"):
        return None
    raw_path = database_url[len(prefix):]
    return Path(raw_path).expanduser().resolve()


def backup_sqlite(database_url):
    database_path = sqlite_path(database_url)
    if not database_path or not database_path.exists():
        return None
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = database_path.with_suffix(database_path.suffix + f".{timestamp}.bak")
    source = sqlite3.connect(str(database_path))
    target = sqlite3.connect(str(backup_path))
    try:
        source.backup(target)
        integrity = target.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError(f"迁移前备份完整性检查失败: {integrity}")
    finally:
        target.close()
        source.close()
    return backup_path


def missing_column_operations(engine):
    schema = inspect(engine)
    existing_tables = set(schema.get_table_names())
    operations = []
    for table_name, columns in (
        ("meters", METER_COLUMNS),
        ("power_records", POWER_COLUMNS),
        ("income_records", INCOME_COLUMNS),
        ("anomaly_events", ANOMALY_EVENT_COLUMNS),
    ):
        if table_name not in existing_tables:
            continue
        existing = {column["name"] for column in schema.get_columns(table_name)}
        for column_name, column_type in columns.items():
            if column_name not in existing:
                operations.append(
                    f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"
                )
    return operations


def missing_index_operations(engine):
    schema = inspect(engine)
    existing_tables = set(schema.get_table_names())
    operations = []
    for index_name, table_name, column_name in INDEXES:
        if table_name not in existing_tables:
            continue
        existing = {index["name"] for index in schema.get_indexes(table_name)}
        if index_name not in existing:
            operations.append(
                f"CREATE INDEX {index_name} ON {table_name} ({column_name})"
            )
    return operations


def build_plan(engine):
    existing_tables = set(inspect(engine).get_table_names())
    if not existing_tables.intersection(CORE_TABLES):
        return [
            "CREATE complete v2 schema in the empty database",
            f"Record migration version {VERSION}",
        ]
    missing_core = CORE_TABLES - existing_tables
    if missing_core:
        return [
            "STOP: database has a partial core schema; missing tables: "
            + ", ".join(sorted(missing_core))
        ]
    operations = missing_column_operations(engine)
    # Index inspection must happen after columns are added, so indexes are listed
    # separately and recalculated during apply.
    operations.extend([
        "CREATE import/audit, anomaly event and local access-control tables when absent",
        "Backfill recovery fields from legacy amount",
        "Backfill monthly fact quality defaults",
        "Create missing v2 indexes",
        f"Record migration version {VERSION}",
    ])
    return operations


def apply_migration(engine):
    existing_tables = set(inspect(engine).get_table_names())
    present_core = existing_tables.intersection(CORE_TABLES)
    if present_core and present_core != CORE_TABLES:
        missing = ", ".join(sorted(CORE_TABLES - existing_tables))
        raise RuntimeError(f"数据库核心表不完整，停止迁移；缺少: {missing}")
    if not present_core:
        db.metadata.create_all(bind=engine)

    with engine.begin() as connection:
        for statement in missing_column_operations(engine):
            connection.execute(text(statement))

    db.metadata.create_all(
        bind=engine,
        tables=[
            ImportBatch.__table__,
            ImportRow.__table__,
            AnomalyEvent.__table__,
            AnomalyEventHistory.__table__,
            User.__table__,
            AuditLog.__table__,
            DataRevision.__table__,
        ],
        checkfirst=True,
    )

    with engine.begin() as connection:
        connection.execute(text(
            "UPDATE meters SET meter_role = 'standalone' "
            "WHERE meter_role IS NULL OR meter_role = ''"
        ))
        connection.execute(text(
            "UPDATE income_records SET receivable_amount = amount "
            "WHERE receivable_amount IS NULL"
        ))
        connection.execute(text(
            "UPDATE income_records SET received_amount = amount "
            "WHERE received_amount IS NULL"
        ))
        connection.execute(text(
            "UPDATE income_records SET recovery_status = "
            "CASE WHEN COALESCE(received_amount, 0) >= COALESCE(receivable_amount, amount, 0) "
            "THEN '已收' WHEN COALESCE(received_amount, 0) > 0 THEN '部分回款' ELSE '未收' END "
            "WHERE recovery_status IS NULL OR recovery_status = ''"
        ))
        connection.execute(text(
            "UPDATE income_records SET revision_no = 0 WHERE revision_no IS NULL"
        ))
        connection.execute(text(
            "UPDATE power_records SET meter_multiplier = 1 "
            "WHERE meter_multiplier IS NULL OR meter_multiplier <= 0"
        ))
        connection.execute(text(
            "UPDATE power_records SET quality_status = 'legacy_unverified' "
            "WHERE quality_status IS NULL OR quality_status = ''"
        ))
        connection.execute(text(
            "UPDATE power_records SET revision_no = 0 WHERE revision_no IS NULL"
        ))
        connection.execute(text(
            "UPDATE power_records SET updated_at = created_at WHERE updated_at IS NULL"
        ))

    for statement in missing_index_operations(engine):
        with engine.begin() as connection:
            connection.execute(text(statement))

    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version VARCHAR(100) PRIMARY KEY, applied_at DATETIME NOT NULL)"
        ))
        connection.execute(
            text(
                "INSERT INTO schema_migrations(version, applied_at) "
                "SELECT :version, :applied_at WHERE NOT EXISTS ("
                "SELECT 1 FROM schema_migrations WHERE version = :version)"
            ),
            {"version": VERSION, "applied_at": datetime.now()},
        )


def main():
    parser = argparse.ArgumentParser(description="v2 foundation database migration")
    parser.add_argument(
        "--database-url",
        default=Config.SQLALCHEMY_DATABASE_URI,
        help="SQLAlchemy database URL; defaults to the application configuration",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the migration. Without this flag, only the plan is printed.",
    )
    args = parser.parse_args()

    engine = create_engine(args.database_url)
    safe_url = engine.url.render_as_string(hide_password=True)
    print(f"Database: {safe_url}")
    print("Migration plan:")
    for index, operation in enumerate(build_plan(engine), start=1):
        print(f"  {index}. {operation}")

    if not args.apply:
        print("Dry run only. Re-run with --apply after reviewing the plan.")
        return 0

    backup_path = backup_sqlite(args.database_url)
    if sqlite_path(args.database_url) and not backup_path:
        print("SQLite source database does not exist; migration will create a new database.")
    elif backup_path:
        print(f"SQLite backup: {backup_path}")

    apply_migration(engine)
    print(f"Migration {VERSION} applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
