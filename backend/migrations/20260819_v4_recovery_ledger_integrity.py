"""Additive v4 migration for normalized recovery-ledger integrity.

The migration is dry-run by default. It adds source provenance, integer-cent
amounts and payment-reversal audit fields without deleting or overwriting the
legacy Float columns. Existing amounts are rounded to cents with HALF_UP.
"""

import argparse
import sqlite3
import sys
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import db
from config import Config


VERSION = "20260819_v4_recovery_ledger_integrity"
REQUIRED_TABLES = {
    "recovery_customers",
    "customer_meters",
    "customer_meter_readings",
    "customer_receivables",
    "receivable_payments",
}
COLUMN_SPECS = {
    "recovery_customers": {
        "source_batch_id": "VARCHAR(36)",
        "source_row_id": "INTEGER",
    },
    "customer_meters": {
        "source_batch_id": "VARCHAR(36)",
        "source_row_id": "INTEGER",
    },
    "customer_meter_readings": {
        "source_batch_id": "VARCHAR(36)",
        "source_row_id": "INTEGER",
    },
    "customer_receivables": {
        "amount_cents": "BIGINT",
        "source_batch_id": "VARCHAR(36)",
        "source_row_id": "INTEGER",
    },
    "receivable_payments": {
        "amount_cents": "BIGINT",
        "reversed_at": "DATETIME",
        "reversed_by": "VARCHAR(100)",
        "reversal_reason": "TEXT",
        "reversal_reference": "VARCHAR(100)",
        "source_batch_id": "VARCHAR(36)",
        "source_row_id": "INTEGER",
    },
}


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


def _missing_columns(engine):
    schema = inspect(engine)
    existing_tables = set(schema.get_table_names())
    missing = []
    for table_name, columns in COLUMN_SPECS.items():
        if table_name not in existing_tables:
            continue
        existing_columns = {
            item["name"] for item in schema.get_columns(table_name)
        }
        missing.extend(
            (table_name, column_name, ddl_type)
            for column_name, ddl_type in columns.items()
            if column_name not in existing_columns
        )
    return missing


def build_plan(engine):
    existing = set(inspect(engine).get_table_names())
    if not existing:
        return [
            "CREATE complete current schema in the empty database",
            "BACKFILL integer-cent amounts (no rows expected)",
            f"Record migration version {VERSION}",
        ]
    missing_tables = REQUIRED_TABLES - existing
    if missing_tables:
        return [
            "STOP: normalized recovery ledger is incomplete; run the v3 pilot migration first",
            f"Missing tables: {', '.join(sorted(missing_tables))}",
        ]
    operations = [
        f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"
        for table, column, ddl_type in _missing_columns(engine)
    ]
    if not operations:
        operations.append("No v4 column DDL required (idempotent check)")
    operations.extend([
        "BACKFILL customer_receivables.amount_cents from amount using HALF_UP",
        "BACKFILL receivable_payments.amount_cents from amount using HALF_UP",
        f"Record migration version {VERSION}",
    ])
    return operations


def _to_cents(value):
    return int(
        (
            Decimal(str(value or 0)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            * 100
        ).to_integral_value(rounding=ROUND_HALF_UP)
    )


def apply_migration(engine):
    existing = set(inspect(engine).get_table_names())
    if not existing:
        db.metadata.create_all(bind=engine)
    else:
        missing_tables = REQUIRED_TABLES - existing
        if missing_tables:
            raise RuntimeError(
                "规范化代收台账表不完整，请先运行 v3；缺少: "
                + ", ".join(sorted(missing_tables))
            )
        with engine.begin() as connection:
            for table, column, ddl_type in _missing_columns(engine):
                connection.execute(text(
                    f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"
                ))

    with engine.begin() as connection:
        receivables = connection.execute(text(
            "SELECT id, amount FROM customer_receivables WHERE amount_cents IS NULL"
        )).all()
        payments = connection.execute(text(
            "SELECT id, amount FROM receivable_payments WHERE amount_cents IS NULL"
        )).all()
        for row in receivables:
            connection.execute(text(
                "UPDATE customer_receivables SET amount_cents=:cents WHERE id=:id"
            ), {"cents": _to_cents(row.amount), "id": row.id})
        for row in payments:
            connection.execute(text(
                "UPDATE receivable_payments SET amount_cents=:cents WHERE id=:id"
            ), {"cents": _to_cents(row.amount), "id": row.id})
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_customer_receivable_amount_cents "
            "ON customer_receivables(amount_cents)"
        ))
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_receivable_payment_amount_cents "
            "ON receivable_payments(amount_cents)"
        ))
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_receivable_payment_reversed_at "
            "ON receivable_payments(reversed_at)"
        ))
        connection.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "version VARCHAR(100) PRIMARY KEY, applied_at DATETIME NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO schema_migrations(version, applied_at) "
            "SELECT :version, :applied_at WHERE NOT EXISTS ("
            "SELECT 1 FROM schema_migrations WHERE version=:version)"
        ), {"version": VERSION, "applied_at": datetime.now()})


def main():
    parser = argparse.ArgumentParser(
        description="v4 normalized recovery-ledger integrity migration"
    )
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
