"""Create a verified SQLite backup without deleting older backups."""

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

from config import Config


def sqlite_source(database_url):
    prefix = "sqlite:///"
    if not database_url.startswith(prefix) or database_url.endswith(":memory:"):
        raise ValueError("当前脚本仅支持 SQLite；PostgreSQL 请使用受控 pg_dump 流程")
    return Path(unquote(database_url[len(prefix):])).resolve()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(database_url, output_dir_value):
    """Create one verified backup and return its paths and manifest."""
    source = sqlite_source(database_url)
    if not source.is_file():
        raise FileNotFoundError(f"数据库不存在: {source}")
    output_dir = Path(output_dir_value).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = output_dir / f"power_analysis_{timestamp}.sqlite3"
    manifest_path = destination.with_suffix(".manifest.json")

    source_connection = sqlite3.connect(source)
    destination_connection = sqlite3.connect(destination)
    try:
        source_connection.backup(destination_connection)
        integrity = destination_connection.execute("PRAGMA integrity_check").fetchone()[0]
        table_counts = {}
        for table_name in (
            "communities", "meters", "power_records", "income_records",
            "import_batches", "anomaly_events", "users", "audit_logs",
        ):
            exists = destination_connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
            ).fetchone()
            if exists:
                table_counts[table_name] = destination_connection.execute(
                    f'SELECT COUNT(*) FROM "{table_name}"'
                ).fetchone()[0]
    finally:
        destination_connection.close()
        source_connection.close()

    if integrity != "ok":
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"备份完整性检查失败: {integrity}")
    manifest = {
        "created_at": datetime.now().isoformat(),
        "source_filename": source.name,
        "backup_filename": destination.name,
        "sha256": sha256(destination),
        "size_bytes": destination.stat().st_size,
        "integrity_check": integrity,
        "table_counts": table_counts,
        "contains_sensitive_business_data": True,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Backup: {destination}")
    print(f"Manifest: {manifest_path}")
    print(f"SHA-256: {manifest['sha256']}")
    print("No older backup was deleted.")
    return destination, manifest_path, manifest


def main():
    parser = argparse.ArgumentParser(description="Verified SQLite online backup")
    parser.add_argument("--database-url", default=Config.SQLALCHEMY_DATABASE_URI)
    parser.add_argument("--output-dir", required=True, help="Dedicated protected backup directory")
    args = parser.parse_args()

    create_backup(args.database_url, args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
