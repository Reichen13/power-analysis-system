"""Additive v3 migration for the single-community energy-management pilot.

Dry-run is the default. Existing SQLite databases are backed up and checked
before any DDL is applied. No business row is deleted or rewritten.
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
    CustomerMeter,
    CustomerMeterReading,
    CustomerReceivable,
    EquipmentChange,
    LineEquipment,
    LogicalLine,
    ReceivablePayment,
    RecoveryCustomer,
    SupplyGroup,
    SupplyGroupMeter,
    SupplySwitchEvent,
    UserCommunityAccess,
)
from config import Config


VERSION = "20260819_v3_pilot_domain"
CORE_TABLES = {"communities", "meters", "power_records", "income_records"}
PILOT_MODELS = [
    UserCommunityAccess,
    LogicalLine,
    SupplyGroup,
    SupplyGroupMeter,
    LineEquipment,
    EquipmentChange,
    SupplySwitchEvent,
    RecoveryCustomer,
    CustomerMeter,
    CustomerMeterReading,
    CustomerReceivable,
    ReceivablePayment,
]
PILOT_TABLES = {model.__tablename__ for model in PILOT_MODELS}


def sqlite_path(database_url):
    prefix = "sqlite:///"
    if not database_url.startswith(prefix) or database_url.endswith(":memory:"):
        return None
    return Path(database_url[len(prefix):]).expanduser().resolve()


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
        result = target.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise RuntimeError(f"迁移前备份完整性检查失败: {result}")
    finally:
        target.close()
        source.close()
    return backup_path


def build_plan(engine):
    existing = set(inspect(engine).get_table_names())
    if not existing:
        return [
            "CREATE complete current schema in the empty database",
            f"Record migration version {VERSION}",
        ]
    present_core = existing.intersection(CORE_TABLES)
    if present_core != CORE_TABLES:
        return [
            "STOP: database core schema is incomplete; run the v2 foundation migration first"
        ]
    missing = sorted(PILOT_TABLES - existing)
    operations = [f"CREATE TABLE {name}" for name in missing]
    if not operations:
        operations.append("No pilot table DDL required (idempotent check)")
    operations.append(f"Record migration version {VERSION}")
    return operations


def apply_migration(engine):
    existing = set(inspect(engine).get_table_names())
    present_core = existing.intersection(CORE_TABLES)
    if present_core and present_core != CORE_TABLES:
        missing = ", ".join(sorted(CORE_TABLES - existing))
        raise RuntimeError(f"数据库核心表不完整，停止迁移；缺少: {missing}")
    if not existing:
        db.metadata.create_all(bind=engine)
    else:
        db.metadata.create_all(
            bind=engine,
            tables=[model.__table__ for model in PILOT_MODELS],
            checkfirst=True,
        )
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
    parser = argparse.ArgumentParser(description="v3 pilot-domain database migration")
    parser.add_argument(
        "--database-url",
        default=Config.SQLALCHEMY_DATABASE_URI,
        help="SQLAlchemy database URL; defaults to application configuration",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply after reviewing the dry-run plan",
    )
    args = parser.parse_args()
    engine = create_engine(args.database_url)
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    print("Migration plan:")
    for index, operation in enumerate(build_plan(engine), start=1):
        print(f"  {index}. {operation}")
    if not args.apply:
        print("Dry run only. Re-run with --apply after reviewing the plan.")
        return 0
    backup_path = backup_sqlite(args.database_url)
    if backup_path:
        print(f"SQLite backup: {backup_path}")
    elif sqlite_path(args.database_url):
        print("SQLite source database does not exist; migration will create it.")
    apply_migration(engine)
    print(f"Migration {VERSION} applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
