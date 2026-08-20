"""Export a validated, fully synthetic pilot database as a public SQL fixture.

The source database is never changed. User rows, assignments and audit logs are
excluded so no password hashes or local session history enter the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import sqlite3
import tempfile
from pathlib import Path


EXPECTED_COMMUNITY = "虚构·云栖雅苑试点小区"
EXPECTED_COUNTS = {
    "communities": 1,
    "meters": 8,
    "power_records": 96,
    "logical_lines": 7,
    "supply_groups": 1,
    "supply_group_meters": 2,
    "line_equipment": 12,
    "equipment_changes": 14,
    "supply_switch_events": 1,
    "recovery_customers": 3,
    "customer_meters": 4,
    "customer_meter_readings": 48,
    "customer_receivables": 36,
    "receivable_payments": 39,
    "anomaly_events": 5,
    "anomaly_event_history": 14,
    "data_revisions": 11,
    "import_batches": 2,
    "import_rows": 146,
}
OMITTED_INSERT_TABLES = {"users", "user_community_access", "audit_logs"}
FORBIDDEN_MARKERS = (
    "C:\\Users\\",
    "D:\\",
    "/Users/",
    "github_pat_",
    "ghp_",
    "sk-proj-",
    "BEGIN PRIVATE KEY",
    'INSERT INTO "users"',
    'INSERT INTO "user_community_access"',
    'INSERT INTO "audit_logs"',
)


def _count(connection: sqlite3.Connection, table: str) -> int:
    return int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])


def validate_source(connection: sqlite3.Connection) -> None:
    integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Source SQLite integrity check failed: {integrity}")
    actual_counts = {table: _count(connection, table) for table in EXPECTED_COUNTS}
    if actual_counts != EXPECTED_COUNTS:
        raise RuntimeError(
            f"Source is not the accepted Phase 13 synthetic pilot: {actual_counts}"
        )
    communities = [row[0] for row in connection.execute("SELECT name FROM communities")]
    if communities != [EXPECTED_COMMUNITY]:
        raise RuntimeError(f"Unexpected community names: {communities}")
    meter_numbers = [row[0] for row in connection.execute("SELECT meter_no FROM meters")]
    if not meter_numbers or any(not value.startswith("PILOT-") for value in meter_numbers):
        raise RuntimeError("Source contains a meter outside the PILOT-* namespace")
    customer_codes = {
        row[0] for row in connection.execute("SELECT customer_code FROM recovery_customers")
    }
    if customer_codes != {"C-001", "C-002", "C-003"}:
        raise RuntimeError(f"Unexpected recovery customer codes: {customer_codes}")


def build_fixture_text(connection: sqlite3.Connection) -> str:
    prefixes = tuple(f'INSERT INTO "{table}"' for table in OMITTED_INSERT_TABLES)
    dump_statements = [
        "\n".join(line.rstrip() for line in statement.splitlines())
        for statement in connection.iterdump()
        if not statement.startswith(prefixes)
    ]
    body = "\n".join(dump_statements) + "\n"
    for marker in FORBIDDEN_MARKERS:
        if marker in body:
            raise RuntimeError(f"Public fixture contains forbidden marker: {marker}")
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return (
        "-- Fully synthetic Phase 13 public demo fixture.\n"
        "-- Contains no user rows, password hashes, audit logs or real property data.\n"
        f"-- Fixture body SHA-256: {digest}\n"
        + body
    )


def validate_fixture_text(sql_text: str) -> None:
    with tempfile.TemporaryDirectory(prefix="power-analysis-public-demo-") as temp_dir:
        database_path = Path(temp_dir) / "fixture.sqlite3"
        connection = sqlite3.connect(database_path)
        try:
            connection.executescript(sql_text)
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError(f"Generated fixture integrity check failed: {integrity}")
            for table, expected in EXPECTED_COUNTS.items():
                actual = _count(connection, table)
                if actual != expected:
                    raise RuntimeError(f"Generated fixture {table}: {actual} != {expected}")
            for table in OMITTED_INSERT_TABLES:
                if _count(connection, table) != 0:
                    raise RuntimeError(f"Generated fixture unexpectedly contains {table} rows")
        finally:
            connection.close()


def export_fixture(source_path: Path, output_path: Path) -> str:
    source_path = source_path.resolve()
    output_path = output_path.resolve()
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if source_path == output_path:
        raise RuntimeError("Refusing to overwrite the source database")
    connection = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
    try:
        validate_source(connection)
        sql_text = build_fixture_text(connection)
    finally:
        connection.close()
    validate_fixture_text(sql_text)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(sql_text, encoding="utf-8", newline="\n")
    return hashlib.sha256(sql_text.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-db", type=Path, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "public_demo_seed.sql",
    )
    args = parser.parse_args()
    digest = export_fixture(args.source_db, args.output)
    print(f"Public demo fixture written: {args.output.resolve()}")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
